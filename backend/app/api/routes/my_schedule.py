from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.time import ensure_utc
from app.domain.ics import IcsShift, render_calendar
from app.models import (
    Company,
    Department,
    Employee,
    JobRole,
    ScheduleStatus,
    ShiftAssignment,
    ShiftSchedule,
    User,
    WorkRegime,
)
from app.schemas.my_schedule import (
    MyAssignmentRead,
    MyEmployeeProfileRead,
    MyMonthSummaryRead,
    MyScheduleInfoRead,
    MySchedulePeriodRead,
    MyScheduleResponse,
)

router = APIRouter(prefix="/my-schedule", tags=["my-schedule"])


def _get_linked_employee(db: Session, current_user: User) -> Employee:
    employee = db.scalar(
        select(Employee).where(
            Employee.user_id == current_user.id,
            Employee.company_id == current_user.company_id,
        )
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee profile not linked to this user",
        )
    return employee


def _get_published_schedule(
    db: Session,
    company_id: UUID,
    year: int,
    month: int,
) -> ShiftSchedule:
    schedule = db.scalar(
        select(ShiftSchedule).where(
            ShiftSchedule.company_id == company_id,
            ShiftSchedule.year == year,
            ShiftSchedule.month == month,
            ShiftSchedule.status == ScheduleStatus.PUBLISHED,
        )
    )
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published schedule not found",
        )
    return schedule


def _get_assignments(
    db: Session,
    schedule: ShiftSchedule,
    employee: Employee,
) -> list[ShiftAssignment]:
    return list(
        db.scalars(
            select(ShiftAssignment)
            .where(
                ShiftAssignment.schedule_id == schedule.id,
                ShiftAssignment.company_id == schedule.company_id,
                ShiftAssignment.employee_id == employee.id,
            )
            .order_by(ShiftAssignment.start_at)
        ).all()
    )


def _name_for(db: Session, model: type, entity_id: UUID | None, company_id: UUID) -> str | None:
    if entity_id is None:
        return None
    return db.scalar(
        select(model.name).where(model.id == entity_id, model.company_id == company_id)
    )


def _employee_profile(
    db: Session,
    employee: Employee,
    company: Company | None,
) -> MyEmployeeProfileRead:
    department_name = _name_for(db, Department, employee.department_id, employee.company_id)
    job_role_name = _name_for(db, JobRole, employee.job_role_id, employee.company_id)

    work_regime_name: str | None = None
    if employee.work_regime_id is not None:
        work_regime_name = _name_for(
            db,
            WorkRegime,
            employee.work_regime_id,
            employee.company_id,
        )
    elif company is not None:
        work_regime_name = company.default_work_regime

    return MyEmployeeProfileRead(
        employee_name=employee.name,
        department_name=department_name,
        job_role_name=job_role_name,
        work_regime_name=work_regime_name,
    )


def _summary(assignments: list[ShiftAssignment]) -> MyMonthSummaryRead:
    work_shifts = [assignment for assignment in assignments if not assignment.is_day_off]
    day_off_count = sum(1 for assignment in assignments if assignment.is_day_off)
    total_worked_minutes = sum(
        max(
            0,
            int(
                (ensure_utc(assignment.end_at) - ensure_utc(assignment.start_at)).total_seconds()
                // 60
            )
            - assignment.break_minutes,
        )
        for assignment in work_shifts
    )
    return MyMonthSummaryRead(
        work_shifts_count=len(work_shifts),
        day_off_count=day_off_count,
        total_worked_minutes=total_worked_minutes,
    )


def _assignment_read(assignment: ShiftAssignment) -> MyAssignmentRead:
    return MyAssignmentRead(
        id=assignment.id,
        start_at=ensure_utc(assignment.start_at),
        end_at=ensure_utc(assignment.end_at),
        break_minutes=assignment.break_minutes,
        is_day_off=assignment.is_day_off,
        notes=assignment.notes,
    )


@router.get("/periods", response_model=list[MySchedulePeriodRead])
def list_my_periods(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[MySchedulePeriodRead]:
    employee = _get_linked_employee(db, current_user)
    schedules = db.scalars(
        select(ShiftSchedule)
        .where(
            ShiftSchedule.company_id == current_user.company_id,
            ShiftSchedule.status == ScheduleStatus.PUBLISHED,
            select(ShiftAssignment.id)
            .where(
                ShiftAssignment.schedule_id == ShiftSchedule.id,
                ShiftAssignment.company_id == ShiftSchedule.company_id,
                ShiftAssignment.employee_id == employee.id,
            )
            .exists(),
        )
        .order_by(ShiftSchedule.year.desc(), ShiftSchedule.month.desc())
    ).all()
    return [
        MySchedulePeriodRead(
            schedule_id=schedule.id,
            year=schedule.year,
            month=schedule.month,
            name=schedule.name,
            published_at=schedule.published_at,
        )
        for schedule in schedules
    ]


@router.get("/export.ics")
def export_my_schedule_ics(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    year: Annotated[int, Query(ge=2020, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
) -> Response:
    employee = _get_linked_employee(db, current_user)
    schedule = _get_published_schedule(db, current_user.company_id, year, month)
    assignments = _get_assignments(db, schedule, employee)
    shifts = [
        IcsShift(
            assignment_id=str(assignment.id),
            start_at=ensure_utc(assignment.start_at),
            end_at=ensure_utc(assignment.end_at),
            break_minutes=assignment.break_minutes,
            is_day_off=assignment.is_day_off,
            notes=assignment.notes,
        )
        for assignment in assignments
    ]
    content = render_calendar(shifts)
    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="escala-{year}-{month:02d}.ics"',
        },
    )


@router.get("", response_model=MyScheduleResponse)
def get_my_schedule(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    year: Annotated[int, Query(ge=2020, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
) -> MyScheduleResponse:
    employee = _get_linked_employee(db, current_user)
    schedule = _get_published_schedule(db, current_user.company_id, year, month)
    assignments = _get_assignments(db, schedule, employee)
    company = db.get(Company, current_user.company_id)

    return MyScheduleResponse(
        employee=_employee_profile(db, employee, company),
        schedule=MyScheduleInfoRead(
            schedule_id=schedule.id,
            year=schedule.year,
            month=schedule.month,
            name=schedule.name,
            published_at=schedule.published_at,
        ),
        assignments=[_assignment_read(assignment) for assignment in assignments],
        summary=_summary(assignments),
    )


__all__ = ["router"]

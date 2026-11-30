from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.core.time import ensure_utc
from app.domain.labor_rules import Severity, ShiftInput
from app.domain.schedule_generator import (
    EmployeeCandidateInput,
    InfeasibleScheduleError,
    ScheduleGenerationInput,
    ShiftTemplateInput,
    generate_schedule,
)
from app.models import (
    AuditLog,
    Company,
    Employee,
    ScheduleStatus,
    ShiftAssignment,
    ShiftSchedule,
    User,
)
from app.schemas.schedule import RuleViolationRead
from app.schemas.schedule_generation import (
    ScheduleGenerateRequest,
    ScheduleGenerateResponse,
)
from app.schemas.schedule_management import (
    AssignmentMutationResponse,
    EmployeeValidationRead,
    ScheduleCreate,
    ScheduleDetailRead,
    ScheduleRead,
    ShiftAssignmentCreate,
    ShiftAssignmentRead,
    ShiftAssignmentUpdate,
)
from app.services.schedule_generation import filter_generated_day_offs
from app.services.schedule_guardrails import (
    EmployeeValidation,
    has_errors,
    resolve_employee_regime,
    restrictions_from_employee,
    to_regime_rules,
    validate_all_employees,
    validate_employee,
)

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _get_company(db: Session, company_id: UUID) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )
    return company


def _get_schedule(db: Session, schedule_id: UUID, company_id: UUID) -> ShiftSchedule:
    schedule = db.scalar(
        select(ShiftSchedule).where(
            ShiftSchedule.id == schedule_id,
            ShiftSchedule.company_id == company_id,
        )
    )
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schedule not found",
        )
    return schedule


def _get_assignment(
    db: Session,
    schedule: ShiftSchedule,
    assignment_id: UUID,
    company_id: UUID,
) -> ShiftAssignment:
    assignment = db.scalar(
        select(ShiftAssignment).where(
            ShiftAssignment.id == assignment_id,
            ShiftAssignment.schedule_id == schedule.id,
            ShiftAssignment.company_id == company_id,
        )
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )
    return assignment


def _get_employee(db: Session, employee_id: UUID, company_id: UUID) -> Employee:
    employee = db.scalar(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == company_id,
        )
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )
    return employee


def _schedule_data(schedule: ShiftSchedule) -> dict:
    return ScheduleRead.model_validate(schedule).model_dump(mode="json")


def _assignment_data(assignment: ShiftAssignment) -> dict:
    return ShiftAssignmentRead.model_validate(assignment).model_dump(mode="json")


def _violation_data(validation: EmployeeValidation) -> list[dict]:
    return [
        RuleViolationRead.model_validate(violation).model_dump(mode="json")
        for violation in validation.violations
    ]


def _validation_data(validation: EmployeeValidation) -> EmployeeValidationRead:
    return EmployeeValidationRead(
        employee_id=validation.employee_id,
        employee_name=validation.employee_name,
        is_valid=validation.is_valid,
        violations=[
            RuleViolationRead.model_validate(violation) for violation in validation.violations
        ],
    )


def _validations_data(validations: list[EmployeeValidation]) -> list[EmployeeValidationRead]:
    return [_validation_data(validation) for validation in validations]


def _schedule_detail(
    db: Session,
    schedule: ShiftSchedule,
    company: Company,
) -> ScheduleDetailRead:
    assignments = db.scalars(
        select(ShiftAssignment)
        .where(
            ShiftAssignment.schedule_id == schedule.id,
            ShiftAssignment.company_id == schedule.company_id,
        )
        .order_by(ShiftAssignment.start_at)
    ).all()
    validations = validate_all_employees(db, schedule, company)
    base = ScheduleRead.model_validate(schedule)
    return ScheduleDetailRead(
        **base.model_dump(),
        assignments=[ShiftAssignmentRead.model_validate(assignment) for assignment in assignments],
        validation=_validations_data(validations),
    )


def _all_violation_data(validations: list[EmployeeValidation]) -> list[dict]:
    return [
        RuleViolationRead.model_validate(violation).model_dump(mode="json")
        for validation in validations
        for violation in validation.violations
    ]


def _blocked_response(validations: list[EmployeeValidation], message: str) -> JSONResponse:
    error_violations = []
    for validation in validations:
        for violation in validation.violations:
            if violation.severity is not Severity.ERROR:
                continue
            item = RuleViolationRead.model_validate(violation).model_dump(mode="json")
            item["employee_id"] = str(validation.employee_id)
            item["employee_name"] = validation.employee_name
            error_violations.append(item)

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "message": message,
            "is_valid": False,
            "violations": error_violations,
            "employees": [
                _validation_data(validation).model_dump(mode="json") for validation in validations
            ],
        },
    )


def _audit(
    db: Session,
    current_user: User,
    entity_type: str,
    entity_id: UUID,
    action: str,
    before_data: dict | None,
    after_data: dict | None,
) -> None:
    db.add(
        AuditLog(
            company_id=current_user.company_id,
            actor_user_id=current_user.id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            before_data=before_data,
            after_data=after_data,
            created_at=datetime.now(UTC),
        )
    )


def _commit(db: Session, conflict_detail: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=conflict_detail,
        ) from exc


def _validate_assignment_interval(
    start_at: datetime,
    end_at: datetime,
    break_minutes: int,
) -> None:
    if end_at <= start_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_at must be after start_at",
        )
    gross_minutes = int((end_at - start_at).total_seconds() // 60)
    if gross_minutes <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="shift must last at least one minute",
        )
    if break_minutes >= gross_minutes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="break_minutes must be less than the shift duration",
        )


def _validate_assignment_period(schedule: ShiftSchedule, start_at: datetime) -> None:
    """O turno pode terminar no mês seguinte, mas deve começar no mês da escala."""
    if start_at.year != schedule.year or start_at.month != schedule.month:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="O início do turno deve estar no mês e ano da escala",
        )


@router.get("", response_model=list[ScheduleRead])
def list_schedules(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
    year: Annotated[int | None, Query(ge=2020, le=2100)] = None,
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
) -> list[ScheduleRead]:
    query = select(ShiftSchedule).where(ShiftSchedule.company_id == current_user.company_id)
    if year is not None:
        query = query.where(ShiftSchedule.year == year)
    if month is not None:
        query = query.where(ShiftSchedule.month == month)

    schedules = db.scalars(
        query.order_by(ShiftSchedule.year.desc(), ShiftSchedule.month.desc())
    ).all()
    return [ScheduleRead.model_validate(schedule) for schedule in schedules]


@router.post("", response_model=ScheduleRead, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ScheduleRead:
    existing = db.scalar(
        select(ShiftSchedule.id).where(
            ShiftSchedule.company_id == current_user.company_id,
            ShiftSchedule.year == payload.year,
            ShiftSchedule.month == payload.month,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Schedule already exists for this company and period",
        )

    schedule = ShiftSchedule(
        company_id=current_user.company_id,
        year=payload.year,
        month=payload.month,
        name=payload.name,
        status=ScheduleStatus.DRAFT,
    )
    db.add(schedule)
    db.flush()
    db.refresh(schedule)
    _audit(
        db, current_user, "shift_schedule", schedule.id, "CREATE", None, _schedule_data(schedule)
    )
    _commit(db, "Schedule already exists for this company and period")
    db.refresh(schedule)
    return ScheduleRead.model_validate(schedule)


@router.get("/{schedule_id}", response_model=ScheduleDetailRead)
def get_schedule(
    schedule_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ScheduleDetailRead:
    schedule = _get_schedule(db, schedule_id, current_user.company_id)
    company = _get_company(db, current_user.company_id)
    return _schedule_detail(db, schedule, company)


@router.post("/{schedule_id}/publish", response_model=ScheduleRead)
def publish_schedule(
    schedule_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ScheduleRead | JSONResponse:
    schedule = _get_schedule(db, schedule_id, current_user.company_id)
    if schedule.status == ScheduleStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Schedule is already published",
        )

    company = _get_company(db, current_user.company_id)
    validations = validate_all_employees(db, schedule, company)
    if has_errors(validations):
        return _blocked_response(
            validations,
            "Não é possível publicar uma escala com violações trabalhistas.",
        )

    before_data = _schedule_data(schedule)
    schedule.status = ScheduleStatus.PUBLISHED
    schedule.published_at = datetime.now(UTC)
    schedule.published_by_user_id = current_user.id
    db.flush()
    db.refresh(schedule)
    _audit(
        db,
        current_user,
        "shift_schedule",
        schedule.id,
        "PUBLISH",
        before_data,
        _schedule_data(schedule),
    )
    _commit(db, "Could not publish schedule")
    db.refresh(schedule)
    return ScheduleRead.model_validate(schedule)


@router.post(
    "/{schedule_id}/assignments",
    response_model=AssignmentMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_assignment(
    schedule_id: UUID,
    payload: ShiftAssignmentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> AssignmentMutationResponse | JSONResponse:
    schedule = _get_schedule(db, schedule_id, current_user.company_id)
    if payload.force and schedule.status == ScheduleStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Não é permitido forçar violações em uma escala publicada",
        )

    company = _get_company(db, current_user.company_id)
    employee = _get_employee(db, payload.employee_id, current_user.company_id)
    _validate_assignment_period(schedule, payload.start_at)
    assignment_id = uuid4()
    replacement = ShiftInput(
        id=str(assignment_id),
        start_at=ensure_utc(payload.start_at),
        end_at=ensure_utc(payload.end_at),
        break_minutes=payload.break_minutes,
        is_day_off=payload.is_day_off,
    )
    validation = validate_employee(
        db,
        schedule,
        employee,
        company,
        replacement=replacement,
    )
    validations = [validation]
    if not validation.is_valid and not payload.force:
        return _blocked_response(
            validations,
            "O turno viola regras trabalhistas. Corrija os horários ou use force em rascunho.",
        )

    forced = payload.force
    assignment = ShiftAssignment(
        id=assignment_id,
        company_id=current_user.company_id,
        schedule_id=schedule.id,
        employee_id=employee.id,
        start_at=ensure_utc(payload.start_at),
        end_at=ensure_utc(payload.end_at),
        break_minutes=payload.break_minutes,
        is_day_off=payload.is_day_off,
        notes=payload.notes,
    )
    db.add(assignment)
    db.flush()
    db.refresh(assignment)
    after_data = _assignment_data(assignment) | {
        "forced": forced,
        "violations": _all_violation_data(validations),
    }
    _audit(
        db,
        current_user,
        "shift_assignment",
        assignment.id,
        "CREATE",
        None,
        after_data,
    )
    _commit(db, "Could not create assignment")
    db.refresh(assignment)
    return AssignmentMutationResponse(
        assignment=ShiftAssignmentRead.model_validate(assignment),
        validation=_validations_data(validations),
        forced=forced,
    )


@router.patch(
    "/{schedule_id}/assignments/{assignment_id}",
    response_model=AssignmentMutationResponse,
)
def update_assignment(
    schedule_id: UUID,
    assignment_id: UUID,
    payload: ShiftAssignmentUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> AssignmentMutationResponse | JSONResponse:
    schedule = _get_schedule(db, schedule_id, current_user.company_id)
    assignment = _get_assignment(db, schedule, assignment_id, current_user.company_id)
    if payload.force and schedule.status == ScheduleStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Não é permitido forçar violações em uma escala publicada",
        )

    data = payload.model_dump(exclude_unset=True, exclude={"force"})
    for field in ("employee_id", "start_at", "end_at", "break_minutes", "is_day_off"):
        if field in data and data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Field '{field}' cannot be null",
            )

    company = _get_company(db, current_user.company_id)
    old_employee = _get_employee(db, assignment.employee_id, current_user.company_id)
    new_employee = _get_employee(
        db,
        data.get("employee_id", assignment.employee_id),
        current_user.company_id,
    )
    new_start = ensure_utc(data.get("start_at", assignment.start_at))
    new_end = ensure_utc(data.get("end_at", assignment.end_at))
    new_break = data.get("break_minutes", assignment.break_minutes)
    new_is_day_off = data.get("is_day_off", assignment.is_day_off)
    _validate_assignment_interval(new_start, new_end, new_break)
    if "start_at" in data:
        _validate_assignment_period(schedule, data["start_at"])

    replacement = ShiftInput(
        id=str(assignment.id),
        start_at=new_start,
        end_at=new_end,
        break_minutes=new_break,
        is_day_off=new_is_day_off,
    )

    validations: list[EmployeeValidation] = []
    if new_employee.id != old_employee.id:
        validations.append(
            validate_employee(
                db,
                schedule,
                old_employee,
                company,
                exclude_assignment_id=assignment.id,
            )
        )
    validations.append(
        validate_employee(
            db,
            schedule,
            new_employee,
            company,
            exclude_assignment_id=assignment.id,
            replacement=replacement,
        )
    )

    if any(not validation.is_valid for validation in validations) and not payload.force:
        return _blocked_response(
            validations,
            "A alteração viola regras trabalhistas. Corrija os horários ou use force em rascunho.",
        )

    forced = payload.force
    before_data = _assignment_data(assignment)
    assignment.employee_id = new_employee.id
    assignment.start_at = new_start
    assignment.end_at = new_end
    assignment.break_minutes = new_break
    assignment.is_day_off = new_is_day_off
    assignment.notes = data.get("notes", assignment.notes)
    db.flush()
    db.refresh(assignment)
    after_data = _assignment_data(assignment) | {
        "forced": forced,
        "violations": _all_violation_data(validations),
    }
    _audit(
        db,
        current_user,
        "shift_assignment",
        assignment.id,
        "UPDATE",
        before_data,
        after_data,
    )
    _commit(db, "Could not update assignment")
    db.refresh(assignment)
    return AssignmentMutationResponse(
        assignment=ShiftAssignmentRead.model_validate(assignment),
        validation=_validations_data(validations),
        forced=forced,
    )


@router.delete(
    "/{schedule_id}/assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_assignment(
    schedule_id: UUID,
    assignment_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    schedule = _get_schedule(db, schedule_id, current_user.company_id)
    assignment = _get_assignment(db, schedule, assignment_id, current_user.company_id)
    before_data = _assignment_data(assignment)
    db.delete(assignment)
    _audit(
        db,
        current_user,
        "shift_assignment",
        assignment.id,
        "DELETE",
        before_data,
        None,
    )
    _commit(db, "Could not delete assignment")


@router.post("/{schedule_id}/generate", response_model=ScheduleGenerateResponse)
def generate_schedule_for_month(
    schedule_id: UUID,
    payload: ScheduleGenerateRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ScheduleGenerateResponse | JSONResponse:
    schedule = _get_schedule(db, schedule_id, current_user.company_id)
    if schedule.status == ScheduleStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot generate a schedule that is already published",
        )

    company = _get_company(db, current_user.company_id)
    if payload.employee_ids is not None:
        if not payload.employee_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No employees selected for generation",
            )
        requested_ids = list(dict.fromkeys(payload.employee_ids))
        employees = db.scalars(
            select(Employee)
            .where(
                Employee.id.in_(requested_ids),
                Employee.company_id == current_user.company_id,
            )
            .order_by(Employee.name)
        ).all()
        if len(employees) != len(requested_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found",
            )
    else:
        employees = db.scalars(
            select(Employee)
            .where(
                Employee.company_id == current_user.company_id,
                Employee.is_active.is_(True),
            )
            .order_by(Employee.name)
        ).all()
        if not employees:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No active employees available for generation",
            )

    candidates: list[EmployeeCandidateInput] = []
    for employee in employees:
        regime = resolve_employee_regime(db, employee, company)
        restrictions = restrictions_from_employee(employee)
        preferred = (employee.restrictions or {}).get("preferred_shift")
        candidates.append(
            EmployeeCandidateInput(
                employee_id=str(employee.id),
                name=employee.name,
                regime=to_regime_rules(regime),
                unavailable_weekdays=restrictions.unavailable_weekdays,
                preferred_shift=preferred if isinstance(preferred, str) else None,
            )
        )

    templates = tuple(
        ShiftTemplateInput(
            name=template.name,
            start_time=template.start_time,
            end_time=template.end_time,
            break_minutes=template.break_minutes,
            min_headcount=template.min_headcount,
        )
        for template in payload.shift_templates
    )

    try:
        generation = generate_schedule(
            ScheduleGenerationInput(
                year=schedule.year,
                month=schedule.month,
                templates=templates,
                employees=tuple(candidates),
                timezone_name=payload.timezone,
                include_day_offs=payload.include_day_offs,
            )
        )
    except InfeasibleScheduleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    existing_assignments = db.scalars(
        select(ShiftAssignment).where(
            ShiftAssignment.schedule_id == schedule.id,
            ShiftAssignment.company_id == current_user.company_id,
        )
    ).all()
    previous_count = len(existing_assignments)
    generated_assignments = list(generation.assignments)
    if not payload.replace_existing:
        generated_assignments, conflicts = filter_generated_day_offs(
            generated_assignments,
            existing_assignments,
            timezone_name=payload.timezone,
        )
        if conflicts:
            conflict_ids = {employee_id for employee_id, _ in conflicts}
            name_rows = db.execute(
                select(Employee.id, Employee.name).where(
                    Employee.id.in_(conflict_ids),
                    Employee.company_id == current_user.company_id,
                )
            ).all()
            names = {str(employee_id): name for employee_id, name in name_rows}
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content={
                    "message": (
                        "A escala combinada tem folga existente e turno gerado no mesmo "
                        "dia. Use replace_existing=true ou remova a folga existente."
                    ),
                    "conflicts": [
                        {
                            "employee_id": str(employee_id),
                            "employee_name": names.get(str(employee_id)),
                            "date": day.isoformat(),
                        }
                        for employee_id, day in conflicts
                    ],
                },
            )

    if payload.replace_existing:
        db.execute(
            delete(ShiftAssignment).where(
                ShiftAssignment.schedule_id == schedule.id,
                ShiftAssignment.company_id == current_user.company_id,
            )
        )

    for generated in generated_assignments:
        db.add(
            ShiftAssignment(
                company_id=current_user.company_id,
                schedule_id=schedule.id,
                employee_id=UUID(generated.employee_id),
                start_at=generated.start_at,
                end_at=generated.end_at,
                break_minutes=generated.break_minutes,
                is_day_off=generated.is_day_off,
            )
        )

    generated_count = sum(1 for assignment in generated_assignments if not assignment.is_day_off)
    day_off_count = sum(1 for assignment in generated_assignments if assignment.is_day_off)

    db.flush()
    try:
        combined_validations = validate_all_employees(db, schedule, company)
    except HTTPException:
        db.rollback()
        raise
    if has_errors(combined_validations):
        db.rollback()
        return _blocked_response(
            combined_validations,
            (
                "A escala combinada possui violações trabalhistas. Ajuste os turnos "
                "existentes ou use replace_existing=true."
            ),
        )

    summary = {
        "employee_count": len(candidates),
        "generated_count": generated_count,
        "day_off_count": day_off_count,
        "elapsed_ms": generation.elapsed_ms,
        "solver_status": generation.solver_status,
        "replace_existing": payload.replace_existing,
        "include_day_offs": payload.include_day_offs,
        "previous_assignments_count": previous_count,
    }
    _audit(
        db,
        current_user,
        "shift_schedule",
        schedule.id,
        "GENERATE",
        None,
        summary,
    )
    _commit(db, "Could not persist generated schedule")
    db.refresh(schedule)

    return ScheduleGenerateResponse(
        schedule=_schedule_detail(db, schedule, company),
        solver_status=generation.solver_status,
        elapsed_ms=generation.elapsed_ms,
        generated_count=generated_count,
        day_off_count=day_off_count,
        employee_count=len(candidates),
    )


__all__ = ["router"]

"""Serviços de apoio à validação de escalas persistidas."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import ensure_utc
from app.domain.labor_rules import (
    EmployeeRestrictionsInput,
    RegimeRules,
    RuleViolation,
    ShiftInput,
    ValidationResult,
    validate_schedule,
)
from app.models import (
    Company,
    Employee,
    ShiftAssignment,
    ShiftSchedule,
    WorkRegime,
)


@dataclass(frozen=True, slots=True)
class EmployeeValidation:
    employee_id: UUID
    employee_name: str
    is_valid: bool
    violations: tuple[RuleViolation, ...]


def to_python_weekday(day: int) -> int:
    """Converte 0=domingo..6=sábado (Tarefa 3) para 0=segunda..6=domingo."""
    return (day - 1) % 7


def restrictions_from_employee(employee: Employee) -> EmployeeRestrictionsInput:
    raw_weekdays = (employee.restrictions or {}).get("unavailable_weekdays", [])
    if not isinstance(raw_weekdays, list) or any(
        not isinstance(day, int) or isinstance(day, bool) or day < 0 or day > 6
        for day in raw_weekdays
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Employee restrictions are invalid",
        )

    return EmployeeRestrictionsInput(
        unavailable_weekdays=tuple(to_python_weekday(day) for day in raw_weekdays)
    )


def to_regime_rules(regime: WorkRegime) -> RegimeRules:
    return RegimeRules(
        name=regime.name,
        work_days=regime.work_days,
        off_days=regime.off_days,
        max_daily_hours=regime.max_daily_hours,
        max_weekly_hours=regime.max_weekly_hours,
        min_intershift_hours=regime.min_intershift_hours,
        min_intrajornada_minutes_over_6h=regime.min_intrajornada_minutes_over_6h,
        min_intrajornada_minutes_4h_to_6h=regime.min_intrajornada_minutes_4h_to_6h,
        min_dsr_hours=regime.min_dsr_hours,
    )


def resolve_employee_regime(db: Session, employee: Employee, company: Company) -> WorkRegime:
    if employee.work_regime_id is not None:
        regime = db.scalar(
            select(WorkRegime).where(
                WorkRegime.id == employee.work_regime_id,
                WorkRegime.company_id == company.id,
            )
        )
        if regime is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Work regime not found for employee {employee.name}",
            )
        return regime

    regime = db.scalar(
        select(WorkRegime).where(
            WorkRegime.company_id == company.id,
            WorkRegime.name == company.default_work_regime,
        )
    )
    if regime is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"No work regime configured for employee {employee.name}",
        )
    return regime


def assignment_to_shift_input(assignment: ShiftAssignment) -> ShiftInput:
    return ShiftInput(
        id=str(assignment.id),
        start_at=ensure_utc(assignment.start_at),
        end_at=ensure_utc(assignment.end_at),
        break_minutes=assignment.break_minutes,
        is_day_off=assignment.is_day_off,
    )


def validate_employee_schedule(
    db: Session,
    schedule: ShiftSchedule,
    employee: Employee,
    company: Company,
    *,
    exclude_assignment_id: UUID | None = None,
    replacement: ShiftInput | None = None,
) -> ValidationResult:
    query = select(ShiftAssignment).where(
        ShiftAssignment.schedule_id == schedule.id,
        ShiftAssignment.company_id == schedule.company_id,
        ShiftAssignment.employee_id == employee.id,
    )
    if exclude_assignment_id is not None:
        query = query.where(ShiftAssignment.id != exclude_assignment_id)

    assignments = db.scalars(query.order_by(ShiftAssignment.start_at)).all()
    shifts = [assignment_to_shift_input(assignment) for assignment in assignments]
    if replacement is not None:
        shifts.append(replacement)

    regime = resolve_employee_regime(db, employee, company)
    return validate_schedule(
        shifts,
        to_regime_rules(regime),
        restrictions_from_employee(employee),
    )


def validate_employee(
    db: Session,
    schedule: ShiftSchedule,
    employee: Employee,
    company: Company,
    *,
    exclude_assignment_id: UUID | None = None,
    replacement: ShiftInput | None = None,
) -> EmployeeValidation:
    result = validate_employee_schedule(
        db,
        schedule,
        employee,
        company,
        exclude_assignment_id=exclude_assignment_id,
        replacement=replacement,
    )
    return EmployeeValidation(
        employee_id=employee.id,
        employee_name=employee.name,
        is_valid=result.is_valid,
        violations=tuple(result.violations),
    )


def validate_all_employees(
    db: Session,
    schedule: ShiftSchedule,
    company: Company,
) -> list[EmployeeValidation]:
    employees = db.scalars(
        select(Employee)
        .where(
            Employee.company_id == schedule.company_id,
            select(ShiftAssignment.id)
            .where(
                ShiftAssignment.employee_id == Employee.id,
                ShiftAssignment.schedule_id == schedule.id,
                ShiftAssignment.company_id == schedule.company_id,
            )
            .exists(),
        )
        .order_by(Employee.name)
    ).all()
    return [validate_employee(db, schedule, employee, company) for employee in employees]


def has_errors(validations: list[EmployeeValidation]) -> bool:
    return any(not validation.is_valid for validation in validations)

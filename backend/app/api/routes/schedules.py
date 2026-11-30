from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.domain.labor_rules import (
    EmployeeRestrictionsInput,
    RegimeRules,
    ShiftInput,
    validate_schedule,
)
from app.models import Employee, User, WorkRegime
from app.schemas.schedule import (
    ScheduleValidationRequest,
    ScheduleValidationResponse,
    ShiftPreviewInput,
)

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _to_regime_rules(regime: WorkRegime) -> RegimeRules:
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


def _to_shift_inputs(shifts: list[ShiftPreviewInput]) -> tuple[ShiftInput, ...]:
    return tuple(
        ShiftInput(
            id=shift.id,
            start_at=shift.start_at,
            end_at=shift.end_at,
            break_minutes=shift.break_minutes,
            is_day_off=shift.is_day_off,
        )
        for shift in shifts
    )


def _to_python_weekday(day: int) -> int:
    """Converte 0=domingo..6=sábado (Tarefa 3) para 0=segunda..6=domingo."""
    return (day - 1) % 7


def _restrictions_from_employee(employee: Employee) -> EmployeeRestrictionsInput:
    raw_weekdays = (employee.restrictions or {}).get("unavailable_weekdays", [])
    if not isinstance(raw_weekdays, list) or any(
        not isinstance(day, int) or isinstance(day, bool) or day < 0 or day > 6
        for day in raw_weekdays
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Employee restrictions are invalid",
        )

    return EmployeeRestrictionsInput(
        unavailable_weekdays=tuple(_to_python_weekday(day) for day in raw_weekdays)
    )


@router.post("/validate-preview", response_model=ScheduleValidationResponse)
def validate_preview(
    payload: ScheduleValidationRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ScheduleValidationResponse:
    regime = db.scalar(
        select(WorkRegime).where(
            WorkRegime.id == payload.work_regime_id,
            WorkRegime.company_id == current_user.company_id,
        )
    )
    if regime is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work regime not found",
        )

    restrictions: EmployeeRestrictionsInput | None = None
    if payload.employee_id is not None:
        employee = db.scalar(
            select(Employee).where(
                Employee.id == payload.employee_id,
                Employee.company_id == current_user.company_id,
            )
        )
        if employee is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found",
            )
        restrictions = _restrictions_from_employee(employee)

    try:
        result = validate_schedule(
            shifts=_to_shift_inputs(payload.shifts),
            regime=_to_regime_rules(regime),
            restrictions=restrictions,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ScheduleValidationResponse.model_validate(result)


__all__ = ["router"]

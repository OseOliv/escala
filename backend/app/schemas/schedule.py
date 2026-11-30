from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.labor_rules import RuleCode, Severity


class ShiftPreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(default=None, max_length=100)
    start_at: datetime
    end_at: datetime
    break_minutes: int = Field(default=0, ge=0)
    is_day_off: bool = False

    @field_validator("start_at", "end_at")
    @classmethod
    def _require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("datetime must be timezone-aware")
        return value

    @model_validator(mode="after")
    def _validate_interval(self) -> "ShiftPreviewInput":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        gross_minutes = int((self.end_at - self.start_at).total_seconds() // 60)
        if gross_minutes <= 0:
            raise ValueError("shift must last at least one minute")
        if self.break_minutes >= gross_minutes:
            raise ValueError("break_minutes must be less than the shift duration")
        return self


class ScheduleValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    work_regime_id: UUID
    employee_id: UUID | None = None
    shifts: list[ShiftPreviewInput]


class RuleViolationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: RuleCode
    severity: Severity
    legal_reference: str
    message: str
    shift_ids: list[str]
    details: dict[str, Any]


class ScheduleValidationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    is_valid: bool
    violations: list[RuleViolationRead]

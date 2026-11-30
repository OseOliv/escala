from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.time import ensure_utc
from app.models import ScheduleStatus
from app.schemas.schedule import RuleViolationRead


def _utc(value: datetime) -> datetime:
    return ensure_utc(value)


def _utc_optional(value: datetime | None) -> datetime | None:
    return ensure_utc(value) if value is not None else None


UTCDateTime = Annotated[datetime, AfterValidator(_utc)]
UTCDateTimeOptional = Annotated[datetime | None, AfterValidator(_utc_optional)]


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    year: int = Field(ge=2020, le=2100)
    month: int = Field(ge=1, le=12)
    name: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class ShiftAssignmentBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_id: UUID
    start_at: datetime
    end_at: datetime
    break_minutes: int = Field(default=0, ge=0)
    is_day_off: bool = False
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("start_at", "end_at")
    @classmethod
    def _require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("datetime must be timezone-aware")
        return value

    @model_validator(mode="after")
    def _validate_interval(self) -> "ShiftAssignmentBase":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        gross_minutes = int((self.end_at - self.start_at).total_seconds() // 60)
        if gross_minutes <= 0:
            raise ValueError("shift must last at least one minute")
        if self.break_minutes >= gross_minutes:
            raise ValueError("break_minutes must be less than the shift duration")
        return self


class ShiftAssignmentCreate(ShiftAssignmentBase):
    force: bool = False


class ShiftAssignmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_id: UUID | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    break_minutes: int | None = Field(default=None, ge=0)
    is_day_off: bool | None = None
    notes: str | None = Field(default=None, max_length=500)
    force: bool = False

    @field_validator("start_at", "end_at")
    @classmethod
    def _require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("datetime must be timezone-aware")
        return value


class ShiftAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    schedule_id: UUID
    employee_id: UUID
    start_at: UTCDateTime
    end_at: UTCDateTime
    break_minutes: int
    is_day_off: bool
    notes: str | None
    created_at: UTCDateTime
    updated_at: UTCDateTime


class ScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    year: int
    month: int
    name: str | None
    status: ScheduleStatus
    published_at: UTCDateTimeOptional
    published_by_user_id: UUID | None
    created_at: UTCDateTime
    updated_at: UTCDateTime


class EmployeeValidationRead(BaseModel):
    employee_id: UUID
    employee_name: str
    is_valid: bool
    violations: list[RuleViolationRead]


class ScheduleDetailRead(ScheduleRead):
    assignments: list[ShiftAssignmentRead]
    validation: list[EmployeeValidationRead]


class AssignmentMutationResponse(BaseModel):
    assignment: ShiftAssignmentRead
    validation: list[EmployeeValidationRead]
    forced: bool


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    actor_user_id: UUID | None
    entity_type: str
    entity_id: UUID
    action: str
    before_data: dict[str, Any] | None
    after_data: dict[str, Any] | None
    created_at: UTCDateTime

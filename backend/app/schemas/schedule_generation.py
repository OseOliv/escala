from datetime import time
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import ShortNameStr
from app.schemas.schedule_management import ScheduleDetailRead


class ShiftTemplateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortNameStr
    start_time: time
    end_time: time
    break_minutes: int = Field(default=0, ge=0)
    min_headcount: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _validate_duration(self) -> "ShiftTemplateSchema":
        start_minutes = self.start_time.hour * 60 + self.start_time.minute
        end_minutes = self.end_time.hour * 60 + self.end_time.minute
        if end_minutes <= start_minutes:
            end_minutes += 24 * 60
        gross_minutes = end_minutes - start_minutes
        if gross_minutes <= 0:
            raise ValueError("shift template must last at least one minute")
        if self.break_minutes >= gross_minutes:
            raise ValueError("break_minutes must be less than the shift duration")
        return self

    @property
    def gross_minutes(self) -> int:
        start_minutes = self.start_time.hour * 60 + self.start_time.minute
        end_minutes = self.end_time.hour * 60 + self.end_time.minute
        if end_minutes <= start_minutes:
            end_minutes += 24 * 60
        return end_minutes - start_minutes


class ScheduleGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shift_templates: list[ShiftTemplateSchema] = Field(min_length=1)
    employee_ids: list[UUID] | None = None
    replace_existing: bool = True
    include_day_offs: bool = True
    timezone: str = Field(default="America/Sao_Paulo", max_length=64)

    @field_validator("timezone")
    @classmethod
    def _validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("timezone must be a valid IANA timezone") from exc
        return value


class ScheduleGenerateResponse(BaseModel):
    schedule: ScheduleDetailRead
    solver_status: str
    elapsed_ms: float
    generated_count: int
    day_off_count: int
    employee_count: int

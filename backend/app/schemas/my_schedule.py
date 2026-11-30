from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import UTCDateTime, UTCDateTimeOptional


class MySchedulePeriodRead(BaseModel):
    schedule_id: UUID
    year: int
    month: int
    name: str | None
    published_at: UTCDateTimeOptional


class MyEmployeeProfileRead(BaseModel):
    employee_name: str
    department_name: str | None
    job_role_name: str | None
    work_regime_name: str | None


class MyScheduleInfoRead(BaseModel):
    schedule_id: UUID
    year: int
    month: int
    name: str | None
    published_at: UTCDateTimeOptional


class MyAssignmentRead(BaseModel):
    id: UUID
    start_at: UTCDateTime
    end_at: UTCDateTime
    break_minutes: int
    is_day_off: bool
    notes: str | None


class MyMonthSummaryRead(BaseModel):
    work_shifts_count: int
    day_off_count: int
    total_worked_minutes: int


class MyScheduleResponse(BaseModel):
    employee: MyEmployeeProfileRead
    schedule: MyScheduleInfoRead
    assignments: list[MyAssignmentRead]
    summary: MyMonthSummaryRead

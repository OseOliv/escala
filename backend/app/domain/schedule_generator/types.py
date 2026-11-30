"""Contratos do gerador automático de escalas (OR-Tools CP-SAT)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.domain.labor_rules import RegimeRules


class InfeasibleScheduleError(RuntimeError):
    """Não foi possível encontrar uma escala que atenda às restrições."""

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


def _minutes_of_day(value: time) -> int:
    return value.hour * 60 + value.minute


def _template_gross_minutes(start_time: time, end_time: time) -> int:
    start = _minutes_of_day(start_time)
    end = _minutes_of_day(end_time)
    if end <= start:
        end += 24 * 60
    return end - start


@dataclass(frozen=True, slots=True)
class ShiftTemplateInput:
    name: str
    start_time: time
    end_time: time
    break_minutes: int
    min_headcount: int

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        object.__setattr__(self, "name", self.name.strip())
        if not isinstance(self.start_time, time) or not isinstance(self.end_time, time):
            raise ValueError("start_time and end_time must be time values")
        if isinstance(self.break_minutes, bool) or not isinstance(self.break_minutes, int):
            raise ValueError("break_minutes must be an integer")
        if isinstance(self.min_headcount, bool) or not isinstance(self.min_headcount, int):
            raise ValueError("min_headcount must be an integer")
        if self.break_minutes < 0:
            raise ValueError("break_minutes must be >= 0")
        if self.min_headcount < 1:
            raise ValueError("min_headcount must be >= 1")
        if self.break_minutes >= self.gross_minutes:
            raise ValueError("break_minutes must be less than the shift duration")

    @property
    def gross_minutes(self) -> int:
        return _template_gross_minutes(self.start_time, self.end_time)

    @property
    def effective_minutes(self) -> int:
        return self.gross_minutes - self.break_minutes


@dataclass(frozen=True, slots=True)
class EmployeeCandidateInput:
    employee_id: str
    name: str
    regime: RegimeRules
    unavailable_weekdays: tuple[int, ...] = ()
    preferred_shift: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.employee_id, str) or not self.employee_id.strip():
            raise ValueError("employee_id must be a non-empty string")
        object.__setattr__(self, "employee_id", self.employee_id.strip())
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        object.__setattr__(self, "name", self.name.strip())
        if not isinstance(self.regime, RegimeRules):
            raise ValueError("regime must be a RegimeRules instance")
        weekdays = tuple(self.unavailable_weekdays)
        for day in weekdays:
            if isinstance(day, bool) or not isinstance(day, int) or day < 0 or day > 6:
                raise ValueError("unavailable_weekdays must contain integers between 0 and 6")
        object.__setattr__(self, "unavailable_weekdays", tuple(sorted(set(weekdays))))
        if self.preferred_shift is not None:
            if not isinstance(self.preferred_shift, str):
                raise ValueError("preferred_shift must be a string or None")
            cleaned = self.preferred_shift.strip()
            object.__setattr__(self, "preferred_shift", cleaned or None)


@dataclass(frozen=True, slots=True)
class ScheduleGenerationInput:
    year: int
    month: int
    templates: tuple[ShiftTemplateInput, ...]
    employees: tuple[EmployeeCandidateInput, ...]
    timezone_name: str = "America/Sao_Paulo"
    include_day_offs: bool = True
    max_time_seconds: float = 4.0

    def __post_init__(self) -> None:
        if isinstance(self.year, bool) or not isinstance(self.year, int):
            raise ValueError("year must be an integer")
        if not 2020 <= self.year <= 2100:
            raise ValueError("year must be between 2020 and 2100")
        if isinstance(self.month, bool) or not isinstance(self.month, int):
            raise ValueError("month must be an integer")
        if not 1 <= self.month <= 12:
            raise ValueError("month must be between 1 and 12")
        try:
            ZoneInfo(self.timezone_name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("timezone_name must be a valid IANA timezone") from exc
        if not self.templates:
            raise ValueError("templates must not be empty")
        if not self.employees:
            raise ValueError("employees must not be empty")
        employee_ids = [employee.employee_id for employee in self.employees]
        if len(set(employee_ids)) != len(employee_ids):
            raise ValueError("employee_id values must be unique")
        if isinstance(self.max_time_seconds, bool) or not isinstance(
            self.max_time_seconds, (int, float)
        ):
            raise ValueError("max_time_seconds must be a number")
        if self.max_time_seconds <= 0:
            raise ValueError("max_time_seconds must be > 0")

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone_name)


@dataclass(frozen=True, slots=True)
class GeneratedAssignment:
    employee_id: str
    template_name: str
    start_at: datetime
    end_at: datetime
    break_minutes: int
    is_day_off: bool = False

    def __post_init__(self) -> None:
        if not self.employee_id or not self.template_name:
            raise ValueError("employee_id and template_name must be non-empty")
        if self.start_at.tzinfo is None or self.start_at.utcoffset() is None:
            raise ValueError("start_at must be timezone-aware")
        if self.end_at.tzinfo is None or self.end_at.utcoffset() is None:
            raise ValueError("end_at must be timezone-aware")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        if self.break_minutes < 0:
            raise ValueError("break_minutes must be >= 0")


@dataclass(frozen=True, slots=True)
class ScheduleGenerationResult:
    assignments: tuple[GeneratedAssignment, ...]
    solver_status: str
    elapsed_ms: float

    @property
    def generated_count(self) -> int:
        return sum(1 for assignment in self.assignments if not assignment.is_day_off)

    @property
    def day_off_count(self) -> int:
        return sum(1 for assignment in self.assignments if assignment.is_day_off)


__all__ = [
    "EmployeeCandidateInput",
    "GeneratedAssignment",
    "InfeasibleScheduleError",
    "ScheduleGenerationInput",
    "ScheduleGenerationResult",
    "ShiftTemplateInput",
]

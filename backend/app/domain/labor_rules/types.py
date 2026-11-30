"""Tipos e contratos do motor de regras trabalhistas.

Este pacote é puro: não importa SQLAlchemy, FastAPI nem configuração da
aplicação. A camada de API converte os modelos persistidos para estes tipos.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any


class RuleCode(StrEnum):
    """Códigos estáveis das violações emitidas pelo motor."""

    OVERLAPPING_SHIFTS = "OVERLAPPING_SHIFTS"
    MAX_DAILY_HOURS = "MAX_DAILY_HOURS"
    MAX_WEEKLY_HOURS = "MAX_WEEKLY_HOURS"
    MIN_INTERSHIFT_REST = "MIN_INTERSHIFT_REST"
    MIN_INTRAJORNADA_BREAK = "MIN_INTRAJORNADA_BREAK"
    MAX_CONSECUTIVE_WORK_DAYS = "MAX_CONSECUTIVE_WORK_DAYS"
    MIN_DSR = "MIN_DSR"
    UNAVAILABLE_WEEKDAY = "UNAVAILABLE_WEEKDAY"


class Severity(StrEnum):
    ERROR = "ERROR"
    WARNING = "WARNING"


def _ensure_int(
    value: object,
    field_name: str,
    *,
    minimum: int = 0,
    maximum: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{field_name} must be <= {maximum}")
    return value


def _ensure_aware(value: object, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"{field_name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value


def _ensure_decimal(value: object, field_name: str) -> Decimal:
    try:
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} must be a Decimal") from exc
    if not decimal_value.is_finite() or decimal_value <= 0:
        raise ValueError(f"{field_name} must be a finite value greater than zero")
    return decimal_value


@dataclass(frozen=True, slots=True)
class RegimeRules:
    """Parâmetros de jornada usados pelo motor, independentes do banco."""

    name: str
    work_days: int
    off_days: int
    max_daily_hours: Decimal
    max_weekly_hours: Decimal
    min_intershift_hours: int
    min_intrajornada_minutes_over_6h: int
    min_intrajornada_minutes_4h_to_6h: int
    min_dsr_hours: int

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        object.__setattr__(self, "name", self.name.strip())
        _ensure_int(self.work_days, "work_days", minimum=1)
        _ensure_int(self.off_days, "off_days", minimum=0)
        object.__setattr__(
            self,
            "max_daily_hours",
            _ensure_decimal(self.max_daily_hours, "max_daily_hours"),
        )
        object.__setattr__(
            self, "max_weekly_hours", _ensure_decimal(self.max_weekly_hours, "max_weekly_hours")
        )
        _ensure_int(self.min_intershift_hours, "min_intershift_hours", minimum=0)
        _ensure_int(
            self.min_intrajornada_minutes_over_6h,
            "min_intrajornada_minutes_over_6h",
            minimum=0,
            maximum=1440,
        )
        _ensure_int(
            self.min_intrajornada_minutes_4h_to_6h,
            "min_intrajornada_minutes_4h_to_6h",
            minimum=0,
            maximum=1440,
        )
        _ensure_int(self.min_dsr_hours, "min_dsr_hours", minimum=0)


@dataclass(frozen=True, slots=True)
class ShiftInput:
    """Turno individual informado ao motor."""

    start_at: datetime
    end_at: datetime
    break_minutes: int = 0
    is_day_off: bool = False
    id: str | None = None

    def __post_init__(self) -> None:
        _ensure_aware(self.start_at, "start_at")
        _ensure_aware(self.end_at, "end_at")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        _ensure_int(self.break_minutes, "break_minutes", minimum=0)
        if not isinstance(self.is_day_off, bool):
            raise ValueError("is_day_off must be a boolean")
        if self.id is not None:
            if not isinstance(self.id, str):
                raise ValueError("id must be a string or None")
            object.__setattr__(self, "id", self.id.strip() or None)
        if self.break_minutes >= self.gross_minutes:
            raise ValueError("break_minutes must be less than the shift duration")

    @property
    def gross_minutes(self) -> int:
        return int((self.end_at - self.start_at).total_seconds() // 60)

    @property
    def worked_minutes(self) -> int:
        return self.gross_minutes - self.break_minutes


@dataclass(frozen=True, slots=True)
class EmployeeRestrictionsInput:
    """Restrições individuais no padrão Python: 0=segunda ... 6=domingo."""

    unavailable_weekdays: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        weekdays = tuple(self.unavailable_weekdays)
        for day in weekdays:
            _ensure_int(day, "unavailable_weekdays", minimum=0, maximum=6)
        object.__setattr__(self, "unavailable_weekdays", tuple(sorted(set(weekdays))))


@dataclass(frozen=True, slots=True)
class RuleViolation:
    code: RuleCode
    severity: Severity
    legal_reference: str
    message: str
    shift_ids: tuple[str, ...] = ()
    details: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.code, RuleCode):
            object.__setattr__(self, "code", RuleCode(self.code))
        if not isinstance(self.severity, Severity):
            object.__setattr__(self, "severity", Severity(self.severity))
        object.__setattr__(self, "shift_ids", tuple(self.shift_ids))
        object.__setattr__(self, "details", dict(self.details))


@dataclass(frozen=True, slots=True)
class ValidationResult:
    is_valid: bool
    violations: list[RuleViolation] = field(default_factory=list)

    @classmethod
    def from_violations(cls, violations: Iterable[RuleViolation]) -> ValidationResult:
        items = list(violations)
        return cls(
            is_valid=not any(item.severity is Severity.ERROR for item in items),
            violations=items,
        )


__all__ = [
    "EmployeeRestrictionsInput",
    "RegimeRules",
    "RuleCode",
    "RuleViolation",
    "Severity",
    "ShiftInput",
    "ValidationResult",
]

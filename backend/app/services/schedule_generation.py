"""Regras de combinação entre turnos existentes e turnos gerados."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.time import ensure_utc
from app.domain.schedule_generator import GeneratedAssignment
from app.models import ShiftAssignment


def _touched_dates(start_at: datetime, end_at: datetime, timezone: ZoneInfo) -> set[date]:
    start = ensure_utc(start_at).astimezone(timezone)
    end = ensure_utc(end_at).astimezone(timezone)
    first = start.date()
    last = (end - timedelta(microseconds=1)).date()
    dates: set[date] = set()
    current = first
    while current <= last:
        dates.add(current)
        current += timedelta(days=1)
    return dates


def filter_generated_day_offs(
    generated: Iterable[GeneratedAssignment],
    existing: Iterable[ShiftAssignment],
    *,
    timezone_name: str = "America/Sao_Paulo",
) -> tuple[list[GeneratedAssignment], list[tuple[UUID, date]]]:
    """Remove folgas geradas conflitantes e aponta folgas existentes vs turnos gerados.

    As datas são comparadas no fuso da escala, tanto para turnos existentes
    (armazenados em UTC) quanto para os gerados. Retorna
    ``(turnos_filtrados, conflitos)``; conflitos são pares
    ``(employee_id, date)`` em que uma folga existente coincide com um turno
    gerado. Nesse caso o endpoint deve retornar 422 antes de persistir.
    """
    timezone = ZoneInfo(timezone_name)
    generated_list = list(generated)
    existing_work_dates: dict[UUID, set[date]] = defaultdict(set)
    existing_day_off_dates: dict[UUID, set[date]] = defaultdict(set)

    for assignment in existing:
        if assignment.is_day_off:
            existing_day_off_dates[assignment.employee_id].add(
                ensure_utc(assignment.start_at).astimezone(timezone).date()
            )
        else:
            existing_work_dates[assignment.employee_id].update(
                _touched_dates(assignment.start_at, assignment.end_at, timezone)
            )

    generated_work_dates: dict[UUID, set[date]] = defaultdict(set)
    for assignment in generated_list:
        if assignment.is_day_off:
            continue
        employee_id = UUID(assignment.employee_id)
        generated_work_dates[employee_id].update(
            _touched_dates(assignment.start_at, assignment.end_at, timezone)
        )

    conflicts: list[tuple[UUID, date]] = []
    for employee_id, day_off_dates in existing_day_off_dates.items():
        for day in sorted(day_off_dates & generated_work_dates.get(employee_id, set())):
            conflicts.append((employee_id, day))

    filtered: list[GeneratedAssignment] = []
    for assignment in generated_list:
        if assignment.is_day_off:
            employee_id = UUID(assignment.employee_id)
            day = assignment.start_at.astimezone(timezone).date()
            if day in existing_work_dates.get(employee_id, set()):
                continue
            if day in existing_day_off_dates.get(employee_id, set()):
                continue
        filtered.append(assignment)

    return filtered, conflicts


__all__ = ["filter_generated_day_offs"]

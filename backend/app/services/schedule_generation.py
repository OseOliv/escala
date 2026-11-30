"""Regras de combinação entre turnos existentes e turnos gerados."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from uuid import UUID

from app.core.time import ensure_utc
from app.domain.schedule_generator import GeneratedAssignment
from app.models import ShiftAssignment


def _touched_dates(start_at, end_at) -> set[date]:
    first = ensure_utc(start_at).date()
    last = (ensure_utc(end_at) - timedelta(microseconds=1)).date()
    dates: set[date] = set()
    current = first
    while current <= last:
        dates.add(current)
        current += timedelta(days=1)
    return dates


def filter_generated_day_offs(
    generated: Iterable[GeneratedAssignment],
    existing: Iterable[ShiftAssignment],
) -> tuple[list[GeneratedAssignment], list[tuple[UUID, date]]]:
    """Remove folgas geradas conflitantes e aponta folgas existentes vs turnos gerados.

    Retorna ``(turnos_filtrados, conflitos)``. Conflitos são pares
    ``(employee_id, date)`` em que uma folga existente coincide com um turno
    gerado; nesse caso o endpoint deve retornar 422 antes de persistir.
    """
    generated_list = list(generated)
    existing_work_dates: dict[UUID, set[date]] = defaultdict(set)
    existing_day_off_dates: dict[UUID, set[date]] = defaultdict(set)

    for assignment in existing:
        if assignment.is_day_off:
            existing_day_off_dates[assignment.employee_id].add(
                ensure_utc(assignment.start_at).date()
            )
        else:
            existing_work_dates[assignment.employee_id].update(
                _touched_dates(assignment.start_at, assignment.end_at)
            )

    generated_work_dates: dict[UUID, set[date]] = defaultdict(set)
    for assignment in generated_list:
        if assignment.is_day_off:
            continue
        employee_id = UUID(assignment.employee_id)
        generated_work_dates[employee_id].update(
            _touched_dates(assignment.start_at, assignment.end_at)
        )

    conflicts: list[tuple[UUID, date]] = []
    for employee_id, day_off_dates in existing_day_off_dates.items():
        for day in sorted(day_off_dates & generated_work_dates.get(employee_id, set())):
            conflicts.append((employee_id, day))

    filtered: list[GeneratedAssignment] = []
    for assignment in generated_list:
        if assignment.is_day_off:
            employee_id = UUID(assignment.employee_id)
            day = assignment.start_at.date()
            if day in existing_work_dates.get(employee_id, set()):
                continue
            if day in existing_day_off_dates.get(employee_id, set()):
                continue
        filtered.append(assignment)

    return filtered, conflicts


__all__ = ["filter_generated_day_offs"]

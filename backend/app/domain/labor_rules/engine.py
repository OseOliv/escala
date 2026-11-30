"""Motor determinístico de validação de jornada.

O motor recebe turnos já convertidos para tipos puros, ordena-os e aplica as
regras trabalhistas configuradas no regime. Não acessa banco nem relógio.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from itertools import pairwise

from app.domain.labor_rules.types import (
    EmployeeRestrictionsInput,
    RegimeRules,
    RuleCode,
    RuleViolation,
    Severity,
    ShiftInput,
    ValidationResult,
)

_LEGAL_OVERLAP = "CLT, Art. 58"
_LEGAL_DAILY_HOURS = "CF/88, Art. 7º, XIII"
_LEGAL_WEEKLY_HOURS = "CF/88, Art. 7º, XIII"
_LEGAL_INTERSHIFT = "CLT, Art. 66"
_LEGAL_INTRAJORNADA = "CLT, Art. 71"
_LEGAL_CONSECUTIVE_DAYS = "CF/88, Art. 7º, XV / CLT, Art. 67"
_LEGAL_DSR = "CF/88, Art. 7º, XV / CLT, Art. 67"
_LEGAL_RESTRICTION = "Restrição individual"

_WEEKDAY_NAMES = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)


def validate_schedule(
    shifts: Iterable[ShiftInput],
    regime: RegimeRules,
    restrictions: EmployeeRestrictionsInput | None = None,
) -> ValidationResult:
    """Valida uma lista de turnos e devolve as violações encontradas."""
    shift_list = tuple(shifts)
    if not all(isinstance(shift, ShiftInput) for shift in shift_list):
        raise ValueError("shifts must contain only ShiftInput instances")
    if not isinstance(regime, RegimeRules):
        raise ValueError("regime must be a RegimeRules instance")
    if restrictions is not None and not isinstance(restrictions, EmployeeRestrictionsInput):
        raise ValueError("restrictions must be an EmployeeRestrictionsInput instance")

    work_shifts = tuple(
        sorted(
            (shift for shift in shift_list if not shift.is_day_off),
            key=lambda shift: (shift.start_at, shift.end_at),
        )
    )

    violations: list[RuleViolation] = []
    violations.extend(_check_overlaps(work_shifts))
    violations.extend(_check_intrajornada(work_shifts, regime))
    violations.extend(_check_daily_hours(work_shifts, regime))
    violations.extend(_check_weekly_hours(work_shifts, regime))
    violations.extend(_check_intershift(work_shifts, regime))
    violations.extend(_check_consecutive_work_days(work_shifts, regime))
    violations.extend(_check_dsr(work_shifts, regime))
    if restrictions is not None:
        violations.extend(_check_unavailable_weekdays(work_shifts, restrictions))

    return ValidationResult.from_violations(violations)


def _check_overlaps(shifts: tuple[ShiftInput, ...]) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    for index, previous in enumerate(shifts):
        for current in shifts[index + 1 :]:
            if current.start_at >= previous.end_at:
                break
            violations.append(
                RuleViolation(
                    code=RuleCode.OVERLAPPING_SHIFTS,
                    severity=Severity.ERROR,
                    legal_reference=_LEGAL_OVERLAP,
                    message="Dois turnos de trabalho do mesmo colaborador se sobrepõem.",
                    shift_ids=_shift_ids(previous, current),
                    details={
                        "previous_start_at": previous.start_at.isoformat(),
                        "previous_end_at": previous.end_at.isoformat(),
                        "current_start_at": current.start_at.isoformat(),
                        "current_end_at": current.end_at.isoformat(),
                    },
                )
            )
    return violations


def _check_intrajornada(shifts: tuple[ShiftInput, ...], regime: RegimeRules) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    for shift in shifts:
        # A CLT Art. 71 considera a duração total do turno (antes do intervalo)
        # para definir o intervalo obrigatório. As horas efetivas continuam
        # sendo usadas nos limites diário e semanal.
        duration_minutes = shift.gross_minutes
        worked_minutes = shift.worked_minutes
        if duration_minutes > 360:
            required = regime.min_intrajornada_minutes_over_6h
        elif duration_minutes > 240:
            required = regime.min_intrajornada_minutes_4h_to_6h
        else:
            continue

        if shift.break_minutes >= required:
            continue

        violations.append(
            RuleViolation(
                code=RuleCode.MIN_INTRAJORNADA_BREAK,
                severity=Severity.ERROR,
                legal_reference=_LEGAL_INTRAJORNADA,
                message=(
                    f"Turno de {_format_minutes(duration_minutes)} exige intervalo mínimo de "
                    f"{required} min; foram informados {shift.break_minutes} min."
                ),
                shift_ids=_shift_ids(shift),
                details={
                    "duration_minutes": duration_minutes,
                    "worked_minutes": worked_minutes,
                    "break_minutes": shift.break_minutes,
                    "required_break_minutes": required,
                    "start_at": shift.start_at.isoformat(),
                    "end_at": shift.end_at.isoformat(),
                },
            )
        )
    return violations


def _check_daily_hours(shifts: tuple[ShiftInput, ...], regime: RegimeRules) -> list[RuleViolation]:
    violations: list[RuleViolation] = []

    # Um único turno já pode exceder o limite diário, mesmo que a divisão
    # proporcional entre dois dias deixe cada trecho abaixo do limite.
    shifts_over_limit: set[int] = set()
    for shift in shifts:
        worked_minutes = shift.worked_minutes
        worked_hours = Decimal(worked_minutes) / Decimal(60)
        if worked_hours <= regime.max_daily_hours:
            continue

        shifts_over_limit.add(id(shift))
        violations.append(
            RuleViolation(
                code=RuleCode.MAX_DAILY_HOURS,
                severity=Severity.ERROR,
                legal_reference=_LEGAL_DAILY_HOURS,
                message=(
                    f"Turno de {_hours_text(worked_minutes)} efetivas excede o limite diário "
                    f"de {regime.max_daily_hours}h."
                ),
                shift_ids=_shift_ids(shift),
                details={
                    "scope": "shift",
                    "start_at": shift.start_at.isoformat(),
                    "end_at": shift.end_at.isoformat(),
                    "worked_minutes": worked_minutes,
                    "worked_hours": _hours_text(worked_minutes),
                    "max_daily_hours": str(regime.max_daily_hours),
                },
            )
        )

    by_date: dict[date, list[tuple[ShiftInput, int]]] = defaultdict(list)
    for shift in shifts:
        for work_date, _gross_minutes, effective_minutes in _split_shift_minutes(shift):
            by_date[work_date].append((shift, effective_minutes))

    for work_date in sorted(by_date):
        entries = by_date[work_date]
        if any(id(shift) in shifts_over_limit for shift, _ in entries):
            continue

        worked_minutes = sum(effective_minutes for _, effective_minutes in entries)
        worked_hours = Decimal(worked_minutes) / Decimal(60)
        if worked_hours <= regime.max_daily_hours:
            continue

        violations.append(
            RuleViolation(
                code=RuleCode.MAX_DAILY_HOURS,
                severity=Severity.ERROR,
                legal_reference=_LEGAL_DAILY_HOURS,
                message=(
                    f"Em {work_date.isoformat()}, {_hours_text(worked_minutes)} trabalhadas "
                    f"excedem o limite diário de {regime.max_daily_hours}h."
                ),
                shift_ids=_unique_shift_ids(
                    shift for shift, effective_minutes in entries if effective_minutes > 0
                ),
                details={
                    "scope": "day",
                    "date": work_date.isoformat(),
                    "worked_minutes": worked_minutes,
                    "worked_hours": _hours_text(worked_minutes),
                    "max_daily_hours": str(regime.max_daily_hours),
                },
            )
        )
    return violations


def _check_weekly_hours(shifts: tuple[ShiftInput, ...], regime: RegimeRules) -> list[RuleViolation]:
    by_week: dict[tuple[int, int], list[tuple[ShiftInput, int]]] = defaultdict(list)
    for shift in shifts:
        for work_date, _gross_minutes, effective_minutes in _split_shift_minutes(shift):
            iso_date = work_date.isocalendar()
            by_week[(iso_date.year, iso_date.week)].append((shift, effective_minutes))

    violations: list[RuleViolation] = []
    for iso_year, iso_week in sorted(by_week):
        entries = by_week[(iso_year, iso_week)]
        worked_minutes = sum(effective_minutes for _, effective_minutes in entries)
        worked_hours = Decimal(worked_minutes) / Decimal(60)
        if worked_hours <= regime.max_weekly_hours:
            continue

        violations.append(
            RuleViolation(
                code=RuleCode.MAX_WEEKLY_HOURS,
                severity=Severity.ERROR,
                legal_reference=_LEGAL_WEEKLY_HOURS,
                message=(
                    f"Na semana ISO {iso_year}-W{iso_week:02d}, "
                    f"{_hours_text(worked_minutes)} trabalhadas excedem o limite semanal de "
                    f"{regime.max_weekly_hours}h."
                ),
                shift_ids=_unique_shift_ids(
                    shift for shift, effective_minutes in entries if effective_minutes > 0
                ),
                details={
                    "iso_year": iso_year,
                    "iso_week": iso_week,
                    "worked_minutes": worked_minutes,
                    "worked_hours": _hours_text(worked_minutes),
                    "max_weekly_hours": str(regime.max_weekly_hours),
                },
            )
        )
    return violations


def _check_intershift(shifts: tuple[ShiftInput, ...], regime: RegimeRules) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    required_minutes = regime.min_intershift_hours * 60

    for previous, current in pairwise(shifts):
        if current.start_at < previous.end_at:
            continue

        rest_minutes = int((current.start_at - previous.end_at).total_seconds() // 60)
        if rest_minutes >= required_minutes:
            continue

        violations.append(
            RuleViolation(
                code=RuleCode.MIN_INTERSHIFT_REST,
                severity=Severity.ERROR,
                legal_reference=_LEGAL_INTERSHIFT,
                message=(
                    f"Intervalo entre os turnos de {_hours_text(rest_minutes)} é inferior ao "
                    f"mínimo de {regime.min_intershift_hours}h."
                ),
                shift_ids=_shift_ids(previous, current),
                details={
                    "rest_minutes": rest_minutes,
                    "rest_hours": _hours_text(rest_minutes),
                    "min_intershift_hours": regime.min_intershift_hours,
                    "previous_end_at": previous.end_at.isoformat(),
                    "current_start_at": current.start_at.isoformat(),
                },
            )
        )
    return violations


def _check_consecutive_work_days(
    shifts: tuple[ShiftInput, ...], regime: RegimeRules
) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    for run in _consecutive_runs(shifts):
        if len(run) <= regime.work_days:
            continue

        run_dates = set(run)
        run_shifts = [shift for shift in shifts if shift.start_at.date() in run_dates]
        violations.append(
            RuleViolation(
                code=RuleCode.MAX_CONSECUTIVE_WORK_DAYS,
                severity=Severity.ERROR,
                legal_reference=_LEGAL_CONSECUTIVE_DAYS,
                message=(
                    f"Sequência de {len(run)} dias consecutivos de trabalho excede o máximo "
                    f"de {regime.work_days} dia(s) do regime {regime.name}."
                ),
                shift_ids=_shift_ids(*run_shifts),
                details={
                    "start_date": run[0].isoformat(),
                    "end_date": run[-1].isoformat(),
                    "consecutive_days": len(run),
                    "max_work_days": regime.work_days,
                },
            )
        )
    return violations


def _check_dsr(shifts: tuple[ShiftInput, ...], regime: RegimeRules) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    required_rest = timedelta(hours=regime.min_dsr_hours)

    for run in _consecutive_runs(shifts):
        if len(run) < 7:
            continue

        for start_index in range(len(run) - 6):
            window = run[start_index : start_index + 7]
            window_dates = set(window)
            window_shifts = [shift for shift in shifts if shift.start_at.date() in window_dates]
            if _has_rest_gap(window_shifts, required_rest):
                continue

            violations.append(
                RuleViolation(
                    code=RuleCode.MIN_DSR,
                    severity=Severity.ERROR,
                    legal_reference=_LEGAL_DSR,
                    message=(
                        f"Janela de 7 dias consecutivos de trabalho sem pausa de pelo menos "
                        f"{regime.min_dsr_hours}h entre turnos ou dia inteiro livre."
                    ),
                    shift_ids=_shift_ids(*window_shifts),
                    details={
                        "window_start": window[0].isoformat(),
                        "window_end": window[-1].isoformat(),
                        "consecutive_work_days": len(window),
                        "min_dsr_hours": regime.min_dsr_hours,
                    },
                )
            )
    return violations


def _check_unavailable_weekdays(
    shifts: tuple[ShiftInput, ...],
    restrictions: EmployeeRestrictionsInput,
) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    for shift in shifts:
        conflicting_dates = [
            (work_date, work_date.weekday())
            for work_date, _gross_minutes, _effective_minutes in _split_shift_minutes(shift)
            if work_date.weekday() in restrictions.unavailable_weekdays
        ]
        if not conflicting_dates:
            continue

        first_date, first_weekday = conflicting_dates[0]
        violations.append(
            RuleViolation(
                code=RuleCode.UNAVAILABLE_WEEKDAY,
                severity=Severity.WARNING,
                legal_reference=_LEGAL_RESTRICTION,
                message=(
                    f"Turno em {_WEEKDAY_NAMES[first_weekday]} ({first_date.isoformat()}) "
                    "conflita com a indisponibilidade informada pelo colaborador."
                ),
                shift_ids=_shift_ids(shift),
                details={
                    "weekday": first_weekday,
                    "weekday_name": _WEEKDAY_NAMES[first_weekday],
                    "date": first_date.isoformat(),
                    "weekdays": sorted({weekday for _, weekday in conflicting_dates}),
                    "dates": sorted({work_date.isoformat() for work_date, _ in conflicting_dates}),
                    "unavailable_weekdays": list(restrictions.unavailable_weekdays),
                },
            )
        )
    return violations


def _consecutive_runs(shifts: tuple[ShiftInput, ...]) -> list[list[date]]:
    work_dates = sorted({shift.start_at.date() for shift in shifts})
    if not work_dates:
        return []

    runs: list[list[date]] = [[work_dates[0]]]
    for current in work_dates[1:]:
        if current == runs[-1][-1] + timedelta(days=1):
            runs[-1].append(current)
        else:
            runs.append([current])
    return runs


def _split_shift_minutes(shift: ShiftInput) -> list[tuple[date, int, int]]:
    """Divide um turno em dias locais, rateando o intervalo proporcionalmente.

    Devolve ``(data, minutos_brutos, minutos_efetivos)``. O intervalo é
    distribuído na proporção da duração de cada segmento, e o último segmento
    absorve arredondamentos para preservar o total efetivo do turno.
    """
    gross_minutes = shift.gross_minutes
    worked_minutes = shift.worked_minutes
    if gross_minutes <= 0:
        return []

    start = shift.start_at
    end = shift.end_at.astimezone(start.tzinfo)
    segments: list[tuple[date, int, int]] = []
    cursor = start
    cumulative_gross = 0
    cumulative_effective = 0

    while cursor < end:
        next_midnight = datetime.combine(
            cursor.date() + timedelta(days=1),
            time.min,
            tzinfo=start.tzinfo,
        )
        segment_end = min(end, next_midnight)
        segment_gross = int((segment_end - cursor).total_seconds() // 60)
        if segment_gross > 0:
            cumulative_gross += segment_gross
            new_cumulative_effective = (cumulative_gross * worked_minutes) // gross_minutes
            segment_effective = new_cumulative_effective - cumulative_effective
            cumulative_effective = new_cumulative_effective
            segments.append((cursor.date(), segment_gross, segment_effective))
        cursor = segment_end

    if segments and cumulative_effective != worked_minutes:
        segment_date, segment_gross, segment_effective = segments[-1]
        segments[-1] = (
            segment_date,
            segment_gross,
            segment_effective + (worked_minutes - cumulative_effective),
        )

    return segments


def _has_rest_gap(shifts: list[ShiftInput], required_rest: timedelta) -> bool:
    for previous, current in pairwise(shifts):
        if current.start_at >= previous.end_at:
            rest = current.start_at - previous.end_at
            if rest >= required_rest:
                return True
    return False


def _shift_ids(*shifts: ShiftInput) -> tuple[str, ...]:
    return tuple(shift.id for shift in shifts if shift.id is not None)


def _unique_shift_ids(shifts: Iterable[ShiftInput]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(shift.id for shift in shifts if shift.id is not None))


def _hours_text(minutes: int) -> str:
    hours = (Decimal(minutes) / Decimal(60)).quantize(Decimal("0.01"))
    return f"{hours}h"


def _format_minutes(minutes: int) -> str:
    return f"{minutes // 60}h{minutes % 60:02d}"

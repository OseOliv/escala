"""Gerador automático de escalas com OR-Tools CP-SAT.

O módulo é puro: recebe candidatos, regimes e templates, monta o modelo CP-SAT,
pós-valida o resultado com o motor da Tarefa 4 e devolve os turnos gerados.
"""

from __future__ import annotations

import calendar
import time as time_module
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ortools.sat.python import cp_model

from app.domain.labor_rules import (
    EmployeeRestrictionsInput,
    Severity,
    ShiftInput,
    validate_schedule,
)
from app.domain.schedule_generator.types import (
    GeneratedAssignment,
    InfeasibleScheduleError,
    ScheduleGenerationInput,
    ScheduleGenerationResult,
    ShiftTemplateInput,
)

_DAY_OFF_TEMPLATE = "Folga (DSR)"


def generate_schedule(
    generation_input: ScheduleGenerationInput,
) -> ScheduleGenerationResult:
    """Gera uma escala mensal viável e valida cada colaborador com a Tarefa 4."""
    started_at = time_module.perf_counter()
    dates = _month_dates(generation_input.year, generation_input.month)
    timezone = generation_input.timezone

    model = cp_model.CpModel()
    variables: dict[tuple[int, int, int], cp_model.IntVar] = {}
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]] = defaultdict(list)
    employee_totals: list[list[cp_model.IntVar]] = [[] for _ in generation_input.employees]

    for employee_index, employee in enumerate(generation_input.employees):
        for day_index, day in enumerate(dates):
            if day.weekday() in employee.unavailable_weekdays:
                continue
            for template_index, template in enumerate(generation_input.templates):
                if not _template_is_eligible(template, employee.regime):
                    continue
                start_at, end_at = _template_datetimes(template, day, timezone)
                touched_weekday = (end_at - timedelta(microseconds=1)).weekday()
                if touched_weekday in employee.unavailable_weekdays:
                    continue
                variable = model.NewBoolVar(f"x_{employee_index}_{day_index}_{template_index}")
                variables[(employee_index, day_index, template_index)] = variable
                variables_by_day[(employee_index, day_index)].append((template_index, variable))
                employee_totals[employee_index].append(variable)

    _add_at_most_one_per_day(model, variables_by_day, generation_input, dates)
    _add_coverage(model, variables_by_day, generation_input, dates)
    _add_daily_split_constraints(
        model,
        variables_by_day,
        generation_input,
        dates,
        timezone,
    )
    _add_intershift_constraints(
        model,
        variables_by_day,
        generation_input,
        dates,
        timezone,
    )
    _add_weekly_constraints(
        model,
        variables_by_day,
        generation_input,
        dates,
        timezone,
    )
    _add_consecutive_days_constraints(
        model,
        variables_by_day,
        generation_input,
        dates,
    )
    _add_objective(model, variables, employee_totals, generation_input)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(generation_input.max_time_seconds)
    solver.parameters.num_search_workers = 8
    solver.parameters.random_seed = 0
    status = solver.Solve(model)
    status_name = solver.StatusName(status)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise InfeasibleScheduleError(
            _infeasible_message(status_name),
            details={"solver_status": status_name},
        )

    assignments: list[GeneratedAssignment] = []
    for (employee_index, day_index, template_index), variable in variables.items():
        if not solver.Value(variable):
            continue
        employee = generation_input.employees[employee_index]
        template = generation_input.templates[template_index]
        start_at, end_at = _template_datetimes(template, dates[day_index], timezone)
        assignments.append(
            GeneratedAssignment(
                employee_id=employee.employee_id,
                template_name=template.name,
                start_at=start_at,
                end_at=end_at,
                break_minutes=template.break_minutes,
                is_day_off=False,
            )
        )

    assignments.sort(key=lambda item: (item.employee_id, item.start_at))
    _post_validate(assignments, generation_input)

    if generation_input.include_day_offs:
        assignments = _with_day_offs(assignments, generation_input, dates, timezone)

    elapsed_ms = round((time_module.perf_counter() - started_at) * 1000, 2)
    return ScheduleGenerationResult(
        assignments=tuple(assignments),
        solver_status=status_name,
        elapsed_ms=elapsed_ms,
    )


def _month_dates(year: int, month: int) -> list[date]:
    days_in_month = calendar.monthrange(year, month)[1]
    return [date(year, month, day) for day in range(1, days_in_month + 1)]


def _template_datetimes(
    template: ShiftTemplateInput,
    day: date,
    timezone: ZoneInfo,
) -> tuple[datetime, datetime]:
    start_at = datetime.combine(day, template.start_time, tzinfo=timezone)
    end_day = day + timedelta(days=1) if template.end_time <= template.start_time else day
    end_at = datetime.combine(end_day, template.end_time, tzinfo=timezone)
    return start_at, end_at


def _template_is_eligible(template: ShiftTemplateInput, regime) -> bool:
    if template.effective_minutes > int(regime.max_daily_hours * 60):
        return False
    required_break = _required_intrajornada(template.gross_minutes, regime)
    return template.break_minutes >= required_break


def _required_intrajornada(gross_minutes: int, regime) -> int:
    if gross_minutes > 360:
        return regime.min_intrajornada_minutes_over_6h
    if gross_minutes > 240:
        return regime.min_intrajornada_minutes_4h_to_6h
    return 0


def _effective_split(
    template: ShiftTemplateInput,
    day: date,
    timezone: ZoneInfo,
) -> list[tuple[date, int]]:
    start_at, end_at = _template_datetimes(template, day, timezone)
    gross_minutes = template.gross_minutes
    worked_minutes = template.effective_minutes
    if gross_minutes <= 0:
        return []

    next_midnight = datetime.combine(
        day + timedelta(days=1),
        time.min,
        tzinfo=timezone,
    )
    segments: list[tuple[date, int]] = []
    if start_at < next_midnight:
        segment_end = min(end_at, next_midnight)
        segment_gross = int((segment_end - start_at).total_seconds() // 60)
        if segment_gross > 0:
            segments.append((start_at.date(), segment_gross))
    if end_at > next_midnight:
        segment_gross = int((end_at - next_midnight).total_seconds() // 60)
        if segment_gross > 0:
            segments.append((next_midnight.date(), segment_gross))

    if not segments:
        return []

    result: list[tuple[date, int]] = []
    cumulative_gross = 0
    cumulative_effective = 0
    for segment_date, segment_gross in segments:
        cumulative_gross += segment_gross
        new_cumulative = (cumulative_gross * worked_minutes) // gross_minutes
        result.append((segment_date, new_cumulative - cumulative_effective))
        cumulative_effective = new_cumulative
    if cumulative_effective != worked_minutes:
        segment_date, segment_effective = result[-1]
        result[-1] = (
            segment_date,
            segment_effective + worked_minutes - cumulative_effective,
        )
    return result


def _effective_minutes_on_date(
    template: ShiftTemplateInput,
    day: date,
    timezone: ZoneInfo,
    target_date: date,
) -> int:
    return sum(
        minutes
        for segment_date, minutes in _effective_split(template, day, timezone)
        if segment_date == target_date
    )


def _week_contributions(
    template: ShiftTemplateInput,
    day: date,
    timezone: ZoneInfo,
) -> dict[tuple[int, int], int]:
    contributions: dict[tuple[int, int], int] = defaultdict(int)
    for segment_date, minutes in _effective_split(template, day, timezone):
        iso = segment_date.isocalendar()
        contributions[(iso.year, iso.week)] += minutes
    return contributions


def _rest_minutes(
    first: ShiftTemplateInput,
    first_day: date,
    second: ShiftTemplateInput,
    second_day: date,
    timezone: ZoneInfo,
) -> int:
    _, first_end = _template_datetimes(first, first_day, timezone)
    second_start, _ = _template_datetimes(second, second_day, timezone)
    return int((second_start - first_end).total_seconds() // 60)


def _add_at_most_one_per_day(
    model: cp_model.CpModel,
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
) -> None:
    for employee_index, _employee in enumerate(generation_input.employees):
        for day_index, _day in enumerate(dates):
            entries = variables_by_day.get((employee_index, day_index), [])
            if len(entries) > 1:
                model.Add(sum(variable for _, variable in entries) <= 1)


def _add_coverage(
    model: cp_model.CpModel,
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
) -> None:
    for day_index, day in enumerate(dates):
        for template_index, template in enumerate(generation_input.templates):
            eligible = [
                variable
                for employee_index, _employee in enumerate(generation_input.employees)
                for variable_template_index, variable in variables_by_day.get(
                    (employee_index, day_index), []
                )
                if variable_template_index == template_index
            ]
            if len(eligible) < template.min_headcount:
                raise InfeasibleScheduleError(
                    (
                        f"Cobertura inviável para o template '{template.name}' em "
                        f"{day.strftime('%d/%m/%Y')}: {len(eligible)} colaborador(es) "
                        f"elegível(is), mínimo de {template.min_headcount}."
                    ),
                    details={
                        "template": template.name,
                        "date": day.isoformat(),
                        "eligible": len(eligible),
                        "min_headcount": template.min_headcount,
                    },
                )
            model.Add(sum(eligible) >= template.min_headcount)


def _add_daily_split_constraints(
    model: cp_model.CpModel,
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
    timezone: ZoneInfo,
) -> None:
    for employee_index, employee in enumerate(generation_input.employees):
        max_daily_minutes = int(employee.regime.max_daily_hours * 60)
        for day_index in range(len(dates) - 1):
            previous_entries = variables_by_day.get((employee_index, day_index), [])
            current_entries = variables_by_day.get((employee_index, day_index + 1), [])
            for previous_template_index, previous_variable in previous_entries:
                previous_template = generation_input.templates[previous_template_index]
                spillover = _effective_minutes_on_date(
                    previous_template,
                    dates[day_index],
                    timezone,
                    dates[day_index + 1],
                )
                if spillover <= 0:
                    continue
                for current_template_index, current_variable in current_entries:
                    current_template = generation_input.templates[current_template_index]
                    current_minutes = _effective_minutes_on_date(
                        current_template,
                        dates[day_index + 1],
                        timezone,
                        dates[day_index + 1],
                    )
                    if spillover + current_minutes > max_daily_minutes:
                        model.Add(previous_variable + current_variable <= 1)


def _add_intershift_constraints(
    model: cp_model.CpModel,
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
    timezone: ZoneInfo,
) -> None:
    for employee_index, employee in enumerate(generation_input.employees):
        required_minutes = employee.regime.min_intershift_hours * 60
        max_gap_days = min(
            employee.regime.min_intershift_hours // 24 + 2,
            len(dates),
        )
        for first_day_index in range(len(dates)):
            first_entries = variables_by_day.get((employee_index, first_day_index), [])
            if not first_entries:
                continue
            for gap in range(1, max_gap_days + 1):
                second_day_index = first_day_index + gap
                if second_day_index >= len(dates):
                    break
                second_entries = variables_by_day.get((employee_index, second_day_index), [])
                for first_template_index, first_variable in first_entries:
                    first_template = generation_input.templates[first_template_index]
                    for second_template_index, second_variable in second_entries:
                        second_template = generation_input.templates[second_template_index]
                        rest = _rest_minutes(
                            first_template,
                            dates[first_day_index],
                            second_template,
                            dates[second_day_index],
                            timezone,
                        )
                        if rest < required_minutes:
                            model.Add(first_variable + second_variable <= 1)


def _add_weekly_constraints(
    model: cp_model.CpModel,
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
    timezone: ZoneInfo,
) -> None:
    for employee_index, employee in enumerate(generation_input.employees):
        max_weekly_minutes = int(employee.regime.max_weekly_hours * 60)
        by_week: dict[tuple[int, int], list[tuple[cp_model.IntVar, int]]] = defaultdict(list)
        for day_index, day in enumerate(dates):
            for template_index, variable in variables_by_day.get((employee_index, day_index), []):
                template = generation_input.templates[template_index]
                for week, minutes in _week_contributions(template, day, timezone).items():
                    by_week[week].append((variable, minutes))
        for entries in by_week.values():
            model.Add(
                sum(variable * minutes for variable, minutes in entries) <= max_weekly_minutes
            )


def _add_consecutive_days_constraints(
    model: cp_model.CpModel,
    variables_by_day: dict[tuple[int, int], list[tuple[int, cp_model.IntVar]]],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
) -> None:
    for employee_index, employee in enumerate(generation_input.employees):
        window_size = employee.regime.work_days + 1
        if window_size > len(dates):
            continue
        for start_index in range(len(dates) - window_size + 1):
            window_variables = [
                variable
                for day_index in range(start_index, start_index + window_size)
                for _template_index, variable in variables_by_day.get(
                    (employee_index, day_index), []
                )
            ]
            if window_variables:
                model.Add(sum(window_variables) <= employee.regime.work_days)


def _add_objective(
    model: cp_model.CpModel,
    variables: dict[tuple[int, int, int], cp_model.IntVar],
    employee_totals: list[list[cp_model.IntVar]],
    generation_input: ScheduleGenerationInput,
) -> None:
    total_variables = []
    max_total = max((len(entries) for entries in employee_totals), default=0)
    for employee_index, _employee in enumerate(generation_input.employees):
        total = model.NewIntVar(
            0,
            len(employee_totals[employee_index]),
            f"total_{employee_index}",
        )
        model.Add(total == sum(employee_totals[employee_index]))
        total_variables.append(total)

    max_shifts = model.NewIntVar(0, max_total, "max_shifts")
    min_shifts = model.NewIntVar(0, max_total, "min_shifts")
    for total in total_variables:
        model.Add(max_shifts >= total)
        model.Add(min_shifts <= total)

    total_assignments = model.NewIntVar(0, len(variables), "total_assignments")
    model.Add(total_assignments == sum(total_variables))

    preferred_terms = []
    for (employee_index, _day_index, template_index), variable in variables.items():
        employee = generation_input.employees[employee_index]
        if employee.preferred_shift is None:
            continue
        template = generation_input.templates[template_index]
        if template.name.casefold() == employee.preferred_shift.casefold():
            preferred_terms.append(variable)

    preferred_count = model.NewIntVar(0, len(preferred_terms), "preferred_count")
    model.Add(preferred_count == sum(preferred_terms))
    model.Minimize(total_assignments * 10_000 + (max_shifts - min_shifts) * 100 - preferred_count)


def _post_validate(
    assignments: list[GeneratedAssignment],
    generation_input: ScheduleGenerationInput,
) -> None:
    by_employee: dict[str, list[GeneratedAssignment]] = defaultdict(list)
    for assignment in assignments:
        if not assignment.is_day_off:
            by_employee[assignment.employee_id].append(assignment)

    for employee in generation_input.employees:
        employee_assignments = by_employee.get(employee.employee_id, [])
        shifts = [
            ShiftInput(
                id=f"{assignment.employee_id}-{assignment.start_at.date().isoformat()}",
                start_at=assignment.start_at,
                end_at=assignment.end_at,
                break_minutes=assignment.break_minutes,
            )
            for assignment in employee_assignments
        ]
        result = validate_schedule(
            shifts,
            employee.regime,
            EmployeeRestrictionsInput(unavailable_weekdays=employee.unavailable_weekdays),
        )
        errors = [
            violation for violation in result.violations if violation.severity is Severity.ERROR
        ]
        if errors:
            raise InfeasibleScheduleError(
                (
                    "A solução gerada não passou na validação trabalhista do "
                    f"colaborador {employee.name}."
                ),
                details={
                    "employee_id": employee.employee_id,
                    "violations": [
                        {
                            "code": violation.code.value,
                            "legal_reference": violation.legal_reference,
                            "message": violation.message,
                        }
                        for violation in errors
                    ],
                },
            )


def _with_day_offs(
    assignments: list[GeneratedAssignment],
    generation_input: ScheduleGenerationInput,
    dates: list[date],
    timezone: ZoneInfo,
) -> list[GeneratedAssignment]:
    worked_dates: dict[str, set[date]] = defaultdict(set)
    for assignment in assignments:
        if assignment.is_day_off:
            continue
        first = assignment.start_at.date()
        last = (assignment.end_at - timedelta(microseconds=1)).date()
        current = first
        while current <= last:
            worked_dates[assignment.employee_id].add(current)
            current += timedelta(days=1)

    day_offs: list[GeneratedAssignment] = []
    for employee in generation_input.employees:
        for day in dates:
            if day in worked_dates[employee.employee_id]:
                continue
            day_offs.append(
                GeneratedAssignment(
                    employee_id=employee.employee_id,
                    template_name=_DAY_OFF_TEMPLATE,
                    start_at=datetime.combine(day, time.min, tzinfo=timezone),
                    end_at=datetime.combine(
                        day,
                        time(23, 59),
                        tzinfo=timezone,
                    ),
                    break_minutes=0,
                    is_day_off=True,
                )
            )

    return sorted(
        [*assignments, *day_offs],
        key=lambda item: (item.employee_id, item.start_at),
    )


def _infeasible_message(status_name: str) -> str:
    return (
        "Não foi possível gerar uma escala viável com os templates, colaboradores "
        "e restrições informados. Verifique a cobertura mínima, indisponibilidades, "
        "limites de jornada e o tempo do solver. "
        f"Status: {status_name}."
    )


__all__ = ["generate_schedule"]

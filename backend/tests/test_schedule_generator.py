import time as time_module
from collections import defaultdict
from datetime import date, time
from decimal import Decimal

import pytest

from app.domain.labor_rules import (
    EmployeeRestrictionsInput,
    RegimeRules,
    Severity,
    ShiftInput,
    validate_schedule,
)
from app.domain.schedule_generator import (
    EmployeeCandidateInput,
    InfeasibleScheduleError,
    ScheduleGenerationInput,
    ShiftTemplateInput,
    generate_schedule,
)


def make_regime(
    *,
    name: str = "5x2",
    work_days: int = 5,
    off_days: int = 2,
    max_daily_hours: str = "8.00",
    max_weekly_hours: str = "40.00",
    min_intershift_hours: int = 11,
) -> RegimeRules:
    return RegimeRules(
        name=name,
        work_days=work_days,
        off_days=off_days,
        max_daily_hours=Decimal(max_daily_hours),
        max_weekly_hours=Decimal(max_weekly_hours),
        min_intershift_hours=min_intershift_hours,
        min_intrajornada_minutes_over_6h=60,
        min_intrajornada_minutes_4h_to_6h=15,
        min_dsr_hours=24,
    )


def make_employee(
    employee_id: str,
    *,
    name: str | None = None,
    regime: RegimeRules | None = None,
    unavailable_weekdays: tuple[int, ...] = (),
    preferred_shift: str | None = None,
) -> EmployeeCandidateInput:
    return EmployeeCandidateInput(
        employee_id=employee_id,
        name=name or f"Colaborador {employee_id}",
        regime=regime or make_regime(),
        unavailable_weekdays=unavailable_weekdays,
        preferred_shift=preferred_shift,
    )


def make_template(
    *,
    name: str = "Manhã",
    start_time: time = time(8, 0),
    end_time: time = time(17, 0),
    break_minutes: int = 60,
    min_headcount: int = 1,
) -> ShiftTemplateInput:
    return ShiftTemplateInput(
        name=name,
        start_time=start_time,
        end_time=end_time,
        break_minutes=break_minutes,
        min_headcount=min_headcount,
    )


def month_dates(year: int = 2026, month: int = 1) -> list[date]:
    from calendar import monthrange

    return [date(year, month, day) for day in range(1, monthrange(year, month)[1] + 1)]


def assert_coverage(result, dates: list[date], templates: list[ShiftTemplateInput]) -> None:
    coverage: dict[tuple[date, str], int] = defaultdict(int)
    for assignment in result.assignments:
        if not assignment.is_day_off:
            coverage[(assignment.start_at.date(), assignment.template_name)] += 1
    for day in dates:
        for template in templates:
            assert coverage[(day, template.name)] >= template.min_headcount


def assert_no_errors(result, employees: list[EmployeeCandidateInput]) -> None:
    by_employee: dict[str, list] = defaultdict(list)
    for assignment in result.assignments:
        if not assignment.is_day_off:
            by_employee[assignment.employee_id].append(assignment)

    for employee in employees:
        shifts = [
            ShiftInput(
                id=f"{employee.employee_id}-{assignment.start_at.date().isoformat()}",
                start_at=assignment.start_at,
                end_at=assignment.end_at,
                break_minutes=assignment.break_minutes,
            )
            for assignment in by_employee[employee.employee_id]
        ]
        validation = validate_schedule(
            shifts,
            employee.regime,
            EmployeeRestrictionsInput(unavailable_weekdays=employee.unavailable_weekdays),
        )
        errors = [
            violation for violation in validation.violations if violation.severity is Severity.ERROR
        ]
        assert not errors, (employee.employee_id, errors)


def test_generates_valid_5x2_schedule() -> None:
    employees = [make_employee(f"e{index}") for index in range(7)]
    templates = [make_template()]
    dates = month_dates()

    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=False,
        )
    )

    assert result.solver_status in {"OPTIMAL", "FEASIBLE"}
    assert result.generated_count == len(dates)
    assert_coverage(result, dates, templates)
    assert_no_errors(result, employees)


def test_generates_valid_6x1_schedule() -> None:
    regime = make_regime(
        name="6x1",
        work_days=6,
        off_days=1,
        max_daily_hours="8.00",
        max_weekly_hours="44.00",
    )
    employees = [make_employee(f"e{index}", regime=regime) for index in range(7)]
    templates = [
        make_template(
            name="6x1",
            start_time=time(8, 0),
            end_time=time(16, 0),
            break_minutes=60,
        )
    ]
    dates = month_dates()

    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=False,
        )
    )

    assert result.solver_status in {"OPTIMAL", "FEASIBLE"}
    assert_coverage(result, dates, templates)
    assert_no_errors(result, employees)


def test_generates_valid_12x36_night_schedule() -> None:
    regime = make_regime(
        name="12x36",
        work_days=1,
        off_days=1,
        max_daily_hours="12.00",
        max_weekly_hours="48.00",
        min_intershift_hours=36,
    )
    employees = [make_employee("e0", regime=regime), make_employee("e1", regime=regime)]
    templates = [
        make_template(
            name="Plantão",
            start_time=time(20, 0),
            end_time=time(8, 0),
            break_minutes=60,
        )
    ]
    dates = month_dates()

    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=False,
        )
    )

    assert result.solver_status in {"OPTIMAL", "FEASIBLE"}
    assert_coverage(result, dates, templates)
    assert_no_errors(result, employees)

    for employee in employees:
        work_dates = sorted(
            assignment.start_at.date()
            for assignment in result.assignments
            if assignment.employee_id == employee.employee_id and not assignment.is_day_off
        )
        assert all(
            (current - previous).days >= 2
            for previous, current in zip(work_dates, work_dates[1:], strict=False)
        )


def test_respects_unavailable_weekdays() -> None:
    employees = [
        make_employee("e0", unavailable_weekdays=(0,)),
        *[make_employee(f"e{index}") for index in range(1, 4)],
    ]
    templates = [make_template()]
    dates = month_dates()

    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=False,
        )
    )

    e0_dates = [
        assignment.start_at.date()
        for assignment in result.assignments
        if assignment.employee_id == "e0" and not assignment.is_day_off
    ]
    assert e0_dates
    assert all(day.weekday() != 0 for day in e0_dates)
    assert_coverage(result, dates, templates)
    assert_no_errors(result, employees)


def test_prioritizes_preferred_shift() -> None:
    employees = [
        make_employee("e0", preferred_shift="Manhã"),
        *[make_employee(f"e{index}") for index in range(1, 4)],
    ]
    templates = [
        make_template(name="Manhã"),
        make_template(name="Tarde", start_time=time(13, 0), end_time=time(22, 0)),
    ]

    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=False,
        )
    )

    assert any(
        assignment.employee_id == "e0"
        and assignment.template_name == "Manhã"
        and not assignment.is_day_off
        for assignment in result.assignments
    )


def test_include_day_offs_covers_days_without_work() -> None:
    employees = [make_employee(f"e{index}") for index in range(7)]
    templates = [make_template()]
    dates = month_dates()

    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=True,
        )
    )

    assert result.day_off_count > 0
    assert result.generated_count + result.day_off_count == len(employees) * len(dates)
    for employee in employees:
        work_dates = {
            assignment.start_at.date()
            for assignment in result.assignments
            if assignment.employee_id == employee.employee_id and not assignment.is_day_off
        }
        day_off_dates = {
            assignment.start_at.date()
            for assignment in result.assignments
            if assignment.employee_id == employee.employee_id and assignment.is_day_off
        }
        assert work_dates.isdisjoint(day_off_dates)


def test_infeasible_schedule_raises_domain_error() -> None:
    employees = [make_employee("e0")]
    templates = [make_template()]

    with pytest.raises(InfeasibleScheduleError):
        generate_schedule(
            ScheduleGenerationInput(
                year=2026,
                month=1,
                templates=tuple(templates),
                employees=tuple(employees),
                include_day_offs=False,
            )
        )


def test_infeasible_coverage_raises_clear_error() -> None:
    employees = [make_employee("e0")]
    templates = [make_template(min_headcount=2)]

    with pytest.raises(InfeasibleScheduleError, match="Cobertura inviável"):
        generate_schedule(
            ScheduleGenerationInput(
                year=2026,
                month=1,
                templates=tuple(templates),
                employees=tuple(employees),
                include_day_offs=False,
            )
        )


def test_benchmark_200_employees_under_five_seconds() -> None:
    employees = [make_employee(f"e{index}") for index in range(200)]
    templates = [make_template()]
    dates = month_dates()

    started = time_module.perf_counter()
    result = generate_schedule(
        ScheduleGenerationInput(
            year=2026,
            month=1,
            templates=tuple(templates),
            employees=tuple(employees),
            include_day_offs=False,
            max_time_seconds=4.0,
        )
    )
    elapsed = time_module.perf_counter() - started

    assert elapsed < 5.0
    assert result.elapsed_ms < 5000
    assert result.generated_count == len(dates)
    assert_coverage(result, dates, templates)
    assert result.solver_status in {"OPTIMAL", "FEASIBLE"}

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.labor_rules import (
    EmployeeRestrictionsInput,
    RegimeRules,
    RuleCode,
    Severity,
    ShiftInput,
    validate_schedule,
)


def at(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def make_shift(
    start: datetime,
    *,
    hours: int | None = None,
    minutes: int | None = None,
    break_minutes: int = 0,
    shift_id: str | None = None,
    is_day_off: bool = False,
) -> ShiftInput:
    if hours is not None and minutes is not None:
        raise ValueError("Use hours ou minutes, não ambos")
    duration = timedelta(hours=hours or 0, minutes=minutes or 0)
    return ShiftInput(
        start_at=start,
        end_at=start + duration,
        break_minutes=break_minutes,
        is_day_off=is_day_off,
        id=shift_id,
    )


def make_regime(**overrides) -> RegimeRules:
    values = {
        "name": "5x2",
        "work_days": 5,
        "off_days": 2,
        "max_daily_hours": Decimal("8.00"),
        "max_weekly_hours": Decimal("40.00"),
        "min_intershift_hours": 11,
        "min_intrajornada_minutes_over_6h": 60,
        "min_intrajornada_minutes_4h_to_6h": 15,
        "min_dsr_hours": 24,
    }
    values.update(overrides)
    return RegimeRules(**values)


def codes(result) -> set[RuleCode]:
    return {violation.code for violation in result.violations}


def test_5x2_valid_week() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index, 8), hours=9, break_minutes=60, shift_id=f"d{index}")
        for index in range(5)
    ]

    result = validate_schedule(shifts, make_regime())

    assert result.is_valid is True
    assert result.violations == []


def test_6x1_valid_week_with_44_hours() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index, 8), hours=9, break_minutes=60, shift_id=f"d{index}")
        for index in range(5)
    ]
    shifts.append(make_shift(at(2026, 1, 10, 8), hours=4, shift_id="sat"))

    result = validate_schedule(
        shifts,
        make_regime(name="6x1", work_days=6, off_days=1, max_weekly_hours=Decimal("44.00")),
    )

    assert result.is_valid is True
    assert result.violations == []


def test_12x36_valid_week_with_four_shifts() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index * 2, 8), hours=12, break_minutes=60, shift_id=f"p{index}")
        for index in range(4)
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            name="12x36",
            work_days=1,
            off_days=1,
            max_daily_hours=Decimal("12.00"),
            max_weekly_hours=Decimal("48.00"),
            min_intershift_hours=36,
        ),
    )

    assert result.is_valid is True
    assert result.violations == []


def test_12x36_week_with_48_effective_hours_is_valid() -> None:
    # Cada plantão tem 12h efetivas + 1h de intervalo; o ciclo desliza 1h por
    # dia para preservar exatamente 36h de interjornada.
    shifts = [
        make_shift(
            at(2026, 1, 5 + index * 2, 8 + index), hours=13, break_minutes=60, shift_id=f"p{index}"
        )
        for index in range(4)
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            name="12x36",
            work_days=1,
            off_days=1,
            max_daily_hours=Decimal("12.00"),
            max_weekly_hours=Decimal("48.00"),
            min_intershift_hours=36,
        ),
    )

    assert result.is_valid is True
    assert result.violations == []


def test_intershift_violation_across_midnight() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 22), hours=8, break_minutes=60, shift_id="night-1"),
        make_shift(at(2026, 1, 6, 16), hours=8, break_minutes=60, shift_id="night-2"),
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            max_daily_hours=Decimal("24.00"),
            max_weekly_hours=Decimal("100.00"),
            work_days=31,
        ),
    )

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MIN_INTERSHIFT_REST}
    violation = result.violations[0]
    assert violation.severity is Severity.ERROR
    assert violation.legal_reference == "CLT, Art. 66"
    assert violation.details["rest_minutes"] == 600
    assert violation.shift_ids == ("night-1", "night-2")


def test_intershift_eleven_hours_is_valid_across_midnight() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 22), hours=8, break_minutes=60, shift_id="night-1"),
        make_shift(at(2026, 1, 6, 17), hours=8, break_minutes=60, shift_id="night-2"),
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            max_daily_hours=Decimal("24.00"),
            max_weekly_hours=Decimal("100.00"),
            work_days=31,
        ),
    )

    assert result.is_valid is True
    assert result.violations == []


def test_daily_hours_are_split_across_midnight() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 22), hours=8, break_minutes=60, shift_id="night-1"),
        make_shift(at(2026, 1, 6, 18), hours=8, break_minutes=60, shift_id="night-2"),
    ]

    result = validate_schedule(shifts, make_regime())

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MAX_DAILY_HOURS}
    violation = result.violations[0]
    assert violation.details["scope"] == "day"
    assert violation.details["date"] == "2026-01-06"
    assert violation.details["worked_minutes"] == 630
    assert set(violation.shift_ids) == {"night-1", "night-2"}


@pytest.mark.parametrize(
    ("duration_minutes", "break_minutes", "expect_violation"),
    [
        (240, 0, False),
        (241, 14, True),
        (241, 15, False),
        (360, 15, False),
        (361, 59, True),
        (361, 60, False),
    ],
)
def test_intrajornada_boundaries(
    duration_minutes: int,
    break_minutes: int,
    expect_violation: bool,
) -> None:
    shift = make_shift(
        at(2026, 1, 5, 8),
        minutes=duration_minutes,
        break_minutes=break_minutes,
    )

    result = validate_schedule([shift], make_regime())

    assert (RuleCode.MIN_INTRAJORNADA_BREAK in codes(result)) is expect_violation


def test_overlapping_shifts_are_rejected() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 8), hours=2, shift_id="a"),
        make_shift(at(2026, 1, 5, 9), hours=2, shift_id="b"),
    ]

    result = validate_schedule(shifts, make_regime())

    assert result.is_valid is False
    assert codes(result) == {RuleCode.OVERLAPPING_SHIFTS}
    assert result.violations[0].shift_ids == ("a", "b")


def test_daily_hours_limit() -> None:
    shift = make_shift(at(2026, 1, 5, 8), hours=11, break_minutes=60, shift_id="long")

    result = validate_schedule([shift], make_regime())

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MAX_DAILY_HOURS}
    assert result.violations[0].details["scope"] == "shift"
    assert result.violations[0].details["worked_minutes"] == 600


def test_single_long_night_shift_exceeds_daily_limit() -> None:
    shift = make_shift(at(2026, 1, 5, 20), hours=10, break_minutes=60, shift_id="night-long")

    result = validate_schedule([shift], make_regime())

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MAX_DAILY_HOURS}
    violation = result.violations[0]
    assert violation.details["scope"] == "shift"
    assert violation.details["worked_minutes"] == 540
    assert violation.shift_ids == ("night-long",)


def test_single_long_12x36_night_shift_exceeds_daily_limit() -> None:
    shift = make_shift(at(2026, 1, 5, 20), hours=14, break_minutes=60, shift_id="plantao-longo")

    result = validate_schedule(
        [shift],
        make_regime(
            name="12x36",
            work_days=1,
            off_days=1,
            max_daily_hours=Decimal("12.00"),
            max_weekly_hours=Decimal("48.00"),
            min_intershift_hours=36,
        ),
    )

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MAX_DAILY_HOURS}
    violation = result.violations[0]
    assert violation.details["scope"] == "shift"
    assert violation.details["worked_minutes"] == 780
    assert violation.shift_ids == ("plantao-longo",)


def test_weekly_hours_limit() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 8), hours=7, break_minutes=60, shift_id="mon"),
        make_shift(at(2026, 1, 7, 8), hours=7, break_minutes=60, shift_id="wed"),
    ]

    result = validate_schedule(shifts, make_regime(max_weekly_hours=Decimal("10.00")))

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MAX_WEEKLY_HOURS}
    assert result.violations[0].details["worked_minutes"] == 720


def test_weekly_hours_are_split_across_iso_week() -> None:
    shifts = [
        make_shift(at(2026, 1, 4, 22), hours=8, break_minutes=60, shift_id="sun"),
        *[
            make_shift(
                at(2026, 1, 5 + index, 18),
                hours=8,
                break_minutes=60,
                shift_id=f"d{index}",
            )
            for index in range(5)
        ],
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            max_daily_hours=Decimal("24.00"),
            max_weekly_hours=Decimal("35.00"),
            work_days=31,
        ),
    )

    assert result.is_valid is False
    assert codes(result) == {RuleCode.MAX_WEEKLY_HOURS}
    violation = result.violations[0]
    assert violation.details["iso_year"] == 2026
    assert violation.details["iso_week"] == 2
    assert violation.details["worked_minutes"] == 2415
    assert violation.details["worked_hours"] == "40.25h"


def test_consecutive_work_days_5x2() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index, 8), hours=9, break_minutes=60, shift_id=f"d{index}")
        for index in range(6)
    ]

    result = validate_schedule(shifts, make_regime(max_weekly_hours=Decimal("100.00")))

    assert result.is_valid is False
    assert RuleCode.MAX_CONSECUTIVE_WORK_DAYS in codes(result)
    assert result.violations[0].details["consecutive_days"] == 6


def test_consecutive_work_days_6x1() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index, 8), hours=9, break_minutes=60, shift_id=f"d{index}")
        for index in range(7)
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            name="6x1",
            work_days=6,
            off_days=1,
            max_weekly_hours=Decimal("100.00"),
        ),
    )

    assert RuleCode.MAX_CONSECUTIVE_WORK_DAYS in codes(result)
    assert RuleCode.MIN_DSR in codes(result)


def test_consecutive_work_days_12x36() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 8), hours=13, break_minutes=60, shift_id="p0"),
        make_shift(at(2026, 1, 6, 8), hours=13, break_minutes=60, shift_id="p1"),
    ]

    result = validate_schedule(
        shifts,
        make_regime(
            name="12x36",
            work_days=1,
            off_days=1,
            max_daily_hours=Decimal("12.00"),
            max_weekly_hours=Decimal("48.00"),
            min_intershift_hours=36,
        ),
    )

    assert RuleCode.MAX_CONSECUTIVE_WORK_DAYS in codes(result)
    assert RuleCode.MIN_INTERSHIFT_REST in codes(result)


def test_dsr_violation_after_seven_consecutive_days() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index, 8), hours=9, break_minutes=60, shift_id=f"d{index}")
        for index in range(7)
    ]

    result = validate_schedule(
        shifts,
        make_regime(work_days=31, max_weekly_hours=Decimal("100.00")),
    )

    assert codes(result) == {RuleCode.MIN_DSR}
    assert result.violations[0].details["consecutive_work_days"] == 7


def test_dsr_is_satisfied_by_24_hour_gap_between_shifts() -> None:
    shifts = [
        make_shift(at(2026, 1, 5 + index, index), hours=1, shift_id=f"d{index}")
        for index in range(7)
    ]

    result = validate_schedule(
        shifts,
        make_regime(work_days=31, max_weekly_hours=Decimal("100.00")),
    )

    assert result.is_valid is True
    assert result.violations == []


def test_unavailable_weekday_is_a_warning_and_does_not_invalidate() -> None:
    shift = make_shift(at(2026, 1, 5, 8), hours=9, break_minutes=60, shift_id="mon")

    result = validate_schedule(
        [shift],
        make_regime(),
        EmployeeRestrictionsInput(unavailable_weekdays=(0,)),
    )

    assert result.is_valid is True
    assert len(result.violations) == 1
    violation = result.violations[0]
    assert violation.code is RuleCode.UNAVAILABLE_WEEKDAY
    assert violation.severity is Severity.WARNING
    assert violation.legal_reference == "Restrição individual"
    assert violation.details["weekday"] == 0


def test_unavailable_weekday_checks_days_touched_by_shift() -> None:
    shift = make_shift(at(2026, 1, 4, 22), hours=8, break_minutes=60, shift_id="sun-night")

    result = validate_schedule(
        [shift],
        make_regime(),
        EmployeeRestrictionsInput(unavailable_weekdays=(0,)),
    )

    assert result.is_valid is True
    assert len(result.violations) == 1
    violation = result.violations[0]
    assert violation.code is RuleCode.UNAVAILABLE_WEEKDAY
    assert violation.details["weekday"] == 0
    assert violation.details["date"] == "2026-01-05"
    assert violation.details["dates"] == ["2026-01-05"]
    assert violation.details["weekdays"] == [0]


def test_day_off_shift_is_ignored_by_work_rules() -> None:
    shifts = [
        make_shift(at(2026, 1, 5, 8), hours=9, break_minutes=60, shift_id="work"),
        make_shift(at(2026, 1, 5, 9), hours=1, shift_id="off", is_day_off=True),
    ]

    result = validate_schedule(shifts, make_regime())

    assert result.is_valid is True
    assert result.violations == []


def test_naive_start_and_end_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        ShiftInput(
            start_at=datetime(2026, 1, 5, 8),
            end_at=datetime(2026, 1, 5, 17),
        )

    with pytest.raises(ValueError, match="timezone-aware"):
        ShiftInput(
            start_at=at(2026, 1, 5, 8),
            end_at=datetime(2026, 1, 5, 17),
        )


def test_invalid_interval_and_break_are_rejected() -> None:
    with pytest.raises(ValueError, match="end_at must be after start_at"):
        ShiftInput(start_at=at(2026, 1, 5, 8), end_at=at(2026, 1, 5, 8))

    with pytest.raises(ValueError, match="break_minutes must be less"):
        ShiftInput(
            start_at=at(2026, 1, 5, 8),
            end_at=at(2026, 1, 5, 9),
            break_minutes=60,
        )

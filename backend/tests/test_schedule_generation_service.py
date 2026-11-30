from datetime import UTC, date, datetime, timedelta, timezone
from uuid import UUID

from app.domain.schedule_generator import GeneratedAssignment
from app.models import ShiftAssignment
from app.services.schedule_generation import filter_generated_day_offs

EMPLOYEE_ID = UUID("11111111-1111-4111-8111-111111111111")
COMPANY_ID = UUID("22222222-2222-4222-8222-222222222222")
SCHEDULE_ID = UUID("33333333-3333-4333-8333-333333333333")
BRT = timezone(timedelta(hours=-3))


def existing_assignment(
    *,
    start_at: datetime,
    end_at: datetime,
    is_day_off: bool = False,
) -> ShiftAssignment:
    return ShiftAssignment(
        company_id=COMPANY_ID,
        schedule_id=SCHEDULE_ID,
        employee_id=EMPLOYEE_ID,
        start_at=start_at,
        end_at=end_at,
        break_minutes=0 if is_day_off else 60,
        is_day_off=is_day_off,
    )


def generated_day_off(day: date, tz=UTC) -> GeneratedAssignment:
    return GeneratedAssignment(
        employee_id=str(EMPLOYEE_ID),
        template_name="Folga (DSR)",
        start_at=datetime(day.year, day.month, day.day, 0, 0, tzinfo=tz),
        end_at=datetime(day.year, day.month, day.day, 23, 59, tzinfo=tz),
        break_minutes=0,
        is_day_off=True,
    )


def generated_work(start_at: datetime, end_at: datetime) -> GeneratedAssignment:
    return GeneratedAssignment(
        employee_id=str(EMPLOYEE_ID),
        template_name="Manhã",
        start_at=start_at,
        end_at=end_at,
        break_minutes=60,
        is_day_off=False,
    )


def test_generated_day_off_is_filtered_when_existing_work_touches_date() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 4, 8, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 4, 17, 0, tzinfo=UTC),
    )

    filtered, conflicts = filter_generated_day_offs(
        [generated_day_off(date(2026, 1, 4))],
        [existing],
        timezone_name="UTC",
    )

    assert filtered == []
    assert conflicts == []


def test_generated_day_off_is_filtered_by_night_shift_spillover() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 4, 22, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 5, 6, 0, tzinfo=UTC),
    )

    filtered, conflicts = filter_generated_day_offs(
        [generated_day_off(date(2026, 1, 5))],
        [existing],
        timezone_name="UTC",
    )

    assert filtered == []
    assert conflicts == []


def test_existing_day_off_conflicts_with_generated_work_on_same_day() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 4, 0, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 4, 23, 59, tzinfo=UTC),
        is_day_off=True,
    )
    work = generated_work(
        datetime(2026, 1, 4, 8, 0, tzinfo=UTC),
        datetime(2026, 1, 4, 17, 0, tzinfo=UTC),
    )

    filtered, conflicts = filter_generated_day_offs([work], [existing], timezone_name="UTC")

    assert filtered == [work]
    assert conflicts == [(EMPLOYEE_ID, date(2026, 1, 4))]


def test_existing_day_off_conflicts_with_generated_night_shift_spillover() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 5, 0, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 5, 23, 59, tzinfo=UTC),
        is_day_off=True,
    )
    work = generated_work(
        datetime(2026, 1, 4, 22, 0, tzinfo=UTC),
        datetime(2026, 1, 5, 6, 0, tzinfo=UTC),
    )

    _, conflicts = filter_generated_day_offs([work], [existing], timezone_name="UTC")

    assert conflicts == [(EMPLOYEE_ID, date(2026, 1, 5))]


def test_generated_day_off_is_filtered_when_existing_day_off_already_exists() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 4, 0, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 4, 23, 59, tzinfo=UTC),
        is_day_off=True,
    )

    filtered, conflicts = filter_generated_day_offs(
        [generated_day_off(date(2026, 1, 4))],
        [existing],
        timezone_name="UTC",
    )

    assert filtered == []
    assert conflicts == []


def test_generated_day_off_is_kept_without_existing_conflict() -> None:
    day_off = generated_day_off(date(2026, 1, 4))

    filtered, conflicts = filter_generated_day_offs([day_off], [], timezone_name="UTC")

    assert filtered == [day_off]
    assert conflicts == []


def test_brt_night_work_filters_day_off_on_start_and_next_day() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 4, 22, 0, tzinfo=BRT),
        end_at=datetime(2026, 1, 5, 6, 0, tzinfo=BRT),
    )

    filtered, conflicts = filter_generated_day_offs(
        [
            generated_day_off(date(2026, 1, 4), tz=BRT),
            generated_day_off(date(2026, 1, 5), tz=BRT),
        ],
        [existing],
        timezone_name="America/Sao_Paulo",
    )

    assert filtered == []
    assert conflicts == []


def test_brt_existing_day_off_conflicts_with_generated_night_work() -> None:
    existing = existing_assignment(
        start_at=datetime(2026, 1, 4, 0, 0, tzinfo=BRT),
        end_at=datetime(2026, 1, 4, 23, 59, tzinfo=BRT),
        is_day_off=True,
    )
    work = generated_work(
        datetime(2026, 1, 4, 22, 0, tzinfo=BRT),
        datetime(2026, 1, 5, 6, 0, tzinfo=BRT),
    )

    _, conflicts = filter_generated_day_offs(
        [work],
        [existing],
        timezone_name="America/Sao_Paulo",
    )

    assert conflicts == [(EMPLOYEE_ID, date(2026, 1, 4))]

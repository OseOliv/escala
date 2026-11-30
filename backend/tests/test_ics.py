from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.domain.ics import IcsShift, escape_ics_text, render_calendar

FIXED_STAMP = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
BRT = timezone(timedelta(hours=-3))


def render(shifts: list[IcsShift]) -> str:
    return render_calendar(shifts, dtstamp=FIXED_STAMP)


def test_calendar_headers_and_line_endings() -> None:
    content = render([])

    assert content.startswith("BEGIN:VCALENDAR\r\n")
    assert "VERSION:2.0\r\n" in content
    assert "PRODID:-//Escala//Portal do Colaborador//PT-BR\r\n" in content
    assert "CALSCALE:GREGORIAN\r\n" in content
    assert content.endswith("END:VCALENDAR\r\n")
    assert "\n" not in content.replace("\r\n", "")


def test_work_event_converts_to_utc_and_uses_deterministic_uid() -> None:
    shift = IcsShift(
        assignment_id="assignment-1",
        start_at=datetime(2026, 1, 5, 8, 0, tzinfo=BRT),
        end_at=datetime(2026, 1, 5, 17, 0, tzinfo=BRT),
        break_minutes=60,
        notes="Levar crachá",
    )

    content = render([shift])

    assert "BEGIN:VEVENT\r\n" in content
    assert "UID:assignment-1@escala\r\n" in content
    assert "DTSTAMP:20260101T120000Z\r\n" in content
    assert "DTSTART:20260105T110000Z\r\n" in content
    assert "DTEND:20260105T200000Z\r\n" in content
    assert "SUMMARY:Turno de trabalho\r\n" in content
    assert "DESCRIPTION:Intervalo: 60 min\\nObservações: Levar crachá\r\n" in content
    assert "END:VEVENT\r\n" in content


def test_day_off_is_an_all_day_event() -> None:
    shift = IcsShift(
        assignment_id="day-off-1",
        start_at=datetime(2026, 1, 4, 0, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 4, 23, 59, tzinfo=UTC),
        is_day_off=True,
        notes="DSR",
    )

    content = render([shift])

    assert "DTSTART;VALUE=DATE:20260104\r\n" in content
    assert "DTEND;VALUE=DATE:20260105\r\n" in content
    assert "SUMMARY:Folga (DSR)\r\n" in content
    assert "DESCRIPTION:Observações: DSR\r\n" in content


def test_text_escaping_blocks_crlf_property_injection() -> None:
    notes = "A\\B; C, D\r\nBEGIN:VALARM\nX"
    shift = IcsShift(
        assignment_id="assignment-2",
        start_at=datetime(2026, 1, 5, 8, 0, tzinfo=UTC),
        end_at=datetime(2026, 1, 5, 17, 0, tzinfo=UTC),
        break_minutes=60,
        notes=notes,
    )

    content = render([shift])

    assert "\r\nBEGIN:VALARM" not in content
    assert "\\nBEGIN:VALARM" in content
    assert "A\\\\B\\; C\\, D\\nBEGIN:VALARM\\nX" in content
    assert escape_ics_text("a;b,c\\d\r\nx") == "a\\;b\\,c\\\\d\\nx"


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        IcsShift(
            assignment_id="assignment-3",
            start_at=datetime(2026, 1, 5, 8),
            end_at=datetime(2026, 1, 5, 17),
        )

"""Gerador iCalendar (RFC 5545) para a escala do colaborador.

Módulo puro: não importa SQLAlchemy, FastAPI nem configuração da aplicação.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True, slots=True)
class IcsShift:
    assignment_id: str
    start_at: datetime
    end_at: datetime
    break_minutes: int = 0
    is_day_off: bool = False
    notes: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.assignment_id, str) or not self.assignment_id.strip():
            raise ValueError("assignment_id must be a non-empty string")
        _ensure_aware(self.start_at, "start_at")
        _ensure_aware(self.end_at, "end_at")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        if isinstance(self.break_minutes, bool) or not isinstance(self.break_minutes, int):
            raise ValueError("break_minutes must be an integer")
        if self.break_minutes < 0:
            raise ValueError("break_minutes must be >= 0")
        if not self.is_day_off:
            gross_minutes = int((self.end_at - self.start_at).total_seconds() // 60)
            if self.break_minutes >= gross_minutes:
                raise ValueError("break_minutes must be less than the shift duration")


def _ensure_aware(value: object, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"{field_name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value


def escape_ics_text(value: str) -> str:
    """Escapa texto de propriedade iCalendar e neutraliza injeção de CRLF."""
    if not isinstance(value, str):
        raise ValueError("value must be a string")
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\r", "\\n")
        .replace("\n", "\\n")
    )


def render_calendar(
    shifts: Iterable[IcsShift],
    *,
    dtstamp: datetime | None = None,
) -> str:
    """Renderiza um VCALENDAR com um VEVENT por turno/folga."""
    stamp = _ensure_aware(dtstamp or datetime.now(UTC), "dtstamp").astimezone(UTC)
    stamp_text = _format_utc(stamp)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Escala//Portal do Colaborador//PT-BR",
        "CALSCALE:GREGORIAN",
    ]
    for shift in shifts:
        lines.extend(_event_lines(shift, stamp_text))
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _event_lines(shift: IcsShift, stamp_text: str) -> list[str]:
    uid = f"{escape_ics_text(shift.assignment_id)}@escala"
    if shift.is_day_off:
        start_date = shift.start_at.date()
        end_date = start_date + timedelta(days=1)
        lines = [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{stamp_text}",
            f"DTSTART;VALUE=DATE:{start_date.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{end_date.strftime('%Y%m%d')}",
            "SUMMARY:Folga (DSR)",
        ]
        if shift.notes:
            lines.append(f"DESCRIPTION:{escape_ics_text(f'Observações: {shift.notes}')}")
        lines.append("END:VEVENT")
        return lines

    description = f"Intervalo: {shift.break_minutes} min"
    if shift.notes:
        description += f"\nObservações: {shift.notes}"

    return [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp_text}",
        f"DTSTART:{_format_utc(shift.start_at)}",
        f"DTEND:{_format_utc(shift.end_at)}",
        "SUMMARY:Turno de trabalho",
        f"DESCRIPTION:{escape_ics_text(description)}",
        "END:VEVENT",
    ]


def _format_utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


__all__ = ["IcsShift", "escape_ics_text", "render_calendar"]

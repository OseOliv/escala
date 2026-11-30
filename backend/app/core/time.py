from datetime import UTC, datetime


def ensure_utc(value: datetime) -> datetime:
    """Normaliza datetimes do banco para UTC, inclusive no SQLite sem timezone."""
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)

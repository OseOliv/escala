from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from app.core.time import ensure_utc

NameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
ShortNameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


def _utc(value: datetime) -> datetime:
    return ensure_utc(value)


def _utc_optional(value: datetime | None) -> datetime | None:
    return ensure_utc(value) if value is not None else None


UTCDateTime = Annotated[datetime, AfterValidator(_utc)]
UTCDateTimeOptional = Annotated[datetime | None, AfterValidator(_utc_optional)]

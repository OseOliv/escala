from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import normalize_http_url, safe_http_url
from app.schemas.common import NameStr, ShortNameStr


class DepartmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr


class DepartmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    name: str


class JobRoleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr


class JobRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr


class JobRoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    name: str


class WorkRegimeBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortNameStr
    work_days: int = Field(ge=1, le=31)
    off_days: int = Field(ge=0, le=31)
    max_daily_hours: Decimal = Field(gt=0, le=24, max_digits=4, decimal_places=2)
    max_weekly_hours: Decimal = Field(gt=0, le=99.99, max_digits=4, decimal_places=2)
    min_intershift_hours: int = Field(default=11, ge=0, le=168)
    min_intrajornada_minutes_over_6h: int = Field(default=60, ge=0, le=1440)
    min_intrajornada_minutes_4h_to_6h: int = Field(default=15, ge=0, le=1440)
    min_dsr_hours: int = Field(default=24, ge=0, le=168)
    legal_source_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)
    is_active: bool = True

    @field_validator("legal_source_url", mode="before")
    @classmethod
    def _validate_legal_source_url(cls, value: str | None) -> str | None:
        return normalize_http_url(value)


class WorkRegimeCreate(WorkRegimeBase):
    pass


class WorkRegimeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortNameStr | None = None
    work_days: int | None = Field(default=None, ge=1, le=31)
    off_days: int | None = Field(default=None, ge=0, le=31)
    max_daily_hours: Decimal | None = Field(
        default=None, gt=0, le=24, max_digits=4, decimal_places=2
    )
    max_weekly_hours: Decimal | None = Field(
        default=None, gt=0, le=99.99, max_digits=4, decimal_places=2
    )
    min_intershift_hours: int | None = Field(default=None, ge=0, le=168)
    min_intrajornada_minutes_over_6h: int | None = Field(default=None, ge=0, le=1440)
    min_intrajornada_minutes_4h_to_6h: int | None = Field(default=None, ge=0, le=1440)
    min_dsr_hours: int | None = Field(default=None, ge=0, le=168)
    legal_source_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("legal_source_url", mode="before")
    @classmethod
    def _validate_legal_source_url(cls, value: str | None) -> str | None:
        return normalize_http_url(value)


class WorkRegimeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    name: str
    work_days: int
    off_days: int
    max_daily_hours: Decimal
    max_weekly_hours: Decimal
    min_intershift_hours: int
    min_intrajornada_minutes_over_6h: int
    min_intrajornada_minutes_4h_to_6h: int
    min_dsr_hours: int
    legal_source_url: str | None
    notes: str | None
    is_active: bool

    @field_validator("legal_source_url", mode="before")
    @classmethod
    def _sanitize_legal_source_url(cls, value: str | None) -> str | None:
        return safe_http_url(value)

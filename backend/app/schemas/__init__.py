from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from app.core.validators import normalize_cnpj
from app.models import UserRole

NameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    cnpj: str | None
    default_work_regime: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    name: str
    email: EmailStr
    role: UserRole
    is_active: bool


class RegisterCompanyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: NameStr
    cnpj: str | None = Field(default=None, max_length=18)
    admin_name: NameStr
    admin_email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("cnpj", mode="before")
    @classmethod
    def _validate_cnpj(cls, value: str | None) -> str | None:
        return normalize_cnpj(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class RegisterCompanyResponse(TokenResponse):
    company: CompanyRead


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.EMPLOYEE

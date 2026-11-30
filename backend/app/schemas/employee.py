from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import normalize_cpf
from app.models import ContractType
from app.schemas.common import NameStr


class Restrictions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preferred_shift: str | None = Field(default=None, max_length=50)
    unavailable_weekdays: list[int] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("unavailable_weekdays")
    @classmethod
    def _validate_weekdays(cls, value: list[int]) -> list[int]:
        if any(day < 0 or day > 6 for day in value):
            raise ValueError("Weekdays must be between 0 and 6")
        return sorted(set(value))


class EmployeeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr
    registration_code: str | None = Field(default=None, max_length=50)
    cpf: str | None = Field(default=None, max_length=14)
    contract_type: ContractType = ContractType.CLT
    department_id: UUID | None = None
    job_role_id: UUID | None = None
    work_regime_id: UUID | None = None
    user_id: UUID | None = None
    restrictions: Restrictions = Field(default_factory=Restrictions)
    is_active: bool = True

    @field_validator("cpf", mode="before")
    @classmethod
    def _validate_cpf(cls, value: str | None) -> str | None:
        return normalize_cpf(value)


class EmployeeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr | None = None
    registration_code: str | None = Field(default=None, max_length=50)
    cpf: str | None = Field(default=None, max_length=14)
    contract_type: ContractType | None = None
    department_id: UUID | None = None
    job_role_id: UUID | None = None
    work_regime_id: UUID | None = None
    user_id: UUID | None = None
    restrictions: Restrictions | None = None
    is_active: bool | None = None

    @field_validator("cpf", mode="before")
    @classmethod
    def _validate_cpf(cls, value: str | None) -> str | None:
        return normalize_cpf(value)


class EmployeeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    user_id: UUID | None
    name: str
    registration_code: str | None
    cpf_masked: str | None
    contract_type: ContractType
    department_id: UUID | None
    job_role_id: UUID | None
    work_regime_id: UUID | None
    restrictions: Restrictions
    is_active: bool

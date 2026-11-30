from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.validators import mask_cpf


class ContractType(StrEnum):
    CLT = "CLT"
    INTERN = "INTERN"
    APPRENTICE = "APPRENTICE"
    OTHER = "OTHER"


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (UniqueConstraint("company_id", "cpf", name="uq_employees_company_cpf"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    registration_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    cpf: Mapped[str | None] = mapped_column(String(11), nullable=True)
    contract_type: Mapped[ContractType] = mapped_column(
        SAEnum(ContractType, name="contract_type"), nullable=False, default=ContractType.CLT
    )
    department_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    job_role_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )
    work_regime_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("work_regimes.id", ondelete="SET NULL"), nullable=True
    )
    restrictions: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    @property
    def cpf_masked(self) -> str | None:
        return mask_cpf(self.cpf)

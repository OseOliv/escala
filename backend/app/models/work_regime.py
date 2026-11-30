from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class WorkRegime(Base):
    __tablename__ = "work_regimes"
    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_work_regimes_company_name"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    work_days: Mapped[int] = mapped_column(Integer, nullable=False)
    off_days: Mapped[int] = mapped_column(Integer, nullable=False)
    max_daily_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    max_weekly_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    min_intershift_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=11)
    min_intrajornada_minutes_over_6h: Mapped[int] = mapped_column(
        Integer, nullable=False, default=60
    )
    min_intrajornada_minutes_4h_to_6h: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15
    )
    min_dsr_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    legal_source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

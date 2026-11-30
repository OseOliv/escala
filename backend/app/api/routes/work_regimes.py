from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import User, WorkRegime
from app.schemas import WorkRegimeCreate, WorkRegimeRead, WorkRegimeUpdate

router = APIRouter(prefix="/work-regimes", tags=["work-regimes"])

_NON_NULLABLE_FIELDS = {
    "name",
    "work_days",
    "off_days",
    "max_daily_hours",
    "max_weekly_hours",
    "min_intershift_hours",
    "min_intrajornada_minutes_over_6h",
    "min_intrajornada_minutes_4h_to_6h",
    "min_dsr_hours",
    "is_active",
}


def _get_work_regime(db: Session, regime_id: UUID, company_id: UUID) -> WorkRegime:
    regime = db.scalar(
        select(WorkRegime).where(
            WorkRegime.id == regime_id,
            WorkRegime.company_id == company_id,
        )
    )
    if regime is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work regime not found",
        )
    return regime


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Work regime name already exists for this company",
        ) from exc


@router.get("", response_model=list[WorkRegimeRead])
def list_work_regimes(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> list[WorkRegimeRead]:
    regimes = db.scalars(
        select(WorkRegime)
        .where(WorkRegime.company_id == current_user.company_id)
        .order_by(WorkRegime.name)
    ).all()
    return [WorkRegimeRead.model_validate(regime) for regime in regimes]


@router.post("", response_model=WorkRegimeRead, status_code=status.HTTP_201_CREATED)
def create_work_regime(
    payload: WorkRegimeCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> WorkRegimeRead:
    regime = WorkRegime(company_id=current_user.company_id, **payload.model_dump())
    db.add(regime)
    _commit_or_conflict(db)
    db.refresh(regime)
    return WorkRegimeRead.model_validate(regime)


@router.patch("/{regime_id}", response_model=WorkRegimeRead)
def update_work_regime(
    regime_id: UUID,
    payload: WorkRegimeUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> WorkRegimeRead:
    regime = _get_work_regime(db, regime_id, current_user.company_id)
    data = payload.model_dump(exclude_unset=True)

    for field in _NON_NULLABLE_FIELDS:
        if field in data and data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Field '{field}' cannot be null",
            )

    for field, value in data.items():
        setattr(regime, field, value)

    _commit_or_conflict(db)
    db.refresh(regime)
    return WorkRegimeRead.model_validate(regime)

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import Employee, JobRole, User
from app.schemas import JobRoleCreate, JobRoleRead, JobRoleUpdate

router = APIRouter(prefix="/job-roles", tags=["job-roles"])


def _get_job_role(db: Session, job_role_id: UUID, company_id: UUID) -> JobRole:
    job_role = db.scalar(
        select(JobRole).where(
            JobRole.id == job_role_id,
            JobRole.company_id == company_id,
        )
    )
    if job_role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    return job_role


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job role name already exists for this company",
        ) from exc


@router.get("", response_model=list[JobRoleRead])
def list_job_roles(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> list[JobRoleRead]:
    job_roles = db.scalars(
        select(JobRole).where(JobRole.company_id == current_user.company_id).order_by(JobRole.name)
    ).all()
    return [JobRoleRead.model_validate(job_role) for job_role in job_roles]


@router.post("", response_model=JobRoleRead, status_code=status.HTTP_201_CREATED)
def create_job_role(
    payload: JobRoleCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> JobRoleRead:
    job_role = JobRole(company_id=current_user.company_id, name=payload.name)
    db.add(job_role)
    _commit_or_conflict(db)
    db.refresh(job_role)
    return JobRoleRead.model_validate(job_role)


@router.patch("/{job_role_id}", response_model=JobRoleRead)
def update_job_role(
    job_role_id: UUID,
    payload: JobRoleUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> JobRoleRead:
    job_role = _get_job_role(db, job_role_id, current_user.company_id)
    job_role.name = payload.name
    _commit_or_conflict(db)
    db.refresh(job_role)
    return JobRoleRead.model_validate(job_role)


@router.delete("/{job_role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job_role(
    job_role_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    job_role = _get_job_role(db, job_role_id, current_user.company_id)
    db.execute(update(Employee).where(Employee.job_role_id == job_role.id).values(job_role_id=None))
    db.delete(job_role)
    db.commit()

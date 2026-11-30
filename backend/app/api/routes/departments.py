from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import Department, Employee, User
from app.schemas import DepartmentCreate, DepartmentRead, DepartmentUpdate

router = APIRouter(prefix="/departments", tags=["departments"])


def _get_department(db: Session, department_id: UUID, company_id: UUID) -> Department:
    department = db.scalar(
        select(Department).where(
            Department.id == department_id,
            Department.company_id == company_id,
        )
    )
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )
    return department


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Department name already exists for this company",
        ) from exc


@router.get("", response_model=list[DepartmentRead])
def list_departments(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> list[DepartmentRead]:
    departments = db.scalars(
        select(Department)
        .where(Department.company_id == current_user.company_id)
        .order_by(Department.name)
    ).all()
    return [DepartmentRead.model_validate(department) for department in departments]


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> DepartmentRead:
    department = Department(company_id=current_user.company_id, name=payload.name)
    db.add(department)
    _commit_or_conflict(db)
    db.refresh(department)
    return DepartmentRead.model_validate(department)


@router.patch("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: UUID,
    payload: DepartmentUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> DepartmentRead:
    department = _get_department(db, department_id, current_user.company_id)
    department.name = payload.name
    _commit_or_conflict(db)
    db.refresh(department)
    return DepartmentRead.model_validate(department)


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    department = _get_department(db, department_id, current_user.company_id)
    db.execute(
        update(Employee).where(Employee.department_id == department.id).values(department_id=None)
    )
    db.delete(department)
    db.commit()

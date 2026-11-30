from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import Department, Employee, JobRole, User, WorkRegime
from app.schemas import EmployeeCreate, EmployeeRead, EmployeeUpdate

router = APIRouter(prefix="/employees", tags=["employees"])

_NON_NULLABLE_FIELDS = {"name", "contract_type", "is_active"}


def _get_employee(db: Session, employee_id: UUID, company_id: UUID) -> Employee:
    employee = db.scalar(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == company_id,
        )
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )
    return employee


def _ensure_company_reference(
    db: Session,
    model: type,
    entity_id: UUID | None,
    company_id: UUID,
    label: str,
) -> None:
    if entity_id is None:
        return

    found = db.scalar(select(model.id).where(model.id == entity_id, model.company_id == company_id))
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{label} not found",
        )


def _ensure_user_available(
    db: Session,
    user_id: UUID | None,
    employee_id: UUID | None = None,
) -> None:
    if user_id is None:
        return

    query = select(Employee.id).where(Employee.user_id == user_id)
    if employee_id is not None:
        query = query.where(Employee.id != employee_id)

    if db.scalar(query) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already linked to another employee",
        )


def _ensure_cpf_available(
    db: Session,
    cpf: str | None,
    company_id: UUID,
    employee_id: UUID | None = None,
) -> None:
    if cpf is None:
        return

    query = select(Employee.id).where(Employee.company_id == company_id, Employee.cpf == cpf)
    if employee_id is not None:
        query = query.where(Employee.id != employee_id)

    if db.scalar(query) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="CPF already registered for this company",
        )


def _validate_references(
    db: Session,
    company_id: UUID,
    *,
    department_id: UUID | None,
    job_role_id: UUID | None,
    work_regime_id: UUID | None,
    user_id: UUID | None,
) -> None:
    _ensure_company_reference(db, Department, department_id, company_id, "Department")
    _ensure_company_reference(db, JobRole, job_role_id, company_id, "Job role")
    _ensure_company_reference(db, WorkRegime, work_regime_id, company_id, "Work regime")
    _ensure_company_reference(db, User, user_id, company_id, "User")


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="CPF or user already linked for this company",
        ) from exc


@router.get("", response_model=list[EmployeeRead])
def list_employees(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> list[EmployeeRead]:
    employees = db.scalars(
        select(Employee)
        .where(Employee.company_id == current_user.company_id)
        .order_by(Employee.name)
    ).all()
    return [EmployeeRead.model_validate(employee) for employee in employees]


@router.post("", response_model=EmployeeRead, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> EmployeeRead:
    _validate_references(
        db,
        current_user.company_id,
        department_id=payload.department_id,
        job_role_id=payload.job_role_id,
        work_regime_id=payload.work_regime_id,
        user_id=payload.user_id,
    )
    _ensure_user_available(db, payload.user_id)
    _ensure_cpf_available(db, payload.cpf, current_user.company_id)

    employee = Employee(
        company_id=current_user.company_id,
        name=payload.name,
        registration_code=payload.registration_code,
        cpf=payload.cpf,
        contract_type=payload.contract_type,
        department_id=payload.department_id,
        job_role_id=payload.job_role_id,
        work_regime_id=payload.work_regime_id,
        user_id=payload.user_id,
        restrictions=payload.restrictions.model_dump(),
        is_active=payload.is_active,
    )
    db.add(employee)
    _commit_or_conflict(db)
    db.refresh(employee)
    return EmployeeRead.model_validate(employee)


@router.patch("/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: UUID,
    payload: EmployeeUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> EmployeeRead:
    employee = _get_employee(db, employee_id, current_user.company_id)
    data = payload.model_dump(exclude_unset=True)

    for field in _NON_NULLABLE_FIELDS:
        if field in data and data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Field '{field}' cannot be null",
            )

    if "restrictions" in data and data["restrictions"] is None:
        data["restrictions"] = {}

    _validate_references(
        db,
        current_user.company_id,
        department_id=data.get("department_id"),
        job_role_id=data.get("job_role_id"),
        work_regime_id=data.get("work_regime_id"),
        user_id=data.get("user_id"),
    )
    if "user_id" in data:
        _ensure_user_available(db, data["user_id"], employee_id=employee.id)
    if "cpf" in data:
        _ensure_cpf_available(db, data["cpf"], current_user.company_id, employee_id=employee.id)

    for field, value in data.items():
        setattr(employee, field, value)

    _commit_or_conflict(db)
    db.refresh(employee)
    return EmployeeRead.model_validate(employee)


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(
    employee_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    employee = _get_employee(db, employee_id, current_user.company_id)
    db.delete(employee)
    db.commit()

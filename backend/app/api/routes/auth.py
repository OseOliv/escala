import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Company, User, UserRole
from app.schemas import (
    CompanyRead,
    LoginRequest,
    RegisterCompanyRequest,
    RegisterCompanyResponse,
    TokenResponse,
    UserRead,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _normalize_cnpj(cnpj: str | None) -> str | None:
    if cnpj is None:
        return None
    digits = re.sub(r"\D", "", cnpj)
    return digits or None


@router.post(
    "/register-company",
    response_model=RegisterCompanyResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_company(
    payload: RegisterCompanyRequest,
    db: Annotated[Session, Depends(get_db)],
) -> RegisterCompanyResponse:
    email = _normalize_email(payload.admin_email)
    cnpj = _normalize_cnpj(payload.cnpj)

    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    if cnpj is not None and db.scalar(select(Company).where(Company.cnpj == cnpj)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="CNPJ already registered",
        )

    company = Company(name=payload.company_name.strip(), cnpj=cnpj)
    db.add(company)
    db.flush()

    user = User(
        company_id=company.id,
        name=payload.admin_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or CNPJ already registered",
        ) from exc

    db.refresh(company)
    db.refresh(user)

    return RegisterCompanyResponse(
        access_token=create_access_token(user),
        user=UserRead.model_validate(user),
        company=CompanyRead.model_validate(company),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    email = _normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == email))

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive user",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=create_access_token(user),
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: Annotated[User, Depends(get_current_user)]) -> UserRead:
    return UserRead.model_validate(current_user)

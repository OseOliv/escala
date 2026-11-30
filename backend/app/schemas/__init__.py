from app.schemas.auth import (
    CompanyRead,
    LoginRequest,
    RegisterCompanyRequest,
    RegisterCompanyResponse,
    TokenResponse,
    UserCreate,
    UserRead,
)
from app.schemas.catalog import (
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
    JobRoleCreate,
    JobRoleRead,
    JobRoleUpdate,
    WorkRegimeCreate,
    WorkRegimeRead,
    WorkRegimeUpdate,
)
from app.schemas.common import NameStr, ShortNameStr
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
    Restrictions,
)
from app.schemas.legal import LegalReference
from app.schemas.schedule import (
    RuleViolationRead,
    ScheduleValidationRequest,
    ScheduleValidationResponse,
    ShiftPreviewInput,
)

__all__ = [
    "CompanyRead",
    "DepartmentCreate",
    "DepartmentRead",
    "DepartmentUpdate",
    "EmployeeCreate",
    "EmployeeRead",
    "EmployeeUpdate",
    "JobRoleCreate",
    "JobRoleRead",
    "JobRoleUpdate",
    "LegalReference",
    "LoginRequest",
    "NameStr",
    "RegisterCompanyRequest",
    "RegisterCompanyResponse",
    "Restrictions",
    "RuleViolationRead",
    "ScheduleValidationRequest",
    "ScheduleValidationResponse",
    "ShiftPreviewInput",
    "ShortNameStr",
    "TokenResponse",
    "UserCreate",
    "UserRead",
    "WorkRegimeCreate",
    "WorkRegimeRead",
    "WorkRegimeUpdate",
]

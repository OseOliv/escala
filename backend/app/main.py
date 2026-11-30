from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    audit_logs,
    auth,
    departments,
    employees,
    health,
    job_roles,
    legal_references,
    my_schedule,
    schedule_management,
    schedules,
    users,
    work_regimes,
)
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SANITIZED_ERROR_FIELDS = {"password", "cpf", "legal_source_url"}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Remove o valor ecoado de campos sensíveis ou não confiáveis nos erros 422."""
    errors = []
    for error in exc.errors():
        sanitized = dict(error)
        if any(part in SANITIZED_ERROR_FIELDS for part in error.get("loc", ())):
            sanitized.pop("input", None)
            sanitized.pop("ctx", None)
        errors.append(sanitized)
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(departments.router, prefix="/api/v1")
app.include_router(job_roles.router, prefix="/api/v1")
app.include_router(work_regimes.router, prefix="/api/v1")
app.include_router(employees.router, prefix="/api/v1")
app.include_router(legal_references.router, prefix="/api/v1")
app.include_router(schedules.router, prefix="/api/v1")
app.include_router(schedule_management.router, prefix="/api/v1")
app.include_router(audit_logs.router, prefix="/api/v1")
app.include_router(my_schedule.router, prefix="/api/v1")

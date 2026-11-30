from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import AuditLog, User
from app.schemas.schedule_management import AuditLogRead

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
    entity_type: str | None = None,
    entity_id: UUID | None = None,
    limit: Annotated[int, Query(ge=50, le=200)] = 50,
) -> list[AuditLogRead]:
    query = select(AuditLog).where(AuditLog.company_id == current_user.company_id)
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)

    logs = db.scalars(query.order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [AuditLogRead.model_validate(log) for log in logs]


__all__ = ["router"]

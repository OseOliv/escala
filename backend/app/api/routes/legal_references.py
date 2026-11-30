from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.legal_references import LEGAL_REFERENCES
from app.models import User
from app.schemas import LegalReference

router = APIRouter(prefix="/legal-references", tags=["legal-references"])


@router.get("", response_model=list[LegalReference])
def list_legal_references(
    _current_user: Annotated[User, Depends(get_current_user)],
) -> list[LegalReference]:
    return list(LEGAL_REFERENCES)

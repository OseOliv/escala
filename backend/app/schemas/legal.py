from pydantic import BaseModel


class LegalReference(BaseModel):
    id: str
    title: str
    article: str
    summary: str
    url: str

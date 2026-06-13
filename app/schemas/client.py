from datetime import datetime

from pydantic import BaseModel


class ClientCreate(BaseModel):
    niche: str
    url: str


class ClientResponse(BaseModel):
    id: int
    name: str
    niche: str
    url: str
    email: str | None
    phone: str | None
    extra_data: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

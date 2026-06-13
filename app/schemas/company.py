"""
Schemas Pydantic para Company y CompanyContact.
- *Create: datos mínimos que el scraper entrega al guardar
- *Response: lo que el frontend recibe al consultar
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


# ── Contactos ────────────────────────────────────────────────────────────────

class CompanyContactCreate(BaseModel):
    full_name: str
    job_title: str | None = None
    email: str | None = None
    linkedin_url: str | None = None
    is_decision_maker: bool = False
    contact_metadata: dict = {}


class CompanyContactResponse(BaseModel):
    id: UUID
    full_name: str
    job_title: str | None
    email: str | None
    linkedin_url: str | None
    is_decision_maker: bool
    contact_metadata: dict
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Empresa ───────────────────────────────────────────────────────────────────

class CompanyCreate(BaseModel):
    """Datos que el scraper entrega. Solo commercial_name es obligatorio."""
    commercial_name: str
    legal_name: str | None = None
    website: str | None = None
    main_email: str | None = None
    main_phone: str | None = None
    country: str = "México"
    company_metadata: dict = {}
    contacts: list[CompanyContactCreate] = []


class CompanyResponse(BaseModel):
    id: UUID
    job_id: UUID
    commercial_name: str
    legal_name: str | None
    website: str | None
    main_email: str | None
    main_phone: str | None
    country: str
    company_metadata: dict
    scraped_at: datetime
    updated_at: datetime
    contacts: list[CompanyContactResponse] = []

    model_config = {"from_attributes": True}

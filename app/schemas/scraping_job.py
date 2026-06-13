"""
Schemas Pydantic para ScrapingJob y ScrapingSource.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.company import CompanyResponse


# ── Fuente de scraping ────────────────────────────────────────────────────────

class ScrapingSourceResponse(BaseModel):
    """Lo que el frontend muestra en el selector de fuentes."""
    id: int
    source_name: str

    model_config = {"from_attributes": True}


# ── Job de scraping ───────────────────────────────────────────────────────────

class ScrapingJobCreate(BaseModel):
    """
    Payload que envía el frontend para iniciar un scraping.
    La ubicación se desglosa para construir la query de Maps internamente.
    Todos los campos de ubicación son opcionales.
    """
    source_id: int
    keyword: str                  # término de búsqueda: "restaurantes", "dentistas"
    country: str = ""
    state: str = ""
    city: str = ""
    neighborhood: str = ""


class ScrapingJobResponse(BaseModel):
    """Respuesta con estado del job (sin resultados, para listados)."""
    id: UUID
    source_id: int
    niche: str
    target_url: str
    status: str
    total_found: int
    error_message: str | None
    search_params: dict
    started_at: datetime
    finished_at: datetime | None

    model_config = {"from_attributes": True}


class ScrapingJobWithResults(ScrapingJobResponse):
    """Respuesta completa: job + todos sus prospectos."""
    companies: list[CompanyResponse] = []

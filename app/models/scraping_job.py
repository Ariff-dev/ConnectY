"""
ScrapingJob — representa una ejecución de scraping iniciada por el usuario.
Agrupa todos los prospectos encontrados bajo un mismo nicho y fuente.
Permite al frontend listar historial de búsquedas y consultar sus resultados.

Ciclo de vida del status:
    pending → running → done
                      → failed
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ScrapingJob(Base):
    __tablename__ = "scraping_jobs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    # Fuente usada en este job (google_maps, linkedin, etc.)
    source_id: Mapped[int] = mapped_column(ForeignKey("scraping_sources.id"), nullable=False)

    # Nicho de búsqueda ingresado por el usuario (ej: 'restaurantes', 'dentistas cdmx')
    niche: Mapped[str] = mapped_column(String(100), nullable=False)

    # URL base usada como punto de entrada del scraper
    target_url: Mapped[str] = mapped_column(Text, nullable=False)

    # Estado del job. Valores válidos: pending | running | done | failed
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)

    # Cantidad de prospectos encontrados al finalizar
    total_found: Mapped[int] = mapped_column(Integer, default=0)

    # Mensaje de error si status == 'failed'
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Parámetros de búsqueda desglosados: keyword, country, state, city, neighborhood
    # Permite al frontend mostrar el historial con la ubicación legible
    search_params: Mapped[dict] = mapped_column(JSONB, default=dict)

    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # Relaciones
    source: Mapped["ScrapingSource"] = relationship(back_populates="jobs")
    companies: Mapped[list["Company"]] = relationship(back_populates="job")

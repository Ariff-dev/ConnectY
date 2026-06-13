"""
Company — prospecto/empresa encontrada durante el scraping.
Cada registro pertenece a un ScrapingJob específico.

Campos de identidad (commercial_name, main_email) son los únicos obligatorios.
Todo lo demás es opcional porque cada fuente entrega datos distintos.

El campo company_metadata almacena datos variables por fuente, por ejemplo:
    {
        "rating": 4.5,
        "reviews_count": 120,
        "address": "Av. Reforma 123, CDMX",
        "instagram": "https://instagram.com/empresa",
        "facebook": "https://facebook.com/empresa",
        "category": "Restaurante"
    }
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    # Job que originó este prospecto
    job_id: Mapped[UUID] = mapped_column(ForeignKey("scraping_jobs.id"), nullable=False)

    # Razón social oficial (opcional, no siempre disponible en scraping)
    legal_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Nombre con el que aparece en el sitio scrapeado
    commercial_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Sitio web propio de la empresa (opcional)
    website: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Email principal. Índice único parcial (ver __table_args__) para deduplicar
    # sin romper cuando múltiples registros no tienen email (NULL no cuenta como duplicado)
    main_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    main_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    country: Mapped[str] = mapped_column(String(100), default="México")

    # Datos variables según la fuente: redes sociales, rating, dirección, categoría, etc.
    company_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)

    scraped_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Se actualiza automáticamente cada vez que se modifica el registro
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relaciones
    job: Mapped["ScrapingJob"] = relationship(back_populates="companies")
    contacts: Mapped[list["CompanyContact"]] = relationship(
        back_populates="company",
        cascade="all, delete-orphan",  # si se borra la empresa, se borran sus contactos
    )

    __table_args__ = (
        # Unicidad en email solo cuando el valor no es NULL
        Index(
            "uq_company_main_email",
            "main_email",
            unique=True,
            postgresql_where=text("main_email IS NOT NULL"),
        ),
        # GIN para búsquedas dentro del JSONB (ej: company_metadata->>'instagram')
        Index("idx_company_metadata_gin", "company_metadata", postgresql_using="gin"),
        # B-tree para búsquedas/ordenamiento por nombre comercial
        Index("idx_company_commercial_name", "commercial_name"),
    )

"""
CompanyContact — persona de contacto asociada a una empresa.
Principalmente para datos de LinkedIn: decisores, gerentes, etc.

Todos los campos excepto full_name son opcionales, ya que LinkedIn
no siempre expone email ni URL pública de perfil.

contact_metadata almacena datos extra del perfil, por ejemplo:
    {
        "connections": 500,
        "location": "Ciudad de México",
        "summary": "...",
        "twitter": "https://twitter.com/usuario"
    }
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CompanyContact(Base):
    __tablename__ = "company_contacts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    # Empresa a la que pertenece. ON DELETE CASCADE: si se elimina la empresa, se van los contactos
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )

    full_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Cargo/posición en la empresa (ej: 'CTO', 'Gerente de Compras')
    job_title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    linkedin_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # True si el análisis determinó que es tomador de decisiones
    is_decision_maker: Mapped[bool] = mapped_column(Boolean, default=False)

    # Datos adicionales del perfil que no encajan en columnas estructuradas
    contact_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relación inversa hacia la empresa
    company: Mapped["Company"] = relationship(back_populates="contacts")

"""
ScrapingSource — catálogo de sitios desde los que se puede hacer scraping.
Ejemplos: 'google_maps', 'linkedin', 'yellow_pages'.
El frontend consume esta tabla para mostrar las opciones disponibles al usuario.
"""

from datetime import datetime

from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ScrapingSource(Base):
    __tablename__ = "scraping_sources"

    # Clave primaria autoincremental (no UUID — es un catálogo pequeño y estático)
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    # Identificador único legible: 'google_maps', 'linkedin', etc.
    source_name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relación inversa: todos los jobs que usaron esta fuente
    jobs: Mapped[list["ScrapingJob"]] = relationship(back_populates="source")

"""
Exporta todos los modelos ORM para que Alembic los detecte al autogenerar migraciones.
El orden de importación respeta las dependencias entre tablas.
"""

from app.models.scraping_source import ScrapingSource
from app.models.scraping_job import ScrapingJob
from app.models.company import Company
from app.models.company_contact import CompanyContact

__all__ = ["ScrapingSource", "ScrapingJob", "Company", "CompanyContact"]

"""
ScrapingJobRepository — ciclo de vida de los jobs de scraping.
Crea, actualiza estado y consulta jobs con o sin sus resultados.
"""

from datetime import datetime, timezone


def _utc_naive() -> datetime:
    """
    UTC sin tzinfo. La columna finished_at es TIMESTAMP WITHOUT TIME ZONE y
    asyncpg no puede codificar un datetime tz-aware en ella (error
    'can't subtract offset-naive and offset-aware datetimes').
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.company import Company
from app.models.company_contact import CompanyContact
from app.models.scraping_job import ScrapingJob
from app.models.scraping_source import ScrapingSource


class ScrapingJobRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        source_id: int,
        niche: str,
        target_url: str,
        search_params: dict,
    ) -> ScrapingJob:
        job = ScrapingJob(
            source_id=source_id,
            niche=niche,
            target_url=target_url,
            search_params=search_params,
            status="running",
        )
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def mark_done(self, job: ScrapingJob, total_found: int) -> ScrapingJob:
        job.status = "done"
        job.total_found = total_found
        job.finished_at = _utc_naive()
        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def mark_failed(self, job: ScrapingJob, error: str) -> ScrapingJob:
        job.status = "failed"
        job.error_message = error
        job.finished_at = _utc_naive()
        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def get_by_id(self, job_id: UUID) -> ScrapingJob | None:
        result = await self.db.execute(select(ScrapingJob).where(ScrapingJob.id == job_id))
        return result.scalar_one_or_none()

    async def get_all(self) -> list[ScrapingJob]:
        result = await self.db.execute(
            select(ScrapingJob).order_by(ScrapingJob.started_at.desc())
        )
        return list(result.scalars().all())

    async def get_with_results(self, job_id: UUID) -> ScrapingJob | None:
        """Retorna el job con todos sus prospectos y contactos cargados."""
        result = await self.db.execute(
            select(ScrapingJob)
            .where(ScrapingJob.id == job_id)
            .options(
                selectinload(ScrapingJob.companies).selectinload(Company.contacts)
            )
        )
        return result.scalar_one_or_none()

    async def get_sources(self) -> list[ScrapingSource]:
        result = await self.db.execute(select(ScrapingSource).order_by(ScrapingSource.source_name))
        return list(result.scalars().all())

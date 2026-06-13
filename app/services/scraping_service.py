"""
ScrapingService — orquesta el flujo completo de scraping.

El scraping corre en background: el endpoint responde de inmediato con el job
creado (status: running) y el proceso continúa sin bloquear al cliente.
El frontend consulta GET /jobs/{id} para verificar cuando status cambia a done.

Agregar un nuevo scraper:
    - Crear la clase en app/scraper/<fuente>/scraper.py
    - Agregarla al dict SCRAPER_MAP con el id de scraping_sources
"""

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal

logger = logging.getLogger(__name__)
from app.repositories.company_repository import CompanyRepository
from app.repositories.scraping_job_repository import ScrapingJobRepository
from app.schemas.scraping_job import ScrapingJobCreate
from app.scraper.maps.builder import LocationQuery
from app.scraper.maps.scraper import MapsScraper
from app.scraper.niches.generic import GenericScraper

# source_id (scraping_sources.id) → tipo de scraper
SCRAPER_MAP = {
    1: "maps",    # google_maps
    2: "generic", # linkedin (pendiente de implementar)
}


def _build_scraper(payload: ScrapingJobCreate):
    """Instancia el scraper correcto según source_id."""
    source = SCRAPER_MAP.get(payload.source_id, "generic")

    if source == "maps":
        query = LocationQuery(
            keyword=payload.keyword,
            country=payload.country,
            state=payload.state,
            city=payload.city,
            neighborhood=payload.neighborhood,
        )
        return MapsScraper(query=query), query.as_url(), query.as_dict()

    url = f"https://www.google.com/maps/search/{payload.keyword}"
    return GenericScraper(url=url), url, {"keyword": payload.keyword}


async def _run_scraping(job_id: UUID, payload: ScrapingJobCreate) -> None:
    """
    Tarea de fondo: corre el scraper y persiste los resultados.
    Abre su propia sesión de BD porque la sesión del request ya fue cerrada.
    """
    async with AsyncSessionLocal() as db:
        job_repo = ScrapingJobRepository(db)
        company_repo = CompanyRepository(db)

        # Recuperar el job creado en el request
        job = await job_repo.get_by_id(job_id)
        if not job:
            return

        scraper, _, _ = _build_scraper(payload)

        try:
            logger.info("Job %s — scraper iniciado", job_id)
            results = await scraper.scrape()
            logger.info("Job %s — scraper terminó, %d resultados encontrados", job_id, len(results))

            for item in results:
                item.setdefault("commercial_name", item.pop("name", "Sin nombre"))
                await company_repo.create_with_contacts(job_id=job.id, data=item)

            await job_repo.mark_done(job, total_found=len(results))
            logger.info("Job %s — guardado en BD, status: done", job_id)

        except Exception as exc:
            logger.error("Job %s — error: %s", job_id, exc, exc_info=True)
            await job_repo.mark_failed(job, error=str(exc))


class ScrapingService:

    @staticmethod
    async def create_job(payload: ScrapingJobCreate, db: AsyncSession):
        """
        Crea el job en BD y lo retorna de inmediato (status: running).
        El scraping se inicia por separado en background.
        """
        _, target_url, search_params = _build_scraper(payload)

        return await ScrapingJobRepository(db).create(
            source_id=payload.source_id,
            niche=payload.keyword,
            target_url=target_url,
            search_params=search_params,
        )

    @staticmethod
    async def run_in_background(job_id: UUID, payload: ScrapingJobCreate) -> None:
        """Punto de entrada para FastAPI BackgroundTasks."""
        await _run_scraping(job_id, payload)

    @staticmethod
    async def get_jobs(db: AsyncSession):
        return await ScrapingJobRepository(db).get_all()

    @staticmethod
    async def get_job_results(job_id: UUID, db: AsyncSession):
        return await ScrapingJobRepository(db).get_with_results(job_id)

    @staticmethod
    async def get_sources(db: AsyncSession):
        return await ScrapingJobRepository(db).get_sources()

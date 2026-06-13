"""
Endpoints de scraping expuestos al frontend.

Rutas:
    GET  /sources              → lista de fuentes disponibles (para el selector del frontend)
    POST /scrape               → inicia un job y responde de inmediato (scraping corre en background)
    GET  /jobs                 → historial de jobs
    GET  /jobs/{job_id}        → estado + resultados completos de un job
"""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.scraping_job import (
    ScrapingJobCreate,
    ScrapingJobResponse,
    ScrapingJobWithResults,
    ScrapingSourceResponse,
)
from app.services.scraping_service import ScrapingService

router = APIRouter()


@router.get("/sources", response_model=list[ScrapingSourceResponse])
async def get_sources(db: AsyncSession = Depends(get_db)):
    """Devuelve el catálogo de fuentes para que el frontend lo muestre al usuario."""
    return await ScrapingService.get_sources(db)


@router.post("/scrape", response_model=ScrapingJobResponse, status_code=202)
async def scrape(
    payload: ScrapingJobCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Crea el job y responde de inmediato con status 202 (Accepted).
    El scraping continúa en background sin bloquear al cliente.
    Usar GET /jobs/{id} para consultar el progreso y los resultados.
    """
    job = await ScrapingService.create_job(payload, db)
    background_tasks.add_task(ScrapingService.run_in_background, job.id, payload)
    return job


@router.get("/jobs", response_model=list[ScrapingJobResponse])
async def get_jobs(db: AsyncSession = Depends(get_db)):
    """Lista todos los jobs ordenados por fecha descendente."""
    return await ScrapingService.get_jobs(db)


@router.get("/jobs/{job_id}", response_model=ScrapingJobWithResults)
async def get_job_results(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Retorna el job con todos sus prospectos y contactos en JSON."""
    job = await ScrapingService.get_job_results(job_id, db)
    if not job:
        raise HTTPException(status_code=404, detail="Job no encontrado")
    return job

from fastapi import APIRouter

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.scraping import router as scraping_router

router = APIRouter()
router.include_router(health_router, tags=["health"])
router.include_router(scraping_router, prefix="/scraping", tags=["scraping"])

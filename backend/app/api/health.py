"""Health & system capability endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Review
from app.schemas import HealthResponse
from app.services.ai_provider import AIProviderService

router = APIRouter(prefix="/api/v1", tags=["System"])


@router.get("/health", response_model=HealthResponse, summary="Check API, DB, and AI provider status")
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db_status = "connected"
    total_reviews = 0
    try:
        db.execute(text("SELECT 1"))
        total_reviews = db.scalar(select(func.count(Review.id))) or 0
    except Exception:  # noqa: BLE001
        db_status = "error"

    ai_service = AIProviderService(settings)
    provider = settings.resolved_provider
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=db_status,  # type: ignore[arg-type]
        ai_provider=provider,
        ai_model=settings.resolved_model,
        live_llm_configured=provider in {"gemini", "openai"},
        available_providers=ai_service.available_providers(),
        total_reviews=total_reviews,
    )

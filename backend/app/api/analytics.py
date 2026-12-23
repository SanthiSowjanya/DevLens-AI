"""Analytics & metrics endpoints for the engineering quality dashboard."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.schemas import AnalyticsOut
from app.services.review_service import ReviewService

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("", response_model=AnalyticsOut, summary="Aggregate score trends and finding breakdowns")
def get_analytics(db: Session = Depends(get_db)) -> AnalyticsOut:
    return ReviewService(get_settings()).get_analytics(db)

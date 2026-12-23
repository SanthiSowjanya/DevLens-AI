"""Curated code & PR diff sample presets."""

from fastapi import APIRouter

from app.schemas import SamplePresetOut
from app.services.sample_data import SAMPLE_PRESETS

router = APIRouter(prefix="/api/v1/samples", tags=["Samples"])


@router.get("", response_model=list[SamplePresetOut], summary="List curated sample snippets and PR diffs")
def list_samples() -> list[SamplePresetOut]:
    return SAMPLE_PRESETS

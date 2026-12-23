"""Code & PR diff review CRUD, analysis, and export endpoints."""

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.schemas import (
    AnalyzeRequest,
    FindingOut,
    FindingStatusUpdate,
    GitHubImportRequest,
    ReviewComparisonOut,
    ReviewDetailOut,
    ReviewListOut,
)
from app.services.github_importer import fetch_github_source
from app.services.review_service import ReviewService

router = APIRouter(prefix="/api/v1/reviews", tags=["Reviews"])


def get_review_service() -> ReviewService:
    return ReviewService(get_settings())


@router.post(
    "/analyze",
    response_model=ReviewDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Analyze code or PR diff and persist findings",
)
async def analyze_code(
    payload: AnalyzeRequest,
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> ReviewDetailOut:
    settings = get_settings()
    if len(payload.code) > settings.max_code_chars:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Code payload exceeds {settings.max_code_chars} characters.",
        )
    return await service.create_review(db, payload)


@router.post(
    "/import-github",
    response_model=ReviewDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Import a public GitHub PR diff or file URL and analyze it",
)
async def import_github_review(
    payload: GitHubImportRequest,
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> ReviewDetailOut:
    settings = get_settings()
    try:
        imported = await fetch_github_source(payload.url, max_chars=settings.max_code_chars)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"GitHub returned HTTP {exc.response.status_code} for that URL. Ensure it is a public PR or file.",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not reach GitHub: {exc}",
        ) from exc

    analyze_payload = AnalyzeRequest(
        title=imported.title,
        language=imported.language,
        input_mode=imported.input_mode,  # type: ignore[arg-type]
        filename=imported.filename,
        code=imported.code,
        focus_areas=payload.focus_areas,
        provider=payload.provider,
    )
    return await service.create_review(db, analyze_payload)


@router.get(
    "/compare",
    response_model=ReviewComparisonOut,
    summary="Compare two reviews to track score deltas and resolved/new findings",
)
def compare_reviews(
    base_id: str = Query(..., description="Baseline (before) review ID"),
    target_id: str = Query(..., description="Target (after) review ID"),
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> ReviewComparisonOut:
    comparison = service.compare_reviews(db, base_id, target_id)
    if not comparison:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both review IDs could not be found.",
        )
    return comparison


@router.patch(
    "/findings/{finding_id}",
    response_model=FindingOut,
    summary="Update a finding workflow status (open, resolved, ignored)",
)
def update_finding_status(
    finding_id: str,
    payload: FindingStatusUpdate,
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> FindingOut:
    updated = service.update_finding_status(db, finding_id, payload.status)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")
    return updated


@router.get("", response_model=ReviewListOut, summary="List persisted code reviews with filtering")
def list_reviews(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=120),
    language: str | None = Query(default=None, max_length=40),
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> ReviewListOut:
    items, total = service.list_reviews(
        db, limit=limit, offset=offset, search=search, language=language
    )
    return ReviewListOut(items=items, total=total, limit=limit, offset=offset)


@router.get("/{review_id}", response_model=ReviewDetailOut, summary="Fetch full review detail with findings and chat")
def get_review(
    review_id: str,
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> ReviewDetailOut:
    review = service.get_review(db, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    return review


@router.get(
    "/{review_id}/export",
    summary="Export a review as Markdown or JSON report",
    responses={200: {"content": {"text/markdown": {}, "application/json": {}}}},
)
def export_review(
    review_id: str,
    format: str = Query(default="markdown", pattern="^(markdown|json)$"),
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
):
    review = service.get_review(db, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    if format == "json":
        return review
    md = service.render_markdown_report(review)
    safe_slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in review.title.lower())[:48]
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="devlens-{safe_slug or review.id}.md"'},
    )


@router.get(
    "/{review_id}/sarif",
    summary="Export findings as OASIS SARIF 2.1.0 JSON for GitHub Code Scanning",
)
def export_sarif(
    review_id: str,
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> JSONResponse:
    review = service.get_review(db, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    sarif = service.render_sarif_report(review)
    return JSONResponse(
        content=sarif,
        media_type="application/sarif+json",
        headers={"Content-Disposition": f'attachment; filename="devlens-{review.id[:8]}.sarif.json"'},
    )


@router.delete(
    "/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a review and its associated findings/messages",
)
def delete_review(
    review_id: str,
    db: Session = Depends(get_db),
    service: ReviewService = Depends(get_review_service),
) -> Response:
    deleted = service.delete_review(db, review_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

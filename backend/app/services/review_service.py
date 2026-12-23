"""Orchestration service for creating, querying, seeding, and exporting code reviews."""

from __future__ import annotations

import time
from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.models import ChatMessage, Finding, Review
from app.schemas import (
    AnalyticsOut,
    AnalyzeRequest,
    ComparisonFindingItem,
    FindingOut,
    FindingStatus,
    ReviewComparisonOut,
    ReviewDetailOut,
    ReviewSummaryOut,
    ScoreTrendPoint,
)
from app.services.ai_provider import AIProviderService
from app.services.sample_data import SAMPLE_PRESETS

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _to_summary(review: Review) -> ReviewSummaryOut:
    findings = review.findings
    return ReviewSummaryOut(
        id=review.id,
        title=review.title,
        language=review.language,
        input_mode=review.input_mode,  # type: ignore[arg-type]
        filename=review.filename,
        overall_score=review.overall_score,
        security_score=review.security_score,
        performance_score=review.performance_score,
        maintainability_score=review.maintainability_score,
        complexity_grade=review.complexity_grade,
        risk_level=review.risk_level,
        provider_used=review.provider_used,
        model_used=review.model_used,
        lines_of_code=review.lines_of_code,
        analysis_ms=review.analysis_ms,
        findings_count=len(findings),
        open_count=sum(1 for f in findings if getattr(f, "status", "open") == "open"),
        resolved_count=sum(1 for f in findings if getattr(f, "status", "open") == "resolved"),
        critical_count=sum(
            1 for f in findings if f.severity == "critical" and getattr(f, "status", "open") == "open"
        ),
        high_count=sum(
            1 for f in findings if f.severity == "high" and getattr(f, "status", "open") == "open"
        ),
        created_at=review.created_at,
    )


def _to_detail(review: Review) -> ReviewDetailOut:
    base = _to_summary(review).model_dump()
    return ReviewDetailOut(
        **base,
        code=review.code,
        summary=review.summary,
        focus_areas=[item for item in review.focus_areas.split(",") if item],
        findings=review.findings,  # type: ignore[arg-type]
        messages=review.messages,  # type: ignore[arg-type]
    )


class ReviewService:
    """Encapsulates review workflows cleanly behind a service boundary."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.ai = AIProviderService(settings)

    async def create_review(self, db: Session, payload: AnalyzeRequest) -> ReviewDetailOut:
        started = time.perf_counter()
        result = await self.ai.analyze_code(
            code=payload.code,
            language=payload.language,
            input_mode=payload.input_mode,
            focus_areas=list(payload.focus_areas),
            requested_provider=payload.provider,
        )
        elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
        loc = sum(1 for line in payload.code.splitlines() if line.strip())

        review = Review(
            title=payload.title.strip(),
            language=payload.language,
            input_mode=payload.input_mode,
            filename=payload.filename,
            code=payload.code,
            summary=result.summary,
            focus_areas=",".join(payload.focus_areas),
            overall_score=result.overall_score,
            security_score=result.security_score,
            performance_score=result.performance_score,
            maintainability_score=result.maintainability_score,
            complexity_grade=result.complexity_grade,
            risk_level=result.risk_level,
            provider_used=result.provider_used,
            model_used=result.model_used,
            lines_of_code=loc,
            analysis_ms=elapsed_ms,
        )

        for draft in result.findings:
            review.findings.append(
                Finding(
                    rule_id=draft.rule_id,
                    severity=draft.severity,
                    severity_rank=SEVERITY_RANK.get(draft.severity, 4),
                    category=draft.category,
                    title=draft.title,
                    description=draft.description,
                    line_start=draft.line_start,
                    line_end=draft.line_end,
                    snippet=draft.snippet,
                    suggestion=draft.suggestion,
                    patch_code=draft.patch_code,
                    confidence=draft.confidence,
                )
            )

        db.add(review)
        db.commit()
        db.refresh(review)
        return self.get_review(db, review.id)  # type: ignore[return-value]

    def list_reviews(
        self,
        db: Session,
        *,
        limit: int = 25,
        offset: int = 0,
        search: str | None = None,
        language: str | None = None,
    ) -> tuple[list[ReviewSummaryOut], int]:
        stmt = select(Review).options(selectinload(Review.findings))
        count_stmt = select(func.count(Review.id))

        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.where(Review.title.ilike(term) | Review.filename.ilike(term))
            count_stmt = count_stmt.where(Review.title.ilike(term) | Review.filename.ilike(term))
        if language:
            lang = language.strip().lower()
            stmt = stmt.where(Review.language == lang)
            count_stmt = count_stmt.where(Review.language == lang)

        total = db.scalar(count_stmt) or 0
        rows = db.scalars(
            stmt.order_by(Review.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return [_to_summary(row) for row in rows], total

    def get_review(self, db: Session, review_id: str) -> ReviewDetailOut | None:
        stmt = (
            select(Review)
            .where(Review.id == review_id)
            .options(selectinload(Review.findings), selectinload(Review.messages))
        )
        review = db.scalar(stmt)
        if not review:
            return None
        return _to_detail(review)

    def delete_review(self, db: Session, review_id: str) -> bool:
        review = db.get(Review, review_id)
        if not review:
            return False
        db.delete(review)
        db.commit()
        return True

    def update_finding_status(
        self, db: Session, finding_id: str, new_status: FindingStatus
    ) -> FindingOut | None:
        finding = db.get(Finding, finding_id)
        if not finding:
            return None
        finding.status = new_status
        db.commit()
        db.refresh(finding)
        return FindingOut.model_validate(finding)

    def compare_reviews(
        self, db: Session, base_id: str, target_id: str
    ) -> ReviewComparisonOut | None:
        base_review = db.scalar(
            select(Review).where(Review.id == base_id).options(selectinload(Review.findings))
        )
        target_review = db.scalar(
            select(Review).where(Review.id == target_id).options(selectinload(Review.findings))
        )
        if not base_review or not target_review:
            return None

        def _sig(finding: Finding) -> tuple[str, str]:
            return (finding.rule_id, finding.title.lower().strip())

        base_map = {_sig(f): f for f in base_review.findings}
        target_map = {_sig(f): f for f in target_review.findings}

        def _to_item(f: Finding) -> ComparisonFindingItem:
            return ComparisonFindingItem(
                rule_id=f.rule_id,
                severity=f.severity,  # type: ignore[arg-type]
                category=f.category,  # type: ignore[arg-type]
                title=f.title,
                line_start=f.line_start,
                status=getattr(f, "status", "open"),  # type: ignore[arg-type]
            )

        resolved = [_to_item(f) for key, f in base_map.items() if key not in target_map]
        added = [_to_item(f) for key, f in target_map.items() if key not in base_map]
        persisting = [_to_item(f) for key, f in target_map.items() if key in base_map]

        return ReviewComparisonOut(
            base=_to_summary(base_review),
            target=_to_summary(target_review),
            overall_delta=target_review.overall_score - base_review.overall_score,
            security_delta=target_review.security_score - base_review.security_score,
            performance_delta=target_review.performance_score - base_review.performance_score,
            maintainability_delta=target_review.maintainability_score - base_review.maintainability_score,
            resolved_findings=resolved,
            new_findings=added,
            persisting_findings=persisting,
        )

    def render_sarif_report(self, review: ReviewDetailOut) -> dict:
        """Export review findings in OASIS SARIF 2.1.0 format for GitHub Code Scanning."""
        level_map = {
            "critical": "error",
            "high": "error",
            "medium": "warning",
            "low": "note",
            "info": "note",
        }
        rules_seen: dict[str, dict] = {}
        results: list[dict] = []

        for f in review.findings:
            if f.status == "ignored":
                continue
            if f.rule_id not in rules_seen:
                rules_seen[f.rule_id] = {
                    "id": f.rule_id,
                    "name": f.title,
                    "shortDescription": {"text": f.title},
                    "fullDescription": {"text": f.description},
                    "help": {"text": f.suggestion},
                    "properties": {"category": f.category, "severity": f.severity},
                }
            results.append(
                {
                    "ruleId": f.rule_id,
                    "level": level_map.get(f.severity, "warning"),
                    "message": {"text": f"{f.title}. {f.suggestion}"},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": review.filename or "source"},
                                "region": {"startLine": f.line_start or 1},
                            }
                        }
                    ],
                }
            )

        return {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": self.settings.app_name,
                            "version": self.settings.app_version,
                            "rules": list(rules_seen.values()),
                        }
                    },
                    "results": results,
                }
            ],
        }

    def get_analytics(self, db: Session) -> AnalyticsOut:
        reviews = db.scalars(
            select(Review)
            .options(selectinload(Review.findings))
            .order_by(Review.created_at.asc())
        ).all()

        if not reviews:
            return AnalyticsOut(
                total_reviews=0,
                total_findings=0,
                avg_overall_score=0.0,
                avg_security_score=0.0,
                avg_performance_score=0.0,
                avg_maintainability_score=0.0,
                critical_open=0,
                high_open=0,
                severity_breakdown={},
                category_breakdown={},
                language_breakdown={},
                provider_breakdown={},
                recent_trend=[],
            )

        all_findings = [f for r in reviews for f in r.findings]
        severity_counter = Counter(f.severity for f in all_findings)
        category_counter = Counter(f.category for f in all_findings)
        language_counter = Counter(r.language for r in reviews)
        provider_counter = Counter(r.provider_used for r in reviews)

        n = len(reviews)
        recent = reviews[-12:]
        trend = [
            ScoreTrendPoint(
                review_id=r.id,
                label=r.title[:18] + ("…" if len(r.title) > 18 else ""),
                overall_score=r.overall_score,
                security_score=r.security_score,
                performance_score=r.performance_score,
                maintainability_score=r.maintainability_score,
                created_at=r.created_at,
            )
            for r in recent
        ]

        return AnalyticsOut(
            total_reviews=n,
            total_findings=len(all_findings),
            avg_overall_score=round(sum(r.overall_score for r in reviews) / n, 1),
            avg_security_score=round(sum(r.security_score for r in reviews) / n, 1),
            avg_performance_score=round(sum(r.performance_score for r in reviews) / n, 1),
            avg_maintainability_score=round(sum(r.maintainability_score for r in reviews) / n, 1),
            critical_open=severity_counter.get("critical", 0),
            high_open=severity_counter.get("high", 0),
            severity_breakdown=dict(severity_counter),
            category_breakdown=dict(category_counter),
            language_breakdown=dict(language_counter),
            provider_breakdown=dict(provider_counter),
            recent_trend=trend,
        )

    def render_markdown_report(self, review: ReviewDetailOut) -> str:
        lines = [
            f"# DevLens AI Review — {review.title}",
            "",
            f"- **Language:** `{review.language}` ({review.input_mode})",
            f"- **File:** `{review.filename or 'untitled'}`",
            f"- **Engine:** `{review.provider_used}` / `{review.model_used}`",
            f"- **Overall Score:** **{review.overall_score}/100** (Grade **{review.complexity_grade}**, Risk: `{review.risk_level}`)",
            f"- **Sub-scores:** Security `{review.security_score}` | Performance `{review.performance_score}` | Maintainability `{review.maintainability_score}`",
            "",
            "## Executive Summary",
            review.summary,
            "",
            f"## Findings ({len(review.findings)})",
            "",
        ]
        if not review.findings:
            lines.append("_No issues detected._")
        for idx, f in enumerate(review.findings, start=1):
            lines.extend(
                [
                    f"### {idx}. [{f.severity.upper()}] {f.title} (`{f.rule_id}`)",
                    f"- **Category:** {f.category} | **Line:** {f.line_start or '—'} | **Confidence:** {f.confidence}%",
                    f"- **Why it matters:** {f.description}",
                    f"- **Recommendation:** {f.suggestion}",
                ]
            )
            if f.patch_code:
                lines.extend(["", f"```{review.language}", f.patch_code, "```"])
            lines.append("")
        return "\n".join(lines)

    async def seed_demo_data_if_empty(self, db: Session) -> None:
        """Populate initial demo reviews on a fresh database so charts/history look rich."""
        count = db.scalar(select(func.count(Review.id))) or 0
        if count > 0:
            return
        for preset in SAMPLE_PRESETS[:3]:
            req = AnalyzeRequest(
                title=preset.title,
                language=preset.language,
                input_mode=preset.input_mode,
                filename=preset.filename,
                code=preset.code,
                focus_areas=preset.focus_areas,
                provider="local",
            )
            created = await self.create_review(db, req)
            # Add a helpful starter assistant message on the first review
            if preset.id == "python-auth-sqli":
                db.add(
                    ChatMessage(
                        review_id=created.id,
                        role="assistant",
                        content=(
                            f"I reviewed **{created.title}** and prioritized the **{created.critical_count} critical** "
                            "findings (hardcoded secret, SQL injection, unsafe `pickle.loads`). Ask me how to refactor "
                            "any line, generate pytest test cases, or explain the security risk."
                        ),
                        provider_used="local",
                    )
                )
                db.commit()

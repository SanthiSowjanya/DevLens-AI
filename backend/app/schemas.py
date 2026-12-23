"""Pydantic v2 schemas defining the public REST & SSE API contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Severity = Literal["critical", "high", "medium", "low", "info"]
Category = Literal["security", "performance", "bug", "maintainability", "style"]
FindingStatus = Literal["open", "resolved", "ignored"]
InputMode = Literal["code", "diff"]
FocusArea = Literal["security", "performance", "quality", "architecture", "bugs"]
ProviderChoice = Literal["auto", "gemini", "openai", "local"]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    version: str
    environment: str
    database: Literal["connected", "error"]
    ai_provider: Literal["gemini", "openai", "local"]
    ai_model: str
    live_llm_configured: bool
    available_providers: list[str]
    total_reviews: int


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rule_id: str
    severity: Severity
    category: Category
    title: str
    description: str
    line_start: int | None = None
    line_end: int | None = None
    snippet: str | None = None
    suggestion: str
    patch_code: str | None = None
    confidence: int
    status: FindingStatus = "open"


class FindingStatusUpdate(BaseModel):
    status: FindingStatus


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: Literal["user", "assistant"]
    content: str
    provider_used: str
    created_at: datetime


class AnalyzeRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160, examples=["Auth Login Handler Review"])
    language: str = Field(default="python", min_length=1, max_length=40, examples=["python"])
    input_mode: InputMode = "code"
    filename: str | None = Field(default=None, max_length=180)
    code: str = Field(min_length=1, max_length=60_000)
    focus_areas: list[FocusArea] = Field(
        default_factory=lambda: ["security", "performance", "quality", "bugs"]
    )
    provider: ProviderChoice = "auto"

    @field_validator("code")
    @classmethod
    def ensure_non_blank_code(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Code or diff content cannot be empty.")
        return value

    @field_validator("language")
    @classmethod
    def normalize_language(cls, value: str) -> str:
        return value.strip().lower()


class ReviewSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    language: str
    input_mode: InputMode
    filename: str | None = None
    overall_score: int
    security_score: int
    performance_score: int
    maintainability_score: int
    complexity_grade: str
    risk_level: str
    provider_used: str
    model_used: str
    lines_of_code: int
    analysis_ms: int
    findings_count: int = 0
    open_count: int = 0
    resolved_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    created_at: datetime


class ReviewDetailOut(ReviewSummaryOut):
    code: str
    summary: str
    focus_areas: list[str]
    findings: list[FindingOut]
    messages: list[ChatMessageOut]


class ReviewListOut(BaseModel):
    items: list[ReviewSummaryOut]
    total: int
    limit: int
    offset: int


class GitHubImportRequest(BaseModel):
    url: str = Field(
        min_length=12,
        max_length=500,
        examples=["https://github.com/tiangolo/fastapi/pull/12345"],
    )
    focus_areas: list[FocusArea] = Field(
        default_factory=lambda: ["security", "performance", "quality", "bugs"]
    )
    provider: ProviderChoice = "auto"

    @field_validator("url")
    @classmethod
    def validate_github_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not (
            cleaned.startswith("https://github.com/")
            or cleaned.startswith("https://raw.githubusercontent.com/")
        ):
            raise ValueError(
                "Only public https://github.com/... or https://raw.githubusercontent.com/... URLs are supported."
            )
        return cleaned


class ComparisonFindingItem(BaseModel):
    rule_id: str
    severity: Severity
    category: Category
    title: str
    line_start: int | None = None
    status: FindingStatus = "open"


class ReviewComparisonOut(BaseModel):
    base: ReviewSummaryOut
    target: ReviewSummaryOut
    overall_delta: int
    security_delta: int
    performance_delta: int
    maintainability_delta: int
    resolved_findings: list[ComparisonFindingItem]
    new_findings: list[ComparisonFindingItem]
    persisting_findings: list[ComparisonFindingItem]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4_000)
    provider: ProviderChoice = "auto"

    @field_validator("message")
    @classmethod
    def non_blank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be empty.")
        return value.strip()


class ChatResponse(BaseModel):
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut


class SamplePresetOut(BaseModel):
    id: str
    title: str
    description: str
    language: str
    input_mode: InputMode
    filename: str
    focus_areas: list[FocusArea]
    code: str
    tags: list[str]


class ScoreTrendPoint(BaseModel):
    review_id: str
    label: str
    overall_score: int
    security_score: int
    performance_score: int
    maintainability_score: int
    created_at: datetime


class AnalyticsOut(BaseModel):
    total_reviews: int
    total_findings: int
    avg_overall_score: float
    avg_security_score: float
    avg_performance_score: float
    avg_maintainability_score: float
    critical_open: int
    high_open: int
    severity_breakdown: dict[str, int]
    category_breakdown: dict[str, int]
    language_breakdown: dict[str, int]
    provider_breakdown: dict[str, int]
    recent_trend: list[ScoreTrendPoint]


class StructuredFindingDraft(BaseModel):
    """Normalized internal finding produced by either an LLM or local analyzer."""

    rule_id: str
    severity: Severity
    category: Category
    title: str
    description: str
    line_start: int | None = None
    line_end: int | None = None
    snippet: str | None = None
    suggestion: str
    patch_code: str | None = None
    confidence: int = Field(default=85, ge=1, le=100)


class AnalysisResult(BaseModel):
    """Normalized internal result returned by the pluggable AI provider layer."""

    summary: str
    overall_score: int = Field(ge=0, le=100)
    security_score: int = Field(ge=0, le=100)
    performance_score: int = Field(ge=0, le=100)
    maintainability_score: int = Field(ge=0, le=100)
    complexity_grade: str
    risk_level: Literal["critical", "high", "medium", "low"]
    findings: list[StructuredFindingDraft]
    provider_used: Literal["gemini", "openai", "local"]
    model_used: str

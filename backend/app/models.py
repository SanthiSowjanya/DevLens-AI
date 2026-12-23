"""SQLAlchemy ORM models for reviews, findings, and contextual chat messages."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())


class Review(Base):
    """Stores a single code or PR diff review run."""

    __tablename__ = "reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    language: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    input_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="code")  # code | diff
    filename: Mapped[str | None] = mapped_column(String(180), nullable=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    focus_areas: Mapped[str] = mapped_column(String(200), nullable=False, default="security,performance,quality")

    overall_score: Mapped[int] = mapped_column(Integer, nullable=False)
    security_score: Mapped[int] = mapped_column(Integer, nullable=False)
    performance_score: Mapped[int] = mapped_column(Integer, nullable=False)
    maintainability_score: Mapped[int] = mapped_column(Integer, nullable=False)
    complexity_grade: Mapped[str] = mapped_column(String(4), nullable=False, default="B")

    provider_used: Mapped[str] = mapped_column(String(24), nullable=False, default="local")
    model_used: Mapped[str] = mapped_column(String(64), nullable=False, default="devlens-ast-heuristic-v1")
    lines_of_code: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    analysis_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)

    findings: Mapped[list["Finding"]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="Finding.severity_rank.asc(), Finding.line_start.asc()",
    )
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at.asc()",
    )


class Finding(Base):
    """Individual issue or improvement opportunity identified in a review."""

    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    review_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # critical|high|medium|low|info
    severity_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # security|performance|bug|maintainability|style
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    line_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    line_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggestion: Mapped[str] = mapped_column(Text, nullable=False)
    patch_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False, default=85)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", index=True)  # open|resolved|ignored

    review: Mapped[Review] = relationship(back_populates="findings")


class ChatMessage(Base):
    """Follow-up AI conversation message scoped to a specific review."""

    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    review_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider_used: Mapped[str] = mapped_column(String(24), nullable=False, default="local")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    review: Mapped[Review] = relationship(back_populates="messages")

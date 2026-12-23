"""Contextual AI follow-up chat endpoints (JSON + Server-Sent Events streaming)."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.database import get_db
from app.models import ChatMessage, Review
from app.schemas import ChatMessageOut, ChatRequest, ChatResponse
from app.services.ai_provider import AIProviderService

router = APIRouter(prefix="/api/v1/reviews", tags=["AI Chat"])


def _load_review(db: Session, review_id: str) -> Review:
    stmt = (
        select(Review)
        .where(Review.id == review_id)
        .options(selectinload(Review.findings), selectinload(Review.messages))
    )
    review = db.scalar(stmt)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    return review


def _findings_to_dicts(review: Review) -> list[dict]:
    return [
        {
            "rule_id": f.rule_id,
            "severity": f.severity,
            "category": f.category,
            "title": f.title,
            "line_start": f.line_start,
            "suggestion": f.suggestion,
            "patch_code": f.patch_code,
        }
        for f in review.findings
    ]


@router.post("/{review_id}/chat", response_model=ChatResponse, summary="Ask a contextual follow-up question")
async def chat_on_review(
    review_id: str,
    payload: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    settings = get_settings()
    review = _load_review(db, review_id)
    ai = AIProviderService(settings)

    user_msg = ChatMessage(
        review_id=review.id,
        role="user",
        content=payload.message,
        provider_used="user",
    )
    db.add(user_msg)
    db.flush()

    history = [
        {"role": m.role, "content": m.content}
        for m in review.messages
        if m.role in {"user", "assistant"}
    ]
    reply_text, provider_used = await ai.chat_reply(
        question=payload.message,
        title=review.title,
        language=review.language,
        code=review.code,
        summary=review.summary,
        overall_score=review.overall_score,
        findings=_findings_to_dicts(review),
        history=history,
        requested_provider=payload.provider,
    )

    assistant_msg = ChatMessage(
        review_id=review.id,
        role="assistant",
        content=reply_text,
        provider_used=provider_used,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        user_message=ChatMessageOut.model_validate(user_msg),
        assistant_message=ChatMessageOut.model_validate(assistant_msg),
    )


@router.post("/{review_id}/chat/stream", summary="Stream a contextual AI follow-up reply via SSE")
async def chat_stream_on_review(
    review_id: str,
    payload: ChatRequest,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    settings = get_settings()
    review = _load_review(db, review_id)
    ai = AIProviderService(settings)

    user_msg = ChatMessage(
        review_id=review.id,
        role="user",
        content=payload.message,
        provider_used="user",
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    history = [
        {"role": m.role, "content": m.content}
        for m in review.messages
        if m.role in {"user", "assistant"}
    ]
    findings_dicts = _findings_to_dicts(review)
    review_snapshot = {
        "id": review.id,
        "title": review.title,
        "language": review.language,
        "code": review.code,
        "summary": review.summary,
        "overall_score": review.overall_score,
    }
    user_out = ChatMessageOut.model_validate(user_msg).model_dump(mode="json")
    db_bind = db.get_bind()

    async def event_generator():
        yield f"data: {json.dumps({'type': 'user', 'message': user_out})}\n\n"
        reply_text, provider_used = await ai.chat_reply(
            question=payload.message,
            title=review_snapshot["title"],
            language=review_snapshot["language"],
            code=review_snapshot["code"],
            summary=review_snapshot["summary"],
            overall_score=review_snapshot["overall_score"],
            findings=findings_dicts,
            history=history,
            requested_provider=payload.provider,
        )
        async for chunk in ai.stream_text_chunks(reply_text):
            yield f"data: {json.dumps({'type': 'delta', 'content': chunk})}\n\n"

        with Session(bind=db_bind, expire_on_commit=False) as stream_db:
            assistant_msg = ChatMessage(
                review_id=review_snapshot["id"],
                role="assistant",
                content=reply_text,
                provider_used=provider_used,
            )
            stream_db.add(assistant_msg)
            stream_db.commit()
            stream_db.refresh(assistant_msg)
            done_msg = ChatMessageOut.model_validate(assistant_msg).model_dump(mode="json")

        yield f"data: {json.dumps({'type': 'done', 'message': done_msg})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

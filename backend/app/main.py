"""FastAPI application entrypoint with middleware, lifespan seeding, and versioned routers."""

from __future__ import annotations

import logging
import os
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analytics, chat, health, reviews, samples
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.services.review_service import ReviewService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("devlens")

settings = get_settings()

# Lightweight sliding-window rate limiter per client IP (in-memory for single-node demos)
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if os.getenv("DISABLE_DEMO_SEED") != "1":
        with SessionLocal() as db:
            await ReviewService(settings).seed_demo_data_if_empty(db)
    logger.info(
        "%s v%s started (provider=%s, model=%s)",
        settings.app_name,
        settings.app_version,
        settings.resolved_provider,
        settings.resolved_model,
    )
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    version=settings.app_version,
    description=(
        "End-to-end AI Code & PR Review Studio API featuring pluggable LLM providers "
        "(Gemini / OpenAI / local AST engine), SQLite persistence, analytics, Markdown export, "
        "and Server-Sent Events (SSE) contextual chat streaming."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_and_rate_limit(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())[:12]
    started = time.perf_counter()

    # Apply rate limiting only to mutating API routes
    if request.method in {"POST", "DELETE"} and request.url.path.startswith("/api/"):
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = _rate_buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please wait a moment and retry."},
                headers={"X-Request-ID": request_id},
            )
        bucket.append(now)

    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.1f}"
    logger.info(
        "%s %s -> %s (%.1fms) [req=%s]",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        request_id,
    )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server exception: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected internal error occurred."},
    )


@app.get("/", tags=["System"], summary="API root metadata")
def root() -> dict:
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }


app.include_router(health.router)
app.include_router(samples.router)
app.include_router(reviews.router)
app.include_router(chat.router)
app.include_router(analytics.router)

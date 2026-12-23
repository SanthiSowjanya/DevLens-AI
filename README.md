# DevLens AI — Code & PR Review Studio

[![CI](https://github.com/SanthiSowjanya/DevLens-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/SanthiSowjanya/DevLens-AI/actions/workflows/ci.yml)
![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript-61dafb?logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python%203.11-009688?logo=fastapi&logoColor=white)
![AI](https://img.shields.io/badge/AI-Gemini%20%7C%20OpenAI%20%7C%20Local%20AST-6366f1)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

**DevLens AI** is an end-to-end, portfolio-ready **AI Code & PR Review Studio** demonstrating production-style frontend engineering, clean backend REST + SSE API design, relational persistence, automated testing, and pluggable AI orchestration.

> Works **out of the box with zero API keys** via the built-in Python AST + multi-language static analysis engine, and automatically upgrades to **Google Gemini** or **OpenAI** when `GEMINI_API_KEY` or `OPENAI_API_KEY` is configured.

---

## Highlights & Skills Showcased

| Layer | Technologies & Patterns |
| --- | --- |
| **Frontend** | React 18, TypeScript (strict), Vite, custom CSS design system (dark & light themes), animated SVG radial score gauges, SVG trend chart, unified Git diff viewer, drag-and-drop file upload, responsive mobile drawer |
| **Backend & API** | Python 3.11, FastAPI, Pydantic v2 strict validation, versioned `/api/v1` REST routers, Server-Sent Events (SSE) token streaming, request-ID & latency middleware, sliding-window rate limiting, OpenAPI / Swagger UI (`/docs`) |
| **AI Integration** | Strategy-pattern pluggable provider layer (`AIProviderService`) supporting **Google Gemini**, **OpenAI GPT**, and an automatic **local AST + static-analysis fallback** (`local_analyzer.py`) with structured JSON output parsing |
| **Persistence** | SQLAlchemy 2.0 ORM with normalized relational schema (`reviews`, `findings`, `chat_messages`), cascade deletes, and SQLite default (PostgreSQL-ready via `DATABASE_URL`) |
| **DevOps & Quality** | `pytest` integration test suite (isolated temp DB per test), TypeScript checks, Vite production builds, Docker + `docker-compose.yml`, and GitHub Actions CI |

---

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript SPA<br/>(Vite, SVG Charts, SSE Client)"] -->|REST & SSE /api/v1| API["FastAPI Backend<br/>(Validation, Rate Limit, Request-ID)"]
    API --> SVC["ReviewService & Analytics"]
    SVC --> AI{"Pluggable AI Layer"}
    AI -->|GEMINI_API_KEY| GEM["Google Gemini REST API"]
    AI -->|OPENAI_API_KEY| OAI["OpenAI Chat Completions"]
    AI -->|Zero-setup / Fallback| AST["Python AST & Heuristic Engine"]
    SVC --> DB[("SQLAlchemy 2.0<br/>SQLite / PostgreSQL")]
```

---

## Key Features

- **Source Code, Unified PR Diff & Live GitHub URL Import** — Analyze pasted/uploaded files (`.py`, `.ts`, `.tsx`, `.js`, `.java`, `.go`, `.sql`, `.cs`, `.diff`), or paste any **public GitHub Pull Request / file URL** via the SSRF-guarded importer.
- **PR Quality Gate Banner** — Automatically evaluates merge readiness (`PASSED` vs `BLOCKED`) against configurable score and severity thresholds (`score ≥ 75`, `0 critical`, `≤ 1 high`).
- **Interactive Finding Triage & Jump-to-Line** — Mark findings `Open`, `Resolved`, or `Ignored` (persisted in SQLite) with a live remediation progress bar, copyable fix patches, and clickable `Line X` pills that scroll and highlight that exact line in Source/Diff.
- **Before vs. After Review Comparison** — Compare any two reviews side-by-side to inspect score deltas (`+38 Overall`, `+52 Security`) plus **Fixed**, **Newly Introduced**, and **Persisting** findings.
- **OASIS SARIF 2.1.0 Export** — Export findings in the exact JSON format consumed by **GitHub Code Scanning**, alongside **Markdown** and **JSON** reports.
- **Command Palette (`Ctrl+K` / `⌘+K`) & Toast Feedback** — Instant keyboard-driven spotlight launcher to jump between views, saved reviews, theme toggle, and Swagger docs.
- **Streaming AI Follow-Up Chat (SSE)** — Ask grounded follow-up questions (*"Explain security risks"*, *"Show fix patches"*, *"Suggest unit tests"*) with live streamed responses persisted per review.
- **Engineering Analytics Dashboard** — Score trend chart, severity/category breakdowns, language distribution, and KPI cards.
- **In-App Architecture & API Explorer** — Browse all 14 REST/SSE endpoints and jump straight into Swagger UI (`/docs`).

---

## REST & SSE API Reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Health status, DB check, active AI provider & model |
| `GET` | `/api/v1/samples` | Curated code & PR diff demo presets |
| `POST` | `/api/v1/reviews/analyze` | Analyze code/diff, compute scores, persist findings |
| `POST` | `/api/v1/reviews/import-github` | SSRF-guarded import & analysis of public GitHub PRs/files |
| `GET` | `/api/v1/reviews/compare` | Compare baseline vs target review (deltas & fixed/new issues) |
| `GET` | `/api/v1/reviews` | List reviews (`search`, `language`, `limit`, `offset`) |
| `GET` | `/api/v1/reviews/{id}` | Full review detail including findings and chat history |
| `PATCH` | `/api/v1/reviews/findings/{id}` | Triage finding status (`open`, `resolved`, `ignored`) |
| `GET` | `/api/v1/reviews/{id}/export` | Download Markdown (`?format=markdown`) or JSON report |
| `GET` | `/api/v1/reviews/{id}/sarif` | Export findings as **OASIS SARIF 2.1.0** for GitHub Security |
| `DELETE` | `/api/v1/reviews/{id}` | Delete review and cascade findings/messages |
| `POST` | `/api/v1/reviews/{id}/chat` | Contextual Q&A (standard JSON response) |
| `POST` | `/api/v1/reviews/{id}/chat/stream` | Contextual Q&A with Server-Sent Events streaming |
| `GET` | `/api/v1/analytics` | Aggregate score trends & finding breakdowns |

---

## Quick Start (Local)

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Optional: add GEMINI_API_KEY or OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```

- API root: `http://localhost:8000`
- Interactive Swagger UI: `http://localhost:8000/docs`

### 2. Frontend (React + TypeScript + Vite)

```bash
cd frontend
npm install
npm run dev
```

- Web app: `http://localhost:5173` (Vite proxies `/api`, `/docs`, and `/openapi.json` to port `8000`).

---

## Quick Start (Docker Compose)

```bash
docker compose up --build
```

- Frontend: `http://localhost:8080`
- Backend API & Swagger UI: `http://localhost:8000/docs`

---

## Running Tests & Checks

```bash
# Backend integration tests
cd backend
pytest -v

# Frontend type-check and production build
cd frontend
npm run typecheck
npm run build
```

---

## Environment Configuration (`backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `AI_PROVIDER` | `auto` | `auto`, `gemini`, `openai`, or `local` |
| `GEMINI_API_KEY` | *(empty)* | Enables Google Gemini code reviews & chat |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model ID |
| `OPENAI_API_KEY` | *(empty)* | Enables OpenAI code reviews & chat |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model ID |
| `DATABASE_URL` | `sqlite:///./devlens.db` | SQLite default or PostgreSQL connection string |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed frontend origins |
| `RATE_LIMIT_PER_MINUTE` | `60` | Per-IP rate limit for mutating API routes |

---

## Roadmap

- GitHub Pull Request webhook integration to auto-comment inline review findings
- PostgreSQL + Alembic migrations profile for multi-user cloud deployments
- JWT authentication & team workspaces with custom rule packs
- Side-by-side patch diff preview and GitHub PR check-run exporter

---

## License

Released under the [MIT License](LICENSE).

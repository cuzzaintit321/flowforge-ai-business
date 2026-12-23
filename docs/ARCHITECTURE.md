# Architecture Overview

FlowForge AI is a single-service FastAPI web application backed by SQLite, packaged for local or reverse-proxied Docker deployment. It separates the public company showcase from the private, human-reviewed automation studio.

## System Context

```mermaid
flowchart LR
    Visitor["Public Visitor / Browser"] -->|"GET /, /static/*, /robots.txt"| FastAPI["FastAPI Studio App (uvicorn :8000)"]
    Admin["Administrator / Browser"] -->|"Basic Auth + Origin/CSRF (/studio, /workflows, /run)"| FastAPI
    FastAPI -->|"Parameterized SQL (WAL + FK)"| SQLite[("SQLite (/data/flowforge.db)")]
    FastAPI -->|"AI_MODE=demo"| Demo["Deterministic Draft Engine"]
    FastAPI -->|"AI_MODE=openai (HTTPS, no redirects)"| OpenAI["OpenAI Responses API"]
```

## Components

### 1. Web & API Layer (`app/main.py`)
- **Public Showcase (`GET /`)**: Renders `app/templates/index.html` with SEO/Open Graph tags and static assets (`style.css`, `app.js`, `favicon.svg`).
- **Private Automation Studio (`GET /studio`, `POST /workflows`, `POST /workflows/{id}/toggle`, `POST /run`)**: Protected by `require_admin`, providing workflow creation, enable/pause controls, draft execution, and execution history inspection.
- **Operations (`GET /health`, `GET /robots.txt`)**: `/health` validates SQLite connectivity (`SELECT 1`) and returns HTTP `200` or `503`. `/robots.txt` allows `/` while disallowing studio and mutation routes.

### 2. Security & Reliability Middleware (`app/main.py`)
- **Headers & Caching**: Injects strict CSP (`script-src 'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, and `Cache-Control: no-store, max-age=0` on private routes.
- **Authentication**: Validates `ADMIN_USERNAME` and `ADMIN_PASSWORD` (>= 12 chars, non-placeholder) via SHA-256 constant-time `hmac.compare_digest`.
- **CSRF Defense-in-Depth**: Validates `Sec-Fetch-Site`, `Origin`, `Referer`, and per-render HMAC-SHA256 form `csrf_token`s.
- **Rate Limiting**: `SlidingWindowLimiter` bounds memory (`max_keys=4096`) while throttling failed auth attempts and studio mutations per client IP.
- **Lifespan Management**: `@asynccontextmanager` `lifespan` initializes schema/WAL mode on startup and supports graceful shutdown (`--timeout-graceful-shutdown 15`).

### 3. Data Layer (SQLite)
Two relational tables stored in `DATABASE_PATH` (default `/data/flowforge.db`):

| Table | Key Columns | Constraints & Indexes |
| --- | --- | --- |
| `workflows` | `id`, `name`, `kind`, `instructions`, `enabled`, `created_at` | `kind IN ('lead', 'support', 'brief')`, `enabled IN (0, 1)` |
| `runs` | `id`, `workflow_id`, `customer_name`, `customer_email`, `incoming`, `output`, `mode`, `status`, `created_at` | `FOREIGN KEY(workflow_id) REFERENCES workflows(id) ON DELETE RESTRICT`, `idx_runs_workflow_id`, `idx_runs_created_at` |

Each connection enforces `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, and automatic rollback on unhandled exceptions.

### 4. Draft Generation Boundary
- **Demo Mode (`AI_MODE=demo`)**: Deterministic local copy generator requiring zero external network calls or API keys.
- **OpenAI Mode (`AI_MODE=openai`)**: Sends isolated prompts via `httpx.AsyncClient` (`timeout=25s`, `connect=5s`, `follow_redirects=False`) to `https://api.openai.com/v1/responses`. Upstream failures return HTTP `502` without persisting partial runs.
- **Human-in-the-Loop Guarantee**: FlowForge AI does not send emails, invoke webhooks, or perform automated outbound actions.

### 5. Container Runtime (`Dockerfile`, `docker-compose.yml`)
- Base image `python:3.12-slim` running as unprivileged user `appuser` (UID `10001`).
- Bound strictly to `127.0.0.1:8130:8000` by default.
- Hardened with `read_only: true`, `/tmp` `tmpfs` (`noexec,nosuid`), `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 128`, `mem_limit: 512m`, `cpus: "1.0"`, `init: true`, and `json-file` log rotation.

![FlowForge AI — Intelligent Workflow Automation](flowforge-cover.png)

# FlowForge AI — Business Automation Studio

[![CI Verification](https://github.com/cuzzaintit321/flowforge-ai-business/actions/workflows/tests.yml/badge.svg)](https://github.com/cuzzaintit321/flowforge-ai-business/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-122a28)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-496f3c)
![Docker](https://img.shields.io/badge/Docker-Hardened-122a28)

A production-hardened AI automation business platform featuring a responsive public marketing website and a private, human-reviewed workflow automation studio. Built with **FastAPI, Jinja2, SQLite, and Docker**.

## Features & Security Controls

- **Public Marketing Site (`/`)**: Responsive landing page with accessible contrast, keyboard navigation, Open Graph metadata, and strict CSP (`script-src 'self'`, zero inline JavaScript).
- **Private Automation Studio (`/studio`)**: Fail-closed HTTP Basic authentication (`ADMIN_PASSWORD` >= 12 chars), constant-time SHA-256 credential checks, and `Cache-Control: no-store`.
- **Starter Workflows**: **Lead Reply Assistant** (`lead`), **Support Triage** (`support`), and **Meeting Brief Generator** (`brief`), plus custom workflow creation and pause/enable controls.
- **Draft Generation Modes**: Deterministic, zero-key **demo mode** (`AI_MODE=demo`) and optional **OpenAI Responses API** mode (`AI_MODE=openai`) with strict timeouts and atomic failure handling.
- **Defense-in-Depth**: CSRF origin/referer/`Sec-Fetch-Site` enforcement + HMAC-signed form tokens, sliding-window rate limiting on auth and mutations, parameterized SQLite queries (`WAL`, `foreign_keys = ON`), and non-root read-only Docker Compose runtime bound to `127.0.0.1:8130`.

**Important:** Generated output is strictly a **draft for human review**. FlowForge AI does **not** send emails, perform outbound actions on customer systems, or execute third-party integrations autonomously. Workflow `instructions` are stored as metadata for human operators; draft generation uses the workflow category (`lead`, `support`, or `brief`).

## Quick Start (Docker Compose)

```bash
cp .env.example .env
# Edit .env and set a unique ADMIN_PASSWORD (minimum 12 characters)
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8130/health
```

When connecting from a workstation to a remote host, use an SSH loopback tunnel instead of exposing port `8130` publicly:

```bash
ssh -o ExitOnForwardFailure=yes -N -L 8130:127.0.0.1:8130 <host>
```

Open `http://localhost:8130` for the public website or `http://localhost:8130/studio` for the admin studio (`ADMIN_USERNAME`, default `admin`, and your `ADMIN_PASSWORD`).

## Local Development (Python Virtualenv)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export ADMIN_PASSWORD="local_dev_password_123"
export DATABASE_PATH="./flowforge.db"
export AI_MODE="demo"
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `BUSINESS_NAME` | `FlowForge AI` | Brand name rendered in HTML templates and titles |
| `ADMIN_USERNAME` | `admin` | HTTP Basic Auth username for `/studio` |
| `ADMIN_PASSWORD` | *(required)* | Admin credential (min 12 chars, non-`CHANGE_ME*`) |
| `DATABASE_PATH` | `/data/flowforge.db` | SQLite database file path |
| `AI_MODE` | `demo` | `demo` (local deterministic) or `openai` (Responses API) |
| `OPENAI_API_KEY` | *(unset)* | Required only when `AI_MODE=openai` |
| `OPENAI_MODEL` | `gpt-4.1-mini` | OpenAI model ID when `AI_MODE=openai` |
| `RATE_LIMIT_AUTH_PER_MIN` | `20` | Max failed auth attempts per client IP per minute |
| `RATE_LIMIT_RUN_PER_MIN` | `30` | Max studio mutations per client IP per minute |
| `TRUST_PROXY_HEADERS` | `false` | Set `true` only behind a trusted reverse proxy |

## Endpoints

| Method & Path | Auth | Purpose |
| --- | --- | --- |
| `GET /` | Public | Public marketing website |
| `GET /health` | Public | JSON health & SQLite availability check (`200` / `503`) |
| `GET /robots.txt` | Public | Crawler rules disallowing studio routes |
| `GET /studio` | Admin | Automation studio UI (`?workflow=` pre-selection supported) |
| `POST /workflows` | Admin + CSRF | Create a new workflow |
| `POST /workflows/{id}/toggle` | Admin + CSRF | Enable or pause a workflow |
| `POST /run` | Admin + CSRF | Generate a draft and record the run in SQLite |

## Verification & Quality Checks

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/bandit -r app -c pyproject.toml
.venv/bin/pip-audit -r requirements.txt
.venv/bin/python -m pytest -v tests
docker compose -f docker-compose.yml config -q
```

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Security Policy](SECURITY.md)
- [Contributing Guide](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
- [Business Plan](docs/BUSINESS_PLAN.md)
- [Launch Checklist](docs/LAUNCH_CHECKLIST.md)

## Roadmap

1. Multi-user accounts, session management, and role-based permissions
2. Human approval workflows, editable draft revisions, and exportable audit logs
3. Sandboxed integration adapters with explicit operator confirmation
4. Customer onboarding, consent tracking, and data retention controls
5. Subscription billing lifecycle and webhook verification
6. Automated off-site SQLite backups and centralized observability

## Commercial Licensing

Original proprietary material is reserved to Jason Paul Edwards. Commercial use, redistribution, resale and white-label licensing require prior written authorization and agreed licensing fees, except where existing licenses, applicable law or GitHub terms permit otherwise. Third-party materials retain their respective licenses.

For pricing and licensing inquiries, visit [jasonpauledwards.com](https://jasonpauledwards.com/). See [LICENSE](LICENSE) for applicable terms.

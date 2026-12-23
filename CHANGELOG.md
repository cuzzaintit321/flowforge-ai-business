# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Security headers middleware (`Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, conditional `Strict-Transport-Security`, and `Cache-Control: no-store` on private studio routes).
- Request tracing via `X-Request-ID` and sanitized access/error logging without credential or PII leakage.
- Bounded sliding-window rate limiters for failed authentication (`RATE_LIMIT_AUTH_PER_MIN`) and studio mutations (`RATE_LIMIT_RUN_PER_MIN`), with `TRUST_PROXY_HEADERS` opt-in.
- HMAC-SHA256 stateless CSRF tokens on all studio forms alongside `Sec-Fetch-Site`, `Origin`, and `Referer` validation.
- Externalized frontend JavaScript (`app/static/app.js`) and brand SVG icon (`app/static/favicon.svg`), plus `/robots.txt` excluding `/studio`, `/workflows`, and `/run`.
- Workflow query pre-selection (`/studio?workflow=lead-response|support-triage|meeting-brief`).
- SQLite `WAL` mode, `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, relational indexes, and transaction rollback safety.
- FastAPI `lifespan` handler for clean startup initialization and graceful shutdown.
- `Dockerfile` `HEALTHCHECK` and `--timeout-graceful-shutdown 15`, plus hardened `docker-compose.yml` (`read_only`, `cap_drop: ALL`, `tmpfs`, `pids_limit`, `mem_limit`, `cpus`, `init`, log rotation).
- `pyproject.toml`, `requirements-dev.txt`, `SECURITY.md`, `CONTRIBUTING.md`, `docs/ARCHITECTURE.md`, and expanded 14-test regression suite in `tests/test_app.py`.
- Expanded `.github/workflows/tests.yml` CI pipeline with `ruff`, `bandit`, `pip-audit`, `pytest`, `docker compose config`, and hardened container smoke testing.

### Changed
- Upgraded runtime packages in `requirements.txt` (`fastapi==0.168.4`, `starlette==1.11.2`, `uvicorn==0.58.0`, `python-multipart==0.0.37`, `httpx==0.29.0`) resolving 26 known CVEs.
- Enforced minimum 12-character `ADMIN_PASSWORD` and configurable `ADMIN_USERNAME`.
- Updated `/health` to verify SQLite database availability and return HTTP `503` if unavailable.
- Improved template formatting, WCAG AA color contrast, keyboard focus outlines, skip-to-content links, and Open Graph metadata.

### Removed
- Removed stale `app/main.py.before-no-login` backup file from repository history tracking.

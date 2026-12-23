# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in **FlowForge AI**, please do **not** open a public GitHub issue with exploit details or credentials.

Instead, report it privately via one of the following channels:

- GitHub Security Advisories (Private Vulnerability Reporting) on `cuzzaintit321/flowforge-ai-business`, if enabled
- Direct contact via [jasonpauledwards.com](https://jasonpauledwards.com/)

Please include:
- A clear description of the vulnerability and potential impact
- Step-by-step reproduction instructions or a minimal proof of concept
- Any suggested remediation or configuration context

## Security Design & Controls

FlowForge AI enforces defense-in-depth defaults for single-operator studio deployments:

- **Fail-Closed Authentication**: `/studio`, `/workflows`, `/workflows/{id}/toggle`, and `/run` require HTTP Basic authentication using constant-time SHA-256 digest comparisons (`hmac.compare_digest`). Startup refuses access (`503`) if `ADMIN_PASSWORD` is unset, uses a `CHANGE_ME*` placeholder, or is shorter than 12 characters.
- **CSRF & Origin Enforcement**: State-changing routes enforce `Sec-Fetch-Site` (`same-origin`/`none`), `Origin` and `Referer` host verification, and HMAC-SHA256 signed form CSRF tokens.
- **Rate Limiting**: Bounded in-memory sliding-window limiters throttle failed Basic Auth attempts (`RATE_LIMIT_AUTH_PER_MIN`, default `20/min`) and studio mutations (`RATE_LIMIT_RUN_PER_MIN`, default `30/min`), returning HTTP `429` with `Retry-After`. Proxy headers (`X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto`) are ignored unless `TRUST_PROXY_HEADERS=true` is explicitly configured.
- **Security Headers & CSP**: Responses include `Content-Security-Policy` (`script-src 'self'` with zero inline scripts), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, and `Cache-Control: no-store, max-age=0` on private studio endpoints.
- **SQLite & Input Safety**: All database queries are parameterized with `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, and `WAL` journaling. Template outputs are autoescaped by Jinja2.
- **AI Provider Isolation**: External OpenAI calls use `httpx.AsyncClient` with explicit connect/read timeouts, `follow_redirects=False`, validated model identifiers, and atomic run persistence (no run is stored if the provider fails).
- **Container Hardening**: Docker runs as unprivileged user `appuser` (UID `10001`), with `docker-compose.yml` enforcing `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 128`, bounded memory/CPU, and `127.0.0.1` loopback port binding.

## Deployment Hardening Recommendations

- Terminate TLS/HTTPS at a trusted reverse proxy (Caddy, Nginx, or Traefik) before exposing the service beyond `127.0.0.1`.
- Never commit `.env`, SQLite `*.db` files, or API keys to version control.
- Rotate `ADMIN_PASSWORD` and `OPENAI_API_KEY` periodically and maintain encrypted backups of the `/data` Docker volume.

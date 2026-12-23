# Contributing to FlowForge AI

Thank you for contributing to **FlowForge AI**. Please note that this repository is proprietary software (see [LICENSE](LICENSE)); contributions and integrations must comply with the repository licensing terms.

## Development Setup

Create an isolated Python 3.12+ virtual environment and install development dependencies:

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements-dev.txt
```

Run the local development server (with a strong non-production password):

```bash
export ADMIN_PASSWORD="local_dev_password_123"
export DATABASE_PATH="./local-dev.db"
export AI_MODE="demo"
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Verification Checks

All pull requests must pass linting, formatting, security scanning, dependency auditing, tests, and container validation:

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/bandit -r app -c pyproject.toml
.venv/bin/pip-audit -r requirements.txt
.venv/bin/python -m pytest -v tests
docker compose -f docker-compose.yml config -q
```

## Engineering Standards

1. **No Secrets or Real Customer Data**: Never commit `.env`, API keys, SQLite databases, or real customer PII in code, fixtures, or test cases.
2. **Security Hygiene**: Do not suppress Bandit or Ruff security warnings (`#nosec`, `# noqa`) without resolving the underlying pattern cleanly.
3. **Strict CSP**: Keep JavaScript in `app/static/` rather than inline `<script>` blocks so `script-src 'self'` remains unbroken.
4. **Parameterized Queries & Input Validation**: Use bound SQLite parameters and explicit validation for all form inputs.
5. **Tests Required**: Every bug fix or feature change should include deterministic regression tests in `tests/`.

"""Unit, integration, and security regression tests for FlowForge AI."""

from __future__ import annotations

import base64
import importlib
import re
import sqlite3
import tempfile
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

TEST_PASSWORD = "local_test_password_that_is_long"


def _basic_auth(username: str = "admin", password: str = TEST_PASSWORD) -> dict[str, str]:
    token = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def _setup_app(monkeypatch, db_path: Path, **env_overrides: str):
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", TEST_PASSWORD)
    monkeypatch.setenv("AI_MODE", "demo")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4.1-mini")
    monkeypatch.setenv("RATE_LIMIT_AUTH_PER_MIN", "20")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_MIN", "30")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    for key, value in env_overrides.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)

    import app.main as main_module

    return importlib.reload(main_module)


def _extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def test_demo_workflow(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        module = _setup_app(monkeypatch, Path(tmp) / "test.db")
        with TestClient(module.app) as client:
            assert client.get("/").status_code == 200
            assert client.get("/studio").status_code == 401
            auth = _basic_auth()
            assert client.get("/studio", headers=auth).status_code == 200
            assert (
                client.post(
                    "/run",
                    headers={**auth, "Origin": "https://other.invalid"},
                ).status_code
                == 403
            )
            res = client.post(
                "/run",
                headers=auth,
                data={
                    "workflow_id": 1,
                    "customer_name": "Test Customer",
                    "customer_email": "test@example.com",
                    "incoming": "Can you build us a website?",
                },
                follow_redirects=False,
            )
            assert res.status_code == 303
            assert "Thanks for reaching out" in client.get("/studio", headers=auth).text
            health = client.get("/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"


def test_public_assets_and_security_headers(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "assets.db")
    with TestClient(module.app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "<script>" not in home.text.lower()
        assert "/static/app.js" in home.text
        assert home.headers["x-content-type-options"] == "nosniff"
        assert home.headers["x-frame-options"] == "DENY"
        assert home.headers["referrer-policy"] == "same-origin"
        assert home.headers["cross-origin-opener-policy"] == "same-origin"
        assert "script-src 'self'" in home.headers["content-security-policy"]
        assert "unsafe-inline" not in home.headers["content-security-policy"]
        assert home.headers.get("x-request-id")

        assert client.get("/static/style.css").status_code == 200
        assert client.get("/static/app.js").status_code == 200
        assert client.get("/static/favicon.svg").status_code == 200

        robots = client.get("/robots.txt")
        assert robots.status_code == 200
        assert "Disallow: /studio" in robots.text


def test_health_checks_database_availability(monkeypatch, tmp_path: Path) -> None:
    db_file = tmp_path / "health.db"
    module = _setup_app(monkeypatch, db_file)
    with TestClient(module.app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json() == {"status": "ok", "ai_mode": "demo", "database": "ok"}

        blocker = tmp_path / "not_a_directory"
        blocker.write_text("file", encoding="utf-8")
        monkeypatch.setenv("DATABASE_PATH", str(blocker / "broken.db"))
        fail_res = client.get("/health")
        assert fail_res.status_code == 503
        assert fail_res.json()["database"] == "unavailable"


def test_admin_credential_fail_closed(monkeypatch, tmp_path: Path) -> None:
    for bad_secret in ("", "CHANGE_ME_BEFORE_STARTING", "short_pw"):
        module = _setup_app(monkeypatch, tmp_path / "failclosed.db", ADMIN_PASSWORD=bad_secret)
        with TestClient(module.app) as client:
            res = client.get("/studio", headers=_basic_auth("admin", bad_secret))
            assert res.status_code == 503
            assert (
                client.post(
                    "/workflows",
                    headers=_basic_auth("admin", bad_secret),
                    data={"name": "Test", "kind": "lead", "instructions": "Test instructions"},
                ).status_code
                == 503
            )


def test_basic_auth_validation_and_custom_username(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(
        monkeypatch,
        tmp_path / "auth.db",
        ADMIN_USERNAME="operator",
    )
    with TestClient(module.app) as client:
        unauth = client.get("/studio")
        assert unauth.status_code == 401
        assert "Basic" in unauth.headers["www-authenticate"]

        assert client.get("/studio", headers={"Authorization": "Basic !!!"}).status_code == 401
        no_colon = base64.b64encode(b"operatoronly").decode("ascii")
        assert (
            client.get("/studio", headers={"Authorization": f"Basic {no_colon}"}).status_code == 401
        )
        assert client.get("/studio", headers=_basic_auth("admin", TEST_PASSWORD)).status_code == 401
        assert (
            client.get("/studio", headers=_basic_auth("operator", "wrong_password_123")).status_code
            == 401
        )
        assert (
            client.get("/studio", headers=_basic_auth("operator", TEST_PASSWORD)).status_code == 200
        )


def test_studio_cache_headers_and_workflow_preselection(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "studio.db")
    with TestClient(module.app) as client:
        res = client.get("/studio?workflow=support-triage", headers=_basic_auth())
        assert res.status_code == 200
        assert res.headers["cache-control"] == "no-store, max-age=0"
        assert res.headers["pragma"] == "no-cache"
        assert '<meta name="robots" content="noindex, nofollow">' in res.text
        assert '<option value="2" selected>Support Triage</option>' in res.text


def test_csrf_and_origin_protections(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "csrf.db")
    auth = _basic_auth()
    with TestClient(module.app) as client:
        studio_page = client.get("/studio", headers=auth)
        csrf_token = _extract_csrf_token(studio_page.text)

        valid_payload = {
            "workflow_id": 1,
            "customer_name": "Alice",
            "customer_email": "alice@example.com",
            "incoming": "Please share pricing details.",
        }

        for endpoint in ("/run", "/workflows", "/workflows/1/toggle"):
            assert (
                client.post(
                    endpoint, headers={**auth, "Origin": "https://evil.invalid"}
                ).status_code
                == 403
            )
            assert client.post(endpoint, headers={**auth, "Origin": "null"}).status_code == 403
            assert (
                client.post(endpoint, headers={**auth, "Sec-Fetch-Site": "cross-site"}).status_code
                == 403
            )
            assert (
                client.post(endpoint, headers={**auth, "Sec-Fetch-Site": "same-site"}).status_code
                == 403
            )
            assert (
                client.post(
                    endpoint, headers={**auth, "Referer": "https://evil.invalid/form"}
                ).status_code
                == 403
            )
            assert (
                client.post(endpoint, headers={**auth, "Sec-Fetch-Mode": "navigate"}).status_code
                == 403
            )

        tampered = client.post(
            "/run",
            headers={**auth, "Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"},
            data={**valid_payload, "csrf_token": "0.bad.token"},
        )
        assert tampered.status_code == 403

        valid = client.post(
            "/run",
            headers={**auth, "Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"},
            data={**valid_payload, "csrf_token": csrf_token},
            follow_redirects=False,
        )
        assert valid.status_code == 303


def test_workflow_creation_toggling_and_validation(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "workflows.db")
    auth = _basic_auth()
    with TestClient(module.app) as client:
        bad_kind = client.post(
            "/workflows",
            headers=auth,
            data={"name": "Billing", "kind": "unknown", "instructions": "Draft invoice follow-up"},
        )
        assert bad_kind.status_code == 400

        blank_name = client.post(
            "/workflows",
            headers=auth,
            data={"name": "   ", "kind": "lead", "instructions": "Draft reply"},
        )
        assert blank_name.status_code == 400

        created = client.post(
            "/workflows",
            headers=auth,
            data={
                "name": "VIP Onboarding",
                "kind": "brief",
                "instructions": "Prepare kickoff notes for new retainers.",
            },
            follow_redirects=False,
        )
        assert created.status_code == 303
        assert "VIP Onboarding" in client.get("/studio", headers=auth).text

        toggle_off = client.post("/workflows/1/toggle", headers=auth, follow_redirects=False)
        assert toggle_off.status_code == 303
        paused_run = client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 1,
                "customer_name": "Bob",
                "customer_email": "bob@example.com",
                "incoming": "Need an automation audit.",
            },
        )
        assert paused_run.status_code == 404

        toggle_on = client.post("/workflows/1/toggle", headers=auth, follow_redirects=False)
        assert toggle_on.status_code == 303
        assert client.post("/workflows/999/toggle", headers=auth).status_code == 404
        assert client.post("/workflows/0/toggle", headers=auth).status_code == 400


def test_demo_modes_and_input_validation(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "demo_modes.db")
    auth = _basic_auth()
    with TestClient(module.app) as client:
        for wf_id, expected_phrase in (
            (1, "Thanks for reaching out"),
            (2, "Issue summary:"),
            (3, "Client briefing for"),
        ):
            res = client.post(
                "/run",
                headers=auth,
                data={
                    "workflow_id": wf_id,
                    "customer_name": "Jane Doe",
                    "customer_email": "jane@example.com",
                    "incoming": "We want to streamline intake and support requests.",
                },
                follow_redirects=False,
            )
            assert res.status_code == 303
            assert expected_phrase in client.get("/studio", headers=auth).text

        invalid_cases = [
            {
                "workflow_id": 1,
                "customer_name": "   ",
                "customer_email": "jane@example.com",
                "incoming": "Valid message text",
            },
            {
                "workflow_id": 1,
                "customer_name": "Jane",
                "customer_email": "not-an-email",
                "incoming": "Valid message text",
            },
            {
                "workflow_id": 1,
                "customer_name": "Jane",
                "customer_email": "jane@localhost",
                "incoming": "Valid message text",
            },
            {
                "workflow_id": 1,
                "customer_name": "Jane",
                "customer_email": "jane\r\n@example.com",
                "incoming": "Valid message text",
            },
            {
                "workflow_id": 1,
                "customer_name": "Jane",
                "customer_email": "jane@example.com",
                "incoming": "hi",
            },
        ]
        for payload in invalid_cases:
            assert client.post("/run", headers=auth, data=payload).status_code == 400


def test_xss_escaping_in_studio(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "xss.db")
    auth = _basic_auth()
    payload = "<script>alert('xss')</script>"
    with TestClient(module.app) as client:
        client.post(
            "/workflows",
            headers=auth,
            data={"name": f"WF {payload}", "kind": "lead", "instructions": "Safe instructions"},
            follow_redirects=False,
        )
        client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 1,
                "customer_name": payload,
                "customer_email": "sec@example.com",
                "incoming": f"Need help with {payload}",
            },
            follow_redirects=False,
        )
        html = client.get("/studio", headers=auth).text
        assert payload not in html
        assert "&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;" in html


def test_openai_mode_paths_and_failure_safety(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "openai.db"
    module = _setup_app(monkeypatch, db_path, AI_MODE="openai")
    auth = _basic_auth()

    with TestClient(module.app) as client:
        missing_key = client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 1,
                "customer_name": "Dana",
                "customer_email": "dana@example.com",
                "incoming": "Please review our onboarding process.",
            },
        )
        assert missing_key.status_code == 503

        monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key-placeholder")
        monkeypatch.setenv("OPENAI_MODEL", "bad model name!")
        bad_model = client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 1,
                "customer_name": "Dana",
                "customer_email": "dana@example.com",
                "incoming": "Please review our onboarding process.",
            },
        )
        assert bad_model.status_code == 503

        monkeypatch.setenv("OPENAI_MODEL", "gpt-4.1-mini")

        class _MockSuccessClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb) -> None:
                return None

            async def post(self, url, headers=None, json=None):
                assert url == "https://api.openai.com/v1/responses"
                assert headers["Authorization"] == "Bearer test-openai-key-placeholder"
                request = httpx.Request("POST", url)
                return httpx.Response(
                    200,
                    json={
                        "output": [
                            {
                                "content": [
                                    {"type": "output_text", "text": "Mocked OpenAI draft reply."}
                                ]
                            }
                        ]
                    },
                    request=request,
                )

        monkeypatch.setattr(httpx, "AsyncClient", _MockSuccessClient)
        ok = client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 1,
                "customer_name": "Dana",
                "customer_email": "dana@example.com",
                "incoming": "Please review our onboarding process.",
            },
            follow_redirects=False,
        )
        assert ok.status_code == 303
        studio_html = client.get("/studio", headers=auth).text
        assert "Mocked OpenAI draft reply." in studio_html
        assert "(openai)" in studio_html

        class _MockErrorClient(_MockSuccessClient):
            async def post(self, url, headers=None, json=None):
                raise httpx.ConnectError("upstream unreachable")

        monkeypatch.setattr(httpx, "AsyncClient", _MockErrorClient)
        failed = client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 1,
                "customer_name": "Dana",
                "customer_email": "dana@example.com",
                "incoming": "Second attempt should not save.",
            },
        )
        assert failed.status_code == 502

        with sqlite3.connect(db_path) as conn:
            run_count = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
            assert run_count == 1


def test_rate_limiting_and_untrusted_proxy_headers(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(
        monkeypatch,
        tmp_path / "ratelimit.db",
        RATE_LIMIT_AUTH_PER_MIN="3",
        RATE_LIMIT_RUN_PER_MIN="2",
        TRUST_PROXY_HEADERS="false",
    )
    bad_auth = _basic_auth("admin", "wrong_password_123")
    good_auth = _basic_auth()

    with TestClient(module.app) as client:
        for idx in range(3):
            res = client.get(
                "/studio",
                headers={**bad_auth, "X-Forwarded-For": f"203.0.113.{idx + 1}"},
            )
            assert res.status_code == 401

        blocked = client.get(
            "/studio",
            headers={**bad_auth, "X-Forwarded-For": "203.0.113.99"},
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) >= 1

        # Reset auth limiter for mutation limit check
        module.auth_limiter = module.SlidingWindowLimiter(window_seconds=60)
        payload = {
            "workflow_id": 1,
            "customer_name": "Rate User",
            "customer_email": "rate@example.com",
            "incoming": "Testing mutation throttling.",
        }
        assert (
            client.post("/run", headers=good_auth, data=payload, follow_redirects=False).status_code
            == 303
        )
        assert (
            client.post("/run", headers=good_auth, data=payload, follow_redirects=False).status_code
            == 303
        )
        throttled = client.post("/run", headers=good_auth, data=payload)
        assert throttled.status_code == 429
        assert int(throttled.headers["retry-after"]) >= 1


def test_sqlite_pragmas_foreign_keys_and_restart_persistence(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "persist.db"
    module = _setup_app(monkeypatch, db_path)
    auth = _basic_auth()
    with TestClient(module.app) as client:
        client.post(
            "/run",
            headers=auth,
            data={
                "workflow_id": 2,
                "customer_name": "Sam",
                "customer_email": "sam@example.com",
                "incoming": "Sync issue in dashboard.",
            },
            follow_redirects=False,
        )

    with module.connect(db_path) as db:
        fk = db.execute("PRAGMA foreign_keys").fetchone()[0]
        jm = db.execute("PRAGMA journal_mode").fetchone()[0]
        assert fk == 1
        assert jm.lower() == "wal"

        try:
            db.execute(
                "INSERT INTO runs("
                "workflow_id, customer_name, customer_email, incoming, "
                "output, mode, status, created_at"
                ") VALUES("
                "999, 'x', 'x@example.com', 'test', 'out', 'demo', 'draft_for_review', 'now'"
                ")"
            )
            raise AssertionError("Expected foreign key constraint failure")
        except sqlite3.IntegrityError:
            pass

    module_reloaded = _setup_app(monkeypatch, db_path)
    with TestClient(module_reloaded.app) as client:
        html = client.get("/studio", headers=auth).text
        assert "Sync issue in dashboard." in html

    with sqlite3.connect(db_path) as conn:
        wf_count = conn.execute("SELECT COUNT(*) FROM workflows").fetchone()[0]
        run_count = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        assert wf_count == 3
        assert run_count == 1


def test_sliding_window_limiter_bounds_memory(monkeypatch, tmp_path: Path) -> None:
    module = _setup_app(monkeypatch, tmp_path / "limiter.db")
    limiter = module.SlidingWindowLimiter(window_seconds=60, max_keys=5)
    for idx in range(20):
        limiter.record(f"198.51.100.{idx}")
    assert len(limiter._buckets) == 5

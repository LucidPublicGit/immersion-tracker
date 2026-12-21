"""Security hardening regression tests:
- /api/youtube/check-ids and /api/youtube/extension-config webhook secret auth
- Constant-time comparison in verify_webhook_secret
- CORS middleware config (no wildcard + credentials) and ordering (OPTIONS preflight before Basic Auth)
- CSV export formula injection neutralization
"""

from __future__ import annotations

import csv
import io

from fastapi import HTTPException
import pytest


# ---------------------------------------------------------------------------
# 1. Constant-time webhook secret check
# ---------------------------------------------------------------------------


def test_verify_webhook_secret_uses_const_eq(monkeypatch):
    from app.api import deps
    from app.core.config import reload_settings

    monkeypatch.setenv("WEBHOOK_SECRET", "s3cr3t-token")
    reload_settings()

    calls: list[tuple[str, str]] = []
    real_const_eq = deps._const_eq

    def spy_const_eq(a: str, b: str) -> bool:
        calls.append((a, b))
        return real_const_eq(a, b)

    monkeypatch.setattr(deps, "_const_eq", spy_const_eq)

    # Matching secret
    deps.verify_webhook_secret(x_webhook_secret="s3cr3t-token", secret=None)
    assert calls == [("s3cr3t-token", "s3cr3t-token")]

    # Non-matching secret
    with pytest.raises(HTTPException) as exc:
        deps.verify_webhook_secret(x_webhook_secret="wrong-token!", secret=None)
    assert exc.value.status_code == 401
    assert calls[-1] == ("wrong-token!", "s3cr3t-token")


def test_const_eq_behavior():
    from app.api.deps import _const_eq

    assert _const_eq("abc", "abc") is True
    assert _const_eq("abc", "abd") is False
    assert _const_eq("abc", "ab") is False
    assert _const_eq("日本語", "日本語") is True
    assert _const_eq("日本語", "日本誤") is False


# ---------------------------------------------------------------------------
# 2. /api/youtube/check-ids & /api/youtube/extension-config authentication
# ---------------------------------------------------------------------------


def test_youtube_endpoints_require_webhook_secret_when_configured(client, monkeypatch):
    from app.core.config import reload_settings

    monkeypatch.setenv("WEBHOOK_SECRET", "yt-top-secret")
    reload_settings()

    # Missing header -> 401
    assert (
        client.post("/api/youtube/check-ids", json={"video_ids": ["dQw4w9WgXcQ"]}).status_code
        == 401
    )
    assert client.get("/api/youtube/extension-config").status_code == 401

    # Wrong header -> 401
    wrong = {"X-Webhook-Secret": "wrong-secret"}
    assert (
        client.post(
            "/api/youtube/check-ids",
            json={"video_ids": ["dQw4w9WgXcQ"]},
            headers=wrong,
        ).status_code
        == 401
    )
    assert client.get("/api/youtube/extension-config", headers=wrong).status_code == 401

    # Valid X-Webhook-Secret header -> 200
    valid = {"X-Webhook-Secret": "yt-top-secret"}
    r_ids = client.post(
        "/api/youtube/check-ids",
        json={"video_ids": ["dQw4w9WgXcQ"]},
        headers=valid,
    )
    assert r_ids.status_code == 200
    assert r_ids.json()["unknown"] == ["dQw4w9WgXcQ"]

    r_cfg = client.get("/api/youtube/extension-config", headers=valid)
    assert r_cfg.status_code == 200
    assert "completion_threshold" in r_cfg.json()

    # Query param ?secret= must be rejected (header-only prevents access-log leakage)
    r_cfg_q = client.get("/api/youtube/extension-config?secret=yt-top-secret")
    assert r_cfg_q.status_code == 401

    r_ids_q = client.post(
        "/api/youtube/check-ids?secret=yt-top-secret",
        json={"video_ids": ["dQw4w9WgXcQ"]},
    )
    assert r_ids_q.status_code == 401


def test_youtube_endpoints_open_in_dev_mode_when_secret_empty(client, monkeypatch):
    from app.core.config import reload_settings

    monkeypatch.setenv("WEBHOOK_SECRET", "")
    reload_settings()

    r_ids = client.post("/api/youtube/check-ids", json={"video_ids": ["abc12345678"]})
    assert r_ids.status_code == 200

    r_cfg = client.get("/api/youtube/extension-config")
    assert r_cfg.status_code == 200


# ---------------------------------------------------------------------------
# 3. CORS middleware ordering & credentials safety
# ---------------------------------------------------------------------------


def test_cors_preflight_succeeds_with_ui_password_and_no_wildcard_credentials(
    client, monkeypatch
):
    from app.core.config import reload_settings

    monkeypatch.setenv("UI_USERNAME", "admin")
    monkeypatch.setenv("UI_PASSWORD", "super-secret-pw")
    reload_settings()

    # Normal protected GET without Basic Auth is blocked with 401
    r_unauth = client.get("/api/logs")
    assert r_unauth.status_code == 401

    # CORS OPTIONS preflight must succeed (200, not 401) even when UI_PASSWORD is set
    r_preflight = client.options(
        "/api/logs",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-Webhook-Secret",
        },
    )
    assert r_preflight.status_code == 200
    assert r_preflight.headers.get("access-control-allow-origin") == "*"
    assert (
        r_preflight.headers.get("access-control-allow-credentials", "").lower() != "true"
    )

    # Regular cross-origin request must never reflect arbitrary origin with credentials=true
    r_health = client.get(
        "/api/health",
        headers={"Origin": "https://evil.example"},
    )
    assert r_health.status_code == 200
    assert r_health.headers.get("access-control-allow-origin") == "*"
    assert r_health.headers.get("access-control-allow-credentials", "").lower() != "true"


# ---------------------------------------------------------------------------
# 4. CSV export formula injection neutralization
# ---------------------------------------------------------------------------


def test_sanitize_csv_cell_unit():
    from app.api.logs_export import _sanitize_csv_cell

    assert _sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert _sanitize_csv_cell("+1+1") == "'+1+1"
    assert _sanitize_csv_cell("-2+3") == "'-2+3"
    assert _sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert _sanitize_csv_cell("\t=1+1") == "'\t=1+1"
    assert _sanitize_csv_cell("\r=1+1") == "'\r=1+1"
    assert _sanitize_csv_cell("\n=CMD()") == "'\n=CMD()"
    assert _sanitize_csv_cell("  \n+1+1") == "'  \n+1+1"
    assert _sanitize_csv_cell("  =CMD()") == "'  =CMD()"

    # Safe values and numeric types remain untouched
    assert _sanitize_csv_cell("Normal title") == "Normal title"
    assert _sanitize_csv_cell("進撃の巨人") == "進撃の巨人"
    assert _sanitize_csv_cell("") == ""
    assert _sanitize_csv_cell(None) == ""
    assert _sanitize_csv_cell(42) == 42
    assert _sanitize_csv_cell(-12.5) == -12.5


def test_csv_export_neutralizes_formula_injection_in_text_fields(client):
    payloads = [
        {
            "content_type": "book",
            "title": "=CMD()",
            "amount": 10,
            "unit": "pages",
            "notes": "+1+1",
            "tags": "-2+3",
        },
        {
            "content_type": "anime",
            "title": "@SUM(A1)",
            "amount": 24,
            "unit": "minutes",
            "notes": "\t=HYPERLINK(\"http://evil\")",
            "tags": "safe-tag",
        },
        {
            "content_type": "book",
            "title": "Normal Book",
            "amount": 15,
            "unit": "pages",
            "notes": "Regular note",
            "tags": "fiction",
        },
    ]
    for p in payloads:
        r = client.post("/api/logs", json=p)
        assert r.status_code in (200, 201), r.text

    r_csv = client.get("/api/logs/export?format=csv")
    assert r_csv.status_code == 200
    rows = list(csv.DictReader(io.StringIO(r_csv.text)))
    assert len(rows) == 3

    by_title = {row["title"]: row for row in rows}
    assert "'=CMD()" in by_title
    assert by_title["'=CMD()"]["notes"] == "'+1+1"
    assert by_title["'=CMD()"]["tags"] == "'-2+3"
    assert by_title["'=CMD()"]["amount"] == "10.0"

    assert "'@SUM(A1)" in by_title
    assert by_title["'@SUM(A1)"]["notes"].startswith("'\t=")
    assert by_title["'@SUM(A1)"]["tags"] == "safe-tag"

    assert "Normal Book" in by_title
    assert by_title["Normal Book"]["notes"] == "Regular note"
    assert by_title["Normal Book"]["tags"] == "fiction"

    # JSON export remains unmangled
    r_json = client.get("/api/logs/export?format=json")
    assert r_json.status_code == 200
    titles = {row["title"] for row in r_json.json()}
    assert "=CMD()" in titles
    assert "@SUM(A1)" in titles

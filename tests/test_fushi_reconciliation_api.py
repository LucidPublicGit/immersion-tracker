"""Focused manual planning tests; temp SQLite, scheduler disabled, no live services."""
import json

import pytest
from sqlalchemy import event

from test_fushi_staging import AUTH, csrf, payload, segment, staging_client

PATH = "/api/fushi/staging/plan-manga"


def request_data(**changes):
    return {"segmentUid": "ipad:1", "profileName": "", "mediaKind": "book", "mediaKey": "book-key",
            "mokuroVolumeId": "12345678-1234-5678-1234-567812345678", "pageCount": 100,
            "pageManifestSha256": "a" * 64, "editionConfirmed": True, "coverageConfirmed": True,
            "confirmedReadRanges": [[0, 10], [8, 20]], "alreadyCreditedRanges": [[5, 15]]} | changes


@pytest.fixture
def ready(staging_client):
    headers = csrf(staging_client)
    assert staging_client.post("/api/fushi/staging/import", auth=AUTH, headers=headers,
                               json=payload(segment())).status_code == 200
    return staging_client, headers


def test_overlap_replay_and_no_database_writes(ready):
    client, headers = ready
    from app.db.session import get_engine
    engine = get_engine()
    statements = []
    def capture(conn, cursor, statement, parameters, context, many):
        statements.append(statement.lstrip().split()[0].upper())
    before = client.get("/api/fushi/staging", auth=AUTH).json()
    event.listen(engine, "before_cursor_execute", capture)
    try:
        for _ in range(2):
            response = client.post(PATH, auth=AUTH, headers=headers, json=request_data())
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["uncoveredRanges"] == [[0, 5], [15, 20]]
            assert data["overlapPages"] == data["eligiblePages"] == 10
            assert data["readyForManualReview"] and not data["identityVerified"]
            assert not data["writesPerformed"] and not data["persisted"]
            assert data["creditsWritten"] == 0
            assert response.headers["cache-control"] == "no-store"
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert not set(statements) & {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE"}
    assert before == client.get("/api/fushi/staging", auth=AUTH).json()


@pytest.mark.parametrize("changes", [
    {"segmentUid": "missing"}, {"profileName": "other"}, {"mediaKey": "other"},
    {"mediaKind": "manga"}, {"profileName": []}, {"segmentUid": True},
    {"mokuroVolumeId": "title"}, {"mokuroVolumeId": {}}, {"pageCount": True},
    {"pageCount": "100"}, {"pageCount": 100001}, {"pageManifestSha256": "title"},
    {"editionConfirmed": "true"}, {"coverageConfirmed": 1},
    {"confirmedReadRanges": "[[0,10]]"}, {"confirmedReadRanges": [[False, 10]]},
    {"confirmedReadRanges": [["0", 10]]}, {"confirmedReadRanges": [[0, 1.5]]},
    {"confirmedReadRanges": [[10, 0]]}, {"confirmedReadRanges": [[0, 101]]},
    {"alreadyCreditedRanges": None}, {"alreadyCreditedRanges": [[True, 10]]},
    {"alreadyCreditedRanges": [[0, 1]] * 1001}, {"profileName": "x" * 1025},
    {"mediaKey": "\ud800"}, {"editionConfirmed": False, "confirmedReadRanges": [["0", 10]]},
    {"coverageConfirmed": False, "alreadyCreditedRanges": [[0, False]]},
])
def test_invalid_fields(ready, changes):
    client, headers = ready
    assert client.post(PATH, auth=AUTH, headers=headers | {"Content-Type": "application/json"},
                       content=json.dumps(request_data(**changes))).status_code == 422


@pytest.mark.parametrize("body", [[], {}, None, {"extra": 1},
    request_data() | {"mappings": []}, {k: v for k, v in request_data().items() if k != "profileName"}])
def test_exact_schema(ready, body):
    client, headers = ready
    # JSON null must be sent explicitly; httpx json=None otherwise sends no body.
    assert client.post(PATH, auth=AUTH, headers=headers | {"Content-Type": "application/json"},
                       content=json.dumps(body)).status_code == 422


def test_blockers_and_assertions_only(ready):
    client, headers = ready
    for change, blocker in [({"editionConfirmed": False}, "edition_not_confirmed"),
                            ({"coverageConfirmed": False}, "aggregate_counts_do_not_identify_page_coverage")]:
        response = client.post(PATH, auth=AUTH, headers=headers, json=request_data(**change))
        assert response.status_code == 200
        assert response.json()["blocker"] == blocker
        assert not response.json()["readyForManualReview"]
    data = request_data(alreadyCreditedRanges=[[0, 20]])
    assert client.post(PATH, auth=AUTH, headers=headers, json=data).json()["eligiblePages"] == 0


def test_target_must_be_staged_manga_and_exact_profile(ready):
    client, headers = ready
    for facts in [segment(format="novel", updatedAt=3000),
                  segment(mediaKind="game", updatedAt=4000),
                  segment(profileName="named", updatedAt=5000)]:
        assert client.post("/api/fushi/staging/import", auth=AUTH, headers=headers,
                           json=payload(facts)).status_code == 200
        assert client.post(PATH, auth=AUTH, headers=headers, json=request_data()).status_code == 422
    assert client.post(PATH, auth=AUTH, headers=headers,
                       json=request_data(profileName="named")).status_code == 200


def test_auth_csrf_origin_json_and_body_caps(ready, monkeypatch):
    client, headers = ready
    assert client.post(PATH, json=request_data()).status_code == 401
    assert client.post(PATH, auth=AUTH, json=request_data()).status_code == 403
    assert client.post(PATH, auth=AUTH, headers={"X-Fushi-CSRF": "a" * 64}, json=request_data()).status_code == 403
    for extra in ({"Origin": "https://evil.example"}, {"Origin": "null"},
                  {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
        assert client.post(PATH, auth=AUTH, headers=headers | extra, json=request_data()).status_code == 403
    assert client.post(PATH, auth=AUTH, headers=headers, content="{}").status_code == 415
    json_headers = headers | {"Content-Type": "application/json"}
    for content in ('{"x":1,"x":2}', '{"x":NaN}', '[' * 2000, '{'):
        assert client.post(PATH, auth=AUTH, headers=json_headers, content=content).status_code == 422
    assert client.post(PATH, auth=AUTH, headers=json_headers,
                       content=b" " * (4 * 1024 * 1024 + 1)).status_code == 413
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "ui_password", "")
    assert client.post(PATH, json=request_data()).status_code == 503


def test_collapsed_ui_no_persistence(staging_client):
    page = staging_client.get("/fushi-staging", auth=AUTH)
    assert page.status_code == 200
    assert '<details><summary>3. Manual' in page.text
    assert '/plan-manga' in page.text and 'href="#manual-review"' in page.text
    assert 'not an actual reading log' in page.text
    assert 'localStorage' not in page.text and 'indexedDB' not in page.text
    assert "el('plan-result').textContent=JSON.stringify" in page.text

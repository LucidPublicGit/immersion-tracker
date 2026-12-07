from copy import deepcopy

import pytest

from app.ingest.fushi_preview import PreviewError, preview


def segment(**changes):
    return dict(uid="device:1", deviceId="ipad", mediaKind="book", mediaKey="book-key",
                format="manga", title="Example", startAt=1000, endAt=2000,
                dateKey="2026-05-01", hour=12, durationMs=1000, chars=42, pages=2,
                updatedAt=2000) | changes


def snapshot(*rows, tombs=None):
    return {"version": 1, "studySegments": list(rows), "studySegmentTombstones": tombs or []}


def test_replay_lww_and_baseline():
    base = snapshot(segment())
    updated = segment(pages=3, updatedAt=2100)
    result = preview({"baselineSnapshots": [base], "snapshots": [snapshot(updated), base]})
    assert result["summary"]["pages"] == 3
    assert result["summary"]["chars"] == 42
    assert result["segments"][0]["status"] == "updated"
    assert result["baselineProvided"] and result["historyCaution"]
    assert result["persisted"] is False
    replay = preview({"baselineSnapshots": [base], "snapshots": [base, base]})
    assert replay["segments"][0]["status"] == "unchanged"
    assert replay["summary"]["activeSegments"] == 1


def test_scoped_tombstones_start_boundary_not_updated_at():
    tomb = dict(mediaKind="book", mediaKey="book-key", deletedAt=1500)
    rows = [segment(updatedAt=9999), segment(uid="boundary", startAt=1500),
            segment(uid="other-profile", profileName="other"),
            segment(uid="other-media", mediaKey="other")]
    result = preview({"baselineSnapshots": [snapshot(rows[0])],
                      "snapshots": [snapshot(*rows, tombs=[tomb, tomb | {"deletedAt": 1200}])]})
    assert result["removedBaselineSegmentUids"] == ["device:1"]
    assert result["summary"]["suppressedSegments"] == 1
    assert {r["uid"] for r in result["segments"]} == {"boundary", "other-profile", "other-media"}
    assert result["tombstones"][0]["deletedAt"] == 1500
    # Missing segment in current export does not imply deletion.
    retained = preview({"baselineSnapshots": [snapshot(rows[0])], "snapshots": [snapshot()]})
    assert retained["summary"]["activeSegments"] == 1


def test_explicit_mapping_no_title_match_or_profile_fallback():
    link = dict(mediaKind="book", mediaKey="book-key", mokuroVolumeId="volume-uuid")
    result = preview({"snapshots": [snapshot(segment(), segment(uid="other", profileName="other"))],
                      "mappings": [link]})
    assert result["segments"][0]["mokuroVolumeId"] == "volume-uuid"
    assert result["segments"][1]["mokuroVolumeId"] is None
    assert result["crossSourceReconciled"] is False
    with pytest.raises(PreviewError, match="Conflicting Mokuro"):
        preview({"snapshots": [snapshot()], "mappings": [link, link | {"mokuroVolumeId": "different"}]})


@pytest.mark.parametrize("changes", [{"uid": ""}, {"pages": -1}, {"chars": True},
    {"hour": 24}, {"dateKey": "2026-02-30"}, {"endAt": 1}, {"updatedAt": 2**53},
    {"title": "x" * 1025}, {"profileName": None}, {"title": "\ud800"}])
def test_reject_bad_segments(changes):
    with pytest.raises(PreviewError):
        preview({"snapshots": [snapshot(segment(**changes))]})


def test_versions_legacy_limits_and_equal_stamp_conflict():
    legacy = preview({"snapshots": [{"version": 1, "readingStats": [{"anything": 1}]}]})
    assert legacy["legacyReadingPresent"]
    assert legacy["summary"]["pages"] == 0
    for payload in [{"snapshots": [{"version": 2}]},
                    {"snapshots": [snapshot()] * 9},
                    {"snapshots": [snapshot(*([segment()] * 10001))]},
                    {"snapshots": [snapshot(segment(), segment(pages=9))]}]:
        with pytest.raises(PreviewError):
            preview(payload)


def test_combined_limits_and_baseline_tombstone_order():
    with pytest.raises(PreviewError):
        preview({"baselineSnapshots": [snapshot()] * 4, "snapshots": [snapshot()] * 5})
    with pytest.raises(PreviewError):
        preview({"baselineSnapshots": [snapshot(*([segment()] * 5001))],
                 "snapshots": [snapshot(*([segment()] * 5000))]})
    older = dict(mediaKind="book", mediaKey="book-key", deletedAt=900)
    newer = older | {"deletedAt": 1500}
    for tombs in ([older, newer], [newer, older]):
        result = preview({"baselineSnapshots": [snapshot(tombs=tombs)],
                          "snapshots": [snapshot(segment())]})
        assert result["summary"]["activeSegments"] == 0
        assert result["tombstones"][0]["deletedAt"] == 1500


def enable_auth(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "ui_password", "test-password")
    monkeypatch.setattr(get_settings(), "ui_username", "preview-user")
    return ("preview-user", "test-password")


def test_routes_require_auth_and_no_dev_mode(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "ui_password", "")
    assert client.get("/fushi-preview").status_code == 503
    assert client.post("/api/fushi/preview", json={}).status_code == 503
    auth = enable_auth(monkeypatch)
    assert client.get("/fushi-preview").status_code == 401
    assert client.post("/api/fushi/preview", json={}).status_code == 401
    assert client.get("/fushi-preview", auth=("bad", "bad")).status_code == 401
    page = client.get("/fushi-preview", auth=auth)
    assert page.status_code == 200 and 'type="file"' in page.text
    assert page.headers["cache-control"] == "no-store"


def test_api_bounds_and_stateless(client, monkeypatch):
    auth = enable_auth(monkeypatch)
    from app.db import session
    # A preview must not open a DB session or call any ingestion path.
    monkeypatch.setattr(session, "_SessionLocal", lambda: pytest.fail("Preview opened DB"))
    data = {"snapshots": [snapshot(segment(title="<script>alert(1)</script>"))]}
    original = deepcopy(data)
    for _ in range(2):
        response = client.post("/api/fushi/preview", json=data, auth=auth)
        assert response.status_code == 200
        assert response.json()["summary"]["activeSegments"] == 1
        assert response.headers["cache-control"] == "no-store"
    assert data == original
    assert client.post("/api/fushi/preview", content="{}", auth=auth).status_code == 415
    for body in ['{"snapshots": NaN}', '{"snapshots":[],"snapshots":[]}', '[', '[]', '[' * 2000]:
        assert client.post("/api/fushi/preview", content=body,
                           headers={"Content-Type": "application/json"}, auth=auth).status_code == 422
    assert client.post("/api/fushi/preview", content=b" " * (4 * 1024 * 1024 + 1),
                       headers={"Content-Type": "application/json"}, auth=auth).status_code == 413

from __future__ import annotations

from app.core.config import JellyfinConfig, PlexConfig, get_settings
from app.ingest.jellyfin import from_jellyfin_webhook
from app.ingest.plex import PlexWatchEvent, _ratio, from_tautulli_webhook

EP_TICKS = 24 * 60 * 10_000_000


def test_config_user_allowlist_defaults():
    assert PlexConfig().user_allowlist == []
    assert JellyfinConfig().user_allowlist == []


def test_tautulli_stop_below_threshold_rejected(client):
    r = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "stop",
            "rating_key": "t-stop-15",
            "title": "Episode 1",
            "grandparent_title": "Abandon Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "progress_percent": 15,
        },
    )
    body = r.json()
    assert body["accepted"] is False
    assert body["reason"].startswith("below_threshold:")
    assert body["log_id"] is None
    assert client.get("/api/logs").json() == []


def test_tautulli_stop_zero_or_missing_progress_rejected(client):
    for rk, extra in [
        ("t-stop-zero", {"progress_percent": 0}),
        ("t-stop-none", {}),
        ("t-stop-template", {"progress_percent": 20, "watched": "{watched}"}),
    ]:
        r = client.post(
            "/api/webhooks/tautulli",
            json={
                "action": "stop",
                "rating_key": rk,
                "title": "Episode 1",
                "grandparent_title": "Abandon Show",
                "library_name": "Anime",
                "media_type": "episode",
                "duration": 24,
                **extra,
            },
        )
        body = r.json()
        assert body["accepted"] is False
        assert body["reason"].startswith("below_threshold:")


def test_tautulli_stop_above_threshold_and_explicit_watched_accepted(client):
    stop_ok = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "stop",
            "rating_key": "t-stop-92",
            "title": "Episode 2",
            "grandparent_title": "Good Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "progress_percent": 92,
            "season_num": 1,
            "episode_num": 2,
        },
    ).json()
    assert stop_ok["accepted"] is True

    watched_ok = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "watched",
            "rating_key": "t-watched-only",
            "title": "Episode 3",
            "grandparent_title": "Good Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "season_num": 1,
            "episode_num": 3,
        },
    ).json()
    assert watched_ok["accepted"] is True

    on_watched_ok = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "on_watched",
            "rating_key": "t-on-watched",
            "title": "Episode 4",
            "grandparent_title": "Good Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "season_num": 1,
            "episode_num": 4,
        },
    ).json()
    assert on_watched_ok["accepted"] is True

    explicit_flag_ok = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "stop",
            "watched": "true",
            "rating_key": "t-explicit-flag",
            "title": "Episode 5",
            "grandparent_title": "Good Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "progress_percent": 40,
            "season_num": 1,
            "episode_num": 5,
        },
    ).json()
    assert explicit_flag_ok["accepted"] is True


def test_custom_watch_threshold_not_hardcoded_at_90_plex_and_jellyfin(client):
    settings = get_settings()
    settings.yaml_config.plex.watch_threshold = 0.95
    settings.yaml_config.jellyfin.watch_threshold = 0.95

    # Plex / Tautulli at 91% must be rejected when threshold is 0.95
    ev_plex = from_tautulli_webhook(
        {
            "action": "stop",
            "rating_key": "p-91",
            "title": "E01",
            "grandparent_title": "Threshold Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "progress_percent": 91,
        }
    )
    assert ev_plex.watched is False

    r_plex_91 = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "stop",
            "rating_key": "p-91",
            "title": "E01",
            "grandparent_title": "Threshold Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "progress_percent": 91,
        },
    ).json()
    assert r_plex_91["accepted"] is False
    assert r_plex_91["reason"].startswith("below_threshold:")

    r_plex_96 = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "stop",
            "rating_key": "p-96",
            "title": "E01",
            "grandparent_title": "Threshold Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "progress_percent": 96,
        },
    ).json()
    assert r_plex_96["accepted"] is True

    # Jellyfin at 91% (ticks AND explicit progress_percent) must be rejected when threshold is 0.95
    ev_jf = from_jellyfin_webhook(
        {
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-91-ticks",
            "Name": "E02",
            "SeriesName": "Threshold Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlaybackPositionTicks": int(EP_TICKS * 0.91),
            "PlayedToCompletion": False,
        }
    )
    assert ev_jf.watched is False

    r_jf_91_ticks = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-91-ticks",
            "Name": "E02",
            "SeriesName": "Threshold Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlaybackPositionTicks": int(EP_TICKS * 0.91),
            "PlayedToCompletion": False,
        },
    ).json()
    assert r_jf_91_ticks["accepted"] is False
    assert r_jf_91_ticks["reason"].startswith("below_threshold:")

    r_jf_91_pct = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackProgress",
            "ItemId": "jf-91-pct",
            "Name": "E02",
            "SeriesName": "Threshold Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "progress_percent": 91,
        },
    ).json()
    assert r_jf_91_pct["accepted"] is False
    assert r_jf_91_pct["reason"].startswith("below_threshold:")

    r_jf_96 = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-96-ticks",
            "Name": "E02",
            "SeriesName": "Threshold Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlaybackPositionTicks": int(EP_TICKS * 0.96),
            "PlayedToCompletion": False,
            "SeasonNumber": 1,
            "EpisodeNumber": 2,
        },
    ).json()
    assert r_jf_96["accepted"] is True


def test_jellyfin_sub_one_percent_stop_and_played_flags(client):
    # Stopping after 14s (~0.97% of 24m) must never be misread as 97%
    r_tiny = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-14sec",
            "Name": "E01",
            "SeriesName": "Tiny Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlaybackPositionTicks": int(EP_TICKS * 0.0097),
            "PlayedToCompletion": False,
        },
    ).json()
    assert r_tiny["accepted"] is False
    assert r_tiny["reason"].startswith("below_threshold:")

    # Previously watched item stopped at 15% with PlayedToCompletion=False should not log
    r_rewatch_abort = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-abort",
            "Name": "E02",
            "SeriesName": "Tiny Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlaybackPositionTicks": int(EP_TICKS * 0.15),
            "PlayedToCompletion": False,
            "Played": True,
        },
    ).json()
    assert r_rewatch_abort["accepted"] is False

    # UserDataSaved with Played=True still logs
    r_saved = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "UserDataSaved",
            "ItemId": "jf-userdata",
            "Name": "E03",
            "SeriesName": "Tiny Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "Played": True,
            "SeasonNumber": 1,
            "EpisodeNumber": 3,
        },
    ).json()
    assert r_saved["accepted"] is True


def test_missing_movie_duration_rejected_while_episode_fallback_kept(client):
    r_plex_movie = client.post(
        "/api/webhooks/plex",
        json={
            "rating_key": "movie-no-dur",
            "title": "Spirited Away",
            "library_name": "Movies",
            "media_type": "movie",
            "watched": True,
        },
    ).json()
    assert r_plex_movie == {
        "accepted": False,
        "reason": "missing_movie_duration",
        "log_id": None,
    }

    r_plex_movie_zero = client.post(
        "/api/webhooks/plex",
        json={
            "rating_key": "movie-zero-dur",
            "title": "Spirited Away",
            "library_name": "Movies",
            "media_type": "movie",
            "duration_ms": 0,
            "watched": True,
        },
    ).json()
    assert r_plex_movie_zero["accepted"] is False
    assert r_plex_movie_zero["reason"] == "missing_movie_duration"

    r_jf_movie = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-movie-no-dur",
            "Name": "Your Name",
            "LibraryName": "Movies",
            "ItemType": "Movie",
            "PlayedToCompletion": True,
        },
    ).json()
    assert r_jf_movie == {
        "accepted": False,
        "reason": "missing_movie_duration",
        "log_id": None,
    }

    # Movie WITH valid duration succeeds with exact minutes
    r_movie_ok = client.post(
        "/api/webhooks/plex",
        json={
            "rating_key": "movie-ok",
            "title": "Your Name",
            "library_name": "Movies",
            "media_type": "movie",
            "duration_ms": 106 * 60_000,
            "watched": True,
        },
    ).json()
    assert r_movie_ok["accepted"] is True
    assert client.get(f"/api/logs/{r_movie_ok['log_id']}").json()["amount"] == 106.0

    # Episode with missing duration keeps 24.0 fallback for backwards compatibility
    r_ep_ok = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "watched",
            "rating_key": "ep-no-dur",
            "title": "E01",
            "grandparent_title": "Fallback Anime",
            "library_name": "Anime",
            "media_type": "episode",
        },
    ).json()
    assert r_ep_ok["accepted"] is True
    assert client.get(f"/api/logs/{r_ep_ok['log_id']}").json()["amount"] == 24.0


def test_plex_user_allowlist_filters_tautulli_and_plex_webhooks(client):
    settings = get_settings()
    settings.yaml_config.plex.user_allowlist = ["lucid", "42"]

    # Disallowed Tautulli user rejected without creating log
    r_guest = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "watched",
            "user": "guest",
            "user_id": "99",
            "rating_key": "u-guest",
            "title": "E01",
            "grandparent_title": "Shared Server Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
        },
    ).json()
    assert r_guest == {"accepted": False, "reason": "user_not_allowed", "log_id": None}

    # Missing user (or unreplaced template token) rejected when allowlist is set
    r_missing = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "watched",
            "user": "{user}",
            "rating_key": "u-missing",
            "title": "E01",
            "grandparent_title": "Shared Server Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
        },
    ).json()
    assert r_missing == {"accepted": False, "reason": "user_not_allowed", "log_id": None}

    # Case-insensitive username match accepted
    r_lucid = client.post(
        "/api/webhooks/tautulli",
        json={
            "action": "watched",
            "username": "LUCID",
            "rating_key": "u-lucid",
            "title": "E01",
            "grandparent_title": "Shared Server Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration": 24,
            "season_num": 1,
            "episode_num": 1,
        },
    ).json()
    assert r_lucid["accepted"] is True

    # Numeric user_id match accepted even with different display username
    r_uid = client.post(
        "/api/webhooks/plex",
        json={
            "rating_key": "u-id42",
            "title": "E02",
            "grandparent_title": "Shared Server Show",
            "library_name": "Anime",
            "media_type": "episode",
            "duration_ms": 1_440_000,
            "watched": True,
            "user": "AliasName",
            "user_id": 42,
            "season_num": 1,
            "episode_num": 2,
        },
    ).json()
    assert r_uid["accepted"] is True

    # Plex native Account.title extraction on /api/webhooks/plex
    r_acct_deny = client.post(
        "/api/webhooks/plex",
        json={
            "event": "media.scrobble",
            "Account": {"id": 777, "title": "Roommate"},
            "Metadata": {
                "ratingKey": "acct-deny",
                "title": "E03",
                "grandparentTitle": "Shared Server Show",
                "librarySectionTitle": "Anime",
                "type": "episode",
                "duration": 1_440_000,
                "parentIndex": 1,
                "index": 3,
            },
        },
    ).json()
    assert r_acct_deny == {"accepted": False, "reason": "user_not_allowed", "log_id": None}

    r_acct_allow = client.post(
        "/api/webhooks/plex",
        json={
            "event": "media.scrobble",
            "Account": {"id": 777, "title": "Lucid"},
            "Metadata": {
                "ratingKey": "acct-allow",
                "title": "E03",
                "grandparentTitle": "Shared Server Show",
                "librarySectionTitle": "Anime",
                "type": "episode",
                "duration": 1_440_000,
                "parentIndex": 1,
                "index": 3,
            },
        },
    ).json()
    assert r_acct_allow["accepted"] is True
    assert len(client.get("/api/logs").json()) == 3


def test_jellyfin_user_allowlist_filters_and_skips_library_lookup(client, monkeypatch):
    settings = get_settings()
    settings.yaml_config.jellyfin.user_allowlist = ["lucid", "user-uuid-123"]

    def fail_if_called(*args, **kwargs):
        raise AssertionError("_lookup_library should not be called for disallowed users")

    monkeypatch.setattr("app.ingest.jellyfin._lookup_library", fail_if_called)

    # Disallowed user rejected BEFORE library lookup even when LibraryName is omitted
    r_guest = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "NotificationUsername": "guest",
            "UserId": "other-uuid",
            "ItemId": "jf-u-guest",
            "Name": "E01",
            "SeriesName": "Shared JF Show",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlayedToCompletion": True,
        },
    ).json()
    assert r_guest == {"accepted": False, "reason": "user_not_allowed", "log_id": None}

    # Missing user rejected when allowlist is set
    r_missing = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "ItemId": "jf-u-missing",
            "Name": "E01",
            "SeriesName": "Shared JF Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlayedToCompletion": True,
        },
    ).json()
    assert r_missing == {"accepted": False, "reason": "user_not_allowed", "log_id": None}

    # Case-insensitive NotificationUsername match accepted
    r_notif_user = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "NotificationUsername": "Lucid",
            "ItemId": "jf-u-lucid",
            "Name": "E01",
            "SeriesName": "Shared JF Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlayedToCompletion": True,
            "SeasonNumber": 1,
            "EpisodeNumber": 1,
        },
    ).json()
    assert r_notif_user["accepted"] is True

    # Case-insensitive UserId match accepted
    r_uid = client.post(
        "/api/webhooks/jellyfin",
        json={
            "NotificationType": "PlaybackStop",
            "Username": "DifferentDisplay",
            "UserId": "USER-UUID-123",
            "ItemId": "jf-u-id",
            "Name": "E02",
            "SeriesName": "Shared JF Show",
            "LibraryName": "Anime",
            "ItemType": "Episode",
            "RunTimeTicks": EP_TICKS,
            "PlayedToCompletion": True,
            "SeasonNumber": 1,
            "EpisodeNumber": 2,
        },
    ).json()
    assert r_uid["accepted"] is True
    assert len(client.get("/api/logs").json()) == 2


def test_low_percentage_stop_not_misinterpreted_as_fraction(client):
    # Regression: progress_percent=1 / "1" / 0.95 from webhooks means 1% / 0.95%,
    # NEVER 100% / 95%.
    for idx, pct in enumerate([1, "1", 0.95]):
        r_tautulli = client.post(
            "/api/webhooks/tautulli",
            json={
                "action": "stop",
                "rating_key": f"t-low-{idx}",
                "title": "Episode 1",
                "grandparent_title": "Low Pct Show",
                "library_name": "Anime",
                "media_type": "episode",
                "duration": 24,
                "progress_percent": pct,
            },
        ).json()
        assert r_tautulli["accepted"] is False
        assert r_tautulli["reason"].startswith("below_threshold:")

        # Also when a Tautulli-shaped payload is posted to /api/webhooks/plex
        r_plex = client.post(
            "/api/webhooks/plex",
            json={
                "action": "stop",
                "rating_key": f"p-low-{idx}",
                "title": "Episode 1",
                "grandparent_title": "Low Pct Show",
                "library_name": "Anime",
                "media_type": "episode",
                "duration_ms": 1_440_000,
                "progress_percent": pct,
            },
        ).json()
        assert r_plex["accepted"] is False
        assert r_plex["reason"].startswith("below_threshold:")

        # And on Jellyfin webhooks
        r_jf = client.post(
            "/api/webhooks/jellyfin",
            json={
                "NotificationType": "PlaybackStop",
                "ItemId": f"jf-low-{idx}",
                "Name": "Episode 1",
                "SeriesName": "Low Pct Show",
                "LibraryName": "Anime",
                "ItemType": "Episode",
                "RunTimeTicks": EP_TICKS,
                "PlayedToCompletion": False,
                "progress_percent": pct,
            },
        ).json()
        assert r_jf["accepted"] is False
        assert r_jf["reason"].startswith("below_threshold:")

    assert client.get("/api/logs").json() == []

    # Direct PlexWatchEvent callers keep legacy 0-100 and 0-1 compatibility
    assert _ratio(PlexWatchEvent(rating_key="k1", title="T", progress_percent=95)) == 0.95
    assert _ratio(PlexWatchEvent(rating_key="k2", title="T", progress_percent=0.95)) == 0.95


from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import TadokuConfig, get_settings
from app.db.models import LogEntry
from app.media.title_identity import export_title
from app.tadoku.session import ensure_session, mark_session_invalid, resolve_cookie

logger = logging.getLogger(__name__)

# SheetSyncState keys for multi-contest selection + registration metadata cache.
ACTIVE_CONTESTS_STATE_KEY = "tadoku:active_contests"
REGISTRATIONS_CACHE_STATE_KEY = "tadoku:registrations_cache"

_TWO_COLUMN_UNIT_ALIASES = frozenset(
    {
        "two column page",
        "two column pages",
        "2 column page",
        "2 column pages",
    }
)

# Tadoku activity IDs (from tadoku immersion-api domain/activities.go)
ACTIVITY_IDS = {
    "reading": 1,
    "listening": 2,
    "writing": 3,
    "speaking": 4,
    "study": 5,
}

# content_type → Tadoku media tag only (no platform/source tags like plex/hoshi)
CONTENT_TYPE_TAGS = {
    "book": "book",
    "manga": "manga",
    "anime": "anime",
    "movie": "movie",
    "audiobook": "audiobook",
    "visual_novel": "vn",
    "vn": "vn",
    "youtube": "youtube",
    "show": "show",
    "drama": "show",
    "game": "game",
    "podcast": "podcast",
    "study": "study",
    "netflix": "show",
}

# Tadoku expects ISO-639-3 language codes (jpn, eng, …).
_LANG_TO_ISO3 = {
    "ja": "jpn",
    "jp": "jpn",
    "jpn": "jpn",
    "japanese": "jpn",
    "en": "eng",
    "eng": "eng",
    "english": "eng",
    "en-us": "eng",
    "en-gb": "eng",
    "ko": "kor",
    "kor": "kor",
    "korean": "kor",
    "zh": "zho",
    "zho": "zho",
    "chinese": "zho",
    "zh-cn": "zho",
    "zh-tw": "zho",
}

_TRUTHY = frozenset({"1", "true", "yes", "on"})


def normalize_tadoku_language(code: str | None, *, default: str = "jpn") -> str:
    """Map common 2-letter / name codes to ISO-639-3 for tadoku.app."""
    raw = (code or "").strip()
    if not raw:
        return default or "jpn"
    key = raw.lower().replace("_", "-")
    if key in _LANG_TO_ISO3:
        return _LANG_TO_ISO3[key]
    # already 3-letter-ish
    if len(key) == 3 and key.isalpha():
        return key
    return raw


def live_submit_blocked() -> bool:
    """
    Hard stop for live tadoku.app POSTs during automated tests / dry-run mode.

    Set IMMERSION_TADOKU_DRY_RUN=1 (pytest conftest does this), or rely on
    PYTEST_CURRENT_TEST which pytest always sets while a test is running.
    """
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    flag = os.environ.get("IMMERSION_TADOKU_DRY_RUN", "").strip().lower()
    return flag in _TRUTHY


def _is_two_column_pages(unit: Optional[str]) -> bool:
    norm = (unit or "").lower().replace("_", " ").replace("-", " ").strip()
    return norm in _TWO_COLUMN_UNIT_ALIASES


def parse_contest_start(value: Any) -> Optional[datetime]:
    """Parse a Tadoku contest start timestamp/date into timezone-aware UTC."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    raw = str(value).strip()
    if not raw:
        return None
    # Bare YYYY-MM-DD date → treat as start of that UTC day.
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        try:
            dt = datetime.fromisoformat(raw + "T00:00:00+00:00")
            return dt.astimezone(timezone.utc)
        except ValueError:
            return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def is_contest_upcoming(contest_start: Any, *, now: Optional[datetime] = None) -> bool:
    start_dt = parse_contest_start(contest_start)
    if start_dt is None:
        return False
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    else:
        ref = ref.astimezone(timezone.utc)
    return start_dt > ref


def parse_contest_end(value: Any) -> Optional[datetime]:
    """Parse a Tadoku contest end timestamp/date into timezone-aware UTC."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    raw = str(value).strip()
    if not raw:
        return None
    # Bare YYYY-MM-DD date → treat as end of that UTC day.
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        try:
            dt = datetime.fromisoformat(raw + "T23:59:59+00:00")
            return dt.astimezone(timezone.utc)
        except ValueError:
            return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def is_contest_ended(contest_end: Any, *, now: Optional[datetime] = None) -> bool:
    end_dt = parse_contest_end(contest_end)
    if end_dt is None:
        return False
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    else:
        ref = ref.astimezone(timezone.utc)
    return end_dt < ref


def _dedupe_ids(ids: list[str] | tuple[str, ...] | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in ids or []:
        s = str(raw or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _read_state_json(db: Session, key: str) -> Any:
    from app.sheets.state import get_state

    raw = get_state(db, key)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def _open_optional_db() -> Optional[Session]:
    """Open a short-lived DB session when the engine/tables exist, else None."""
    try:
        from sqlalchemy.orm import sessionmaker

        from app.db.session import get_engine

        engine = get_engine()
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        return SessionLocal()
    except Exception:  # noqa: BLE001
        return None


def load_cached_registrations(db: Optional[Session] = None) -> list[dict[str, Any]]:
    own_db = db is None
    sess = db or _open_optional_db()
    if sess is None:
        return []
    try:
        data = _read_state_json(sess, REGISTRATIONS_CACHE_STATE_KEY)
        if isinstance(data, dict) and isinstance(data.get("registrations"), list):
            return [r for r in data["registrations"] if isinstance(r, dict)]
        if isinstance(data, list):
            return [r for r in data if isinstance(r, dict)]
        return []
    except Exception:  # noqa: BLE001
        return []
    finally:
        if own_db:
            sess.close()


def save_cached_registrations(db: Session, registrations: list[dict[str, Any]]) -> None:
    from app.sheets.state import set_state

    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "registrations": list(registrations),
    }
    set_state(db, REGISTRATIONS_CACHE_STATE_KEY, json.dumps(payload, ensure_ascii=False))


def load_active_contests_state(
    db: Optional[Session] = None,
    *,
    cfg: Optional[TadokuConfig] = None,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """
    Resolve active Tadoku contest selection from SheetSyncState (DB), falling back
    to settings.yaml ``tadoku.contest`` when unset in DB.

    Annotates ``active_registration_ids`` (excluding known-ended contests),
    ``ended_registration_ids``, and human-readable ``warnings``.
    """
    cfg = cfg or get_settings().yaml_config.tadoku
    yaml_contest = cfg.contest
    yaml_reg = (yaml_contest.registration_id if yaml_contest else "") or ""
    yaml_cid = (yaml_contest.contest_id if yaml_contest else "") or ""
    yaml_name = (yaml_contest.name if yaml_contest else "") or ""

    saved: Optional[dict[str, Any]] = None
    cached_regs: list[dict[str, Any]] = []
    own_db = db is None
    sess = db or _open_optional_db()
    if sess is not None:
        try:
            raw_saved = _read_state_json(sess, ACTIVE_CONTESTS_STATE_KEY)
            if isinstance(raw_saved, dict):
                saved = raw_saved
            cached_regs = load_cached_registrations(sess)
        except Exception:  # noqa: BLE001
            saved = None
            cached_regs = []
        finally:
            if own_db:
                sess.close()

    # Build lookup of registration metadata (cached registrations + saved contests_meta)
    meta_by_reg: dict[str, dict[str, Any]] = {}
    for reg in cached_regs:
        rid = str(reg.get("registration_id") or reg.get("id") or "").strip()
        if rid:
            meta_by_reg[rid] = dict(reg)

    if saved is not None and "registration_ids" in saved:
        source = "db"
        reg_ids = _dedupe_ids(saved.get("registration_ids"))
        race_contest_id = str(saved.get("race_contest_id") or "").strip()
        race_contest_name = str(saved.get("race_contest_name") or "").strip()
        saved_meta = saved.get("contests_meta")
        if isinstance(saved_meta, dict):
            for rid, info in saved_meta.items():
                if isinstance(info, dict) and str(rid).strip():
                    merged = dict(meta_by_reg.get(str(rid).strip(), {}))
                    merged.update(info)
                    meta_by_reg[str(rid).strip()] = merged
    else:
        source = "yaml"
        reg_ids = [yaml_reg.strip()] if yaml_reg.strip() else []
        race_contest_id = yaml_cid.strip()
        race_contest_name = yaml_name.strip()

    active_ids: list[str] = []
    ended_ids: list[str] = []
    upcoming_ids: list[str] = []
    warnings: list[str] = []
    for rid in reg_ids:
        info = meta_by_reg.get(rid) or {}
        start_val = info.get("contest_start")
        end_val = info.get("contest_end")
        if is_contest_ended(end_val, now=now):
            ended_ids.append(rid)
            cname = str(info.get("contest_name") or rid).strip()
            warnings.append(
                f"Contest '{cname}' has ended ({end_val}) and will be excluded from submissions."
            )
        elif is_contest_upcoming(start_val, now=now):
            upcoming_ids.append(rid)
            cname = str(info.get("contest_name") or rid).strip()
            warnings.append(
                f"Contest '{cname}' starts on {start_val} and will activate automatically then."
            )
        else:
            active_ids.append(rid)

    # If the selected race contest has ended or hasn't started yet and another
    # configured registration is currently active, promote that active contest.
    if race_contest_id and active_ids:
        race_meta = next(
            (
                info
                for info in meta_by_reg.values()
                if str(info.get("contest_id") or "").strip() == race_contest_id
            ),
            None,
        )
        if race_meta and (
            is_contest_ended(race_meta.get("contest_end"), now=now)
            or is_contest_upcoming(race_meta.get("contest_start"), now=now)
        ):
            for rid in active_ids:
                cand = meta_by_reg.get(rid) or {}
                cand_cid = str(cand.get("contest_id") or "").strip()
                if cand_cid:
                    race_contest_id = cand_cid
                    race_contest_name = str(
                        cand.get("contest_name") or cand.get("title") or cand_cid
                    ).strip()
                    break

    selected_meta = {
        rid: meta_by_reg[rid]
        for rid in reg_ids
        if rid in meta_by_reg
    }

    return {
        "source": source,
        "registration_ids": reg_ids,
        "active_registration_ids": active_ids,
        "ended_registration_ids": ended_ids,
        "upcoming_registration_ids": upcoming_ids,
        "race_contest_id": race_contest_id,
        "race_contest_name": race_contest_name,
        "contests_meta": selected_meta,
        "warnings": warnings,
    }


def save_active_contests_state(
    db: Session,
    *,
    registration_ids: Optional[list[str]] = None,
    race_contest_id: Optional[str] = None,
    race_contest_name: Optional[str] = None,
    contests_meta: Optional[dict[str, dict[str, Any]]] = None,
    cfg: Optional[TadokuConfig] = None,
) -> dict[str, Any]:
    """Persist active Tadoku contest selection into SheetSyncState."""
    from app.sheets.state import set_state

    current = load_active_contests_state(db, cfg=cfg)
    cached_regs = load_cached_registrations(db)
    cache_by_reg = {
        str(r.get("registration_id") or r.get("id") or "").strip(): dict(r)
        for r in cached_regs
        if str(r.get("registration_id") or r.get("id") or "").strip()
    }

    next_reg_ids = (
        _dedupe_ids(registration_ids)
        if registration_ids is not None
        else list(current["registration_ids"])
    )
    next_meta: dict[str, dict[str, Any]] = dict(current.get("contests_meta") or {})
    for rid in next_reg_ids:
        if rid in cache_by_reg:
            merged = dict(next_meta.get(rid, {}))
            merged.update(cache_by_reg[rid])
            next_meta[rid] = merged
    if isinstance(contests_meta, dict):
        for rid, info in contests_meta.items():
            key = str(rid).strip()
            if key and isinstance(info, dict):
                merged = dict(next_meta.get(key, {}))
                merged.update(info)
                next_meta[key] = merged

    next_race_id = (
        str(race_contest_id).strip()
        if race_contest_id is not None
        else current["race_contest_id"]
    )
    next_race_name = (
        str(race_contest_name).strip()
        if race_contest_name is not None
        else current["race_contest_name"]
    )
    # If race_contest_id matches a known registration and name is blank, populate name
    if next_race_id and not next_race_name:
        for info in list(next_meta.values()) + list(cache_by_reg.values()):
            if str(info.get("contest_id") or "").strip() == next_race_id:
                cand = str(info.get("contest_name") or "").strip()
                if cand:
                    next_race_name = cand
                    break

    payload = {
        "registration_ids": next_reg_ids,
        "race_contest_id": next_race_id,
        "race_contest_name": next_race_name,
        "contests_meta": {rid: next_meta[rid] for rid in next_reg_ids if rid in next_meta},
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    set_state(db, ACTIVE_CONTESTS_STATE_KEY, json.dumps(payload, ensure_ascii=False))
    return load_active_contests_state(db, cfg=cfg)


class TadokuClient:
    """
    Submit logs to tadoku.app immersion API when session cookie is configured;
    always also write a local export JSON for audit.

    API (from open source tadoku monorepo):
      POST {api_base}/logs
      Auth: tadoku_session cookie (tadoku.app identity API)
    """

    def __init__(
        self,
        export_dir: Optional[str] = None,
        dry_run: Optional[bool] = None,
    ):
        settings = get_settings()
        cfg = settings.yaml_config.tadoku
        self.cfg = cfg
        self.api_base = (cfg.api_base or "https://tadoku.app/api/internal/immersion").rstrip(
            "/"
        )
        if dry_run is None:
            # Missing/rejected credentials must fail a live submission, not turn
            # it into a successful export that the queue would mark as pushed.
            dry_run = not cfg.live_submit
        # Tests / explicit dry-run env must never hit tadoku.app even if cookie leaks in
        if live_submit_blocked():
            dry_run = True
        self.dry_run = dry_run
        if export_dir:
            self.export_dir = Path(export_dir)
        else:
            docker = Path("/app/data/tadoku_export")
            self.export_dir = (
                docker if docker.parent.is_dir() else Path("data/tadoku_export")
            )
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def _cookie(self) -> str:
        return resolve_cookie()

    def _cookie_for_submit(self) -> str:
        """
        Prefer an existing session cookie; if missing and credentials exist,
        perform identity login once and persist the new cookie.
        """
        cookie = self._cookie()
        if cookie:
            return cookie
        try:
            return ensure_session(force_login=False)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "tadoku auto-login skipped/failed: %s",
                type(exc).__name__,
            )
            return ""

    def _relogin_after_401(self) -> str:
        """Discard rejected cookie and login once with saved credentials."""
        from app.tadoku.session import clear_cookie_file, invalidate_session_cache

        clear_cookie_file()
        invalidate_session_cache()
        try:
            return ensure_session(force_login=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("tadoku re-login after 401 failed: %s", type(exc).__name__)
            return ""

    def _resolve_registration_state(self) -> dict[str, Any]:
        return load_active_contests_state(cfg=self.cfg)

    def to_local_payload(self, entry: LogEntry) -> dict:
        display = export_title(entry)
        contest = self.cfg.contest
        cstate = self._resolve_registration_state()
        active_regs = list(cstate.get("active_registration_ids") or [])
        ended_regs = list(cstate.get("ended_registration_ids") or [])
        upcoming_regs = list(cstate.get("upcoming_registration_ids") or [])
        payload: dict[str, Any] = {
            "activity": entry.activity,
            "language": entry.language or self.cfg.language_code or "jpn",
            "amount": entry.amount,
            "unit": entry.unit,
            "title": display,
            "title_base": entry.title,
            "season": entry.season,
            "episode": entry.episode,
            "series_key": entry.series_key,
            "timestamp": entry.timestamp.isoformat() if entry.timestamp else None,
            "score_estimate": entry.tadoku_score_estimate,
            "source": entry.source,
            "local_id": entry.id,
            "contest": {
                "name": cstate.get("race_contest_name") or (contest.name if contest else None),
                "contest_id": cstate.get("race_contest_id") or (contest.contest_id if contest else None),
                "registration_id": active_regs[0] if active_regs else (contest.registration_id if contest else None),
                "registration_ids": active_regs,
                "skipped_ended_registration_ids": ended_regs,
                "skipped_upcoming_registration_ids": upcoming_regs,
            },
        }
        if _is_two_column_pages(entry.unit) and self._activity_id(entry) == 1 and entry.amount:
            orig = float(entry.amount)
            payload["two_column_conversion"] = {
                "original_unit": entry.unit,
                "original_amount": orig,
                "converted_unit": "pages",
                "converted_amount": round(orig * 1.6, 2),
                "note": f"({orig:g} two-col pages)",
            }
        return payload

    def _activity_id(self, entry: LogEntry) -> int:
        key = (entry.activity or "listening").strip().lower()
        return ACTIVITY_IDS.get(key, 2)

    def _duration_seconds(self, entry: LogEntry) -> Optional[int]:
        unit = (entry.unit or "").lower().replace(" ", "_")
        if unit in (
            "minutes",
            "minute",
            "min",
            "minutes_high_density",
            "minute_high_density",
        ):
            return max(1, int(round(float(entry.amount) * 60)))
        if unit in ("seconds", "second", "sec"):
            return max(1, int(round(float(entry.amount))))
        return None

    def _content_type_tag(self, entry: LogEntry) -> Optional[str]:
        """Media-type tag only (book, anime, vn, …). Never platform/source."""
        ct = (entry.content_type or "").strip().lower()
        if ct in CONTENT_TYPE_TAGS:
            return CONTENT_TYPE_TAGS[ct]
        # YouTube logs sometimes only set source=
        src = (entry.source or "").strip().lower()
        if src == "youtube":
            return "youtube"
        if ct:
            # Unknown types: short slug, no spaces (visual novel → visual-novel)
            return ct.replace("_", "-").replace(" ", "-")[:32]
        return None

    def _tags_for(self, entry: LogEntry) -> list[str]:
        """
        Build tadoku.app tags: media type only (book, anime, manga, vn, …).

        Do not tag platform/source (plex, hoshi, gsm, extension) or series
        titles — full titles go in description. Long JP title tags make
        tadoku.app 500. GSM visual novels tag as ``vn`` like any other VN log.
        """
        type_tag = self._content_type_tag(entry)
        if type_tag:
            return [type_tag]
        return ["immersion"]

    def _is_youtube(self, entry: LogEntry) -> bool:
        ct = (entry.content_type or "").strip().lower()
        src = (entry.source or "").strip().lower()
        return ct == "youtube" or src == "youtube"

    def _youtube_url_for(self, entry: LogEntry) -> Optional[str]:
        """Resolve watch URL from notes (url=…) or source_ref video_id."""
        notes = entry.notes or ""
        for part in notes.split(";"):
            part = part.strip()
            if part.lower().startswith("url="):
                url = part[4:].strip()
                if url:
                    return url
        ref = (entry.source_ref or "").strip()
        if not ref:
            return None
        if ref.startswith("http://") or ref.startswith("https://"):
            return ref
        # New: video_id · Legacy: video_id:YYYY-MM-DD
        vid = ref.split(":")[0].strip()
        if not vid:
            return None
        return f"https://www.youtube.com/watch?v={vid}"

    def _description_for(self, entry: LogEntry) -> str:
        """Tadoku log description (title + SxxExx). YouTube: TITLE LINK."""
        description = export_title(entry)
        if not description.strip():
            description = entry.title or "immersion log"
        if self._is_youtube(entry):
            link = self._youtube_url_for(entry)
            if link and link not in description:
                description = f"{description} {link}".strip()
        return description

    def _resolve_unit_key(self, entry: LogEntry, activity_id: int) -> str:
        """Canonical amount keys are scoped to reading/writing, never UUIDs."""
        unit = (entry.unit or "").lower().replace("_", " ").replace("-", " ").strip()
        if unit in _TWO_COLUMN_UNIT_ALIASES and activity_id == 1:
            return "pages"
        aliases = {
            "page": "pages", "pages": "pages",
            "comic page": "pages", "comic pages": "pages",
            "character": "characters", "characters": "characters", "chars": "characters",
            "sentence": "sentences", "sentences": "sentences",
        }
        key = aliases.get(unit)
        if key is not None and activity_id in (1, 3):
            return key
        raise ValueError(
            f"Tadoku does not support amount unit {entry.unit!r} for activity {activity_id}"
        )

    def _api_body(self, entry: LogEntry) -> dict[str, Any]:
        activity_id = self._activity_id(entry)
        lang = normalize_tadoku_language(
            entry.language or self.cfg.language_code or "jpn",
            default=(self.cfg.language_code or "jpn"),
        )

        # Always put season/episode into description (Tadoku has no separate fields)
        body: dict[str, Any] = {
            "language_code": lang,
            "activity_id": activity_id,
            "tags": self._tags_for(entry),
            "description": self._description_for(entry),
        }
        cstate = self._resolve_registration_state()
        active_regs = list(cstate.get("active_registration_ids") or [])
        ended_regs = list(cstate.get("ended_registration_ids") or [])
        upcoming_regs = list(cstate.get("upcoming_registration_ids") or [])
        if ended_regs:
            logger.warning(
                "Tadoku submit excluding ended contest registration(s): %s",
                ended_regs,
            )
        if upcoming_regs:
            logger.info(
                "Tadoku submit deferring upcoming contest registration(s): %s",
                upcoming_regs,
            )
        if active_regs:
            body["registration_ids"] = active_regs

        duration = self._duration_seconds(entry)
        if entry.amount is None or float(entry.amount) <= 0:
            raise ValueError("log has no positive amount/duration to submit")
        if duration is not None:
            # Timed logs have no amount unit in the current API, including
            # reading/writing sessions measured in time.
            body["duration_seconds"] = duration
        else:
            body["unit_key"] = self._resolve_unit_key(entry, activity_id)
            if _is_two_column_pages(entry.unit) and activity_id == 1:
                orig_amt = float(entry.amount)
                body["amount"] = round(orig_amt * 1.6, 2)
                note_tag = f"({orig_amt:g} two-col pages)"
                if note_tag not in body["description"]:
                    body["description"] = f"{body['description']} {note_tag}".strip()
            else:
                body["amount"] = float(entry.amount)

        return body

    def _write_export(self, entry: LogEntry, extra: Optional[dict] = None) -> str:
        payload = self.to_local_payload(entry)
        if extra:
            payload["api"] = extra
        remote_id = f"export-{uuid.uuid4().hex[:12]}"
        path = self.export_dir / f"{remote_id}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return remote_id

    def submit(self, entry: LogEntry) -> tuple[bool, Optional[str], Optional[str]]:
        """
        Returns (success, remote_id, error_message).
        """
        # Explicit dry_run, live_submit off, or test/dry-run guard → local export only
        if self.dry_run or not self.cfg.live_submit or live_submit_blocked():
            try:
                mode = "local_export_only"
                if live_submit_blocked():
                    mode = "blocked_test_or_dry_run"
                rid = self._write_export(
                    entry,
                    {
                        "mode": mode,
                        "contest": self.cfg.contest.name if self.cfg.contest else None,
                    },
                )
                return True, rid, None
            except Exception as exc:  # noqa: BLE001
                return False, None, str(exc)

        cookie = self._cookie_for_submit()
        if not cookie:
            try:
                rid = self._write_export(
                    entry,
                    {
                        "mode": "blocked",
                        "reason": "missing_tadoku_auth",
                        "contest": self.cfg.contest.name if self.cfg.contest else None,
                    },
                )
            except Exception:  # noqa: BLE001
                rid = None
            return (
                False,
                rid,
                "Tadoku credentials not configured — save username/password "
                "on the queue page. See docs/TADOKU.md",
            )

        try:
            return self._submit_live(entry, cookie)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Tadoku submit failed")
            try:
                self._write_export(entry, {"error": str(exc)})
            except Exception:  # noqa: BLE001
                pass
            return False, None, str(exc)

    def _submit_live(
        self, entry: LogEntry, cookie: str
    ) -> tuple[bool, Optional[str], Optional[str]]:
        """POST once; on 401 re-login once and retry exactly once."""

        def _post(active_cookie: str) -> tuple[httpx.Response, dict[str, Any]]:
            headers = {
                "Content-Type": "application/json",
                "Cookie": active_cookie,
                "Origin": "https://tadoku.app",
                "Referer": "https://tadoku.app/logs/new",
            }
            with httpx.Client(
                timeout=30.0, headers=headers, follow_redirects=True
            ) as client:
                req_body = self._api_body(entry)
                logger.info(
                    "Tadoku submit local_id=%s contest=%s body_keys=%s",
                    entry.id,
                    self.cfg.contest.name if self.cfg.contest else None,
                    list(req_body.keys()),
                )
                resp = client.post(f"{self.api_base}/logs", json=req_body)
                return resp, req_body

        r, body = _post(cookie)
        if r.status_code == 401:
            mark_session_invalid(
                f"submit HTTP {r.status_code}",
                http_status=r.status_code,
            )
            new_cookie = self._relogin_after_401()
            if new_cookie:
                r, body = _post(new_cookie)
            if r.status_code == 401:
                mark_session_invalid(
                    f"submit HTTP {r.status_code} after re-login",
                    http_status=r.status_code,
                )
                err = (
                    f"HTTP {r.status_code}: Tadoku session rejected after re-login. "
                    "Check saved username/password (Refresh Tadoku login)."
                )
                self._write_export(entry, {"error": err, "request": body})
                return False, None, err

        if r.status_code != 200:
            body_txt = (r.text or "").strip()
            if not body_txt:
                # Empty 400s are common; spell out what we sent so Inbox can show it.
                body_txt = (
                    f"(empty response) language_code={body.get('language_code')!r} "
                    f"description={str(body.get('description') or '')[:100]!r} "
                    f"tags={body.get('tags')!r} "
                    f"amount={body.get('amount')!r} unit_key={body.get('unit_key')!r}"
                )
            else:
                body_txt = body_txt[:500]
            err = f"HTTP {r.status_code}: {body_txt}"
            self._write_export(entry, {"error": err, "request": body})
            return False, None, err
        data = r.json()
        remote_id = str(data.get("id") or f"tadoku-{uuid.uuid4().hex[:12]}")
        self._write_export(
            entry,
            {
                "mode": "live",
                "response": data,
                "request": body,
                "contest": self.cfg.contest.model_dump() if self.cfg.contest else None,
            },
        )
        return True, remote_id, None


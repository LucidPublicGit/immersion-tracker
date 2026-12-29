"""Dashboard goals, timezone-accurate rollups, streaks, immersion mix, and active works."""

from __future__ import annotations

import calendar
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.schemas import (
    ActiveContestSummaryOut,
    ActiveWorkOut as _BaseActiveWorkOut,
    DailyGoalProgressOut,
    DashboardSummaryOut,
    GoalsOut,
    GoalsProgressSummaryOut,
    GoalsUpdate,
    MixSliceOut,
    MixWindowOut,
    MonthGoalProgressOut,
    RollupBucketOut,
    StreakSummaryOut,
)
from app.core.timezone import (
    get_app_timezone_name,
    local_today,
    resolve_timezone,
    set_app_timezone_name,
    to_local_date,
)
from app.db.models import CatalogItem, HoshiBookBucket, LogEntry, MediaMetadata
from app.db.session import get_db
from app.media.season_progress import (
    known_franchise_season_totals,
    season_totals_from_metadata,
    seasons_locked_from_metadata,
)
from app.sheets.state import get_state, set_state

router = APIRouter()

GOALS_STATE_KEY = "dashboard:goals"
_GOAL_FIELDS = (
    "daily_minutes",
    "daily_characters",
    "daily_score",
    "monthly_score",
    "monthly_minutes",
    "monthly_characters",
)
_EXCLUDED_ACTIVE_STATUSES = frozenset({"finished", "dropped", "ignored"})
_SEASON_ROLLOVER_EXCLUDED_TYPES = frozenset(
    {
        "movie",
        "manga",
        "book",
        "novel",
        "audiobook",
        "visual_novel",
        "web_novel",
        "webnovel",
    }
)
_MAX_ACTIVE_WORKS = 8
_WEEKDAY_LABELS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class ActiveWorkOut(_BaseActiveWorkOut):
    last_season: Optional[int] = None
    next_episode: Optional[int] = None
    last_amount: Optional[float] = None
    last_unit: Optional[str] = None


class DayOfWeekPaceOut(BaseModel):
    day: str
    avg_points: float = 0.0
    avg_minutes: float = 0.0
    active_weeks: int = 0
    total_weeks: int = 4


class ConsistencySummaryOut(BaseModel):
    active_days_30d: int = 0
    window_days: int = 30
    active_rate_30d: float = 0.0
    active_days_7d: int = 0
    pace_7d_avg: float = 0.0
    pace_30d_avg: float = 0.0
    pace_delta_pct: Optional[float] = None
    pace_7d_minutes_avg: float = 0.0
    pace_30d_minutes_avg: float = 0.0
    pace_minutes_delta_pct: Optional[float] = None
    day_of_week: list[DayOfWeekPaceOut] = Field(default_factory=list)
    best_day: Optional[str] = None
    slump_day: Optional[str] = None
    best_day_minutes: Optional[str] = None
    slump_day_minutes: Optional[str] = None
    recovery_note: str = ""


class DashboardSummaryWithConsistencyOut(DashboardSummaryOut):
    active_works: list[ActiveWorkOut] = Field(default_factory=list)
    consistency: ConsistencySummaryOut = Field(default_factory=ConsistencySummaryOut)


@dataclass
class _Accumulator:
    minutes: float = 0.0
    characters: float = 0.0
    pages: float = 0.0
    comic_pages: float = 0.0
    score: float = 0.0
    logs: int = 0

    def add(self, unit: Optional[str], amount: Optional[float], score: Optional[float]) -> None:
        amt = float(amount or 0.0)
        unit_l = (unit or "").strip().lower()
        if unit_l in ("minutes", "minutes_high_density", "minute"):
            self.minutes += amt
        elif unit_l in ("characters", "character", "chars"):
            self.characters += amt
        elif unit_l in ("pages", "two_column_pages", "page"):
            self.pages += amt
        elif unit_l in ("comic_pages", "comic page", "comic_page"):
            self.comic_pages += amt
        self.score += float(score or 0.0)
        self.logs += 1

    def to_bucket(self) -> RollupBucketOut:
        return RollupBucketOut(
            minutes=round(self.minutes, 2),
            characters=round(self.characters, 2),
            pages=round(self.pages, 2),
            comic_pages=round(self.comic_pages, 2),
            score=round(self.score, 4),
            logs=self.logs,
        )


@dataclass
class _WorkAcc:
    key: str
    series_key: Optional[str]
    display_title: str
    content_type: str
    totals: _Accumulator = field(default_factory=_Accumulator)
    recent_30d_logs: int = 0
    recent_30d_score: float = 0.0
    last_logged_date: Optional[date] = None
    last_logged_ts: Optional[datetime] = None
    last_log_id: int = -1
    last_season: Optional[int] = None
    last_episode: Optional[int] = None
    last_episode_ts: Optional[datetime] = None
    last_episode_log_id: int = -1
    last_amount: Optional[float] = None
    last_unit: Optional[str] = None
    seen_titles: set[str] = field(default_factory=set)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_optional_nonneg_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if num < 0:
        return None
    return round(num, 4)


def load_goals(db: Session, *, tz_name: Optional[str] = None) -> GoalsOut:
    raw = get_state(db, GOALS_STATE_KEY)
    data: dict[str, Any] = {}
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                data = parsed
        except (TypeError, ValueError):
            data = {}
    resolved_tz = tz_name or get_app_timezone_name(db)
    kwargs: dict[str, Any] = {"timezone": resolved_tz}
    for field_name in _GOAL_FIELDS:
        kwargs[field_name] = _parse_optional_nonneg_float(data.get(field_name))
    return GoalsOut(**kwargs)


def save_goals(db: Session, body: GoalsUpdate) -> GoalsOut:
    if body.timezone is not None and body.timezone.strip():
        set_app_timezone_name(db, body.timezone)
    payload: dict[str, Optional[float]] = {}
    for field_name in _GOAL_FIELDS:
        val = getattr(body, field_name)
        payload[field_name] = round(float(val), 4) if val is not None else None
    set_state(db, GOALS_STATE_KEY, json.dumps(payload, ensure_ascii=False))
    return load_goals(db)


def _parse_iso_date(value: Any, tz_obj: ZoneInfo) -> Optional[date]:
    if not value:
        return None
    if isinstance(value, datetime):
        return to_local_date(value, tz_obj)
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    if not raw:
        return None
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.date()
        return dt.astimezone(timezone.utc).date()
    except ValueError:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None


def _resolve_active_contest_window(
    db: Session,
    *,
    tz_obj: ZoneInfo,
    now: Optional[datetime] = None,
) -> Optional[dict[str, Any]]:
    """
    Resolve active contest start/end dates from local DB state or contest cache.
    Never performs network calls.
    """
    from app.tadoku.client import load_active_contests_state, load_cached_registrations

    try:
        state = load_active_contests_state(db, now=now)
    except Exception:  # noqa: BLE001
        state = {}

    contests_meta = state.get("contests_meta") or {}
    cached_regs = load_cached_registrations(db)
    race_cid = str(state.get("race_contest_id") or "").strip()
    race_name = str(state.get("race_contest_name") or "").strip()
    active_reg_ids = list(state.get("active_registration_ids") or [])
    all_reg_ids = list(state.get("registration_ids") or [])

    candidates: list[dict[str, Any]] = []

    # 1. Exact match to configured race_contest_id in saved contests_meta or cached registrations
    if race_cid:
        for info in list(contests_meta.values()) + list(cached_regs):
            if isinstance(info, dict) and str(info.get("contest_id") or "").strip() == race_cid:
                candidates.append(info)

    # 2. Active registration IDs first, then any selected registration IDs
    for rid in active_reg_ids + [r for r in all_reg_ids if r not in active_reg_ids]:
        info = contests_meta.get(rid)
        if isinstance(info, dict):
            candidates.append(info)
        for reg in cached_regs:
            if str(reg.get("registration_id") or reg.get("id") or "").strip() == rid:
                candidates.append(reg)

    for info in candidates:
        s_date = _parse_iso_date(
            info.get("contest_start") or info.get("start") or info.get("start_date"),
            tz_obj,
        )
        e_date = _parse_iso_date(
            info.get("contest_end") or info.get("end") or info.get("end_date"),
            tz_obj,
        )
        if s_date and e_date and s_date <= e_date:
            return {
                "contest_id": str(info.get("contest_id") or race_cid or "").strip() or None,
                "contest_name": str(
                    info.get("contest_name")
                    or info.get("title")
                    or info.get("name")
                    or race_name
                    or "Active contest"
                ).strip(),
                "start_date": s_date,
                "end_date": e_date,
            }

    # 3. Fallback: local disk cache for race_contest_id (no network)
    if race_cid:
        try:
            from app.tadoku.contest_cache import CachePaths, _read_json

            paths = CachePaths.for_contest(race_cid)
            snap = _read_json(paths.snapshot)
            contest_obj = snap.get("contest") if isinstance(snap, dict) else None
            if isinstance(contest_obj, dict):
                s_date = _parse_iso_date(
                    contest_obj.get("contest_start") or contest_obj.get("start"),
                    tz_obj,
                )
                e_date = _parse_iso_date(
                    contest_obj.get("contest_end") or contest_obj.get("end"),
                    tz_obj,
                )
                if s_date and e_date and s_date <= e_date:
                    return {
                        "contest_id": str(contest_obj.get("id") or race_cid).strip() or race_cid,
                        "contest_name": str(
                            contest_obj.get("title")
                            or contest_obj.get("contest_title")
                            or contest_obj.get("name")
                            or race_name
                            or "Active contest"
                        ).strip(),
                        "start_date": s_date,
                        "end_date": e_date,
                    }
        except Exception:  # noqa: BLE001
            pass

    return None


def _compute_streaks(active_dates: set[date], today_local: date) -> StreakSummaryOut:
    if not active_dates:
        return StreakSummaryOut(
            current_days=0,
            longest_days=0,
            active_today=False,
            last_active_date=None,
        )

    active_today = today_local in active_dates
    past_or_today = [d for d in active_dates if d <= today_local]
    last_active = max(past_or_today) if past_or_today else max(active_dates)

    # Current streak: live if logged today OR logged yesterday (grace period for today)
    current_days = 0
    cursor: Optional[date] = None
    if active_today:
        cursor = today_local
    elif (today_local - timedelta(days=1)) in active_dates:
        cursor = today_local - timedelta(days=1)

    while cursor is not None and cursor in active_dates:
        current_days += 1
        cursor = cursor - timedelta(days=1)

    # Longest consecutive run across all recorded local dates
    ordered = sorted(active_dates)
    longest_days = 0
    run = 0
    prev: Optional[date] = None
    for d in ordered:
        if prev is not None and d == prev + timedelta(days=1):
            run += 1
        else:
            run = 1
        if run > longest_days:
            longest_days = run
        prev = d

    return StreakSummaryOut(
        current_days=current_days,
        longest_days=longest_days,
        active_today=active_today,
        last_active_date=last_active.isoformat() if last_active else None,
    )


def _finalize_mix_slices(buckets: dict[str, _Accumulator]) -> tuple[list[MixSliceOut], float, int]:
    total_score = sum(acc.score for acc in buckets.values())
    total_logs = sum(acc.logs for acc in buckets.values())
    total_minutes = sum(acc.minutes for acc in buckets.values())

    slices: list[MixSliceOut] = []
    for key, acc in buckets.items():
        if total_score > 0:
            share = (acc.score / total_score) * 100.0
        elif total_minutes > 0:
            share = (acc.minutes / total_minutes) * 100.0
        elif total_logs > 0:
            share = (acc.logs / total_logs) * 100.0
        else:
            share = 0.0
        slices.append(
            MixSliceOut(
                key=key,
                minutes=round(acc.minutes, 2),
                characters=round(acc.characters, 2),
                pages=round(acc.pages, 2),
                comic_pages=round(acc.comic_pages, 2),
                score=round(acc.score, 4),
                logs=acc.logs,
                share_pct=round(share, 1),
            )
        )
    slices.sort(
        key=lambda s: (s.score, s.minutes, s.characters, s.logs, s.key),
        reverse=True,
    )
    return slices, round(total_score, 4), total_logs


def _compute_goals_progress(
    targets: GoalsOut,
    today_bucket: RollupBucketOut,
    month_bucket: RollupBucketOut,
    today_local: date,
) -> GoalsProgressSummaryOut:
    today_progress: dict[str, DailyGoalProgressOut] = {}
    daily_pairs = (
        ("minutes", targets.daily_minutes, today_bucket.minutes),
        ("characters", targets.daily_characters, today_bucket.characters),
        ("score", targets.daily_score, today_bucket.score),
    )
    for metric, target, actual in daily_pairs:
        if target is not None and target > 0:
            pct = round((actual / target) * 100.0, 1)
            remaining = round(max(0.0, target - actual), 2)
            today_progress[metric] = DailyGoalProgressOut(
                target=round(target, 2),
                actual=round(actual, 2),
                pct=pct,
                remaining=remaining,
                met=actual >= target,
            )

    days_in_month = calendar.monthrange(today_local.year, today_local.month)[1]
    days_elapsed = max(1, today_local.day)
    month_progress: dict[str, MonthGoalProgressOut] = {}
    month_pairs = (
        ("score", targets.monthly_score, month_bucket.score),
        ("minutes", targets.monthly_minutes, month_bucket.minutes),
        ("characters", targets.monthly_characters, month_bucket.characters),
    )
    for metric, target, actual in month_pairs:
        if target is not None and target > 0:
            pct = round((actual / target) * 100.0, 1)
            remaining = round(max(0.0, target - actual), 2)
            daily_avg = actual / days_elapsed
            projected = daily_avg * days_in_month
            projected_pct = round((projected / target) * 100.0, 1)
            month_progress[metric] = MonthGoalProgressOut(
                target=round(target, 2),
                actual=round(actual, 2),
                pct=pct,
                remaining=remaining,
                met=actual >= target,
                daily_avg=round(daily_avg, 2),
                projected=round(projected, 2),
                projected_pct=projected_pct,
                on_pace=projected >= target,
                days_elapsed=days_elapsed,
                days_in_month=days_in_month,
            )

    return GoalsProgressSummaryOut(
        targets=targets,
        today_progress=today_progress,
        month_progress=month_progress,
    )


def _match_hoshi_bucket(
    work: _WorkAcc,
    by_sk: dict[str, HoshiBookBucket],
    by_title: dict[str, HoshiBookBucket],
) -> Optional[HoshiBookBucket]:
    if work.series_key and work.series_key in by_sk:
        return by_sk[work.series_key]
    title_l = work.display_title.strip().lower()
    if title_l and title_l in by_title:
        return by_title[title_l]
    for seen in work.seen_titles:
        if seen in by_title:
            return by_title[seen]
    return None


def _compute_consistency(
    *,
    daily_points: dict[date, float],
    daily_minutes: Optional[dict[date, float]] = None,
    active_dates_30d: set[date],
    today_local: date,
    streaks: StreakSummaryOut,
) -> ConsistencySummaryOut:
    window_days = 30
    cutoff_7d = today_local - timedelta(days=6)
    cutoff_28d = today_local - timedelta(days=27)
    cutoff_30d = today_local - timedelta(days=29)
    mins_map = daily_minutes or {}

    active_days_30d = len(active_dates_30d)
    active_rate_30d = round((active_days_30d / float(window_days)) * 100.0, 1)
    active_days_7d = sum(1 for d in active_dates_30d if cutoff_7d <= d <= today_local)

    total_7d_pts = sum(
        pts for d, pts in daily_points.items() if cutoff_7d <= d <= today_local
    )
    total_30d_pts = sum(
        pts for d, pts in daily_points.items() if cutoff_30d <= d <= today_local
    )
    raw_pace_7d = total_7d_pts / 7.0
    raw_pace_30d = total_30d_pts / float(window_days)
    pace_7d_avg = round(raw_pace_7d, 1)
    pace_30d_avg = round(raw_pace_30d, 1)

    if raw_pace_30d >= 0.05:
        pace_delta_pct: Optional[float] = round(
            ((raw_pace_7d - raw_pace_30d) / raw_pace_30d) * 100.0, 1
        )
    else:
        pace_delta_pct = None

    total_7d_mins = sum(
        mins for d, mins in mins_map.items() if cutoff_7d <= d <= today_local
    )
    total_30d_mins = sum(
        mins for d, mins in mins_map.items() if cutoff_30d <= d <= today_local
    )
    raw_mins_7d = total_7d_mins / 7.0
    raw_mins_30d = total_30d_mins / float(window_days)
    pace_7d_minutes_avg = round(raw_mins_7d, 1)
    pace_30d_minutes_avg = round(raw_mins_30d, 1)

    if raw_mins_30d >= 0.1:
        pace_minutes_delta_pct: Optional[float] = round(
            ((raw_mins_7d - raw_mins_30d) / raw_mins_30d) * 100.0, 1
        )
    else:
        pace_minutes_delta_pct = None

    # Last 28 days = exactly 4 occurrences per weekday (Mon=0..Sun=6)
    window_28d_dates = [today_local - timedelta(days=offset) for offset in range(28)]
    active_dates_28d = {d for d in active_dates_30d if cutoff_28d <= d <= today_local}
    day_of_week: list[DayOfWeekPaceOut] = []
    for wd in range(7):
        wd_dates = [d for d in window_28d_dates if d.weekday() == wd]
        total_weeks = len(wd_dates)
        active_weeks = sum(1 for d in wd_dates if d in active_dates_28d)
        wd_pts = sum(daily_points.get(d, 0.0) for d in wd_dates)
        wd_mins = sum(mins_map.get(d, 0.0) for d in wd_dates)
        avg_pts = round(wd_pts / float(total_weeks), 1) if total_weeks > 0 else 0.0
        avg_mins = round(wd_mins / float(total_weeks), 1) if total_weeks > 0 else 0.0
        day_of_week.append(
            DayOfWeekPaceOut(
                day=_WEEKDAY_LABELS[wd],
                avg_points=avg_pts,
                avg_minutes=avg_mins,
                active_weeks=active_weeks,
                total_weeks=total_weeks,
            )
        )

    max_avg = max((item.avg_points for item in day_of_week), default=0.0)
    min_avg = min((item.avg_points for item in day_of_week), default=0.0)

    best_day: Optional[str] = None
    if max_avg > 0.0:
        best_item = max(
            day_of_week,
            key=lambda item: (item.avg_points, item.active_weeks),
        )
        best_day = best_item.day

    slump_day: Optional[str] = None
    if (
        len(active_dates_28d) >= 2
        and max_avg > 0.0
        and max_avg > min_avg
        and ((max_avg - min_avg) / max_avg) >= 0.15
    ):
        slump_candidates = [item for item in day_of_week if item.day != best_day]
        if slump_candidates:
            slump_item = min(
                slump_candidates,
                key=lambda item: (item.avg_points, item.active_weeks),
            )
            slump_day = slump_item.day

    max_mins = max((item.avg_minutes for item in day_of_week), default=0.0)
    min_mins = min((item.avg_minutes for item in day_of_week), default=0.0)

    best_day_minutes: Optional[str] = None
    if max_mins > 0.0:
        best_m_item = max(
            day_of_week,
            key=lambda item: (item.avg_minutes, item.active_weeks),
        )
        best_day_minutes = best_m_item.day

    slump_day_minutes: Optional[str] = None
    if (
        len(active_dates_28d) >= 2
        and max_mins > 0.0
        and max_mins > min_mins
        and ((max_mins - min_mins) / max_mins) >= 0.15
    ):
        slump_m_candidates = [item for item in day_of_week if item.day != best_day_minutes]
        if slump_m_candidates:
            slump_m_item = min(
                slump_m_candidates,
                key=lambda item: (item.avg_minutes, item.active_weeks),
            )
            slump_day_minutes = slump_m_item.day

    effective_delta = (
        pace_delta_pct if pace_delta_pct is not None else pace_minutes_delta_pct
    )

    # Non-punitive, data-grounded coaching / recovery line
    if active_days_30d == 0:
        recovery_note = (
            "Start with a light 10–15 min session today to build your baseline."
        )
    elif streaks.current_days == 0:
        if active_days_30d >= 5:
            recovery_note = (
                f"Missed a day? You've still been active {active_days_30d} of the last 30 days "
                f"({active_rate_30d:.0f}%) — a quick 10-min session restarts momentum."
            )
        else:
            day_word = "day" if active_days_30d == 1 else "days"
            recovery_note = (
                f"You've logged {active_days_30d} active {day_word} in the last 30 days — "
                "a light 10-min session today builds your rhythm."
            )
    elif not streaks.active_today:
        if effective_delta is not None and effective_delta >= 10.0:
            recovery_note = (
                f"7-day pace is +{effective_delta:.0f}% above your 30-day baseline — "
                f"a quick session today keeps your {streaks.current_days}-day rhythm going."
            )
        else:
            recovery_note = (
                f"Active {active_days_30d} of the last 30 days ({active_rate_30d:.0f}%) — "
                f"a quick session today extends your {streaks.current_days}-day rhythm."
            )
    else:
        if effective_delta is not None and effective_delta >= 10.0:
            recovery_note = (
                f"7-day pace is +{effective_delta:.0f}% above your 30-day baseline "
                f"({active_days_30d}/30 active days)."
            )
        elif effective_delta is not None and effective_delta <= -15.0:
            recovery_note = (
                f"Lighter week ({effective_delta:.0f}% vs 30-day baseline), and you're still active "
                f"{active_days_30d}/30 days — steady beats burnout."
            )
        elif active_days_30d >= 24:
            recovery_note = (
                f"Strong regularity: active {active_days_30d} of the last 30 days "
                f"({active_rate_30d:.0f}%), right on your 30-day baseline."
            )
        else:
            recovery_note = (
                f"Logged today · active {active_days_30d} of the last 30 days "
                f"({active_rate_30d:.0f}%)."
            )

    return ConsistencySummaryOut(
        active_days_30d=active_days_30d,
        window_days=window_days,
        active_rate_30d=active_rate_30d,
        active_days_7d=active_days_7d,
        pace_7d_avg=pace_7d_avg,
        pace_30d_avg=pace_30d_avg,
        pace_delta_pct=pace_delta_pct,
        pace_7d_minutes_avg=pace_7d_minutes_avg,
        pace_30d_minutes_avg=pace_30d_minutes_avg,
        pace_minutes_delta_pct=pace_minutes_delta_pct,
        day_of_week=day_of_week,
        best_day=best_day,
        slump_day=slump_day,
        best_day_minutes=best_day_minutes,
        slump_day_minutes=slump_day_minutes,
        recovery_note=recovery_note,
    )


def _resolve_work_season_totals(
    work: _WorkAcc,
    meta_by_sk: dict[str, MediaMetadata],
) -> dict[int, int]:
    ct_l = (work.content_type or "").strip().lower()
    if ct_l in _SEASON_ROLLOVER_EXCLUDED_TYPES:
        return {}

    meta: Optional[MediaMetadata] = None
    sk = (work.series_key or "").strip()
    if sk:
        meta = meta_by_sk.get(sk)
        if meta is None and ":" in sk:
            _pref, slug = sk.split(":", 1)
            for alt_pref in ("anime", "show"):
                cand = meta_by_sk.get(f"{alt_pref}:{slug}")
                if cand is not None:
                    meta = cand
                    break

    from app.media.progress import _meta_length_fits_content_type

    meta_ok = _meta_length_fits_content_type(meta, ct_l)
    season_totals = season_totals_from_metadata(meta) if meta_ok else {}
    seasons_locked = seasons_locked_from_metadata(meta) if meta_ok else False
    if not seasons_locked:
        known_st = known_franchise_season_totals(
            series_key=sk,
            title=work.display_title,
        )
        if known_st:
            total_units = (
                int(meta.total_units) if (meta and meta_ok and meta.total_units) else 0
            )
            if not season_totals:
                season_totals = known_st
            elif len(season_totals) == 1 and len(known_st) > 1:
                season_totals = known_st
            elif (
                sum(season_totals.values()) < sum(known_st.values())
                and total_units <= max(season_totals.values())
            ):
                season_totals = known_st
    return season_totals


def compute_dashboard_summary(
    db: Session,
    *,
    tz_name: Optional[str] = None,
    now: Optional[datetime] = None,
) -> DashboardSummaryWithConsistencyOut:
    resolved_tz, tz_obj = resolve_timezone(tz_name, db=db)
    today_local = local_today(tz_obj, now=now)
    cutoff_7d = today_local - timedelta(days=6)
    cutoff_30d = today_local - timedelta(days=29)

    contest_window = _resolve_active_contest_window(db, tz_obj=tz_obj, now=now)

    # Load catalog items for canonical display titles & status filtering
    catalog_by_sk: dict[str, CatalogItem] = {}
    for item in db.query(CatalogItem).all():
        if item.series_key:
            catalog_by_sk[item.series_key.strip()] = item

    # Load Hoshi buckets for reading speed & ETA enrichment
    hoshi_by_sk: dict[str, HoshiBookBucket] = {}
    hoshi_by_title: dict[str, HoshiBookBucket] = {}
    for bucket in db.query(HoshiBookBucket).all():
        sk = (bucket.series_key or "").strip()
        if sk:
            prev = hoshi_by_sk.get(sk)
            if prev is None or (bucket.total_logged_seconds or 0) > (prev.total_logged_seconds or 0):
                hoshi_by_sk[sk] = bucket
        tl = (bucket.title or "").strip().lower()
        if tl:
            prev = hoshi_by_title.get(tl)
            if prev is None or (bucket.total_logged_seconds or 0) > (prev.total_logged_seconds or 0):
                hoshi_by_title[tl] = bucket

    today_acc = _Accumulator()
    last_7d_acc = _Accumulator()
    last_30d_acc = _Accumulator()
    this_month_acc = _Accumulator()
    contest_acc = _Accumulator()

    mix_ct: dict[str, dict[str, _Accumulator]] = {
        "7d": {},
        "30d": {},
        "year": {},
        "all": {},
    }
    mix_src: dict[str, dict[str, _Accumulator]] = {
        "7d": {},
        "30d": {},
        "year": {},
        "all": {},
    }

    active_dates: set[date] = set()
    active_dates_30d: set[date] = set()
    daily_points_30d: dict[date, float] = {}
    daily_minutes_30d: dict[date, float] = {}
    works_by_key: dict[str, _WorkAcc] = {}

    rows = (
        db.query(
            LogEntry.id,
            LogEntry.timestamp,
            LogEntry.content_type,
            LogEntry.title,
            LogEntry.series_key,
            LogEntry.source,
            LogEntry.amount,
            LogEntry.unit,
            LogEntry.tadoku_score_estimate,
            LogEntry.season,
            LogEntry.episode,
        )
        .filter(LogEntry.timestamp.isnot(None))
        .all()
    )

    for (
        row_id,
        ts,
        content_type,
        title,
        series_key,
        source,
        amount,
        unit,
        score,
        season,
        episode,
    ) in rows:
        if ts is None:
            continue
        ts_utc = _as_utc(ts)
        local_day = to_local_date(ts_utc, tz_obj)
        pts_val = float(score or 0.0)
        amt_val = float(amount or 0.0)
        unit_clean = (unit or "").strip()
        unit_l = unit_clean.lower()
        if amt_val > 0.0 or pts_val > 0.0:
            active_dates.add(local_day)

        ct_key = (content_type or "other").strip().lower() or "other"
        src_key = (source or "manual").strip().lower() or "manual"

        in_7d = cutoff_7d <= local_day <= today_local
        in_30d = cutoff_30d <= local_day <= today_local
        in_year = local_day.year == today_local.year

        if local_day == today_local:
            today_acc.add(unit, amount, score)
        if in_7d:
            last_7d_acc.add(unit, amount, score)
        if in_30d:
            last_30d_acc.add(unit, amount, score)
            if amt_val > 0.0 or pts_val > 0.0:
                active_dates_30d.add(local_day)
            if pts_val > 0.0:
                daily_points_30d[local_day] = daily_points_30d.get(local_day, 0.0) + pts_val
            if unit_l in ("minutes", "minutes_high_density", "minute") and amt_val > 0.0:
                daily_minutes_30d[local_day] = daily_minutes_30d.get(local_day, 0.0) + amt_val
        if local_day.year == today_local.year and local_day.month == today_local.month:
            this_month_acc.add(unit, amount, score)
        if contest_window is not None:
            if contest_window["start_date"] <= local_day <= contest_window["end_date"]:
                contest_acc.add(unit, amount, score)

        # Mix breakdown across selectable windows
        for win_key, match in (
            ("7d", in_7d),
            ("30d", in_30d),
            ("year", in_year),
            ("all", True),
        ):
            if not match:
                continue
            ct_slot = mix_ct[win_key].get(ct_key)
            if ct_slot is None:
                ct_slot = _Accumulator()
                mix_ct[win_key][ct_key] = ct_slot
            ct_slot.add(unit, amount, score)

            src_slot = mix_src[win_key].get(src_key)
            if src_slot is None:
                src_slot = _Accumulator()
                mix_src[win_key][src_key] = src_slot
            src_slot.add(unit, amount, score)

        # Work grouping for Active Works snapshot (cumulative totals for works touched in 30d)
        sk_clean = (series_key or "").strip()
        title_clean = (title or "").strip() or sk_clean or ct_key
        work_key = sk_clean if sk_clean else f"__title__:{ct_key}:{title_clean.lower()}"
        work = works_by_key.get(work_key)
        if work is None:
            cat = catalog_by_sk.get(sk_clean) if sk_clean else None
            work = _WorkAcc(
                key=work_key,
                series_key=sk_clean or None,
                display_title=(cat.display_title if cat and cat.display_title else title_clean),
                content_type=(cat.content_type if cat and cat.content_type else ct_key),
            )
            works_by_key[work_key] = work
        work.totals.add(unit, amount, score)
        work.seen_titles.add(title_clean.lower())
        if in_30d:
            work.recent_30d_logs += 1
            work.recent_30d_score += float(score or 0.0)
        rid = int(row_id or 0)
        is_newer = (
            work.last_logged_ts is None
            or ts_utc > work.last_logged_ts
            or (ts_utc == work.last_logged_ts and rid > work.last_log_id)
        )
        if is_newer:
            work.last_logged_ts = ts_utc
            work.last_log_id = rid
            work.last_logged_date = local_day
            if amt_val > 0.0:
                work.last_amount = round(amt_val, 2)
            if unit_clean:
                work.last_unit = unit_clean
            if not (work.series_key and work.series_key in catalog_by_sk):
                work.display_title = title_clean
                work.content_type = ct_key
        if episode is not None and int(episode) >= 0:
            is_newer_ep = (
                work.last_episode_ts is None
                or ts_utc > work.last_episode_ts
                or (ts_utc == work.last_episode_ts and rid > work.last_episode_log_id)
            )
            if is_newer_ep:
                work.last_episode_ts = ts_utc
                work.last_episode_log_id = rid
                work.last_episode = int(episode)
                if season is not None:
                    work.last_season = int(season)
        elif season is not None and (is_newer or work.last_season is None):
            work.last_season = int(season)

    today_bucket = today_acc.to_bucket()
    last_7d_bucket = last_7d_acc.to_bucket()
    last_30d_bucket = last_30d_acc.to_bucket()
    this_month_bucket = this_month_acc.to_bucket()

    active_contest_out: Optional[ActiveContestSummaryOut] = None
    if contest_window is not None:
        s_date: date = contest_window["start_date"]
        e_date: date = contest_window["end_date"]
        days_total = max(1, (e_date - s_date).days + 1)
        if today_local < s_date:
            days_elapsed = 0
            days_remaining = days_total
            ended = False
        elif today_local > e_date:
            days_elapsed = days_total
            days_remaining = 0
            ended = True
        else:
            days_elapsed = (today_local - s_date).days + 1
            days_remaining = (e_date - today_local).days
            ended = False
        c_bucket = contest_acc.to_bucket()
        active_contest_out = ActiveContestSummaryOut(
            **c_bucket.model_dump(),
            contest_id=contest_window.get("contest_id"),
            contest_name=contest_window.get("contest_name") or "",
            start_date=s_date.isoformat(),
            end_date=e_date.isoformat(),
            days_elapsed=days_elapsed,
            days_total=days_total,
            days_remaining=days_remaining,
            ended=ended,
        )

    streaks = _compute_streaks(active_dates, today_local)
    consistency = _compute_consistency(
        daily_points=daily_points_30d,
        daily_minutes=daily_minutes_30d,
        active_dates_30d=active_dates_30d,
        today_local=today_local,
        streaks=streaks,
    )
    targets = load_goals(db, tz_name=resolved_tz)
    goals_summary = _compute_goals_progress(
        targets, today_bucket, this_month_bucket, today_local
    )

    mix_out: dict[str, MixWindowOut] = {}
    for win_key in ("7d", "30d", "year", "all"):
        ct_slices, total_score, total_logs = _finalize_mix_slices(mix_ct[win_key])
        src_slices, _, _ = _finalize_mix_slices(mix_src[win_key])
        mix_out[win_key] = MixWindowOut(
            by_content_type=ct_slices,
            by_source=src_slices,
            total_score=total_score,
            total_logs=total_logs,
        )

    # Active works: top 8 recent 30d works (excluding finished/dropped/ignored catalog works)
    recent_works: list[_WorkAcc] = []
    for work in works_by_key.values():
        if work.recent_30d_logs <= 0 or work.last_logged_date is None:
            continue
        if work.series_key:
            cat = catalog_by_sk.get(work.series_key)
            if cat and (cat.progress_status or "").strip().lower() in _EXCLUDED_ACTIVE_STATUSES:
                continue
        recent_works.append(work)

    recent_works.sort(
        key=lambda w: (
            w.last_logged_ts or datetime.min.replace(tzinfo=timezone.utc),
            w.recent_30d_score,
            w.totals.logs,
        ),
        reverse=True,
    )

    top_works = recent_works[:_MAX_ACTIVE_WORKS]

    # Batch-load MediaMetadata once (at most 1 SQL query) for top episodic active works
    # so season-boundary rollover matches /api/progress & Quick Log without N+1 queries.
    meta_candidate_keys: set[str] = set()
    for work in top_works:
        if (
            work.series_key
            and work.last_season is not None
            and work.last_episode is not None
            and (work.content_type or "").strip().lower() not in _SEASON_ROLLOVER_EXCLUDED_TYPES
        ):
            sk = work.series_key.strip()
            if sk:
                meta_candidate_keys.add(sk)
                if ":" in sk:
                    _pref, slug = sk.split(":", 1)
                    if slug:
                        for alt_pref in ("anime", "show"):
                            meta_candidate_keys.add(f"{alt_pref}:{slug}")

    meta_by_sk: dict[str, MediaMetadata] = {}
    if meta_candidate_keys:
        for m in (
            db.query(MediaMetadata)
            .filter(MediaMetadata.series_key.in_(sorted(meta_candidate_keys)))
            .all()
        ):
            if m.series_key:
                meta_by_sk[m.series_key.strip()] = m

    active_works_out: list[ActiveWorkOut] = []
    for work in top_works:
        bucket = _match_hoshi_bucket(work, hoshi_by_sk, hoshi_by_title)
        chars_per_hour: Optional[float] = None
        est_rem_hours: Optional[float] = None
        pos_chars: Optional[int] = None
        total_book_chars: Optional[int] = None
        pct_complete: Optional[float] = None

        if bucket is not None:
            logged_secs = float(bucket.total_logged_seconds or 0.0)
            pending_secs = float(bucket.pending_seconds or 0.0)
            total_secs = logged_secs + pending_secs
            logged_chars = float(bucket.total_logged_chars or 0.0)
            pending_chars = float(bucket.pending_chars or 0.0)
            speed_chars = logged_chars + pending_chars
            if speed_chars <= 0 and logged_secs > 0:
                speed_chars = float(work.totals.characters or 0.0)
            if logged_secs > 0 and speed_chars > 0 and total_secs > 0:
                chars_per_hour = round(speed_chars * 3600.0 / total_secs, 1)

            if bucket.position_chars is not None:
                pos_chars = int(bucket.position_chars)
            if bucket.book_total_chars is not None and int(bucket.book_total_chars) > 0:
                total_book_chars = int(bucket.book_total_chars)
            if pos_chars is not None and total_book_chars is not None and total_book_chars > 0:
                pct_complete = round(min(100.0, (pos_chars / total_book_chars) * 100.0), 1)
                if chars_per_hour is not None and chars_per_hour > 0:
                    rem_chars = max(0, total_book_chars - pos_chars)
                    est_rem_hours = round(rem_chars / chars_per_hour, 2)

        cat_item = catalog_by_sk.get(work.series_key) if work.series_key else None
        resolved_last_unit = work.last_unit or (
            (cat_item.default_unit or "").strip() if cat_item else ""
        ) or None
        resolved_season = work.last_season
        next_ep = (work.last_episode + 1) if work.last_episode is not None else None
        if resolved_season is not None and next_ep is not None:
            season_totals = _resolve_work_season_totals(work, meta_by_sk)
            season_cap = season_totals.get(int(resolved_season))
            if season_cap is not None and season_cap > 0 and next_ep > season_cap:
                resolved_season = int(resolved_season) + 1
                next_ep = 1

        active_works_out.append(
            ActiveWorkOut(
                display_title=work.display_title,
                content_type=work.content_type,
                series_key=work.series_key,
                hours=round(work.totals.minutes / 60.0, 2),
                minutes=round(work.totals.minutes, 2),
                characters=round(work.totals.characters, 2),
                pages=round(work.totals.pages, 2),
                comic_pages=round(work.totals.comic_pages, 2),
                score=round(work.totals.score, 4),
                logs=work.totals.logs,
                recent_30d_logs=work.recent_30d_logs,
                last_logged_date=work.last_logged_date.isoformat(),
                chars_per_hour=chars_per_hour,
                estimated_remaining_hours=est_rem_hours,
                position_chars=pos_chars,
                book_total_chars=total_book_chars,
                percent_complete=pct_complete,
                last_season=resolved_season,
                next_episode=next_ep,
                last_amount=work.last_amount,
                last_unit=resolved_last_unit,
            )
        )

    return DashboardSummaryWithConsistencyOut(
        timezone=resolved_tz,
        today_date=today_local.isoformat(),
        today=today_bucket,
        last_7d=last_7d_bucket,
        last_30d=last_30d_bucket,
        this_month=this_month_bucket,
        active_contest=active_contest_out,
        streaks=streaks,
        goals=goals_summary,
        mix=mix_out,
        active_works=active_works_out,
        consistency=consistency,
    )


@router.get("/goals", response_model=GoalsOut)
def get_goals(db: Session = Depends(get_db)):
    """Return persisted daily/monthly immersion targets and active timezone."""
    return load_goals(db)


@router.put("/goals", response_model=GoalsOut)
def put_goals(body: GoalsUpdate, db: Session = Depends(get_db)):
    """Persist daily/monthly immersion targets (and optional IANA timezone)."""
    try:
        return save_goals(db, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/dashboard/summary", response_model=DashboardSummaryWithConsistencyOut)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    tz: Optional[str] = Query(
        None,
        description="Optional IANA timezone override (default: app timezone)",
    ),
):
    """Return timezone-accurate rollups, streaks, goals progress, immersion mix, and active works."""
    try:
        return compute_dashboard_summary(db, tz_name=tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

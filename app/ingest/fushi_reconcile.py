"""Conservative manga credit planning. Pure inspection; never creates logs.

Fushi's aggregate page counts do not identify which pages were read. A linked
volume alone cannot establish overlap with Mokuro. Require explicit, confirmed
page coverage; never derive it from a bookmark, total, or title match.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MangaEditionLink:
    fushi_media_key: str
    mokuro_volume_id: str
    page_count: int
    # Fingerprint of the same ordered page manifest, not just the display title.
    page_manifest_sha256: str
    edition_confirmed: bool = False


def _ranges(values, page_count):
    if not isinstance(values, (list, tuple)) or len(values) > 10000:
        raise ValueError("Expected at most 10000 page ranges")
    result = []
    for pair in values:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError("Expected zero-based half-open [start, end] page ranges")
        start, end = pair
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= page_count:
            raise ValueError("Page range is outside the linked edition")
        result.append((start, end))
    merged = []
    for start, end in sorted(result):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def plan_manga_credit(link: MangaEditionLink, *, confirmed_read_ranges=None,
                      already_credited_ranges=(), origin="unknown"):
    """Return uncovered ranges, or an explicit blocker when evidence is absent.

    `origin` is supplied by the evidence collector; this is not an attestation
    service. Importers must not label aggregate counters as confirmed coverage.
    Result is a plan only, even when coverage has been manually confirmed.
    """
    if not isinstance(link, MangaEditionLink):
        raise ValueError("An explicit edition link is required")
    if type(link.page_count) is not int or not 0 < link.page_count <= 100000:
        raise ValueError("Invalid edition page count")
    if (not isinstance(link.page_manifest_sha256, str)
            or len(link.page_manifest_sha256) != 64
            or any(c not in "0123456789abcdef" for c in link.page_manifest_sha256)):
        raise ValueError("Expected SHA-256 of the ordered page manifest")
    if any(not isinstance(value, str) or not value or len(value) > 1024
           for value in (link.fushi_media_key, link.mokuro_volume_id)):
        raise ValueError("Both reader identities must be nonempty strings, max 1024 characters")
    if type(link.edition_confirmed) is not bool:
        raise ValueError("Edition confirmation must be boolean")
    result = {"previewOnly": True, "writesPerformed": False,
              "fushiMediaKey": link.fushi_media_key, "mokuroVolumeId": link.mokuro_volume_id,
              "eligiblePages": 0, "uncoveredRanges": [], "overlapPages": 0,
              "readyForManualReview": False}
    if not link.edition_confirmed:
        return result | {"blocker": "edition_not_confirmed"}
    if confirmed_read_ranges is None:
        return result | {"blocker": "aggregate_counts_do_not_identify_page_coverage"}
    if origin not in ("manual_confirmed", "observed_read_coverage"):
        return result | {"blocker": "bookmark_or_imported_history_is_not_read_evidence"}
    read = _ranges(confirmed_read_ranges, link.page_count)
    credited = _ranges(already_credited_ranges, link.page_count)
    uncovered = []
    for start, end in read:
        cursor = start
        for left, right in credited:
            if right <= cursor:
                continue
            if left >= end:
                break
            if left > cursor:
                uncovered.append((cursor, left))
            cursor = max(cursor, right)
            if cursor >= end:
                break
        if cursor < end:
            uncovered.append((cursor, end))
    eligible = sum(end - start for start, end in uncovered)
    return result | {"blocker": None, "readyForManualReview": True,
                     "eligiblePages": eligible, "uncoveredRanges": [list(p) for p in uncovered],
                     "overlapPages": sum(end - start for start, end in read) - eligible}

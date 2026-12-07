from dataclasses import replace

import pytest

from app.ingest.fushi_reconcile import MangaEditionLink, plan_manga_credit


LINK = MangaEditionLink("fushi-key", "mokuro-uuid", 100, "a" * 64, True)


def test_missing_evidence_blocks_even_with_explicit_link():
    assert plan_manga_credit(LINK)["blocker"] == "aggregate_counts_do_not_identify_page_coverage"
    assert plan_manga_credit(replace(LINK, edition_confirmed=False))["blocker"] == "edition_not_confirmed"
    for origin in ("bookmark", "imported", "unknown"):
        result = plan_manga_credit(LINK, confirmed_read_ranges=[[0, 100]], origin=origin)
        assert result["eligiblePages"] == 0
        assert not result["readyForManualReview"]


def test_overlap_union_and_replay_never_add_reader_totals():
    result = plan_manga_credit(LINK, confirmed_read_ranges=[[10, 30], [20, 40], [60, 65]],
                              already_credited_ranges=[[0, 15], [25, 35]], origin="manual_confirmed")
    assert result["uncoveredRanges"] == [[15, 25], [35, 40], [60, 65]]
    assert result["eligiblePages"] == 20
    assert result["overlapPages"] == 15
    replay = plan_manga_credit(LINK, confirmed_read_ranges=[[10, 40], [60, 65]],
                              already_credited_ranges=[[0, 40], [60, 65]], origin="manual_confirmed")
    assert replay["eligiblePages"] == 0
    assert result["previewOnly"] and not result["writesPerformed"]


@pytest.mark.parametrize("ranges", [[[0, 101]], [[-1, 1]], [[2, 1]], [[1, 1]], [[True, 2]], [[1.0, 2]]])
def test_bad_coverage_rejected(ranges):
    with pytest.raises(ValueError):
        plan_manga_credit(LINK, confirmed_read_ranges=ranges, origin="manual_confirmed")


def test_manifest_required_not_title_matching():
    with pytest.raises(ValueError):
        plan_manga_credit(replace(LINK, page_manifest_sha256="same title"))

from __future__ import annotations

import pytest

from app.schemas import Entry
from app.stats import compute_stats


def entry(id_: int, title: str, year: int, rating: float | None, votes: int, runtime: int | None):
    return Entry(
        id=id_,
        title=title,
        year=year,
        rating=rating,
        vote_count=votes,
        runtime=runtime,
    )


def test_weighted_average_discounts_low_vote_entries():
    entries = [
        entry(1, "A", 2000, 9.0, 10, 100),
        entry(2, "B", 2001, 6.0, 1000, 100),
    ]
    stats = compute_stats(entries)
    assert stats.unweighted_average_rating == 7.5
    assert stats.weighted_average_rating == pytest.approx(6.03, abs=0.01)


def test_runtime_totals_and_rating_per_hour():
    entries = [
        entry(1, "A", 2000, 8.0, 1000, 120),
        entry(2, "B", 2001, 7.0, 1000, 60),
        entry(3, "C", 2002, 7.0, 1000, None),
    ]
    stats = compute_stats(entries)
    assert stats.total_runtime_minutes == 180
    assert stats.total_runtime_hours == 3.0
    assert stats.weighted_average_rating == pytest.approx(7.33, abs=0.01)
    assert stats.rating_per_hour == pytest.approx(2.443, abs=0.01)


def test_trends():
    improving = [
        entry(1, "A", 2000, 6.0, 100, 100),
        entry(2, "B", 2001, 7.0, 100, 100),
        entry(3, "C", 2002, 8.0, 100, 100),
    ]
    declining = [
        entry(1, "A", 2000, 8.5, 100, 100),
        entry(2, "B", 2001, 7.0, 100, 100),
        entry(3, "C", 2002, 6.0, 100, 100),
    ]
    flat = [
        entry(1, "A", 2000, 7.0, 100, 100),
        entry(2, "B", 2001, 7.02, 100, 100),
    ]
    assert compute_stats(improving).trend == "improving"
    assert compute_stats(improving).trend_slope == pytest.approx(1.0)
    assert compute_stats(declining).trend == "declining"
    assert compute_stats(flat).trend == "flat"


def test_best_and_worst_tie_break_on_votes():
    entries = [
        entry(1, "Low votes", 2000, 8.0, 10, 100),
        entry(2, "High votes", 2001, 8.0, 5000, 100),
        entry(3, "Worst", 2002, 4.0, 9000, 100),
    ]
    stats = compute_stats(entries)
    assert stats.best_entry is not None and stats.best_entry.title == "High votes"
    assert stats.worst_entry is not None and stats.worst_entry.title == "Worst"


def test_unrated_entries_are_ignored():
    entries = [
        entry(1, "Unrated", 2000, None, 0, 100),
        entry(2, "Rated", 2001, 7.5, 500, 100),
    ]
    stats = compute_stats(entries)
    assert stats.entry_count == 2
    assert stats.weighted_average_rating == 7.5
    assert stats.best_entry is not None and stats.best_entry.title == "Rated"


def test_empty_and_single_entry_are_safe():
    empty = compute_stats([])
    assert empty.entry_count == 0
    assert empty.weighted_average_rating is None
    assert empty.total_runtime_hours == 0.0
    assert empty.trend == "flat"
    assert empty.best_entry is None

    single = compute_stats([entry(1, "Only", 2000, 7.0, 100, 90)])
    assert single.trend == "flat"
    assert single.rating_per_hour == pytest.approx(4.667, abs=0.01)

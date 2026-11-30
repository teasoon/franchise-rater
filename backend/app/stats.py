"""Pure stats functions — no I/O, easy to unit test."""

from __future__ import annotations

from typing import Sequence

from .schemas import Entry, RankedEntry, Stats

TREND_FLAT_BAND = 0.05


def compute_stats(entries: Sequence[Entry]) -> Stats:
    ordered = sorted(entries, key=lambda e: (e.year is None, e.year or 0))
    rated = [e for e in ordered if e.rating is not None and e.rating > 0]

    weighted: float | None = None
    unweighted: float | None = None
    if rated:
        unweighted = round(sum(e.rating for e in rated) / len(rated), 2)  # type: ignore[arg-type]
        total_votes = sum(max(e.vote_count, 0) for e in rated)
        if total_votes > 0:
            weighted = round(
                sum(e.rating * max(e.vote_count, 0) for e in rated) / total_votes, 2  # type: ignore[operator]
            )
        else:
            weighted = unweighted

    runtime_minutes = sum(e.runtime for e in ordered if e.runtime and e.runtime > 0)
    hours = round(runtime_minutes / 60, 2)

    slope = _slope([(i, e.rating) for i, e in enumerate(ordered) if e.rating])
    if slope > TREND_FLAT_BAND:
        trend = "improving"
    elif slope < -TREND_FLAT_BAND:
        trend = "declining"
    else:
        trend = "flat"

    best = max(rated, key=lambda e: (e.rating or 0, e.vote_count), default=None)
    worst = min(rated, key=lambda e: (e.rating or 0, -e.vote_count), default=None)

    rating_per_hour = None
    if weighted is not None and hours > 0:
        rating_per_hour = round(weighted / hours, 3)

    return Stats(
        entry_count=len(ordered),
        weighted_average_rating=weighted,
        unweighted_average_rating=unweighted,
        total_runtime_minutes=runtime_minutes,
        total_runtime_hours=hours,
        rating_per_hour=rating_per_hour,
        trend=trend,
        trend_slope=round(slope, 3),
        best_entry=_ranked(best),
        worst_entry=_ranked(worst),
    )


def _ranked(entry: Entry | None) -> RankedEntry | None:
    if entry is None or entry.rating is None:
        return None
    return RankedEntry(id=entry.id, title=entry.title, rating=entry.rating)


def _slope(points: list[tuple[int, float]]) -> float:
    """Least-squares slope of rating over release order."""
    n = len(points)
    if n < 2:
        return 0.0
    sum_x = sum(x for x, _ in points)
    sum_y = sum(y for _, y in points)
    sum_xy = sum(x * y for x, y in points)
    sum_xx = sum(x * x for x, _ in points)
    denominator = n * sum_xx - sum_x * sum_x
    if denominator == 0:
        return 0.0
    return (n * sum_xy - sum_x * sum_y) / denominator

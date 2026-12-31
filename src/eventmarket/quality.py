"""Data-quality checks that run before any result is trusted.

The most expensive research mistake in this project came from a collector that fell behind: old quotes were stored
with new receive times, and looked like slow prices that could be traded. These checks make that visible.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FeedQuality:
    messages: int
    lag_p50_ms: float
    lag_p99_ms: float
    late_share: float  # share of messages received more than ``max_lag_ns`` after the exchange time stamp
    gaps: int
    gap_share: float  # share of the period without data
    negative_lag_share: float  # received "before" being sent: a clock problem
    usable: bool


def assess_feed(venue_ns, recv_ns, *, max_lag_ns: int = 1_000_000_000, max_gap_ns: int = 5_000_000_000,
                max_late_share: float = 0.01, max_gap_share: float = 0.01) -> FeedQuality:
    venue, recv = np.asarray(venue_ns, dtype=np.int64), np.asarray(recv_ns, dtype=np.int64)
    if venue.shape != recv.shape or venue.ndim != 1:
        raise ValueError("two one-dimensional arrays of the same length are needed")
    if len(venue) < 2:
        return FeedQuality(len(venue), float("nan"), float("nan"), float("nan"), 0, float("nan"), float("nan"), False)
    lag = recv - venue
    steps = np.diff(np.sort(recv))
    long = steps[steps > max_gap_ns]
    span = max(1, int(recv.max() - recv.min()))
    late, negative, gap_share = float(np.mean(lag > max_lag_ns)), float(np.mean(lag < 0)), float(long.sum() / span)
    usable = late <= max_late_share and gap_share <= max_gap_share and negative <= 0.001
    return FeedQuality(len(venue), float(np.median(lag) / 1e6), float(np.percentile(lag, 99) / 1e6), late, len(long),
                       gap_share, negative, usable)

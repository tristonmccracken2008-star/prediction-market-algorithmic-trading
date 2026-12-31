"""Statistical tests for trading research.

Trades on the same day share the same market conditions, so they are not independent. Intervals here resample whole
days. Thousands of ideas tested on the same data will produce some good-looking results by chance, so p-values are
adjusted for the number of tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class Interval:
    mean: float
    low: float
    high: float
    blocks: int


def block_bootstrap(values, blocks, *, level: float = 0.95, draws: int = 5000, seed: int = 0) -> Interval:
    """Percentile interval for the mean per trade, resampling whole blocks (for example days)."""
    values, blocks = np.asarray(values, dtype=float), np.asarray(blocks)
    if len(values) == 0 or values.shape != blocks.shape:
        raise ValueError("values and blocks must be non-empty and have the same length")
    _, index = np.unique(blocks, return_inverse=True)
    totals, counts = np.bincount(index, weights=values), np.bincount(index)
    picks = np.random.default_rng(seed).integers(0, len(totals), size=(draws, len(totals)))
    means = totals[picks].sum(axis=1) / counts[picks].sum(axis=1)
    tail = (1 - level) / 2
    low, high = np.quantile(means, [tail, 1 - tail])
    return Interval(float(values.mean()), float(low), float(high), len(totals))


def holm(p_values) -> np.ndarray:
    """Holm-adjusted p-values: control of the chance of even one false discovery across all the tests."""
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    adjusted = np.minimum(1.0, np.maximum.accumulate(p[order] * (len(p) - np.arange(len(p)))))
    result = np.empty_like(adjusted)
    result[order] = adjusted
    return result


def placebo_p_value(observed: float, placebo) -> float:
    """One-sided p-value against placebo results. The +1 terms mean it can never be zero."""
    placebo = np.asarray(placebo, dtype=float)
    return float((1 + np.sum(placebo >= observed)) / (1 + len(placebo)))


def placebo_draws_needed(alpha: float, tests: int) -> int:
    """Fewest placebo draws for which the strictest Holm step can be passed at all.

    With ``n`` draws the smallest possible p-value is ``1 / (n + 1)``. If that is above ``alpha / tests``, the test
    fails for every possible result.
    """
    return math.ceil(tests / alpha - 1e-9) - 1


def break_even_win_rate(price: float, fee: float = 0.0) -> float:
    """Win rate at which buying at ``price`` and holding to settlement earns nothing."""
    return price + fee


def rare_loss_power(price: float, fee: float, true_win_rate: float, trades: int, *, alpha: float = 0.05) -> float:
    """Exact probability that ``trades`` independent trades show an edge at one-sided level ``alpha``.

    The null hypothesis is a win rate equal to break-even. Real trades are clustered, so this is optimistic.
    """
    null_loss, true_loss = 1 - break_even_win_rate(price, fee), 1 - true_win_rate
    if not 0 < null_loss < 1:
        raise ValueError("price plus fee must be between 0 and 1")
    allowed = int(stats.binom.ppf(alpha, trades, null_loss))
    while allowed >= 0 and stats.binom.cdf(allowed, trades, null_loss) > alpha:
        allowed -= 1
    return 0.0 if allowed < 0 else float(stats.binom.cdf(allowed, trades, true_loss))


def trades_needed(price: float, fee: float, true_win_rate: float, *, power: float = 0.8, alpha: float = 0.05,
                  step: int = 25, limit: int = 200_000) -> int | None:
    """Smallest multiple of ``step`` from which the power stays at the target over the next five steps."""
    run = 0
    for n in range(step, limit + 1, step):
        run = run + 1 if rare_loss_power(price, fee, true_win_rate, n, alpha=alpha) >= power else 0
        if run == 6:
            return n - 5 * step
    return None

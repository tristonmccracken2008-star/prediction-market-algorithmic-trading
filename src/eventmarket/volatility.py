"""Volatility forecasting and the probability of finishing above a strike.

A contract that pays if a price finishes above a strike is mostly a volatility problem: the direction over a short
horizon is close to unpredictable, while the size of moves is not. This module has a textbook HAR model, an EWMA
baseline and a Student-t distribution. Every parameter is estimated from the data that is passed in.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import optimize, stats


def realized_variance(returns, window: int) -> np.ndarray:
    """Sum of squared returns over consecutive, non-overlapping windows."""
    returns = np.asarray(returns, dtype=float)
    usable = len(returns) // window * window
    return (returns[:usable].reshape(-1, window) ** 2).sum(axis=1)


def ewma_forecast(variance, decay: float = 0.94) -> np.ndarray:
    """One-step forecasts: element ``i`` uses only observations before ``i``."""
    variance = np.asarray(variance, dtype=float)
    forecast = np.empty_like(variance)
    forecast[0] = np.nan
    level = variance[0]
    for i in range(1, len(variance)):
        forecast[i] = level
        level = decay * level + (1 - decay) * variance[i]
    return forecast


@dataclass(frozen=True)
class HarModel:
    """Log realized variance regressed on its own averages over a short, a medium and a long window."""

    lags: tuple[int, int, int]
    coefficients: np.ndarray
    correction: float  # turns the forecast of the log into a forecast of the level

    @staticmethod
    def features(variance, lags) -> np.ndarray:
        """Row ``i`` uses only observations before ``i``. The first ``max(lags)`` rows are NaN."""
        variance = np.asarray(variance, dtype=float)
        total = np.concatenate([[0.0], np.cumsum(variance)])
        rows = np.full((len(variance), 1 + len(lags)), np.nan)
        start = max(lags)
        i = np.arange(start, len(variance))
        rows[start:, 0] = 1.0
        for column, lag in enumerate(lags, start=1):
            rows[start:, column] = np.log((total[i] - total[i - lag]) / lag)
        return rows

    @classmethod
    def fit(cls, variance, lags=(1, 24, 168)) -> "HarModel":
        variance = np.asarray(variance, dtype=float)
        x, y = cls.features(variance, lags)[max(lags):], np.log(variance[max(lags):])
        coefficients, *_ = np.linalg.lstsq(x, y, rcond=None)
        return cls(tuple(lags), coefficients, float(np.mean(np.exp(y - x @ coefficients))))

    def forecast(self, variance) -> np.ndarray:
        return np.exp(self.features(variance, self.lags) @ self.coefficients) * self.correction


def qlike(actual, forecast) -> np.ndarray:
    """QLIKE loss per observation. Lower is better; zero is a perfect forecast."""
    ratio = np.asarray(actual, dtype=float) / np.asarray(forecast, dtype=float)
    return ratio - np.log(ratio) - 1


def fit_student_t(standardized) -> tuple[float, float]:
    """Maximum-likelihood degrees of freedom and scale of a zero-mean Student-t."""
    x = np.asarray(standardized, dtype=float)

    def loss(parameters):
        return -np.sum(stats.t.logpdf(x, 2.05 + np.exp(parameters[0]), scale=np.exp(parameters[1])))

    result = optimize.minimize(loss, [np.log(6.0), np.log(np.std(x))], method="Nelder-Mead")
    return float(2.05 + np.exp(result.x[0])), float(np.exp(result.x[1]))


def probability_above(price, strike, variance, *, dof: float | None = None, scale: float = 1.0):
    """Probability that the price finishes above the strike, given the variance of the log return until expiry.

    ``dof=None`` uses a normal distribution, otherwise a Student-t. No drift is assumed.
    """
    z = np.log(np.asarray(strike, dtype=float) / price) / (np.sqrt(variance) * scale)
    return stats.norm.sf(z) if dof is None else stats.t.sf(z, dof)


def log_loss(probability, outcome) -> np.ndarray:
    p = np.clip(np.asarray(probability, dtype=float), 1e-9, 1 - 1e-9)
    return -np.where(np.asarray(outcome, dtype=bool), np.log(p), np.log(1 - p))

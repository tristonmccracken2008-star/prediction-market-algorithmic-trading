"""Walk-forward volatility forecasts on simulated returns.

Each model is fitted on the past only and scored on later periods. The second part compares a normal and a Student-t
distribution in the tails, where contracts look almost certain to pay or to fail.
"""

import numpy as np
from common import save, table
from scipy import stats

from eventmarket.statistics import block_bootstrap
from eventmarket.synthetic import stochastic_volatility_returns
from eventmarket.volatility import (HarModel, ewma_forecast, fit_student_t, log_loss, probability_above, qlike,
                                    realized_variance)

PERIODS, PER, FIRST_TEST, REFIT = 12000, 60, 4000, 1000
returns = stochastic_volatility_returns(PERIODS, PER, seed=21)
variance, move = realized_variance(returns, PER), returns.reshape(-1, PER).sum(axis=1)

previous = np.concatenate([[np.nan], variance[:-1]])
ewma = ewma_forecast(variance)
har, dof, scale, normal_scale = (np.full(PERIODS, np.nan) for _ in range(4))
for start in range(FIRST_TEST, PERIODS, REFIT):
    end = min(start + REFIT, PERIODS)
    model = HarModel.fit(variance[:start], lags=(1, 12, 72))
    forecast = model.forecast(variance)  # row i uses only observations before i
    har[start:end] = forecast[start:end]
    residual = move[72:start] / np.sqrt(forecast[72:start])
    dof[start:end], scale[start:end] = fit_student_t(residual)
    normal_scale[start:end] = np.std(residual)

test = slice(FIRST_TEST, PERIODS)
days = np.arange(FIRST_TEST, PERIODS) // 24
losses = {name: qlike(variance[test], f[test]) for name, f in
          (("Previous period", previous), ("EWMA", ewma), ("HAR", har))}
rows = []
for name, loss in losses.items():
    ci = block_bootstrap(loss - losses["EWMA"], days, seed=3)
    rows.append({"model": name, "qlike": round(float(loss.mean()), 4), "vs_ewma": round(ci.mean, 4),
                 "ci_low": round(ci.low, 4), "ci_high": round(ci.high, 4)})
table(rows)

# How often does the price move further than k forecast standard deviations, against what each distribution predicts?
size = np.abs(move[test]) / np.sqrt(har[test])
tails = []
for k in (2, 3, 4, 5):
    tails.append({"beyond_sd": k, "observed_pct": round(100 * float(np.mean(size > k)), 3),
                  "normal_pct": round(100 * float(np.mean(2 * stats.norm.sf(k / normal_scale[test]))), 3),
                  "student_t_pct": round(100 * float(np.mean(2 * stats.t.sf(k / scale[test], dof[test]))), 3)})
print()
table(tails)

# The same comparison as a forecast: contracts at many strikes, scored by log loss.
z = np.array([-4, -3, -2, -1, 0, 1, 2, 3, 4])
strikes = np.exp(z[None, :] * np.sqrt(har[test])[:, None])
outcome = move[test][:, None] > np.log(strikes)
wide = har[test][:, None]
normal = log_loss(probability_above(1.0, strikes, wide, scale=normal_scale[test][:, None]), outcome).mean(axis=1)
student = log_loss(stats.t.sf(np.log(strikes) / (np.sqrt(wide) * scale[test][:, None]), dof[test][:, None]),
                   outcome).mean(axis=1)
gain = block_bootstrap(student - normal, days, seed=5)
print(f"\nlog loss, Student-t minus normal: {gain.mean:+.5f} [{gain.low:+.5f}, {gain.high:+.5f}]")
save("06_volatility_forecast", "synthetic simulation",
     {"test_periods": PERIODS - FIRST_TEST, "qlike": rows, "tail_frequencies": tails,
      "student_t_minus_normal_log_loss": {"mean": round(gain.mean, 5), "ci95": [round(gain.low, 5), round(gain.high, 5)]}})

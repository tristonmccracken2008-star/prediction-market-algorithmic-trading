"""The research process on a small scale: many ideas, one honest test.

Two hundred random trading rules are tried on noise. The best one looks convincing before correction. The registry then
freezes one rule and its decision rule, opens the holdout once, and records the failure.
"""

import numpy as np
from common import save
from scipy import stats

from eventmarket.journal import Journal
from eventmarket.registry import ExperimentRegistry, RegistryError
from eventmarket.statistics import block_bootstrap, holm, placebo_draws_needed

rng = np.random.default_rng(12)
RULES, TRADES = 200, 400
train = rng.standard_normal((RULES, TRADES))  # no rule has any real edge
p_values = stats.norm.sf(train.mean(axis=1) * np.sqrt(TRADES))
best = int(np.argmin(p_values))
adjusted = float(holm(p_values)[best])
print(f"best of {RULES} rules: p = {p_values[best]:.4f} before correction, {adjusted:.2f} after")
print(f"rules with p < 0.05 before correction: {int(np.sum(p_values < 0.05))}; after: {int(np.sum(holm(p_values) < 0.05))}")
print(f"placebo draws needed before a 200-test Holm correction can be passed at all: {placebo_draws_needed(0.05, RULES):,}")

spec = {"hypothesis": f"rule {best} has a positive mean", "primary_metric": "mean result per trade",
        "decision_rule": "lower end of the 95% day-block interval above zero", "sample_size": TRADES, "trial_budget": 1}
registry = ExperimentRegistry(Journal())
registry.freeze("best-rule", spec)
registry.record_trial("best-rule", {"rule": best})
registry.open_holdout("best-rule", spec)
interval = block_bootstrap(rng.standard_normal(TRADES), np.arange(TRADES) // 10, seed=4)
verdict = "supported" if interval.low > 0 else "not supported"
registry.report("best-rule", {"mean": interval.mean, "low": interval.low, "high": interval.high, "verdict": verdict})
print(f"holdout: {interval.mean:+.3f} [{interval.low:+.3f}, {interval.high:+.3f}] -> {verdict}")
try:
    registry.open_holdout("best-rule", spec)
except RegistryError as error:
    print("second attempt:", error)
save("10_preregistered_experiment", "synthetic simulation",
     {"rules": RULES, "best_p_before": round(float(p_values[best]), 5), "best_p_after_holm": round(adjusted, 3),
      "placebo_draws_needed": placebo_draws_needed(0.05, RULES), "holdout_verdict": verdict})

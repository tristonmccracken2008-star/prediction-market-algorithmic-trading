import numpy as np
import pytest
from scipy import stats

from eventmarket.backtest import QuoteSeries, Signal, execute, markout
from eventmarket.journal import Journal
from eventmarket.market_making import MakerConfig, QueueBook, RestingOrder, simulate_maker
from eventmarket.registry import ExperimentRegistry, RegistryError
from eventmarket.statistics import (block_bootstrap, holm, placebo_draws_needed, placebo_p_value, rare_loss_power,
                                    trades_needed)
from eventmarket.synthetic import event_markets, stochastic_volatility_returns
from eventmarket.volatility import (HarModel, ewma_forecast, fit_student_t, probability_above, qlike,
                                    realized_variance)

QUOTES = QuoteSeries(np.array([0.0, 1.0, 2.0]), np.array([0.40, 0.50, 0.60]), np.array([0.42, 0.52, 0.62]),
                     np.array([5, 5, 5]), np.array([5, 0, 3]))


def test_execution_uses_the_quote_in_force_on_arrival():
    signal = Signal(0, 0, 0.5, True, 0.70)
    now = execute(signal, QUOTES, 0.0, 10, 0.1)
    assert (now.price, now.filled) == (0.42, 5) and now.fee == pytest.approx(0.1 * 0.42 * 0.58)
    assert execute(signal, QUOTES, 0.6, 10, 0.1) is None  # nothing on offer
    later = execute(signal, QUOTES, 1.6, 10, 0.1)
    assert (later.price, later.filled) == (0.62, 3)
    assert execute(Signal(0, 0, 0.5, True, 0.42), QUOTES, 1.6, 10, 0.1) is None  # price moved past the limit
    no = execute(Signal(0, 0, 0.5, False, 0.70), QUOTES, 0.0, 10, 0.0)
    assert no.price == pytest.approx(0.60) and no.net(False) == pytest.approx(0.40)
    assert markout(now, QUOTES, 1.5) == pytest.approx(0.61 - 0.42)


def test_synthetic_markets_are_fair():
    markets = event_markets(1500, step=5.0, seed=2)
    middle = len(markets[0].t) // 2
    p, y = np.array([m.fair[middle] for m in markets]), np.array([m.outcome_yes for m in markets])
    assert abs(np.mean(y - p)) < 4 * np.sqrt(np.mean(p * (1 - p)) / len(y))


def test_block_bootstrap_is_wider_for_clustered_data():
    rng = np.random.default_rng(0)
    days = np.repeat(np.arange(50), 20)
    values = rng.standard_normal(50)[days] + 0.1 * rng.standard_normal(1000)
    clustered, naive = block_bootstrap(values, days), block_bootstrap(values, np.arange(1000))
    assert clustered.high - clustered.low > 3 * (naive.high - naive.low)


def test_block_bootstrap_coverage():
    rng, hits = np.random.default_rng(1), 0
    for i in range(200):
        days = np.repeat(np.arange(40), 5)
        ci = block_bootstrap(rng.standard_normal(40)[days] + rng.standard_normal(200), days, draws=500, seed=i)
        hits += ci.low <= 0 <= ci.high
    assert 0.88 <= hits / 200 <= 0.99


def test_holm_and_placebo():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert placebo_p_value(5, [1, 2, 3]) == 0.25
    needed = placebo_draws_needed(0.05, 16)
    assert 1 / (needed + 1) <= 0.05 / 16 < 1 / needed


def test_power_matches_simulation():
    exact = rare_loss_power(0.90, 0.0, 0.95, 200)
    losses = np.random.default_rng(3).binomial(200, 0.05, 100_000)
    critical = max(k for k in range(50) if stats.binom.cdf(k, 200, 0.10) <= 0.05)
    assert exact == pytest.approx(np.mean(losses <= critical), abs=0.01)
    assert rare_loss_power(0.90, 0.0, 0.90, 200) <= 0.05
    n = trades_needed(0.90, 0.0, 0.95)
    assert rare_loss_power(0.90, 0.0, 0.95, n) >= 0.8


def test_registry_rules():
    spec = {"hypothesis": "h", "primary_metric": "m", "decision_rule": "d", "sample_size": 1, "trial_budget": 1}
    registry = ExperimentRegistry(Journal())
    with pytest.raises(RegistryError):
        registry.freeze("e", {"hypothesis": "h"})
    registry.freeze("e", spec)
    with pytest.raises(RegistryError):
        registry.freeze("e", spec)
    assert registry.record_trial("e", {}) == 0
    with pytest.raises(RegistryError):
        registry.record_trial("e", {})
    with pytest.raises(RegistryError):
        registry.open_holdout("e", {**spec, "decision_rule": "easier"})
    amended = {**spec, "sample_size": 2}
    registry.amend("e", amended, "larger sample")
    with pytest.raises(RegistryError):
        registry.report("e", {})
    registry.open_holdout("e", amended)
    for action in (lambda: registry.open_holdout("e", amended), lambda: registry.amend("e", spec, "x")):
        with pytest.raises(RegistryError):
            action()
    registry.report("e", {"verdict": "not supported"})


def test_forecasts_do_not_look_ahead():
    variance = realized_variance(stochastic_volatility_returns(400, 10, seed=1), 10)
    model = HarModel.fit(variance[:300], (1, 5, 20))
    changed = variance.copy()
    changed[350:] *= 100
    assert np.allclose(model.forecast(variance)[20:351], model.forecast(changed)[20:351])
    assert np.allclose(ewma_forecast(variance)[1:351], ewma_forecast(changed)[1:351])


def test_volatility_pieces():
    assert np.all(qlike([1, 2], [1, 2]) == 0) and qlike([1.0], [2.0])[0] > 0
    dof, scale = fit_student_t(0.5 * np.random.default_rng(4).standard_t(5, 20_000))
    assert dof == pytest.approx(5, rel=0.15) and scale == pytest.approx(0.5, rel=0.05)
    assert probability_above(100, 100, 0.01) == pytest.approx(0.5)
    assert probability_above(100, 90, 0.0001, dof=4) < probability_above(100, 90, 0.0001)


def test_queue_priority():
    book = QueueBook()
    first, second = book.add(RestingOrder("a", "ask", 50, 5)), book.add(RestingOrder("b", "ask", 50, 5))
    book.add(RestingOrder("c", "ask", 49, 2))
    assert [(f.owner, f.quantity) for f in book.take("buy", 8)] == [("c", 2), ("a", 5), ("b", 1)]
    assert not book.cancel(first) and book.cancel(second) and book.best("ask") is None


def test_adverse_selection_lowers_the_result():
    clean, toxic = simulate_maker(MakerConfig(informed=0.0)), simulate_maker(MakerConfig(informed=0.4))
    assert clean["net_cents"] == pytest.approx(2.0) and toxic["net_cents"] < 0
    assert toxic["informed_share_of_fills"] > 0.4  # fills are worse than the average trade: the maker is selected

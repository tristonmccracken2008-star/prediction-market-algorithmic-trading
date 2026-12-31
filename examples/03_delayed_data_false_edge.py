"""How a slow data collector creates a trading edge that does not exist.

The quotes in this simulated market are always correct, so no strategy can make money. A collector falls three seconds
behind and stores old quotes with new receive times. A backtest that trusts the receive time then finds quotes that
look slow, and reports a large profit. Against the real quotes, the recorded prices are gone, and paying the prices that
were really available loses the spread and the fee.
"""

from dataclasses import replace

import numpy as np
from common import BLUE, INK, ORANGE, figure, save, save_figure

from eventmarket.backtest import QuoteSeries, Signal, execute, fee_per_contract
from eventmarket.quality import assess_feed
from eventmarket.statistics import block_bootstrap
from eventmarket.synthetic import event_markets

LAG, MARGIN, FEE_RATE, LATENCY = 3.0, 0.03, 0.07, 0.2
markets = event_markets(1500, step=0.5, quote_delay=0.0, seed=11)


def signals(recorded: QuoteSeries, market):
    """First moment at which the fair value exceeds the recorded price by the fee and a margin."""
    index = np.clip(np.searchsorted(recorded.t, market.t, side="right") - 1, 0, None)
    ask, bid = recorded.ask[index], recorded.bid[index]
    yes = market.fair - ask - fee_per_contract(ask, FEE_RATE)
    no = bid - market.fair - fee_per_contract(bid, FEE_RATE)
    live = (market.t > 10) & (market.t < 590)
    hits = np.flatnonzero((np.maximum(yes, no) > MARGIN) & live)
    if len(hits):
        i = hits[0]
        buy_yes = bool(yes[i] >= no[i])
        price = ask[i] if buy_yes else 1 - bid[i]
        yield Signal(market.number, market.day, float(market.t[i]), buy_yes, float(price))


def true_value(trade, market):
    """Expected profit per contract, using the true probability that only the simulator knows."""
    fair = market.fair[np.searchsorted(market.t, trade.executed_t, side="right") - 1]
    return (fair if trade.buy_yes else 1 - fair) - trade.price - trade.fee


naive, real, unavailable = [], [], 0
for market in markets:
    q = market.quotes
    recorded = QuoteSeries(q.t + LAG, q.bid, q.ask, q.bid_size, q.ask_size)  # old quotes with new time stamps
    for signal in signals(recorded, market):
        believed = execute(signal, recorded, 0.0, 10, FEE_RATE)
        naive.append((believed.net(market.outcome_yes), market.day, true_value(believed, market)))
        unavailable += execute(signal, q, LATENCY, 10, FEE_RATE) is None
        actual = execute(replace(signal, limit=0.99), q, LATENCY, 10, FEE_RATE)  # pay whatever is really on offer
        real.append((actual.net(market.outcome_yes), market.day, true_value(actual, market)))

results = {}
for name, rows in (("naive_backtest", naive), ("same_signals_at_true_prices", real)):
    net, days, value = zip(*rows)
    ci = block_bootstrap(net, days, seed=1)
    results[name] = {"trades": len(rows), "cents_per_contract": round(100 * ci.mean, 2),
                     "ci95": [round(100 * ci.low, 2), round(100 * ci.high, 2)],
                     "expected_value_cents": round(100 * float(np.mean(value)), 2)}
    print(f"{name:28} n={len(rows):5}  {100 * ci.mean:+.2f} cents per contract "
          f"[{100 * ci.low:+.2f}, {100 * ci.high:+.2f}]  expected {100 * np.mean(value):+.2f}")
print(f"recorded prices that were no longer available: {unavailable} of {len(naive)}")

venue = (markets[0].t * 1e9).astype(np.int64)
quality = assess_feed(venue, venue + int(LAG * 1e9))
print(f"data-quality check: median lag {quality.lag_p50_ms:.0f} ms, usable = {quality.usable}")
assert not quality.usable
results |= {"recorded_price_unavailable_share": round(unavailable / len(naive), 3), "feed_usable": quality.usable,
            "note": "The true edge is zero before costs by construction."}
save("03_delayed_data_false_edge", "synthetic simulation", results)

fig, ax = figure("A slow collector creates a profit that does not exist (synthetic data)", "",
                 "Cents per contract after fees")
for x, (label, key, color) in enumerate((("Backtest on delayed data", "naive_backtest", ORANGE),
                                         ("Same signals at true prices", "same_signals_at_true_prices", BLUE))):
    r = results[key]
    m, (low, high) = r["cents_per_contract"], r["ci95"]
    ax.errorbar(x, m, yerr=[[m - low], [high - m]], fmt="o", color=color, markersize=9, capsize=5, linewidth=2)
    ax.annotate(f"{m:+.1f}", (x, m), xytext=(12, -4), textcoords="offset points", color=INK)
ax.set_xticks([0, 1], ["Backtest on delayed data", "Same signals at true prices"])
ax.set_xlim(-0.6, 1.6)
ax.axhline(0, color=INK, linewidth=1)
save_figure(fig, "false_edge")

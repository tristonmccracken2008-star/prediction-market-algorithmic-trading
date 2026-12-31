"""How spread, fees and delay use up a real edge.

Quotes in this market follow the true probability with a delay of 0.8 seconds, so a fast trader has a genuine
advantage. The example measures what is left as the trader gets slower. The orders are given a generous limit, so they
still trade after the price has moved: this shows decay in the price, not only in the fill rate.
"""

import numpy as np
from common import BLUE, INK, ORANGE, figure, save, save_figure, table

from eventmarket.backtest import Signal, execute, fee_per_contract, markout
from eventmarket.statistics import block_bootstrap
from eventmarket.synthetic import event_markets

FEE_RATE, MARGIN = 0.07, 0.015
markets = event_markets(600, step=0.1, quote_delay=0.8, seed=3)

signals = []
for m in markets:
    q = m.quotes
    yes = m.fair - q.ask - fee_per_contract(q.ask, FEE_RATE)
    no = q.bid - m.fair - fee_per_contract(q.bid, FEE_RATE)
    hits = np.flatnonzero((np.maximum(yes, no) > MARGIN) & (m.t > 5) & (m.t < 580))
    last = -1e9
    for i in hits:  # at most one order every 30 seconds per market
        if m.t[i] - last >= 30:
            last = m.t[i]
            signals.append((m, Signal(m.number, m.day, float(m.t[i]), bool(yes[i] >= no[i]), 0.99)))

rows = []
for latency in (0.0, 0.1, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0):
    gross, net, spread, days = [], [], [], []
    for m, signal in signals:
        trade = execute(signal, m.quotes, latency, 10, FEE_RATE)
        if trade is None:
            continue
        gross.append(markout(trade, m.quotes, 5.0))
        net.append(gross[-1] - trade.fee)
        i = m.quotes.index_at(trade.executed_t)
        spread.append((m.quotes.ask[i] - m.quotes.bid[i]) / 2)
        days.append(m.day)
    ci = block_bootstrap(net, days, seed=2)
    rows.append({"latency_ms": int(latency * 1000), "trades": len(net),
                 "before_costs": round(100 * float(np.mean(gross) + np.mean(spread)), 2),
                 "after_spread": round(100 * float(np.mean(gross)), 2), "after_fees": round(100 * ci.mean, 2),
                 "ci_low": round(100 * ci.low, 2), "ci_high": round(100 * ci.high, 2)})
print("Cents per contract, measured by the midpoint five seconds after each trade")
table(rows)
save("05_costs_and_edge_decay", "synthetic simulation", {"quote_delay_ms": 800, "fee_rate": FEE_RATE, "rows": rows})

fig, ax = figure("A real edge disappears as the trader gets slower (synthetic data)", "Order latency (milliseconds)",
                 "Cents per contract")
x = [r["latency_ms"] for r in rows]
ax.plot(x, [r["before_costs"] for r in rows], color=ORANGE, linewidth=2, marker="o", label="Before spread and fees")
ax.plot(x, [r["after_fees"] for r in rows], color=BLUE, linewidth=2, marker="o", label="After spread and fees (95% interval)")
ax.fill_between(x, [r["ci_low"] for r in rows], [r["ci_high"] for r in rows], color=BLUE, alpha=0.15, linewidth=0)
ax.axhline(0, color=INK, linewidth=1)
ax.legend(frameon=False, labelcolor=INK)
save_figure(fig, "edge_decay")

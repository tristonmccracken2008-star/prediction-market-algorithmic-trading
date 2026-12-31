"""Why a high win rate proves very little when each loss is large.

Buying at 96 cents wins 4 cents or loses 96. The strategy needs to win about 96% of the time to break even, so a 97%
win rate over a few hundred trades is weak evidence.
"""

import numpy as np
from common import BLUE, INK, MUTED, ORANGE, figure, save, save_figure

from eventmarket.backtest import fee_per_contract
from eventmarket.statistics import break_even_win_rate, rare_loss_power, trades_needed

PRICE = 0.96
FEE = fee_per_contract(PRICE, 0.07)
even = break_even_win_rate(PRICE, FEE)
print(f"break-even win rate: {even:.2%}")

rng = np.random.default_rng(5)
losses = rng.binomial(300, 1 - even, size=200_000)
lucky = float(np.mean(300 - losses >= 0.97 * 300))
profitable = float(np.mean((300 - losses) / 300 > even))
print(f"no edge at all, 300 trades: win rate of 97% or more in {lucky:.0%} of cases; a profit in {profitable:.0%}")

counts = [100, 200, 300, 500, 1000, 2000, 3000, 5000]
curves, needed = {}, {}
for edge in (0.005, 0.01):
    curves[f"{edge * 100:.1f}"] = [round(rare_loss_power(PRICE, FEE, even + edge, n), 3) for n in counts]
    needed[f"{edge * 100:.1f}"] = trades_needed(PRICE, FEE, even + edge)
    print(f"true edge {edge * 100:.1f} cents: chance to detect it after 300 trades "
          f"{rare_loss_power(PRICE, FEE, even + edge, 300):.0%}; trades needed for 80%: "
          f"{needed[f'{edge * 100:.1f}']:,}")
save("04_rare_loss_power", "synthetic calculation",
     {"price": PRICE, "break_even_win_rate": round(even, 4), "no_edge_300_trades": {
         "share_with_win_rate_at_least_97pct": round(lucky, 3), "share_with_profit": round(profitable, 3)},
      "trades": counts, "power_by_true_edge_cents": curves, "trades_for_80pct_power": needed})

fig, ax = figure("Trades needed to detect a small edge when losses are rare",
                 "Number of independent trades", "Chance of detecting the edge")
for (edge, power), color in zip(curves.items(), (ORANGE, BLUE)):
    ax.plot(counts, power, color=color, linewidth=2, marker="o", label=f"True edge: {edge} cents per contract")
ax.axhline(0.8, color=MUTED, linewidth=1, linestyle="--")
ax.annotate("80% target", (100, 0.8), xytext=(0, 5), textcoords="offset points", color=MUTED, fontsize=9)
ax.set_ylim(0, 1.03)
ax.legend(frameon=False, labelcolor=INK, loc="lower right")
save_figure(fig, "rare_loss_power")

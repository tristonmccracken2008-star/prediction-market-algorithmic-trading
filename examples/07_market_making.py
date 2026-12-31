"""How informed traders turn a profitable market maker into a losing one."""

from common import BLUE, INK, figure, save, save_figure, table

from eventmarket.market_making import MakerConfig, simulate_maker

rows = []
for share in (0.0, 0.05, 0.10, 0.20, 0.30, 0.40):
    runs = [simulate_maker(MakerConfig(informed=share, seed=seed)) for seed in range(20)]
    mean = {key: sum(r[key] for r in runs) / len(runs) for key in runs[0]}
    rows.append({"informed_traders": f"{share:.0%}", "informed_fills": f"{mean['informed_share_of_fills']:.0%}",
                 "spread_income": round(mean["spread_income_cents"], 2),
                 "adverse_selection": round(mean["adverse_selection_cents"], 2), "net": round(mean["net_cents"], 2)})
print("Cents per contract filled")
table(rows)
save("07_market_making", "synthetic simulation", {"rows": rows})

fig, ax = figure("Informed traders remove a market maker's profit (synthetic data)", "Share of informed traders (%)",
                 "Net cents per contract filled")
x = [int(r["informed_traders"].rstrip("%")) for r in rows]
ax.plot(x, [r["net"] for r in rows], color=BLUE, linewidth=2, marker="o")
for i, r in zip(x, rows):
    ax.annotate(f"{r['net']:+.2f}", (i, r["net"]), xytext=(0, 9 if r["net"] > 0 else -16), textcoords="offset points",
                ha="center", color=INK, fontsize=9)
ax.axhline(0, color=INK, linewidth=1)
ax.margins(y=0.2)
save_figure(fig, "adverse_selection")

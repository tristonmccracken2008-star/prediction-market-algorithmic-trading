"""Shared helpers. Every example runs offline on synthetic data and writes a small JSON file to results/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

INK, MUTED, GRID = "#1f2430", "#6b7280", "#e5e7eb"
BLUE, ORANGE = "#2a6fbb", "#c8641b"


def save(name: str, kind: str, result: dict) -> None:
    """``kind`` is a synthetic simulation or calculation, or a local benchmark. None is a trading result."""
    folder = ROOT / "results"
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.json").write_text(json.dumps({"evidence_type": kind, **result}, indent=2) + "\n")


def table(rows: list[dict]) -> None:
    columns = list(rows[0])
    widths = [max(len(str(c)), *(len(str(r[c])) for r in rows)) for c in columns]
    print("  ".join(str(c).rjust(w) for c, w in zip(columns, widths)))
    for row in rows:
        print("  ".join(str(row[c]).rjust(w) for c, w in zip(columns, widths)))


def figure(title: str, xlabel: str, ylabel: str):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    return fig, ax


def save_figure(fig, name: str) -> None:
    folder = ROOT / "figures"
    folder.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(folder / f"{name}.png", metadata={"Software": None})

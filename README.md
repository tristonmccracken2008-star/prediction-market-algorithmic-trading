# Prediction Market Algorithmic Trading

A personal research project on short-dated contracts at US-regulated event-contract exchanges. It covers market-data collection, pre-registered strategy research, cost-aware backtesting, and a small live trading system with strict risk controls. Documented development began in October 2026.

This repository is a public-facing version. It contains the design, the research methods, the lessons, and clean code that runs on synthetic data. The live strategies, their parameters, exchange data and detailed trading results are not included.

## Summary

- **Research:** about 1,300 strategy variants in one audit, plus more than 2,000 for one contract type. Nearly all were rejected.
- **Main finding:** no strategy has a statistically confirmed edge. The live record is too small to tell skill from luck.
- **Live system:** separate processes for data, decisions and order signing; every order is written to disk before it is sent; positions and cash must match the exchange exactly.
- **Largest mistake found:** a promising strategy passed its first forward test because a slow data collector made old prices look tradable.
- **Speed:** a redesign cut order-path delay substantially, but a follow-up study found no measurable gain in trading results.

## What is real, simulated or measured

| Type | In this repository |
|---|---|
| **Live deployment** | Described in the documents. It used real money at small scale. No profit, balance or trade data is published |
| **Paper and forward tests** | Described by outcome only (supported, not supported, inconclusive) |
| **Benchmarks** | Engineering measurements of the private system, labelled in [execution and latency](docs/EXECUTION_AND_LATENCY.md) |
| **Synthetic simulations** | Every example, figure and file in `results/`. They illustrate methods and say nothing about real markets |

## Two examples

**A slow collector creates a profit that does not exist.** Prices in this simulated market are always correct, so no strategy can earn money. When the collector falls three seconds behind, the backtest reports a clear profit. None of the prices it used were still available.

![False edge from delayed data](figures/false_edge.png)

**Rare losses hide the truth for a long time.** Buying at 96 cents needs a win rate of about 96.3% to break even. With no edge at all, 300 trades still show a 97% win rate about one time in three. Detecting a true edge of one cent takes more than 2,000 independent trades.

![Trades needed to detect a small edge](figures/rare_loss_power.png)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
python examples/run_all.py
```

Python 3.11 or later on Linux or macOS; tested with 3.12 and 3.14. The examples use fixed random seeds, so rerunning them reproduces the files in `results/` exactly, except for the timing benchmark. Nothing connects to the internet, needs an account, or can place an order.

| Example | Shows |
|---|---|
| [`01_crash_recovery`](examples/01_crash_recovery.py) | Recovering an order when the exchange never answered |
| [`02_replay`](examples/02_replay.py) | Reproducible replay of overlapping recordings with order delay |
| [`03_delayed_data_false_edge`](examples/03_delayed_data_false_edge.py) | How late data creates a false profit |
| [`04_rare_loss_power`](examples/04_rare_loss_power.py) | Why a high win rate is weak evidence |
| [`05_costs_and_edge_decay`](examples/05_costs_and_edge_decay.py) | Spread, fees and delay using up a real edge |
| [`06_volatility_forecast`](examples/06_volatility_forecast.py) | Walk-forward HAR and Student-t against simple baselines |
| [`07_market_making`](examples/07_market_making.py) | Informed traders and queue position |
| [`08_live_collection`](examples/08_live_collection.py) | Collection with lost messages and dropped connections |
| [`09_latency_benchmark`](examples/09_latency_benchmark.py) | Time spent in each stage of the order path here |
| [`10_preregistered_experiment`](examples/10_preregistered_experiment.py) | 200 random rules, one frozen test, one honest failure |

## Documents

| Topic | File |
|---|---|
| Development history | [TIMELINE](docs/TIMELINE.md) |
| System design | [ARCHITECTURE](docs/ARCHITECTURE.md) |
| Data collection and quality | [DATA_PIPELINE](docs/DATA_PIPELINE.md) |
| Research and statistics | [RESEARCH_METHODS](docs/RESEARCH_METHODS.md) |
| Backtesting, costs and fills | [BACKTESTING](docs/BACKTESTING.md) |
| Order path and speed | [EXECUTION_AND_LATENCY](docs/EXECUTION_AND_LATENCY.md) |
| Risk controls and recovery | [RISK_AND_SAFETY](docs/RISK_AND_SAFETY.md) |
| Testing and AWS deployment | [DEPLOYMENT](docs/DEPLOYMENT.md) |
| Strategies tested, including failures | [STRATEGY_CATALOG](docs/STRATEGY_CATALOG.md) |
| Case studies | [CASE_STUDIES](docs/CASE_STUDIES.md) |
| Limits and what is left out | [LIMITATIONS](docs/LIMITATIONS.md) |
| Who did what | [AI_ASSISTANCE](docs/AI_ASSISTANCE.md) |

## AI assistance

I set the objectives and research priorities, provided the capital, set the risk limits, controlled the credentials, approved deployments and live trading, and decided which strategies to continue or stop. Claude Code wrote most of the code, ran most of the analyses and drafted most of the documentation, including this repository. ChatGPT and Codex were also used, to a smaller extent. [Details](docs/AI_ASSISTANCE.md).

## Related work

[Tennis Match Forecasting](https://github.com/tristonmccracken2008-star/tennis-match-forecasting) is a separate study with its own paper.

This repository is for research and education. It is not financial advice.

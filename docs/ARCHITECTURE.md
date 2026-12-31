# Architecture

## Live system

```mermaid
flowchart LR
    X[Exchange feeds] --> C[Collector<br/>no credentials]
    C --> D[(Market data)]
    D --> S[Strategy process]
    S -->|order intent| R[Risk gate]
    R -->|single-use approval| G[Gateway<br/>only holder of the key]
    G -->|1. write to disk| J[(Hash-chained journal)]
    G -->|2. send| E[Exchange orders]
    E --> G
    J --> P[Reconciler]
    E -->|cash and positions| P
    P -->|mismatch| K[Kill switch]
    K --> R
    O[Owner-signed limits] --> R
    O --> G
```

| Principle | Reason |
|---|---|
| Only one process holds the key | A bug in strategy code cannot sign an order |
| Strategies return data, not actions | A strategy proposes an order; other code decides whether it may be sent |
| Limits are signed by the owner | The software can read the limits but cannot raise them |
| The journal is the only source of the account state | A restart gives exactly the same state |
| Doubt means stop | Missing, late or contradictory information blocks trading |

## Event-driven engine (development only)

The live strategy read market data from a database, which added delay. A second design moved everything into one event loop. It was tested offline and never deployed.

```mermaid
flowchart LR
    F[Recorded or live messages] --> I[Ingest and<br/>duplicate removal] --> B[In-memory books] --> S[Strategies] --> O[Order management] --> V{Adapter}
    V --> SV[Simulated exchange]
    V -.not built for live use.-> LV[Exchange]
    O --> J[(Journal)]
```

- The same code path runs in replay and in live mode, so a backtest exercises the code that would trade.
- A failing strategy is disabled without stopping the others.
- An early version passed messages between processes through shared memory. It was removed from the main path after a review found that its memory ordering was unsafe on ARM processors. A plain in-process queue was simpler and faster.

## Where the ideas appear in this repository

| Idea | Module |
|---|---|
| Write-ahead, hash-chained journal | [`journal.py`](../src/eventmarket/journal.py) |
| Order flow and crash recovery | [`execution.py`](../src/eventmarket/execution.py) |
| Pre-trade gate, approvals, kill switch | [`risk.py`](../src/eventmarket/risk.py) |
| Account rebuilt from the journal | [`portfolio.py`](../src/eventmarket/portfolio.py) |
| Sleep and clock detection | [`guard.py`](../src/eventmarket/guard.py) |
| Books, replay, duplicate removal | [`orderbook.py`](../src/eventmarket/orderbook.py), [`replay.py`](../src/eventmarket/replay.py) |
| Collector and data checks | [`collector.py`](../src/eventmarket/collector.py), [`quality.py`](../src/eventmarket/quality.py) |
| Release verification | [`release.py`](../src/eventmarket/release.py) |

In this repository the risk gate and gateway run in one process for readability. The live system separates them.

# Development timeline

The dates come from file records, commit history and dated reports. Documented development began on October 1, 2026. The nine private repositories checked contain 1,036 commits between October 3 and December 14, 2026.

| Period (2026) | Phase | Milestones |
|---|---|---|
| Oct 1–9 | Foundations | Read-only market scanner, first real-time collector, desktop interface. An automated strategy search tried 861 candidates and found none promising |
| Oct 9–15 | Live architecture | Order system built but kept unreachable. Separate signing process and cryptographically signed limits added |
| Oct 16–21 | First live orders | One-contract first order, then a first complete strategy. An accounting incident around settlement stopped trading and was repaired |
| Oct 22 – Nov 2 | Expansion | Forward paper tests, recovery after interruptions, first latency work, compressed archives, a second research machine |
| Nov 3 | Pause | Live trading suspended for review after a loss |
| Nov 6–14 | Audit | A strategy that had passed its first forward test was traced to a data-collection delay. All strategies reviewed in one central audit |
| Nov 14–18 | Cloud migration | Move from a laptop to AWS, new checks before orders, encrypted off-server backups |
| Nov 16–24 | Market making | Market-making engine built and tested in a paper environment. The forward test failed and the work was closed |
| Nov 18–20 | Volatility model | New probability model with walk-forward testing. A second live strategy deployed |
| Nov 24 – Dec 3 | Sports prototypes | In-play tennis engine and a table-tennis study. Neither found a tradable edge |
| Nov 27 – Dec 18 | Event-driven engine and latency | New engine with deterministic replay, parity tests and crash tests (development only). A faster order path went live |
| Dec 19 | Strategic review | Written conclusion: no confirmed edge, and engineering had run ahead of the evidence |
| Late Dec | Wind-down | Crypto data collection on the workstation paused and archived |

## Milestones by type

| Milestone | Status |
|---|---|
| Collector, signing gateway, reconciliation, signed limits, cloud deployment, backups | Deployed live |
| Faster order path (December) | Deployed live; the speed figures quoted here are benchmarks |
| Event-driven engine with replay and simulated exchange | Development only; never deployed |
| Market-making engine | Demo environment and paper tests only |
| Tennis and table-tennis prototypes | Research only |

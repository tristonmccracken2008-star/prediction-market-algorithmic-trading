# Execution and latency

## Order path

1. A strategy reads the latest book and proposes an order.
2. The risk gate checks every rule and issues a single-use approval.
3. The order is written to the journal and flushed to disk.
4. The gateway checks the quote again, signs and sends.
5. The outcome is recorded, and the account is reconciled.

Orders were immediate-or-cancel: trade now at the limit or better, or not at all.

## Measurements

These are engineering measurements of the private system. They are not reproducible from this repository.

| Measurement | Result | Type |
|---|---|---|
| Decision to send, mid-November | about 1.2 s | **Live** |
| Decision to send, order path before and after the December redesign | median 276 ms → 16 ms | **Benchmark** with a mock exchange |
| Decision to send, event-driven engine | median 0.19 ms (36 orders) | **Offline replay**, never deployed |
| Replay of one recorded hour (969,503 records), light strategy set | about 228 times real time | **Benchmark** |

The rows use different machines and start points, so they should not be read as one series.

## Where the time went

The first guess was the network or the programming language. Measuring each stage showed something else:

- requests waiting in the system's own rate limiter;
- repeated account checks before every order;
- several separate disk flushes;
- strategy code polling a database for new data.

The fixes were mostly to do less in the critical path: reuse connections, prepare what can be prepared before the decision, replace full recalculation with running totals, and combine disk writes. The write before sending was kept, although it costs time. Without it a crash could lose track of an order.

Rewriting the order path in a compiled language was estimated to save well under a millisecond, so it was not done.

## Did speed help?

**No measurable improvement was found.** A later study compared price moves after trades at different delays and found no systematic penalty for the slower path. The live strategy did not depend on being first. In hindsight, that study should have come before the engineering work.

Reliability mattered more. Missed opportunities came mainly from downtime: a sleeping laptop, a stalled collector, or a safety stop waiting for a person.

[`09_latency_benchmark`](../examples/09_latency_benchmark.py) times the simplified order path in this repository.

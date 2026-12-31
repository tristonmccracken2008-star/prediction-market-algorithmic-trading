# Data collection

## What was collected

| Data | Use |
|---|---|
| Order books, best quotes and trades | Execution simulation, strategy research |
| Reference index prices | Fair-value estimates and settlement checks |
| Market terms, listings and settlements | Correct contract rules and outcomes |

Collectors ran continuously on two machines. The main database reached about 300 GB before older data was moved to compressed, verified archives. Compression reduced size by about 20 times. None of this data is included here.

## Design

- **Receiving never waits for storage.** The receive time is recorded the moment a message arrives. Messages go through a bounded queue, and any drop is counted.
- **Sequence numbers and time stamps are both checked.** Sequence gaps show lost messages. Exchange time stamps show late ones.
- **Segments are complete or absent.** A file gets its final name only after it is flushed to disk, and its checksum goes into a manifest.
- **An archive is verified before the original is deleted.**
- **Overlapping connections.** Two connections cover each other's reconnects. The first copy of each event is kept.

## Problems found in practice

| Problem | Effect | Response |
|---|---|---|
| Collector fell behind under disk load | Old prices stored with new receive times; a false trading edge | Lag checks before any result is used |
| Laptop sleep | Missing hours, clustered at certain times | Gaps recorded and excluded; later moved to always-on machines |
| Clock drift | Wrong ordering of events between machines | Clock monitoring and a limit before trading |
| Trade feed incomplete compared with the public record | Volume and queue estimates too low | Not used for claims about total volume |
| One-minute price history | Showed prices that could not have been traded | Accepted for rejecting ideas, never for supporting them |

The last rule became general: **weak data may reject an idea, but it may not support one.**

## In this repository

[`collector.py`](../src/eventmarket/collector.py) is a compact version of the pattern. [`08_live_collection`](../examples/08_live_collection.py) runs it against a simulated feed that loses messages and disconnects. [`quality.py`](../src/eventmarket/quality.py) contains the lag and gap checks.

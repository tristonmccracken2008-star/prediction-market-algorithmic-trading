"""Replay two overlapping recordings of the same market and show that the result is reproducible.

The strategy is a toy rule (buy after the price has fallen for three updates). It exists only to generate orders.
"""

import time
from collections import defaultdict

from common import save

from eventmarket.orderbook import Side
from eventmarket.replay import FirstArrival, Order, Replay, merge_streams
from eventmarket.synthetic import book_events

EVENTS = 20_000


def toy_strategy():
    recent = defaultdict(list)

    def decide(event, books):
        asks = recent[event.book.market]
        asks.append(event.book.asks[0][0])
        del asks[:-4]
        if len(asks) == 4 and asks[0] > asks[1] > asks[2] > asks[3]:
            return [Order(event.book.market, Side.BUY_YES, asks[-1], 25)]
        return []

    return decide


def run(latency_ms: float):
    streams = [book_events("TOY", EVENTS, connection=name, seed=seed) for name, seed in (("A", 1), ("B", 2))]
    first = FirstArrival()
    replay = Replay(toy_strategy(), int(latency_ms * 1e6))
    start = time.perf_counter()
    digest = replay.run(event for event in merge_streams(streams) if first.admit(event))
    return replay, first, digest, 2 * EVENTS / (time.perf_counter() - start)


replay, first, digest, speed = run(50)
_, _, again, _ = run(50)
slow, *_ = run(1000)
assert digest == again and replay.events == EVENTS


def fill_rate(r):
    return round(sum(1 for t in r.trades if t.fills) / len(r.trades), 3)


print(f"events after removing duplicates: {replay.events:,} (removed {first.duplicates:,})")
print(f"digest: {digest[:16]}…  identical on the second run: {digest == again}")
print(f"orders: {len(replay.trades):,}; filled at 50 ms: {fill_rate(replay):.1%}; at 1 s: {fill_rate(slow):.1%}")
print(f"speed on this computer: {speed:,.0f} events per second")
save("02_replay", "synthetic simulation",
     {"events": replay.events, "duplicates_removed": first.duplicates, "digest": digest, "orders": len(replay.trades),
      "fill_rate_50ms": fill_rate(replay), "fill_rate_1s": fill_rate(slow)})

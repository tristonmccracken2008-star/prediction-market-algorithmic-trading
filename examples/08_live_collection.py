"""Collect from a simulated live feed that loses messages and disconnects, then verify what was stored."""

import asyncio
import tempfile

import numpy as np
from common import save

from eventmarket.collector import Collector, SegmentWriter, read_segments

rng = np.random.default_rng(8)
state = {"seq": 0, "lost": 0}


async def feed():
    """One connection: 2,000 messages, about 0.2% lost on the way, then the connection drops."""
    for _ in range(2000):
        state["seq"] += 1
        if rng.random() < 0.002:
            state["lost"] += 1
            continue
        yield {"seq": state["seq"], "market": "TOY", "bid": int(rng.integers(40, 50)), "ask": int(rng.integers(51, 60))}
        if state["seq"] % 200 == 0:
            await asyncio.sleep(0)
    raise ConnectionError("dropped by the server")


with tempfile.TemporaryDirectory() as folder:
    collector = Collector(feed, SegmentWriter(folder, 1000), first_backoff=0.01)
    stats = asyncio.run(collector.run(max_connections=5))
    stored = list(read_segments(folder))
print(stats)
print(f"messages lost by the feed: {state['lost']}; found by sequence numbers: {stats['missed_messages']}")
assert len(stored) == stats["written"] == stats["received"]
save("08_live_collection", "synthetic simulation", {**stats, "messages_lost_by_feed": state["lost"],
                                                    "stored_and_verified": len(stored)})

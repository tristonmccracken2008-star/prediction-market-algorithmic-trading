import asyncio
from decimal import Decimal

import numpy as np
import pytest

from eventmarket.collector import Collector, SegmentWriter, read_segments
from eventmarket.fees import QuadraticFee
from eventmarket.orderbook import OrderBook, SequenceGap, Side
from eventmarket.quality import assess_feed
from eventmarket.release import build_manifest, verify_manifest
from eventmarket.replay import FirstArrival, Order, Replay, merge_streams
from eventmarket.synthetic import book_events


def test_book_updates_and_gap():
    book = OrderBook("A")
    book.load(5, [(49, 10)], [(51, 10)], 1, 2)
    book.update(6, "ask", 50, 4, 3, 4)
    assert book.snapshot().asks == ((50, 4), (51, 10))
    book.update(6, "ask", 50, 0, 3, 4)  # repeated update: ignored
    book.update(7, "ask", 50, 0, 5, 6)
    assert book.snapshot().asks == ((51, 10),)
    with pytest.raises(SequenceGap):
        book.update(9, "bid", 48, 1, 7, 8)
    with pytest.raises(SequenceGap):
        book.snapshot()
    book.load(9, [(48, 1)], [], 7, 8)
    assert book.snapshot().bids == ((48, 1),) and book.gaps == 1


def test_take_respects_limit_depth_and_side():
    book = OrderBook("A")
    book.load(0, [(40, 5), (39, 5)], [(42, 5), (45, 5)], 0, 0)
    snap, fee = book.snapshot(), QuadraticFee(Decimal("0"))
    assert [(f.price, f.quantity) for f in snap.take(Side.BUY_YES, 44, 9, fee)] == [(Decimal("0.42"), 5)]
    assert [(f.price, f.quantity) for f in snap.take(Side.BUY_NO, 61, 7, fee)] == [(Decimal("0.6"), 5), (Decimal("0.61"), 2)]


def test_fee_rounds_half_to_even():
    fee = QuadraticFee(Decimal("0.1"))
    assert fee.charge(1, Decimal("0.5")) == Decimal("0.02")  # 0.025
    assert fee.charge(3, Decimal("0.5")) == Decimal("0.08")  # 0.075
    assert fee.exact(100, Decimal("0.9")) == Decimal("0.90")


def test_merge_and_first_arrival():
    a, b = book_events("A", 500, connection="A", seed=1), book_events("A", 500, connection="B", seed=2)
    first = FirstArrival()
    merged = list(merge_streams([a, b]))
    kept = [e for e in merged if first.admit(e)]
    assert [e.recv_ns for e in merged] == sorted(e.recv_ns for e in merged)
    assert len(kept) == 500 and first.duplicates == 500 and min(first.gains_ns) >= 0
    assert {e.connection for e in kept} == {"A", "B"}


def test_replay_is_reproducible_and_uses_the_later_book():
    events = book_events("A", 300, seed=1)

    def buy_once():
        done = []

        def strategy(event, books):
            if not done:
                done.append(1)
                return [Order("A", Side.BUY_YES, 99, 5)]
            return []

        return strategy

    latency = events[10].recv_ns - events[0].recv_ns + 1
    runs = [Replay(buy_once(), latency) for _ in range(2)]
    assert runs[0].run(events) == runs[1].run(events)
    assert runs[0].trades[0].fills[0].price == Decimal(events[10].book.asks[0][0]) / 100
    # An order that arrives in the same instant as an update sees the update.
    exact = Replay(buy_once(), latency - 1)
    exact.run(events)
    assert exact.trades[0].fills[0].price == Decimal(events[10].book.asks[0][0]) / 100


def test_quality():
    t = np.arange(0, 100 * 10**9, 10**8)
    assert assess_feed(t, t + 20_000_000).usable
    late = assess_feed(t, t + 3 * 10**9)
    assert not late.usable and late.late_share == 1
    keep = (t < 40 * 10**9) | (t > 60 * 10**9)
    gap = assess_feed(t[keep], t[keep] + 20_000_000)
    assert gap.gaps == 1 and not gap.usable
    assert not assess_feed(t, t - 5_000_000).usable
    assert not assess_feed([], []).usable


def test_collector_counts_drops_gaps_and_verifies(tmp_path):
    numbers = iter([1, 2, 5, 6, 7, 8])

    async def feed():
        for _ in range(3):
            yield {"seq": next(numbers)}
        raise ConnectionError

    collector = Collector(feed, SegmentWriter(tmp_path, 4), queue_size=2, first_backoff=0)
    stats = asyncio.run(collector.run(max_connections=2))
    assert stats["received"] == 6 and stats["missed_messages"] == 2 and stats["connections"] == 2
    assert stats["dropped"] == 2 and stats["written"] == 4  # the queue holds two: the third is dropped and counted
    assert [m["seq"] for m in read_segments(tmp_path)] == [1, 2, 6, 7]
    segment = next(tmp_path.glob("*.gz"))
    segment.write_bytes(segment.read_bytes()[:-1] + b"x")
    with pytest.raises(ValueError):
        list(read_segments(tmp_path))


def test_release_manifest(tmp_path):
    (tmp_path / "a").write_text("1")
    (tmp_path / "b").write_text("2")
    manifest = build_manifest(tmp_path)
    assert verify_manifest(tmp_path, manifest) == []
    (tmp_path / "a").write_text("changed")
    (tmp_path / "b").unlink()
    (tmp_path / "c").write_text("3")
    assert verify_manifest(tmp_path, manifest) == ["missing: b", "unexpected: c", "changed: a"]

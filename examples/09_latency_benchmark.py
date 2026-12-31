"""Time each stage of this repository's order path on the local computer.

These are local benchmarks of the simplified code here. They are not measurements of the live system.
"""

import platform
import tempfile
import time
from decimal import Decimal
from pathlib import Path

from common import save, table

from eventmarket.journal import Journal
from eventmarket.latency import StageTimer
from eventmarket.orderbook import OrderBook, Side
from eventmarket.risk import KillSwitch, OrderIntent, RiskContext, RiskGate, RiskLimits

timer = StageTimer()
with tempfile.TemporaryDirectory() as folder:
    journal = Journal(Path(folder) / "journal.jsonl")
    gate = RiskGate(RiskLimits(), KillSwitch(Path(folder) / "KILL"))
    context, book = RiskContext(Decimal("100")), OrderBook("TOY")
    book.load(0, [(50 - i, 100) for i in range(20)], [(52 + i, 100) for i in range(20)], 0, 0)
    for i in range(1, 1001):
        now = time.time_ns()
        with timer.stage("1 book update and snapshot"):
            book.update(i, "ask", 52, 100 + i % 7, now, now)
            snapshot = book.snapshot()
        with timer.stage("2 risk decision"):
            intent = OrderIntent(f"o{i}", "TOY", Side.BUY_YES, 53, 5, time.time_ns(), snapshot.venue_ns)
            decision = gate.evaluate(intent, snapshot, context, time.time_ns())
        with timer.stage("3 journal write, flushed to disk"):
            journal.append("SENDING", now, sync=True, order_id=intent.order_id)
        with timer.stage("4 use approval"):
            gate.consume(decision.approval, intent, now)
    journal.close()
summary = timer.summary()
table([{"stage": name, **values} for name, values in summary.items()])
save("09_latency_benchmark", "local benchmark", {"machine": f"{platform.system()} {platform.machine()}",
                                                 "python": platform.python_version(), "stages": summary})

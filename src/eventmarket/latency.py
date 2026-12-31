"""Stage timing for a processing path, using the monotonic clock."""

from __future__ import annotations

import time
from collections import defaultdict
from contextlib import contextmanager

import numpy as np


class StageTimer:
    def __init__(self):
        self.samples: dict[str, list[int]] = defaultdict(list)

    @contextmanager
    def stage(self, name: str):
        start = time.perf_counter_ns()
        try:
            yield
        finally:
            self.samples[name].append(time.perf_counter_ns() - start)

    def summary(self) -> dict[str, dict[str, float]]:
        """Microseconds per stage. The tail matters more than the average, so p99 and the maximum are shown."""
        report = {}
        for name, values in self.samples.items():
            p50, p95, p99 = np.percentile(values, [50, 95, 99]) / 1000
            report[name] = {"n": len(values), "p50_us": round(p50, 2), "p95_us": round(p95, 2),
                            "p99_us": round(p99, 2), "max_us": round(max(values) / 1000, 2)}
        return report

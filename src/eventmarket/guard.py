"""Detects host sleep, stalls and clock changes.

The first live version ran on a laptop. After a sleep, a process can believe that no time has passed and act on an old
quote. Comparing the wall clock with the monotonic clock shows this: during sleep, or after a clock step, the two
advance by different amounts. (On macOS the monotonic clock stops during sleep. On Linux it also excludes suspend.)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class HostGuard:
    max_divergence_ns: int = 500_000_000
    max_silence_ns: int = 5_000_000_000
    interruptions: list[str] = field(default_factory=list)
    _last: tuple[int, int] | None = None

    def heartbeat(self, wall_ns: int | None = None, mono_ns: int | None = None) -> str | None:
        """Returns a reason if the host was interrupted since the last call. The caller must then reconcile."""
        wall = time.time_ns() if wall_ns is None else wall_ns
        mono = time.monotonic_ns() if mono_ns is None else mono_ns
        previous, self._last = self._last, (wall, mono)
        if previous is None:
            return None
        wall_step, mono_step = wall - previous[0], mono - previous[1]
        reason = None
        if mono_step < 0:
            reason = "MONOTONIC_CLOCK_WENT_BACK"
        elif abs(wall_step - mono_step) > self.max_divergence_ns:
            reason = "SLEEP_OR_CLOCK_STEP"
        elif mono_step > self.max_silence_ns:
            reason = "PROCESS_STALLED"
        if reason:
            self.interruptions.append(reason)
        return reason

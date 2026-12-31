"""Real-time collector: receive, check, buffer, write.

Receiving is never blocked by writing. If the bounded queue is full, messages are dropped *and counted*, because a
silent backlog is worse: it stores old data with new receive times. Data is written in compressed segments. Each has a
checksum in a manifest, and a segment is renamed to its final name only when it is complete.
"""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import os
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class CollectorStats:
    received: int = 0
    written: int = 0
    dropped: int = 0
    sequence_gaps: int = 0
    missed_messages: int = 0
    connections: int = 0


class SegmentWriter:
    def __init__(self, folder: str | Path, messages_per_segment: int = 1000):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.limit = messages_per_segment
        self.manifest = self.folder / "MANIFEST.jsonl"
        self.number = len(self.manifest.read_text().splitlines()) if self.manifest.exists() else 0
        self._buffer: list[dict] = []

    def write(self, message: dict) -> None:
        self._buffer.append(message)
        if len(self._buffer) >= self.limit:
            self.flush()

    def flush(self) -> None:
        if not self._buffer:
            return
        text = "".join(json.dumps(m, separators=(",", ":")) + "\n" for m in self._buffer)
        data = gzip.compress(text.encode(), mtime=0)
        final = self.folder / f"segment-{self.number:06d}.jsonl.gz"
        partial = final.with_suffix(".part")
        with open(partial, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(partial, final)
        entry = {"file": final.name, "messages": len(self._buffer), "sha256": hashlib.sha256(data).hexdigest(),
                 "first_recv_ns": self._buffer[0]["recv_ns"], "last_recv_ns": self._buffer[-1]["recv_ns"]}
        with open(self.manifest, "a") as handle:
            handle.write(json.dumps(entry) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.number += 1
        self._buffer = []


def read_segments(folder: str | Path):
    """Yield every stored message, checking each segment against the manifest first."""
    folder = Path(folder)
    for line in (folder / "MANIFEST.jsonl").read_text().splitlines():
        entry = json.loads(line)
        data = (folder / entry["file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError(f"{entry['file']} does not match its checksum")
        for row in gzip.decompress(data).decode().splitlines():
            yield json.loads(row)


class Collector:
    """``connect`` opens one connection and returns an async iterator of messages with a ``seq`` field."""

    def __init__(self, connect: Callable[[], AsyncIterator[dict]], writer: SegmentWriter, *, queue_size: int = 10_000,
                 max_backoff: float = 30.0, first_backoff: float = 0.5):
        self.connect, self.writer = connect, writer
        self.first_backoff, self.max_backoff = first_backoff, max_backoff
        self.stats = CollectorStats()
        self._queue: asyncio.Queue = asyncio.Queue(queue_size)
        self._last_sequence: int | None = None

    def _receive(self, message: dict) -> None:
        self.stats.received += 1
        sequence = message["seq"]
        if self._last_sequence is not None and sequence > self._last_sequence + 1:
            self.stats.sequence_gaps += 1
            self.stats.missed_messages += sequence - self._last_sequence - 1
        if self._last_sequence is None or sequence > self._last_sequence:
            self._last_sequence = sequence
        try:
            # The receive time is taken here, before any queueing, so a slow writer cannot distort it.
            self._queue.put_nowait({**message, "recv_ns": time.time_ns()})
        except asyncio.QueueFull:
            self.stats.dropped += 1

    async def _write(self) -> None:
        while (message := await self._queue.get()) is not None:
            self.writer.write(message)
            self.stats.written += 1

    async def run(self, *, max_connections: int) -> dict:
        """Receive until ``max_connections`` connections have ended, reconnecting with increasing waits."""
        task = asyncio.create_task(self._write())
        backoff = self.first_backoff
        try:
            while self.stats.connections < max_connections:
                self.stats.connections += 1
                before = self.stats.received
                try:
                    async for message in self.connect():
                        self._receive(message)
                except ConnectionError:
                    pass
                backoff = self.first_backoff if self.stats.received > before else min(self.max_backoff, backoff * 2)
                if self.stats.connections < max_connections:
                    await asyncio.sleep(backoff)
        finally:
            await self._queue.put(None)
            await task
            self.writer.flush()
        return asdict(self.stats)

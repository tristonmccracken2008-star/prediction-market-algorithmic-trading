"""Append-only, hash-chained journal (JSON lines).

Each record stores the hash of the record before it, so an edited, reordered or deleted record is detected on load.
``append(..., sync=True)`` returns only after the data has been flushed to disk. The execution service uses this to
record an order *before* it is sent: after any crash, a send without a recorded outcome is known to be in doubt.

A line torn by a crash is kept for inspection and never rewritten. Any other break raises ``JournalCorrupt``.
Removing whole records from the end cannot be seen from the chain alone, so the owner of the journal should store
``head`` somewhere else and pass it back as ``expected_head``.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path

GENESIS = "0" * 64


class JournalCorrupt(Exception):
    """The journal does not verify. Trading must stay stopped until a person has looked at it."""


def canonical(record: dict) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str, allow_nan=False)


def _digest(prev: str, record: dict) -> str:
    return hashlib.sha256((prev + canonical(record)).encode()).hexdigest()


def flush_to_disk(descriptor: int) -> None:
    """Force data to permanent storage. On macOS ``fsync`` alone may leave it in the drive's own cache."""
    if hasattr(fcntl, "F_FULLFSYNC"):
        fcntl.fcntl(descriptor, fcntl.F_FULLFSYNC)
    else:
        os.fsync(descriptor)


class Journal:
    def __init__(self, path: str | Path | None = None, *, expected_head: str | None = None):
        """``path=None`` keeps the journal in memory, which is useful for replays and tests."""
        self.path = Path(path) if path is not None else None
        self.records: list[dict] = []
        self.head = GENESIS
        self.torn_lines: list[str] = []
        self._file = None
        if self.path is not None:
            needs_newline = self._load() if self.path.exists() else False
            self._file = open(self.path, "ab")
            if needs_newline:  # start the next record on its own line, leaving the torn text in place
                self._file.write(b"\n")
                self._flush()
        if expected_head is not None and expected_head not in {GENESIS, *(r["hash"] for r in self.records)}:
            raise JournalCorrupt("the expected head is missing: records were removed or replaced")

    def _load(self) -> bool:
        """Returns True if the file does not end with a newline."""
        *lines, tail = self.path.read_bytes().split(b"\n")
        for number, line in enumerate([*lines, tail]):
            if not line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                self.torn_lines.append(line.decode(errors="replace"))
                continue
            if not isinstance(record, dict):
                raise JournalCorrupt(f"line {number}: not a record")
            # A last line that lacks only its newline is complete, and is checked and used like any other.
            stored = record.pop("hash", None)
            if record.get("prev") != self.head or record.get("n") != len(self.records):
                raise JournalCorrupt(f"line {number}: the chain is broken")
            if _digest(self.head, record) != stored:
                raise JournalCorrupt(f"line {number}: the content does not match its hash")
            record["hash"] = stored
            self.records.append(record)
            self.head = stored
        return bool(tail)

    def _flush(self) -> None:
        self._file.flush()
        flush_to_disk(self._file.fileno())

    def append(self, kind: str, ts_ns: int, *, sync: bool = False, **fields) -> dict:
        reserved = {"n", "prev", "hash"} & fields.keys()
        if reserved:
            raise ValueError(f"reserved field names: {sorted(reserved)}")
        record = {"n": len(self.records), "ts_ns": ts_ns, "kind": kind, **fields, "prev": self.head}
        record = json.loads(canonical(record))  # memory holds exactly what a reload would return
        record["hash"] = _digest(self.head, record)
        if self._file is not None:
            self._file.write((canonical(record) + "\n").encode())
            if sync:
                self._flush()
            else:
                self._file.flush()
        self.records.append(record)
        self.head = record["hash"]
        return record

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def __enter__(self) -> "Journal":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

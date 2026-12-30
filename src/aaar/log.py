"""An append-only file where each entry carries the hash of the one before.

Editing, removing or reordering an entry breaks the chain. Two limits:
someone who can rewrite the whole file can rebuild the chain, and entries cut
from the end leave a valid shorter chain. Both are caught only by comparing
with a head hash kept somewhere the log's writer cannot change.

The log expects one writer at a time.
"""
import json
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .digest import digest
from .validate import InvalidRecord, validate

EMPTY = "sha256:" + "0" * 64


@dataclass(frozen=True)
class LogCheck:
    ok: bool
    entries: int  # entries that passed before any problem
    head: str
    problem: str = ""


def _entry_hash(seq: int, prev: str, record: Any) -> str:
    return digest({"seq": seq, "prev_hash": prev, "record": record})


class AuditLog:
    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)

    def append(self, record: dict[str, Any]) -> str:
        """Validate and store a record. Returns the new head hash.

        The whole chain is checked first, so a damaged log is never extended.
        """
        validate(record)
        state = self.verify()
        if not state.ok:
            raise ValueError(f"log is damaged: {state.problem}")
        seq = state.entries + 1
        entry_hash = _entry_hash(seq, state.head, record)
        line = json.dumps({"seq": seq, "prev_hash": state.head,
                           "entry_hash": entry_hash, "record": record},
                          ensure_ascii=False, allow_nan=False)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
        return entry_hash

    def records(self) -> Iterator[dict[str, Any]]:
        """Yield the stored records. Call ``verify`` first."""
        if self.path.exists():
            with self.path.open(encoding="utf-8") as f:
                for line in f:
                    yield json.loads(line)["record"]

    def verify(self, expected_head: str | None = None) -> LogCheck:
        """Recompute the chain and optionally compare it with a saved head."""
        count, head = 0, EMPTY

        def failed(problem: str) -> LogCheck:
            return LogCheck(False, count, head, problem)

        if self.path.exists():
            with self.path.open("rb") as f:
                for number, line in enumerate(f, 1):
                    if not line.endswith(b"\n"):
                        return failed(f"line {number} is incomplete")
                    try:
                        entry = json.loads(line)
                        seq, prev = entry["seq"], entry["prev_hash"]
                        stored, record = entry["entry_hash"], entry["record"]
                        actual = _entry_hash(seq, prev, record)
                        validate(record)
                    except InvalidRecord as e:
                        return failed(f"line {number} holds an invalid record: {e}")
                    except (ValueError, KeyError, TypeError):
                        return failed(f"line {number} is not a log entry")
                    if seq != number or prev != head:
                        return failed(f"line {number} does not follow the line before it")
                    if stored != actual:
                        return failed(f"line {number} was changed after it was written")
                    count, head = number, stored
        if expected_head is not None and head != expected_head:
            return failed("the log does not end at the expected head hash")
        return LogCheck(True, count, head)

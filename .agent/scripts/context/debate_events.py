#!/usr/bin/env python3
"""Debate Events — live progress of multi-agent debates on the Context Bus.

Every run gets its own append-only file, `.agent/bus/debates/<run id>.jsonl`: a run has one writer,
so parallel debates cannot overwrite each other the way they could in `context.json`, which is
rewritten whole on each push. The event format is described in `wiki/knowledge/bus_protocol.md`.

Writing is best effort: a debate never fails because its progress could not be recorded.
"""

import json
import logging
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Sequence

from lib.paths import BUS_DIR

logger = logging.getLogger("debate_events")

SCHEMA_VERSION = 1
DEBATES_DIR = BUS_DIR / "debates"
MAX_TEXT_CHARS = 8000
KEEP_RUNS = 50


class Turn:
    """One step of one agent: `turn_start` on entry, `turn_end` with the answer on exit."""

    def __init__(self, debate: "DebateRun", agent: str, round_num: int):
        self._debate = debate
        self._who = {"agent": agent, "round": round_num}
        self._answer: dict[str, Any] = {}

    def __enter__(self) -> "Turn":
        self._started = time.monotonic()
        self._debate.emit("turn_start", **self._who)
        return self

    def answer(self, text: str, source: str = "", stats: Optional[dict] = None) -> None:
        text = text or ""
        self._answer = {
            "text": text[:MAX_TEXT_CHARS],
            "truncated": len(text) > MAX_TEXT_CHARS,
            "source": source,
            "model": (stats or {}).get("model", ""),
        }

    def __exit__(self, exc_type, exc, tb) -> None:
        self._debate.emit(
            "turn_end",
            **self._who,
            seconds=round(time.monotonic() - self._started, 2),
            error=_describe(exc_type, exc),
            **self._answer,
        )


class DebateRun:
    """Use as a context manager, so that a crashed debate is recorded as failed."""

    def __init__(self, kind: str, topic: str, agents: Sequence[str]):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        safe_kind = re.sub(r"[^a-z0-9-]", "-", kind.lower())
        self.run_id = f"{stamp}-{safe_kind}-{uuid.uuid4().hex[:6]}"
        self.path: Path = DEBATES_DIR / f"{self.run_id}.jsonl"
        self._start = {"kind": kind, "topic": topic[:MAX_TEXT_CHARS], "agents": list(agents), "pid": os.getpid()}
        self._result: dict[str, Any] = {}
        self._seq = 0
        self._lock = threading.Lock()  # agents may speak in parallel: `seq` must follow the order of the lines

    def __enter__(self) -> "DebateRun":
        self.emit("debate_start", **self._start)
        _prune()
        return self

    def turn(self, agent: str, round_num: int = 1) -> Turn:
        return Turn(self, agent, round_num)

    def finish(self, outcome: str, summary: str = "", **details: Any) -> None:
        """Record the result that `debate_end` reports: a verdict status or the winner."""
        self._result = {"outcome": outcome, "summary": (summary or "")[:MAX_TEXT_CHARS], **details}

    def __exit__(self, exc_type, exc, tb) -> None:
        self.emit(
            "debate_end",
            status="failed" if exc_type else "completed",
            error=_describe(exc_type, exc),
            **self._result,
        )

    def emit(self, event: str, **fields: Any) -> None:
        with self._lock:
            self._seq += 1
            record = {
                "v": SCHEMA_VERSION,
                "run": self.run_id,
                "seq": self._seq,
                "ts": datetime.now(timezone.utc).isoformat(),
                "event": event,
                **fields,
            }
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, "a", encoding="utf-8", errors="replace") as f:
                    f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            except (OSError, ValueError) as e:
                logger.warning("Debate event '%s' not recorded: %s", event, e)


def _describe(exc_type, exc) -> Optional[str]:
    """Text of an exception; its type where the message is empty, as for Ctrl+C."""
    return (str(exc) or exc_type.__name__) if exc_type else None


def _prune() -> None:
    """Keep the newest KEEP_RUNS files; run ids start with a UTC time, so names sort by age."""
    try:
        for old in sorted(DEBATES_DIR.glob("*.jsonl"))[:-KEEP_RUNS]:
            old.unlink(missing_ok=True)
    except OSError as e:
        logger.warning("Old debate files not removed: %s", e)

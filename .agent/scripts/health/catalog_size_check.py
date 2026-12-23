#!/usr/bin/env python3
"""Fails when .agent/ARCHITECTURE.md outgrows its size limit.

The catalogue once reached 98,000 characters unnoticed. If this check fails, move detail
to wiki/ or to the skill or agent it describes; raise LIMIT only as a deliberate decision.
"""
import sys
from pathlib import Path

LIMIT = 90_000  # characters
CATALOG = Path(__file__).resolve().parents[3] / ".agent" / "ARCHITECTURE.md"


def check(path: Path = CATALOG, limit: int = LIMIT) -> tuple[bool, str]:
    size = len(path.read_text(encoding="utf-8"))
    ok = size <= limit
    return ok, f"{'✅' if ok else '❌'} {path.name}: {size:,} of {limit:,} characters"


if __name__ == "__main__":
    passed, message = check()
    print(message)
    sys.exit(0 if passed else 1)

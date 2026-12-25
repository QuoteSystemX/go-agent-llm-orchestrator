#!/usr/bin/env python3
"""Save a scheduled report from stdin as a wiki page in wiki/archive/, linked from the archive index.

Usage:
  some_report.py 2>&1 | python3 wiki_report.py --kind health --date 2026-12-21
"""
import argparse
import sys
from pathlib import Path

try:
    from lib.wiki_page import save_page
except ImportError:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from lib.wiki_page import save_page

from lib.paths import REPO_ROOT

ARCHIVE = REPO_ROOT / "wiki" / "archive"
KIND_TAGS = {"health": "health", "efficiency": "metrics"}


def save_report(kind: str, date: str, text: str) -> Path:
    """Write the report page. A second report of the same kind and date replaces the first."""
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    page = ARCHIVE / f"{kind}-{date}.md"
    save_page(
        page,
        text,
        title=f"{kind.capitalize()} Report — {date} (Archived)",
        tags=[KIND_TAGS[kind], "archive", "auto-generated"],
        status="archived",
        note=f"Archived {kind} report",
        date=date,
    )
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kind", required=True, choices=sorted(KIND_TAGS))
    parser.add_argument("--date", required=True, help="YYYY-MM-DD, or YYYY-MM for a monthly report")
    args = parser.parse_args()
    print(f"Report written: {save_report(args.kind, args.date, sys.stdin.read())}")


if __name__ == "__main__":
    main()

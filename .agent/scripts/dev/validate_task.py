#!/usr/bin/env python3
"""
validate_task.py — checks task cards against .agent/wiki-templates/TASK_CARD.md.

Usage:
    python3 .agent/scripts/dev/validate_task.py tasks/2026-09-21-foo.md [...]
    python3 .agent/scripts/dev/validate_task.py --changed origin/main

With explicit files every problem is an error.

`--changed BASE` is the CI mode: it checks only the cards that differ between BASE and HEAD, so a
queue that predates these rules does not turn every pull request red.
  - A new card must satisfy everything.
  - A card that moves into tasks/done/ must satisfy every closing rule, and any card that changes
    folder needs a correct status. Missing header fields or sections it already lacked are only
    warnings.
  - Any other edited card fails only on problems the edit introduced; the ones it had at BASE are
    printed as warnings.
  - A deleted card is a warning: cards are closed or pruned by a person's decision, not dropped.

What a check cannot see: whether the review in `**Review**` really happened or was any good. It
only guarantees that the claim is written down where a person can question it. The same goes for
`**Architecture**`: which architecture file was updated, or why the card does not affect it.

Standard library only: CI runs this without installing anything.

Exit codes: 0 = no errors, 1 = at least one error, 2 = the check itself could not run.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import NamedTuple, Optional

# Keep in step with the list in TASK_CARD.md (test_validate_task.py compares the two).
STATUSES = ("Queued", "In Progress", "In Review", "Needs Decision", "Blocked", "Deferred", "Done")
# Each repository keeps the scale it already uses: words, P0-P4 or MoSCoW.
PRIORITIES = ("Critical", "High", "Medium", "Low", "P0", "P1", "P2", "P3", "P4", "MUST", "SHOULD", "COULD")

# Header fields of the template. A tuple lists the accepted names of one field.
HEADER_FIELDS = (("Date",), ("Agent",), ("Priority",), ("Source", "Origin", "Found by"))

# Sections of the template and the usual other names for them, Russian ones included.
# A heading matches when it starts with one of these ("Problem (verified on main)" is fine).
SECTIONS = {
    "Problem": ("problem", "goal", "проблема", "цель"),
    "Acceptance Criteria": ("acceptance", "ac", "dod", "definition of done", "done when",
                            "критерии приёмки", "критерии приемки", "приёмка", "приемка"),
}

# Stand in for a missing Problem section, never for one that is there but empty.
PROBLEM_INSTEAD = ("context", "facts", "контекст", "факты", "зачем", "что сейчас")

# BMAD cards have their own templates (STORY.md, EPIC.md): only title, status and closing apply.
BMAD_TAGS = ("STORY", "EPIC")

NOT_CARDS = ("README.md", "INDEX.md", "INBOX.md", "TEMPLATE.md")

# Where cards live. Markdown elsewhere below tasks/ is an attachment, not a card.
CARD_PATH_RE = re.compile(r"^tasks/(?:deferred/|done/(?:\d{4}-\d{2}/)?)?[^/]+\.md$")

NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-.+\.md$")
TITLE_RE = re.compile(r"^#\s+\[([A-Z0-9/-]+)\](?:\s*\[[^\]]+\])*\s+\S")
# One header line may hold several fields: `**Date**: ... | **Priority**: ...`. A field may start with
# an emoji and may be bold as a whole: `📈 **Priority: P2**`.
FIELD_SPLIT_RE = re.compile(r"\s+\|\s+(?=(?:[^\w\s*|]+\s+)?\*\*[^*]+)")
FIELD_RE = re.compile(r"^(?:[^\w\s*>#`\-]+\s+)?\*\*([^*:]+)(?:(?::\*\*|\*\*:)[ \t]*(.*)|:[ \t]+([^*]+)\*\*.*)$")
# In a Resolution the line may be a bullet and may name a round: `- **Review** (round 2): ...`
REVIEW_RE = re.compile(r"^\s*(?:[-*]\s+)?\*\*Review(?:\s*\([^)]*\))?(?::\*\*|\*\*(?:\s*\([^)]*\))?:)[ \t]*(.*)$")
# `**Architecture**: docs/architecture.md: new row` or `**Architecture**: not affected: only tests`
ARCHITECTURE_RE = re.compile(
    r"^\s*(?:[-*]\s+)?\*\*Architecture(?::\*\*|\*\*:)[ \t`*_]*"
    r"(?:[^<\n]*\w\.md\b|not affected\b|не затронута\b)[^\w<\n]+(\w.*)", re.IGNORECASE | re.MULTILINE)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
CHECKBOX_RE = re.compile(r"^\s*[-*]\s+\[[ xX]\]\s+\S", re.MULTILINE)
UNCHECKED_RE = re.compile(r"^\s*[-*]\s+\[ \]\s", re.MULTILINE)
# A value that says there was no review (or no reason after `**Architecture**`). Bare "no"/"none"/"нет" only counts when nothing follows:
# "No blocking findings, red-team" is an honest review line.
NO_REVIEW_RE = re.compile(
    r"^(?:[\W_]*$|[<{]|(?:none|no|нет|отсутствует|n/a)\W*$"
    r"|(?:pending|todo|tbd|wip|skipped|waiting|awaiting|ожида\w+|ждёт|ждет)\b"
    r"|not (?:done|performed|reviewed|required|needed|yet|applicable)\b"
    r"|не (?:провод\w+|проведен\w*|проведён\w*|требуется|нужн\w+|было)\b)",
    re.IGNORECASE,
)


class Problem(NamedTuple):
    key: str  # what is wrong, without the offending value: identifies the problem across edits
    message: str
    closing: bool = False  # a rule about closing a card, never excused by the card's age


class Card(NamedTuple):
    tag: Optional[str]
    header: dict
    sections: list  # [(heading, body)]


def strip_comments(text: str) -> str:
    """Remove HTML comments, except where `<!--` is only quoted inside a code fence or span."""
    code = [m.span() for m in re.finditer(r"^\s*(`{3,}|~{3,}).*?^\s*\1|`[^`\n]+`", text, re.DOTALL | re.MULTILINE)]
    return COMMENT_RE.sub(
        lambda m: m.group(0) if any(a <= m.start() < b for a, b in code) else "", text)


def parse_card(text: str) -> Card:
    """Split a card into title tag, header fields (before the first `## `) and `## ` sections.
    Code fences and HTML comments are dropped: they are never headings, fields or content that
    a rule looks for."""
    text = strip_comments(text.lstrip("\ufeff"))
    tag = None
    header: dict = {}
    sections: list = []
    fence = None
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            if sections:
                sections[-1][1].append("[code]")
            continue
        if fence is None:
            if line.startswith("## "):
                sections.append((line[3:].strip(), []))
                continue
            if not sections:
                title = TITLE_RE.match(line)
                if title and tag is None:
                    tag = title.group(1)
                for part in FIELD_SPLIT_RE.split(line):
                    field = FIELD_RE.match(part)
                    if field:
                        header.setdefault(field.group(1).strip(), (field.group(2) or field.group(3) or "").strip())
            if sections:
                sections[-1][1].append(line)
    return Card(tag, header, [(name, "\n".join(body)) for name, body in sections])


def leading_value(value: str, allowed: tuple) -> Optional[str]:
    """The allowed value that `value` starts with; a note may follow ("Blocked: waits for #12")."""
    plain = re.sub(r"^\W+", "", value.replace("*", "").replace("`", "")).lower()  # an emoji may lead
    for candidate in allowed:
        rest = re.match(re.escape(candidate.lower()) + r"(?!\w)(.*)", plain, re.DOTALL)
        if rest:
            # "Queued / In Progress / Done" is the list of choices left in place, not a value.
            others = "|".join(re.escape(c.lower()) for c in allowed)
            return None if re.match(rf"\s*[,/|]\s*(?:{others})(?!\w)", rest.group(1)) else candidate
    return None


def location(path: str) -> str:
    """'done', 'deferred' or 'open', from the path below tasks/."""
    parts = PurePosixPath(path).parts
    below = parts[parts.index("tasks") + 1:-1] if "tasks" in parts else ()
    return below[0] if below and below[0] in ("done", "deferred") else "open"


def is_heading(name: str, starts: tuple) -> bool:
    return any(re.match(re.escape(start) + r"(?!\w)", name.lower()) for start in starts)


def check_status(card: Card, where: str) -> list:
    closing = where == "done"
    raw = card.header.get("Status", "")
    if not raw:
        return [Problem("status-missing", "no `**Status**:` in the header (before the first `## `)", closing)]
    status = leading_value(raw, STATUSES)
    if status is None:
        return [Problem("status-unknown", f"unknown status '{raw}'; use one of: {', '.join(STATUSES)}", closing)]
    if closing and status != "Done":
        return [Problem("status-folder", f"the card is in tasks/done/ but its status is '{status}', not 'Done'", True)]
    if where != "done" and status == "Done":
        return [Problem("status-folder", "status is 'Done' but the card is not in tasks/done/")]
    if where == "deferred" and status != "Deferred":
        return [Problem("status-folder", f"the card is in tasks/deferred/ but its status is '{status}', not 'Deferred'")]
    return []


def names_a_review(resolution: str) -> bool:
    """True when a `**Review**` line, or the text right below an empty one, describes a review."""
    lines = resolution.splitlines()
    for i, line in enumerate(lines):
        match = REVIEW_RE.match(line)
        if not match:
            continue
        value = match.group(1)
        if not value.strip():
            following = next((text for text in lines[i + 1:] if text.strip()), "")
            value = "" if re.match(r"\s*(?:[-*]\s+)?\*\*[^*]+\*\*|#", following) else following
        if not NO_REVIEW_RE.match(re.sub(r"^\s*[-*]\s+|[*`_]", "", value).strip()):
            return True
    return False


def check_resolution(card: Card) -> list:
    resolutions = [body for name, body in card.sections if name.lower().startswith("resolution")]
    if not any(body.strip() for body in resolutions):
        return [Problem("resolution", "closed without a filled `## Resolution [YYYY-MM-DD]` section", True)]
    problems = []
    if not any(map(names_a_review, resolutions)):
        problems.append(Problem("review", "closed without an independent review: `## Resolution` needs "
                                "`**Review**: <who reviewed, what was found>`", True))
    reasons = [text.rstrip("`*_ ") for body in resolutions for text in ARCHITECTURE_RE.findall(body)]
    if all(map(NO_REVIEW_RE.match, reasons)):
        problems.append(Problem("architecture", "closed without the architecture line: `## Resolution` needs "
                                "`**Architecture**: <file.md>: <what changed>` or `not affected: <why>`", True))
    return problems


def check_card(path: str, text: str) -> list:
    """All problems of one card. `path` decides which rules apply (open, deferred or done)."""
    card = parse_card(text)
    where = location(path)
    problems = []

    if not NAME_RE.match(PurePosixPath(path).name):
        problems.append(Problem("name", "file name must be YYYY-MM-DD-slug.md"))
    if card.tag is None:
        problems.append(Problem("title", "no title of the form `# [TAG] Title`"))

    problems += check_status(card, where)

    if card.tag not in BMAD_TAGS:
        for names in HEADER_FIELDS:
            if not any(card.header.get(name) for name in names):
                problems.append(Problem(f"header-{names[0]}", f"no `**{names[0]}**:` in the header"))
        date = card.header.get("Date")
        if date and not re.match(r"\W*\d{4}-\d{2}-\d{2}\b", date):
            problems.append(Problem("header-Date", "`**Date**:` must be YYYY-MM-DD"))
        priority = card.header.get("Priority")
        if priority and leading_value(priority, PRIORITIES) is None:
            problems.append(Problem("header-Priority", f"priority must start with one of: {', '.join(PRIORITIES)}"))
        for section, headings in SECTIONS.items():
            bodies = [body for name, body in card.sections if is_heading(name, headings)]
            if not bodies and section == "Problem":
                bodies = [body for name, body in card.sections if is_heading(name, PROBLEM_INSTEAD)]
            if not any(body.strip() for body in bodies):
                problems.append(Problem(f"section-{section}", f"no filled `## {section}` section"))
            elif section == "Acceptance Criteria" and not any(map(CHECKBOX_RE.search, bodies)):
                problems.append(Problem(f"section-{section}", "`## Acceptance Criteria` has no `- [ ]` items"))

    if where == "done":
        problems += check_resolution(card)
    return problems


def notes(path: str, text: str) -> list:
    """Worth a look, never a failure."""
    if location(path) != "done":
        return []
    headings = SECTIONS["Acceptance Criteria"]
    left = sum(len(UNCHECKED_RE.findall(body)) for name, body in parse_card(text).sections
               if is_heading(name, headings))
    return [f"closed with {left} unchecked acceptance item(s)"] if left else []


def is_card(path: str) -> bool:
    return bool(CARD_PATH_RE.match(path)) and PurePosixPath(path).name not in NOT_CARDS


def git(*args: str, cwd: Optional[Path] = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout.decode(
        "utf-8", errors="replace")


def changed_cards(base: str, root: Path) -> tuple:
    """([(path, old_path or None)], [deleted path]) for cards that differ between BASE and HEAD.

    A move is recognised by the file name, which a card keeps for life. Git's rename detection is
    not used: it compares content, so a long Resolution makes a closed card look brand new."""
    fields = git("diff", "--name-status", "-z", "--no-renames", base, "HEAD", "--", "tasks", cwd=root).split("\0")
    pairs = list(zip(fields[::2], fields[1::2]))
    changes = [(kind, path) for kind, path in pairs if is_card(path)]
    # A card can also come from a folder of tasks/ that is not one of ours, such as an old tasks/icebox/.
    deleted = {PurePosixPath(path).name: path for kind, path in pairs if kind == "D" and path.endswith(".md")}
    cards = []
    for kind, path in changes:
        if kind == "A":
            cards.append((path, deleted.pop(PurePosixPath(path).name, None)))
        elif kind != "D":
            cards.append((path, path))
    return cards, sorted(filter(is_card, deleted.values()))


def check_changed(base: str, root: Path) -> tuple:
    """Returns (number of cards, errors, warnings); the last two are [(path, message)]."""
    base = git("merge-base", base, "HEAD", cwd=root).strip()
    cards, deleted = changed_cards(base, root)
    errors = []
    warnings = [(path, "card deleted; close it into tasks/done/ unless the owner decided to prune it")
                for path in deleted]
    for path, old in cards:
        text = git("show", f"HEAD:{path}", cwd=root)
        before = set() if old is None else {
            p.key for p in check_card(old, git("show", f"{base}:{old}", cwd=root))}
        moved = old is not None and location(path) != location(old)
        for problem in check_card(path, text):
            strict = moved and (problem.closing or problem.key.startswith("status"))
            known = problem.key in before and not strict
            (warnings if known else errors).append((path, problem.message))
        warnings += [(path, note) for note in notes(path, text)]
    return len(cards), errors, warnings


def check_files(paths: list) -> tuple:
    errors, warnings = [], []
    for name in paths:
        try:
            text = Path(name).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as e:
            errors.append((name, f"cannot read: {e}"))
            continue
        full = Path(name).resolve().as_posix()
        errors += [(name, p.message) for p in check_card(full, text)]
        warnings += [(name, note) for note in notes(full, text)]
    return len(paths), errors, warnings


def escape(value: str) -> str:
    """GitHub workflow-command escaping, so card text cannot start a command of its own."""
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def report(level: str, path: str, message: str) -> None:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        file = escape(path).replace(":", "%3A").replace(",", "%2C")
        print(f"::{level} file={file}::{escape(message)}")
    else:
        print(f"{'❌' if level == 'error' else '⚠️ '} {path}: {message}")


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Check task cards against TASK_CARD.md")
    parser.add_argument("files", nargs="*", help="cards to check in full")
    parser.add_argument("--changed", metavar="BASE", help="check only cards changed since this git ref")
    args = parser.parse_args(argv)
    if bool(args.files) == bool(args.changed):
        parser.error("give either card files or --changed BASE")

    if args.changed:
        try:
            root = Path(git("rev-parse", "--show-toplevel").strip())
            count, errors, warnings = check_changed(args.changed, root)
        except subprocess.CalledProcessError as e:
            report("error", ".agent/scripts/dev/validate_task.py",
                   f"git failed: {e.stderr.decode(errors='replace').strip()}")
            return 2
    else:
        count, errors, warnings = check_files(args.files)

    for path, message in warnings:
        report("warning", path, message)
    for path, message in errors:
        report("error", path, message)
    print(f"{count} card(s) checked: {len(errors)} error(s), {len(warnings)} warning(s). "
          "Template: .agent/wiki-templates/TASK_CARD.md")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

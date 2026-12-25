"""Write wiki pages that pass `obsidian_validator.py check`: with front matter and a link from the folder's index."""
import json
import re
from pathlib import Path


def front_matter(title: str, tags: list[str], status: str, **extra: str) -> str:
    """YAML front matter with the fields obsidian_validator.py requires, followed by an empty line."""
    lines = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", "tags:"]
    lines += [f"  - {tag}" for tag in tags]
    lines.append(f"status: {status}")
    lines += [f"{key}: {value}" for key, value in extra.items()]
    return "\n".join(lines) + "\n---\n\n"


def link_in_index(page: Path, note: str = "") -> bool:
    """Add `- [[page]]` after the last list link of `_index.md` next to the page.

    Does nothing if there is no index (the kit also runs in repositories without a vault) or the link exists.
    """
    index = page.parent / "_index.md"
    if not index.exists():
        return False
    text = index.read_text(encoding="utf-8")
    if re.search(rf"\[\[{re.escape(page.stem)}(?:\.md)?[\]|#\\]", text):
        return False
    lines = text.rstrip("\n").split("\n")
    entry = f"- [[{page.stem}]]" + (f" — {note}" if note else "")
    last = max((i for i, line in enumerate(lines) if line.startswith("- [[")), default=len(lines) - 1)
    lines.insert(last + 1, entry)
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def save_page(page: Path, body: str, *, title: str, tags: list[str], status: str, note: str = "", **extra: str) -> None:
    """Write `body` to `page` under front matter and link the page from its folder's index."""
    page.write_text(front_matter(title, tags, status, **extra) + body, encoding="utf-8")
    link_in_index(page, note)

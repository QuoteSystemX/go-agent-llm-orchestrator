import json
import logging
import os
import re
import datetime
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

def get_timestamp() -> str:
    """Returns a unified ISO timestamp."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def _without_thinking(text: str) -> str:
    # Only at the start: elsewhere the tag can be a part of the answer.
    return re.sub(r"\A\s*<think>.*?(</think>|\Z)", "", text, flags=re.DOTALL)


def find_json_objects(text: str, *keys: str) -> list[dict]:
    """All JSON objects with all `keys` in a model's answer, whatever text or braces stand around them.

    Objects inside other objects count only when no outer one has the keys. An answer can also hold
    an example beside the real object, so a caller must not trust the position: take the most cautious.
    """
    text = _without_thinking(text)
    decoder = json.JSONDecoder()
    outer = []
    start = text.find("{")
    while start != -1:
        end = start + 1
        try:
            value, end = decoder.raw_decode(text, start)
            outer.append(value)
        except (json.JSONDecodeError, RecursionError):
            pass  # Not JSON: a brace of the prose or of a code example.
        start = text.find("{", end)

    level = outer
    while level:
        found = [v for v in level if isinstance(v, dict) and all(key in v for key in keys)]
        if found:
            return found
        level = [
            child
            for v in level
            if isinstance(v, (dict, list))
            for child in (v.values() if isinstance(v, dict) else v)
        ]
    return []


def find_verdict(text: str) -> Optional[dict]:
    """The arbitrator's verdict, with its texts and lists as such; of several different ones the most cautious.

    None also for an approval beside another status that could not be read as a verdict: the approval
    can be an example, and the other one the real, broken answer.
    """
    caution = {"approved": 0, "rejected": 2}
    verdicts = find_json_objects(text, "status", "confidence")
    verdict = max(verdicts, key=lambda v: caution.get(str(v["status"]).lower(), 1), default=None)
    if verdict and str(verdict["status"]).lower() == "approved":
        statuses = re.findall(r"""["']status["']\s*:\s*["']([^"']*)""", _without_thinking(text), re.IGNORECASE)
        if any(status.lower() != "approved" for status in statuses):
            return None
    if verdict:
        verdict["summary"] = str(verdict.get("summary") or "")
        for key in ("conditions", "risk_areas"):
            value = verdict.get(key) or []
            verdict[key] = value if isinstance(value, list) else [str(value)]
    return verdict


def load_json_safe(path: Path) -> Any:
    """Load JSON file with unified error handling and encoding."""
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("Error loading JSON from %s: %s", path, e)
        return {}

def save_json_atomic(path: Path, data: Any, indent: int = 2) -> bool:
    """Save JSON file atomically using a temporary file."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
        tmp_path.replace(path)
        return True
    except OSError as e:
        logger.error("Error saving JSON to %s: %s", path, e)
        return False

def print_json(data: Any, indent: Optional[int] = 2) -> None:
    """Print JSON with readable letters; as escapes if the output is not UTF-8, as in a pipe on Windows."""
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    try:
        text.encode("utf-8")  # half of a surrogate pair from a model cannot be written
        is_plain = (sys.stdout.encoding or "utf-8").lower().replace("-", "").replace("_", "") == "utf8"
    except UnicodeEncodeError:
        is_plain = False
    print(text if is_plain else json.dumps(data, indent=indent))

def validate_json(data: Any, schema_path: Path) -> tuple[bool, str]:
    """Validate JSON data against a schema (if jsonschema is installed)."""
    try:
        import jsonschema
        schema = load_json_safe(schema_path)
        if not schema:
            return True, "No schema found, skipping validation."
        jsonschema.validate(instance=data, schema=schema)
        return True, "Validation successful."
    except ImportError:
        return True, "jsonschema not installed, skipping validation."
    except Exception as e:
        return False, str(e)

def _is_wsl() -> bool:
    """Detect if running inside WSL."""
    try:
        with open("/proc/version", "r") as f:
            return "microsoft" in f.read().lower()
    except Exception:
        return False

def _get_wsl_gateway() -> str:
    """Get the IP of the Windows host from WSL."""
    try:
        cmd = "ip route | grep default | awk '{print $3}'"
        gw = subprocess.check_output(cmd, shell=True).decode().strip()
        return gw
    except Exception:
        return ""

def discover_ollama_url() -> str:
    """
    Universally discover Ollama URL across environments (Local, WSL, Docker).
    Chain: OLLAMA_HOST env -> localhost -> WSL Gateway.
    """
    # 1. Check Env Variable
    env_host = os.environ.get("OLLAMA_HOST")
    if env_host:
        if "://" not in env_host:
            env_host = f"http://{env_host}"
        return env_host.rstrip("/")

    # 2. Try Localhost
    import urllib.request
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=0.5) as r:
            if r.status == 200:
                return "http://localhost:11434"
    except Exception:
        pass

    # 3. WSL Gateway Fallback
    try:
        if os.path.exists("/proc/version"):
            with open("/proc/version", "r") as f:
                if "microsoft" in f.read().lower():
                    gw = _get_wsl_gateway()
                    if gw:
                        test_url = f"http://{gw}:11434/api/tags"
                        try:
                            with urllib.request.urlopen(test_url, timeout=0.5) as r:
                                if r.status == 200:
                                    return f"http://{gw}:11434"
                        except Exception:
                            pass

                        # 3b. WSL + Ollama not running — just inform
                        logger.info("Ollama not reachable on Windows host via WSL gateway")
    except Exception:
        pass

    return "http://localhost:11434" # Default fallback


def discover_broker_url() -> str:
    """
    Universally discover MCP LLM Broker URL across environments (Local, WSL, Docker).
    Chain: BROKER_URL env -> localhost:11436 -> WSL Gateway:11436.
    """
    # 1. Check Env Variable
    env_host = os.environ.get("BROKER_URL") or os.environ.get("BROKER_HOST")
    if env_host:
        if "://" not in env_host:
            env_host = f"http://{env_host}"
        return env_host.rstrip("/")

    # 2. Try Localhost
    import urllib.request
    try:
        with urllib.request.urlopen("http://localhost:11436/healthz", timeout=0.5) as r:
            if r.status == 200:
                return "http://localhost:11436"
    except Exception:
        pass

    # 3. WSL Gateway Fallback
    try:
        if os.path.exists("/proc/version"):
            with open("/proc/version", "r") as f:
                if "microsoft" in f.read().lower():
                    gw = _get_wsl_gateway()
                    if gw:
                        test_url = f"http://{gw}:11436/healthz"
                        try:
                            with urllib.request.urlopen(test_url, timeout=0.5) as r:
                                if r.status == 200:
                                    return f"http://{gw}:11436"
                        except Exception:
                            pass
    except Exception:
        pass

    return "http://localhost:11436" # Default fallback


def render_task_card(tag: str, title: str, agent: str, priority: str, problem: str,
                      acceptance_criteria: str, context: str, source: str = "",
                      date: Optional[str] = None, status: str = "Queued") -> str:
    """Render an ad-hoc task-queue card from the canonical
    .agent/wiki-templates/TASK_CARD.md template. Not for BMAD-lifecycle cards (STORY/EPIC/...),
    which have their own dedicated templates under wiki-templates/."""
    from lib.paths import AGENT_DIR
    template_path = AGENT_DIR / "wiki-templates" / "TASK_CARD.md"
    date = date or datetime.datetime.now().strftime("%Y-%m-%d")
    # The template's leading <!-- --> block is author-facing field/tag/Resolution guidance, not
    # part of the card itself — strip it before formatting so it never leaks into rendered output.
    template = re.sub(r"<!--.*?-->\n*", "", template_path.read_text(encoding="utf-8"), flags=re.DOTALL)
    return template.format(
        tag=tag, title=title, date=date, agent=agent, priority=priority, status=status,
        source=source, problem=problem, acceptance_criteria=acceptance_criteria, context=context,
    )


def set_card_status(text: str, status: str) -> str:
    """Set `**Status**:` in a task card's header (everything before the first `## `). A card from
    before the field existed gets the line above its first header field (a field's text may wrap onto
    the next lines, so "after the last one" could split it), or after the title."""
    head, separator, rest = re.match(r"(.*?)(^## |\Z)(.*)", text, flags=re.DOTALL | re.MULTILINE).groups()
    line = f"**Status**: {status}"
    emoji = r"(?:[^\w\s*>#`|\-]+[ \t]+)?"  # a field may start with one
    # The field may share its line with others: `**Date**: ... | **Status**: ... | **Epic**: ...`.
    updated, count = re.subn(rf"(^(?:\|[ \t]+)?{emoji}|[ \t]\|[ \t]+{emoji})"
                             rf"\*\*Status(?:(?::\*\*|\*\*:)|:[ \t][^*\n]*\*\*).*?(?=[ \t]+\|[ \t]+{emoji}\*\*|$)",
                             lambda m: m.group(1) + line, head, count=1, flags=re.MULTILINE)
    if not count:
        lines = head.split("\n")
        fields = [i for i, item in enumerate(lines) if re.match(r"\*\*[^*:]+(?::\*\*|\*\*:)", item)]
        titles = [i for i, item in enumerate(lines) if item.startswith("# ")]
        if fields:
            lines.insert(fields[0], line)
        else:
            at = titles[0] + 1 if titles else 0
            lines[at:at] = ["", line]
        updated = "\n".join(lines)
    return updated + separator + rest

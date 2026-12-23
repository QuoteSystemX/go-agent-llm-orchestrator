#!/usr/bin/env python3
"""Doc Healer — Automatically repairs documentation drift by describing new files.

Rows go to .agent/FILE_REGISTRY.md, not to ARCHITECTURE.md: the catalogue is read by
agents, so it must not grow with every new script.
"""
import sys
import os
import re
import logging
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
for _d in ["health", "dev", "context", "delivery", "orchestration", "analysis", "models", "knowledge"]:
    _p = str(_SCRIPTS_DIR / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from lib.suppress import suppress

try:
    from lib.paths import REPO_ROOT
except ImportError:
    REPO_ROOT = _SCRIPTS_DIR.parents[1]

TABLE_HEADER = "| File | Description |\n| --- | --- |\n"
REGISTRY_HEADER = "# File Registry\n\n" + TABLE_HEADER


def add_row(content: str, file_path: str, desc: str) -> str:
    """Append the file's row unless the registry already has one."""
    if f"| `{file_path}` |" in content:
        return content
    if "| --- | --- |" not in content:
        content = content.rstrip("\n") + "\n\n" + TABLE_HEADER
    return f"{content.rstrip(chr(10))}\n| `{file_path}` | {desc.replace('|', '/')} |\n"


def heal_docs():
    import drift_detector
    import visualize_deps
    drifts = drift_detector.detect_drift()
    
    file_drifts = [d for d in drifts if d.startswith("FILE DRIFT")]
    if not file_drifts:
        return "✅ No file drift detected. Documentation is healthy."

    registry_path = REPO_ROOT / ".agent" / "FILE_REGISTRY.md"
    content = registry_path.read_text(encoding="utf-8") if registry_path.exists() else REGISTRY_HEADER
    
    for drift in file_drifts:
        # Extract filename: "FILE DRIFT: path/to/file (modified but not in docs)"
        match = re.search(r'FILE DRIFT: (.+) \(', drift)
        if not match: continue
        
        file_path = match.group(1)
        full_path = REPO_ROOT / file_path
        if not full_path.exists(): continue
        
        name = full_path.name
        desc = f"System module for {name}."
        
        # Enhanced extraction logic
        try:
            with open(full_path, "r", errors='ignore') as f:
                header = f.read(2000) # Read enough for docstrings
                
                # Python
                py_match = re.search(r'"""(.*?)"""', header, re.DOTALL)
                if py_match:
                    desc = py_match.group(1).strip().split('\n')[0]
                
                # Go / JS (Single line or multi-line comments at start)
                elif header.startswith("//"):
                    desc = header.split('\n')[0].replace("//", "").strip()
                elif header.startswith("/*"):
                    desc = header.split('*/')[0].replace("/*", "").replace("*", "").strip().split('\n')[0]
        except Exception:
            pass
        # G2: bare except was catching SystemExit — changed to except Exception

        desc = desc or f"System module for {name}."
        content = add_row(content, file_path, desc)
        print(f"✨ Healed documentation for: {file_path}")

    registry_path.write_text(content, encoding="utf-8")
    
    # Auto-update dependency graph
    try:
        from visualize_deps import generate_mermaid
        print("📊 Updating dependency graph...")
        print(generate_mermaid())
    except Exception as e:
        print(f"⚠️ Failed to update dependency graph: {e}")

    return "✅ Documentation healing complete."

if __name__ == "__main__":
    print(heal_docs())

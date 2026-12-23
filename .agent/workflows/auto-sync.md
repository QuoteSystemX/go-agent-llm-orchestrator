---
description: Autonomously detects and repairs documentation drift between code and wiki artifacts, keeping the Karpathy-style Wiki as source of truth without manual intervention.
---

# /auto-sync - Autonomous Documentation Sync

$ARGUMENTS

---

## Purpose
Automatically detects and repairs documentation drift between code and wiki artifacts. This workflow ensures that the Karpathy-style Wiki remains the source of truth without manual intervention.

---

## Execution Steps

### Step 1: Drift Detection
Run the detector to find gaps.
1. // turbo
   Run command: `python3 .agent/scripts/health/drift_detector.py`

### Step 2: Adaptive Healing
If drift is detected:
1. // turbo
   Run command: `python3 .agent/scripts/dev/doc_healer.py`

### Step 3: Semantic Verification
Use the **Analyst** or **Wiki Architect** to verify that the healing was semantic, not just structural.

### Step 4: Final Sync
Re-assemble fragments if necessary.
1. // turbo
   Run command: `python3 .agent/scripts/knowledge/wiki_sync.py`

---

## Operational Rules
- **Pre-Commit**: Recommended to run this before any major feature merge.
- **Audit Mode**: If `/auto-sync --dry-run` is used, only report drifts without fixing.
- **Reporting**: Always summarize what was "healed" (which files were added to `.agent/FILE_REGISTRY.md` or ADRs).

---

## Technical
Uses:
- `drift_detector.py`
- `doc_healer.py`
- `wiki_sync.py`
- `wiki_assembler.py`

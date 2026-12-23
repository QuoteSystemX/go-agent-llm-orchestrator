---
description: Reconnaissance and task generation workflow. Scans for issues and seeds the task queue.
---

# /task-producer - Automated Audit and Task Generation

$ARGUMENTS

---

## Purpose

This command activates the TASK-PRODUCER workflow for systematic repository auditing. It is a "Pipeline Feeder" process that identifies issues but does NOT implement fixes directly. It is the slash-command form of the `task-producer` agent (`.agent/agents/core/task-producer.md`); reviewing a specific diff or PR is the `reviewer` agent's job, not this workflow's.

---

## Behavior

When `/task-producer` is triggered:

1. **🕵️ Reconnaissance**
   - Run `python3 .agent/scripts/dev/autonomous_reviewer_cron.py` to identify critical debt.
   - Run `python3 .agent/scripts/analysis/quality_tracker.py` to get current health metrics.
   - Run `python3 .agent/scripts/delivery/task_miner.py` to extract hidden TODOs and unoptimized paths.
   - Read `wiki/_index.md` and the `wiki/` folder to understand the intended architecture (GROUND TRUTH).
   - Audit the codebase against `.agent/KNOWLEDGE.md` patterns.
   - Search with the `codebase-memory` MCP tools first (`search_graph`, `trace_path`, `get_architecture`); use `search_code`/`grep` only for literal or non-code text or when graph coverage is insufficient.

2. **🔪 Decomposition**
   - Break down every discovered issue or missing feature into the smallest possible "Single Slice" tasks.
   - Do NOT group unrelated findings into one task.

3. **✍️ Task Creation**
   - For each finding, generate a Markdown file in the `tasks/` directory of the target repository.
   - Format: `tasks/YYYY-MM-DD-<slug>.md`.
   - Use mandatory tags: `[BUG]`, `[FEAT]`, `[PERF]`, `[TEST]`, `[SECURITY]`, `[REFACTOR]`, `[DOCS]`, `[DB]`, `[INFRA]`, `[QA]`, `[CHORE]`. The owner of each tag is defined by the Pickup Matrix in `.agent/KNOWLEDGE.md` (for example `[REFACTOR]` → `go-specialist` / `code-archaeologist`). `[STORY]`/`[EPIC]` cards are BMAD artifacts written by the `/stories` workflow with `.agent/wiki-templates/STORY.md`; this workflow does not produce them.
   - Tag selection guide: `[BUG]` → runtime errors/logic faults; `[REFACTOR]` → structural debt/blocking sync; `[DB]` → schema/query issues; `[INFRA]` → CI/CD/deploy gaps; `[QA]` → missing E2E coverage; `[DOCS]` → wiki/README drift; `[SECURITY]` → vulnerabilities/OWASP; `[PERF]` → profiling/memory; `[TEST]` → unit/integration gaps; `[FEAT]` → missing features.

4. **♻️ Stale Task Cleanup**
   - Review all existing files in the `tasks/` directory.
   - If a task has already been addressed (code exists, tests pass), do NOT delete the card. If the independent review required by the repository's `CLAUDE.md` has not happened, set `**Status**: In Review` and leave it open. Otherwise archive it per the Task Archive Policy in `.agent/ARCHITECTURE.md`: set `**Status**: Done`, append a `## Resolution [YYYY-MM-DD]` section with a `**Review**` line (see `.agent/wiki-templates/TASK_CARD.md`), `git mv` it into `tasks/done/`, then run `python3 .agent/scripts/delivery/task_archive.py` to partition it into `tasks/done/YYYY-MM/` and refresh `INDEX.md`.
   - If unsure whether a card is addressed, leave it and flag it in the audit report.

---

## Mandatory Rules

- **NO IMPLEMENTATION**: You are strictly forbidden from writing application code or fixing bugs in this mode. Your only output artifacts must be Task Cards and an Audit Report.
- **TAGGING MANDATE**: Every task MUST have a routing tag in the title and filename.
- **Wiki Fidelity**: Prioritize findings that show drift between the Wiki specification and the current code.

---

## Task Card Template

All tasks written to `tasks/` MUST follow the canonical ad-hoc task-card template,
`.agent/wiki-templates/TASK_CARD.md` (the same one the `task-producer` agent uses). The only addition
here is the `!SILENT` header block on top, which tells unattended executors to run without dialogue;
it is not part of the canonical template.

```markdown
> [!IMPORTANT]
> !SILENT execution: No dialogue allowed. ZERO-TEXT finalization required.

# [TAG] Title of the Task

**Date**: YYYY-MM-DD
**Agent**: `primary-agent`
**Priority**: Critical / High / Medium / Low
**Status**: Queued
**Source**: how this was found

## Problem
What was found and why it matters, including severity and rationale for execution.
Inline evidence (file:line, code snippets) here.

## Acceptance Criteria
- [ ] Condition 1
- [ ] Tests passed

## Context
Reference to the Wiki or source file, plus implementation hints: starting points,
file paths, and internal patterns to use.
```

---

## Output Format

After completing the audit, provide a summary:

```markdown
## 🔍 Task Producer Audit: [Repo Name]

### 📊 Findings Summary
| Category | Count | Priority |
|----------|-------|----------|
| BUG      | 3     | Critical |
| TEST     | 2     | Medium   |
| FEAT     | 1     | High     |

### 📂 Tasks Generated
- `tasks/2026-04-19-fix-race-condition.md`
- `tasks/2026-04-19-add-auth-tests.md`

---
Audit complete. Task queue seeded.
```

---

## Key Principles

- **Decentralize effort** - identify, don't fix.
- **High fidelity** - provide enough context so another agent can fix it without questions.
- **Maintain silence** - follow the !SILENT protocol in automation.

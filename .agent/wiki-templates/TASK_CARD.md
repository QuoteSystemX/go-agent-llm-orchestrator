<!--
Canonical ad-hoc task-queue card template. Covers [BUG] [SECURITY] [PERF] [TEST] [REFACTOR]
[DOCS] [CHORE] [INFRA] — the tags task-producer.md's audit and autonomous_reviewer_cron.py actually
produce. NOT for [STORY] [EPIC] [PRD] [ARCHITECTURE] [DECISIONS] — those are BMAD-lifecycle
artifacts (see .agent/workflows/stories.md) with their own templates in this same directory
(STORY.md, EPIC.md, ...). Rendered by render_task_card() in .agent/scripts/lib/common.py, which
strips this comment block before formatting — it never appears in an actual generated card.

Field guidance:
  tag                  One of the ad-hoc tags above, no brackets — the template adds them.
  title                Short and specific — describes the actual problem, not the category.
  agent                Primary agent expected to pick this up (see KNOWLEDGE.md Pickup Matrix).
  priority             Critical / High / Medium / Low, or the scale the repository already uses
                        (P0-P4, MUST / SHOULD / COULD).
  status               Exactly one of the values below; a short note may follow it
                        ("Blocked: waits for #123"). New cards start as Queued.
                          Queued          ready to be picked up
                          In Progress     someone is working on it
                          In Review       implemented, waiting for the independent review or merge
                          Needs Decision  waits for the owner's answer; say which question
                          Blocked         waits for another card, PR or external event; say which
                          Deferred        put aside on purpose; the card lives in tasks/deferred/
                          Done            closed; the card lives in tasks/done/
  source               How this was found (e.g. "autonomous_reviewer_cron", "code-review", a
                        person/agent name, or a sibling ticket reference).
  problem               What was found and why it matters. Inline evidence (file:line, code
                        snippets) here rather than in a separate Evidence section.
  acceptance_criteria   Markdown checklist, specific and testable — not vague.
  context               Anything else the executing agent needs that doesn't fit above.

Checked by .agent/scripts/dev/validate_task.py: header fields, status, both sections, and for a
card in tasks/done/ the Resolution below. When it may be closed is the repository's CLAUDE.md rule.

Closing convention — not part of the initial render; appended by hand, or by
drift_detector.py::close_resolved_cards() for auto-closed drift cards, when the card is actually
closed, before it moves into tasks/done/. Set the header to `**Status**: Done` and append:

  ## Resolution [YYYY-MM-DD]
  **Closed by**: <agent name, or the mechanism that closed it>
  **Review**: <who reviewed independently of the author, what was found, how it was settled>
  **Architecture**: <architecture file.md>: <what changed>   (or) not affected: <why>

  Free-text: what shipped / was found, what was verified, what was deliberately deferred.
-->
# [{tag}] {title}

**Date**: {date}
**Agent**: `{agent}`
**Priority**: {priority}
**Status**: {status}
**Source**: {source}

## Problem

{problem}

## Acceptance Criteria

{acceptance_criteria}

## Context

{context}

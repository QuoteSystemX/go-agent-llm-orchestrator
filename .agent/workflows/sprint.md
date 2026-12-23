---
description: BMAD Phase 5. Reads tasks/ backlog, runs sprint planning with user, produces wiki/sprints/sprint-NN.md. Run after /stories to select which cards to execute this sprint.
---

# /sprint — BMAD Sprint Planning Phase

$ARGUMENTS

---

## Purpose

Select tasks from the `tasks/` backlog, agree capacity with user, and produce a sprint board at `wiki/sprints/sprint-NN.md`. Jules automation picks up the sprint board to understand execution priority.

---

## Pre-Condition Check

```
IF tasks/ has no [STORY] or [FEAT] cards:
  → STOP. Tell user: "No story cards found in tasks/. Run /stories first."
```

---

## Execution

Use the `analyst` agent to run Phase 5: Sprint Planning.

Provide this context:

```
MODE: SPRINT (Phase 5 of BMAD)
INPUT: All [STORY] and [FEAT] cards in tasks/
OUTPUT: wiki/sprints/sprint-NN.md
CAPACITY HINT: $ARGUMENTS (e.g. "2 weeks, 40 points", "10 stories max")

PROCESS:
1. Read all tasks/ cards. List [STORY] and [FEAT] cards with `**Status**: Queued` and their priority.
2. Read wiki/PRD.md to extract MoSCoW priority for ordering.
3. Determine next sprint number: read wiki/sprints/ and increment NN.
4. Ask user: "What is the sprint capacity? (number of stories, points, or time)"
   - If $ARGUMENTS contains capacity info, use it directly.
5. Propose sprint selection: MUST-priority first, then SHOULD.
6. Wait for user confirmation or adjustment.
7. Write wiki/sprints/sprint-NN.md with:
   - Sprint Goal (one sentence from MUST stories)
   - Selected Tasks table (task filename | title | tag | priority)
   - Capacity
   - Definition of Done checklist
8. Leave the selected cards `Queued`: the agent that starts a card sets `In Progress`.
9. Report: "[Sprint NN planned — N stories selected. Jules picks up [STORY] cards automatically.]"
```

---

## Output

| Deliverable | Location |
|-------------|----------|
| Sprint Board | `wiki/sprints/sprint-NN.md` |

---

## Usage

```
/sprint
/sprint 2 weeks, 40 points
/sprint 10 stories max, MUST priority only
/sprint sprint 3, continue from previous sprint backlog
```

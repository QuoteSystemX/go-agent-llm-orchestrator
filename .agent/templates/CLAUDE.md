# CLAUDE.md

> This file is auto-provisioned by the Antigravity Kit from `prompt-library`, **once, on first
> deploy only** — `distribute-agentic-kit.yml` copies it here only if this repo has no
> `CLAUDE.md` yet. After that, this repo owns this file: edit it here. Editing
> `.agent/templates/CLAUDE.md` in `prompt-library` only affects repos that have no `CLAUDE.md` yet.
>
> Kit files under `.agent/` are synced from `prompt-library` (weekly and on every push to its
> `main` that touches `.agent/**` or `.claude/**`), so do not edit them here. This
> includes the shared rules in `.agent/KNOWLEDGE.md`; rules of this repo alone go into this file. Not synced, so this
> repo's own: `.agent/KNOWLEDGE_MAP.md`, `.agent/rules/LESSONS_LEARNED.md`.

## What this is

_To be filled in: what the project does, its place among sibling repos, its goal, and where things live._
How the system is built and what it can do: `docs/architecture.md`. Read it before researching the code again.

## Task Queue

Active tasks are in `tasks/` at the repo root. Agents pick up tasks matching their domain tags.

See `.agent/KNOWLEDGE.md` → "Task Management" section for routing matrix and conventions.

New cards follow `.agent/wiki-templates/TASK_CARD.md`. **Keep the header's `**Status**` true**: set it in the same
commit as the change it describes: `Queued`, `In Progress`, `In Review`, `Needs Decision`, `Blocked`, `Deferred` (card
in `tasks/deferred/`), `Done` (card in `tasks/done/`); a note may follow the value. Only pick up cards that are `Queued`.

**When a card may be closed** (this list is the only closing rule; other files link here instead of repeating it):

1. **Checks.** While working, run the checks for the part you changed without being asked. Before closing, run every
   check this repository requires for the change on the final version of the code. If one fails or cannot be run, the
   card does not get `Done`.
2. **Independent review.** A fresh pass, not the context that wrote the code, re-checks the work. Fix clear findings at
   once. A real choice goes to the owner: ask, or in an unattended run take the narrowest fix and write the question
   into the card.
3. **Wiki and architecture.** The page for the area describes what the card shipped, in the same PR. If the card adds,
   changes or removes a component, data flow, storage, external dependency or noticeable capability, `docs/architecture.md`
   (create it if missing) changes too: the text or diagram it makes wrong, and the row in "Capabilities". The reviewer checks this.
4. **Close.** Set `**Status**: Done`, append `## Resolution [YYYY-MM-DD]` with `**Closed by**`, `**Review**` (who
   reviewed, what was found, how it was settled) and `**Architecture**` (`docs/architecture.md: <what changed>` or
   `not affected: <why>`), `git mv` the card to `tasks/done/` and run
   `python3 .agent/scripts/delivery/task_archive.py`. Never delete a card. Opening a PR alone does not close it.

The "Task cards" workflow checks the cards of every PR (`.agent/scripts/dev/validate_task.py --changed`). It cannot tell
whether a review really happened, so never write a `**Review**` line for a review nobody did.

## Commands

_To be filled in: build, targeted test, lint, and the full check before closing a card. List only commands that work._

## Technical Standards & Engineering Rules

@.agent/KNOWLEDGE.md

## Agent System

Agents for Claude Code live in `.claude/agents/` (auto-generated from `.agent/agents/`).
Agents for Antigravity (Gemini) live in `.agent/agents/`.

Do not edit `.claude/agents/` directly — they are regenerated on each kit sync.

## Architecture Reference

`.agent/ARCHITECTURE.md` (the large catalogue of agents, skills and scripts) is not loaded: read it on demand. The task
archive policy is in its "Task Archive Policy" section.

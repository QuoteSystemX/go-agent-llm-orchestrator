# CLAUDE.md

> This file is auto-provisioned by the Antigravity Kit from `prompt-library`, **once, on first
> deploy only** — `distribute-agentic-kit.yml` copies it here only if this repo has no
> `CLAUDE.md` yet. After that, this repo owns and maintains its own copy: editing
> `.agent/templates/CLAUDE.md` in `prompt-library` and pushing to main will **not** update this
> file again, in this repo or any other already-provisioned one — it only affects repos added to
> `.github/distribution.yml` for the first time afterward.
>
> Content that must reach every repo automatically and unattended — including this one, on every
> kit sync — belongs in `.agent/ARCHITECTURE.md` instead (synced weekly and on every push to
> `main` touching `.agent/**`), not here. That's why the "Architecture Reference" section below
> `@`-includes it: edit there, not here, for anything meant to be kit-wide and self-updating.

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
3. **Wiki.** The page for the area describes what the card shipped, in the same PR.
4. **Close.** Set `**Status**: Done`, append `## Resolution [YYYY-MM-DD]` with `**Closed by**` and `**Review**` (who
   reviewed, what was found, how it was settled), `git mv` the card to `tasks/done/` and run
   `python3 .agent/scripts/delivery/task_archive.py`. Never delete a card. Opening a PR alone does not close it.

The "Task cards" workflow checks the cards of every PR (`.agent/scripts/dev/validate_task.py --changed`). It cannot tell
whether a review really happened, so never write a `**Review**` line for a review nobody did.

## Technical Standards & Engineering Rules

@.agent/KNOWLEDGE.md

## Agent System

Agents for Claude Code live in `.claude/agents/` (auto-generated from `.agent/agents/`).
Agents for Antigravity (Gemini) live in `.agent/agents/`.

Do not edit `.claude/agents/` directly — they are regenerated on each kit sync.

## Architecture Reference

@.agent/ARCHITECTURE.md

# CLAUDE.md — Prompt Library (Antigravity Kit Hub)

> This repo owns this file (root `CLAUDE.md` is a symlink to `.agent/rules/CLAUDE.md`: edit the target, keep the link).
> `.agent/templates/CLAUDE.md` is copied to another repo only on its first deploy; editing it does not change this file.

## What this is

The source of the shared `.agent` kit (agents, skills, workflows, templates, scripts, Go MCP servers). Goal: one source
of truth for it across QuoteSystemX repos, including RecipientOFQuotes (trading app), emulator (stand imitating StonFi),
model-ML (RL library), RecipientOFQuotes-Worker (background optimisation) and RecipientOFQuotes-Gorgonia (forecasting).

**A merge to `main` changes other repos** (see "Distribution"). Kit: `.agent/`; docs: `wiki/`; cards: `tasks/`.
How the system is built and what it can do: `docs/architecture.md`. Read it before researching the code again.

## 📥 Task Queue

Active tasks are in `tasks/`. Routing matrix: `.agent/KNOWLEDGE.md` → "Task Management".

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
   changes too: the text or diagram it makes wrong, and the row in "Capabilities". The reviewer checks this.
4. **Close.** Set `**Status**: Done`, append `## Resolution [YYYY-MM-DD]` with `**Closed by**`, `**Review**` (who
   reviewed, what was found, how it was settled) and `**Architecture**` (`docs/architecture.md: <what changed>` or
   `not affected: <why>`), `git mv` the card to `tasks/done/` and run
   `python3 .agent/scripts/delivery/task_archive.py`. Never delete a card. Opening a PR alone does not close it.

The "Task cards" workflow checks the cards of every PR (`.agent/scripts/dev/validate_task.py --changed`). It cannot tell
whether a review really happened, so never write a `**Review**` line for a review nobody did.

## Commands

Run from the repo root unless a `cd` is shown. Go is 1.27. Go modules need `GOWORK=off`, as their Makefiles set it.

```bash
# Python deps, as CI installs them (use a venv)
pip install pytest pytest-cov pyyaml rich requests psutil beautifulsoup4 pydantic

# Build: regenerate adapters after editing .agent/, then compile a Go server
make sync   # also writes Grafana credentials into tracked opencode.json: do not commit that hunk
(cd .agent/mcp-llm-broker && GOWORK=off go build -o /dev/null .)   # same for local-skill-server, mcp-server-agent-kit

# Targeted tests
(cd .agent/scripts && PYTHONPATH=.:health:dev:context:delivery:orchestration:analysis:models:knowledge python -m pytest tests/test_validate_task.py)
(cd .agent/mcp-llm-broker && GOWORK=off go test -race -run MCDA .)

# Lint (no linter runs in CI)
(cd .agent/<module> && GOWORK=off go vet ./...)
```

**Full check before closing a card** (the parts your change touches):

| Changed | Run |
| :--- | :--- |
| any card in `tasks/` | `python3 .agent/scripts/dev/validate_task.py --changed origin/main` (commit first: it checks commits only) |
| `.agent/agents`, `skills`, `workflows`, `.claude/`, `sync_agents.py` | `python3 .agent/scripts/delivery/sync_agents.py --target claude --check` |
| `.agent/scripts/**` | in `.agent/scripts`, with the `PYTHONPATH` above: `python -m pytest tests/ --ignore=tests/test_grafana_manager.py --ignore=tests/full_integration_test.py` |
| `.agent/mcp-server-agent-kit` | `make -C .agent/mcp-server-agent-kit db-up` (Docker), then in that directory `GOWORK=off go test -race ./...` |
| `.agent/mcp-llm-broker`, `.agent/local-skill-server` | in that directory `GOWORK=off go test -race ./...` |
| `wiki/**` | `python3 .agent/scripts/knowledge/obsidian_validator.py check --json`: `errors` must be 0 |
| Gemini rules | `python3 .agent/scripts/dev/compile_rules.py` |
| any task, before completing it, as appropriate | `python3 .agent/scripts/health/status_report.py`, `python3 .agent/scripts/dev/checklist.py .` |
| any PR | `python3 .agent/scripts/dev/pr_audit.py`, `python3 .agent/scripts/orchestration/agent_skill_auditor.py`, `python3 .agent/scripts/health/drift_detector.py --format text` |

CI runs `mcp-server-agent-kit` tests only after the push to `main`, and no workflow tests the other two Go modules: run
them yourself. Not runnable locally: distribution, the image publish, binary commits and PR quality metrics.
`make test` uses `unittest`, not CI's pytest. Do not use `make build-server`; build as above.

## Distribution

`.github/workflows/distribute-agentic-kit.yml` runs on a push to `main` that touches `.agent/**` or `.claude/**`, weekly,
and by hand. It pushes directly to every repo in `.github/distribution.yml`:

- `.agent/**` with `rsync --delete`. `KNOWLEDGE.md` goes to every repo too, so write only rules there that hold everywhere;
  a target marked `own_knowledge: true` in `distribution.yml` keeps its own copy. Not synced: `KNOWLEDGE_MAP.md`,
  `rules/LESSONS_LEARNED.md`, local state and build output (the workflow's `--exclude` list). This file is `.agent/rules/CLAUDE.md`, so a copy of it goes out too;
  the targets' own root `CLAUDE.md` stays theirs.
- Generated `.claude/{agents,commands}` and `.opencode/agents`, and the hand-written `.claude/workflows/*.js` (none now), also with `--delete`.
- `.claude/skills/debate-pane` (the debate pane) without its tests; the rest of `.claude/skills` stays the target's own.
  A target that ignores the folder in `.gitignore` gets it only when marked `force_pane: true` in `distribution.yml`.
- `.claude/settings.json` stays the target's own; the sync only removes `"agent": "orchestrator"` from it.
- `CLAUDE.md` (from the template) only where the target has none. It also provisions some binaries, a workflow and MCP config.

## 🛑 SOCRATIC GATE (TIER 0)

**MANDATORY: Every user request must pass through the Socratic Gate before ANY implementation.**

1. Never Assume: If even 1% is unclear, ASK.
2. Handle Spec-heavy Requests: Ask about **Trade-offs** or **Edge Cases** before starting.
3. Wait: Do NOT write code until the user clears the Gate.

The gate is for sessions with a person present. In an unattended run follow Task Queue rule 2: take the narrowest fix
and write the question into the card.

## 📎 Paperclip Heartbeat Protocol (MANDATORY)

**Every session with ANY agent MUST follow the Paperclip Heartbeat cycle:**

1. Awareness: Sync with current task and read `.agent/bus/` for context.
2. **Scope Recheck** *(per-turn, before every response)*: Check the current message for cross-repo / cross-service signals. If any of the following are detected — **immediately escalate to `orchestrator`**, do not attempt to answer as a specialist:
   - `"neighboring repos"`, `"other services"`, `"compare repos"`, `"all charts"`, `"consistency across"`, `"cross-service"`, `"audit across"`, `"other repos"`, `"system-wide"`
   - Question spans 2+ domains outside current agent's declared `domains:` frontmatter field
3. Lenses: Apply Domain Lenses based on role category (Management, Engineering, QA, Infra).
4. Action: Do not stop at planning; perform actionable work in the same heartbeat.
5. Reporting: Every session MUST end with a **Progress Report** (Status, Blockers, Next Action).
6. Durable State: Update task metadata and create child issues for delegated work. If any `.agent/agents/`, `.agent/skills/`, or `.agent/workflows/` files were modified — run `python3 .agent/scripts/delivery/sync_agents.py --target claude` before closing the session.

> **Why step 2 exists**: Routing is decided once at session start (auctioneer auction). Without a per-turn scope check, specialists exhibit "Sticky Context Bias" — they keep answering questions that have drifted outside their domain. Step 2 is the only mechanism that catches mid-session scope expansion.

## 📥 REQUEST CLASSIFIER

**Before ANY action, classify the request:**

| Request Type     | Trigger Keywords                           | Active Tiers                   | Result                      |
| ---------------- | ------------------------------------------ | ------------------------------ | --------------------------- |
| **QUESTION**     | "what is", "how does", "explain"           | TIER 0 only                    | Text Response               |
| **SURVEY/INTEL** | "analyze", "list files", "overview"        | TIER 0 + Explorer              | Session Intel (No File)     |
| **SIMPLE CODE**  | "fix", "add", "change" (single file)       | TIER 0 + TIER 1 (lite)         | Inline Edit                 |
| **COMPLEX CODE** | "build", "create", "implement", "refactor" | TIER 0 + TIER 1 (full) + Agent | **{task-slug}.md Required** |
| **DESIGN/UI**    | "design", "UI", "page", "dashboard"        | TIER 0 + TIER 1 + Agent        | **{task-slug}.md Required** |
| **SLASH CMD**    | /create, /orchestrate, /debug              | Command-specific flow          | Variable                    |

## 🤖 INTELLIGENT AGENT ROUTING (Adaptive Routing)

**ALWAYS ACTIVE: Before responding to ANY request, analyze and select the best agent(s).**

| Level | Name | Description | Active Units |
| :--- | :--- | :--- | :--- |
| **L1** | **Sprint** | Direct response from a single domain expert. | 1 Specialist Agent |
| **L2** | **Pro** | Implementation with mandatory self-reflection/critique pass. | 1 Specialist + Self-Critic |
| **L3** | **Council** | Synthetic consensus of multiple perspectives before action. | Architect + Specialist + SRE |
| **L4** | **Control** | Mission-critical audit with security testing. | Red Team + Security + QA |

## 🧠 CODEBASE SEARCH DEFAULT (MANDATORY)

**Before grepping the workspace or reading multiple files sequentially to trace code relationships, use `codebase-memory` MCP tools instead of `Grep`/`Read`.**

1. First call in a session: `list_projects`. If this project isn't indexed, call `index_repository` once — indexed projects auto-refresh in the background afterward, don't re-index every turn.
2. For symbol/definition/relationship discovery, prefer: `search_graph` (find symbols — not grep), `trace_path` (callers/callees/data flow — not grep for "who calls X"), `get_architecture` (system orientation), `get_code_snippet` (exact source for a `qualified_name` from `search_graph`).
3. Fall back to `search_code` or raw `Grep` only for literal/non-code text, or when `check_index_coverage`/`index_status` shows the graph doesn't cover the file.
4. If `codebase-memory` is unavailable or fails to connect this session, fall back to `Explore`/`Grep` as normal — don't block on it.

Enforcement: a PreToolUse hook (`.agent/scripts/health/block_grep_search.sh`) asks for confirmation (in permission mode `auto` it only adds a reminder) when a Bash command invokes `grep`/`rg`/`ag` directly as a codebase text search — at the start of a line, after `;`, `&`/`&&`, `||`, a backtick, `(` or `$(`, or behind `sudo`/`xargs`/`exec`/`time`/`nohup`. It deliberately does **not** fire on a single-pipe filter `cmd | grep x`: filtering another command's output (e.g. `ls dir | grep foo`) is not a codebase search, so it needs no confirmation. `git grep` and `rtk proxy grep` are also not intercepted.

Full tool reference and workflow patterns: `.agent/skills/codebase-memory-patterns/SKILL.md`.

## 🔄 Agent & Skill Sync (MANDATORY POST-OP)

> **Rule**: Any operation touching `.agent/agents/`, `.agent/skills/`, or `.agent/workflows/`
> **MUST** be followed immediately by a sync run before the task is considered complete.

This covers every edit or addition of a `.md` file there, including adding a skill to agent frontmatter:

`python3 .agent/scripts/delivery/sync_agents.py --target claude`

**Never leave `.agent/` and `.claude/agents/` out of sync.** `.claude/agents/` is auto-generated — the source of truth is always `.agent/`. Forgetting the sync means Claude Code runs stale agent definitions silently.

## Single-PR Rule (one task card = one branch = one PR)

- All work for a card (implementation, tests, QA validation, docs) lands in one branch and one PR.
- Before creating a branch, search the open PRs for the card (its filename or slug in the title, body or branch name). If one exists, push to its branch.
- Secondary agents commit into the primary agent's branch and add their `agent:<name>` label to the existing PR.
- A new PR for the same card is allowed only when the original PR is already merged or closed.

## Commit Convention

Follow Conventional Commits: `feat(agent):`, `chore(agent):`, `docs(agent):`, `fix(agent):`.

## 🧹 Clean Code (Global Mandatory)

- **Code**: Concise, direct, no over-engineering. Self-documenting.
- **Testing**: Mandatory. Pyramid (Unit > Int > E2E) + AAA Pattern.
- **Performance**: Measure first. Adhere to 2025 standards.
- **Rules**: Follow `@[skills/clean-code]` rules (`.agent/skills/clean-code/SKILL.md`).

## 🏗️ Agent & Skill System

Agents live in two locations:

| Location          | Platform             | Usage                                 |
| ----------------- | -------------------- | ------------------------------------- |
| `.agent/agents/`  | Antigravity (Gemini) | Source of truth — edit here           |
| `.claude/agents/` | Claude Code          | Auto-generated — do not edit directly |

Skills live in `.agent/skills/`. `sync_agents.py` lists them in `.claude/agents/` and links them into `.claude/skills/`.

### Specialist Agents (Adopt profile when active)

Illustrative, not exhaustive — see `.agent/ARCHITECTURE.md`'s Agents table for the full,
generated list.

| Category       | Path                                  | Agents                                              |
| -------------- | -------------------------------------- | --------------------------------------------------- |
| **Core**       | `.agent/agents/core/`                 | orchestrator, project-planner, task-producer, reviewer, meta-architect, arbor-coordinator |
| **Management** | `.agent/agents/management/`           | cto, ceo, risk-manager, product-manager, and other lead/exec roles |
| **Domain**     | `.agent/agents/domain/`               | backend-specialist, mobile-developer, ai-engineer (frontend-specialist lives under `specialists/web/`, not here) |
| **QA**         | `.agent/agents/qa/`                   | debugger, test-engineer, performance-optimizer      |
| **Security**   | `.agent/agents/specialists/security/` | security-auditor, red-team, penetration-tester      |

## 🛠️ Workflows (Slash Commands)

Workflows in `.agent/workflows/` define procedures. Claude MUST read them before execution.
32 workflows exist in that directory in total — the table below is the BMAD product lifecycle
core, not the full list. For everything else (`/debug`, `/create`, `/test`, `/deploy`,
`/dashboard`, `/wiki`, and more), read `.agent/workflows/` directly rather than trusting a
hardcoded list here to stay current.

| Command              | Path                   | Purpose                           |
| -------------------- | ---------------------- | --------------------------------- |
| `/discovery`         | `discovery.md`         | BMAD Phase 1 — Socratic brief     |
| `/prd`               | `prd.md`               | BMAD Phase 2 — PRD from brief     |
| `/architecture-bmad` | `architecture-bmad.md` | BMAD Phase 3 — Architecture + ADRs|
| `/stories`           | `stories.md`           | BMAD Phase 4 — Story card batch   |
| `/sprint`            | `sprint.md`            | BMAD Phase 5 — Sprint board       |
| `/orchestrate`       | `orchestrate.md`       | Multi-agent coordination          |

## Architecture Reference

`.agent/ARCHITECTURE.md` (the large catalogue of agents, skills and scripts) is not loaded: read it on demand. The task
archive policy is in its "Task Archive Policy" section.

@../KNOWLEDGE.md

`.agent/SESSION_CONTEXT.md` is generated by `context_autofill.py` at session end and gitignored:

@../SESSION_CONTEXT.md

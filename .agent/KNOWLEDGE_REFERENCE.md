# Knowledge Reference

> Descriptions of the kit's governance and self-healing mechanisms. Read a section when a task touches it; no agent needs
> this file at session start: never `@`-include it from `CLAUDE.md`. The everyday rules are in `.agent/KNOWLEDGE.md`.

## Council Governance (Voting Quorum)

**Not the same mechanism as the Council of Sages** (`.agent/KNOWLEDGE.md`), which is a debate that produces one reasoned verdict. Council Governance is a lightweight N-of-M **voting quorum** enforced by the MCP broker (`.agent/mcp-server-agent-kit`) for actions too sensitive to let a single agent execute unilaterally.

- **Tools**: `council_list` (see pending proposals), `council_vote` (cast a vote), `council_propose` (open a new proposal), `council_execute` (run an approved proposal's command).
- **Auto-interception**: Sensitive tool calls (currently `security_fix`) are intercepted by the broker's RBAC layer and converted into an open Proposal instead of executing directly — 2 votes required for security fixes, 3 for everything else by default. `council_execute` refuses to run anything not yet `approved`.
- **Voter identity**: `council_vote` uses the caller's `_agent` identity (the same field the RBAC layer already reads) to prevent one agent from casting more than one vote on the same proposal — voting twice as the same agent is a no-op, not two votes.
- **When your agent should vote**: if you are `risk-manager`, `quality-security-lead`, or `security-auditor` and a relevant proposal is open (check via `council_list`), review it on its merits and cast `council_vote` — do not rubber-stamp. Silence is not a vote; an open proposal with too few votes simply stays open.
- **When your agent should propose**: if you need to take an action gated by this mechanism and no proposal exists yet, call `council_propose` with a clear title rather than trying to bypass the gate.

## Ethics Council (Veto Governance)

**Not a unilateral block.** `ethics-auditor` used to veto alone (comment + bus message + a
blocker task file, with no durable, queryable record beyond that file). It now also records a
`VetoRecord` via `ethics_veto` and routes lifting through Council Governance (above), reusing
that voting plumbing rather than building a parallel system — designed via an actual Council of
Sages + Agent Arena + 4-persona-jury consultation on a local model, see
`tasks/done/2026-08/2026-08-02-multi-agent-ethics-council.md` in `prompt-library` for the full deliberation record.
Note: `ethics_veto` only records state — the agent still writes the task/PR comment and bus
notification itself, same as before; the blocker-task-file step alone is what's superseded (see
`ethics-auditor.md`'s Veto procedure for the precise split).

- **The veto itself is not voted on.** `ethics_veto(plan_or_task_ref, reason)` (ethics-auditor
  only) takes effect **immediately** — it's a block already in force, not a patch awaiting
  approval. This auto-creates a `VetoRecord` (separate table from `CouncilProposal`, so lifting
  is a pure state flip, not routed through `executeProposal`'s job-dispatch switch the way
  `security_fix` is) plus a `lift_ethics_veto` council proposal.
- **Only lifting a veto is voted on**, by a closed 3-role pool: `risk-manager`, `cto`,
  `security-auditor` — via `council_vote` then `council_execute`, same as any other proposal.
- **Self-veto-lift is rejected in code, not just discouraged in prose**: `voteProposal` refuses a
  `lift_ethics_veto` vote whose caller-supplied `_agent` is `ethics-auditor` — an honestly-identifying
  ethics-auditor can never reach the 3-vote quorum by itself. **Caveat, consistent with the rest
  of this server**: `_agent` is a client-supplied string with no cryptographic identity check
  anywhere in the binary (same trust model `withRBAC` and the pre-existing duplicate-vote check
  already rely on) — this stops the honest case, not a caller that lies about who it is.
  `security-auditor` is the fixed, pre-declared fallback for that seat (not an ad-hoc substitute —
  an ad-hoc pick would let the proposer hand-pick a favorable voter and defeat the point of an
  independent quorum) — the quorum size never silently drops from 3 to 2.
- **Manual override runbook**: if `executeProposal`'s `lift_ethics_veto` path is itself broken or
  unavailable, an operator may directly run
  `UPDATE veto_records SET status='lifted', lifted_by='manual-override', reason=<why> WHERE
  id=<veto id>` against the `mcp-server-agent-kit` Postgres database. This is an escape hatch for
  a broken code path, not a routine alternative to the quorum vote — treat any use of it as
  itself worth a post-mortem note.
- **Lifecycle**: intended to auto-escalate/notify if a veto sits unaddressed too long (e.g. 7
  days) — not yet automated as of this writing; `VetoRecord.CreatedAt` is already tracked so
  nothing blocks adding that watcher later (candidate: extend the `autonomous_reviewer_cron.py`
  family).

## Agent Arena (Independent-Candidate Debate)

**Not the same shape as Council of Sages.** Council of Sages is one sequential debate producing
one reasoned verdict. Agent Arena runs N named "candidates" (competing approaches, not
necessarily distinct personas) through `NUM_ROUNDS` (default 2) rounds of argument generation for
a role/subtask — each candidate sees only its **own** prior-round argument, never another
candidate's, which is what makes it a genuine debate rather than a shared-context discussion. A
judge scores the full transcript and picks a winner.

- **Python**: `.agent/scripts/orchestration/agent_arena.py`'s `conduct_debate(session_id, role,
  candidates, subtask)` — real LLM calls via `query_llm_safe`, local/cloud routing.
- **Claude-native**: `.claude/workflows/agent-arena.js` — same shape, `parallel()` per round
  (genuine barrier, not `pipeline()`, since all candidates argue simultaneously then the round
  advances together), judge output validated via `schema` with the candidate list as a dynamic
  enum (stricter than the source script's plain-text "must match one of these names, else
  fall back to candidates[0]" check). Real run on this session's ethics-council veto-routing
  question converged on the same winner as the local-Ollama Python run — see
  `tasks/done/2026-09/2026-09-08-port-agent-arena-agent-arenapy-to-a-claudeworkflows-script.md` in `prompt-library`.

## Hidden War Room (Sequential Role-Play Debate)

Fixed 4-role sequential debate, each role sees **all** prior roles' output (not independent, not
free-for-all): Optimist sets an unguarded frame → Skeptic attacks it → User Advocate re-centers
on the end user → Arbitrator synthesizes a final verdict.

- **Python**: `.agent/scripts/orchestration/hidden_war_room.py`'s `run_war_room(topic)` — also
  layers in a "DNA" user-preference-profile system (`load_dna`/`build_dna_block`/veto scoring)
  that personalizes each role's system prompt and can force a hard veto on the verdict.
- **Claude-native**: `.claude/workflows/hidden-war-room.js` — same 4-role sequential shape,
  **deliberately does not port the DNA/veto layer** (a separate personalization system, out of
  scope for "make the debate mechanism visible" — flagged explicitly rather than silently
  dropped). See
  `tasks/done/2026-09/2026-09-08-port-hidden-war-room-hidden-war-roompy-to-a-claudeworkflows-script.md` in `prompt-library`.

## Autonomous SRE & Resilience (War Room)

The repository is protected by an autonomous self-healing loop.

- **Incident Watcher**: Constantly monitors for failures (`incident_watcher.py`).
- **War Room Protocol**: When an incident is detected, the `war_room_manager.py` creates a temporary collaborative context for resolution.
- **Fix Verification**: Any autonomous fix MUST pass the full regression suite before being proposed as a PR.
- **Rollback First**: If an autonomous fix degrades system health (score < 70), it is rolled back immediately.

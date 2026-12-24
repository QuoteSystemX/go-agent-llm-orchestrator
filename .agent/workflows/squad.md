---
description: Squad orchestrator. Agents answer to one task in turn through the background daemon, then the Go tests run and failures are repaired. Use only when the user asks for the squad or for bin/orchestrate; for subagents of Claude Code use /orchestrate.
---

# /squad - Squad Orchestrator

$ARGUMENTS

---

Starts `.agent/scripts/orchestration/daemon/client.py`, the same program as `bin/orchestrate`. It starts its daemon if
none is running.

1. The task is the text above. If it is empty, ask for it.
2. Tell the user what a real run does: the agents' answers are recorded, not written to files; then `go test` runs, so a Go
   module and `go` are needed; if the tests fail, the repair **changes files in the working tree**. Before that, it may
   write the access settings for private Go modules to the global git config. If there are uncommitted changes, ask
   before the start.
3. Add `--dry-run` if the user asked for a trial: then no model is called and no test is run.
4. Run it from the repository root with the Bash tool and `run_in_background: true`; it takes from one to several
   minutes. Keep the quoted heredoc, so that the shell does not read the user's text as code:

```bash
TASK=$(cat <<'END_OF_TASK'
<the task>
END_OF_TASK
)
python3 .agent/scripts/orchestration/daemon/client.py --task "$TASK"
```

`pydantic` 2 is required. If it is missing, `.agent/bus/logs/daemon.log` says so: tell the user, do not install it
yourself.

## After the Start

- Tell the user that it has started. Each turn is recorded in `.agent/bus/debates/`: where the `debate-pane` mod is
  loaded, its pane opens by itself (or with `/debates`); elsewhere the output of the command is the only view.
- Do not play the roles yourself and do not poll: wait until the command ends, then read its output and its record, the
  newest `.agent/bus/debates/*-squad-*.jsonl` with this topic.
- Report the final status, the agents that took part and the result of the tests.
- The record tells who really answered: in each `turn_end` see `source`, `model` and `error`. A turn with the source
  `stub`, `fallback`, `error`, `no-answer` or `dry-run`, or with an error message as its text, is not a model's answer.
  If there is one, say so first and do not present the result as a real verdict.

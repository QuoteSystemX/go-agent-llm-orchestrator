---
description: Council of Sages. The red team role attacks a plan, the proposer defends it, the arbitrator gives the verdict. Use for an ADR or a plan that changes how services, data or contracts fit together.
---

# /council-of-sages - Debate a Plan

$ARGUMENTS

---

Starts `.agent/scripts/orchestration/arbitrator.py`, the same script that runs from a terminal.

1. The plan is the text above. If it names a file, use the text of the file. If it is empty, ask for the plan.
2. Choose a short id for it from Latin letters, digits and dashes.
3. Run it from the repository root with the Bash tool and `run_in_background: true`; it takes from one to several
   minutes. **On Windows skip this block and use the PowerShell one below it.** Keep the quoted heredoc, so that the shell
   does not read the user's text as code:

```bash
PLAN=$(cat <<'END_OF_PLAN'
<the plan>
END_OF_PLAN
)
python3 .agent/scripts/orchestration/arbitrator.py <id> --plan-text "$PLAN"
```

On Windows start with this, using the PowerShell tool and `run_in_background: true`: Python and the broker are in WSL, and
`python` in Windows may be only a stub. If WSL is missing, say so and stop. The closing `'@` must start its line; if a line
of the text starts with a quote and `@`, put a space before it, or the rest would run as code.

```powershell
@'
<the plan>
'@ | wsl.exe -e bash -lc 'sed -z ''s/\r//g;s/\s*$//'' | xargs -0 -I{} python3 .agent/scripts/orchestration/arbitrator.py <id> --plan-text {}'
```

## After the Start

- Tell the user that it has started. Each turn is recorded in `.agent/bus/debates/`: where the `debate-pane` mod is
  loaded, its pane opens by itself (or with `/debates`); elsewhere the output of the command is the only view.
- Do not play the roles yourself and do not poll: wait until the command ends, then read its output and its record, the
  newest `.agent/bus/debates/*-council-of-sages-*.jsonl` with this topic.
- Report the verdict, its conditions and the critiques that were not accepted.
- The record tells who really answered: in each `turn_end` see `source`, `model` and `error`. A turn with the source
  `stub`, `fallback`, `error`, `no-answer` or `dry-run`, or with an error message as its text, is not a model's answer.
  If there is one, say so first and do not present the result as a real verdict.

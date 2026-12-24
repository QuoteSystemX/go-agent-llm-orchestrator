---
description: Hidden War Room. Optimist, skeptic, user advocate and arbitrator discuss one question in turn. Use for a decision with trade-offs that is not yet a plan.
---

# /hidden-war-room - Four Roles Discuss

$ARGUMENTS

---

Starts `.agent/scripts/orchestration/hidden_war_room.py`, the same script that runs from a terminal.

1. The question is the text above. If it is empty, ask for it.
2. Run it from the repository root with the Bash tool and `run_in_background: true`; it takes from one to several
   minutes. **On Windows skip this block and use the PowerShell one below it.** Keep the quoted heredoc, so that the shell
   does not read the user's text as code:

```bash
TOPIC=$(cat <<'END_OF_TOPIC'
<the question>
END_OF_TOPIC
)
python3 .agent/scripts/orchestration/hidden_war_room.py "$TOPIC"
```

On Windows start with this, using the PowerShell tool and `run_in_background: true`: Python and the broker are in WSL, and
`python` in Windows may be only a stub. If WSL is missing, say so and stop. The closing `'@` must start its line; if a line
of the text starts with a quote and `@`, put a space before it, or the rest would run as code.

```powershell
@'
<the question>
'@ | wsl.exe -e bash -lc 'sed -z ''s/\r//g;s/\s*$//'' | xargs -0 -I{} python3 .agent/scripts/orchestration/hidden_war_room.py {}'
```

## After the Start

- Tell the user that it has started. Each turn is recorded in `.agent/bus/debates/`: where the `debate-pane` mod is
  loaded, its pane opens by itself (or with `/debates`); elsewhere the output of the command is the only view.
- Do not play the roles yourself and do not poll: wait until the command ends, then read its output and its record, the
  newest `.agent/bus/debates/*-hidden-war-room-*.jsonl` with this topic.
- Report the verdict, the main risk that the skeptic named and whether a veto was triggered.
- The record tells who really answered: in each `turn_end` see `source`, `model` and `error`. A turn with the source
  `stub`, `fallback`, `error`, `no-answer` or `dry-run`, or with an error message as its text, is not a model's answer.
  If there is one, say so first and do not present the result as a real verdict.

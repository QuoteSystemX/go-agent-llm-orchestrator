---
description: Agent Arena. Named candidate approaches argue for a task in up to two rounds and a judge picks the winner. Use to choose between two or more ways to do something.
---

# /agent-arena - Candidates Compete

$ARGUMENTS

---

Starts `.agent/scripts/orchestration/agent_arena.py`, the same script that runs from a terminal.

1. Take from the text above the question and two or more candidates (short names without commas and
   quotes). If the candidates are missing, propose them and ask.
2. The role is what is being decided, in a few words without quotes. The session id is a short label of your choice.
3. Run it from the repository root with the Bash tool and `run_in_background: true`; it takes from one to several
   minutes. **On Windows skip this block and use the PowerShell one below it.** Keep the quoted heredoc, so that the shell
   does not read the user's text as code:

```bash
QUESTION=$(cat <<'END_OF_QUESTION'
<the question>
END_OF_QUESTION
)
python3 .agent/scripts/orchestration/agent_arena.py <session id> '<role>' "$QUESTION" '<candidate 1>,<candidate 2>'
```

On Windows start with this, using the PowerShell tool and `run_in_background: true`: Python and the broker are in WSL, and
`python` in Windows may be only a stub. If WSL is missing, say so and stop. The closing `'@` must start its line; if a line
of the text starts with a quote and `@`, put a space before it, or the rest would run as code. The pairs of single quotes are needed.

```powershell
@'
<the question>
'@ | wsl.exe -e bash -lc 'sed -z ''s/\r//g;s/\s*$//'' | xargs -0 -I{} python3 .agent/scripts/orchestration/agent_arena.py <session id> ''<role>'' {} ''<candidate 1>,<candidate 2>'''
```

## After the Start

- Tell the user that it has started. Each turn is recorded in `.agent/bus/debates/`: where the `debate-pane` mod is
  loaded, its pane opens by itself (or with `/debates`); elsewhere the output of the command is the only view.
- Do not play the roles yourself and do not poll: wait until the command ends, then read its output and its record, the
  newest `.agent/bus/debates/*-agent-arena-*.jsonl` with this topic.
- Report the winner, the strongest argument of each candidate and how many rounds ran: slow models get only one.
- The record tells who really answered: in each `turn_end` see `source`, `model` and `error`. A turn with the source
  `stub`, `fallback`, `error`, `no-answer` or `dry-run`, or with an error message as its text, is not a model's answer.
  If there is one, say so first and do not present the result as a real verdict.

---
description: True Arena. Different models answer the same question and the strongest one judges and merges the answers. Use to compare models on one question.
---

# /true-arena - Models Compete

$ARGUMENTS

---

Starts `.agent/scripts/orchestration/arena_engine.py`, the same script that runs from a terminal.

1. The question is the text above. If it is empty, ask for it.
2. Only if the user named models, add `--models <model> <model>`: the script picks the judge among them.
3. Run it from the repository root with the Bash tool and `run_in_background: true`; it takes from one to several
   minutes. **On Windows skip this block and use the PowerShell one below it.** Keep the quoted heredoc, so that the shell
   does not read the user's text as code:

```bash
QUESTION=$(cat <<'END_OF_QUESTION'
<the question>
END_OF_QUESTION
)
python3 .agent/scripts/orchestration/arena_engine.py "$QUESTION"
```

On Windows start with this, using the PowerShell tool and `run_in_background: true`: Python and the broker are in WSL, and
`python` in Windows may be only a stub. If WSL is missing, say so and stop. The closing `'@` must start its line; if a line
of the text starts with a quote and `@`, put a space before it, or the rest would run as code. `--models` goes after `{}`.

```powershell
@'
<the question>
'@ | wsl.exe -e bash -lc 'sed -z ''s/\r//g;s/\s*$//'' | xargs -0 -I{} python3 .agent/scripts/orchestration/arena_engine.py {}'
```

## After the Start

- Tell the user that it has started. Each turn is recorded in `.agent/bus/debates/`: where the `debate-pane` mod is
  loaded, its pane opens by itself (or with `/debates`); elsewhere the output of the command is the only view.
- Do not play the roles yourself and do not poll: wait until the command ends, then read its output and its record, the
  newest `.agent/bus/debates/*-true-arena-*.jsonl` with this topic.
- Report the final answer, the answers from the saved report, the models that really answered and the path of the saved
  report.
- With no local models only one model may answer. If there was one duelist, or `model` is the same in all their turns, say
  first that no comparison took place.
- The record tells who really answered: in each `turn_end` see `source`, `model` and `error`. A turn with the source
  `stub`, `fallback`, `error`, `no-answer` or `dry-run`, or with an error message as its text, is not a model's answer.
  If there is one, say so first and do not present the result as a real verdict.

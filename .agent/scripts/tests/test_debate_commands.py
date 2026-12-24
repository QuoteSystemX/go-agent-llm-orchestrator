"""The slash commands that start the debates name scripts and arguments that exist."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
COMMANDS = ["council-of-sages", "agent-arena", "true-arena", "hidden-war-room", "squad"]


@pytest.mark.parametrize("name", COMMANDS)
def test_command_starts_an_existing_script(name):
    text = (REPO_ROOT / ".agent" / "workflows" / f"{name}.md").read_text(encoding="utf-8")
    block = re.search(r"```bash\n(.*?)```", text, re.S).group(1)
    script = re.search(r"python3 (\S+\.py)", block).group(1)

    assert (REPO_ROOT / script).is_file()
    # The record that the command tells to read is one that a script writes.
    kind = re.search(r"debates/\*-([a-z-]+)-\*\.jsonl", text).group(1)
    engine = "squad_orchestrator.py" if name == "squad" else Path(script).name
    source = (REPO_ROOT / ".agent/scripts/orchestration" / engine).read_text(encoding="utf-8")
    assert f'DebateRun("{kind}"' in source

    # The user's text must reach the script as it is, whatever quotes or $(...) it holds.
    value = "it's \"x\" $(exit 3) `y`"
    shell = re.sub(r"<the [a-z]+>", lambda _: value, block, count=1)
    shell = re.sub(r"<[a-z0-9 ]+>", "x", shell)
    shell = shell.replace(f"python3 {script}", f"{sys.executable} -c 'import sys; print(sys.argv[1:])'")
    out = subprocess.run(["bash", "-c", shell], capture_output=True, text=True, check=True).stdout
    assert repr(value) in out

    # On Windows the text goes through the standard input of WSL.
    block = re.search(r"```powershell\n(.*?)```", text, re.S).group(1)
    # Single quotes: PowerShell must not expand $ in the role and the candidates.
    line = re.fullmatch(r"@'\n<the [a-z]+>\n'@ \| wsl\.exe -e bash -lc '(.*)'\n", block).group(1)
    assert '"' not in line  # PowerShell 5.1 loses them on the way to a program.
    assert "'" not in line.replace("''", "")
    line = re.sub(r"<[a-z0-9 ]+>", "$(x) y", line.replace("''", "'").replace("<id>", "x").replace("<session id>", "x"))
    line = line.replace(f"python3 {script}", f"{sys.executable} -c 'import sys; print(sys.argv[1:])'")
    out = subprocess.run(
        ["bash", "-c", line], input=f"{value}\r\nline 2\r\n", capture_output=True, text=True, check=True
    ).stdout
    assert repr(f"{value}\nline 2") in out
    if name == "agent-arena":
        assert "['x', '$(x) y'," in out and "'$(x) y,$(x) y']" in out

"""Shared fixtures."""
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


@pytest.fixture(autouse=True)
def debates_off_the_real_bus(tmp_path, monkeypatch):
    """A test that runs a multi-agent script must not show up in the debates pane."""
    monkeypatch.setattr("context.debate_events.DEBATES_DIR", tmp_path / "debates")

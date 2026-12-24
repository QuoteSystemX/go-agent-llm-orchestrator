#!/usr/bin/env python3
"""JSON in the terminal keeps its letters where the output can show them."""
import io
import json
import sys

import pytest

from lib.common import print_json

WORD = "caf\u00e9 \u0436"


@pytest.mark.parametrize("encoding, value, readable", [
    ("utf-8", WORD, True),
    ("cp1252", WORD, False),
    ("cp1252", "caf\u00e9", False),
    ("utf-8", "half \ud83d", False),
])
def test_letters_or_escapes(monkeypatch, encoding, value, readable):
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding=encoding, newline="\n"))

    print_json({"a": value})
    sys.stdout.flush()

    text = raw.getvalue().decode(encoding)
    assert json.loads(text) == {"a": value}
    assert ("\\u" not in text) == readable

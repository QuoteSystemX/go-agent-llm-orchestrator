#!/usr/bin/env python3
from health.catalog_size_check import check


def test_limit_is_inclusive(tmp_path):
    doc = tmp_path / "ARCHITECTURE.md"
    doc.write_text("\u00e9" * 10, encoding="utf-8")
    assert check(doc, limit=10)[0]
    assert not check(doc, limit=9)[0]


def test_catalog_is_within_the_limit():
    ok, message = check()
    assert ok, message

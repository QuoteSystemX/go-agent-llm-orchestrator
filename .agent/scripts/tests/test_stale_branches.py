"""Tests for delivery/stale_branches.py against a real local git remote; only the GitHub API is faked."""
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "delivery"))
import stale_branches  # noqa: E402

DAY = 86400


class Remote:
    def __init__(self, root):
        self.path = str(root / "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.path], check=True)
        self.git("config", "uploadpack.allowFilter", "true")
        self.tree = self.git("hash-object", "-t", "tree", "-w", "/dev/null")

    def git(self, *args, **env):
        return subprocess.run(["git", "-C", self.path, *args], env={**os.environ, **env}, check=True,
                              capture_output=True, text=True).stdout.strip()

    def branch(self, name, age_days, pull=None):
        stamp = f"{int(time.time() - age_days * DAY)} +0000"
        sha = self.git("commit-tree", self.tree, "-m", name, GIT_COMMITTER_DATE=stamp, GIT_AUTHOR_DATE=stamp,
                       GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        self.git("update-ref", f"refs/heads/{name}", sha)
        if pull:
            self.git("update-ref", f"refs/pull/{pull}/head", sha)
        return sha

    def names(self):
        return set(self.git("for-each-ref", "refs/heads", "--format=%(refname:lstrip=2)").split())


@pytest.fixture
def remote(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    remote = Remote(tmp_path)
    remote.branch("main", 90, pull=1)
    return remote


def test_deletes_only_old_branches_that_a_closed_pull_request_keeps(remote, capsys):
    remote.branch("closed/old", 20, pull=2)
    remote.branch("closed/recent", 3, pull=3)
    remote.branch("open/old", 20, pull=4)
    orphan = remote.branch("orphan", 20)

    assert stale_branches.run(remote.path, lambda: {"open/old"}, 14, dry_run=False) == 0

    assert remote.names() == {"main", "closed/recent", "open/old", "orphan"}
    out = capsys.readouterr().out
    assert "- `closed/old` #2" in out
    assert "Kept: 1 old branches" in out and orphan in out


def test_a_branch_with_commits_after_its_pull_request_is_kept(remote):
    remote.branch("moved-on", 30, pull=2)
    remote.branch("moved-on", 20)
    stale_branches.run(remote.path, set, 14, dry_run=False)
    assert "moved-on" in remote.names()


def test_dry_run_deletes_nothing(remote, capsys):
    remote.branch("closed/old", 20, pull=2)
    assert stale_branches.run(remote.path, set, 14, dry_run=True) == 0
    assert "closed/old" in remote.names()
    assert "Would delete 1" in capsys.readouterr().out


def test_the_cap_takes_the_oldest_first_and_works_across_push_batches(remote, monkeypatch):
    monkeypatch.setattr(stale_branches, "MAX_PER_RUN", 3)
    monkeypatch.setattr(stale_branches, "PUSH_BATCH", 2)
    for number in range(5):
        remote.branch(f"b{number}", 20 + number, pull=10 + number)
    stale_branches.run(remote.path, set, 14, dry_run=False)
    assert remote.names() == {"main", "b0", "b1"}


def test_a_branch_that_moved_or_vanished_after_it_was_read_is_no_failure(remote, monkeypatch, capsys):
    remote.branch("closed/old", 20, pull=2)
    remote.branch("closed/quiet", 20, pull=3)
    remote.branch("closed/gone", 20, pull=4)
    real = stale_branches.delete

    def push_first(*args):
        remote.branch("closed/old", 0)
        remote.git("update-ref", "-d", "refs/heads/closed/gone")
        return real(*args)

    monkeypatch.setattr(stale_branches, "delete", push_first)
    assert stale_branches.run(remote.path, set, 14, dry_run=False) == 0
    assert remote.names() == {"main", "closed/old"}
    assert "left alone: 2" in capsys.readouterr().out


def test_a_pull_request_opened_while_the_branches_are_read_keeps_its_branch(remote, monkeypatch):
    remote.branch("reopened", 20, pull=2)
    opened = set()
    real = stale_branches.read_branches

    def open_after_reading(*args):
        result = real(*args)
        opened.add("reopened")
        return result

    monkeypatch.setattr(stale_branches, "read_branches", open_after_reading)
    stale_branches.run(remote.path, lambda: set(opened), 14, dry_run=False)
    assert "reopened" in remote.names()


def test_a_refused_branch_fails_the_run_but_not_the_others(remote, capsys):
    remote.branch("closed/old", 20, pull=2)
    remote.branch("locked", 20, pull=3)
    hook = Path(remote.path, "hooks", "update")
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\n[ "$1" != refs/heads/locked ]\n')
    hook.chmod(0o755)
    assert stale_branches.run(remote.path, set, 14, dry_run=False) == 1
    assert remote.names() == {"main", "locked"}
    assert "Refused, see the log: 1" in capsys.readouterr().out


def test_open_pull_requests_are_read_page_by_page_with_their_targets(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    pulls = [{"head": {"ref": f"h{i}"}, "base": {"ref": "main"}} for i in range(100)]
    pages = [pulls, [{"head": {"ref": "last"}, "base": {"ref": "stacked"}}]]
    asked = []

    def urlopen(request, timeout):
        asked.append(request.full_url)
        return io.BytesIO(json.dumps(pages[len(asked) - 1]).encode())

    monkeypatch.setattr(stale_branches.urllib.request, "urlopen", urlopen)
    assert stale_branches.open_pr_branches("o/r") == {f"h{i}" for i in range(100)} | {"main", "last", "stacked"}
    assert [url[-6:] for url in asked] == ["page=1", "page=2"]

#!/usr/bin/env python3
"""stale_branches.py — deletes old branches whose pull request is closed, almost without the GitHub API.

A branch is deleted when all of this holds:
  * its last commit is older than --days;
  * that commit is the head of a pull request, so GitHub keeps it in refs/pull/<N>/head after the
    branch is gone: no commit is lost;
  * no open pull request comes from it or targets it, and it is not the default branch.
An old branch whose last commit is in no pull request is only listed: deleting it could lose work.

Branch dates come from one `git fetch`, which does not count against the API limit. The API is asked only for
the open pull requests, one request per 100. Standard library only (so no ResilientSession): it runs on a bare CI runner.

Usage: GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/name stale_branches.py --days 14 [--dry-run]
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

MAX_PER_RUN = 200  # the oldest go first, the rest wait for the next run
PUSH_BATCH = 100


def git(repo, *args, check=True):
    """Runs git in repo and returns its stdout. The token goes through the environment, never the command line."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.extraHeader",
                   GIT_CONFIG_VALUE_0=f"Authorization: Basic {basic}")
    done = subprocess.run(["git", "-C", repo, *args], env=env, stdout=subprocess.PIPE, text=True, check=check)
    return done.stdout


def open_pr_branches(repository):
    """Branches that an open pull request comes from or targets."""
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    branches, page = set(), 1
    while True:
        request = urllib.request.Request(
            f"{api}/repos/{repository}/pulls?state=open&per_page=100&page={page}",
            headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            pulls = json.load(response)
        for pull in pulls:
            branches.update((pull["head"]["ref"], pull["base"]["ref"]))
        if len(pulls) < 100:
            return branches
        page += 1


def read_branches(repo, url):
    """Returns the default branch, {branch: (sha, commit time)} and {sha: number of the pull request it heads}."""
    git(repo, "fetch", "--quiet", "--depth=1", "--filter=tree:0", url, "+refs/heads/*:refs/heads/*")
    lines = git(repo, "for-each-ref", "refs/heads", "--format=%(objectname) %(committerdate:unix) %(refname:lstrip=2)")
    branches = {}
    for line in lines.splitlines():
        sha, committed, name = line.split(" ", 2)
        branches[name] = (sha, int(committed))
    default, pulls = None, {}
    for line in git(repo, "ls-remote", "--symref", url, "HEAD", "refs/pull/*/head").splitlines():
        value, ref = line.split("\t")
        if value.startswith("ref: refs/heads/"):
            default = value[len("ref: refs/heads/"):]
        elif ref.startswith("refs/pull/"):
            pulls[value] = int(ref.split("/")[2])
    if default is None:
        raise RuntimeError("the remote did not name its default branch")
    return default, branches, pulls


def choose(branches, pulls, keep, cutoff):
    """Splits the branches older than cutoff into (to delete, in no pull request), the oldest first."""
    old = sorted((committed, name, sha) for name, (sha, committed) in branches.items()
                 if committed < cutoff and name not in keep)
    return [b for b in old if b[2] in pulls], [b for b in old if b[2] not in pulls]


def delete(repo, url, chosen):
    """Deletes the branches; returns (names that moved or vanished since they were read, names that were refused)."""
    changed, refused = [], []
    for start in range(0, len(chosen), PUSH_BATCH):
        batch = chosen[start:start + PUSH_BATCH]
        leases = [f"--force-with-lease=refs/heads/{name}:{sha}" for _, name, sha in batch]
        output = git(repo, "push", "--porcelain", *leases, url, *(f":refs/heads/{name}" for _, name, _ in batch),
                     check=False)
        results = {line.split("\t")[1].split(":", 1)[1]: line for line in output.splitlines() if line.count("\t") == 2}
        for _, name, _ in batch:
            result = results.get(f"refs/heads/{name}", "")
            if "(stale info)" in result:
                changed.append(name)
            elif not result.startswith("-\t"):
                refused.append(name)
    return changed, refused


def report(text):
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            summary.write(text + "\n")


def run(url, read_open_branches, days, dry_run):
    with tempfile.TemporaryDirectory() as repo:
        git(repo, "init", "--quiet", "--bare")
        default, branches, pulls = read_branches(repo, url)
        # Asked last, so that a pull request opened a moment ago is seen.
        keep = read_open_branches() | {default}
        chosen, orphans = choose(branches, pulls, keep, time.time() - days * 86400)
        batch = chosen[:MAX_PER_RUN]
        changed, refused = ([], []) if dry_run else delete(repo, url, batch)
    kept = {*changed, *refused}

    def day(committed):
        return time.strftime("%Y-%m-%d", time.gmtime(committed))

    report(f"### Stale branches: {len(branches)} in total, {len(chosen)} older than {days} days kept in a pull request\n")
    report(f"{'Would delete' if dry_run else 'Deleted'} {len(batch) - len(kept)}, "
           f"left for the next runs {len(chosen) - len(batch)}. "
           "To restore one: `git fetch origin refs/pull/<N>/head && git push origin <sha>:refs/heads/<name>`.\n")
    for committed, name, sha in batch:
        if name not in kept:
            report(f"- `{name}` #{pulls[sha]}, {day(committed)}, {sha}")
    if orphans:
        report(f"\n#### Kept: {len(orphans)} old branches whose last commit is in no pull request\n")
        for committed, name, sha in orphans:
            report(f"- `{name}` {day(committed)}, {sha}")
    for title, names in (("Changed meanwhile, left alone", changed), ("Refused, see the log", refused)):
        if names:
            report(f"\n#### {title}: {len(names)}\n")
            for name in names:
                report(f"- `{name}`")
    return 1 if refused else 0


def main():
    parser = argparse.ArgumentParser(description="Delete old branches whose pull request is closed.")
    parser.add_argument("--days", type=int, required=True, help="age of the last commit, in days")
    parser.add_argument("--dry-run", action="store_true", help="only list the branches")
    args = parser.parse_args()
    repository = os.environ["GITHUB_REPOSITORY"]
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    return run(f"{server}/{repository}.git", lambda: open_pr_branches(repository), args.days, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())

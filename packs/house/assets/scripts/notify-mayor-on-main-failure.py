#!/usr/bin/env python3
"""notify-mayor-on-main-failure: mail the mayor when a workflow starts
failing on a rig's default branch.

For every rig whose `origin` is on GitHub, each run reads the latest 100
GitHub Actions runs on the default branch, and looks at the finished ones that
a push or a schedule started.

  - A workflow that fails after it last passed gets one mail, with the
    workflow, the commit, the failed jobs and a link. While it goes on failing
    there are no more mails. Once it has passed, its next failure is new.
  - A cancelled or skipped run says nothing either way: a newer push cancels
    older runs all the time.
  - The first look at a repository only takes note of what it finds, so
    installing the order sends no mail about old failures.
  - A mail that cannot be sent is tried again on the next run.

It changes nothing on GitHub, and files no bug.

Environment (all optional):
  MAIN_FAILURE_DRY_RUN=1    print the mail instead of sending it; the state
                            file is left untouched
  MAIN_FAILURE_NOTICE_TO    the mayor's mail address; default: the session
                            whose template ends in "mayor"

State: $GC_PACK_STATE_DIR/notify-mayor-on-main-failure-state.json. For each
repository and workflow: whether it was failing, and the finished runs seen.
"""

import json
import os
import re
import subprocess
import sys
import tempfile

NAME = "notify-mayor-on-main-failure"
DRY = os.environ.get("MAIN_FAILURE_DRY_RUN", "0") == "1"
CITY = os.environ.get("GC_CITY") or os.environ.get("GC_CITY_PATH") or os.getcwd()
STATE_DIR = os.environ.get("GC_PACK_STATE_DIR") or os.path.join(
    os.environ.get("GC_CITY_RUNTIME_DIR") or os.path.join(CITY, ".gc", "runtime"), "packs", "house")
STATE_FILE = os.path.join(STATE_DIR, NAME + "-state.json")

EVENTS = {"push", "schedule"}
FAILED = {"failure", "timed_out", "startup_failure"}
GITHUB_RE = re.compile(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")
problems = 0


def warn(msg):
    global problems
    problems += 1
    print(f"{NAME}: {msg}", file=sys.stderr, flush=True)


def run(*args):
    """Run a command in the city. Returns (ok, stdout, error); never raises."""
    try:
        p = subprocess.run(args, cwd=CITY, capture_output=True, text=True, timeout=120)
        return p.returncode == 0, p.stdout, (p.stderr or p.stdout).strip()[-300:]
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "", str(e)


def read_json(*args):
    """(data, error) of a command that prints JSON; data is None on failure."""
    ok, out, err = run(*args)
    if not ok:
        return None, err
    try:
        return json.loads(out), ""
    except ValueError:
        return None, f"not JSON: {out[:200]}"


def repositories():
    """The GitHub repositories of this city's rigs, each once."""
    data, err = read_json("gc", "rig", "list", "--json")
    if data is None:
        warn(f"cannot list the rigs: {err}")
        return []
    repos = []
    for r in data.get("rigs", []) if isinstance(data, dict) else data:
        if r.get("hq") or not r.get("path"):
            continue
        # The configured URL, before any insteadOf rewriting.
        ok, out, _ = run("git", "-C", r["path"], "config", "--get", "remote.origin.url")
        m = GITHUB_RE.search(out.strip()) if ok else None
        if m and f"{m.group(1)}/{m.group(2)}" not in repos:
            repos.append(f"{m.group(1)}/{m.group(2)}")
    return repos


def mayor_address():
    to = os.environ.get("MAIN_FAILURE_NOTICE_TO")
    if to:
        return to
    data, _ = read_json("gc", "session", "list", "--json")
    for s in (data.get("sessions") or [] if isinstance(data, dict) else data or []):
        if re.search(r"(^|\.)mayor$", s.get("template") or ""):
            return s.get("alias") or s.get("name") or s.get("template")
    return "mayor"


def mail(repo, base, failure, newest):
    """Tell the mayor about a workflow's first failure. False: not sent."""
    workflow, commit = failure["workflowName"], failure["headSha"][:8]
    data, _ = read_json("gh", "run", "view", str(failure["databaseId"]), "-R", repo, "--json", "jobs")
    jobs = [j["name"] for j in (data or {}).get("jobs", []) if j.get("conclusion") in FAILED]
    since = "It has passed on a later run." if newest["conclusion"] == "success" else \
        "No later run has passed yet."
    subject = f"Failed on {base}: {repo} {workflow} at {commit}"
    body = (f"Workflow:    {workflow}\n"
            f"Repository:  {repo}, branch {base}\n"
            f"Commit:      {failure['headSha']}\n"
            f"Started by:  {failure['event']}, {failure['createdAt']}\n"
            f"Result:      {failure['conclusion']}\n"
            f"Failed jobs: {', '.join(jobs) or 'GitHub lists none'}\n"
            f"Run:         {failure['url']}\n\n"
            f"{since} You get no more mail about this workflow on {base} until it has passed and fails again.")
    if DRY:
        print(f"{NAME}: WOULD mail: {subject}\n{body}")
        return True
    ok, _, err = run("gc", "mail", "send", mayor_address(), "--notify", "--dedup",
                     f"main-failure:{repo}:{failure['databaseId']}", "-s", subject, "-m", body)
    if ok:
        print(f"{NAME}: mailed: {subject}", flush=True)
    else:
        warn(f"cannot mail the mayor about {failure['url']}: {err}")
    return ok


def check(repo, before):
    """Mail new failures in one repository. Returns its new state, or the old
    one when GitHub cannot be read. before is None on the first look."""
    data, err = read_json("gh", "repo", "view", repo, "--json", "defaultBranchRef")
    base = ((data or {}).get("defaultBranchRef") or {}).get("name")
    if not base:
        warn(f"{repo}: cannot read the default branch: {err}")
        return before
    runs, err = read_json("gh", "run", "list", "-R", repo, "--branch", base, "--limit", "100", "--json",
                          "conclusion,createdAt,databaseId,event,headSha,status,url,workflowDatabaseId,workflowName")
    if runs is None:
        warn(f"{repo}: cannot list the runs on {base}: {err}")
        return before
    workflows = {}
    for r in sorted(runs, key=lambda r: (r["createdAt"], r["databaseId"])):
        if r["event"] in EVENTS and r["status"] == "completed" and r["conclusion"] in FAILED | {"success"}:
            workflows.setdefault(str(r["workflowDatabaseId"]), []).append(r)
    listed = {str(r["databaseId"]) for r in runs}
    # A workflow with no finished run among the latest 100 keeps its state.
    after = dict(before or {})
    for wid, finished in workflows.items():
        old = (before or {}).get(wid) or {"failing": False, "seen": {}}
        # Runs seen before, until they leave the list. A run that is being run
        # again is not finished, but must not count as new when it fails again.
        seen = {i: c for i, c in old["seen"].items() if i in listed}
        # When none of these runs was seen, the state from last time stands.
        failing = old["failing"] and str(finished[0]["databaseId"]) not in seen
        sent = True
        for r in finished:
            i, bad = str(r["databaseId"]), r["conclusion"] in FAILED
            if bad and not failing and before is not None and seen.get(i) not in FAILED:
                sent = mail(repo, base, r, finished[-1])
                if not sent:
                    break
            failing = bad
            seen[i] = r["conclusion"]
        after[wid] = {"failing": failing, "seen": seen} if sent else old
    return after


def main():
    try:
        with open(STATE_FILE) as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}
    except ValueError as e:
        warn(f"starting over, the state file cannot be read: {e}")
        state = {}
    for repo in repositories():
        after = check(repo, state.get(repo))
        if after is not None:
            state[repo] = after
    if not DRY:
        os.makedirs(STATE_DIR, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=STATE_DIR, prefix=NAME)
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, indent=1, sort_keys=True)
        os.replace(tmp, STATE_FILE)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

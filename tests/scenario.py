"""Helpers for the test scenarios. tests/run.py sets the environment.

Importing this module resets what scenarios share: the order's state, the
city settings and earlier investigations. Each scenario numbers its pull
requests with pr_numbers(), so scenarios in one city never collide.
"""
import datetime, json, os, subprocess, sys

ROOT, NUMBER = os.environ["PACK_TEST_ROOT"], int(os.environ["PACK_TEST_NUMBER"])
CITY, RIG, WORLD = f"{ROOT}/city", f"{ROOT}/rig", f"{ROOT}/bin/world.json"
SCRIPTS = f"{ROOT}/packs/house/assets/scripts"
STATE = f"{CITY}/.gc/runtime/packs/house/pr-readiness-state.json"
REPO = "example/app"
BILLING = "The job was not started because recent account payments have failed or your spending limit needs to be increased."
failures = 0


# ── checks ──────────────────────────────────────────────────────────────

def check(label, ok, detail=""):
    global failures
    failures += not ok
    print(f"PASS {label}" if ok else f"FAIL {label}: {detail}")


def equal(label, got, want):
    check(label, got == want, f"got {got!r}, want {want!r}")


def end():
    """Every scenario's last call: the runner fails one that never gets here."""
    if failures:
        sys.exit(1)
    print("END")


# ── commands ────────────────────────────────────────────────────────────

def run(*cmd, cwd=CITY):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def must(*cmd, cwd=CITY):
    p = run(*cmd, cwd=cwd)
    if p.returncode:
        raise RuntimeError(f"{' '.join(cmd)[:300]} failed ({p.returncode}): {(p.stderr or p.stdout)[-600:]}")
    return p.stdout.strip()


def git(*args):
    return must("git", *args, cwd=RIG)


def bd(*args, rig=None):
    return must("gc", "bd", *(["--rig", rig] if rig else []), *args)


def bd_json(*args, rig=None):
    return json.loads(bd(*args, "--json", rig=rig) or "[]")


def create(title, metadata=None, type="task", rig="t", extra=()):
    return bd("create", title, "-t", type, "--metadata", json.dumps(metadata or {}), *extra, "--silent", rig=rig)


def close(bead, rig="t"):
    bd("close", bead, "-r", "done", rig=rig)


def set_meta(bead, rig="t", **values):
    """set_meta(root, pr_url=...) sets gc.build.pr_url."""
    bd("update", bead, *[x for k, v in values.items() for x in ("--set-metadata", f"gc.build.{k}={v}")], rig=rig)


def meta(bead, key, rig="t"):
    """The bead's gc.build.<key>."""
    d = bd_json("show", bead, rig=rig)
    return ((d[0] if isinstance(d, list) else d).get("metadata") or {}).get(f"gc.build.{key}")


def script(name, *args):
    return must(sys.executable, f"{SCRIPTS}/{name}.py", *args)


def setting(name, value):
    script("city-settings", "set", name, value, "--reason", "test", "--by", "tester")


def setting_is_on(name):
    line = next(l for l in script("city-settings", "show").splitlines() if name in l)
    return line.split(":", 1)[1].split()[0] == "ON"


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── GitHub, as bin/gh shows it ──────────────────────────────────────────

def world():
    with open(WORLD) as f:
        return json.load(f)


def save_world(w):
    with open(WORLD, "w") as f:
        json.dump(w, f, indent=1)


def github(*pulls, **extra):
    """Start GitHub with these pull requests. queue=True: main has a merge queue."""
    save_world({"repo": REPO, "annotations": {}, "runs": {}, "prs": {str(p["number"]): p for p in pulls}, **extra})


def update(n, **values):
    w = world()
    w["prs"][str(n)].update(values)
    save_world(w)


def pr_numbers(count):
    return [100 * NUMBER + i for i in range(1, count + 1)]


def url(n):
    return f"https://github.com/{REPO}/pull/{n}"


def branch(n, base="origin/main"):
    """Push a branch pr-<n> with one commit, and return the commit."""
    git("switch", "-q", "-c", f"pr-{n}", "--no-track", base)
    with open(f"{RIG}/pr-{n}.txt", "w") as f:
        f.write(f"{n}\n")
    git("add", f"pr-{n}.txt")
    git("commit", "-q", "-m", f"pr {n}")
    head = git("rev-parse", "HEAD")
    git("push", "-q", "origin", f"HEAD:refs/heads/pr-{n}", f"HEAD:refs/pull/{n}/head")
    git("switch", "-q", "main")
    git("branch", "-D", "-q", f"pr-{n}")
    return head


def job(name, conclusion=None, id=900, run=500, **extra):
    """A check run; no conclusion means it is still running."""
    return {"__typename": "CheckRun", "name": name, "workflowName": "CI", "conclusion": conclusion,
            "status": "COMPLETED" if conclusion else "IN_PROGRESS",
            "detailsUrl": f"https://github.com/{REPO}/actions/runs/{run}/job/{id}", **extra}


def pull(n, head, draft=False, checks=(), required=(), **extra):
    """An open pull request. required: rows of `gh pr checks --required`.
    bin/gh works out mergeStateStatus; github_says="BLOCKED" overrides it."""
    return {"number": n, "isDraft": draft, "headRefName": f"pr-{n}", "headRefOid": head, "url": url(n),
            "autoMergeRequest": None, "isCrossRepository": False, "title": f"pr {n}", "body": "", "mergeable": "MERGEABLE",
            "statusCheckRollup": list(checks),
            "required": list(required), "state": "OPEN", "mergedAt": None, **extra}


def queue_run(id, n, conclusion, jobs):
    """A finished run of the merge queue's temporary branch for pull request n."""
    w = world()
    w.setdefault("queue_runs", []).insert(0, {
        "databaseId": id, "headBranch": f"gh-readonly-queue/main/pr-{n}-abc", "status": "completed",
        "conclusion": conclusion, "createdAt": now(), "url": "u", "workflowName": "CI"})
    w.setdefault("run_jobs", {})[str(id)] = jobs
    save_world(w)


def leave_queue(n, reason="The merge queue's required status checks failed"):
    w = world()
    p = w["prs"][str(n)]
    p["inQueue"] = False
    p["events"].append({"__typename": "RemovedFromMergeQueueEvent", "createdAt": now(), "reason": reason})
    save_world(w)


def fail_in_queue(id, n, name):
    queue_run(id, n, "failure", [{"id": id, "name": name, "conclusion": "failure"}])
    leave_queue(n)


def is_draft(n):
    return world()["prs"][str(n)]["isDraft"]


def in_queue(n):
    return bool(world()["prs"][str(n)].get("inQueue"))


# ── the city's records ──────────────────────────────────────────────────

def build(n, head=None, closed=True, **values):
    """A build's workflow root that names pull request n, its review approved."""
    md = {"pr_url": url(n), "code_review_status": "approved", **({"code_review_head": head} if head else {}), **values}
    root = create(f"build {n}", {"gc.kind": "workflow", "gc.formula_name": "build-basic", "gc.outcome": "pass",
                                 **{f"gc.build.{k}": v for k, v in md.items()}})
    if closed:
        close(root)
    return root


def review_files(root, commit):
    """The review files a build-basic run leaves: its root records where they
    are, but not which commit was reviewed."""
    folder = f"{RIG}/plans/{root}"
    os.makedirs(folder)
    for name, text in (("context", f"| Base | `{git('rev-parse', 'origin/main')}` |\n| Head (commit id) | `{commit}` |\n"),
                       ("report", "verdict: approve\n")):
        with open(f"{folder}/review-{name}.md", "w") as f:
            f.write(text)
    set_meta(root, code_review_context_path=f"{folder}/review-context.md", review_report_path=f"{folder}/review-report.md")


def fix_build(bug, closed=False, **values):
    """A build launched on a bug. As in gc, its input convoy tracks the bug,
    and it works on an item it made from the bug, not on the bug itself."""
    convoy = create(f"input convoy for {bug}", type="convoy")
    bd("dep", "add", convoy, bug, "--type", "tracks", rig="t")
    root = create(f"fix build for {bug}", {
        "gc.var.convoy_id": convoy, "gc.kind": "workflow", "gc.formula_name": "build-basic", "gc.outcome": "pass",
        **{f"gc.build.{k}": v for k, v in values.items()}})
    drain(root, create(f"{bug}: work item"))
    if closed:
        close(root)
    return root


def drain(root, item):
    create("drain", {"gc.kind": "drain", "gc.root_bead_id": root,
                     "gc.drain_manifest.v1": json.dumps({"rows": [{"member_id": item}]})})


def investigations(*numbers, status="open"):
    """Investigations that cover any of these pull requests."""
    found = []
    for i in bd_json("list", "--label", "check-investigation", "--all", "--limit", "0"):
        m = i.get("metadata") or {}
        prs = {int(p.split("@")[0]) for p in (m.get("house.check.prs") or m.get("house.check.pr") or "0").split(",") if p}
        if prs & set(numbers) and i["status"] == status:
            found.append({"id": i["id"], "prs": prs, "sent": bool(m.get("house.check.dispatched_at")),
                          "outcome": m.get("house.check.outcome", "")})
    return found


def file_bug(investigation, title):
    body = f"{ROOT}/bug.md"
    with open(body, "w") as f:
        f.write(f"{title}.\n")
    return script("pr-readiness", "--file-bug", investigation, "--title", title, "--body-file", body)


def state():
    with open(STATE) as f:
        return json.load(f)


def save_state(prs):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump({"prs": {f"{REPO}#{n}": e for n, e in prs.items()}, "stopped": {}, "stuck": {}}, f)


def status(n):
    return state()["prs"].get(f"{REPO}#{n}", {}).get("status", "")


# ── running the orders ──────────────────────────────────────────────────

def mails():
    return [r["title"] for r in bd_json("sql", "SELECT title FROM wisps WHERE issue_type='message' ORDER BY created_at, id")]


def mail_body(subject):
    """The text of the latest mail with this subject."""
    rows = bd_json("sql", "SELECT title, description FROM wisps WHERE issue_type='message' ORDER BY created_at, id")
    return next((r["description"] for r in reversed(rows) if r["title"] == subject), "")


def gh_log():
    try:
        with open(WORLD + ".log") as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


class Step:
    """What one run of the orders did."""
    READS = ("pr list", "pr view", "pr checks", "repo view", "run list", "run view", "api ", "query ")

    def __init__(self, out, calls, mail):
        self.out, self.calls, self.mail = out, calls, mail
        self.changes = [c for c in calls if not c.startswith(self.READS)]

    def mailed(self, *parts):
        return any(all(str(p) in m for p in parts) for m in self.mail)

    def did(self, change):
        return any(c.startswith(change) for c in self.changes)


PR_ORDERS = ("pr-readiness", "notify-mayor-on-workflow-result")


def step(label, orders=PR_ORDERS):
    """Run the orders once, as the controller would, and check that none fails
    and that no script used gh in a way bin/gh refuses."""
    print(f"\n== {label}")
    mail, calls = len(mails()), len(gh_log())
    runs = [run("gc", "order", "run", o, "--var", "GC_WORKFLOW_NOTICE_TO=mayor") for o in orders]
    out = [l for r in runs for l in r.stdout.splitlines() if ("pr-readiness: " in l or "notify-mayor" in l) and "executed" not in l]
    # The city is never started, so gc finds no tmux sessions.
    err = [l for r in runs for l in r.stderr.splitlines() if l.strip() and "tmux" not in l and "orphaned runtimes" not in l]
    s = Step(out, gh_log()[calls:], mails()[mail:])
    for kind, lines in (("out", s.out), ("err", err), ("gh", s.changes), ("mail", s.mail)):
        for l in lines:
            print(f"   {kind}: {l}")
    check(f"{label}: the orders ran cleanly", not any(r.returncode for r in runs) and not err, "; ".join(err)[-600:] or "exit code")
    refused = [c for c in s.calls if c.startswith("REFUSED")]
    if refused:
        check(f"{label}: gh knows every command", False, "; ".join(refused))
    return s


def quiet(s, label):
    check(label, not s.changes and not s.mail, f"changes {s.changes}, mail {s.mail}")


# ── reset ───────────────────────────────────────────────────────────────

for name in ("pr-readiness-state.json", "notify-mayor-on-workflow-result-state.json", "notify-mayor-on-main-failure-state.json"):
    try:
        os.remove(os.path.join(os.path.dirname(STATE), name))
    except FileNotFoundError:
        pass
for i in bd_json("list", "--label", "check-investigation", "--all", "--limit", "0"):
    if (i.get("metadata") or {}).get("house.check.outcome") != "merged":
        bd("update", i["id"], "--set-metadata", "house.check.outcome=merged")
    if i["status"] != "closed":
        close(i["id"], rig=None)
for name in ("auto-merge", "hold-new-work", "checks-paused"):
    setting(name, "off")

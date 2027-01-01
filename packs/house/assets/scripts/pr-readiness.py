#!/usr/bin/env python3
"""pr-readiness: mark a build's draft pull request ready once it is done.

Builds open their pull requests as drafts (the house `draft-prs` fragment
asks for that), so GitHub runs no checks on them while review fixes are still
being pushed. This order decides when each draft is ready, so that a pull
request on the happy path runs its checks once.

Each run looks at every rig whose `origin` is on GitHub and does three
things.

1. Turns an early pull request back into a draft. A pull request that belongs
   to a build still running, but is already marked ready, goes back to draft.
   The reason is recorded on the build's workflow root, and the build's
   active sessions get a nudge. If the same pull request is marked ready
   early a second time, it is left alone and handed to the steward instead.

2. Marks finished drafts ready. A draft whose build has finished, with an
   approved review, is marked ready when all of these hold. The review's
   result is gc.build.code_review_status; build-basic keeps it on its
   "Finalize ... review" steps, and build-from-review in
   gc.build.repair_status:
   - its head is the commit the code review approved: the one the build
     records (`gc.build.code_review_head`), or, for a build that records
     none, such as build-basic or build-from-review, one that its review
     files name. A build with neither skips this test;
   - it merges into the default branch without conflicts;
   - it does not conflict with, or share files with, another of our pull
     requests that is already ready.
   Drafts are taken oldest build first, so when two of our drafts conflict,
   the older one goes ready and the newer one waits for it to merge.

3. Hands everything unclear to the pr-steward agent, as a judgement case: a
   bead in the city store with the `pr-readiness` label. The `pr-steward`
   order wakes the steward while a case is open.

Once a finished build's pull request is ready, it also reads the pull
request's GitHub checks and records the result on the build's root, in
gc.build.pr_checks: "passed" when every check finished without failing, at
least one succeeded, and GitHub's required checks passed (where the
repository requires any; a skip is not a pass), or "failed: <names>" at
the first failure (with gc.build.pr_checks_head, the commit, and
gc.build.pr_checks_at). It records again only when a push changes the head or
the result changes. The notify order mails each new result once.

City settings (see city-settings.py) change what it does:
  auto-merge on     a finished build's ready pull request is merged once a
                    required check has passed (a skip is not a pass), no
                    check has failed and its review approved it. Where the
                    default branch has a merge queue, the pull request must
                    have no conflicts (GitHub reports every such pull
                    request BLOCKED), and the order adds it to the queue,
                    once per head (gc.build.pr_queued_at); GitHub merges it
                    when the queue's checks pass. Otherwise GitHub's merge
                    state must be CLEAN, and the order squash-merges it.
                    Either way only the head that was checked is merged, and gc.build.pr_auto_merged_at is
                    recorded when it merges. A refused merge or queue entry
                    is retried, up to 3 times per head and run of its checks
  checks-paused on  no pull request is marked ready, re-run or merged. The
                    order turns it on when a check failed because GitHub
                    Actions is out of minutes, cancels the repository's
                    queued and running workflow runs, and mails the mayor.
                    When a person turns it off, the checks it stopped and
                    the runs it cancelled are re-run. A billing failure that
                    finished before that is left over from the same outage:
                    the order re-runs it rather than pausing again.
  hold-new-work     not read here. Investigations run during a hold; only
                    the fix build waits, because the mayor launches no new
                    builds.

When a check fails for any other reason, the order opens an investigation
(a city bead labelled check-investigation), turns the pull request back into
a draft, and sends the investigation to the check-investigator agent with no
formula. The investigator files a bug in the rig (`--file-bug`), or reports
a billing stop (`--billing`). For a filed bug, the order checks out the pull
request's branch in worktrees/<bug>, so a build of the bug works on the
pull request, and mails the mayor to launch it. If the fix build opens a new
pull request instead, the order closes the old one with a link.

When several of our pull requests fail the same check in the same
repository (the same failed check names, on pull requests or in the merge
queue), they share one investigation: the failure is likely in what they
have in common, such as the default branch. A later failure joins the
investigation while it is open, or while the bug it filed is not yet fixed
and it saw a failure in the last 24 hours.
Once two pull requests share an investigation, the order holds that
repository's merge queue: it takes the pull requests it added out of the
queue and adds none, except the fix's own pull request, so the queue stops
re-running a check that fails anyway. A shared fix goes on the default
branch, not on one pull request's branch. When the fix's pull request
merges (or the bug is closed and has no build), the order releases the
hold, and marks the shared pull requests ready again so their checks run.

GitHub can go on testing a pull request with the default branch as it was
before a fix. So the order has GitHub rebase a released pull request before
marking it ready, unless GitHub would test it with the current default
branch and no failed check is listed on its head. It hands one GitHub cannot
rebase to the steward.

A merge queue runs its checks on a temporary commit (branch
gh-readonly-queue/<base>/pr-<n>-<sha>), not on the pull request's head. The
order follows each pull request it added to the queue, or found in it. When
GitHub removes one for a failed or timed-out check, the order handles that
like any failed check: a billing stop pauses checks, and anything else gets
an investigation of the queue's run. When GitHub removes one for any other
reason (a conflict, or a person took it out), the order mails the mayor. It
never adds a head back to the queue after GitHub removed it: a new push
starts over.

For each finished build it records the outcome on the build's workflow root,
in `gc.build.pr_readiness` (with `gc.build.pr_readiness_pr`, the pull
request, and `gc.build.pr_readiness_at`). The notify-mayor-on-workflow-result
order waits for that outcome before it tells the mayor an approved build has
finished, so the notice says what happened to the pull request. Outcomes:
  ready                         marked ready (or already ready)
  waiting: ...                  held behind another pull request; marked
                                ready by a later run
  with the pr-steward: ...      a case is open
  held by the pr-steward: ...   the steward decided to keep it a draft
  sent to the mayor: ...        the steward escalated it
  left a draft: ...             the order will not mark it ready
  merged                        the pull request merged (also
                                gc.build.pr_merged_at)
  closed without merging        the pull request was closed
The notify order mails the mayor when a build's outcome becomes ready (after
an earlier notice), merged or closed without merging.

"Ours" means a pull request linked to one of this city's builds: its number
appears in the build's metadata, on its publish step or in its publish
artifact, or its branch is checked out in one of the build's item worktrees.
A second build can work in an earlier build's worktree. While it runs, the
pull request belongs to it, found by the worktree its items record (work_dir).
Every other pull request is foreign. Foreign pull requests are never changed.
They never block ours either: whoever merges first wins, and the other side
rebases. The one exception is a foreign pull request that is about to merge
(auto-merge is on): a draft that conflicts or shares files with it waits up to
PR_READINESS_FOREIGN_HOLD_MIN minutes.

Modes:
  (none)                       the order: evaluate every rig and act
  --needs-judgement            exit 0 when an open case awaits the steward
                               (the pr-steward order's condition check)
  --cases                      list open cases as JSON and count an attempt
                               on each (the steward runs this first)
  --case <bead>                print the evidence for one case
  --decide <bead> <decision>   settle a case: ready, hold or escalate,
                               with --reason (and --needs-person)
  --status                     the city settings, then what the last run
                               decided per PR
  --investigation <bead>       print the evidence for a failed-check
                               investigation
  --file-bug <bead> --title T --body-file F
                               file the investigation's bug in the rig and
                               close the investigation
  --use-bug <bead> --bug B     the rig already has bug B for this failure:
                               link it and close the investigation
  --billing <bead> --reason R  the failure is GitHub billing: pause checks,
                               cancel runs, close the investigation

Environment (all optional):
  PR_READINESS_DRY_RUN=1          print actions instead of taking them; the
                                  state file is left untouched
  PR_READINESS_LOOKBACK_DAYS      finished builds to consider (default 14)
  PR_READINESS_FOREIGN_HOLD_MIN   hold behind an auto-merging foreign pull
                                  request at most this long (default 30)
  PR_READINESS_NOTICE_TO          the mayor's mail address; default: the
                                  session whose template ends in "mayor"
  PR_READINESS_INVESTIGATOR       agent that investigates failed checks
                                  (default house.check-investigator)

State: $GC_PACK_STATE_DIR/pr-readiness-state.json.
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time

LABEL = "pr-readiness"
META = "house.pr_readiness."
MAX_ATTEMPTS = 2
NORMAL_REVIEW = {"", "draft", "ready", "pending", "running", "in_progress"}

DRY = os.environ.get("PR_READINESS_DRY_RUN", "0") == "1"
LOOKBACK_DAYS = int(os.environ.get("PR_READINESS_LOOKBACK_DAYS", "14") or 14)
FOREIGN_HOLD_SECS = 60 * int(os.environ.get("PR_READINESS_FOREIGN_HOLD_MIN", "30") or 30)

CITY = os.environ.get("GC_CITY") or os.environ.get("GC_CITY_PATH") or os.getcwd()
STATE_DIR = os.environ.get("GC_PACK_STATE_DIR") or os.path.join(
    os.environ.get("GC_CITY_RUNTIME_DIR") or os.path.join(CITY, ".gc", "runtime"), "packs", "house")
STATE_FILE = os.path.join(STATE_DIR, "pr-readiness-state.json")

INV_LABEL = "check-investigation"
INV = "house.check."
FIX_LABEL = "check-fix"
INVESTIGATOR = os.environ.get("PR_READINESS_INVESTIGATOR") or "house.check-investigator"
SETTINGS_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "city-settings.py")
# GitHub marks a job it would not start for billing with an annotation like
# "The job was not started because recent account payments have failed or
# your spending limit needs to be increased."
BILLING_RE = re.compile(r"spending limit|account payments have failed|billing (&|and) plans", re.I)
SETTINGS = {"auto-merge": False, "hold-new-work": True, "checks-paused": True}
# When a person last turned checks-paused off (ISO 8601), or "".
UNPAUSED_AT = ""
RERUN_GRACE_SECS = 600
REBASE_WAIT_SECS = 900
# A failure joins an investigation whose bug is not fixed yet only if that
# investigation saw a failure this recently; an older one is likely another
# cause with the same check names.
JOIN_SECS = 24 * 3600
MERGE_ATTEMPTS = 3
NOT_REVIEWED = "none of its commits"

NOW = int(time.time())
FAILED = False


def log(msg):
    print(f"pr-readiness: {msg}", flush=True)


def warn(msg):
    global FAILED
    FAILED = True
    print(f"pr-readiness: {msg}", file=sys.stderr, flush=True)


# ── process helpers ─────────────────────────────────────────────────────

def run(args, cwd=None, timeout=180):
    """Run a command. Returns (returncode, stdout, stderr); never raises."""
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", str(e)


def act(desc, args, cwd=None):
    """Run a command that changes something. In dry-run mode only print it."""
    if DRY:
        log(f"WOULD {desc}: {' '.join(args)}")
        return True, ""
    rc, out, err = run(args, cwd=cwd)
    if rc != 0:
        warn(f"{desc} failed (exit {rc}): {err.strip() or out.strip()}")
        return False, out
    return True, out


def parse_json(text, default):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return default


def as_list(v):
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        for k in ("issues", "items", "beads", "sessions", "rigs"):
            if isinstance(v.get(k), list):
                return v[k]
        return [v]
    return []


def bd(rig, *args):
    """gc bd scoped to a rig store, or the city store when rig is empty."""
    return ["gc", "bd", "--rig", rig, *args] if rig else ["gc", "bd", *args]


class StoreError(Exception):
    """A bead list failed. Acting on an empty list instead could, for
    example, mistake a running build for a finished one."""


def bd_list(rig, *args):
    """gc bd list <args> --json. Raises StoreError if the list fails."""
    cmd = bd(rig, "list", *args, "--json")
    rc, out, err = run(cmd, cwd=CITY)
    data = parse_json(out, None) if rc == 0 else None
    if data is None:
        detail = (err or out).strip().replace("\n", " ")[-300:]
        raise StoreError(f"{' '.join(cmd)} failed (exit {rc}): {detail}")
    return as_list(data)


def bd_show(rig, bead_id):
    rc, out, _ = run(bd(rig, "show", bead_id, "--json"), cwd=CITY)
    items = as_list(parse_json(out, [])) if rc == 0 else []
    return items[0] if items else None


def meta(bead):
    return (bead or {}).get("metadata") or {}


def gh_json(args):
    rc, out, err = run(["gh", *args])
    if rc != 0:
        return None, err.strip()
    return parse_json(out, None), ""


def git(repo_dir, *args, timeout=180):
    return run(["git", "-C", repo_dir, *args], timeout=timeout)


# ── state ───────────────────────────────────────────────────────────────

def load_state():
    try:
        with open(STATE_FILE) as f:
            s = json.load(f)
        if isinstance(s, dict):
            s.setdefault("repos", {})
            s.setdefault("prs", {})
            s.setdefault("stuck", {})
            s.setdefault("stopped", {})
            return s
    except (OSError, ValueError):
        pass
    return {"repos": {}, "prs": {}, "stuck": {}, "stopped": {}}


def save_state(state):
    if DRY:
        return
    os.makedirs(STATE_DIR, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=STATE_DIR, prefix="pr-readiness-state.")
    with os.fdopen(fd, "w") as f:
        json.dump(state, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, STATE_FILE)


# ── rigs, repositories and pull requests ────────────────────────────────

GITHUB_RE = re.compile(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")


def rigs():
    rc, out, _ = run(["gc", "rig", "list", "--json"], cwd=CITY)
    data = parse_json(out, {}) if rc == 0 else {}
    result = []
    for r in as_list(data.get("rigs") if isinstance(data, dict) else data):
        if r.get("hq") or not r.get("path"):
            continue
        result.append((r.get("name", ""), r["path"]))
    return result


def github_repo(path):
    # The configured URL, before any insteadOf rewriting.
    rc, out, _ = git(path, "config", "--get", "remote.origin.url")
    m = GITHUB_RE.search(out.strip()) if rc == 0 else None
    return f"{m.group(1)}/{m.group(2)}" if m else None


def default_branch(state, repo):
    cached = state["repos"].get(repo) or {}
    if cached.get("default_branch") and NOW - cached.get("checked", 0) < 86400:
        return cached["default_branch"]
    data, _ = gh_json(["repo", "view", repo, "--json", "defaultBranchRef"])
    name = ((data or {}).get("defaultBranchRef") or {}).get("name") or cached.get("default_branch")
    if name:
        state["repos"][repo] = {"default_branch": name, "checked": NOW}
    return name


def open_prs(repo, base):
    data, err = gh_json(["pr", "list", "-R", repo, "--state", "open", "--base", base, "--limit", "200",
                         "--json", "number,isDraft,headRefName,headRefOid,url,autoMergeRequest,"
                                   "isCrossRepository,title,statusCheckRollup,mergeable,mergeStateStatus"])
    if data is None:
        warn(f"{repo}: cannot list pull requests: {err}")
        return None
    return {p["number"]: p for p in data}


def pr_key(repo, number):
    return f"{repo}#{number}"


# ── builds ──────────────────────────────────────────────────────────────

def pr_numbers_in(text, repo):
    owner, name = repo.split("/", 1)
    pat = re.compile(r"github\.com/" + re.escape(owner) + "/" + re.escape(name) + r"/pull/(\d+)", re.I)
    return [int(n) for n in pat.findall(text or "")]


PR_KEY_RE = re.compile(r"(^|[._])(pr|pr_url|work_pr|publish_pr_url)$")
PR_ADDRESS_RE = re.compile(r"https://github\.com/[^/\s]+/[^/\s]+/pull/\d+/?")


def builds(rig, rig_path, repo):
    """Top-level workflow roots of this rig, open or recently closed."""
    since = (datetime.datetime.now(datetime.timezone.utc)
             - datetime.timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    roots = {}
    for b in bd_list(rig, "--metadata-field", "gc.kind=workflow",
                     "--status", "open,in_progress,blocked", "--limit", "0"):
        roots[b["id"]] = b
    for b in bd_list(rig, "--all", "--metadata-field", "gc.kind=workflow",
                     "--closed-after", since, "--limit", "0"):
        roots.setdefault(b["id"], b)
    roots = {i: b for i, b in roots.items() if not meta(b).get("gc.source_anchor_id")}

    for b in roots.values():
        m = meta(b)
        nums = []
        # Only keys that name the build's own pull request; free text can
        # mention other pull requests.
        for k, v in m.items():
            if isinstance(v, str) and PR_KEY_RE.search(k):
                nums += pr_numbers_in(v, repo)
        art = m.get("gc.build.publish_artifact_path") or ""
        if art:
            art = art if os.path.isabs(art) else os.path.join(rig_path, art)
            try:
                with open(art, errors="replace") as f:
                    found = pr_numbers_in(f.read(), repo)
                if found:
                    nums.append(found[-1])
            except OSError:
                pass
        b["_prs"] = set(nums)
        b["_members"] = set()
        b["_item_roots"] = set()
        b["_worktrees"] = set()

    # The publish step names the pull request it opened or pushed to. A
    # build-basic run often records the address there and not on its root.
    # No prompt names the key for the address, so agents pick one: any key
    # that names the build's pull request on a root counts here too, when its
    # value is only an address. The notify order reads the step the same way.
    # The outcome's text varies between runs, so only its key is matched.
    for s in bd_list(rig, "--all", "--has-metadata-key", "gc.publish_outcome", "--limit", "0"):
        root = roots.get(meta(s).get("gc.root_bead_id", ""))
        if root:
            for k, v in meta(s).items():
                if isinstance(v, str) and PR_KEY_RE.search(k) and PR_ADDRESS_RE.fullmatch(v.strip()):
                    root["_prs"].update(pr_numbers_in(v, repo))

    # Item worktrees: each drain row names a member (source anchor) and the
    # item workflow that ran in its worktree.
    for d in bd_list(rig, "--all", "--metadata-field", "gc.kind=drain", "--limit", "0"):
        root = roots.get(meta(d).get("gc.root_bead_id", ""))
        if not root:
            continue
        manifest = parse_json(meta(d).get("gc.drain_manifest.v1", ""), {}) or {}
        for row in manifest.get("rows", []):
            if row.get("member_id"):
                root["_members"].add(row["member_id"])
            if row.get("item_root_id"):
                root["_item_roots"].add(row["item_root_id"])

    # The worktrees a running build's items work in. A build of an open pull
    # request can reuse an earlier build's worktree, which has the earlier
    # item's name, and it names the pull request only when it publishes.
    running = {i: r for r in roots.values() if r.get("status") != "closed" for i in r["_members"]}
    if running:
        for item in bd_list(rig, "--all", "--id", ",".join(sorted(running)), "--limit", "0"):
            if meta(item).get("work_dir"):
                running[item["id"]]["_worktrees"].add(os.path.basename(meta(item)["work_dir"].rstrip("/")))
    return roots


# (rig, bug) pairs with a build that has not merged, as evaluate_rig found
# them this run.
FIX_BUILT = set()


def fix_builds(rig, roots, bug):
    """The builds of a bug: those whose input convoy tracks it. A build works
    on beads it creates from the bug, so its drain rows usually name those,
    not the bug; a build that ran the bug itself matches by its rows. None
    when it cannot be read (say, the bug was deleted)."""
    cmd = bd(rig, "dep", "list", bug, "--direction=up", "--json")
    rc, out, err = run(cmd, cwd=CITY)
    data = parse_json(out, None) if rc == 0 else None
    if data is None:
        log(f"{bug}: cannot read what tracks it; treating it as not fixed: {(err or out).strip()[-300:]}")
        return None
    convoys = {d.get("id") for d in as_list(data)
               if d.get("dependency_type") == "tracks" and d.get("issue_type") == "convoy"}
    found = [r for r in roots.values()
             if {meta(r).get("gc.var.convoy_id"), meta(r).get("gc.input_convoy_id")} & convoys
             or bug in r["_members"] or bug in r["_item_roots"]]
    if any(not meta(r).get("gc.build.pr_merged_at") for r in found):
        FIX_BUILT.add((rig, bug))
    return found


def worktree_branches(rig_path):
    """branch name -> worktree directory name (the source anchor id)."""
    rc, out, _ = git(rig_path, "worktree", "list", "--porcelain")
    result, path = {}, None
    for line in out.splitlines() if rc == 0 else []:
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.startswith("branch refs/heads/") and path:
            result[line[len("branch refs/heads/"):]] = os.path.basename(path.rstrip("/"))
    return result


def map_ours(prs, roots, branches):
    """pull request number -> the build root it belongs to."""
    owner = {}
    for num, pr in prs.items():
        if pr.get("isCrossRepository"):
            continue
        matches = [r for r in roots.values() if num in r["_prs"]]
        anchor = branches.get(pr.get("headRefName", ""))
        if anchor:
            # A build that already names its own pull request is not linked
            # to another one by branch: a check fix checks out the old pull
            # request's branch, then may open a new pull request.
            matches += [r for r in roots.values() if anchor in r["_members"] | r["_worktrees"] and r not in matches
                        and (not r["_prs"] or num in r["_prs"])]
        if not matches:
            continue
        # Prefer a running build, then the most recently closed one.
        matches.sort(key=lambda r: (r.get("status") != "closed", r.get("closed_at") or ""), reverse=True)
        owner[num] = matches[0]
    return owner


def code_review_status(root):
    """The build's code review status, "" when its root records none.

    build-from-review, and the build-from-* formulas that extend it, record
    the result of review and repair in gc.build.repair_status instead. Its
    other values say nothing final. The notify order reads it the same way."""
    m = meta(root)
    repair = m.get("gc.build.repair_status", "") or ""
    return m.get("gc.build.code_review_status") or {
        "not_needed": "approved", "approved": "approved",
        "repairable": "repairable", "blocked": "blocked", "exhausted": "exhausted"}.get(repair, "")


def review_verdict(rig, root):
    """approved, not-approved or unknown, read the way the notify order does."""
    m = meta(root)
    plan = m.get("gc.build.plan_review_status", "") or ""
    code = code_review_status(root)
    ok = {"approved", "reported"}
    if (plan and plan not in NORMAL_REVIEW | ok) or (code and code not in NORMAL_REVIEW | ok):
        return "not-approved"
    if code in ok:
        return "approved"
    # build-basic keeps its verdicts on "Finalize ... review" steps.
    outcomes = []
    for c in bd_list(rig, "--all", "--limit", "0", "--metadata-field", f"gc.root_bead_id={root['id']}"):
        t = c.get("title", "")
        if re.match(r"^Finalize .*review", t, re.I) and not re.match(r"^Finalize scope for", t, re.I) \
                and meta(c).get("gc.max_attempts") is not None:
            outcomes.append(meta(c).get("gc.outcome") or c.get("status"))
    if outcomes and all(o == "pass" for o in outcomes):
        return "approved"
    if any(o == "fail" for o in outcomes):
        return "not-approved"
    return "unknown"


def reviewed_commit(rig_path, root, main, head, before_rebase=""):
    """The commit the build's review approved, or "" when it cannot be told.
    before_rebase: the head before the order had GitHub rebase it.

    A build that records none (build-basic, build-from-review) names it in its
    review files, next to other commits. So the newest commit of the pull
    request that they name is the reviewed one. When they name commits but
    none of this pull request's, the answer is "none of its commits"."""
    recorded = meta(root).get("gc.build.code_review_head", "")
    if recorded:
        return recorded
    text = ""
    for key in ("gc.build.code_review_context_path", "gc.build.review_report_path"):
        path = meta(root).get(key) or ""
        try:
            with open(os.path.join(rig_path, path), errors="replace") as f:
                text += f.read() + "\n"
        except OSError:
            pass
    named = tuple(set(re.findall(r"\b[0-9a-f]{7,40}\b", text)))
    if not named:
        return ""
    rc, out, _ = git(rig_path, "rev-list", "--topo-order", f"{main}..{head}")
    commits = [before_rebase or head, *(out.split() if rc == 0 else [])]
    return next((c for c in commits if c.startswith(named)), NOT_REVIEWED)


def active_sessions(rig, root):
    sessions = set()
    for parent in [root["id"], *sorted(root.get("_item_roots", ()))]:
        for c in bd_list(rig, "--status", "in_progress", "--limit", "0",
                         "--metadata-field", f"gc.root_bead_id={parent}"):
            sid = c.get("assignee") or meta(c).get("gc.session_name")
            if sid:
                sessions.add(sid)
    return sorted(sessions)


# ── git checks ──────────────────────────────────────────────────────────

def have_commit(rig_path, sha):
    return git(rig_path, "cat-file", "-e", f"{sha}^{{commit}}")[0] == 0


def ensure_commit(rig_path, sha, refspec):
    """Fetch a commit's objects without creating or moving any ref."""
    if have_commit(rig_path, sha):
        return True
    git(rig_path, "fetch", "--quiet", "--no-write-fetch-head", "origin", refspec)
    return have_commit(rig_path, sha)


def remote_head(rig_path, branch):
    rc, out, _ = git(rig_path, "ls-remote", "origin", f"refs/heads/{branch}")
    return out.split()[0] if rc == 0 and out.strip() else None


def merge_conflicts(rig_path, a, b):
    """Files that conflict when merging a and b, [] if clean, None on error."""
    rc, out, _ = git(rig_path, "merge-tree", "--write-tree", "--name-only", "--no-messages", a, b)
    if rc == 0:
        return []
    if rc == 1:
        return [l for l in out.splitlines()[1:] if l.strip()]
    return None


_changed_cache = {}


def changed_files(rig_path, base, head):
    key = (rig_path, base, head)
    if key not in _changed_cache:
        rc, out, _ = git(rig_path, "diff", "--name-only", f"{base}...{head}")
        _changed_cache[key] = set(out.split("\n")) - {""} if rc == 0 else set()
    return _changed_cache[key]


# ── city-store cases ────────────────────────────────────────────────────

def open_cases():
    return bd_list("", "--label", LABEL, "--status", "open,in_progress", "--limit", "0")


def case_attempts(bead):
    try:
        return int(meta(bead).get(META + "attempts", "0") or 0)
    except ValueError:
        return 0


def fingerprint(kinds, head, involved, main_conflict):
    raw = json.dumps([sorted(kinds), head, sorted(involved), bool(main_conflict)])
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def mayor_address():
    to = os.environ.get("PR_READINESS_NOTICE_TO")
    if to:
        return to
    rc, out, _ = run(["gc", "session", "list", "--json"], cwd=CITY)
    for s in as_list(parse_json(out, [])) if rc == 0 else []:
        if re.search(r"(^|\.)mayor$", s.get("template") or ""):
            return s.get("alias") or s.get("name") or s.get("template")
    return "mayor"


def mail_mayor(subject, body, dedup):
    return act("mail the mayor", ["gc", "mail", "send", mayor_address(), "--notify", "--dedup", dedup,
                                  "-s", subject, "-m", body], cwd=CITY)[0]


def close_case(bead_id, decision, reason):
    act(f"record decision on {bead_id}", ["gc", "bd", "update", bead_id,
                                          "--set-metadata", f"{META}decision={decision}",
                                          "--set-metadata", f"{META}decided_at={iso(NOW)}"], cwd=CITY)
    return act(f"close case {bead_id}", ["gc", "bd", "close", bead_id, "-r", reason], cwd=CITY)[0]


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the order ───────────────────────────────────────────────────────────

FAILED_CONCLUSIONS = {"FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE",
                      "STALE", "ERROR"}
PASSED_CONCLUSIONS = {"SUCCESS", "NEUTRAL", "SKIPPED"}


def checks_result(pr):
    """passed, failed: <names>, or None while checks run or when there are
    none. One failed check is enough to report; a pass needs every check."""
    failed, pending, total, succeeded = [], False, 0, False
    for c in pr.get("statusCheckRollup") or []:
        total += 1
        if c.get("__typename") == "StatusContext":
            name, state = c.get("context") or "status", (c.get("state") or "").upper()
            if state in ("FAILURE", "ERROR"):
                failed.append(name)
            elif state != "SUCCESS":
                pending = True
            else:
                succeeded = True
            continue
        name = c.get("name") or c.get("workflowName") or "check"
        if (c.get("status") or "").upper() != "COMPLETED":
            pending = True
        elif (c.get("conclusion") or "").upper() in FAILED_CONCLUSIONS:
            failed.append(name)
        elif (c.get("conclusion") or "").upper() not in PASSED_CONCLUSIONS:
            pending = True
        elif (c.get("conclusion") or "").upper() == "SUCCESS":
            succeeded = True
    if failed:
        return "failed: " + ", ".join(sorted(set(failed)))
    # Skipped and neutral checks alone are not a pass: right after a draft
    # is marked ready, the rollup can still hold only the checks skipped on
    # the draft, before the new runs create their jobs.
    if total and not pending and succeeded:
        return "passed"
    return None


def record_checks(rig, root, pr, result=None):
    """Record a ready pull request's check result on its build's root, once
    per head commit and result, for the notify order to mail. The notify
    order mails "passed" and "failed: ..." results; "stopped: ..." ones it
    leaves to this order."""
    result = result or checks_result(pr)
    if result is None:
        return
    m = meta(root)
    head = pr.get("headRefOid") or ""
    if m.get("gc.build.pr_checks") == result and m.get("gc.build.pr_checks_head") == head:
        return
    act(f"record checks on {root['id']}",
        bd(rig, "update", root["id"], "--set-metadata", f"gc.build.pr_checks={result}",
           "--set-metadata", f"gc.build.pr_checks_head={head}",
           "--set-metadata", f"gc.build.pr_checks_at={iso(NOW)}"), cwd=CITY)
    root.setdefault("metadata", {}).update({"gc.build.pr_checks": result, "gc.build.pr_checks_head": head})
    log(f"{pr['url']}: checks {result}")


def failed_check_runs(pr):
    """The completed, failed CheckRuns of a pull request's rollup."""
    return [c for c in pr.get("statusCheckRollup") or []
            if c.get("__typename") != "StatusContext"
            and (c.get("status") or "").upper() == "COMPLETED"
            and (c.get("conclusion") or "").upper() in FAILED_CONCLUSIONS]


def billing_in_jobs(repo, job_ids):
    """True when GitHub's annotations on one of these jobs (up to five) say
    it was not run for billing."""
    for job in job_ids[:5]:
        notes, _ = gh_json(["api", f"repos/{repo}/check-runs/{job}/annotations"])
        if any(BILLING_RE.search((n or {}).get("message") or "") for n in notes or []):
            return True
    return False


def job_id(c):
    m = re.search(r"/job/(\d+)", c.get("detailsUrl") or "")
    return m.group(1) if m else None


def run_id(c):
    m = re.search(r"/actions/runs/(\d+)", c.get("detailsUrl") or "")
    return m.group(1) if m else None


def stale_failures(pr):
    """Failed check runs that finished before a person last turned
    checks-paused off. A billing failure among them is left over from the
    outage that the pause covered, not a new one."""
    if not UNPAUSED_AT:
        return []
    # A check with no completion time (GitHub writes 0001-01-01 for none)
    # is never counted as old.
    return [c for c in failed_check_runs(pr)
            if (c.get("completedAt") or "") > "1970" and c["completedAt"] < UNPAUSED_AT]


def billing_stop(repo, pr, e):
    """True when a failed check failed because GitHub would not run it for
    billing. Reads the annotations of up to five failed jobs, once per head
    and set of failures. Failures from before the last unpause do not
    count."""
    stale = stale_failures(pr)
    runs = [c for c in failed_check_runs(pr) if c not in stale]
    sig = [pr.get("headRefOid"), sorted(c.get("name") or "" for c in runs)]
    cached = e.get("billing_checked") or {}
    if cached.get("sig") == sig:
        return cached.get("stop", False)
    jobs = [j for j in (job_id(c) for c in runs) if j]
    stop = billing_in_jobs(repo, jobs)
    e["billing_checked"] = {"sig": sig, "stop": stop}
    return stop


# ── merge queues ────────────────────────────────────────────────────────

QUEUE_QUERY = """query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      id state headRefOid isMergeQueueEnabled isInMergeQueue
      mergeQueueEntry { state position }
      timelineItems(last: 10, itemTypes: [ADDED_TO_MERGE_QUEUE_EVENT, REMOVED_FROM_MERGE_QUEUE_EVENT]) {
        nodes { __typename ... on AddedToMergeQueueEvent { createdAt }
                ... on RemovedFromMergeQueueEvent { createdAt reason } }
      }
    }
  }
}"""

ENQUEUE = """mutation($id: ID!, $head: GitObjectID!) {
  enqueuePullRequest(input: {pullRequestId: $id, expectedHeadOid: $head}) {
    mergeQueueEntry { state position }
  }
}"""

DEQUEUE = """mutation($id: ID!) {
  dequeuePullRequest(input: {id: $id}) { mergeQueueEntry { state } }
}"""

REBASE = """mutation($id: ID!, $head: GitObjectID!) {
  updatePullRequestBranch(input: {pullRequestId: $id, expectedHeadOid: $head, updateMethod: REBASE}) {
    pullRequest { headRefOid }
  }
}"""

# GitHub's removal reasons are free text; these words mean a check failed
# or ran out of time.
QUEUE_CHECK_RE = re.compile(r"check|time[ds]?[ _-]?out", re.I)
QUEUE_FAILED = {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale", "error"}
QUEUE_MISSING_RUNS = 3


def queue_info(repo, num):
    """A pull request's merge-queue facts, from GitHub's GraphQL API (gh 2.45
    has no queue fields in `gh pr view`). None when it cannot be read."""
    owner, name = repo.split("/", 1)
    data, err = gh_json(["api", "graphql", "-f", f"query={QUEUE_QUERY}", "-f", f"owner={owner}",
                         "-f", f"name={name}", "-F", f"number={num}"])
    p = (((data or {}).get("data") or {}).get("repository") or {}).get("pullRequest")
    if not p:
        warn(f"{pr_key(repo, num)}: cannot read its merge queue state: {err}")
        return None
    entry = p.get("mergeQueueEntry") or {}
    return {"id": p.get("id"), "state": p.get("state"), "head": p.get("headRefOid"),
            "enabled": bool(p.get("isMergeQueueEnabled")), "in_queue": bool(p.get("isInMergeQueue")),
            "entry_state": entry.get("state") or "", "position": entry.get("position"),
            "events": [n for n in ((p.get("timelineItems") or {}).get("nodes") or []) if n]}


def queue_runs(repo, base, num, since):
    """The merge queue's workflow runs for pull request num since a time
    (ISO 8601), newest first."""
    data, err = gh_json(["run", "list", "-R", repo, "--event", "merge_group", "--limit", "100", "--json",
                         "databaseId,headBranch,status,conclusion,createdAt,url,workflowName"])
    if data is None:
        warn(f"{pr_key(repo, num)}: cannot list the merge queue's runs: {err}")
        return None
    prefix = f"gh-readonly-queue/{base}/pr-{num}-"
    runs = [r for r in data if (r.get("headBranch") or "").startswith(prefix) and (r.get("createdAt") or "") >= since]
    return sorted(runs, key=lambda r: r.get("createdAt") or "", reverse=True)


def failed_jobs(repo, run_id):
    """The failed jobs of a workflow run: [(job id, name, conclusion)]."""
    data, _ = gh_json(["api", f"repos/{repo}/actions/runs/{run_id}/jobs"])
    return [(str(j.get("id")), j.get("name") or "job", j.get("conclusion") or "")
            for j in (data or {}).get("jobs") or [] if (j.get("conclusion") or "").lower() in QUEUE_FAILED]


def run_ids(pr, failed_only=True):
    ids = set()
    for c in failed_check_runs(pr) if failed_only else pr.get("statusCheckRollup") or []:
        m = re.search(r"/actions/runs/(\d+)", c.get("detailsUrl") or "")
        if m:
            ids.add(m.group(1))
    return sorted(ids)


def load_settings():
    """Read the city settings. If they cannot be read, act as if new work is
    held and checks are paused, and never merge."""
    global SETTINGS
    rc, out, err = run([sys.executable, SETTINGS_SCRIPT, "show", "--json"], cwd=CITY, timeout=60)
    data = parse_json(out, None) if rc == 0 else None
    if not isinstance(data, dict):
        warn(f"cannot read the city settings; acting as if checks are paused and new work is held: "
             f"{(err or out).strip()[-200:]}")
        return
    SETTINGS = {k: (data.get(k) or {}).get("value") == "on" for k in SETTINGS}
    global UNPAUSED_AT
    cp = data.get("checks-paused") or {}
    UNPAUSED_AT = (cp.get("at") or "") if cp.get("value") == "off" else ""


def set_setting(name, value, reason):
    ok, _ = act(f"turn {name} {value}", [sys.executable, SETTINGS_SCRIPT, "set", name, value,
                                         "--reason", reason, "--by", "pr-readiness order"], cwd=CITY)
    if ok:
        SETTINGS[name] = value == "on"
    return ok


def cancel_runs(repo):
    """Cancel every queued or running workflow run in the repository: they
    cannot run while Actions is out of minutes."""
    ids = set()
    for st in ("queued", "in_progress", "waiting", "pending", "requested"):
        data, _ = gh_json(["run", "list", "-R", repo, "--status", st, "--limit", "100", "--json", "databaseId"])
        ids.update(str(r["databaseId"]) for r in data or [] if r.get("databaseId"))
    cancelled = []
    for rid in sorted(ids):
        if act(f"cancel run {rid} in {repo}", ["gh", "run", "cancel", rid, "-R", repo])[0]:
            cancelled.append(rid)
    return cancelled


def pause_checks(state, repo, where):
    """GitHub Actions is out of minutes: pause checks city-wide, once, and
    cancel the repository's runs, once per repository per pause."""
    pause = state.setdefault("pause", {"since": NOW, "cancelled": []})
    if not SETTINGS["checks-paused"]:
        reason = f"GitHub Actions is out of minutes (a check on {where} was not run for billing)"
        if set_setting("checks-paused", "on", reason):
            mail_mayor("Checks paused: GitHub Actions is out of minutes",
                       f"A check on {where} failed because GitHub would not run it for billing: the account "
                       f"is out of Actions minutes or over its spending limit.\n\n"
                       f"The pr-readiness order turned on the checks-paused setting and cancelled the queued "
                       f"and running workflow runs in {repo}. While it is on, the order marks no pull "
                       f"request ready, re-runs nothing and merges nothing.\n\n"
                       f"Only a person can turn it off, once Actions has minutes again:\n"
                       f"  {SETTINGS_SCRIPT} set checks-paused off --reason \"<why>\"\n"
                       f"The order then re-runs the checks it stopped.\n\nTell the user.",
                       f"checks-paused:{pause['since']}")
    if repo not in pause["cancelled"]:
        runs = cancel_runs(repo)
        pause["cancelled"].append(repo)
        pause.setdefault("cancelled_runs", {})[repo] = runs
        log(f"{repo}: checks paused; cancelled {len(runs)} run(s)")


def rerun_cancelled(state):
    """The pause has ended: re-run every workflow run the pause cancelled.
    A merge queue's runs are left alone; the order adds those pull requests
    to the queue again."""
    pause = state.get("pause") or {}
    # The pull requests' stopped runs are re-run on their own (after_ready).
    stopped = {str(r) for s in state.get("stopped", {}).values() for r in s.get("runs") or []}
    for repo, runs in (pause.get("cancelled_runs") or {}).items():
        for rid in runs:
            if rid in stopped:
                continue
            data, _ = gh_json(["run", "view", rid, "-R", repo, "--json", "event,status,conclusion"])
            if not data or data.get("event") == "merge_group" or (data.get("status") or "").lower() != "completed" \
                    or (data.get("conclusion") or "").lower() != "cancelled":
                continue  # gone, the queue's, already re-run, or finished on its own
            act(f"re-run run {rid} in {repo}, cancelled by the pause", ["gh", "run", "rerun", rid, "-R", repo])


def run_of(url):
    m = re.search(r"/actions/runs/(\d+)", url or "")
    return int(m.group(1)) if m else 0


def required_checks(repo, pr, seen_runs=None):
    """GitHub's verdict on a pull request's required checks: "none" when the
    repository requires none, "pass" when none failed, none is pending and
    at least one passed (a skip is not a pass), "fail" when one failed or
    was cancelled, else "wait". Marking a pull request ready again starts a
    new run on the same head, and until that run creates a required job,
    GitHub still lists the job's earlier result: that is "wait" too. The
    runs the verdict came from are added to seen_runs."""
    rc, out, err = run(["gh", "pr", "checks", str(pr["number"]), "-R", repo, "--required"])
    text = out + err
    if "no required checks" in text or "no checks reported" in text:
        return "none"
    states = [l.split("\t")[1].strip().lower() for l in out.splitlines() if l.count("\t") >= 1]
    if not states:
        return "wait"
    if any(st in ("fail", "cancel") for st in states):
        return "fail"
    # A required check skipped on the draft can still be listed before its
    # run after "ready" starts, so a skip alone is not a pass.
    if any(st not in ("pass", "skipping") for st in states) or "pass" not in states:
        return "wait"
    runs = {r for r in (run_of(l) for l in out.splitlines()) if r}
    if seen_runs is not None:
        seen_runs.extend(sorted(runs))
    rollup = [(run_of(c.get("detailsUrl")), c) for c in pr.get("statusCheckRollup") or []]
    for r in runs:
        workflows = {c.get("workflowName") for i, c in rollup if i == r and c.get("workflowName")}
        if any(i > r and c.get("workflowName") in workflows and (c.get("status") or "").upper() != "COMPLETED"
               for i, c in rollup):
            return "wait"
    return "pass"


def queued_status(info, note=""):
    pos = f"position {info['position']}" if info.get("position") else "in the queue"
    st = (info.get("entry_state") or "").lower().replace("_", " ")
    return f"queued to merge: {pos}" + (f", {st}" if st else "") + (f" ({note})" if note else "")


def inv_prs(m):
    """An investigation's pull requests: {number: head}, in the order they
    failed. Investigations from before 0.29.3 name one, in pr and head."""
    out = {}
    for item in (m.get(INV + "prs") or "").split(","):
        num, _, head = item.partition("@")
        if num.strip():
            out[num.strip()] = head.strip()
    if not out and m.get(INV + "pr"):
        out[str(m[INV + "pr"])] = m.get(INV + "head", "")
    return out


def prs_value(prs):
    return ",".join(f"{n}@{h}" for n, h in prs.items())


def recent_investigations():
    """Open investigations, and those closed within the lookback."""
    since = iso(NOW - LOOKBACK_DAYS * 86400)
    found = {}
    for inv in bd_list("", "--label", INV_LABEL, "--status", "open", "--limit", "0") + \
            bd_list("", "--all", "--label", INV_LABEL, "--status", "closed", "--closed-after", since, "--limit", "0"):
        found.setdefault(inv["id"], inv)
    return sorted(found.values(), key=lambda b: b.get("created_at") or "")


def evaluate_rig(state, rig, rig_path, cases_by_pr, seen, evaluated):
    repo = github_repo(rig_path)
    if not repo:
        return
    base = default_branch(state, repo)
    if not base:
        warn(f"{repo}: cannot read the default branch")
        return
    prs = open_prs(repo, base)
    if prs is None:
        return
    evaluated.add(repo)
    for num in prs:
        seen.add(pr_key(repo, num))
    if not prs:
        return

    roots = builds(rig, rig_path, repo)
    ours = map_ours(prs, roots, worktree_branches(rig_path))
    if not ours:
        return

    fix_cache = {}

    def fix_roots(bug):
        if bug not in fix_cache:
            fix_cache[bug] = fix_builds(rig, roots, bug)
        return fix_cache[bug]

    def retested(bug, nums, since):
        """True when one of these pull requests was marked ready on a branch
        with this bug's fix before the investigation opened: it failed with
        the fix, so the fix is not enough."""
        return any((state["prs"].get(pr_key(repo, n)) or {}).get("tested_fix", {}).get(bug, since) < since
                   for n in nums)

    def fix_done(bug, since, nums):
        """True when a build of the bug merged after the investigation opened,
        or before it but none of its pull requests was tested with that fix
        yet (the bug itself can stay open until someone closes it); or the
        bug was closed and no build of it is running or has an open pull
        request."""
        built = fix_roots(bug)
        if built is None:
            return False
        merged = [meta(r)["gc.build.pr_merged_at"] for r in built if meta(r).get("gc.build.pr_merged_at")]
        if any(at > since for at in merged) or (merged and not retested(bug, nums, since)):
            return True
        b = bd_show(rig, bug)
        if not b or b.get("status") != "closed":
            return False
        return not any(r.get("status") != "closed" or r["_prs"] & set(prs) for r in built)

    # This repository's investigations. Live: open, or the bug it filed is
    # not fixed yet; a new failure of the same checks joins a live one.
    invs = []
    for inv in recent_investigations():
        m = meta(inv)
        if m.get(INV + "repo") != repo or m.get(INV + "outcome") == "merged":
            continue
        open_ = inv.get("status") != "closed"
        bug = m.get(INV + "bug", "") if m.get(INV + "outcome") == "bug" else ""
        live = open_ or (bool(bug) and not fix_done(bug, inv.get("created_at") or "", inv_prs(m)))
        last = max(inv.get("created_at") or "", m.get(INV + "joined_at") or "")
        invs.append({"id": inv["id"], "failed": m.get(INV + "failed", ""), "prs": inv_prs(m),
                     "open": open_, "bug": bug, "live": live, "queue_runs": m.get(INV + "queue_runs", ""),
                     "recent": open_ or last >= iso(NOW - JOIN_SECS)})

    def shared_hold():
        """The live investigation shared by two or more pull requests, if
        any: it holds this repository's merge queue."""
        return next((i for i in invs if i["live"] and len(i["prs"]) >= 2), None)

    def is_fix_of(num, bug):
        built = (fix_roots(bug) if bug else None) or []
        return ours.get(num) in built or any(num in r["_prs"] for r in built)

    def queue_hold_for(num):
        hold = shared_hold()
        if not hold or is_fix_of(num, hold["bug"]):
            return None  # none, or the fix's own pull request
        return hold

    def entry(num):
        return state["prs"].setdefault(pr_key(repo, num), {})

    def tip(num):
        """A pull request's head as it was before the order rebased it."""
        head, rebased = prs[num]["headRefOid"], entry(num).get("rebased", {})
        while head in rebased:
            head = rebased[head]
        return head

    # Remember which build each of our pull requests belongs to, so that a
    # merge can be recorded on it once the pull request leaves the open list.
    for num, root in ours.items():
        e = entry(num)
        e.update({"root": root["id"], "rig": rig, "url": prs[num]["url"]})

    def record_on_root(root, kv, comment):
        args = bd(rig, "update", root["id"])
        for k, v in kv.items():
            args += ["--set-metadata", f"{k}={v}"]
        act(f"record on {root['id']}", args, cwd=CITY)
        act(f"comment on {root['id']}", bd(rig, "comments", "add", root["id"], comment), cwd=CITY)

    def open_case(num, root, kinds, involved, main_conflict, facts):
        pr = prs[num]
        key = pr_key(repo, num)
        fp = fingerprint(kinds, tip(num), [f"{n}:{tip(n)}" for n in involved], main_conflict)
        e = entry(num)
        if fp in e.get("ready_fps", []):
            return "ready"
        if (e.get("case") or {}).get("fp") == fp:
            # This exact situation was already handed over. True while the
            # case is still open; once decided, "ready" if the steward said
            # so (the pull request went back to a draft since), else False.
            if key in cases_by_pr:
                return True
            if meta(bd_show("", e["case"].get("bead", "")) or {}).get(META + "decision") == "ready":
                e.setdefault("ready_fps", []).append(fp)
                return "ready"
            return False
        old = cases_by_pr.get(key)
        if old and meta(old).get(META + "fingerprint") == fp:
            e["case"] = {"fp": fp, "bead": old["id"], "at": NOW}
            return True
        if old:
            close_case(old["id"], "superseded", "superseded: the situation changed; a new case replaces this one")
            cases_by_pr.pop(key, None)
        title = f"PR readiness: {key} needs a decision ({', '.join(kinds)})"
        md = {META + "repo": repo, META + "pr": str(num), META + "rig": rig, META + "root": root["id"],
              META + "kinds": ",".join(kinds), META + "head": pr["headRefOid"],
              META + "involved": ",".join(str(n) for n in involved), META + "fingerprint": fp,
              META + "attempts": "0"}
        desc = (f"Pull request {pr['url']} (build {root['id']} in rig {rig}) needs a decision the "
                f"pr-readiness order cannot make on its own.\n\n"
                + "\n".join(f"- {f}" for f in facts)
                + "\n\nThe pr-steward settles this case. Evidence: "
                  "`pr-readiness.py --case <this bead>`.")
        ok, out = act(f"open case for {key}", ["gc", "bd", "create", title, "-t", "task", "-l", LABEL,
                                               "--metadata", json.dumps(md), "-d", desc, "--silent"], cwd=CITY)
        if ok:
            bead_id = out.strip() or "(dry run)"
            e["case"] = {"fp": fp, "bead": bead_id, "at": NOW}
            cases_by_pr[key] = {"id": bead_id, "metadata": md}
            log(f"{key}: case opened ({', '.join(kinds)})")
        return ok

    def outcome(num, value):
        """Record the build's PR outcome on its root, when it changed."""
        root = ours[num]
        if meta(root).get("gc.build.pr_readiness") == value:
            return
        act(f"record outcome on {root['id']}",
            bd(rig, "update", root["id"], "--set-metadata", f"gc.build.pr_readiness={value}",
               "--set-metadata", f"gc.build.pr_readiness_pr={prs[num]['url']}",
               "--set-metadata", f"gc.build.pr_readiness_at={iso(NOW)}"), cwd=CITY)
        root.setdefault("metadata", {})["gc.build.pr_readiness"] = value

    def open_investigation(num, root, failed, queue_run_ids=None):
        pr, e = prs[num], entry(num)
        key, head = pr_key(repo, num), pr["headRefOid"]
        if (e.get("check") or {}).get("head") == head:
            return
        # The same failure on another pull request joins; a fix's own pull
        # request never joins the investigation it fixes.
        same = next((i for i in invs if i["live"] and i["recent"] and i["failed"] == failed
                     and str(num) not in i["prs"] and not is_fix_of(num, i["bug"])), None)
        if same:
            join_investigation(num, root, failed, same, queue_run_ids)
            return
        md = {INV + "repo": repo, INV + "pr": str(num), INV + "rig": rig, INV + "root": root["id"],
              INV + "head": head, INV + "branch": pr.get("headRefName", ""), INV + "url": pr["url"],
              INV + "failed": failed, INV + "prs": f"{num}@{head}"}
        where = ""
        if queue_run_ids is not None:
            md[INV + "queue_runs"] = ",".join(queue_run_ids)
            where = (" in the merge queue, which tests it merged with the default branch and any pull "
                     "requests queued ahead of it")
        desc = (f"Checks failed on pull request {pr['url']} (build {root['id']} in rig {rig}), "
                f"head {head[:12]}{where}: {failed}.\n\n"
                f"The check-investigator finds why and files a bug to fix it, even for a flaky failure. "
                f"Evidence: `pr-readiness.py --investigation <this bead>`.")
        ok, out = act(f"open a check investigation for {key}",
                      ["gc", "bd", "create", f"Check failed: {key} ({failed})", "-t", "task", "-l", INV_LABEL,
                       "--metadata", json.dumps(md), "-d", desc, "--silent"], cwd=CITY)
        if not ok:
            return
        bead_id = out.strip() or "(dry run)"
        invs.append({"id": bead_id, "failed": failed, "prs": {str(num): head}, "open": True, "bug": "",
                     "live": True, "recent": True, "queue_runs": md.get(INV + "queue_runs", "")})
        e["check"] = {"head": head, "bead": bead_id, "at": NOW}
        if act(f"turn {key} back into a draft", ["gh", "pr", "ready", str(num), "-R", repo, "--undo"])[0]:
            pr["isDraft"] = True
        record_on_root(root, {"gc.build.pr_draft_restored_at": iso(NOW),
                              "gc.build.pr_draft_reason": f"check failed: {failed}"},
                       f"PR #{num}: {failed}. The pr-readiness order turned it back into a draft and opened "
                       f"investigation {bead_id}; the fix comes as a bug to build.")
        outcome(num, f"left a draft: check failed ({failed}); {bead_id} is investigating")
        e["status"] = f"draft: check failed, {bead_id} investigating"
        log(f"{key}: check failed ({failed}); investigation {bead_id} opened")

    def join_investigation(num, root, failed, inv, queue_run_ids):
        """Another pull request failed the same checks: add it to the live
        investigation instead of opening a new one."""
        pr, e = prs[num], entry(num)
        key, head = pr_key(repo, num), pr["headRefOid"]
        others = ", ".join("#" + n for n in inv["prs"])
        inv["prs"][str(num)] = head
        args = ["gc", "bd", "update", inv["id"], "--set-metadata", f"{INV}prs={prs_value(inv['prs'])}",
                "--set-metadata", f"{INV}joined_at={iso(NOW)}"]
        if queue_run_ids and inv["open"]:
            inv["queue_runs"] = ",".join(x for x in [inv["queue_runs"], *queue_run_ids] if x)
            args += ["--set-metadata", f"{INV}queue_runs={inv['queue_runs']}"]
        if not act(f"add {key} to {inv['id']}", args, cwd=CITY)[0]:
            return
        act(f"comment on {inv['id']}", ["gc", "bd", "comments", "add", inv["id"],
                                         f"{pr['url']} (head {head[:12]}) failed the same checks: {failed}."],
            cwd=CITY)
        e["check"] = {"head": head, "bead": inv["id"], "at": NOW}
        if inv["bug"]:
            e["check"]["bug"] = inv["bug"]
        if act(f"turn {key} back into a draft", ["gh", "pr", "ready", str(num), "-R", repo, "--undo"])[0]:
            pr["isDraft"] = True
        where = f"bug {inv['bug']}" if inv["bug"] else f"investigation {inv['id']}"
        record_on_root(root, {"gc.build.pr_draft_restored_at": iso(NOW),
                              "gc.build.pr_draft_reason": f"check failed: {failed}"},
                       f"PR #{num}: {failed}, the same failure as {others}. The pr-readiness order turned it "
                       f"back into a draft and added it to {where}; it is marked ready again once the fix "
                       f"merges.")
        outcome(num, f"left a draft: check failed ({failed}), the same failure as {others}; "
                     f"waiting for {where}")
        e["status"] = f"draft: check failed, the same failure as {others} ({inv['id']})"
        log(f"{key}: check failed ({failed}); added to {inv['id']} with {others}")

    def auto_merge(num, root):
        pr, e = prs[num], entry(num)
        key, head = pr_key(repo, num), pr["headRefOid"]
        info = queue_info(repo, num)
        if info and info["in_queue"]:
            # Someone else added it, with auto-merge on or off: follow it
            # like our own, so a failure in the queue is handled.
            e["queue"] = {"head": head, "at": NOW, "by": "someone else"}
            e["status"] = queued_status(info, "someone else added it")
            return
        if not SETTINGS["auto-merge"] or SETTINGS["checks-paused"]:
            return
        hold = queue_hold_for(num)
        if hold:
            e["status"] = (f"ready: auto-merge waits: {hold['id']} found the same failure on "
                           f"{len(hold['prs'])} pull requests; it merges after the fix")
            return
        if info is None:
            e["status"] = "ready: auto-merge waits (cannot read the merge queue)"
            return
        if info["enabled"]:
            # A branch that requires a merge queue reports every pull
            # request BLOCKED, because it cannot be merged directly. Only
            # conflicts count; the required checks are read below.
            if (pr.get("mergeable") or "UNKNOWN") != "MERGEABLE":
                e["status"] = f"ready: auto-merge waits (GitHub says mergeable {pr.get('mergeable') or 'UNKNOWN'})"
                return
        else:
            # GitHub's own verdict comes first: BLOCKED while a required
            # check is pending or missing, even when an older run of it was
            # skipped (as it is on a draft), BEHIND, DIRTY, UNSTABLE and so
            # on.
            state = pr.get("mergeStateStatus") or "UNKNOWN"
            if state not in ("CLEAN", "HAS_HOOKS"):
                e["status"] = f"ready: auto-merge waits (GitHub says {state})"
                return
        if review_verdict(rig, root) != "approved":
            return
        runs = []
        required = required_checks(repo, pr, runs)
        if required == "none":
            e["status"] = "ready: no required checks, so it is not merged automatically"
            return
        if required == "fail":
            return
        if required != "pass":
            e["status"] = "ready: auto-merge waits for its required checks"
            return
        # Refusals count for one head and one run of its checks: a new run
        # starts over.
        failed = e.get("merge_failed") or {}
        if failed.get("head") != head or failed.get("runs") != runs:
            failed = {"head": head, "runs": runs, "count": 0}
        if failed["count"] >= MERGE_ATTEMPTS:
            e["status"] = f"ready: auto-merge refused {failed['count']} time(s); not tried again"
            return
        if info["enabled"]:
            what = "add it to the merge queue"
            cmd = ["gh", "api", "graphql", "-f", f"query={ENQUEUE}", "-f", f"id={info['id']}", "-f", f"head={head}"]
        else:
            what = "merge it"
            cmd = ["gh", "pr", "merge", str(num), "-R", repo, "--squash", "--match-head-commit", head]
        if DRY:
            ok = act(f"auto-merge {key}: {what}", cmd)[0]
        else:
            rc, out, err = run(cmd)
            ok = rc == 0
            if not ok:
                log(f"{key}: GitHub refused to {what}: {((err or out).strip().splitlines() or [''])[-1]}")
        if not ok:
            # GitHub can refuse for reasons that clear on their own, such as
            # a check it still expects. Try again next run, a few times.
            count = failed["count"] + 1
            e["merge_failed"] = {**failed, "count": count}
            e["status"] = f"ready: auto-merge refused {count} time(s)"
            if count >= MERGE_ATTEMPTS:
                warn(f"{key}: auto-merge refused {count} times; giving up on head {head[:12]}")
                mail_mayor(f"Auto-merge failed: {key}",
                           f"Auto-merge is on, and {pr['url']} passed its required checks, but GitHub refused "
                           f"to {what} {count} times on head {head[:12]} (see the pr-readiness order's log). "
                           f"The order stops trying this head until its checks run again. Tell the user.",
                           f"auto-merge-failed:{key}:{head}:{'-'.join(map(str, runs))}")
            return
        e.pop("merge_failed", None)
        if info["enabled"]:
            e["queue"] = {"head": head, "at": NOW, "by": "order"}
            record_on_root(root, {"gc.build.pr_queued_at": iso(NOW),
                                  "gc.build.pr_queue": f"queued by the pr-readiness order, {iso(NOW)}"},
                           f"PR #{num} added to the merge queue by the pr-readiness order: auto-merge is on and "
                           f"its required checks passed on {head[:12]}. GitHub merges it once the queue's "
                           f"checks pass.")
            e["status"] = "queued to merge: added to the merge queue"
            log(f"{key}: added to the merge queue")
            return
        record_on_root(root, {"gc.build.pr_auto_merged_at": iso(NOW)},
                       f"PR #{num} squash-merged by the pr-readiness order: auto-merge is on and its "
                       f"required checks passed on {head[:12]}.")
        e["status"] = "merged automatically"
        log(f"{key}: merged automatically")

    def follow_queue(num, root):
        """Follow a pull request in the merge queue. True when it is queued,
        or was removed from the queue for its current head, so auto_merge
        must not add it again."""
        pr, e = prs[num], entry(num)
        key, head = pr_key(repo, num), pr["headRefOid"]
        q = e.get("queue")
        if not q:
            return False
        if q.get("head") != head:
            # A push takes a pull request out of the queue; the new head
            # starts over.
            e.pop("queue", None)
            return False
        if q.get("held"):
            hold = queue_hold_for(num)
            if hold:
                e["status"] = (f"ready: out of the merge queue while {hold['id']} looks into a failure shared "
                               f"by {len(hold['prs'])} pull requests; added again after the fix")
                return True
            e.pop("queue", None)  # the hold is over: auto_merge adds it again
            return False
        info = queue_info(repo, num)
        if info is None:
            e["status"] = "ready: in the merge queue? cannot read it"
            return True
        if info["state"] != "OPEN":
            return True  # merged or closed just now; recorded next run
        if info["in_queue"]:
            hold = queue_hold_for(num) if q.get("by") == "order" else None
            if hold:
                # Its queue run would fail like the others': take it out
                # until the fix merges.
                if act(f"take {key} out of the merge queue",
                       ["gh", "api", "graphql", "-f", f"query={DEQUEUE}", "-f", f"id={info['id']}"])[0]:
                    q["held"] = True
                    record_on_root(root, {"gc.build.pr_queue": f"held: out of the queue for {hold['id']}, {iso(NOW)}"},
                                   f"PR #{num} taken out of the merge queue by the pr-readiness order: "
                                   f"{hold['id']} found the same check failing on {len(hold['prs'])} pull "
                                   f"requests. The order adds it again once the fix merges.")
                    e["status"] = f"ready: taken out of the merge queue while {hold['id']} looks into a shared failure"
                    log(f"{key}: taken out of the merge queue ({hold['id']})")
                    return True
            if q.get("removed"):
                q.pop("removed", None)
                q["by"] = "someone else"
            q.pop("missing", None)
            e["status"] = queued_status(info, "someone else added it" if q.get("by") != "order" else "")
            return True
        if q.get("removed"):
            e["status"] = f"ready: removed from the merge queue ({q['removed']}); not added again"
            return True
        since = iso(q.get("at", NOW) - 120)
        removed = [ev for ev in info["events"] if ev.get("__typename") == "RemovedFromMergeQueueEvent"
                   and (ev.get("createdAt") or "") >= since]
        reason = (removed[-1].get("reason") or "").strip() if removed else ""
        runs = queue_runs(repo, base, num, since)
        if runs is None:
            e["status"] = "ready: left the merge queue; cannot read the queue's runs"
            return True
        # Only the queue's latest finished run counts: an earlier one may have
        # been cancelled when a pull request ahead of it left the queue. A
        # cancelled run alone is not a failure, because taking a pull request
        # out of the queue cancels its run too.
        done = [r for r in runs if (r.get("status") or "").lower() == "completed"]
        concl = (done[0].get("conclusion") or "").lower() if done else ""
        evidence = done[:1] if concl in QUEUE_FAILED else []
        hard = bool(evidence) and concl != "cancelled"
        check_reason = bool(QUEUE_CHECK_RE.search(reason))
        if not removed and not hard:
            # Out of the queue with no removal recorded yet: GitHub may still
            # be merging it. Look again, a few times.
            q["missing"] = q.get("missing", 0) + 1
            if q["missing"] < QUEUE_MISSING_RUNS:
                e["status"] = "ready: left the merge queue; waiting for GitHub to say why"
                return True
        jobs = [j for r in evidence for j in failed_jobs(repo, r["databaseId"])]
        if jobs and billing_in_jobs(repo, [j[0] for j in jobs]):
            pause_checks(state, repo, f"{key} (in the merge queue)")
        if SETTINGS["checks-paused"] and (hard or check_reason or concl == "cancelled"):
            # The queue's runs could not run, or the pause cancelled
            # them. Add it to the queue again when the pause ends.
            state["stopped"][key] = {"head": head, "runs": [], "queue": True, "at": NOW}
            q["removed"] = "checks stopped by the pause"
            record_checks(rig, root, pr, "stopped: checks paused (in the merge queue)")
            record_on_root(root, {"gc.build.pr_queue": f"removed: checks stopped by the pause, {iso(NOW)}"},
                           f"PR #{num} left the merge queue while checks are paused. The pr-readiness "
                           f"order adds it again when a person turns the pause off.")
            e["status"] = "ready: left the merge queue, checks paused; added again after the pause"
            return True
        if hard or check_reason:
            names = sorted({j[1] for j in jobs}) or sorted({r.get("workflowName") or "check" for r in evidence}) \
                or [reason or "the queue's checks"]
            failed = ", ".join(names) + " in the merge queue"
            q["removed"] = f"check failed: {', '.join(names)}"
            record_on_root(root, {"gc.build.pr_queue": f"removed: {failed}, {iso(NOW)}"},
                           f"PR #{num} was removed from the merge queue: {failed}"
                           + (f" (GitHub: {reason})" if reason else "") + ".")
            record_checks(rig, root, pr, "failed: " + failed)
            open_investigation(num, root, failed, [str(r["databaseId"]) for r in evidence])
            return True
        q["removed"] = reason or "GitHub gave no reason"
        record_on_root(root, {"gc.build.pr_queue": f"removed: {q['removed']}, {iso(NOW)}"},
                       f"PR #{num} was removed from the merge queue: {q['removed']}. The pr-readiness order "
                       f"does not add this head again.")
        mail_mayor(f"Removed from the merge queue: {key} ({q['removed']})",
                   f"GitHub removed {pr['url']} from the merge queue, and no check failed: {q['removed']}.\n\n"
                   f"The pr-readiness order does not add head {head[:12]} to the queue again. A new push starts "
                   f"over; or a person can add it back on GitHub, and the order follows it again.\n\n"
                   f"Tell the user.",
                   f"queue-removed:{key}:{head}")
        e["status"] = f"ready: removed from the merge queue ({q['removed']}); not added again"
        log(f"{key}: removed from the merge queue: {q['removed']}")
        return True

    def after_ready(num, root):
        """A finished build's pull request is ready: watch its checks."""
        pr, e = prs[num], entry(num)
        key, head = pr_key(repo, num), pr["headRefOid"]
        stopped = state["stopped"].get(key)
        if stopped:
            if stopped.get("head") != head:
                del state["stopped"][key]
            elif SETTINGS["checks-paused"]:
                e["status"] = "ready: its checks were stopped; re-run when checks are unpaused"
                return
            elif stopped.get("queue"):
                # The pause took it out of the merge queue: auto_merge adds
                # it again.
                del state["stopped"][key]
                e.pop("queue", None)
            else:
                for rid in stopped.get("runs") or run_ids(pr):
                    act(f"re-run failed jobs of run {rid}", ["gh", "run", "rerun", rid, "--failed", "-R", repo])
                del state["stopped"][key]
                e["rerun"] = {"head": head, "at": NOW}
                record_checks(rig, root, pr, "stopped: re-run after the pause")
                e["status"] = "ready: checks re-run after the pause"
                log(f"{key}: checks re-run after the pause")
                return
        result = checks_result(pr)
        rerun = e.get("rerun") or {}
        if result and result.startswith("failed") and rerun.get("head") == head and NOW - rerun.get("at", 0) < RERUN_GRACE_SECS:
            # GitHub can still show the stopped runs' old failures for a
            # short while after a re-run.
            e["status"] = "ready: checks re-running after the pause"
            return
        if result and result.startswith("failed") and not SETTINGS["checks-paused"]:
            # A check GitHub did not run for billing before the pause ended
            # is re-run, once per head, rather than pausing or investigated.
            done = e.get("stale_billing") or {}
            if done.get("head") != head:
                runs = sorted({run_id(c) for c in stale_failures(pr)
                               if run_id(c) and job_id(c) and billing_in_jobs(repo, [job_id(c)])})
                e["stale_billing"] = {"head": head, "runs": runs}
                if runs:
                    for rid in runs:
                        act(f"re-run failed jobs of run {rid}, not run for billing before the pause ended",
                            ["gh", "run", "rerun", rid, "--failed", "-R", repo])
                    e["rerun"] = {"head": head, "at": NOW}
                    e["status"] = "ready: re-ran checks GitHub did not run before the pause ended"
                    log(f"{key}: re-ran {len(runs)} run(s) left over from the billing outage")
                    return
        if result and result.startswith("failed"):
            if billing_stop(repo, pr, e):
                pause_checks(state, repo, key)
            if SETTINGS["checks-paused"]:
                # Failures while paused are runs that could not run, or that
                # the pause cancelled. Re-run them when the pause ends.
                state["stopped"][key] = {"head": head, "runs": run_ids(pr), "at": NOW}
                record_checks(rig, root, pr, "stopped: checks paused")
                e["status"] = "ready: checks stopped by the pause"
                return
            record_checks(rig, root, pr, result)
            open_investigation(num, root, result[len("failed: "):])
            return
        m = meta(root)
        recorded = m.get("gc.build.pr_checks") == "passed" and m.get("gc.build.pr_checks_head") == head
        if result == "passed" and not recorded and required_checks(repo, pr) not in ("pass", "none"):
            # The rollup can look finished in the moment after "ready",
            # before the new runs list their jobs: a draft-era skip, plus a
            # success from a job that is not required. Wait for GitHub's
            # required checks to pass.
            e["status"] = "ready: checks running"
            result = None
        if result:
            record_checks(rig, root, pr, result)
        if follow_queue(num, root):
            return
        auto_merge(num, root)

    # The fix is done, and these pull requests are still open on the head that
    # failed: they are marked ready again (step 2 below), so their checks run
    # on the fixed branch.
    for inv in invs:
        if inv["live"] or not inv["bug"]:
            continue
        for n, h in inv["prs"].items():
            num = int(n)
            e = state["prs"].get(pr_key(repo, num)) or {}
            if num not in ours or prs[num]["headRefOid"] != h or (e.get("check") or {}).get("bead") != inv["id"]:
                continue
            e.pop("check", None)
            e.pop("queue", None)
            root = ours[num]
            if meta(root).get("gc.build.pr_ready_at"):
                act(f"clear the ready mark on {root['id']}",
                    bd(rig, "update", root["id"], "--unset-metadata", "gc.build.pr_ready_at"), cwd=CITY)
                root.setdefault("metadata", {}).pop("gc.build.pr_ready_at", None)
            act(f"comment on {root['id']}", bd(rig, "comments", "add", root["id"],
                f"PR #{num}: the fix for {inv['id']} ({inv['bug'] or 'no bug'}) is done; the pr-readiness order "
                f"marks the pull request ready again so its checks run."), cwd=CITY)
            log(f"{pr_key(repo, num)}: released from {inv['id']}; the fix is done")

    def contains(new, old):
        """True when pull request new has pull request old's commits."""
        return all(ensure_commit(rig_path, prs[n]["headRefOid"], f"refs/pull/{n}/head") for n in (new, old)) \
            and git(rig_path, "merge-base", "--is-ancestor", prs[old]["headRefOid"], prs[new]["headRefOid"])[0] == 0

    # A check fix that opened a new pull request replaces the old one, but
    # only when it has the old one's commits. One built from the default
    # branch does not: closing the old one would lose its work.
    for num in list(prs):
        e = state["prs"].get(pr_key(repo, num)) or {}
        bug = (e.get("check") or {}).get("bug")
        if not bug or e["check"].get("replaced_by"):
            continue
        if any(i["id"] == e["check"].get("bead") and len(i["prs"]) >= 2 for i in invs):
            continue  # a shared fix has its own pull request; this one is re-checked after it merges
        newer = sorted(n for r in fix_roots(bug) or [] for n in r["_prs"]
                       if n != num and n in prs and contains(n, num))
        if newer:
            ok, _ = act(f"close {pr_key(repo, num)}, replaced by #{newer[-1]}",
                        ["gh", "pr", "close", str(num), "-R", repo, "--comment",
                         f"Replaced by #{newer[-1]}, which fixes the failed check ({bug})."])
            if ok:
                e["check"]["replaced_by"] = newer[-1]

    for num, root in ours.items():
        running = root.get("status") != "closed"
        entry(num)["status"] = ("draft, build running" if prs[num]["isDraft"] else "ready, build running") \
            if running else ("draft, build finished" if prs[num]["isDraft"] else "ready")
        if not running and not prs[num]["isDraft"]:
            outcome(num, "ready")
            after_ready(num, root)

    # 1. Early-ready pull requests of running builds go back to draft.
    for num, root in sorted(ours.items()):
        pr = prs[num]
        if root.get("status") == "closed" or pr["isDraft"]:
            continue
        e = entry(num)
        if e.get("reverts", 0) >= 1:
            e["status"] = "ready again, build running: case (ready-again-while-running)"
            open_case(num, root, ["ready-again-while-running"], [], False,
                      [f"It was turned back into a draft once already, and was marked ready again "
                       f"while build {root['id']} is still running."])
            continue
        ok, _ = act(f"turn {pr_key(repo, num)} back into a draft",
                    ["gh", "pr", "ready", str(num), "-R", repo, "--undo"])
        if not ok:
            continue
        pr["isDraft"] = True
        e["reverts"] = e.get("reverts", 0) + 1
        e["status"] = "draft again, build running"
        reason = (f"PR #{num} was marked ready while build {root['id']} was still running, so the "
                  f"pr-readiness order turned it back into a draft. Leave it as a draft: when the build "
                  f"finishes, the order marks it ready if it merges cleanly.")
        record_on_root(root, {"gc.build.pr_draft_restored_at": iso(NOW),
                              "gc.build.pr_draft_reason": "marked ready while the build was still running"},
                       reason)
        for sid in active_sessions(rig, root):
            act(f"nudge {sid}", ["gc", "session", "nudge", sid, "--delivery", "wait-idle", reason], cwd=CITY)
        log(f"{pr_key(repo, num)}: turned back into a draft (build {root['id']} still running)")

    def same_changes(old, new, main):
        """True when the commits of new since main make the same changes, in
        the same order, as those of old since it left main."""
        def patches(head):
            rc, out, _ = git(rig_path, "merge-base", main, head)
            if rc != 0:
                return None
            rc, out, _ = run(["sh", "-c", 'set -e; git -C "$1" log -p --reverse --no-merges "$2..$3" '
                                          '| git patch-id --stable', "sh", rig_path, out.strip(), head])
            return [l.split()[0] for l in out.splitlines() if l.strip()] if rc == 0 else None
        a, b = patches(old), patches(new)
        return bool(a) and a == b

    def fixed_bugs(num):
        """Fixed bugs whose investigations cover this pull request, and whose
        fix it has not been tested with since."""
        return [i["bug"] for i in invs if i["bug"] and not i["live"] and str(num) in i["prs"]
                and i["bug"] not in entry(num).get("tested_fix", {})]

    def on_main(num, main):
        """True when GitHub tests this pull request with the current main and
        no earlier failure is listed on its head. GitHub can keep an old test
        merge after main moves, and a new run would use that one."""
        pr = prs[num]
        head = pr["headRefOid"]
        if git(rig_path, "merge-base", "--is-ancestor", main, head)[0] == 0:
            return True
        if failed_check_runs(pr):
            return False
        ref = f"refs/pull/{num}/merge"
        rc, out, _ = git(rig_path, "ls-remote", "origin", ref)
        sha = out.split()[0] if rc == 0 and out.strip() else None
        if not sha or not ensure_commit(rig_path, sha, ref):
            return False
        rc, out, _ = git(rig_path, "rev-parse", f"{sha}^1", f"{sha}^2")
        return rc == 0 and out.split() == [main, head]

    def rebased(num, root, main):
        """Bring a pull request whose failure was fixed on main up to date
        before its checks run. True when that is done or not needed. The
        rebase takes effect by the next run."""
        pr, e = prs[num], entry(num)
        key, head = pr_key(repo, num), pr["headRefOid"]
        asked = e.get("rebasing")
        if asked and asked["from"] != head:
            e.pop("rebasing")
            if ensure_commit(rig_path, asked["from"], f"refs/pull/{num}/head") and same_changes(asked["from"], head, main):
                e.setdefault("rebased", {})[head] = asked["from"]
                record_on_root(root, {"gc.build.pr_rebased_at": iso(NOW)},
                               f"PR #{num}: GitHub rebased it onto {base} at the pr-readiness order's request "
                               f"({asked['from'][:12]} is now {head[:12]}), with the same changes.")
                log(f"{key}: rebased onto {base}")
        if not fixed_bugs(num) or head in e.get("rebased", {}) or on_main(num, main):
            return True
        failed = ""
        if asked and asked["from"] == head:
            if NOW - asked["at"] < REBASE_WAIT_SECS:
                e["status"] = f"draft: being rebased onto {base}"
                return False
            failed = "GitHub accepted the rebase, but the branch did not change"
        elif not (e.get("case") or {}).get("rebase") == head:
            info = queue_info(repo, num)
            if not info:
                e["status"] = f"draft: waits to be rebased onto {base} (cannot read it on GitHub)"
                return False
            cmd = ["gh", "api", "graphql", "-f", f"query={REBASE}", "-f", f"id={info['id']}", "-f", f"head={head}"]
            if DRY:
                act(f"rebase {key} onto {base}", cmd)
                return False
            rc, out, err = run(cmd)
            if rc == 0:
                e["rebasing"] = {"from": head, "at": NOW}
                e["status"] = f"draft: being rebased onto {base}"
                log(f"{key}: asked GitHub to rebase it onto {base}; its fix is there")
                return False
            failed = ((err or out).strip().splitlines() or ["no reason given"])[-1][:300]
        e.pop("rebasing", None)
        opened = open_case(num, root, ["cannot-rebase"], [], False,
                           [f"The fix for its failed check is on {base}, and it must be rebased to be tested with "
                            f"it, but GitHub could not rebase it: {failed or 'see the earlier case'}. Marked ready as it is, "
                            f"its checks can fail again the same way."])
        if e.get("case"):
            e["case"]["rebase"] = head
        if opened is True:
            outcome(num, "with the pr-steward: cannot-rebase")
        e["status"] = "draft: case (cannot-rebase)"
        return opened == "ready"

    # 2. Finished drafts, oldest build first.
    ready_ours = {n for n, r in ours.items() if not prs[n]["isDraft"]}
    ready_foreign = {n for n, p in prs.items() if n not in ours and not p["isDraft"]}
    candidates = sorted((n for n, r in ours.items() if prs[n]["isDraft"] and r.get("status") == "closed"),
                        key=lambda n: ours[n].get("closed_at") or "")
    if not candidates:
        return

    main = remote_head(rig_path, base)
    if not main or not ensure_commit(rig_path, main, f"refs/heads/{base}"):
        warn(f"{repo}: cannot fetch {base}")
        return

    for num in candidates:
        pr, root = prs[num], ours[num]
        key, e = pr_key(repo, num), entry(num)
        chk = e.get("check") or {}
        if chk.get("head") == pr["headRefOid"]:
            # A check failed on this head: it waits for the fix.
            e["status"] = f"draft: check failed, waiting for the fix ({chk.get('bug') or chk.get('bead')})"
            continue
        if meta(root).get("gc.build.pr_ready_at"):
            # It was marked ready once and someone made it a draft again.
            e["status"] = "draft again after being marked ready: left alone"
            outcome(num, "left a draft: made a draft again after it was marked ready")
            continue
        verdict = review_verdict(rig, root)
        if verdict != "approved":
            e["status"] = f"draft: review {verdict}"
            outcome(num, f"left a draft: review {verdict}")
            continue
        head = pr["headRefOid"]
        if not ensure_commit(rig_path, head, f"refs/pull/{num}/head"):
            warn(f"{key}: cannot fetch its head {head[:12]}")
            continue

        kinds, involved, facts = [], [], []
        main_conf = merge_conflicts(rig_path, main, head)
        if main_conf is None:
            warn(f"{key}: git merge-tree failed against {base}")
            continue
        if main_conf:
            kinds.append("conflicts-with-main")
            facts.append(f"It conflicts with {base} in: {', '.join(main_conf[:20])}.")
        mine = changed_files(rig_path, main, head)
        if not main_conf and not SETTINGS["checks-paused"] and not rebased(num, root, main):
            continue
        # After rebased(), so that the order's own rebase counts as reviewed.
        reviewed = reviewed_commit(rig_path, root, main, head, tip(num))
        if reviewed and reviewed not in (head, tip(num)):
            kinds.insert(0, "head-moved")
            facts.insert(0, f"Its head {head[:12]} is not the reviewed commit {reviewed[:12]}."
                         if reviewed != NOT_REVIEWED else
                         f"Its head is {head[:12]}, and its build's review files name none of its commits.")

        hold_for, overlaps = None, []
        for other in sorted(ready_ours):
            oh = prs[other]["headRefOid"]
            if not ensure_commit(rig_path, oh, f"refs/pull/{other}/head"):
                continue
            conf = merge_conflicts(rig_path, oh, head)
            if conf:
                hold_for = hold_for or other
            elif conf == [] and mine & changed_files(rig_path, main, oh):
                overlaps.append(other)
        foreign_notes, foreign_hold = [], None
        for other in sorted(ready_foreign):
            p = prs[other]
            if not ensure_commit(rig_path, p["headRefOid"], f"refs/pull/{other}/head"):
                continue
            conf = merge_conflicts(rig_path, p["headRefOid"], head)
            shared = mine & changed_files(rig_path, main, p["headRefOid"])
            if conf or shared:
                foreign_notes.append(f"#{other} ({'conflicts' if conf else 'shares files'})")
                if p.get("autoMergeRequest") and foreign_hold is None:
                    foreign_hold = other

        if kinds:  # head moved or conflicts with main: needs a decision now
            opened = open_case(num, root, kinds, [], bool(main_conf), facts)
            if opened != "ready" or main_conf:
                if opened is True:
                    outcome(num, f"with the pr-steward: {', '.join(kinds)}")
                e["status"] = f"draft: case ({', '.join(kinds)})"
                continue
        if hold_for:
            e["status"] = f"draft: waiting for our #{hold_for} to merge (they conflict)"
            outcome(num, f"waiting: conflicts with our #{hold_for}; marked ready after that merges")
            continue
        if overlaps:
            opened = open_case(num, root, ["shares-files-with-ours"], overlaps, False,
                               [f"It merges cleanly, but shares files with our ready "
                                f"{', '.join('#' + str(n) for n in overlaps)}."])
            if opened != "ready":
                if opened is True:
                    outcome(num, "with the pr-steward: shares-files-with-ours")
                e["status"] = "draft: case (shares-files-with-ours)"
                continue
        if foreign_hold:
            hold = e.setdefault("foreign_hold", {})
            since = hold.get(str(foreign_hold)) or NOW
            hold[str(foreign_hold)] = since
            if NOW - since < FOREIGN_HOLD_SECS:
                e["status"] = f"draft: briefly waiting for auto-merging #{foreign_hold}"
                outcome(num, f"waiting: foreign #{foreign_hold} is auto-merging; marked ready "
                             f"within {FOREIGN_HOLD_SECS // 60} minutes")
                continue

        if SETTINGS["checks-paused"]:
            e["status"] = "draft: checks are paused"
            outcome(num, "waiting: checks are paused; marked ready once a person turns the pause off")
            continue
        ok, _ = act(f"mark {key} ready", ["gh", "pr", "ready", str(num), "-R", repo])
        if not ok:
            continue
        note = f"PR #{num} marked ready by the pr-readiness order: its build finished with an approved review"
        note += f" and it merges cleanly into {base}"
        note += (f"; it overlaps foreign pull requests {', '.join(foreign_notes)}, which never block it."
                 if foreign_notes else ".")
        for bug in fixed_bugs(num):
            e.setdefault("tested_fix", {})[bug] = iso(NOW)
        record_on_root(root, {"gc.build.pr_ready_at": iso(NOW)}, note)
        outcome(num, "ready")
        prs[num]["isDraft"] = False
        ready_ours.add(num)
        e["status"] = "ready"
        if key in cases_by_pr:
            close_case(cases_by_pr.pop(key)["id"], "resolved", "the pr-readiness order marked it ready")
        log(f"{key}: marked ready")


def run_order():
    state = load_state()
    load_settings()
    if not SETTINGS["checks-paused"] and state.get("pause"):
        rerun_cancelled(state)
        state.pop("pause", None)
    cases = open_cases()
    cases_by_pr = {}
    for c in cases:
        m = meta(c)
        key = pr_key(m.get(META + "repo", ""), m.get(META + "pr", ""))
        cases_by_pr[key] = c
        # A case the steward could not settle twice goes to the mayor.
        if case_attempts(c) >= MAX_ATTEMPTS and not state["stuck"].get(c["id"]):
            body = (f"The pr-steward could not settle {c['id']} after {MAX_ATTEMPTS} attempts.\n\n"
                    f"Case: {c.get('title', '')}\n\n{c.get('description', '')}")
            if mail_mayor(f"PR readiness: {key} needs your decision", body, f"pr-readiness-stuck:{c['id']}"):
                if m.get(META + "root"):
                    act(f"record outcome on {m[META + 'root']}",
                        bd(m.get(META + "rig", ""), "update", m[META + "root"],
                           "--set-metadata", "gc.build.pr_readiness=sent to the mayor: the pr-steward could not settle it",
                           "--set-metadata", f"gc.build.pr_readiness_at={iso(NOW)}"), cwd=CITY)
                close_case(c["id"], "stuck", "the steward could not settle it; the mayor was told")
                state["stuck"][c["id"]] = NOW
                del cases_by_pr[key]

    fold_investigations(state)
    seen, evaluated = set(), set()
    for rig, path in rigs():
        try:
            evaluate_rig(state, rig, path, cases_by_pr, seen, evaluated)
        except Exception as e:  # keep going for the other rigs
            warn(f"rig {rig}: {type(e).__name__}: {e}")

    # Forget pull requests that are no longer open, and close their cases.
    # Only repositories listed successfully this run count.
    def gone(key):
        return key.split("#")[0] in evaluated and key not in seen
    for key in list(state["prs"]):
        if gone(key):
            e = state["prs"][key]
            if e.get("root") and not record_end(key, e):
                continue  # could not read it; try again next run
            del state["prs"][key]
        elif key in seen:
            state["prs"][key]["seen"] = NOW
    for key, c in cases_by_pr.items():
        if gone(key):
            close_case(c["id"], "gone", "the pull request is no longer open")
    state["stuck"] = {k: v for k, v in state["stuck"].items() if NOW - v < 30 * 86400}
    state["stopped"] = {k: v for k, v in state["stopped"].items() if k in state["prs"]}
    dispatch_investigations()
    follow_up_investigations(state)
    save_state(state)
    return 1 if FAILED else 0


# ── failed-check investigations ─────────────────────────────────────────

def fold_investigations(state):
    """Open investigations not yet sent, with the same repository and failed
    checks, become one: the oldest. (Investigations held by hold-new-work
    before 0.29.3 were never sent.)"""
    groups = {}
    for inv in bd_list("", "--label", INV_LABEL, "--status", "open", "--limit", "0"):
        m = meta(inv)
        if not m.get(INV + "dispatched_at"):
            groups.setdefault((m.get(INV + "repo", ""), m.get(INV + "failed", "")), []).append(inv)
    for (repo, failed), group in groups.items():
        if len(group) < 2:
            continue
        group.sort(key=lambda b: b.get("created_at") or "")
        keep, km = group[0], meta(group[0])
        prs, runs = inv_prs(km), [r for r in (km.get(INV + "queue_runs") or "").split(",") if r]
        for other in group[1:]:
            om = meta(other)
            prs.update({n: h for n, h in inv_prs(om).items() if n not in prs})
            runs += [r for r in (om.get(INV + "queue_runs") or "").split(",") if r and r not in runs]
        args = ["gc", "bd", "update", keep["id"], "--set-metadata", f"{INV}prs={prs_value(prs)}"]
        if runs:
            args += ["--set-metadata", f"{INV}queue_runs={','.join(runs)}"]
        if not act(f"fold {len(group) - 1} investigation(s) into {keep['id']}", args, cwd=CITY)[0]:
            continue
        for other in group[1:]:
            act(f"close {other['id']}", ["gc", "bd", "update", other["id"], "--set-metadata", f"{INV}outcome=merged",
                                         "--set-metadata", f"{INV}merged_into={keep['id']}"], cwd=CITY)
            act(f"close {other['id']}", ["gc", "bd", "close", other["id"], "-r",
                                         f"the same failure as {keep['id']}, which covers its pull request"], cwd=CITY)
            for n in inv_prs(meta(other)):
                e = state["prs"].get(pr_key(repo, n)) or {}
                if (e.get("check") or {}).get("bead") == other["id"]:
                    e["check"]["bead"] = keep["id"]
        log(f"{keep['id']}: now covers {', '.join('#' + n for n in prs)} ({failed})")


def dispatch_investigations():
    """Send open investigations to the investigator. hold-new-work does not
    stop them: they are small, and the fix build they lead to still waits
    for the mayor."""
    for inv in bd_list("", "--label", INV_LABEL, "--status", "open", "--limit", "0"):
        m = meta(inv)
        if m.get(INV + "dispatched_at"):
            continue
        ok, _ = act(f"send {inv['id']} to {INVESTIGATOR}",
                    ["gc", "sling", INVESTIGATOR, inv["id"], "--no-formula"], cwd=CITY)
        if ok:
            act(f"record dispatch on {inv['id']}",
                ["gc", "bd", "update", inv["id"], "--set-metadata", f"{INV}dispatched_at={iso(NOW)}"], cwd=CITY)
            log(f"{inv['id']}: sent to {INVESTIGATOR}")


def ensure_fix_worktree(rig_path, bug, branch):
    """Check out the pull request's branch in worktrees/<bug>, where a build
    of the bug will work. Returns (ok, problem)."""
    path = os.path.join(rig_path, "worktrees", bug)
    if os.path.isdir(path):
        return True, ""
    holder = {b: d for b, d in worktree_branches(rig_path).items()}.get(branch)
    if holder:
        return False, (f"its branch {branch} is still checked out in worktrees/{holder}; remove that "
                       f"worktree once nothing uses it, and the order prepares worktrees/{bug} on its next run")
    ok, _ = act(f"fetch {branch}", ["git", "-C", rig_path, "fetch", "origin",
                                    f"+refs/heads/{branch}:refs/remotes/origin/{branch}"])
    if ok:
        ok, _ = act(f"check out {branch} in worktrees/{bug}",
                    ["git", "-C", rig_path, "worktree", "add", "-B", branch, path, f"origin/{branch}"])
    return ok, ("" if ok else "the worktree could not be created; see the order's log")


def follow_up_investigations(state):
    """For each filed bug whose fix has not started: keep its worktree on the
    pull request's branch, and tell the mayor once."""
    since = iso(NOW - LOOKBACK_DAYS * 86400)
    for inv in bd_list("", "--all", "--label", INV_LABEL, "--status", "closed", "--closed-after", since,
                       "--limit", "0"):
        m = meta(inv)
        bug, rig, repo, num = m.get(INV + "bug"), m.get(INV + "rig", ""), m.get(INV + "repo", ""), m.get(INV + "pr", "")
        if m.get(INV + "outcome") != "bug" or not bug:
            continue
        shared = inv_prs(m)
        if len(shared) >= 2:
            follow_up_shared(state, inv, m, bug, rig, repo, shared)
            continue
        e = state["prs"].get(pr_key(repo, num))
        if not e or (e.get("check") or {}).get("head") != m.get(INV + "head"):
            continue  # merged, closed, or pushed since
        e["check"]["bug"] = bug
        b = bd_show(rig, bug)
        if (rig, bug) in FIX_BUILT or not b or b.get("status") != "open" or e["check"].get("replaced_by"):
            continue  # being built, done, or replaced
        rig_path = rig_path_of(rig)
        if not rig_path:
            continue
        ok, problem = ensure_fix_worktree(rig_path, bug, m.get(INV + "branch", ""))
        told = e["check"].get("told")
        if told == ("ok" if ok else problem):
            continue
        settings_line = ", ".join(f"{k} {'ON' if v else 'off'}" for k, v in SETTINGS.items())
        if ok:
            subject = f"Check fix ready to launch: {bug} for PR #{num}"
            body = (f"Investigation {inv['id']} filed bug {bug} in rig {rig} for the failed check on "
                    f"{m.get(INV + 'url', '')} ({m.get(INV + 'failed', '')}). The pull request is a draft "
                    f"until the fix is built.\n\n"
                    f"worktrees/{bug} has the pull request's branch checked out, so a build of {bug} works "
                    f"on the pull request: it updates it, or opens a new one that replaces it. Do not remove "
                    f"that worktree before the build starts.\n\n"
                    f"Launch {bug} like any other work, unless hold-new-work is on; then it waits.\n\n"
                    f"Settings: {settings_line}")
        else:
            subject = f"Check fix waiting: {bug} for PR #{num}"
            body = (f"Investigation {inv['id']} filed bug {bug} for {m.get(INV + 'url', '')}, but the order "
                    f"could not prepare its worktree: {problem}. Do not launch {bug} until the order mails "
                    f"that its worktree is ready.\n\nSettings: {settings_line}")
        if mail_mayor(subject, body, f"check-fix:{inv['id']}:{'ok' if ok else 'wait'}"):
            e["check"]["told"] = "ok" if ok else problem


def follow_up_shared(state, inv, m, bug, rig, repo, shared):
    """A bug for a failure shared by several pull requests: its fix goes on
    the default branch. Tell the mayor once."""
    waiting = []
    for n, h in shared.items():
        e = state["prs"].get(pr_key(repo, n))
        if e and (e.get("check") or {}).get("head") == h and e["check"].get("bead") == inv["id"]:
            e["check"]["bug"] = bug
            waiting.append(n)
    b = bd_show(rig, bug)
    if not waiting or (rig, bug) in FIX_BUILT or not b or b.get("status") != "open":
        return
    settings_line = ", ".join(f"{k} {'ON' if v else 'off'}" for k, v in SETTINGS.items())
    nums = ", ".join("#" + n for n in waiting)
    mail_mayor(f"Check fix ready to launch: {bug} for {len(waiting)} PRs",
               f"Investigation {inv['id']} filed bug {bug} in rig {rig}: {nums} failed the same checks "
               f"({m.get(INV + 'failed', '')}), so the cause is likely shared, such as the default branch.\n\n"
               f"The fix goes on the default branch: launch {bug} like any other work, unless hold-new-work "
               f"is on; then it waits. The pr-readiness order holds {repo}'s merge queue until the fix's pull "
               f"request merges, except for that pull request, then marks {nums} ready again so their checks "
               f"run. If worktrees/{bug} already has one pull request's branch checked out, the fix lands in "
               f"that pull request instead; the others are released when it merges.\n\n"
               f"Settings: {settings_line}",
               f"check-fix:{inv['id']}:shared")


def investigation_evidence(bead_id):
    inv = bd_show("", bead_id)
    if not inv:
        print(f"no such investigation: {bead_id}", file=sys.stderr)
        return 1
    m = meta(inv)
    repo, num = m.get(INV + "repo", ""), m.get(INV + "pr", "")
    print(f"Investigation {bead_id}: {inv.get('title', '')}")
    for k in ("url", "rig", "root", "head", "branch", "failed"):
        print(f"  {k:7} {m.get(INV + k, '')}")
    shared = inv_prs(m)
    if len(shared) >= 2:
        print(f"\n{len(shared)} pull requests failed the same checks, so the cause is likely shared, such as "
              f"the default branch:")
        for n, h in shared.items():
            print(f"  - https://github.com/{repo}/pull/{n}  head {h[:12]}")
        print("Each is evidence. Below: the first pull request's checks, and every queue run on record.")
    pr, err = gh_json(["pr", "view", num, "-R", repo, "--json", "headRefOid,state,statusCheckRollup"])
    if not pr:
        print(f"\ncannot read the pull request: {err}")
        return 1
    if pr.get("headRefOid") != m.get(INV + "head"):
        print(f"\nNOTE: the pull request's head is now {pr.get('headRefOid', '')[:12]}; it was pushed after "
              f"the failure.")
    queue = [r for r in (m.get(INV + "queue_runs") or "").split(",") if r]
    if INV + "queue_runs" in m:
        print(f"  state   {pr.get('state')}\n\nThe checks failed in the merge queue, not on the pull request's head "
              f"(its own checks passed). The queue runs them on a temporary commit: the pull request merged "
              f"with the default branch and any pull requests queued ahead of it. The cause can be in that "
              f"combination.\n\nFailed jobs of the queue's run (logs: gh api "
              f"repos/{repo}/actions/jobs/<job>/logs):")
        for rid in queue:
            jobs = failed_jobs(repo, rid)
            if not jobs:
                print(f"  - run {rid}: no failed job listed (it may have been cancelled or timed out)")
            for job, name, concl in jobs:
                print(f"  - run {rid} / {name}: {concl}  job {job}  "
                      f"https://github.com/{repo}/actions/runs/{rid}/job/{job}")
                notes, _ = gh_json(["api", f"repos/{repo}/check-runs/{job}/annotations"])
                for n in (notes or [])[:5]:
                    print(f"      annotation: {(n.get('message') or '').strip()[:300]}")
        if not queue:
            print("  (no failed queue run was found; GitHub's reason for removing it is in the failed field)")
        return 0
    print(f"  state   {pr.get('state')}\n\nFailed checks (logs: gh api repos/{repo}/actions/jobs/<job>/logs):")
    for c in failed_check_runs(pr):
        job = re.search(r"/job/(\d+)", c.get("detailsUrl") or "")
        print(f"  - {c.get('workflowName', '')} / {c.get('name', '')}: {c.get('conclusion')}"
              f"  job {job.group(1) if job else '?'}  {c.get('detailsUrl', '')}")
        if job:
            notes, _ = gh_json(["api", f"repos/{repo}/check-runs/{job.group(1)}/annotations"])
            for n in (notes or [])[:5]:
                print(f"      annotation: {(n.get('message') or '').strip()[:300]}")
    return 0


def file_bug(bead_id, title, body_file):
    inv = bd_show("", bead_id)
    if not inv or inv.get("status") == "closed":
        print(f"{bead_id} is not an open investigation", file=sys.stderr)
        return 1
    m = meta(inv)
    rig = m.get(INV + "rig", "")
    with open(body_file) as f:
        body = f.read().strip()
    shared = inv_prs(m)
    if len(shared) >= 2:
        repo = m.get(INV + "repo", "")
        body += (f"\n\nFound by investigation {bead_id}: {len(shared)} pull requests failed the same checks ("
                 + ", ".join(f"https://github.com/{repo}/pull/{n}" for n in shared)
                 + "). Fix the cause on the default branch, in a pull request of its own. The pr-readiness "
                   "order holds the merge queue until that pull request merges, then re-checks them.")
    else:
        body += (f"\n\nFound by investigation {bead_id} of a failed check on {m.get(INV + 'url', '')} "
                 f"(head {m.get(INV + 'head', '')[:12]}). Fix the cause, even if the failure is intermittent. "
                 f"A build of this bug works on that pull request's branch: the pr-readiness order checks it "
                 f"out in worktrees/<this bug>.")
    md = {INV + "investigation": bead_id, INV + "pr_url": m.get(INV + "url", ""),
          INV + "branch": m.get(INV + "branch", "")}
    ok, out = act("file the bug", bd(rig, "create", title, "-t", "bug", "-p", "1", "-l", FIX_LABEL,
                                     "--metadata", json.dumps(md), "-d", body, "--silent"), cwd=CITY)
    if not ok:
        return 1
    bug = out.strip() or "(dry run)"
    act(f"record {bug} on {bead_id}", ["gc", "bd", "update", bead_id, "--set-metadata", f"{INV}outcome=bug",
                                        "--set-metadata", f"{INV}bug={bug}"], cwd=CITY)
    act(f"close {bead_id}", ["gc", "bd", "close", bead_id, "-r", f"bug {bug} filed"], cwd=CITY)
    print(bug)
    return 0


def use_bug(bead_id, bug):
    """The rig already has a bug for this failure: link it, close the
    investigation."""
    inv = bd_show("", bead_id)
    if not inv or inv.get("status") == "closed":
        print(f"{bead_id} is not an open investigation", file=sys.stderr)
        return 1
    m = meta(inv)
    b = bd_show(m.get(INV + "rig", ""), bug)
    if not b:
        print(f"no bug {bug} in rig {m.get(INV + 'rig', '')}", file=sys.stderr)
        return 1
    if b.get("status") == "closed":
        print(f"{bug} is closed; file a new bug instead", file=sys.stderr)
        return 1
    act(f"record {bug} on {bead_id}", ["gc", "bd", "update", bead_id, "--set-metadata", f"{INV}outcome=bug",
                                        "--set-metadata", f"{INV}bug={bug}"], cwd=CITY)
    act(f"comment on {bug}", bd(m.get(INV + "rig", ""), "comments", "add", bug,
                                f"Investigation {bead_id} found this bug is the cause of the failed checks on "
                                + ", ".join(f"#{n}" for n in inv_prs(m)) + f" ({m.get(INV + 'failed', '')})."),
        cwd=CITY)
    act(f"close {bead_id}", ["gc", "bd", "close", bead_id, "-r", f"existing bug {bug}"], cwd=CITY)
    print(bug)
    return 1 if FAILED else 0


def report_billing(bead_id, reason):
    inv = bd_show("", bead_id)
    if not inv or inv.get("status") == "closed":
        print(f"{bead_id} is not an open investigation", file=sys.stderr)
        return 1
    m = meta(inv)
    state = load_state()
    load_settings()
    pause_checks(state, m.get(INV + "repo", ""), f"{m.get(INV + 'repo', '')}#{m.get(INV + 'pr', '')}")
    for n, h in inv_prs(m).items():
        key = pr_key(m.get(INV + "repo", ""), n)
        state["stopped"][key] = {"head": h, "runs": [], "at": NOW}
        if key in state["prs"]:
            state["prs"][key].pop("check", None)
    save_state(state)
    act(f"record billing on {bead_id}", ["gc", "bd", "update", bead_id, "--set-metadata",
                                          f"{INV}outcome=billing"], cwd=CITY)
    act(f"close {bead_id}", ["gc", "bd", "close", bead_id, "-r", f"billing: {reason}"], cwd=CITY)
    return 1 if FAILED else 0


def record_end(key, e):
    """Record on the build's root that its pull request merged or closed."""
    repo, num = key.split("#", 1)
    pr, err = gh_json(["pr", "view", num, "-R", repo, "--json", "state,mergedAt"])
    if not pr:
        warn(f"{key}: cannot read its state: {err}")
        return False
    if pr.get("state") == "OPEN":
        return True  # retargeted to another base; no longer ours to track
    merged = pr.get("state") == "MERGED"
    value = "merged" if merged else "closed without merging"
    args = bd(e.get("rig", ""), "update", e["root"], "--set-metadata", f"gc.build.pr_readiness={value}",
              "--set-metadata", f"gc.build.pr_readiness_pr={e.get('url', '')}",
              "--set-metadata", f"gc.build.pr_readiness_at={iso(NOW)}")
    if merged and pr.get("mergedAt"):
        args += ["--set-metadata", f"gc.build.pr_merged_at={pr['mergedAt']}"]
        if (e.get("queue") or {}).get("by") == "order":
            # The order added it to the merge queue; the queue merged it.
            args += ["--set-metadata", f"gc.build.pr_auto_merged_at={pr['mergedAt']}",
                     "--set-metadata", f"gc.build.pr_queue=merged, {pr['mergedAt']}"]
    replaced = (e.get("check") or {}).get("replaced_by")
    if not merged and replaced:
        args += ["--set-metadata", f"gc.build.pr_replaced_by={replaced}"]
    ok, _ = act(f"record on {e['root']} that {key} {value}", args, cwd=CITY)
    if ok:
        log(f"{key}: {value}")
    return ok


# ── steward support ─────────────────────────────────────────────────────

def needs_judgement():
    return 0 if any(case_attempts(c) < MAX_ATTEMPTS for c in open_cases()) else 1


def list_cases():
    out = []
    for c in open_cases():
        n = case_attempts(c)
        if n >= MAX_ATTEMPTS:
            continue
        act(f"count an attempt on {c['id']}", ["gc", "bd", "update", c["id"],
                                               "--set-metadata", f"{META}attempts={n + 1}"], cwd=CITY)
        m = meta(c)
        out.append({"case": c["id"], "title": c.get("title", ""),
                    "repo": m.get(META + "repo"), "pr": m.get(META + "pr"), "rig": m.get(META + "rig"),
                    "build": m.get(META + "root"), "kinds": (m.get(META + "kinds") or "").split(","),
                    "involved": [x for x in (m.get(META + "involved") or "").split(",") if x]})
    print(json.dumps(out, indent=1))
    return 0


def rig_path_of(name):
    for r, p in rigs():
        if r == name:
            return p
    return None


def case_evidence(bead_id, max_bytes=12000):
    c = bd_show("", bead_id)
    if not c:
        print(f"no case {bead_id}", file=sys.stderr)
        return 1
    m = meta(c)
    repo, num, rig = m.get(META + "repo", ""), m.get(META + "pr", ""), m.get(META + "rig", "")
    path = rig_path_of(rig)
    state = load_state()
    base = default_branch(state, repo)
    pr, _ = gh_json(["pr", "view", num, "-R", repo, "--json",
                     "number,title,url,isDraft,state,headRefOid,headRefName,body"])
    if not pr or not path or not base:
        print(f"cannot read {repo}#{num}, its rig or its default branch", file=sys.stderr)
        return 1
    main = remote_head(path, base)
    ensure_commit(path, main, f"refs/heads/{base}")
    head = pr["headRefOid"]
    ensure_commit(path, head, f"refs/pull/{num}/head")
    root = bd_show(rig, m.get(META + "root", "")) or {}
    reviewed = reviewed_commit(path, root, main, head)

    def clip(text):
        return text if len(text) <= max_bytes else text[:max_bytes] + "\n[... cut ...]\n"

    print(f"# Case {bead_id}: {c.get('title', '')}\n")
    print(f"Kinds: {m.get(META + 'kinds')}")
    print(f"Pull request: {pr['url']} ({pr['state']}, {'draft' if pr['isDraft'] else 'ready'})")
    print(f"Title: {pr['title']}")
    print(f"Head now: {head} (case opened at {m.get(META + 'head', '')[:12]})")
    print(f"Build: {root.get('id', '?')} {meta(root).get('gc.formula_name', '')}, "
          f"code review {code_review_status(root) or 'n/a'}, "
          f"reviewed head {reviewed or 'not recorded'}")
    print(f"Default branch: {base} at {main}\n")
    print("## Facts from the order\n")
    print(c.get("description", ""))
    conf = merge_conflicts(path, main, head)
    print(f"\n## Against {base}\n\nConflicting files: {', '.join(conf) if conf else 'none'}")
    if reviewed and reviewed != head and have_commit(path, reviewed):
        rc, log_out, _ = git(path, "log", "--stat", "--format=%n%h %s (%an)", f"{reviewed}..{head}")
        print(f"\n## Commits after the reviewed commit {reviewed[:12]}\n\n```\n{clip(log_out)}```")
    mine = changed_files(path, main, head)
    for other in [x for x in (m.get(META + "involved") or "").split(",") if x]:
        op, _ = gh_json(["pr", "view", other, "-R", repo, "--json", "number,title,url,isDraft,state,headRefOid"])
        if not op:
            continue
        oh = op["headRefOid"]
        ensure_commit(path, oh, f"refs/pull/{other}/head")
        shared = sorted(mine & changed_files(path, main, oh))
        oc = merge_conflicts(path, oh, head)
        print(f"\n## Our #{other}: {op['title']} ({op['state']}, {'draft' if op['isDraft'] else 'ready'})\n")
        print(f"Conflicting files when merged together: {', '.join(oc) if oc else 'none'}")
        print(f"Shared files: {', '.join(shared) or 'none'}")
        for f in shared[:10]:
            _, a, _ = git(path, "diff", f"{main}...{head}", "--", f)
            _, b, _ = git(path, "diff", f"{main}...{oh}", "--", f)
            print(f"\n### {f}\n\nThis pull request (#{num}):\n```diff\n{clip(a)}```\n"
                  f"#{other}:\n```diff\n{clip(b)}```")
    return 0


def decide(bead_id, decision, reason, needs_person):
    c = bd_show("", bead_id)
    if not c or c.get("status") == "closed":
        print(f"case {bead_id} is not open", file=sys.stderr)
        return 1
    m = meta(c)
    repo, num, rig = m.get(META + "repo", ""), m.get(META + "pr", ""), m.get(META + "rig", "")
    key = pr_key(repo, num)
    act(f"record the reason on {bead_id}", ["gc", "bd", "update", bead_id,
                                            "--set-metadata", f"{META}reason={reason}"], cwd=CITY)
    root = m.get(META + "root", "")

    def outcome(value):
        if root:
            act(f"record outcome on {root}", bd(rig, "update", root, "--set-metadata", f"gc.build.pr_readiness={value}",
                                                "--set-metadata", f"gc.build.pr_readiness_at={iso(NOW)}"), cwd=CITY)
    if decision == "ready":
        pr, _ = gh_json(["pr", "view", num, "-R", repo, "--json", "state,isDraft,headRefOid"])
        if not pr or pr.get("state") != "OPEN" or not pr.get("isDraft") \
                or pr.get("headRefOid") != m.get(META + "head"):
            close_case(bead_id, "stale", "the pull request changed since the case opened; the order re-checks it")
            print(f"{key} changed since the case opened; not marked ready. The order will re-check it.")
            return 0
        ok, _ = act(f"mark {key} ready", ["gh", "pr", "ready", num, "-R", repo])
        if not ok:
            return 1
        if root:
            act(f"record on {root}", bd(rig, "update", root, "--set-metadata", f"gc.build.pr_ready_at={iso(NOW)}"),
                cwd=CITY)
            outcome("ready")
            act(f"comment on {root}", bd(rig, "comments", "add", root,
                                         f"PR #{num} marked ready by the pr-steward: {reason}"), cwd=CITY)
        close_case(bead_id, "ready", f"marked ready: {reason}")
    elif decision == "hold":
        outcome(f"held by the pr-steward: {reason}")
        close_case(bead_id, "hold", f"left as a draft: {reason}")
    else:
        who = "a person" if needs_person else "the mayor"
        body = (f"The pr-steward needs {who} to decide about {key}.\n\n"
                f"Needs a person: {'yes' if needs_person else 'no'}\n"
                f"Why: {reason}\n\nCase: {bead_id} ({c.get('title', '')})\n"
                f"Build: {m.get(META + 'root', '')} in rig {rig}\n\n{c.get('description', '')}")
        if not mail_mayor(f"PR readiness: {key} needs {who}", body, f"pr-readiness:{bead_id}"):
            return 1
        outcome(f"sent to the mayor: needs {who}")
        close_case(bead_id, "escalated", f"escalated to the mayor: {reason}")
    print(f"{key}: {decision}")
    return 0


def status():
    rc, out, err = run([sys.executable, SETTINGS_SCRIPT, "show"], cwd=CITY, timeout=60)
    print(out.rstrip() if rc == 0 else f"City settings: CANNOT READ ({(err or out).strip()[-200:]})")
    print()
    state = load_state()
    if state.get("stopped"):
        print(f"Checks stopped by the pause, to re-run: {', '.join(sorted(state['stopped']))}")
    for key, e in sorted(state["prs"].items()):
        extra = f", reverted {e['reverts']}x" if e.get("reverts") else ""
        print(f"{key}: {e.get('status', 'not ours')}{extra}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Mark a build's draft pull request ready once it is done.")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--needs-judgement", action="store_true")
    g.add_argument("--cases", action="store_true")
    g.add_argument("--case", metavar="BEAD")
    g.add_argument("--decide", nargs=2, metavar=("BEAD", "DECISION"))
    g.add_argument("--status", action="store_true")
    g.add_argument("--investigation", metavar="BEAD")
    g.add_argument("--file-bug", metavar="BEAD")
    g.add_argument("--billing", metavar="BEAD")
    g.add_argument("--use-bug", metavar="BEAD")
    ap.add_argument("--bug", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--body-file", default="")
    ap.add_argument("--reason", default="")
    ap.add_argument("--needs-person", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    global DRY
    DRY = DRY or a.dry_run
    os.chdir(CITY)
    if a.needs_judgement:
        return needs_judgement()
    if a.cases:
        return list_cases()
    if a.case:
        return case_evidence(a.case)
    if a.decide:
        bead_id, decision = a.decide
        if decision not in ("ready", "hold", "escalate"):
            ap.error("decision must be ready, hold or escalate")
        if not a.reason.strip():
            ap.error("--decide needs --reason")
        return decide(bead_id, decision, a.reason.strip(), a.needs_person)
    if a.status:
        return status()
    if a.investigation:
        return investigation_evidence(a.investigation)
    if a.file_bug:
        if not a.title.strip() or not a.body_file:
            ap.error("--file-bug needs --title and --body-file")
        return file_bug(a.file_bug, a.title.strip(), a.body_file)
    if a.use_bug:
        if not a.bug.strip():
            ap.error("--use-bug needs --bug")
        return use_bug(a.use_bug, a.bug.strip())
    if a.billing:
        if not a.reason.strip():
            ap.error("--billing needs --reason")
        return report_billing(a.billing, a.reason.strip())
    return run_order()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except StoreError as e:
        warn(str(e))
        sys.exit(1)

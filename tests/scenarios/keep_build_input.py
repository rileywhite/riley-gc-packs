"""gc closes a build as skipped once its coding tasks close, before its review
(gastownhall/gascity#9325), unless keep-build-input points its input back.

Copied from real runs: the decompose step pointed the root's input convoy at
the coding tasks, and the drain step handed them out. The claim is gc's own.
"""
from scenario import *

WORKER = "t/gc.run-operator"


def convoy(title, *members):
    c = create(title, type="convoy")
    for m in members:
        bd("dep", "add", c, m, "--type", "tracks", rig="t")
    return c


def started(title, drain="expanded", closed=False, **request):
    """A build whose decompose step has run. Returns its parts."""
    b = {"request": create(f"{title}: request"), "task": create(f"{title}: coding task", {"work_dir": f"{RIG}/worktrees/{title}"})}
    b["launch"], b["tasks"] = convoy(f"{title}: launch", b["request"]), convoy(f"{title}: coding tasks", b["task"])
    b["root"] = create(title, {"gc.kind": "workflow", "gc.formula_contract": "graph.v2", "gc.formula_name": "build-basic",
                               "gc.var.convoy_id": b["launch"], "gc.input_convoy_id": b["tasks"]})
    drain_step(b, drain)
    b["review"] = create(f"{title}: review", {"gc.root_bead_id": b["root"], "gc.step_id": "build-basic.review", "gc.routed_to": WORKER})
    if closed:
        close(b["root"])
    return b


def drain_step(b, state):
    parent = {"gc.drain_parent_convoy_id": b["tasks"], "gc.drain_count": "1",
              "gc.drain_manifest.v1": json.dumps({"rows": [{"member_id": b["task"]}]})} if state == "expanded" else {}
    return create("drain", {"gc.kind": "drain", "gc.root_bead_id": b["root"], "gc.drain_state": state, **parent})


def show(bead):
    d = bd_json("show", bead, rig="t")
    return d[0] if isinstance(d, list) else d


def points_at(b):
    now = show(b["root"])["metadata"]["gc.input_convoy_id"]
    return next((k for k in ("launch", "tasks") if b[k] == now), now)


def claim():
    """A worker asks gc for work, as its session does on every start."""
    return run("env", f"GC_AGENT={WORKER}", "GC_SESSION_NAME=test-worker", "GC_SESSION_ID=test-worker",
               "gc", "hook", WORKER, "--claim", "--json", cwd=RIG)


def order():
    p = run(sys.executable, f"{SCRIPTS}/keep-build-input.py")
    check("the order succeeds", p.returncode == 0, p.stderr[-400:])
    return p.stdout


NOTICES = ("notify-mayor-on-workflow-result",)
step("0. before any build", NOTICES)  # the notice order's first run in a city mails nothing

print("1. without the order, gc closes the build")
lost = started("lost")
close(lost["task"])
p = claim()
equal("gc still has the defect (if this fails, see ERRATA.md, entry 6)",
      [(show(lost[k])["status"], show(lost[k])["metadata"].get("gc.outcome")) for k in ("root", "review")],
      [("closed", "skipped")] * 2)
# gc is right to close this one: its request was done before any task was handed out.
done = create("done before it started", {"gc.kind": "workflow", "gc.formula_contract": "graph.v2", "gc.formula_name": "build-basic", "gc.outcome": "skipped"})
bd("close", done, "-r", "hook --claim: input convoy work already terminal; nothing to do", rig="t")
s = step("the notices", NOTICES)
notices = [m for m in s.mail if m.startswith("Run closed early by gc: ")]
equal("one notice says gc closed a build early", len(notices), 1)
body = mail_body(notices[0]) if notices else ""
check("it names the build, its worktree and the next step",
      all(t in body for t in (lost["root"], f"{RIG}/worktrees/lost", "launch build-from-review", "ERRATA 6")), body)
check("a build closed for good reason gets the usual notice", s.mailed(f"Run finished: {done} build-basic", "run outcome: skipped"), s.mail)

print("2. the order points the input back, and gc hands out the review")
kept = started("kept")
early, expanding = started("not handed out", drain=""), started("half handed out", drain="expanding")
second = started("second drain waits")
drain_step(second, "")
finished = started("request closed")
close(finished["request"])
taken = started("request assigned elsewhere")
bd("update", taken["request"], "--assignee", "someone-else", rig="t")
over = started("closed run", closed=True)
out = order()
equal("a build whose tasks are handed out points at its launch convoy", points_at(kept), "launch")
equal("one whose drain has yet to read the field is left alone", [points_at(b) for b in (early, expanding, second)], ["tasks"] * 3)
equal("so is one gc would then close at once", [points_at(b) for b in (finished, taken)], ["tasks"] * 2)
check("and the order says so", all(f"{b['root']}: left alone" in out for b in (finished, taken)), out)
equal("so is a closed run", points_at(over), "tasks")
for b in (early, expanding, second, finished, taken):
    close(b["review"])
    close(b["root"])
close(kept["task"])
p = claim()
equal("gc hands out the review once the coding is done", (show(kept["root"])["status"], kept["review"] in p.stdout), ("open", True))

print("3. next run")
equal("nothing more to do", order(), "")
end()

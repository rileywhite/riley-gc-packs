"""State left by releases before 0.29.3: one held investigation for each pull
request that failed the same check. They are folded into one."""
from scenario import *

A, *failed = pr_numbers(4)
heads = {n: branch(n) for n in (A, *failed)}
roots = {n: build(n, heads[n]) for n in heads}
NAME = "Release build in the merge queue"
github(*(pull(n, heads[n], draft=n != A, checks=[job("Merge gate", "SUCCESS", id=n, run=n)],
              required=[["Merge gate", "pass"]]) for n in heads), queue=True)
setting("hold-new-work", "on")
setting("auto-merge", "on")
beads = {n: create(f"Check failed: {REPO}#{n} ({NAME})", rig=None, extra=("-l", "check-investigation"), metadata={
    f"house.check.{k}": v for k, v in {
        "repo": REPO, "pr": str(n), "rig": "t", "root": roots[n], "head": heads[n], "branch": f"pr-{n}", "url": url(n),
        "failed": NAME, "queue_runs": str(9200 + i), "queued": "hold"}.items()}) for i, n in enumerate(failed)}
save_state({n: {"check": {"head": heads[n], "bead": beads[n], "at": 0}, "root": roots[n], "rig": "t"} for n in failed})

step("1. the first run")
found = investigations(*failed)
equal("one investigation is left, for all of them, and it was sent", [(i["prs"], i["sent"]) for i in found], [(set(failed), True)])
equal("the others are closed as merged into it", [i["outcome"] for i in investigations(*failed, status="closed")], ["merged"] * 2)
equal("every pull request points to it", {state()["prs"][f"{REPO}#{n}"]["check"]["bead"] for n in failed}, {found[0]["id"]})
step("2. next run")
equal("the ready pull request is kept out of the queue", in_queue(A), False)
check("and its status says why", found[0]["id"] in status(A), status(A))
end()

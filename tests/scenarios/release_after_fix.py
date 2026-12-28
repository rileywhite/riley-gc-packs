"""A shared fix has merged. Four pull requests that waited for it, each in a
state that once kept one stuck:
  A  its new run is not finished, and GitHub refused it three times before
  B  failed again on its own head, because GitHub tested it with the old main;
     only its review files name the reviewed commit
  C  its head moved after the review, and the steward had already said ready
  D  GitHub cannot rebase it"""
import hashlib, time
from scenario import *

numbers = A, B, C, D, F = pr_numbers(5)
heads = {n: branch(n) for n in numbers}
NAME = "Release build"
old_pass = job("Merge gate", "SUCCESS", id=1, run=100)
git("push", "-q", "origin", f"{heads[F]}:refs/heads/main")  # the fix is on main
git("fetch", "-q", "origin")
bug, merged_at = create("advisory", type="bug"), now()
roots = {n: build(n, heads[n]) for n in (A, D)}
roots[B] = build(B)
review_files(roots[B], heads[B])
roots[C] = build(C, "a" * 40)  # the review approved an earlier commit
fix_build(bug, closed=True, pr_url=url(F), pr_merged_at=merged_at, pr_readiness="merged")
time.sleep(2)


def investigation(failed, ns):
    bead = create(f"Check failed ({failed})", rig=None, extra=("-l", "check-investigation"), metadata={
        f"house.check.{k}": v for k, v in {
            "repo": REPO, "rig": "t", "failed": failed, "pr": str(ns[0]), "head": heads[ns[0]], "outcome": "bug", "bug": bug,
            "prs": ",".join(f"{n}@{heads[n]}" for n in ns), "dispatched_at": merged_at}.items()})
    close(bead, rig=None)
    return bead


investigation(f"{NAME} in the merge queue", [A, B, C, D])
second = investigation(NAME, [B])
case = create("an earlier case", {"house.pr_readiness.decision": "ready"}, rig=None, extra=("-l", "pr-readiness"))
close(case, rig=None)
situation = hashlib.sha256(json.dumps([["head-moved"], heads[C], [], False]).encode()).hexdigest()[:16]
for n in (A, B):
    set_meta(roots[n], pr_ready_at=merged_at)
refused = {n: {"head": heads[n], "count": 3} for n in (A, B)}
save_state({A: {"root": roots[A], "rig": "t", "merge_failed": refused[A]},
            B: {"root": roots[B], "rig": "t", "merge_failed": refused[B],
                "check": {"head": heads[B], "bead": second, "bug": bug, "at": 0}},
            C: {"root": roots[C], "rig": "t", "case": {"fp": situation, "bead": case, "at": 0}},
            D: {"root": roots[D], "rig": "t"}})
github(pull(A, heads[A], checks=[old_pass, job(NAME, id=2, run=200)], required=[["Merge gate", "pass", 100]]),
       pull(B, heads[B], draft=True, checks=[old_pass, job(NAME, "FAILURE", id=3, run=200)], required=[["Merge gate", "fail", 200]]),
       pull(C, heads[C], draft=True, checks=[old_pass], required=[["Merge gate", "pass", 100]]),
       pull(D, heads[D], draft=True, checks=[old_pass], required=[["Merge gate", "pass", 100]], rebaseConflict=True), queue=True)
setting("hold-new-work", "on")
setting("auto-merge", "on")


def rebased():
    return sorted(int(c.split()[1]) for c in gh_log() if c.startswith("updatePullRequestBranch") and int(c.split()[1]) in numbers)


step("1. the first run after the fix")
equal("GitHub is asked to rebase each draft", rebased(), [B, C, D])
equal("the one with an unfinished run is not queued on its earlier pass", in_queue(A), False)
cases = [c["title"] for c in bd_json("list", "--label", "pr-readiness", "--status", "open", "--limit", "0") if f"#{D} " in c["title"]]
check("the one that cannot be rebased goes to the steward", len(cases) == 1 and "cannot-rebase" in cases[0], cases)
step("2. the rebased ones")
equal("are marked ready, one of them on the steward's earlier decision", [is_draft(n) for n in (B, C)], [False, False])
equal("the one that could not be rebased stays a draft", is_draft(D), True)
update(A, required=[["Merge gate", "pass", 200]],
       statusCheckRollup=[old_pass, job(NAME, "SUCCESS", id=2, run=200), job("Merge gate", "SUCCESS", id=4, run=200)])
step("3. the unfinished run passed")
equal("it is queued, although GitHub refused it before", in_queue(A), True)
for n in (B, C):
    update(n, required=[["Merge gate", "pass", 300]], statusCheckRollup=[job("Merge gate", "SUCCESS", id=5, run=300)])
step("4. the rebased ones passed")
equal("they are queued", [in_queue(n) for n in (B, C)], [True, True])
equal("each was rebased once", rebased(), [B, C, D])

fail_in_queue(9302, B, NAME)
step("5. one fails in the queue with the fix")
found = investigations(B)
equal("a new investigation is opened, and the old bug does not release it", (len(found), is_draft(B)), (1, True))
script("pr-readiness", "--use-bug", found[0]["id"], "--bug", bug)
s = step("6. the investigator links the bug that was already fixed")
equal("it stays a draft", is_draft(B), True)
check("the mayor is told", s.mailed(bug, f"#{B}"), s.mail)
s = step("7. next run")
quiet(s, "it does not loop")
equal("it is still a draft", is_draft(B), True)
end()

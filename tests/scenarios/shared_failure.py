"""Two pull requests fail the same check in the queue: one investigation, the
queue is held, only the fix goes through, then the rest follow."""
from scenario import *

numbers = A, B, C, D, F = pr_numbers(5)
heads = {n: branch(n) for n in numbers}
NAME = "Release build"


def ready(n, **extra):
    return pull(n, heads[n], checks=[job("Merge gate", "SUCCESS", id=n, run=n)], required=[["Merge gate", "pass"]], **extra)


roots = {n: build(n, heads[n]) for n in (A, B, C, D)}
github(*(ready(n) for n in (A, B, C, D)), queue=True)
setting("hold-new-work", "on")
setting("auto-merge", "on")

step("1. four ready pull requests")
equal("all are queued", [in_queue(n) for n in (A, B, C, D)], [True] * 4)
fail_in_queue(9101, B, NAME)
step("2. one fails in the queue")
equal("one investigation is sent, despite the hold on new work", [(i["prs"], i["sent"]) for i in investigations(B)], [({B}, True)])
fail_in_queue(9102, C, NAME)
step("3. another fails the same check")
equal("it joins that investigation", [i["prs"] for i in investigations(B, C)], [{B, C}])
step("4. next run")
equal("the others are taken out of the queue", [in_queue(n) for n in (A, D)], [False, False])
equal("they stay ready", [is_draft(n) for n in (A, D)], [False, False])

bug = create("advisory", type="bug")
script("pr-readiness", "--use-bug", investigations(B)[0]["id"], "--bug", bug)
s = step("5. the investigator links a bug the rig already has")
equal("the mayor gets one notice for both", [m for m in s.mail if bug in m], [f"Check fix ready to launch: {bug} for 2 PRs"])
equal("the queue is still held", [in_queue(n) for n in (A, D)], [False, False])

fix = fix_build(bug, closed=True, pr_url=url(F), code_review_status="approved", code_review_head=heads[F])
w = world()
w["prs"][str(F)] = ready(F, draft=True)
save_world(w)
step("6. the fix build finished")
equal("its pull request is marked ready", is_draft(F), False)
step("7. its checks passed")
equal("only the fix is queued", [in_queue(n) for n in (A, D, F)], [False, False, True])
update(F, inQueue=False, state="MERGED", mergedAt=now())
s = step("8. the fix merged; the bug is still open")
check("the mayor is told", s.mailed("PR merged", f"#{F}"), s.mail)
step("9. next run")
equal("the others are queued again", [in_queue(n) for n in (A, D)], [True, True])
equal("the failed ones are marked ready", [is_draft(n) for n in (B, C)], [False, False])
step("10. their checks passed")
equal("they are queued too", [in_queue(n) for n in (B, C)], [True, True])
end()

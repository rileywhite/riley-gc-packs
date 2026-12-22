"""A branch with a merge queue, where GitHub reports every pull request
BLOCKED: add to the queue once, and handle each way of leaving it."""
from scenario import *

numbers = A, B, C, D, E, F = pr_numbers(6)
heads = {n: branch(n) for n in numbers}
roots = {n: build(n, heads[n]) for n in numbers}
github(*(pull(n, heads[n], checks=[job("Merge gate", "SUCCESS", id=n, run=n)], required=[["Merge gate", "pass"]])
         for n in numbers), queue=True)
update(E, inQueue=True, events=[{"__typename": "AddedToMergeQueueEvent", "createdAt": now()}])  # a person added it
update(F, mergeable="CONFLICTING")


def queued():
    return [int(c.split()[1]) for c in gh_log() if c.startswith("enqueuePullRequest") and int(c.split()[1]) in numbers]


step("1. auto-merge is off")
equal("nothing is queued", queued(), [])
setting("auto-merge", "on")
step("2. auto-merge is on")
equal("ready pull requests are queued, not the conflicting one or the one already there", queued(), [A, B, C, D])
step("3. next run")
equal("nothing is queued twice", queued(), [A, B, C, D])

update(A, inQueue=False, state="MERGED", mergedAt=now())
s = step("4. the queue merges one")
equal("the merge is recorded", meta(roots[A], "pr_readiness"), "merged")
check("the mayor is told", s.mailed("PR merged", f"#{A}", "merge queue"), s.mail)

fail_in_queue(9001, B, "Merge gate")
s = step("5. one fails in the queue")
equal("it goes back to draft", is_draft(B), True)
equal("the result is recorded", meta(roots[B], "pr_checks"), "failed: Merge gate in the merge queue")
equal("one investigation is sent", [i["sent"] for i in investigations(B)], [True])
evidence = script("pr-readiness", "--investigation", investigations(B)[0]["id"])
check("its evidence names the queue's run", "actions/runs/9001/job/9001" in evidence, evidence)
s = step("6. next run")
equal("it is not queued again", queued(), [A, B, C, D])
equal("and not investigated twice", len(investigations(B)), 1)

queue_run(9002, C, "cancelled", [{"id": 9002, "name": "Merge gate", "conclusion": "cancelled"}])
leave_queue(C, "Dequeued manually")
s = step("7. a person takes one out")
check("the mayor is told", s.mailed("Removed from the merge queue", f"#{C}", "Dequeued manually"), s.mail)
equal("it stays ready", is_draft(C), False)
step("8. next run")
equal("it is not queued again", queued(), [A, B, C, D])

w = world()
w["annotations"]["9003"] = [BILLING]
save_world(w)
fail_in_queue(9003, D, "Merge gate")
step("9. a billing stop in the queue")
equal("checks are paused", setting_is_on("Checks paused"), True)
equal("nothing is investigated", investigations(D), [])
step("10. still paused")
equal("nothing is queued", queued(), [A, B, C, D])
setting("checks-paused", "off")
step("11. the pause is turned off")
equal("the stopped one is queued again", queued(), [A, B, C, D, D])

fail_in_queue(9005, E, "Merge gate")
step("12. the one a person queued fails the same check")
equal("it joins the open investigation", [i["prs"] for i in investigations(B, E)], [{B, E}])
equal("it goes back to draft", is_draft(E), True)
end()

"""A failed check whose fix was built from main. The old pull request holds
work the fix does not have, so it must stay open until the fix merges."""
from scenario import *

A, F = pr_numbers(2)
heads = {n: branch(n) for n in (A, F)}
root = build(A, heads[A])
github(pull(A, heads[A], checks=[job("unit-tests", "FAILURE", id=11, run=10)], required=[["Merge gate", "fail"]]))

step("1. a check fails")
bug = file_bug(investigations(A)[0]["id"], "unit-tests fails")
s = step("2. the bug is filed")
check("the mayor is asked to launch it", s.mailed("Check fix ready to launch", bug), s.mail)
fix = fix_build(bug, closed=True, pr_url=url(F), code_review_status="approved")
w = world()
w["prs"][str(F)] = pull(F, heads[F], checks=[job("unit-tests", id=41, run=40)], required=[["Merge gate", "pending"]])
save_world(w)
step("3. the fix build opened its own pull request, without the old one's commits")
s = step("4. next run")
equal("the old pull request is still an open draft", (world()["prs"][str(A)]["state"], is_draft(A)), ("OPEN", True))
quiet(s, "nothing more is said")
update(F, state="MERGED", mergedAt=now())
s = step("5. the fix merged; the bug is still open")
equal("the merge is recorded", meta(fix, "pr_readiness"), "merged")
check("the mayor is told", s.mailed("PR merged", f"#{F}"), s.mail)
equal("the bug is still open", bd_json("show", bug, rig="t")[0]["status"], "open")
step("6. next run")
equal("the old pull request is marked ready, so its checks run again", is_draft(A), False)
equal("and its outcome says so", meta(root, "pr_readiness"), "ready")
end()

"""'Checks passed' waits for the required check's new run, even when every
check GitHub lists has finished."""
from scenario import *

A, = pr_numbers(1)
head = branch(A)
root = build(A, head)
skipped = [job("Merge gate", "SKIPPED", id=1, run=1), job("solution", "SKIPPED", id=2, run=1),
           job("submit-dependencies", "SUCCESS", id=3, run=3)]
changes = job("changes", "SUCCESS", id=4, run=4)
github(pull(A, head, draft=True, checks=skipped, required=[["Merge gate", "skipping"]]))

step("1. a finished draft")
equal("it is marked ready", is_draft(A), False)
update(A, github_says="BLOCKED", statusCheckRollup=[*skipped, changes])
s = step("2. every listed check has finished; the required one is still the draft's skip")
equal("the checks have no result", meta(root, "pr_checks"), None)
quiet(s, "nobody is told that they passed")
update(A, required=[["Merge gate", "pending"]])
s = step("3. the required check is pending")
equal("the checks still have no result", meta(root, "pr_checks"), None)
update(A, required=[["Merge gate", "pass"]], statusCheckRollup=[*skipped, changes, job("Merge gate", "SUCCESS", id=5, run=4)])
s = step("4. the required check passed")
equal("the result is recorded", meta(root, "pr_checks"), "passed")
check("the mayor is told", s.mailed("Checks passed", f"#{A}"), s.mail)
s = step("5. next run")
quiet(s, "the mayor is not told twice")
check("the required check is not read again", not any(c.startswith("pr checks") for c in s.calls), s.calls)
end()

"""A billing failure left over from an outage that has ended must be re-run,
not taken for a new outage. A new one must still pause the checks."""
import time
from scenario import *

A, B = pr_numbers(2)
heads = {n: branch(n) for n in (A, B)}
roots = {n: build(n, heads[n]) for n in (A, B)}
setting("checks-paused", "on")
time.sleep(1)
github(pull(A, heads[A], draft=True, required=[["Merge gate", "pass"]], checks=[
    job("submit-dependencies", "FAILURE", id=501, run=50, completedAt="2026-01-01T12:47:00Z"),
    job("Merge gate", "SUCCESS", id=502, run=51, completedAt="2026-01-01T12:40:00Z")]),
    annotations={"501": [BILLING]}, runs={"50": "completed"})

s = step("1. paused: a finished draft with an old billing failure")
equal("it stays a draft", is_draft(A), True)
setting("checks-paused", "off")
step("2. the pause is turned off")
equal("it is marked ready", is_draft(A), False)
s = step("3. the old failure is still listed")
check("its run is started again", s.did("run rerun 50 --failed"), s.changes)
equal("checks are not paused again", setting_is_on("Checks paused"), False)
s = step("4. GitHub still shows it")
quiet(s, "it is not re-run twice")
equal("nothing is investigated", investigations(A), [])

w = world()
w["runs"].update({"60": "in_progress", "61": "queued"})
w["annotations"]["601"] = [BILLING]
w["prs"][str(B)] = pull(B, heads[B], required=[["Merge gate", "pass"]],
                        checks=[job("submit-dependencies", "FAILURE", id=601, run=62, completedAt=now())])
save_world(w)
s = step("5. a new billing failure")
equal("checks are paused", setting_is_on("Checks paused"), True)
equal("unfinished runs are cancelled", {world()["runs"][r] for r in ("60", "61")}, {"cancelled"})
equal("the stop is recorded", meta(roots[B], "pr_checks"), "stopped: checks paused")
check("the mayor is told", s.mailed("Checks paused"), s.mail)
setting("checks-paused", "off")
s = step("6. the pause is turned off again")
equal("the cancelled runs start again", {world()["runs"][r] for r in ("60", "61")}, {"queued"})
check("the stopped run is re-run", s.did("run rerun 62 --failed"), s.changes)
end()

"""Runs on the default branch: one mail when a workflow starts failing, and
none about anything else."""
from scenario import *

ORDER = ("notify-mayor-on-main-failure",)
CI, DEPLOY, NIGHTLY = (1, "CI"), (2, "deploy"), (3, "certificate-check")
ids = iter(range(1000 * NUMBER, 1000 * NUMBER + 999))


def commit(i):
    return f"{i:08x}" + "0" * 32


def finish(workflow, conclusion, event="push", status="completed"):
    """Add a run as `gh run list` shows it, newest first. Returns its number."""
    i = next(ids)
    w = world()
    w["branch_runs"].insert(0, {
        "databaseId": i, "status": status, "conclusion": conclusion, "event": event, "headSha": commit(i),
        "createdAt": f"2026-01-01T{i % 1000 // 60:02}:{i % 60:02}:00Z", "url": f"https://github.com/{REPO}/actions/runs/{i}",
        "workflowDatabaseId": workflow[0], "workflowName": workflow[1]})
    w["run_jobs"][str(i)] = [{"name": "build", "conclusion": "success"}, {"name": "tests", "conclusion": conclusion}]
    save_world(w)
    return i


def change(i, **values):
    w = world()
    next(r for r in w["branch_runs"] if r["databaseId"] == i).update(values)
    save_world(w)


def subject(workflow, i):
    return f"Failed on main: {REPO} {workflow[1]} at {commit(i)[:8]}"


github(branch_runs=[], run_jobs={})
finish(CI, "success")
finish(DEPLOY, "failure")
s = step("1. the first look, with one workflow already failing", ORDER)
equal("no mail about old failures", s.mail, [])

finish(CI, "cancelled")
finish(CI, "failure", event="workflow_dispatch")
finish(CI, "failure", event="dynamic")
finish(CI, "", status="in_progress")
finish(DEPLOY, "failure")
s = step("2. runs that say nothing new", ORDER)
equal("no mail about cancelled, hand-started or unfinished runs, or a workflow that goes on failing", s.mail, [])

first = finish(CI, "failure")
p = run("gc", "order", "run", *ORDER, "--var", "MAIN_FAILURE_NOTICE_TO=nobody")
check("a mail that cannot be sent makes the order fail", p.returncode != 0 and "cannot mail the mayor" in p.stderr, p.stderr + p.stdout)
s = step("3. CI fails, and the mail is tried again", ORDER)
equal("one mail", s.mail, [subject(CI, first)])
body = mail_body(subject(CI, first))
check("it has the run, the failed job and the state now",
      all(t in body for t in (f"/actions/runs/{first}\n", "Failed jobs: tests\n", "No later run has passed yet.")), body)
finish(CI, "timed_out")
s = step("4. it fails again", ORDER)
equal("no second mail", s.mail, [])

change(first, status="in_progress", conclusion="")
step("5. someone re-runs the first failure", ORDER)
change(first, status="completed", conclusion="failure")
s = step("6. the re-run fails as well", ORDER)
equal("no mail about the same run", s.mail, [])

finish(CI, "success")
finish(DEPLOY, "success")
step("7. both pass", ORDER)
flaky, nightly = finish(CI, "failure"), finish(NIGHTLY, "startup_failure", event="schedule")
finish(CI, "success")
s = step("8. CI fails and passes between two looks, and a new nightly check fails", ORDER)
equal("one mail for each", sorted(s.mail), sorted([subject(CI, flaky), subject(NIGHTLY, nightly)]))
check("the first says that a later run passed", "It has passed on a later run." in mail_body(subject(CI, flaky)), "")

for _ in range(100):
    finish(DEPLOY, "success")
step("9. a hundred newer runs push the nightly check off the list", ORDER)
finish(NIGHTLY, "failure", event="schedule")
s = step("10. the nightly check fails again", ORDER)
equal("it was already failing, so there is no mail", s.mail, [])
end()

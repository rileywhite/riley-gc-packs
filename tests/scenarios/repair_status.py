"""Builds that record their review's result in gc.build.repair_status.

Copied from real runs: build-from-review records neither a code review status
nor a reviewed commit. It records how review and repair ended, and its review
report names the commit it approved.
  A  approved as it was
  B  approved after a fix; the last report names the fixed commit
  C  repair was blocked
  D  approved, then another commit was pushed
  E  approved, but the agent recorded no repair status"""
from scenario import *

numbers = A, B, C, D, E = pr_numbers(5)


def finish(n, repair, reviewed, verdict="approved"):
    """A finished build-from-review run, with the fields its agents left."""
    root = create("build-from-review", {
        "gc.kind": "workflow", "gc.formula_name": "build-from-review", "gc.outcome": "pass" if verdict == "approved" else "fail",
        "gc.build.pr_url": url(n), "gc.build.pr_status": "draft_opened", "gc.build.publish_status": "published",
        "gc.build.review_verdict": verdict, **({"gc.build.repair_status": repair} if repair else {})})
    close(create("Finalize continuation result", {"gc.root_bead_id": root, "gc.max_attempts": "3", "gc.outcome": "pass"}))
    folder = f"{RIG}/plans/{root}"
    os.makedirs(folder)
    with open(f"{folder}/review-report.md", "w") as f:
        f.write(f"---\nschema: gc.build.review.v1\nstatus: {verdict}\ntrace:\n  upstream:\n    - path: branch pr-{n}\n"
                f"      hash: \"git:{reviewed}\"\n---\nBase {git('rev-parse', '--short=8', 'origin/main')}.\n")
    set_meta(root, review_report_path=f"{folder}/review-report.md")
    close(root)
    return root


def more(n):
    """Push another commit to pull request n, and return it."""
    git("switch", "-q", "-c", f"more-{n}", "--no-track", heads[n])
    git("commit", "-q", "--allow-empty", "-m", f"more {n}")
    head = git("rev-parse", "HEAD")
    git("push", "-q", "origin", f"HEAD:refs/heads/pr-{n}", f"HEAD:refs/pull/{n}/head")
    git("switch", "-q", "main")
    git("branch", "-D", "-q", f"more-{n}")
    return head


heads = {n: branch(n) for n in numbers}
heads[B] = more(B)
github(*(pull(n, heads[n], draft=True) for n in numbers))
step("0. no build has finished")  # the notice order's first run in a city mails nothing
roots = {A: finish(A, "not_needed", heads[A]), B: finish(B, "approved", heads[B]),
         C: finish(C, "blocked", heads[C], "blocked"), D: finish(D, "approved", heads[D]), E: finish(E, None, heads[E])}
heads[D] = more(D)
github(*(pull(n, heads[n], draft=True) for n in numbers))

s = step("1. every build has finished")
equal("the approved ones are marked ready", [is_draft(n) for n in (A, B)], [False, False])
equal("the others stay drafts", [is_draft(n) for n in (C, D, E)], [True, True, True])
equal("and the order says why", [status(n) for n in (C, D, E)],
      ["draft: review not-approved", "draft: case (head-moved)", "draft: review unknown"])
check("the notices say approved", all(s.mailed("Run finished", "review approved", f"PR #{n} ") for n in (A, B, D)), s.mail)
check("and not approved", s.mailed("Run finished", "review NOT approved", f"PR #{C}"), s.mail)
check("and not finished when nothing was recorded", s.mailed("Run finished", "review not finished", f"PR #{E}"), s.mail)
case = next(c for c in bd_json("list", "--label", "pr-readiness", "--status", "open", "--limit", "0") if f"#{D} " in c["title"])
check("the steward sees the approval", "code review approved" in script("pr-readiness", "--case", case["id"]))
s = step("2. next run")
quiet(s, "nothing more to do")
end()

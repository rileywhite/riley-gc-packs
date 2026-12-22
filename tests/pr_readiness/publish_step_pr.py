"""A build-basic run that records its pull request only on the publish step.

Copied from a real run: the root has no address, the item worktree is on a
detached HEAD, and the publish outcome's text varies between runs.
"""
from scenario import *

A, B, C, D = pr_numbers(4)
heads = {n: branch(n) for n in (A, B, C, D)}


def basic_build(n, outcome, review="pass", closed=True):
    root = create(f"build-basic {n}", {"gc.kind": "workflow", "gc.formula_name": "build-basic", "gc.outcome": "pass"})
    close(create("Finalize build-basic starter review", {"gc.root_bead_id": root, "gc.max_attempts": "3", "gc.outcome": review}))
    close(create("Optionally publish build-basic", {"gc.root_bead_id": root, "gc.step_id": "build-basic.publish",
                 "gc.outcome": "pass", "gc.publish_outcome": outcome, "gc.pr_url": url(n)}))
    if closed:
        close(root)
    return root


approved = basic_build(A, "pr_opened")
item = create("work item")
drain(approved, item)
git("worktree", "add", "-q", "--detach", f"{RIG}/worktrees/{item}", heads[A])
failed = basic_build(B, "pushed", review="fail")
running = basic_build(C, "pr_open", closed=False)
create("a note that names another pull request", {"gc.pr_url": url(D)})
github(*(pull(n, heads[n], draft=n != C) for n in (A, B, C, D)))

step("1. first run")
equal("an approved build's draft is marked ready", is_draft(A), False)
equal("its outcome is recorded on the root", meta(approved, "pr_readiness"), "ready")
equal("its address is recorded on the root", meta(approved, "pr_readiness_pr"), url(A))
equal("a failed review leaves a draft", is_draft(B), True)
equal("and says why", meta(failed, "pr_readiness"), "left a draft: review not-approved")
equal("a running build's early-ready pull request goes back to draft", is_draft(C), True)
equal("a pull request that only an unrelated bead names is left alone", (is_draft(D), status(D)), (True, ""))
s = step("2. next run")
quiet(s, "nothing more to do")
end()

"""A second build works on an open pull request, in the first build's worktree.

Copied from a real run: build-basic records no reviewed commit, but its
review files name it. The second build names the pull request only on its
publish step, and its work item records the worktree it uses.
  A  the first build's draft conflicts with main; the second build merges main
  B  already ready when a second build starts in its worktree
  C  a commit was pushed after the review
  D  the review files name the head by a short commit id
  E  the build left no review files"""
from scenario import *

numbers = A, B, C, D, E = pr_numbers(5)


def commit(n, file, text):
    """Add a commit to pull request n in its worktree, push it, and return it."""
    path = f"{RIG}/worktrees/{items[n]}"
    with open(f"{path}/{file}", "w") as f:
        f.write(text)
    must("git", "add", file, cwd=path)
    must("git", "commit", "-q", "-m", f"change {file}", cwd=path)
    return push(n)


def push(n):
    path = f"{RIG}/worktrees/{items[n]}"
    must("git", "push", "-q", "origin", f"HEAD:refs/heads/pr-{n}", f"HEAD:refs/pull/{n}/head", cwd=path)
    return must("git", "rev-parse", "HEAD", cwd=path)


def start(n, worktree=None):
    """A running build-basic run with one work item."""
    root = create(f"build-basic {n}", {"gc.kind": "workflow", "gc.formula_name": "build-basic", "gc.outcome": "pass"})
    item = create(f"work item for {n}")
    bd("update", item, "--set-metadata", f"work_dir={RIG}/worktrees/{worktree or item}", rig="t")
    drain(root, item)
    return root, item


def finish(root, n, reviewed=None):
    close(create("Finalize build-basic starter review", {"gc.root_bead_id": root, "gc.max_attempts": "3", "gc.outcome": "pass"}))
    close(create("Optionally publish build-basic", {"gc.root_bead_id": root, "gc.outcome": "pass",
                 "gc.publish_outcome": "published", "gc.pr_url": url(n)}))
    if reviewed:
        review_files(root, reviewed)
    close(root)


def cases(n):
    return [c for c in bd_json("list", "--label", "pr-readiness", "--status", "open", "--limit", "0") if f"#{n} " in c["title"]]


items, first, heads = {}, {}, {}
for n in numbers:
    heads[n] = branch(n)
    first[n], items[n] = start(n)
    git("worktree", "add", "-q", "-b", f"pr-{n}", f"{RIG}/worktrees/{items[n]}", heads[n])
finish(first[A], A, heads[A])
finish(first[B], B, heads[B])
finish(first[C], C, heads[C])
finish(first[D], D, heads[D][:8])
finish(first[E], E)
heads[C] = commit(C, f"late-{C}.txt", "late\n")
git("fetch", "-q", "origin")
git("merge", "-q", "--ff-only", "origin/main")  # an earlier scenario can have moved it
with open(f"{RIG}/pr-{A}.txt", "w") as f:  # main gets another version of A's file
    f.write("main\n")
git("add", f"pr-{A}.txt")
git("commit", "-q", "-m", "a change that conflicts with A")
git("push", "-q", "origin", "main")
github(*(pull(n, heads[n], draft=True) for n in numbers))

step("1. every first build has finished")
equal("the reviewed heads are marked ready", [is_draft(n) for n in (B, D)], [False, False])
equal("a build with no review files is not held back", is_draft(E), False)
equal("a conflict and an unreviewed commit leave drafts", [is_draft(n) for n in (A, C)], [True, True])
equal("each has a case", [[c["metadata"]["house.pr_readiness.kinds"] for c in cases(n)] for n in (A, C)],
      [["conflicts-with-main"], ["head-moved"]])
evidence = "".join(script("pr-readiness", "--case", c["id"]) for c in cases(C))
check("the steward sees the commit that was not reviewed", f"change late-{C}.txt" in evidence.partition("## Commits after the reviewed commit")[2],
      evidence[:1500])

second = {n: start(n, worktree=items[n])[0] for n in (A, B)}
path = f"{RIG}/worktrees/{items[A]}"
run("git", "merge", "-q", "main", cwd=path)
heads[A] = commit(A, f"pr-{A}.txt", "both\n")
update(A, headRefOid=heads[A])
step("2. second builds run on two of them, and one has pushed its merge")
equal("the draft that no longer conflicts is not marked ready", (is_draft(A), status(A)), (True, "draft, build running"))
equal("the ready one goes back to draft", is_draft(B), True)
check("and its second build says why", "still running" in (meta(second[B], "pr_draft_reason") or ""), meta(second[B], "pr_draft_reason"))
s = step("3. next run")
quiet(s, "nothing more to do")

finish(second[A], A, heads[A])
close(second[B])  # it stopped without a review or a pull request
heads[B] = commit(B, f"more-{B}.txt", "more\n")
update(B, headRefOid=heads[B])
step("4. the second builds have ended")
equal("the reviewed one is marked ready", (is_draft(A), meta(second[A], "pr_readiness")), (False, "ready"))
equal("the one whose build was not reviewed stays a draft", is_draft(B), True)
end()

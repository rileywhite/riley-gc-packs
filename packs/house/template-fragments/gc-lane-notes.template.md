{{ define "gc-lane-notes" }}
## Working in a Gas City lane

Rules learned from earlier runs. Items marked ERRATA work around a known
defect; [ERRATA.md](https://github.com/rileywhite/riley-gc-packs/blob/main/ERRATA.md)
in riley-gc-packs says which.

**`gc claim` can hand you a workflow root (ERRATA 2).** Check `gc.kind` in
the claim result first. If it is `workflow` or `scope`, you hold a latch, not
work:
- Do not run, close or drain it, and do not go after its steps yourself. Its
  finalize step closes it; closing it early ends the workflow.
- End the turn. The claim may hand you the same root again after a restart
  until its steps finish. That is expected and already known: do not comment
  on it or file a bug.

**Do not end a turn to wait for a background job.** Ending the turn ends your
session; the next turn is a fresh restart and the job is gone. Run long
commands in the foreground with a timeout, and split large test suites into
filtered runs that each fit.

**Item worktrees start bare (ERRATA 3).** Under the default `separate` drain
policy, each work item runs in its own `worktrees/<item id>`, detached at the
fetched tip of `origin/<default branch>`. `gc-plans/` and `worktrees/` are
gitignored, so a worktree has neither. Write and read build artifacts by
absolute path, not a relative `gc-plans/...` path. When a lane's artifact
seems missing, look under `worktrees/<item id>/gc-plans/` before saying so.

**`gc bd` output.**
- `gc bd ... --json` writes a status line on stderr. Send stderr to
  `/dev/null` before `jq`, or the parse fails and looks like the command did.
- `gc bd show --json` returns an array; `gc bd create --json` returns an
  object. Read the id with `jq 'if type=="array" then .[0] else . end | .id'`.
- `gc bd create --metadata @file.json` is refused; pass the JSON inline with
  `--metadata "$(cat file.json)"`.
- When a `gc bd` command seems to fail silently, print its raw output before
  retrying: some errors arrive as JSON on stdout.

**Check how a workflow runs before you say so.** Before a claim about how a
stage runs, read the workflow root's `gc.var.*` values and follow `extends`
and `condition` in the formula files to the step's own description.
{{ end }}

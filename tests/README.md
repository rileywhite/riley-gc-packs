# Tests

These scenarios run the house pack's orders in a scratch city, and check what
they do. They cover `pr-readiness`, `notify-mayor-on-workflow-result` and
`notify-mayor-on-main-failure`. Run them before you merge a change to behavior.

## Run them

```bash
tests/run.py
```

This takes 10 to 20 minutes. To save time while you work, name the scenarios
you need:

```bash
tests/run.py merge_queue shared_failure
```

`tests/run.py --list` lists them.

- **You need** `gc`, `bd`, `dolt`, `git` and `jq` on `PATH`. The first run
  downloads the packs that these packs import. No GitHub account, coding
  agent or running city is needed.
- **Your own cities are safe.** Each run makes new scratch cities in your
  temporary directory, ignores any city named in your environment, and stops
  only its own Dolt servers. It never starts the cities.
- **The scratch cities use single storage,** as these packs require. See
  [Known gap: split storage](../CONTRIBUTING.md#known-gap-split-storage).
- **When a scenario fails,** the run prints the failed checks and keeps the
  scratch cities, with a log for each scenario. Delete that directory when you
  are done. `--keep` keeps it when everything passes.
- **`--jobs`** sets how many scratch cities run at once (default 3).

## What is real and what is not

| Part | In a scenario |
|---|---|
| `gc`, `bd`, Dolt, git, the packs' scripts | Real |
| GitHub | [bin/gh](bin/gh), a strict stand-in for `gh` |
| Agents | None run. A scenario writes the records an agent would leave. gc's sessions are its own fake (`GC_SESSION=fake`), and [bin/claude](bin/claude) stops a real one at once. |

## Scenarios

| Scenario | What it covers |
|---|---|
| `auto_merge` | Auto-merge without a merge queue: skipped checks, and refusals by GitHub |
| `city_storage` | The `gc doctor` check for the city's storage layout |
| `check_failure` | A failed check, its investigation, a fix that replaces the pull request, and a billing pause |
| `fix_from_main` | A fix built from main, which must not close the pull request it fixes |
| `fold_investigations` | Separate investigations of one failure, left by older releases |
| `keep_build_input` | A build that gc would close once its coding tasks close, before its review (ERRATA 6) |
| `main_failure` | The mail about a workflow that starts failing on the default branch |
| `merge_queue` | Joining a merge queue, and each way of leaving it |
| `publish_step_pr` | A build that names its pull request only on its publish step, under any of the keys agents use |
| `release_after_fix` | Pull requests that waited for a shared fix: rebase, new runs, earlier decisions |
| `repair_status` | Builds, such as `build-from-review`, that record their review's result as a repair status |
| `required_checks` | "Checks passed" waits for the required check's new run |
| `second_build` | A second build on an open pull request, and commits that no review covers |
| `shared_failure` | Several pull requests with the same failure, and the hold on the queue |
| `stale_billing` | An old billing failure is re-run; a new one pauses the checks |

## Add or change a scenario

Each file in [scenarios/](scenarios) is one scenario. It imports the
helpers in [scenario.py](scenario.py), sets up GitHub and the city's records,
calls `step()` to run the orders once, and checks the result with `equal()`
and `check()`. It ends with `end()`.

- **Copy real records.** Before you write a bead or a `gh` answer, look at what
  the real `gc` or `gh` produces. Several defects got through because a
  scenario's records did not match the real ones.
- **See it fail first.** Run a new scenario against the pack without your fix.
- **Keep project details out.** This repository is public. Use `example/app`
  and made-up names.
- **Teach `bin/gh` new commands with care.** It refuses any command or field it
  does not know, and the scenario then fails. Add one only after you check the
  real output and exit code.

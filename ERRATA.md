# Errata: workarounds in these packs

These packs work around some defects in software they don't own: Gas City
(`gc`), the upstream gascity-packs, and Claude Code. Each workaround below
names the defect, where the workaround lives, the upstream issue to watch, and
when to remove it.

**Goal:** remove each workaround once upstream fixes the defect, so the packs
carry only their own policy.

Defects fixed by changing upstream gascity-packs files are not listed here.
Those fixes live in the fork
[rileywhite/gascity-packs](https://github.com/rileywhite/gascity-packs), which
has its own [ERRATA.md](https://github.com/rileywhite/gascity-packs/blob/fork-fixes/ERRATA.md).
See [CONTRIBUTING.md](CONTRIBUTING.md#errata) for when an entry belongs here.

## Workarounds

| # | Defect | Upstream | Workaround | Since |
|---|---|---|---|---|
| 1 | Plan-review setup never writes the `<review-context>` block, so three plan reviewers get no `Document type:` or `Origin:` | [gascity-packs#685](https://github.com/gastownhall/gascity-packs/issues/685) (closed 2026-12-08, no change landed) | compound-engineering fragment `ce-plan-review-context` | 0.15.0 |
| 2 | `gc claim` can hand a worker a graph.v2 workflow root (a latch) instead of a ready step | [gascity#7436](https://github.com/gastownhall/gascity/issues/7436), [gascity#6461](https://github.com/gastownhall/gascity/issues/6461) (both open) | house fragment `gc-lane-notes` | 0.25.0 |
| 3 | Build artifacts use relative `gc-plans/...` paths, but item worktrees have no `gc-plans/`, so some lanes write their artifacts inside the item worktree | [gascity-packs#700](https://github.com/gastownhall/gascity-packs/issues/700) (open) | house fragment `gc-lane-notes` | 0.25.0 |
| 4 | The review-fix step (`apply-review-findings`) names no case for "the report asked for changes and every required fix is applied" | [gascity-packs#701](https://github.com/gastownhall/gascity-packs/issues/701) (open) | compound-engineering fragment `ce-review-loop-notes` | 0.25.0 |
| 5 | On a re-run, the previous run's artifacts sit at the paths the new run records, and the artifact check accepts them | [gascity-packs#702](https://github.com/gastownhall/gascity-packs/issues/702) (open) | compound-engineering fragment `ce-review-loop-notes` | 0.25.0 |

### 1. Plan reviewers get their review context

- **Symptom:** the coherence, feasibility and scope-guardian plan reviewers
  read `Document type:` and `Origin:` from a `<review-context>` block that the
  plan-review setup step never writes.
- **Workaround:** the `ce-plan-review-context` fragment, appended to those
  three agents, supplies both values during plan review only.
- **Remove when:** a gascity-packs commit the fork is based on writes the
  block. Remove the fragment and its three patch entries.

### 2. A worker leaves a claimed workflow root alone

- **Symptom:** a worker's claim returns a bead with `gc.kind=workflow` or
  `scope`. Running or closing it ends the workflow early; holding it leaves
  the real step waiting for another session.
- **Workaround:** `gc-lane-notes` tells workers to check `gc.kind`, leave a
  latch alone and end the turn, without commenting or filing a bug.
- **Remove when:** the cities run a gc release in which the claim skips
  workflow and scope beads. Remove that paragraph from `gc-lane-notes`.

### 3. Artifacts by absolute path

- **Symptom:** under the `separate` drain policy each item runs in
  `worktrees/<item id>`, detached at the default branch. `gc-plans/` and
  `worktrees/` are gitignored, so the worktree has neither. A lane that writes
  to a relative `gc-plans/...` path puts its artifact inside the worktree,
  where the synthesizer does not look.
- **Workaround:** `gc-lane-notes` tells workers to use absolute artifact paths,
  and to look under `worktrees/<item id>/gc-plans/` before calling a lane's
  artifact missing.
- **Remove when:** upstream fixes #700, so lanes write under the rig root.
  Remove that paragraph from `gc-lane-notes`.

### 4. The fix step's missing case

- **Symptom:** after applying every required fix, the fix step has no stated
  verdict. Workers close `iterate`, which is right, but by their own reasoning
  each time.
- **Workaround:** `ce-review-loop-notes` states the case: close `iterate` and
  `draft`, unless the report itself allows approval; name the commit the next
  round reviews.
- **Remove when:** upstream fixes #701, so `apply-review-findings` names the
  case. Remove that section from `ce-review-loop-notes`.

### 5. Re-runs and stale artifacts

- **Symptom:** a build run again for the same work finds the previous run's
  artifacts at its own paths. The artifact check validates the schema, not
  which run wrote the file, so a step can pass on the old file.
- **Workaround:** `ce-review-loop-notes` tells the implement and fix steps to
  always write their own summary, and the plan-review synthesizer to compare a
  re-run's artifacts with the previous run's.
- **Remove when:** upstream fixes #702, so the artifact check rejects another
  run's file. Remove that section from `ce-review-loop-notes`.

## How to remove a workaround

1. Confirm the fix is in what the cities run: a gc release, or the
   gascity-packs commit the fork is pinned to.
2. Remove the workaround and its patch entries, and the entry here.
3. Release as a behavioral change (see [CONTRIBUTING.md](CONTRIBUTING.md)).

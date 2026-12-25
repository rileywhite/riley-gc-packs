# compound-engineering

This pack adds [Every Inc.'s Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin)
build workflow, `compound-build`, to a city. Compared with gascity's
`build-basic`, it adds three things:

- four reviewers check the plan before any code exists;
- up to 17 specialist review lanes check the code;
- a final step records what the build learned, so later builds can use it.

The pack wraps gascity-packs'
[compound-engineering](https://github.com/gastownhall/gascity-packs/tree/main/compound-engineering)
pack and gives each of its 28 `ce-*` agents a tier, an effort level and the
house rules. For now it takes that pack from a fork that fixes where the
formulas find their check scripts (see [Upstream fix](#upstream-fix)).
Nothing else about the formulas changes. The upstream README has the full
stage map and every launch variable.

## Install

This pack needs `gc`, `bd` and `house` too. `house` defines what the tier
names mean, and the compound formulas send some of their work to gc's worker
roles.

1. Add this to your city's `pack.toml`:

   ```toml
   [imports.compound-engineering]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/compound-engineering"
   version = "0.33.0"
   ```

2. Run `gc import install`.

That is all a city needs. The house mayor triages every piece of work and
sends complex or risky work to `compound-build` (see [house](../house)).

**Use the import name `compound-engineering`, exactly.** The upstream formulas
route the planner, the implementer and every review lane to
`compound-engineering.ce-*` by name. Under any other name, `ce` included, all
28 routes point at agents that don't exist.

**Don't also import `gascity/roles` yourself**, even though upstream's README
tells you to add it at rig scope. With these packs that would create a second,
untiered copy of every worker role. See
[One gascity, one set of roles](#one-gascity-one-set-of-roles).

## Run a build by hand

The mayor normally launches builds. To launch one yourself, create a bead,
then start the workflow on it from the rig:

```bash
gc bd create "Add rate limiting to the public API"
gc sling gc.run-operator <bead-id> --on compound-build --var artifact_root=gc-plans/rate-limiting/build
```

## Agent tiers

[house](../house) explains the tier names. A compound build runs up to 17
review lanes per pass and up to 8 passes, so effort matters as much as the
tier here.

| Agent | Role | Tier | Effort |
|---|---|---|---|
| ce-brainstorm | requirements, interactive | principal | medium |
| ce-plan | planning, interactive | principal | high |
| ce-architecture-strategist | plan review: architecture | principal | high |
| ce-coherence-reviewer | plan review | engineer | high |
| ce-feasibility-reviewer | plan review | engineer | high |
| ce-scope-guardian-reviewer | plan review | engineer | high |
| ce-correctness-reviewer | defect lane, always on | engineer | high |
| ce-testing-reviewer | defect lane, always on | engineer | high |
| ce-security-reviewer | defect lane | engineer | high |
| ce-reliability-reviewer | defect lane | engineer | high |
| ce-performance-reviewer | defect lane | engineer | high |
| ce-data-migration-reviewer | defect lane | engineer | high |
| ce-api-contract-reviewer | defect lane | engineer | high |
| ce-adversarial-reviewer | defect lane | engineer | high |
| ce-julik-frontend-races-reviewer | defect lane | engineer | high |
| ce-swift-ios-reviewer | defect lane | engineer | high |
| ce-deployment-verification-agent | defect lane | engineer | high |
| ce-maintainability-reviewer | design-quality lane, always on | engineer | medium |
| ce-agent-native-reviewer | design-quality lane, always on | engineer | medium |
| ce-plan-review-synthesizer | synthesis | engineer | medium |
| ce-code-review-synthesizer | synthesis | engineer | medium |
| ce-pr-comment-resolver | resolution | engineer | medium |
| ce-compound | records what the build learned | engineer | medium |
| ce-project-standards-reviewer | checks written conventions, always on | operator | medium |
| ce-previous-comments-reviewer | checks earlier comments | operator | medium |
| ce-code-review-selector | chooses which optional lanes run | operator | medium |
| ce-learnings-researcher | retrieves past findings | operator | medium |
| ce-work | implementation, applies review fixes | operator | xhigh |

Why some agents sit where they do:

- **The planner, brainstormer and architecture strategist are principals.**
  They decide what gets built and how it is structured. They run once per
  build or once per plan-review pass, which keeps the top tier affordable.
- **The brainstormer runs at medium effort.** In interactive mode it asks you
  questions. Top-tier models think longer per turn and take more initiative,
  so medium keeps the pauses short and the questions on what you asked.
- **The planner runs at high effort,** although it can also ask you questions
  in interactive mode. Plan review mostly keeps its design and sends back
  details, such as a missed file or a wrong claim about the code. Each time,
  the whole review panel runs again, so more care in the plan can save a pass.
  The scope guardian reviews every plan for scope creep.
- **ce-work matches gc's implementation worker:** an operator at `xhigh`.
  The plan and every review lane above it are engineers or principals, so it
  builds work that is already defined and is checked afterwards.
- **Review lanes are split by kind, not by cost.** Defect lanes and
  design-quality lanes are engineers, because both need judgment.
  Design-quality lanes run at medium, because a miss costs design debt rather
  than a bug. Lanes that check the change against something already written
  down, such as project conventions or earlier comments, are operators.
- **The selector is an operator, not a custodian.** Upstream calls it a cheap
  gate, but a wrong skip silently drops a lane such as security.

`ce-work` and `ce-pr-comment-resolver`, which can open pull requests, also
get the house pack's `draft-prs` rule: open pull requests as drafts and leave
marking them ready to the house `pr-readiness` order. See
[Draft pull requests and readiness](../house#draft-pull-requests-and-readiness).

To change an agent for your city, patch it from `city.toml` by its full name,
for example `compound-engineering.ce-security-reviewer`.
[house: Change one agent from your city.toml](../house#change-one-agent-from-your-citytoml)
shows how.

## One gascity, one set of roles

This section is for whoever maintains the pins.

Upstream compound-engineering imports gascity itself, by a relative path, so
its gascity is whatever commit this pack pins. That pin matches the gascity
commit in the `gc` pack (`1271e85` on the fork), so the city has only one
gascity. **Always move the `gc` and `compound-engineering` pins together.**

The compound formulas also send work to five of gc's worker roles:
`run-operator`, `publisher`, `task-decomposer`, `implementation-reviewer` and
`review-synthesizer`. Upstream compound-engineering brings gascity's formulas
but none of its agents, so those roles come only from the `gc` pack, with its
tiers. A test city confirmed that each route lands on exactly one agent, with
the `gc` pack's tier and effort.

## Plan-review context workaround

This section is for whoever maintains the pack.

**The problem.** Three plan reviewers, `ce-coherence-reviewer`,
`ce-feasibility-reviewer` and `ce-scope-guardian-reviewer`, calibrate their
review from two values in a `<review-context>` block:

- `Document type:`, which is `requirements` or `plan`;
- `Origin:`, the plan's `origin:` frontmatter, or `none`.

In Every Inc.'s plugin, the step that launches the reviewers writes that
block. Upstream compound-engineering's plan-review setup step does not, so the
reviewers start without either value. Reported upstream as
[gastownhall/gascity-packs#685](https://github.com/gastownhall/gascity-packs/issues/685).

**The workaround.** This pack appends its `ce-plan-review-context` fragment
(in `template-fragments/`) to those three reviewers. During plan review it
tells them to use `Document type: plan`, and to read `Origin:` from the plan's
`origin:` frontmatter. If the context file ever does contain the block, they
use the block instead. The fragment applies only to plan review, because
`ce-coherence-reviewer` also runs the gap-analysis lane in code review.

**When upstream fixes #685:**

1. Check that the fixed setup step writes both values into the plan-review
   context file.
2. Remove `ce-plan-review-context` from the three patches in `pack.toml`, and
   delete the fragment file and the note above those patches.
3. Remove this section. Bump every pack's version together and tag the
   release.

This is ERRATA 1 in the repository's [ERRATA.md](../../ERRATA.md).

### Review-loop notes

`ce-work`, which runs the review-fix step, and the plan-review and code-review
synthesizers append this pack's `ce-review-loop-notes` fragment. It covers two
defects listed in [ERRATA.md](../../ERRATA.md):

- **ERRATA 4:** the review-fix step names no verdict for "every required fix
  applied". The fragment says to close `iterate` unless the report itself
  allows approval, and to name the commit the next round reviews.
- **ERRATA 5:** on a re-run, the previous run's artifacts can pass the
  artifact check. The fragment says to always write a fresh summary, and has
  the plan-review synthesizer compare a re-run's artifacts with the previous
  run's.

## Upstream fix

This section is for whoever maintains the pins.

**The problem.** Upstream compound-engineering (gascity-packs `0f07496`) points
every check gate in its formulas at `.gc/scripts/checks/<name>.sh`. Nothing
fills that directory in a running city, so each gate fails with a hard
`control_dispatch_error`. Linking `.gc/scripts` into the pack cache does not
work either: the dispatcher quarantines the review and plan-review loops with
"symlink target outside containment". The security, reliability and
adversarial lanes and the review synthesis then never run, and finalize fails
three times.

**The fix.** The fork moves those 12 paths to the form
`../assets/scripts/checks/<name>.sh`. gc 1.5.1 resolves that form
(gascity#3834) to the scripts in the gascity pack this pack imports, the same
way upstream's gascity formulas already work. The fork also rewrites the 21
prompt lines that sent agents to `.gc/scripts`, and adds a test that guards
against the old form.

| | |
|---|---|
| Fork | [rileywhite/gascity-packs](https://github.com/rileywhite/gascity-packs), branch `fork-fixes` (called `compound-check-asset-paths` before 0.18.0) |
| Commit | `1271e85`: upstream main `0f07496` plus this fix (`b7318e5`, which touches only `compound-engineering/` and `tests/`) and five more (below) |
| Pinned by | this pack's `compound-engineering` import, and the `gc` pack's `gc` and `roles` imports |
| Upstream work | Issue [gascity-packs#675](https://github.com/gastownhall/gascity-packs/issues/675), fixed by [#676](https://github.com/gastownhall/gascity-packs/pull/676) (open). Related: [#149](https://github.com/gastownhall/gascity-packs/pull/149) (a draft of the same change across every pack, in conflict since August) and [#169](https://github.com/gastownhall/gascity-packs/pull/169) (gascity only) |
| Tracked in | the fork's [ERRATA.md](https://github.com/rileywhite/gascity-packs/blob/fork-fixes/ERRATA.md) |

**The other fork fixes.** ERRATA.md says when to drop each one.

- **Bash 3.2 gate.** Upstream PR
  [#445](https://github.com/gastownhall/gascity-packs/pull/445) lets gascity's
  implementation-review gate run on macOS Bash 3.2
  ([#521](https://github.com/gastownhall/gascity-packs/issues/521)). It changes
  one gascity script and nothing in compound-engineering.
- **Skipped conditional reviewers.** When the reviewer manifest skips a
  conditional lane, its gate now force-closes the paired reviewer
  (`gc bd close --force`, `gc.outcome=skipped`) before closing itself.
  Without `--force`, bd refuses the close, because the reviewer is still
  blocked by the gate's scope check. The gate then fails and the round loses
  synthesis and the fix step
  ([#686](https://github.com/gastownhall/gascity-packs/issues/686), no
  upstream fix yet). It changes the gate prompt and the
  `ce-code-review-selector` prompt.
- **One commit per review round.** Setup and reviewer selection now run at
  the start of every code-review round instead of once before the loop. Each
  round pins the worktree's commit (`gc.build.code_review_head`), every lane
  records the commit it reviewed, and synthesis won't approve a round whose
  lanes reviewed different commits. Before this, rounds after a fix read a
  context naming the old commit and kept round 1's reviewer selection
  ([#687](https://github.com/gastownhall/gascity-packs/issues/687), no
  upstream fix yet). Each later round adds a setup session and a selector
  session.
- **Synthesizer coverage.** The code-review synthesizer is told that every id
  under `trace.upstream[].ids` needs a coverage row, that inputs holding no
  findings take no ids, and to run the validator on its report before
  closing. Before, second-round reports failed the finalize step's artifact
  check ([#698](https://github.com/gastownhall/gascity-packs/issues/698),
  filed upstream, fixed only in the fork).
- **Summary path on the workflow root.** The `compound-work` and
  `compound-work-item` implement prompts record the summary path on the
  workflow root, where `build-artifact-valid.sh` reads it. Before, they named
  the step and the source anchor, and the check failed
  ([#699](https://github.com/gastownhall/gascity-packs/issues/699), filed
  upstream, fixed only in the fork).

**When upstream has a fix**, drop that fix from the fork as ERRATA.md
describes, then move all three pins to the new fork commit together.

**When ERRATA.md lists no fixes**, meaning a gascity-packs commit whose
`compound-engineering/formulas` contain no `.gc/scripts/checks`, whose
implementation-review gate runs on Bash 3.2, whose conditional gates can
skip a reviewer, whose code-review rounds each review the current commit, and
whose synthesizer and implement prompts carry fixes 5 and 6:

1. Point all three imports back at
   `https://github.com/gastownhall/gascity-packs/tree/main/...` with
   `version = "sha:<that commit>"`: `compound-engineering` here, and `gc` and
   `roles` in the `gc` pack. Move them together.
2. Check what else that commit changes in `gascity/` and
   `compound-engineering/`, and note it in the pin comments, as earlier pin
   moves did.
3. Remove this section and the fork notes in both `pack.toml` files. Bump
   every pack's version together and tag the release.
4. In each city, run `gc import upgrade`. Then confirm that
   `gc formula show compound-code-review --json` resolves every check under the
   gascity pack's `assets/scripts/checks/`. Delete any rig-local `.gc/scripts`
   workaround a city may have added.
5. Archive the fork.

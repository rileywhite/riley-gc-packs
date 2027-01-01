# house

The house pack holds what every city shares:

- **Capability tiers:** four tier names that the other packs assign to their
  agents, and the model each name means on Claude, Codex and Gemini. No agent
  names a model, so the same packs run on any of the three providers.
- **The mayor:** `house.mayor`, which triages incoming work and launches
  builds.
- **Draft pull requests:** builds open pull requests as drafts, and an order
  marks each one ready once its build is done, so a pull request runs its
  checks once. The `house.pr-steward` agent settles the unclear cases.
- **House rules:** instructions every agent gets, such as writing in plain
  language.
- **Notices and maintenance orders:** they tell the mayor when a run finishes
  or a workflow starts failing on the default branch, delete old workflow
  steps, and keep Dolt backups from growing.

It imports no other pack. [`gc`](../gc), [`bd`](../bd) and
[`compound-engineering`](../compound-engineering) each set their own agents'
tiers, using the names defined here.

## Install

1. Add the imports to your city's `pack.toml`:

   ```toml
   [imports.gc]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/gc"
   version = "0.36.1"

   [imports.bd]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/bd"
   version = "0.36.1"

   [imports.house]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/house"
   version = "0.36.1"
   ```

2. Run `gc import install`.
3. Set your provider in `city.toml`, as described in
   [What still belongs in your city.toml](#what-still-belongs-in-your-citytoml).
4. Add each repository with `gc rig add <path>`. The worker agents attach to
   each rig automatically.

## Use these import names

The import name becomes the prefix on every agent a pack adds, so these names
matter:

- **`gc`:** the public gascity pack is written against this name. Its README
  installs it with `gc import add --name gc`, its skills appear as
  `gc.<skill>`, and `gc doctor` checks for it.
- **`bd`:** the name `gc init` writes for its bundled beads pack.
- **`house`:** this pack's own name, so its mayor is `house.mayor`.

## Capability tiers

Each agent picks a tier, and each provider maps the tier to one of its
models. The tier names the kind of agent, so you place a new agent by asking
what kind of agent it is, not how big a model it needs. Models are current as
of 2026-12-21.

| Tier | For agents that | Claude | Codex | Gemini |
|---|---|---|---|---|
| principal | set the direction everything downstream builds on | claude-fable-5-2 | gpt-6.3-astra | gemini-3.1-pro-preview |
| engineer | plan and review the work | claude-opus-5-6 | gpt-6.2-sol | gemini-3.8-flash |
| operator | carry out defined work | claude-sonnet-5-6 | gpt-6.1-terra | gemini-3.8-flash |
| custodian | keep things running unattended | claude-haiku-5-5 | gpt-6-luna | gemini-3.5-flash-lite |

An agent with no tier set gets the provider default: `operator` at medium
effort.

### Who is a principal

A principal is an agent whose output everything downstream implements, and
which runs rarely, typically once per build. Both conditions matter. The
first makes its mistakes the most expensive in the pipeline. The second keeps
the top tier affordable.

Principals that work with a person in the loop run at medium effort, not
high. Top-tier models think longer per turn and take more initiative. In a
conversation that means long pauses before each question, and a tendency to
wander past what was asked. Anthropic notes that lower effort on its top tier
often beats earlier models at their highest effort.

### Effort

Effort uses one set of levels on every provider: `low`, `medium`, `high`,
`xhigh` and `max`.

| Provider | What effort does |
|---|---|
| Claude Code | Every level maps to a real setting. |
| Codex | Every level maps to a real setting. Codex used to treat `max` as `xhigh`, but `max` is now a real level on every GPT-6 model. |
| Gemini CLI | Nothing. Gemini CLI sets its thinking level only in `settings.json` model configs, not per run. The option is still declared, so a portable agent config loads under Gemini. |

Codex also offers `ultra`, above `max`. These packs leave it out. Ultra splits
the work across subagents rather than reasoning harder, Luna rejects it, and
neither other provider has an equivalent, so an agent config set to `ultra`
would break on the others.

### Provider notes

- **Claude Code version:** the engineer and operator tiers, Opus 5.6 and
  Sonnet 5.6, need Claude Code 2.1.354 or later.
- **Codex CLI version:** principal, GPT-6.3 Astra, needs Codex CLI 0.177.2 or
  later, the first release that lists it. Engineer, GPT-6.2 Sol, needs
  0.171.0 or later. Operator, GPT-6.1 Terra, needs 0.159.0 or later. OpenAI
  positions Terra for writing, visual understanding and computer use rather
  than coding.
- **Gemini 4 is not offered.** These packs use only models that Gemini CLI
  documents, and it documents no Gemini 4 model. Its changelog says it "has
  not been optimized for Gemini 4 Argon" and points users to Antigravity.
  Google has since deprecated Argon in favour of Gemini 4 Carbon, which Gemini
  CLI does not document either. So principal falls back to 3.1 Pro, which is
  still a preview. Revisit this once Gemini CLI documents a Gemini 4 model.
- **On Gemini, engineer and operator behave the same.** Both use the same
  model, and effort does nothing there, so moving an agent between those two
  tiers changes nothing under Gemini.
- **No fast-mode option.** Claude Code and Codex each have a fast mode, but
  neither covers every tier, and Gemini CLI has none. See the table below.

The packs leave out a portable speed option because it would do nothing on
Gemini and on Claude's engineer, operator and custodian tiers. Fast mode also
costs more on both providers that have it, so turn it on in a provider's own
settings only where you want to pay for speed.

| Provider | How to turn fast mode on | Tiers it covers |
|---|---|---|
| Claude Code | `"fastMode": true` in its settings, or `/fast` in a session | principal only (Fable 5.2 needs `/fast` in the session as well); Opus 5.6 runs at standard speed |
| Codex | `service_tier = "fast"` in `config.toml`, or `/fast` in a session | all four, with ChatGPT sign-in only |
| Gemini CLI | No fast mode | None |

### Pin an exact model

Each provider also offers the models its tiers use as choices of their own,
so a city can pin an exact model instead of a tier. Only models the tiers use
today are listed. Superseded and retired models are left out on purpose.

The tier names before 0.7.0, `frontier`, `deep`, `standard` and `light`, were
removed in 0.10.0. If a city patch still uses one, rename it to `principal`,
`engineer`, `operator` or `custodian` respectively.

## What you get

| Agent | From | Scope | Tier | Effort |
|---|---|---|---|---|
| requirements-planner | gc | rig | principal | medium |
| design-author | gc | rig | principal | high |
| mayor | house | city | engineer | high |
| pr-steward | house | city | operator | medium |
| check-investigator | house | city | operator | medium |
| task-decomposer | gc | rig | engineer | high |
| design-implementation-reviewer | gc | rig | engineer | high |
| design-test-risk-reviewer | gc | rig | engineer | high |
| implementation-reviewer | gc | rig | engineer | high |
| gap-analyst | gc | rig | engineer | high |
| quality-judge | gc | rig | engineer | high |
| review-synthesizer | gc | rig | engineer | medium |
| implementation-worker | gc | rig | operator | xhigh |
| control-dispatcher | gc | both | operator | low |
| run-operator | gc | rig | operator | low |
| publisher | gc | rig | operator | low |
| issue-triager | gc | rig | operator | medium |
| feature-refiner | gc | rig | operator | medium |
| dog | bd | city | custodian | low |

A city that also imports `compound-engineering` gets its 28 `ce-*` agents
too. They are tiered the same way, and
[its README](../compound-engineering/README.md) has the full table.

Why some agents sit where they do:

- **The requirements planner and design author are principals.** Each runs
  once per build, and the whole build implements what they decide. The planner
  runs at medium effort because it works with a person in the loop.
- **The mayor is an engineer.** It matters a great deal, but it runs
  continuously, so the top tier's price would land on the largest cost.
- **The implementation worker is an operator at `xhigh` effort.** Engineers
  plan and decompose each item before it starts and review every change
  after, so the worker builds defined work. It is also the highest-volume
  agent, so its tier sets most of a city's cost.
- **`gap-analyst` and `quality-judge` are engineers, not operators.** Finding
  what is missing is harder than checking what is there, and the quality gate
  fails when it is unsure.
- **`review-synthesizer` is an engineer at medium effort.** It combines
  verdicts the reviewers have already reasoned out.
- **The pr-steward is an operator at medium effort.** It sees only the cases
  the readiness order cannot decide, each arrives with its evidence prepared,
  and when it is unsure it holds or asks the mayor instead of thinking longer.

## Plain language for documents people read

Every agent is told to write documents people read in plain language, as
ISO 24495-1:2023 (Plain language, Part 1: Governing principles and
guidelines) defines it.

- **Covered:** READMEs, runbooks, docs, decision records, setup and deploy
  guides, pull request descriptions, and interface or error text.
- **Not covered:** code comments, and files that machines read, such as config
  and test fixtures.
- **Existing documents:** when an agent changes one, it brings the parts it
  touches up to the standard.

The rule is written once, in `template-fragments/plain-language.template.md`,
and reaches agents in two ways:

| Agents | How they get it |
|---|---|
| the mayor | this pack's `[agent_defaults]` |
| every agent in `gc`, `bd` and `compound-engineering` | `append_fragments` in that agent's patch in its pack |

Two kinds of agent do not get it:

- `gc.control-dispatcher` runs a script and has no prompt.
- gc's built-in `claude`, `codex` and `gemini` fallback workers cannot be
  patched from a pack. A city that uses them needs its own
  `[agent_defaults] append_fragments = ["plain-language"]`.

## Rules for working in a Gas City lane

The `gc-lane-notes` fragment (`template-fragments/gc-lane-notes.template.md`)
gives workers rules that earlier runs learned the hard way:

- what to do when `gc claim` hands over a workflow root instead of a step;
- not to end a turn to wait for a background job;
- that item worktrees have no `gc-plans/`, so artifacts need absolute paths;
- how to read `gc bd --json` output safely;
- to read the formula files before saying how a stage runs.

Every agent in `gc` and `compound-engineering` that has a prompt appends it
in its patch. The mayor and `bd`'s dog do not: they do not claim workflow
steps. Some rules work around a known defect; the repository's
[ERRATA.md](../../ERRATA.md) lists them and says when each can go.

## The mayor

The mayor decides how work runs. Every piece of work, a single bug included,
runs a full build: the build plans the work, does it, reviews it and opens a
pull request. The mayor never uses `do-work` for real work, because
`do-work` skips planning and review.

Before it launches a build, the mayor makes the bead say what you asked for and
no more, with a "Do not:" list. It tells you about anything that would widen
the work, and leaves the decision to you. Then it triages the bead to choose
how broad the build should be, judging the change you asked for and not
everything it sits near:

| Triage result | Build |
|---|---|
| Complex or risky: security, data, public APIs, concurrency, deployment, several components, unclear requirements, or a costly mistake | `compound-build`, when [compound-engineering](../compound-engineering) is installed |
| Simple: well specified, localized, small blast radius | `build-basic` |
| Unsure | `compound-build` |

- A city without compound-engineering runs `build-basic` for everything.
- The mayor records each decision on the bead, as `house.build` metadata and a
  `triage:` note with its reason.
- Each build publishes its pull request as a draft, and the `pr-readiness`
  order marks it ready once the build is done. See
  [Draft pull requests and readiness](#draft-pull-requests-and-readiness).
- A workflow you name, or your own call that work is simple or complex,
  always wins.

The mayor declares `scope = "city"`. Agents from a city-level import are
copied to every rig unless they say otherwise, and a city wants exactly one
mayor.

### Remote Control

The mayor starts Claude Code with `--remote-control=mayor`, so you can
follow and drive its session from claude.ai or the Claude app, where it is
listed as "mayor".

- **This assumes the Claude provider.** If your mayor runs on another
  provider, clear the flag from `city.toml` with
  `[[patches.agent]]`, `name = "house.mayor"`, `args = []`.
- **Each restart makes a new Remote Control session.** A reload that changes
  the mayor's launch, a handoff or a crash restart all start a new session
  named "mayor"; the old one ends.
- **The session runs with permission checks skipped**, as every gc agent
  does, so anyone signed in to your Claude account can have it run commands.

### Workflow notices

Gas City records a run's result on its workflow root bead, but tells no one.
The `notify-mayor-on-workflow-result` order fills that gap. Every two minutes
it checks each rig's top-level workflow runs. It mails the mayor, with
`--notify` so that a stopped mayor wakes up, when:

- a run finishes, whatever its outcome;
- a run's plan or code review ends on a status other than approved while the
  run is still going. A build keeps going when a review loop runs out of
  rounds, so this is the early warning; or
- the `pr-readiness` order marks a finished run's pull request ready after
  the run's notice went out, because the pull request was held as a draft;
- a run's pull request merges, or closes without merging. The mayor then
  cleans up and launches waiting work, so nobody needs to tell it about a
  merge.
- a ready pull request's GitHub checks finish: `Checks passed:` when every
  check passed and so did the repository's required checks (a skip is not a
  pass), or `Check failed:` at the first failure, naming the check.
  The mayor tells the user. A push starts the checks again, and its result
  is a new notice.

Merges can come days after a run finished. So besides the runs that closed
within the lookback, the order reads runs whose workflow root changed within
it, and does not repeat an older run's finish notice.

What a notice contains:

- **Subject:** the review verdict. It does not use `gc.outcome`, which can read
  `fail` for a run whose reviews all approved. The verdict is the run's
  `gc.build.code_review_status`. `build-basic` keeps it on its
  `Finalize ... review` steps instead, and `build-from-review` in
  `gc.build.repair_status`. The `pr-readiness` order reads it the same way.
- **A run that gc closed early** has its own subject, `Run closed early by gc:`,
  and the body says how to finish the work. See
  [Keeping builds open until their review](#keeping-builds-open-until-their-review).
- **Body:** the run, its source bead, each review's status and rounds, the
  publish status, the pull request link, and a `PR readiness:` line saying
  whether the pull request was marked ready or is still a draft, and why.

When an approved run with a pull request finishes, the order waits for the
`pr-readiness` order's result before it mails, up to 10 minutes after the run
closed. It reads that result from the run's workflow root
(`gc.build.pr_readiness`) and changes nothing itself. See
[Draft pull requests and readiness](#draft-pull-requests-and-readiness).

The mayor decides what to do with a notice, and tells the user whether each
finished run's pull request is ready or still a draft. Each notice is sent
once.

How the order behaves:

- It runs with no agent.
- On its first run it records every existing run as already seen and sends
  nothing, so installing it does not replay history.
- A send that fails is not recorded, so it is retried on the next run.

Optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `GC_WORKFLOW_NOTICE_TO` | the session whose template is `<binding>.mayor` | who gets the notices |
| `GC_WORKFLOW_NOTICE_LOOKBACK` | `6` | hours of closed runs to consider |
| `GC_WORKFLOW_NOTICE_DRY_RUN` | `0` | `1` prints the notices instead of sending them |
| `GC_WORKFLOW_NOTICE_READINESS_WAIT` | `10` | minutes to wait for the `pr-readiness` result; `0` does not wait |

To preview what it would send, without changing its state:

1. Make an empty state directory, and in it create
   `notify-mayor-on-workflow-result-state.json` containing `{"runs":{}}`.
   Without that file the script only records the current runs and prints
   nothing.
2. From the city root, run:

   ```bash
   GC_WORKFLOW_NOTICE_DRY_RUN=1 GC_PACK_STATE_DIR=<that directory> \
     bash <house pack>/assets/scripts/notify-mayor-on-workflow-result.sh
   ```

   It prints a notice for every run in the lookback window.

### The mayor's memory and handoffs

The mayor runs for days, and its conversation does not last that long. Two
things replace parts of it:

- **Idle compaction.** Claude Code summarises a session that has been idle for
  about an hour once its context passes roughly 200K tokens. The mayor's role
  prompt is the session's first message, so the summary replaces it too, and
  gc's startup hook does not put it back. Each compaction loses more of it.
- **Restarts.** A restarted mayor starts from its prompt and its startup
  context, and nothing else.

What the pack does about it:

- **It warns the mayor early.** The mayor's `context_advisory` (in
  `agents/mayor/agent.toml`) measures against 200K tokens instead of the
  model's full window. It warns at 70% and asks for a handoff at 85%. The
  mayor then writes its own handoff note and restarts with its full, current
  prompt, which also picks up pack updates. The warnings come with a message
  or notice, so a mayor left idle above the limit is still compacted.
- **It keeps orders and decisions out of the conversation.** The mayor keeps
  the user's lasting decisions as `decision-` memories and standing orders as
  `order-` memories, each with its end condition. It retires an order when
  that condition is met, usually on a `PR merged:` notice. Work in progress
  lives in beads and the handoff note, not in memories.

#### Keep the city store's memories small

`bd prime` puts memories into every session's startup context. Claude Code
cuts startup context larger than about 10,000 characters down to a 2KB
preview, so a large set of memories is not loaded at all. Set two limits in
the city store from the city root:

```bash
gc bd config set prime.max-memory-chars 1500
gc bd config set memories.budget-chars 20000
```

- `prime.max-memory-chars` keeps the startup context under the cut. The mayor
  loads the rest itself with `gc bd prime --memories-only --max-memory-chars 0`.
- `memories.budget-chars` refuses a new memory once the set would pass 20,000
  characters, so memories get retired instead of piling up. That is about what
  one command's output can show in full.

If the store is already over the budget, every new memory is refused until
some are forgotten. Clean up first, or set the budget afterwards.

#### Where notes go

| Kind of note | Where it goes |
|---|---|
| A lasting fact about a project: how to build it, a convention, a known trap | The repository's `AGENTS.md` or `CLAUDE.md`, through a pull request, so people and every agent see it |
| A short-lived note: an order, a hold, a queue | bd memories, retired when they no longer apply |

Set the same two limits in each rig store, with `gc bd --rig <rig> config set`,
once its memories are under the budget.

**Claude Code's auto-memory is off for every gc agent except the mayor.** The
house pack sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` on the Claude provider.
Workers run in worktrees of a rig's repository, and Claude Code keys
auto-memory to the repository, so they would otherwise load and add to the
auto-memory of whoever works in that repository. The mayor sets the variable
to `0`, which keeps auto-memory on, because its auto-memory lives in the city
directory and holds only its own notes. To give another agent auto-memory
back, patch it from `city.toml` with
`env = { CLAUDE_CODE_DISABLE_AUTO_MEMORY = "0" }`.

## Draft pull requests and readiness

Builds open their pull requests as drafts. GitHub runs no checks on a draft,
so the review fixes a build pushes cost nothing. When the build is done, the
`pr-readiness` order marks the pull request ready, and its checks run once.
That assumes your repository's workflows skip draft pull requests and run on
`ready_for_review`.

### Opening as drafts

The `draft-prs` fragment (`template-fragments/draft-prs.template.md`) asks the
agents that open pull requests to use `gh pr create --draft`, and to leave
marking them ready to the order. It changes only how a pull request opens,
not when to open one or whether to.

| Agents | How they get it |
|---|---|
| `gc.publisher`, `gc.implementation-worker` | `append_fragments` in their patches in the `gc` pack |
| `compound-engineering.ce-work`, `compound-engineering.ce-pr-comment-resolver` | `append_fragments` in their patches in the `compound-engineering` pack |

The mayor launches `github-issue-fix` with `pr_mode=draft`.

The fragment is a request, not a guarantee. An agent that opens a pull request
ready anyway costs one check run, and the order turns it back into a draft.

### The pr-readiness order

Every two minutes, for each rig whose `origin` is on GitHub, the order looks
at the open pull requests against the default branch.

A pull request is **ours** when it belongs to one of this city's builds: its
number appears in the build's metadata, on its publish step or in its publish
artifact, or its branch is checked out in one of the build's item worktrees.
A second build, such as a check fix, can work on the same pull request in the
first build's worktree. While it runs, the pull request belongs to it.
Every other pull request is **foreign**. The order never changes a foreign pull
request.

| Situation | What the order does |
|---|---|
| Ours, marked ready while its build is still running | Turns it back into a draft. It records the reason on the build's workflow root (`gc.build.pr_draft_reason`, and a comment) and nudges the build's active sessions. If it happens a second time, it leaves the pull request alone and opens a case instead. |
| Ours, a draft, the build finished but its review did not approve | Leaves it as a draft. The workflow notice has already told the mayor. |
| Ours, a draft, the build finished with an approved review | Marks it ready, if every check below passes. |

The checks for a finished draft, oldest build first:

1. **Its head is the reviewed commit.** If not, it opens a case. A
   `compound-build` run records that commit (`gc.build.code_review_head`). A
   `build-basic` or `build-from-review` run does not, so the order looks for it
   in the run's review files. A build with neither skips this check.
2. **It merges cleanly into the default branch.** If not, it opens a case.
3. **It does not conflict with one of our ready pull requests.** If it does,
   it waits for that one to merge, then checks again. Because drafts go oldest
   first, the older of two conflicting drafts goes ready first.
4. **It shares no files with one of our ready pull requests.** If it does, it
   opens a case, because the two changes may clash even though they merge.
5. **Foreign pull requests never block it.** Whoever merges first wins, and
   the other side rebases. The one exception: if it conflicts or shares files
   with a foreign pull request that has auto-merge on, it waits up to 30
   minutes for that one to merge.

The checks use `git merge-tree` in the rig's clone. Fetching a pull request's
commits creates no refs, and no worktree is touched. Each run checks every
finished draft again, so a merge that unblocks a draft is picked up within two
minutes.

### The pr-steward

A case is a bead in the city store with the `pr-readiness` label. While one
is open, the `pr-steward` order wakes the `house.pr-steward` agent. It reads
the evidence the script prepares for each case and settles it:

| Case | Usual decision |
|---|---|
| shares files with one of ours | ready if the changes are independent; otherwise hold until the other merges, so its check run tests both together |
| head moved after review | ready if the new commits only merge the default branch or fix typos; otherwise ask the mayor, because that code was never reviewed |
| conflicts with the default branch | ask the mayor for a rebase |
| marked ready early twice | ask the mayor |

When it asks the mayor, its mail says whether a person needs to decide. The
steward never writes code, pushes or comments on GitHub.

What keeps the steward cheap:

- **It sees only unclear cases.** The order handles everything clear.
- **One case at a time, from a fresh session.** At most one steward runs.
- **It holds when unsure.** Holding costs only time.
- **Stuck cases stop waking it.** A case it fails to settle twice is mailed
  to the mayor and closed.
- **A decided case stays decided.** A new case for the same pull request
  opens only when something changes, such as a merge or a new push.

### How the mayor hears about it

For each finished build, the order records what it did with the pull request
on the build's workflow root, in `gc.build.pr_readiness`: `ready`,
`waiting: ...`, `with the pr-steward: ...`, `held by the pr-steward: ...`,
`sent to the mayor: ...` or `left a draft: ...`. When the pull request leaves
the open list, it records `merged` (with `gc.build.pr_merged_at`) or
`closed without merging`.

Once a finished build's pull request is ready, the order also reads its
GitHub checks, from the same `gh pr list` call it already makes. It records
the result in `gc.build.pr_checks`: `passed` when every check finished
without failing and at least one succeeded (skipped and neutral ones alone
are not a pass: a draft's skipped checks can linger just after it goes
ready), or `failed: <names>` as soon as one fails. With
it go `gc.build.pr_checks_head`, the commit checked, and
`gc.build.pr_checks_at`. It records again when a push changes the head or the
result changes. A pull request with no checks records nothing.

A result the order stopped (see "When a check fails") is recorded as
`stopped: ...`, and has no notice of its own.

The workflow notice reports the outcome. Later notices follow when a held
pull request goes ready (`PR marked ready:`), when its checks pass
(`Checks passed:`) or fail (`Check failed:`), and when it merges
(`PR merged:`, with `(merged automatically)` for an auto-merge, or
`(merged by the merge queue)`) or closes (`PR closed without merging:`).
Notices for a pull request the order added to a merge queue have a
`Merge queue:` line. The order itself mails `Checks paused:`,
`Check fix ready to launch:`, `Check fix waiting:`, `Auto-merge failed:` and
`Removed from the merge queue:`.
The mayor does not mark pull requests ready itself.

### City settings

Three settings change what the orders and the mayor do. They live in the city
store's key-value table (`gc bd kv`, keys `house.setting.<name>`), so they
outlast sessions and handoffs, and Dolt keeps every change with who made it
and why. All three are off until someone turns them on.

| Setting | When it is on |
|---|---|
| `auto-merge` | The order merges a finished build's ready pull request once at least one required check passed, no check has failed and its review approved it. A skipped required check is not a pass. Where the default branch has a merge queue, the pull request must have no conflicts (`mergeable` `MERGEABLE`; GitHub reports every pull request on such a branch `BLOCKED`), and the order adds it to the queue (see "Merge queues"). Otherwise GitHub must say it can merge (`mergeStateStatus` `CLEAN`), and the order squash-merges it. Either way it merges only the head it checked, and records `gc.build.pr_auto_merged_at` when the pull request merges. If GitHub refuses, the order tries again on its next runs, and mails the mayor after 3 refusals |
| `hold-new-work` | No new work is dispatched automatically: the mayor launches no new builds, check fixes included. Running builds go on. Failed-check investigations still run, so a failure is diagnosed and its bug filed; only the fix build waits |
| `checks-paused` | The order marks no pull request ready, re-runs no checks and merges nothing |

Show or change them from the city root:

```bash
<house pack>/assets/scripts/city-settings.py show
<house pack>/assets/scripts/city-settings.py set auto-merge on --reason "<why>"
```

The mayor changes a setting only when you tell it to, shows all three
prominently in every status it gives you, and carries them in its handoff
notes. Every workflow notice has a `Settings:` line, and `--status` prints
them first.

"Required checks" are the ones your branch protection or rulesets require,
as `gh pr checks --required` reports them. A repository with none is never
merged automatically.

### When a check fails

**GitHub Actions is out of minutes.** GitHub fails a job it will not start
for billing, with an annotation about payments or a spending limit. When the
order sees one, it turns `checks-paused` on, cancels the repository's queued
and running workflow runs, and mails the mayor. Only a person turns the pause
off, because no agent can see the account's billing. The order then re-runs
the failed jobs it stopped (`gh run rerun --failed`) and the runs it
cancelled, and marks ready the drafts it held. A check that GitHub did not
run for billing before the pause ended is left over from the same outage:
when the order finds one on a pull request it marks ready, it re-runs it,
once per head, rather than pausing checks again or opening an
investigation. Workflows that run on other events, such as pushes to the
default branch, are not paused.

**Any other failure,** flaky ones included:

1. The order opens an investigation (a city bead labelled
   `check-investigation`), turns the pull request back into a draft, and
   sends the investigation to the `check-investigator` agent with
   `gc sling --no-formula`. Investigations run even while `hold-new-work`
   is on.
2. The investigator reads the failed jobs' logs, and files a bug in the rig
   (labelled `check-fix`) with the cause and how to verify a fix. If the
   rig already has an open bug for the same cause, it links that bug
   instead (`--use-bug`). It never
   re-runs a check or changes code. If the failure turns out to be billing
   after all, it reports that instead, and the order pauses checks.
3. The order checks out the pull request's branch in `worktrees/<bug>`. A
   build of the bug reuses that worktree, so it works on the pull request.
   If an old build's worktree still holds the branch, the order waits and
   tells the mayor. When the worktree is ready, it mails the mayor
   `Check fix ready to launch:`.
4. The mayor launches the bug like any other work. The fix build either
   updates the pull request, or opens a new one. If the new one contains
   the old one's commits, the order closes the old one with a link to it.
   If it does not, because it was built from the default branch, the old one
   stays a draft until the new one merges, and is then marked ready again.
   The order marks the fix ready once its review approves it, and the checks
   run again.

The order finds a bug's build through the build's input convoy, which tracks
the bug. The bug can stay open: what counts is that the build's pull request
merged.

**The same failure on several pull requests.** When a pull request fails
the same checks as another one in the same repository, it joins that
investigation instead of opening a new one, if the investigation is still
open, or its bug is not fixed yet and it saw a failure in the last 24
hours. The cause is likely
shared, such as a new vulnerability advisory against the default branch.
While two or more pull requests share an investigation:

- the order holds the repository's merge queue: it takes out the pull
  requests it added, and adds none, except the fix's own pull request;
- the bug's fix goes on the default branch, in a pull request of its own,
  and the mayor gets one `Check fix ready to launch:` notice for all of
  them;
- once the fix's pull request merges (or the bug is closed and no build of
  it is running or has an open pull request), the order releases the hold and marks the shared pull requests
  ready again, so their checks run on the fixed branch.

**Rebasing after a fix.** GitHub can go on testing a pull request against
the default branch as it was before the fix. So before the order marks a
released pull request ready, it checks what GitHub would test. If that does
not include the current default branch, or the head already has a failed
check, the order asks GitHub to rebase the branch, and marks the pull
request ready on its next run. The review still counts, because the order
checks that the rebased commits make the same changes. If GitHub cannot
rebase it, or it conflicts with the default branch, the pr-steward decides.
The order does this once for each fix, so a fix that does not work cannot
start a loop.

### Merge queues

Where the default branch requires a merge queue, auto-merge adds the pull
request to the queue, once for each head, through GitHub's GraphQL API
(`enqueuePullRequest`, with the head it checked). It never bypasses the
queue. It records `gc.build.pr_queued_at` on the build's root, and `--status`
shows the pull request's place in the queue. GitHub merges it when the
queue's checks pass; the order then records `gc.build.pr_auto_merged_at`, and
the mayor gets `PR merged: ... (merged by the merge queue)`.

The queue runs its checks on a temporary commit (branch
`gh-readonly-queue/<base>/pr-<n>-<sha>`): the pull request merged with the
default branch and the pull requests ahead of it. So a check can fail in the
queue after it passed on the pull request. When GitHub removes a pull
request from the queue, the order reads why, and the queue's latest run:

- **A check failed or timed out:** the order handles it like any failed
  check. A billing stop pauses checks; when a person turns the pause off,
  the order adds the pull request to the queue again. Any other failure
  turns the pull request back into a draft and opens an investigation of
  the queue's run, and the mayor gets `Check failed: ... in the merge queue`.
- **Anything else,** such as a conflict or a person taking it out: the
  order mails the mayor `Removed from the merge queue:` with GitHub's reason.

The order never adds a head to the queue again after GitHub removed it, so a
failing queue run does not repeat. A new push starts over. A person can also
add the pull request back on GitHub; the order then follows it again. It
also follows a pull request that a person added to the queue, whether
auto-merge is on or off.

### Requirements and settings

The order needs `gh` signed in (an exec order gets the controller's GitHub
token), `git` 2.38 or later for `git merge-tree --write-tree`, and Python 3.

Optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `PR_READINESS_DRY_RUN` | `0` | `1` prints what it would do and changes nothing |
| `PR_READINESS_LOOKBACK_DAYS` | `14` | finished builds to consider |
| `PR_READINESS_FOREIGN_HOLD_MIN` | `30` | longest wait behind an auto-merging foreign pull request |
| `PR_READINESS_NOTICE_TO` | the session whose template ends in `mayor` | who the steward and the order mail |
| `PR_READINESS_INVESTIGATOR` | `house.check-investigator` | the agent that investigates failed checks |

To preview a run from the city root:

```bash
PR_READINESS_DRY_RUN=1 GC_CITY=$PWD <house pack>/assets/scripts/pr-readiness.py
```

To see what the last run decided for each pull request:
`<house pack>/assets/scripts/pr-readiness.py --status`.

To turn the orders off in a city, add this to its `city.toml`:

```toml
[[orders.overrides]]
name = "pr-readiness"
enabled = false

[[orders.overrides]]
name = "pr-steward"
enabled = false
```

Turning `pr-readiness` off also stops auto-merge, the billing pause and the
failed-check investigations.

## When a workflow fails on the default branch

The `pr-readiness` order watches pull requests and the merge queue. The
`notify-mayor-on-main-failure` order covers what comes after: push and
scheduled GitHub Actions runs on the default branch, such as a deployment or a
nightly check.

Every 10 minutes, for each rig whose `origin` is on GitHub, it reads the
latest 100 runs on the default branch. When a workflow starts failing, it
mails the mayor once: `Failed on main: <repository> <workflow> at <commit>`.
The mail names the failed jobs, links the run, and says whether a later run
has passed.

- **One mail per breakage.** There are no more mails about that workflow until
  it has passed and fails again.
- **It ignores** cancelled and skipped runs, runs that a person started by
  hand, and failures from before the order was installed.
- **It only reports.** It re-runs nothing and files no bug; the mayor triages
  the failure like any other work.

It needs `gh` signed in, as the `pr-readiness` order does. Optional
environment variables: `MAIN_FAILURE_DRY_RUN=1` prints the mail and sends
nothing, and `MAIN_FAILURE_NOTICE_TO` sets who gets it.

To run it now: `gc order run notify-mayor-on-main-failure`. To turn it off,
add this to the city's `city.toml`:

```toml
[[orders.overrides]]
name = "notify-mayor-on-main-failure"
enabled = false
```

## Keeping builds open until their review

The `keep-build-input` order stops gc from closing a build as `skipped` when
its coding tasks close, before the review. It works around a gc defect: see
[ERRATA 6](../../ERRATA.md#6-a-build-outlives-its-coding-tasks) for the cause,
what it does not cover, and when to remove it.

Once a build's coding tasks are handed out, the order sets the run's
`gc.input_convoy_id` back to the convoy the build was launched on. It leaves a
build alone when its original request is closed or assigned to someone,
because gc would then close the build at once.

- **Schedule:** every minute, in the city store and every rig store.
- **No agent:** it runs as a script.
- **While a build runs,** leave its original request open and unassigned.

If gc closes a build early anyway, for example because the order ran late,
the mayor gets a `Run closed early by gc:` notice. It says where the finished
code is and how to restart the build from its review.

To preview the order, run this from the city root:

```bash
KEEP_BUILD_INPUT_DRY_RUN=1 GC_CITY=$PWD \
  <house pack>/assets/scripts/keep-build-input.py
```

To turn it off, add this to the city's `city.toml`:

```toml
[[orders.overrides]]
name = "keep-build-input"
enabled = false
```

## Deleting the steps of finished builds

The `prune-workflow-steps` order deletes the step beads of workflow runs that
finished more than 15 days ago.

Build formulas, such as `build-basic` and `compound-build`, keep each step as
an ordinary bead, so that Gas City can retry, observe and resume it. The core
`reaper` order deletes only short-lived beads (wisps), so nothing else ever
deletes these steps. Each build leaves dozens of closed steps and hundreds of
dependency links in its rig's store, and the store keeps growing.

In the city store and every rig store, it deletes a step when all of these
hold:

- **The run is finished:** the step's workflow root is closed, and was last
  closed or changed more than 15 days ago. The `pr-readiness` order reads a
  run's steps for 14 days after it closes, and the workflow notices read them
  again when the root changes, for example when its pull request merges.
- **The step is closed and not pinned,** and is not a workflow root itself.
- **Nothing open needs it:** no bead that is still open depends on it, or
  mentions its ID in its description, notes or comments. These are the same
  protections `bd purge` and `bd prune` give.

It never deletes a workflow root, so a run's review verdicts, pull request and
publish status stay. It never deletes tasks, bugs or other work. Links from
closed beads to a deleted step, such as from the run's root, are removed with
the step. Deletion is permanent; the Dolt backups are the only copy.

- **Schedule:** a 6-hour cooldown. A large backlog is deleted in batches over
  several runs.
- **No agent:** it runs as a script.

Optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `PRUNE_WORKFLOW_STEPS_DRY_RUN` | `0` | `1` lists what would be deleted and deletes nothing |
| `PRUNE_WORKFLOW_STEPS_AFTER_DAYS` | `15` | how long ago a run must have finished, in days |
| `PRUNE_WORKFLOW_STEPS_BATCH` | `200` | beads per delete call |
| `PRUNE_WORKFLOW_STEPS_BUDGET_SECS` | `900` | stop starting new batches after this long; the rest waits for the next run |

To preview it, run this from the city root:

```bash
PRUNE_WORKFLOW_STEPS_DRY_RUN=1 GC_CITY=$PWD \
  <house pack>/assets/scripts/prune-workflow-steps.py
```

To run it now: `gc order run prune-workflow-steps`. To turn it off, add this
to the city's `city.toml`:

```toml
[[orders.overrides]]
name = "prune-workflow-steps"
enabled = false
```

## Keeping Dolt backups from growing

The `rebuild-dolt-backups` order replaces each bead store's Dolt backup with a
fresh, checked copy once a week, so the backups stop growing.

For each bead store whose backup is a `file://` directory, it:

1. syncs the live database into a new directory next to the backup;
2. checks the new copy: it must restore, pass `dolt fsck` and read its issues
   table, and its latest commit must exist in the live database's history;
3. only then swaps the new copy in and deletes the old backup.

If any step fails, the old backup stays where it was, and `mol-dog-backup`
keeps updating it. The partial copy is deleted and the mayor is mailed.

- **Skipped:** a store with no backup yet, or with a backup that is not
  `file://`.
- **Schedule:** a 7-day cooldown. It runs soon after you install it, and a
  week missed while the city was stopped is made up at the next start.
- **Safe alongside the regular backup:** it shares `mol-dog-backup`'s lock, so
  the two never write a backup at the same time. It also cleans up after an
  interrupted run before it starts.
- **No agent:** it runs as a script.

Optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `GC_BACKUP_REBUILD_DRY_RUN` | `0` | `1` lists what would be rebuilt and changes nothing |
| `GC_BACKUP_REBUILD_SYNC_TIMEOUT_SECS` | `1800` | limit for one full sync |
| `GC_BACKUP_REBUILD_LOCK_WAIT_SECS` | `900` | how long to wait for the backup lock |
| `GC_BACKUP_REBUILD_NOTIFY_TO` | the session whose template is `<binding>.mayor` | who is mailed on failure |

To preview it, run this from the city root:

```bash
GC_BACKUP_REBUILD_DRY_RUN=1 GC_CITY_PATH=$PWD \
  bash <house pack>/assets/scripts/rebuild-dolt-backups.sh
```

To run it now: `gc order run rebuild-dolt-backups`.

### Why the backups grow

The `bd` pack's `mol-dog-backup` order backs up every bead store every few
hours, into a mirror under `<city>/.dolt-backup/<database>`. Each sync only
adds files to the mirror. When the live database is compacted, the history it
drops stays in the backup for good. The backup's manifest still lists those
files, so Dolt's own `--prune-with-grace-period` cannot remove them. On
cilador-city the city backup had reached 7.0 GB for a database whose fresh
backup is 355 MB, and it was growing by about 2.5 GB a month.

### How it connects to Dolt

The full sync uses the `dolt` client rather than `gc bd`, because `bd`'s
connection gives up on a query after about half a minute, and a large
database takes longer. It connects the way the `bd` pack's own scripts do,
with `GC_DOLT_HOST`, `GC_DOLT_PORT`, `GC_DOLT_USER` and `GC_DOLT_PASSWORD`.
When `GC_DOLT_PORT` is not set, it reads the port from
`.gc/runtime/packs/dolt/dolt-state.json`.

## The storage check

These packs need a city with single storage. `gc doctor` checks this as
`house:city-storage`. Run it before and after you upgrade gc:

```bash
gc doctor --check house:city-storage
```

It warns when the city uses split storage, and when gc is newer than 1.6,
because a later release may need split storage before some cities can start.
[CONTRIBUTING.md](../../CONTRIBUTING.md#known-gap-split-storage) says what does
not work on a split city, and what is left to do.

## What still belongs in your city.toml

Two settings can only be set in a city, and a pack that declares them fails to
load:

- **Your rig blocks.** Which repositories the city works on is specific to
  each city. `gc rig add <path>` writes them for you.
- **`[workspace] provider`.** Set it in your `city.toml`, for example
  `provider = "claude"`.

## Change one agent from your city.toml

The tiers here are defaults. To change one agent for your city, patch it from
`city.toml`:

```toml
[[patches.agent]]
rig = "my-repo"
name = "gc.implementation-worker"
option_defaults = { model = "principal", effort = "high" }
```

Two details are easy to get wrong:

- **Use the full name, with the import name in front.** City-level patches
  match on that name, so write `gc.implementation-worker`, not
  `implementation-worker`. `[[rigs.patches]]` entries are different: they match
  the bare name within their own pack.
- **Name the rig with `rig`.** gascity 1.5.0 added `rig` and made `dir` the
  legacy key. Both still work, but gc rejects a patch that sets both.
  `rig = "*"` patches the agent in every rig and at city level. On
  gascity 1.4 and earlier, use `dir` instead: those releases ignore `rig`,
  so the patch falls back to city scope and fails with "agent not found in
  merged config".

A patch with no `rig` changes the city-level copy of an agent, which is what
you want for `house.mayor` or `bd.dog`.

## If your rig has a single working tree

The `gc` pack does not limit how many implementation workers run at once,
because a rig that gives each session its own worktree would only be slowed
down by that limit. If your rig is one checkout that every session shares,
add this to your `city.toml` so that workers running at the same time cannot
overwrite each other's edits and git index:

```toml
[[patches.agent]]
rig = "my-repo"
name = "gc.implementation-worker"
max_active_sessions = 1
```

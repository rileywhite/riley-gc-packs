# house

The house pack holds what every city shares:

- **Capability tiers:** four tier names that the other packs assign to their
  agents, and the model each name means on Claude, Codex and Gemini. No agent
  names a model, so the same packs run on any of the three providers.
- **The mayor:** `house.mayor`, which triages incoming work and launches
  builds.
- **House rules:** instructions every agent gets, such as writing in plain
  language.
- **Maintenance orders:** one tells the mayor when a run finishes, and one
  keeps Dolt backups from growing.

It imports no other pack. [`gc`](../gc), [`bd`](../bd) and
[`compound-engineering`](../compound-engineering) each set their own agents'
tiers, using the names defined here.

## Install

1. Add the imports to your city's `pack.toml`:

   ```toml
   [imports.gc]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/gc"
   version = "0.19.0"

   [imports.bd]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/bd"
   version = "0.19.0"

   [imports.house]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/house"
   version = "0.19.0"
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
of 2026-11-21.

| Tier | For agents that | Claude | Codex | Gemini |
|---|---|---|---|---|
| principal | set the direction everything downstream builds on | claude-fable-5-2 | gpt-6.2-astra | gemini-3.1-pro-preview |
| engineer | plan and review the work | claude-opus-5-5 | gpt-6.2-sol | gemini-3.8-flash |
| operator | carry out defined work | claude-sonnet-5-5 | gpt-6.1-terra | gemini-3.8-flash |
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

- **Codex CLI version:** the principal and engineer tiers need Codex CLI
  0.171.0 or later, the first release with GPT-6.2 Astra and Sol. Operator,
  GPT-6.1 Terra, needs 0.159.0 or later. OpenAI positions Terra for writing,
  visual understanding and computer use rather than coding.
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
Gemini and on Claude's operator and custodian tiers. Fast mode also costs
more on both providers that have it, so turn it on in a provider's own
settings only where you want to pay for speed.

| Provider | How to turn fast mode on | Tiers it covers |
|---|---|---|
| Claude Code | `"fastMode": true` in its settings, or `/fast` in a session | principal and engineer (Fable 5.2 needs `/fast` in the session as well) |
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

## The mayor

The mayor decides how work runs. Every piece of work, a single bug included,
runs a full build: the build plans the work, does it, reviews it and opens a
pull request. The mayor never uses `do-work` for real work, because
`do-work` skips planning and review.

Before it launches a build, the mayor triages the bead to choose how broad
the build should be:

| Triage result | Build |
|---|---|
| Complex or risky: security, data, public APIs, concurrency, deployment, several components, unclear requirements, or a costly mistake | `compound-build`, when [compound-engineering](../compound-engineering) is installed |
| Simple: well specified, localized, small blast radius | `build-basic` |
| Unsure | `compound-build` |

- A city without compound-engineering runs `build-basic` for everything.
- The mayor records each decision on the bead, as `house.build` metadata and a
  `triage:` note with its reason.
- Each build publishes a pull request once its reviews pass.
- A workflow you name, or your own call that work is simple or complex,
  always wins.

The mayor declares `scope = "city"`. Agents from a city-level import are
copied to every rig unless they say otherwise, and a city wants exactly one
mayor.

### Workflow notices

Gas City records a run's result on its workflow root bead, but tells no one.
The `notify-mayor-on-workflow-result` order fills that gap. Every two minutes
it checks each rig's top-level workflow runs. It mails the mayor, with
`--notify` so that a stopped mayor wakes up, when:

- a run finishes, whatever its outcome; or
- a run's plan or code review ends on a status other than approved while the
  run is still going. A build keeps going when a review loop runs out of
  rounds, so this is the early warning.

What a notice contains:

- **Subject:** the review verdict. It does not use `gc.outcome`, which can read
  `fail` for a run whose reviews all approved.
- **Body:** the run, its source bead, each review's status and rounds, the
  publish status and the pull request link.

The mayor decides what to do with it. Each notice is sent once.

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

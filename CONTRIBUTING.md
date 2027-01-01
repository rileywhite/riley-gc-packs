# Contributing

This guide is for anyone changing these packs, person or agent. It covers
where a change belongs, how to write it, how to test and release it, and
when a change needs an [ERRATA.md](ERRATA.md) entry.

## Where a change belongs

- **Policy goes in the packs.** A rule for how agents work, a model tier or
  effort, or a workflow change belongs here, in the pack it concerns. Do not
  try it out as a patch in one city's `city.toml` first.
- **A city's own settings stay in that city.** What a pack cannot set is
  listed in
  [house: What still belongs in your city.toml](packs/house#what-still-belongs-in-your-citytoml).
- **A defect in software these packs don't own** gets a workaround here and
  an ERRATA entry, or a fix in the fork. See [Errata](#errata).

## Write in plain language

Write everything people or agents read in plain language, following
ISO 24495-1: READMEs, prompts and template fragments, comments in
`pack.toml`, ERRATA entries, commit messages and pull request descriptions.

- **Use the plain-language skill.** When you work with Claude Code, invoke
  the `plain-language` skill for every piece of prose, and run its self-check
  before you commit. It is the same standard the house pack's
  `plain-language` fragment gives every agent.
- **Write for the reader of that file:** city owners and pack maintainers for
  READMEs, the agent for prompts and fragments.
- **Say what a change does, not what it isn't.** Leave no prose explaining
  why something is not a trial, not temporary or not a workaround.

## Make a change

1. Branch from `main`.
2. Make the change, with its README update in the same commit.
3. Test it (see [Test](#test)).
4. If it changes behavior, set the new version (see [Versions](#versions)).
5. Open a pull request, and squash merge it. If it set a new version, tag
   and release it (see [Release](#release)).

### Choose an order's trigger

Give an exec order `trigger = "cooldown"`, not `trigger = "event"` on
`bead.created`, `bead.updated` or `bead.closed`. Put the lookback window in
the order's script.

Why: the controller records each order run as a bead, which it creates and
closes. That emits the same bead events, so an event order on them can fire
itself again and again. In one city, an exec order on `bead.closed` fired 447
times in an hour, about every 8 seconds. Signs of the loop:

- `gc order history` grows every few seconds;
- hundreds of `order.fired` events;
- a fork-rate warning from `gc doctor`;
- a flood of wake events for the control dispatcher.

The fix was `trigger = "cooldown"` with `interval = "2m"`, and a script that
reads the last 5 minutes of events. The house pack's orders all use cooldown
triggers; see the comment in
`packs/house/orders/notify-mayor-on-workflow-result.toml`.

### Versions

The packs use [Semantic Versioning](https://semver.org): `MAJOR.MINOR.PATCH`.
All four packs share one version number.

**Every merge that changes how the packs behave gets a new version.** That
includes agents, prompts, fragments, orders, scripts, formulas, providers,
settings and pins. Never merge two behavior changes under one version. A
pull request that mixes behavior and documentation counts as a behavior
change.

**A merge that changes documentation only gets no new version**, and no tag or
release. That covers READMEs, this guide, ERRATA.md and comments. The same
goes for a merge that changes only `tests/`.

Pick the part of the version to raise:

| Raise | When | Example |
|---|---|---|
| **PATCH** | The change fixes the last release's behavior and adds nothing new. | 0.23.1 fixed the `pr-readiness` order's bead lists. |
| **MINOR** | The change adds or changes behavior, and every city that upgrades keeps working without editing its own config. | New fragments, a new order, a different model for a tier, a new default, a moved pin. |
| **MAJOR** | The change is truly breaking (see below). From 1.0.0 on only. | None yet. |

**A breaking change is rare.** It is one where a city that upgrades and
changes nothing else stops working, or must edit its own `city.toml` or
`pack.toml` to keep working. For example:
- removing or renaming an import name, agent, formula, order, tier or option
  value that a city's config can refer to;
- requiring a setting that a city did not need before.

These are **not** breaking, however large: a city keeps working without
edits.
- Changing what agents do, their prompts, their models or their defaults.
- Adding agents, orders, fragments or settings.
- Moving a pin, unless the new upstream commit removes or renames something
  a city's config refers to. Check before you move one.

When a change would break cities, first look for a way to keep the old name
or setting working alongside the new one. Then the change is MINOR, and the
old form can go later in a release that is truly breaking.

**Before 1.0.0.** The packs are at 0.x and working toward 1.0.0. Until then,
as Semantic Versioning allows, a breaking change raises the MINOR version, not
the MAJOR one. Say plainly in the release notes what a city must change.
PATCH still means a fix that adds nothing new. Release 1.0.0 is a deliberate
milestone, not the result of one change. From 1.0.0 on, a breaking change
raises MAJOR, and the strict meaning of "breaking" above decides when.

Set a new version in every `packs/*/pack.toml`, and in the install snippets
of the root README and each pack README.

### Test

**A change to behavior adds or updates a test scenario, and all scenarios
pass before it merges.** Run them with `tests/run.py`, and say in the pull
request that they passed. No GitHub check runs them for you.
[tests/README.md](tests/README.md) explains how to write one.

- **Base stand-ins on real output.** Copy the records and answers a scenario
  uses from what the real `gc` and `gh` produce.
- **When a scenario cannot cover the change,** such as a prompt or a model,
  say in the pull request how you checked it instead.
- **A documentation-only change needs no tests.**

Also:

- Run `gc lint` on each pack you changed.
- Install the packs into a scratch city that imports them by local path, run
  `gc import install`, and check the result with `gc config show`, for
  example that an agent has the fragment or setting you added.
- Do not run `gc status` in a stopped city: it starts that city's Dolt
  server. Use `ps` and `gc cities` instead.

### Release

Every new version gets a tag on `main` and a GitHub release, right after its
pull request merges:

1. Squash merge the pull request, then update your local `main`.
2. Tag the merge commit on `main` as `vX.Y.Z`, the version the pull request
   set, and push the tag.
3. Create a GitHub release for the tag, with notes that say what changed for
   a city.
4. In each city: set the imports' `version`, then run `gc import install`.
   A running city applies the change at once. Changing an agent's launch
   settings (args, env, provider) restarts every agent it touches, so wait
   until no build is running.

A documentation-only merge gets no tag and no release.

### The fork

`gc`, `roles` (in the gc pack) and `compound-engineering` import gascity-packs
from the fork [rileywhite/gascity-packs](https://github.com/rileywhite/gascity-packs),
pinned to one commit. Always move all three pins together.

## Known gap: split storage

These packs support cities with single storage only. Close this gap before a
gc release requires split storage. Until then, the house pack's `gc doctor`
check, `house:city-storage`, tells city owners. It warns on a split city, and
on any gc release after 1.6.

**The two layouts:**

| Layout | Work beads | Workflow steps, sessions, mail, orders, nudges |
|---|---|---|
| Single | the city's and rigs' bead stores (Dolt) | the same stores |
| Split, the default for new cities from gc 1.6.0 | the same as single | one SQLite store for the city, in `.gc/store` |

**Why it matters:**
- The [gc 1.6.0 release notes](https://github.com/gastownhall/gascity/releases/tag/v1.6.0)
  say the old nudge delivery will be removed "one release after" split became
  the default. A city whose session store cannot use the new delivery must
  then split before it can start. Read the notes of each later gc release for
  this before you upgrade.
- gc's documentation reports much faster infrastructure reads on a split
  city. We have not measured it.

**What to do:**
1. **Settings:** `city-settings.py` keeps its values with `gc bd kv set`, which
   a split city refuses. gc 1.6.1 allows `gc bd config set` there for keys
   under `custom.`, which may be a replacement. Carry over the values a city
   already has.
2. **Orders:** check every order that reads or deletes workflow records,
   mainly `pr-readiness`, `notify-mayor-on-workflow-result`,
   `keep-build-input` and `prune-workflow-steps`. On a split city those records are in the city's
   SQLite store, not in the rig's store.
3. **Prompts and fragments:** check the `gc bd` commands they give agents
   against the list of what a split city refuses.
4. **Tests:** run every scenario with both layouts. `tests/run.py` creates its
   cities with `--storage single`, and `tests/scenario.py` reads mail with
   `gc bd sql`, which may not see a split city's mail.
5. **A real city:** rehearse with `gc storage split --dry-run`, then split the
   least busy city first.
6. **When split works:** remove the `house:city-storage` check and this section,
   and update "Before you install" in the root README.

If a new gc release still works with single storage, raise the version in
`packs/house/doctor/city-storage/run.sh` instead.

gc's [split storage runbook](https://github.com/gastownhall/gascity/blob/v1.6.1/docs/runbooks/split-storage-classes.md)
covers splitting a city, reversing it, and what `gc bd` refuses.

## Errata

[ERRATA.md](ERRATA.md) lists every workaround these packs carry for a defect
in software they don't own: Gas City (`gc`), upstream gascity-packs, Claude
Code or beads (`bd`).

### When to add an entry

Add one in the same pull request as the workaround, when the change works
around a defect: behavior upstream would call a bug or a gap, which these
packs steer around until upstream fixes it.

Do not add one for:
- this repository's own policy, such as tiers, draft pull requests or which
  agents use auto-memory;
- a rule learned from experience that is not a defect, such as "do not end a
  turn to wait for a background job";
- a defect fixed by changing upstream gascity-packs files. That fix goes in the
  fork, with an entry in the fork's own ERRATA.md.

### What an entry needs

- **A number.** Refer to it where the workaround lives, for example
  "(ERRATA 3)" in a fragment, so a reader can find out why it is there.
- **The defect**, in a sentence.
- **The upstream issue.** Search upstream first. If there is none, write
  "none filed" and say "File an upstream issue first" under "Remove when".
  Filing upstream is the maintainer's decision.
- **Where the workaround lives**, and the version that added it.
- **Remove when:** what has to happen upstream before the workaround goes,
  and what to remove then.

### When to remove an entry

When a gc release the cities run, or the gascity-packs commit the fork is
pinned to, has the fix. Follow "How to remove a workaround" in
[ERRATA.md](ERRATA.md).

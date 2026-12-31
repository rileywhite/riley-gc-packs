# riley-gc-packs

Packs that set up a [Gas City](https://github.com/gastownhall/gascity) city
with a ready-made team of agents. Every agent gets a model tier and an effort
level, a mayor triages incoming work and launches builds, and house rules
apply to every agent.

## The packs

| Pack | Import name | What it gives you |
|---|---|---|
| [gc](packs/gc) | `gc` | gascity's worker roles and build formulas, plus gc's core pack, with a tier and effort for every agent |
| [bd](packs/bd) | `bd` | gc's beads pack (the bead stores and their maintenance), with a tier and effort for its agent |
| [house](packs/house) | `house` | what the tier names mean on each provider, the mayor, house rules for every agent, draft pull requests marked ready once their build is done, and maintenance orders |
| [compound-engineering](packs/compound-engineering) | `compound-engineering` | Optional. Every Inc.'s Compound Engineering build workflow, with a tier and effort for every agent |

A city imports `gc`, `bd` and `house` together, and can add
`compound-engineering`. Use the import names shown: agents are named after
them, such as `gc.implementation-worker`, and several upstream packs expect
these exact names.

## Before you install: use single storage

These packs need a city with **single storage**, where one bead store holds
everything. From 1.6.0, `gc init` gives a new city split storage instead, so
create the city with:

```bash
gc init --storage=single <path>
```

To check an existing city, run `gc doctor --check house:city-storage` in it
once the packs are installed. Upgrading gc does not change a city's storage,
but run the check before and after each gc upgrade: a release after 1.6 may
need split storage.

**On a city with split storage,** the auto-merge, hold-new-work and
checks-paused settings cannot be changed, because gc refuses `gc bd kv set`
there. The orders that read builds are untested. See
[CONTRIBUTING.md: Known gap: split storage](CONTRIBUTING.md#known-gap-split-storage).

## Install

1. In your city's `pack.toml`, add the imports:

   ```toml
   [imports.gc]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/gc"
   version = "0.35.0"

   [imports.bd]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/bd"
   version = "0.35.0"

   [imports.house]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/house"
   version = "0.35.0"

   # optional
   [imports.compound-engineering]
   source = "https://github.com/rileywhite/riley-gc-packs.git//packs/compound-engineering"
   version = "0.35.0"
   ```

2. Run `gc import install`.
3. Finish the settings a pack cannot set for you, as described in
   [house: What still belongs in your city.toml](packs/house#what-still-belongs-in-your-citytoml).

All four packs share one version number. To upgrade, set every import's
`version` to the new release, then run `gc import upgrade`.

## Terms

| Term | Meaning |
|---|---|
| city | A Gas City workspace: its controller, its agents and its bead stores. |
| rig | A repository the city works on. |
| pack | A bundle of Gas City configuration, such as agents, formulas, orders and providers, that a city imports in `pack.toml`. |
| import name | The key under `[imports.<name>]`. It becomes the prefix on every agent the pack adds. Gas City also calls it the binding. |
| bead | A work item in the city's issue tracker, beads (`bd`). |
| formula | A workflow template, such as `build-basic` or `compound-build`. |
| order | A job the controller runs on a schedule or a trigger. |
| tier | The kind of agent: principal, engineer, operator or custodian. Each provider maps a tier to one of its models. See [house](packs/house#capability-tiers). |
| effort | How much an agent reasons per step: `low`, `medium`, `high`, `xhigh` or `max`. |

## Contributing and errata

- [CONTRIBUTING.md](CONTRIBUTING.md): where a change belongs, writing in plain
  language, versions, testing and releasing.
- [tests/README.md](tests/README.md): the test scenarios, and how to run them.
- [ERRATA.md](ERRATA.md): the workarounds these packs carry for defects in
  Gas City, upstream gascity-packs and Claude Code, and when each can go.

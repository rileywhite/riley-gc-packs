# gc

This pack gives a city gascity's worker roles, such as the requirements
planner, implementation worker and reviewers, along with gascity's build
formulas and gc's core pack. Every agent they define gets a tier and an effort
level, and the house rules.

It defines no tiers of its own. The tier names come from
[`house`](../house), so import the two together, along with [`bd`](../bd).

## Install

Add this to your city's `pack.toml`, next to `bd` and `house`, then run
`gc import install`:

```toml
[imports.gc]
source = "https://github.com/rileywhite/riley-gc-packs.git//packs/gc"
version = "0.14.0"
```

- **Use the import name `gc`.** The upstream gascity pack is written against
  it: its README installs it with `gc import add --name gc`, its skills appear
  as `gc.<skill>`, and `gc doctor` flags any other name. Agents appear as
  `gc.run-operator`, `gc.implementation-worker` and so on.
- **Import it once, at city level.** The worker roles declare
  `scope = "rig"`, so gc adds a copy of each to every rig. You do not need a
  rig-level import.

## Tiers

The agent table in [house](../house#what-you-get) lists each agent's tier and
effort. This pack sets every row marked `gc`.

Every agent here also gets the house pack's plain-language rule, except
`control-dispatcher`, which runs a script and has no prompt.

## What it inherits

This section is for whoever maintains the pins.

| Import | Source | Pin |
|---|---|---|
| `gc` | gascity-packs `gascity`, from the rileywhite fork | `b7318e5` |
| `roles` | gascity-packs `gascity/roles`, from the rileywhite fork | `b7318e5` |
| `core` | gascity `internal/bootstrap/packs/core` | `2e643dc`, the commit gc 1.5.1 bundles |

Move a pin with `gc import upgrade`, not by hand.

### Why gascity comes from a fork

The fork,
[rileywhite/gascity-packs](https://github.com/rileywhite/gascity-packs), is at
`b7318e5`: upstream main `0f07496` plus one commit that fixes where
compound-engineering finds its check scripts. That commit does not touch
`gascity/`, so gascity and its roles match upstream `0f07496` exactly.

The compound-engineering pack uses the same fork, so the city has only one
copy of gascity. Its [Upstream fix](../compound-engineering#upstream-fix)
section says when to move back to upstream.

### Why the pin is newer than gascity 0.1.6

Upstream `0f07496` is newer than gascity's 0.1.6 release (`3b3b89f`) and
includes gascity-packs#194, which the builds need:

- gc 1.5 finds a formula's check script only when the formula writes it as
  `../assets/scripts/checks/<name>`. gc rewrites that to the script inside
  the pack.
- 0.1.6 still writes `.gc/scripts/checks/<name>`, a directory nothing fills
  any more.
- So under 0.1.6, every build-* artifact check fails with a hard
  `control_dispatch_error`, and the workflow closes as failed even when every
  step passed.

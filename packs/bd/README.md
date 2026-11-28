# bd

This pack gives a city gc's bundled
[bd](https://github.com/gastownhall/gascity/tree/main/examples/bd) pack: beads
on Dolt, with its Dolt maintenance agent and orders. Its agent gets a tier, an
effort level and the house rules.

It defines no tiers of its own. The tier names come from
[`house`](../house), so import the two together, along with [`gc`](../gc).

## Install

Add this to your city's `pack.toml`, next to `gc` and `house`, then run
`gc import install`:

```toml
[imports.bd]
source = "https://github.com/rileywhite/riley-gc-packs.git//packs/bd"
version = "0.14.0"
```

- **Use the import name `bd`.** It is the name `gc init` writes for the
  bundled pack. gc requires the bd pack in any city that keeps its beads in
  bd, and this import meets that requirement. The maintenance agent appears as
  `bd.dog`.
- **The pack itself is named `bd-tiered`, not `bd`.** `gc doctor` treats any
  pack named `bd` outside the pack cache as your own replacement for the
  built-in bd pack, and fails the city unless `dolt` is replaced too.

## Tiers

| Agent | Scope | Tier | Effort |
|---|---|---|---|
| dog | city | custodian | low |

`bd.dog` also gets the house pack's plain-language rule.

## What it inherits

This section is for whoever maintains the pin.

| Import | Source | Pin |
|---|---|---|
| `bd` | gascity `examples/bd` | `2e643dc`, the commit gc 1.5.1 bundles |

Move a pin with `gc import upgrade`, not by hand.

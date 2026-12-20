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
3. Test it (see below).
4. Open a pull request, and squash merge it.

### Versions

All four packs share one version number.

- **A change in behavior** (agents, prompts, fragments, orders, scripts,
  formulas, providers or pins) gets a new version. Set it in every
  `packs/*/pack.toml` and in the install snippets of the root README and each
  pack README. New behavior raises the minor version; a fix to the last
  release raises the patch version.
- **A change to documentation only** gets no new version.

### Test

- Run `gc lint` on each pack you changed.
- Install the packs into a scratch city that imports them by local path, run
  `gc import install`, and check the result with `gc config show`, for
  example that an agent has the fragment or setting you added.
- Test a script against stand-in `gc` and `gh` commands that reject what the
  real ones reject, not ones that accept anything.
- Do not run `gc status` in a stopped city: it starts that city's Dolt
  server. Use `ps` and `gc cities` instead.

### Release

1. After the merge, tag `main` as `vX.Y.Z` and push the tag.
2. Create a GitHub release for the tag.
3. In each city: set the imports' `version`, then run `gc import install`.
   A running city applies the change at once. Changing an agent's launch
   settings (args, env, provider) restarts every agent it touches, so wait
   until no build is running.

### The fork

`gc`, `roles` (in the gc pack) and `compound-engineering` import gascity-packs
from the fork [rileywhite/gascity-packs](https://github.com/rileywhite/gascity-packs),
pinned to one commit. Always move all three pins together.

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

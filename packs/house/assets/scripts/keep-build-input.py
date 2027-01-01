#!/usr/bin/env python3
"""keep-build-input: point a build's input back at what it was launched on.

Workaround for gastownhall/gascity#9325 (ERRATA.md, entry 6). gc closes a
workflow run as skipped when every member of the convoy in the root's
gc.input_convoy_id is done. A build's decompose step points that field at the
convoy of its coding tasks, for the drain step to hand out, so gc closes the
build as soon as the coding is done, before its review.

In the city store and each rig store, this sets gc.input_convoy_id back to
gc.var.convoy_id, the convoy the run was launched on, when all of these hold:

  - the run is open, and the two fields name different convoys;
  - a drain step of the run has handed out the convoy the field names now,
    and no open drain step of the run has yet to read the field;
  - the launch convoy has an open member with no assignee. gc counts a closed
    member, and one assigned outside the run, as done, so without this the
    change would close the build at once instead of preventing it.

Environment (optional):
  KEEP_BUILD_INPUT_DRY_RUN=1    print what would change; change nothing
"""

import json
import os
import subprocess
import sys

PREFIX = "keep-build-input"
DRY = os.environ.get("KEEP_BUILD_INPUT_DRY_RUN", "0") == "1"
CITY = os.environ.get("GC_CITY") or os.environ.get("GC_CITY_PATH") or os.getcwd()
# The drain states in which gc has yet to read the root's input convoy.
NOT_HANDED_OUT = ("", "pending", "expanding")


class CommandError(Exception):
    pass


def gc(*args):
    """Run gc and return its output. Raises CommandError."""
    try:
        p = subprocess.run(["gc", *args], cwd=CITY, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CommandError(str(e))
    if p.returncode:
        detail = (p.stderr or p.stdout).strip().replace("\n", " ")[-300:]
        raise CommandError(f"gc {' '.join(args[:5])} failed (exit {p.returncode}): {detail}")
    return p.stdout


def gc_json(*args):
    out = gc(*args, "--json")
    try:
        return json.loads(out) if out.strip() else []
    except ValueError:
        raise CommandError(f"gc {' '.join(args[:5])} returned no JSON")


def bd(rig, *args):
    return ("bd", *(("--rig", rig) if rig else ()), *args)


def meta(bead, key):
    return str((bead.get("metadata") or {}).get(key) or "").strip()


def handed_out(rig, root, convoy):
    """Whether the run's drain steps are finished with its input field."""
    drains = gc_json(*bd(rig, "list", "--all", "--limit", "0", "--metadata-field", "gc.kind=drain",
                         "--metadata-field", f"gc.root_bead_id={root}"))
    waiting = [d for d in drains if d.get("status") != "closed" and meta(d, "gc.drain_state") in NOT_HANDED_OUT]
    return not waiting and any(meta(d, "gc.drain_parent_convoy_id") == convoy for d in drains)


def has_open_member(rig, convoy):
    members = gc_json(*bd(rig, "dep", "list", convoy, "--type", "tracks"))
    return any(m.get("status") != "closed" and not (m.get("assignee") or "").strip() for m in members)


def keep(rig):
    for root in gc_json(*bd(rig, "list", "--metadata-field", "gc.kind=workflow",
                            "--status", "open,in_progress,blocked", "--limit", "0")):
        now, launch = meta(root, "gc.input_convoy_id"), meta(root, "gc.var.convoy_id")
        if not now or not launch or now == launch or not handed_out(rig, root["id"], now):
            continue
        if not has_open_member(rig, launch):
            print(f"{PREFIX}: {root['id']}: left alone: launch convoy {launch} has no open, unassigned member")
            continue
        if not DRY:
            gc(*bd(rig, "update", root["id"], "--set-metadata", f"gc.input_convoy_id={launch}"))
        print(f"{PREFIX}: {root['id']}: input convoy {now} {'would go' if DRY else 'went'} back to {launch}")


def main():
    failed = False
    scopes = [""]
    try:
        rigs = gc_json("rig", "list")
        rigs = rigs.get("rigs", []) if isinstance(rigs, dict) else rigs
        scopes += [r["name"] for r in rigs if r.get("name") and not r.get("hq")]
    except CommandError as e:
        failed = True
        print(f"{PREFIX}: {e}; checking the city store only", file=sys.stderr)
    for rig in scopes:
        try:
            keep(rig)
        except CommandError as e:
            failed = True
            print(f"{PREFIX}: {rig or 'city'}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

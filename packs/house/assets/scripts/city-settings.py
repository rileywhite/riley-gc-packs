#!/usr/bin/env python3
"""city-settings: the city's standing settings, kept in the city bead store.

Three settings change what the house orders and the mayor do. Each is on or
off, and records who changed it, when and why:

  auto-merge     on: the pr-readiness order merges a finished build's ready
                 pull request once its required GitHub checks pass: it adds
                 it to the merge queue where the branch has one, and
                 squash-merges it otherwise.
                 off (default): the pull request waits for a person.
  hold-new-work  on: the mayor launches no new builds, check fixes
                 included; running builds go on. Failed-check
                 investigations still run and file their bugs.
                 off (default): the mayor dispatches triaged work.
  checks-paused  on: GitHub Actions is out of minutes, or a person paused
                 checks. The pr-readiness order marks no pull request ready,
                 re-runs nothing and merges nothing. Only a person turns it
                 off; the order turns it on when it sees a billing stop.
                 off (default).

The values live in the city store's key-value table (`gc bd kv`), under
house.setting.<name>, so they outlast sessions and handoffs, and Dolt keeps
every change.

Usage:
  city-settings.py show              a block to put in any status report
  city-settings.py show --line       one line, for notices
  city-settings.py show --json
  city-settings.py get <name>        prints on or off
  city-settings.py set <name> on|off --reason "<why>" [--by <who>]
"""

import argparse
import datetime
import json
import os
import subprocess
import sys

SETTINGS = {
    "auto-merge": "Auto-merge",
    "hold-new-work": "Hold new work",
    "checks-paused": "Checks paused",
}
KEY = "house.setting."
CITY = os.environ.get("GC_CITY") or os.environ.get("GC_CITY_PATH") or os.getcwd()


def gc_bd(*args):
    try:
        p = subprocess.run(["gc", "bd", *args], cwd=CITY, capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", str(e)


class SettingsError(Exception):
    pass


def read_all():
    """name -> {value, by, at, reason}. Raises SettingsError if the store
    cannot be read, so callers never mistake an outage for "off"."""
    rc, out, err = gc_bd("kv", "list", "--json")
    if rc != 0:
        raise SettingsError(f"gc bd kv list failed (exit {rc}): {(err or out).strip()[-300:]}")
    try:
        data = json.loads(out)
    except ValueError:
        raise SettingsError("gc bd kv list returned no JSON")
    result = {}
    for name in SETTINGS:
        raw = data.get(KEY + name)
        try:
            v = json.loads(raw) if raw else {}
        except ValueError:
            v = {"value": str(raw)}
        if not isinstance(v, dict):
            v = {"value": str(v)}
        v["value"] = "on" if str(v.get("value", "off")).lower() == "on" else "off"
        result[name] = v
    return result


def write(name, value, reason, by):
    v = {"value": value, "by": by, "reason": reason,
         "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    rc, out, err = gc_bd("kv", "set", KEY + name, json.dumps(v, sort_keys=True))
    if rc != 0:
        raise SettingsError(f"gc bd kv set failed (exit {rc}): {(err or out).strip()[-300:]}")
    return v


def describe(v):
    bits = [x for x in (v.get("by") and f"set by {v['by']}", v.get("at")) if x]
    s = f" ({', '.join(bits)})" if bits else ""
    return s + (f": {v['reason']}" if v.get("reason") else "")


def block(s):
    width = max(len(l) for l in SETTINGS.values())
    lines = ["== City settings " + "=" * 45]
    for name, label in SETTINGS.items():
        v = s[name]
        mark = "ON " if v["value"] == "on" else "off"
        lines.append(f"  {label + ':':<{width + 1}}  {mark}{describe(v) if v['value'] == 'on' or v.get('at') else ''}")
    lines.append("=" * 62)
    return "\n".join(lines)


def line(s):
    return ", ".join(f"{SETTINGS[n].lower()} {s[n]['value'].upper() if s[n]['value'] == 'on' else 'off'}"
                     for n in SETTINGS)


def main():
    ap = argparse.ArgumentParser(description="Show or change the city's standing settings.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("show")
    sh.add_argument("--json", action="store_true")
    sh.add_argument("--line", action="store_true")
    g = sub.add_parser("get")
    g.add_argument("name", choices=list(SETTINGS))
    st = sub.add_parser("set")
    st.add_argument("name", choices=list(SETTINGS))
    st.add_argument("value", choices=["on", "off"])
    st.add_argument("--reason", required=True)
    st.add_argument("--by", default=os.environ.get("GC_AGENT") or os.environ.get("USER") or "unknown")
    a = ap.parse_args()
    try:
        if a.cmd == "set":
            if not a.reason.strip():
                ap.error("--reason must say why")
            write(a.name, a.value, a.reason.strip(), a.by)
            print(block(read_all()))
            return 0
        s = read_all()
        if a.cmd == "get":
            print(s[a.name]["value"])
        elif a.json:
            print(json.dumps(s, indent=1, sort_keys=True))
        elif a.line:
            print(line(s))
        else:
            print(block(s))
        return 0
    except SettingsError as e:
        print(f"city-settings: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

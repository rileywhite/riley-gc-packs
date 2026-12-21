#!/usr/bin/env python3
"""prune-workflow-steps: delete the step beads of long-finished workflow runs.

Build formulas (build-basic, compound-build and the rest) keep their steps as
ordinary beads, so that Gas City can retry, observe and resume each step. The
core reaper deletes only short-lived beads (wisps), so nothing ever deletes
these steps. Every build leaves dozens of closed steps and hundreds of
dependency links behind, and the store grows without limit.

Each run visits the city store and every rig store. In each one it deletes a
closed step bead when all of these hold:

  - it belongs to a workflow run: its gc.root_bead_id names a bead whose
    gc.kind is "workflow";
  - that root is closed, and was last closed or changed more than
    PRUNE_WORKFLOW_STEPS_AFTER_DAYS days ago (default 15). The pr-readiness
    order reads a run's steps for 14 days after the run closes, and the
    notify order reads them whenever the root changes, for example when its
    pull request merges;
  - it is not pinned, and is not itself a workflow root;
  - no bead that is still open depends on it, the rule `bd purge` uses. A
    step that an open follow-up bead was discovered from stays. Links from
    closed beads, such as the run's root or its drain units, are removed
    with the step;
  - no bead that is still open mentions its ID in its description, notes or
    comments, the same protection `bd prune` gives.

The workflow root itself is never deleted, so a run's result (its review
verdicts, pull request and publish status in the root's metadata) stays.
Nothing else is deleted: not tasks, bugs or other work, and not open runs.

Selection is a read-only `gc bd sql` query. Deletion is `gc bd delete
--force`, in batches. Deletion is permanent: Git history and the Dolt backups
are the only copies.

Environment (all optional):
  PRUNE_WORKFLOW_STEPS_DRY_RUN=1      print what would be deleted; delete
                                      nothing
  PRUNE_WORKFLOW_STEPS_AFTER_DAYS     age of the run, in days (default 15;
                                      at least 1)
  PRUNE_WORKFLOW_STEPS_BATCH          beads per delete call (default 200)
  PRUNE_WORKFLOW_STEPS_BUDGET_SECS    stop starting new batches after this
                                      many seconds (default 900); the rest
                                      waits for the next run
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time

PREFIX = "prune-workflow-steps"
DRY = os.environ.get("PRUNE_WORKFLOW_STEPS_DRY_RUN", "0") == "1"


def int_env(name, default, minimum):
    try:
        v = int(os.environ.get(name, "") or default)
    except ValueError:
        v = default
    return max(v, minimum)


AFTER_DAYS = int_env("PRUNE_WORKFLOW_STEPS_AFTER_DAYS", 15, 1)
BATCH = int_env("PRUNE_WORKFLOW_STEPS_BATCH", 200, 1)
BUDGET_SECS = int_env("PRUNE_WORKFLOW_STEPS_BUDGET_SECS", 900, 1)

CITY = os.environ.get("GC_CITY") or os.environ.get("GC_CITY_PATH") or os.getcwd()
START = time.monotonic()
FAILED = False


def log(msg):
    print(f"{PREFIX}: {msg}", flush=True)


def warn(msg):
    global FAILED
    FAILED = True
    print(f"{PREFIX}: {msg}", file=sys.stderr, flush=True)


def run(args, timeout=600):
    """Run a command. Returns (returncode, stdout, stderr); never raises."""
    try:
        p = subprocess.run(args, cwd=CITY, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", str(e)


def bd(rig, *args):
    """gc bd scoped to a rig store, or the city store when rig is empty."""
    return ["gc", "bd", "--rig", rig, *args] if rig else ["gc", "bd", *args]


class StoreError(Exception):
    """A read failed. Deleting on partial information is never safe, so the
    scope is skipped."""


def sql(rig, query):
    """A read-only query as a list of row dicts. Raises StoreError."""
    rc, out, err = run(bd(rig, "sql", "--json", query))
    if rc == 0:
        try:
            data = json.loads(out) if out.strip() else []
            if isinstance(data, list):
                return data
        except ValueError:
            pass
    detail = (err or out).strip().replace("\n", " ")[-300:]
    raise StoreError(f"query failed in {rig or 'the city store'} (exit {rc}): {detail}")


def rigs():
    rc, out, _ = run(["gc", "rig", "list", "--json"])
    if rc != 0:
        raise StoreError("gc rig list failed")
    try:
        data = json.loads(out)
    except ValueError:
        raise StoreError("gc rig list returned no JSON")
    if isinstance(data, dict):
        data = data.get("rigs", [])
    return [r["name"] for r in data if r.get("name") and not r.get("hq")]


def meta_field(alias, key):
    return f"JSON_UNQUOTE(JSON_EXTRACT({alias}.metadata, '$.\"{key}\"'))"


# Closed steps of closed workflow runs that are old enough. Steps that are
# themselves workflow roots are left out, so a nested run is never cut off
# from its own steps.
CANDIDATES = f"""
    FROM issues s
    JOIN issues r ON r.id = {meta_field('s', 'gc.root_bead_id')}
    WHERE s.status = 'closed'
      AND COALESCE(s.pinned, 0) = 0
      AND s.id <> r.id
      AND COALESCE({meta_field('s', 'gc.kind')}, '') <> 'workflow'
      AND r.status = 'closed'
      AND {meta_field('r', 'gc.kind')} = 'workflow'
      AND GREATEST(COALESCE(r.closed_at, r.updated_at), COALESCE(r.updated_at, r.closed_at))
          < DATE_SUB(UTC_TIMESTAMP(), INTERVAL {AFTER_DAYS} DAY)
"""

ID_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def select(rig):
    """The step IDs safe to delete in one store, and how many were held back."""
    rows = sql(rig, f"SELECT s.id AS id {CANDIDATES}")
    cand = {row["id"] for row in rows if row.get("id")}
    if not cand:
        return [], 0

    # Candidates that a bead which is not closed depends on, from both
    # dependency tables and both bead tables.
    linked = set()
    for deps in ("dependencies", "wisp_dependencies"):
        for src_table in ("issues", "wisps"):
            for row in sql(rig, f"SELECT d.depends_on_issue_id AS target FROM {deps} d "
                                f"JOIN {src_table} b ON b.id = d.issue_id "
                                f"WHERE b.status <> 'closed' "
                                f"AND d.depends_on_issue_id IN (SELECT s.id {CANDIDATES})"):
                linked.add(row["target"])

    # IDs that open beads mention in their text.
    mentioned = set()
    texts = sql(rig, "SELECT description AS a, notes AS b FROM issues WHERE status <> 'closed'")
    texts += sql(rig, "SELECT c.text AS a, '' AS b FROM comments c "
                      "JOIN issues i ON i.id = c.issue_id WHERE i.status <> 'closed'")
    for row in texts:
        for field in ("a", "b"):
            for tok in ID_TOKEN.findall(row.get(field) or ""):
                mentioned.add(tok)
                mentioned.add(tok.rstrip("._-"))

    safe = cand - mentioned - linked
    return sorted(safe), len(cand) - len(safe)


def delete(rig, ids):
    """Delete ids in batches. Returns how many were deleted."""
    done = 0
    for i in range(0, len(ids), BATCH):
        if time.monotonic() - START > BUDGET_SECS:
            log(f"{rig or 'city'}: time budget used; {len(ids) - i} left for the next run")
            break
        chunk = ids[i:i + BATCH]
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("\n".join(chunk) + "\n")
            path = f.name
        try:
            rc, out, err = run(bd(rig, "delete", "--from-file", path, "--force"))
        finally:
            os.unlink(path)
        if rc != 0:
            warn(f"{rig or 'city'}: gc bd delete failed (exit {rc}): "
                 f"{(err or out).strip().replace(chr(10), ' ')[-300:]}")
            break
        done += len(chunk)
    return done


def main():
    scopes = [""]
    try:
        scopes += rigs()
    except StoreError as e:
        warn(f"{e}; pruning the city store only")
    total = 0
    for rig in scopes:
        name = rig or "city"
        try:
            ids, held = select(rig)
        except StoreError as e:
            warn(f"{name}: {e}; skipped")
            continue
        if not ids:
            if held:
                log(f"{name}: nothing to delete ({held} old steps kept: linked or mentioned)")
            continue
        if DRY:
            log(f"{name}: would delete {len(ids)} steps ({held} kept: linked or mentioned)")
            for i in ids:
                print(i)
            continue
        n = delete(rig, ids)
        total += n
        log(f"{name}: deleted {n} of {len(ids)} steps ({held} kept: linked or mentioned)")
    if not DRY and total:
        log(f"deleted {total} steps in all")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())

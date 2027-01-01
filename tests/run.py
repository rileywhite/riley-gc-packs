#!/usr/bin/env python3
"""Run the pack test scenarios in scratch cities. See tests/README.md.

  tests/run.py                    run every scenario
  tests/run.py merge_queue ...    run the named scenarios
  tests/run.py --list             list the scenarios

Each scratch city is new, uses the packs in this checkout, and is never
started: the scenarios run the orders themselves. Its bead stores have their
own Dolt servers, which are stopped at the end.
"""
import argparse, os, queue, shutil, signal, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SCENARIOS = os.path.join(HERE, "scenarios")
PACKS = ("gc", "bd", "house", "compound-engineering")
SCENARIO_TIMEOUT_SECS = 1200
running = set()  # scenario processes, each the leader of its own group


def clean_env(root):
    """The caller's environment without anything that names a city, a bead
    store or a git repository, so a run started inside a real city cannot
    reach it. The stand-in gh comes first on PATH. Sessions are gc's own fake:
    with real ones, each mail to the mayor could wait a minute for a session
    that cannot start, and the order that sent it ran out of time."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GC_", "BD_", "BEADS_", "GIT_", "GH_", "GITHUB_"))}
    env.update(PATH=os.path.join(root, "bin") + os.pathsep + env["PATH"], GC_CITY=os.path.join(root, "city"),
               PACK_TEST_ROOT=root, GC_SESSION="fake")
    return env


def setup(root):
    """Create the scratch city, one rig and the rig's bare origin."""
    env, city, rig, origin = clean_env(root), f"{root}/city", f"{root}/rig", f"{root}/origin.git"

    def sh(*cmd, cwd=root):
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
        if p.returncode:
            raise RuntimeError(f"{' '.join(cmd)} failed ({p.returncode}):\n{(p.stderr or p.stdout)[-2000:]}")

    os.makedirs(f"{root}/logs")
    shutil.copytree(os.path.join(REPO, "packs"), f"{root}/packs", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(HERE, "bin"), f"{root}/bin")
    sh("git", "init", "-q", "--bare", "-b", "main", origin)
    sh("git", "init", "-q", "-b", "main", rig)
    for k, v in (("user.name", "test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false"),
                 (f"url.{origin}.insteadOf", "https://github.com/example/app.git")):
        sh("git", "config", k, v, cwd=rig)
    sh("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=rig)
    sh("git", "remote", "add", "origin", "https://github.com/example/app.git", cwd=rig)
    # One bead store, as in the cities these packs run in. gc 1.6 gives a new
    # city split storage, where `gc bd kv set` (city-settings.py) is refused.
    sh("gc", "init", "--no-start", "--storage", "single", "--name", "packtest", city)
    with open(f"{city}/pack.toml", "w") as f:
        f.write('[pack]\nname = "packtest"\nschema = 2\n')
        for p in PACKS:
            f.write(f'\n[imports.{p}]\nsource = "{root}/packs/{p}"\n')
    sh("gc", "import", "install", cwd=city)
    sh("gc", "rig", "add", rig, "--name", "t", "--prefix", "t", cwd=city)
    sh("git", "push", "-q", "origin", "main", cwd=rig)
    sh("git", "fetch", "-q", "origin", cwd=rig)


def stop_processes(base):
    """Stop everything that names this run's own directory on its command
    line: the Dolt servers, their proxies and any order still running. bd
    starts a stopped server again, so look until nothing is left."""
    clear = 0
    for _ in range(40):
        out = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True).stdout
        found = [int(l.split(None, 1)[0]) for l in out.splitlines() if f"{base}/" in l]
        clear = 0 if found else clear + 1
        if clear == 3:
            return
        for pid in found:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        time.sleep(0.5)
    print(f"still running, stop them by hand: ps -axo pid=,args= | grep {base}")


def stop_scenario(p):
    """Stop a scenario and the commands it is running."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_scenario(root, name, number):
    log = f"{root}/logs/{name}.log"
    env = dict(clean_env(root), PACK_TEST_NUMBER=str(number), PYTHONPATH=HERE, PYTHONUNBUFFERED="1",
               PYTHONDONTWRITEBYTECODE="1")
    start = time.time()
    with open(log, "w") as f:
        p = subprocess.Popen([sys.executable, os.path.join(SCENARIOS, name + ".py")], env=env, stdout=f,
                             stderr=subprocess.STDOUT, start_new_session=True)
        running.add(p)
        try:
            code = p.wait(timeout=SCENARIO_TIMEOUT_SECS)
        except subprocess.TimeoutExpired:
            stop_scenario(p)
            code = "timeout"
        running.discard(p)
    with open(log) as f:
        lines = f.read().splitlines()
    passed, failed = [[l for l in lines if l.startswith(w)] for w in ("PASS ", "FAIL ")]
    # A scenario that ran to its end prints END, or exits 1 after a FAIL line.
    # Anything else stopped early, and its last lines say why.
    ended = lines[-1:] == ["END"] or (code == 1 and failed and "Traceback (most recent call last):" not in lines)
    problems = failed + ([] if ended else [f"stopped early (exit {code})", *lines[-8:]])
    return code == 0 and passed and not problems, len(passed), problems, time.time() - start


def main():
    names = sorted(f[:-3] for f in os.listdir(SCENARIOS) if f.endswith(".py"))
    ap = argparse.ArgumentParser(description="Run the pack test scenarios in scratch cities.")
    ap.add_argument("scenarios", nargs="*", metavar="scenario", help="default: all of them")
    ap.add_argument("--list", action="store_true", help="list the scenarios and exit")
    ap.add_argument("--jobs", type=int, default=3, help="how many scratch cities to use at once (default 3)")
    ap.add_argument("--keep", action="store_true", help="keep the scratch cities and logs even when all pass")
    a = ap.parse_args()
    if a.list:
        print("\n".join(names))
        return 0
    unknown = set(a.scenarios) - set(names)
    if unknown:
        ap.error(f"no such scenario: {', '.join(sorted(unknown))}; see --list")
    missing = [t for t in ("gc", "bd", "dolt", "git", "jq") if not shutil.which(t)]
    if missing:
        ap.error(f"not on PATH: {', '.join(missing)}")

    # Clean up when the run is stopped, too.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    todo, wanted = queue.Queue(), a.scenarios or names
    for i, n in enumerate(wanted, 1):
        todo.put((i, n))
    base = os.path.realpath(tempfile.mkdtemp(prefix="packtest-"))
    roots, failures, say, stopping = [], [], threading.Lock(), threading.Event()

    def worker(root):
        while True:
            try:
                number, name = todo.get_nowait()
            except queue.Empty:
                return
            ok, count, problems, secs = run_scenario(root, name, number)
            if stopping.is_set():
                return
            with say:
                print(f"{'ok  ' if ok else 'FAIL'} {name} ({count} checks passed, {secs:.0f}s)", flush=True)
                for p in problems:
                    print(f"     {p}")
                if not ok:
                    failures.append(name)
                    print(f"     log: {root}/logs/{name}.log", flush=True)

    try:
        for i in range(max(1, min(a.jobs, len(wanted)))):
            roots.append(f"{base}/{i + 1}")
            os.makedirs(roots[-1])
            setup(roots[-1])
        threads = [threading.Thread(target=worker, args=(r,), daemon=True) for r in roots]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        stopping.set()
        for p in list(running):
            stop_scenario(p)
        stop_processes(base)
        if a.keep or failures:
            print(f"kept: {base}")
        else:
            shutil.rmtree(base, ignore_errors=True)
    print(f"{len(wanted) - len(failures)} of {len(wanted)} scenarios passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

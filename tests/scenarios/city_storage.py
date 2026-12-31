"""The house doctor check that says whether the city's storage is supported."""
from scenario import *
import shutil

CHECK = f"{ROOT}/packs/house/doctor/city-storage/run.sh"


def doctor(city=CITY):
    """What `gc doctor` reports for the check in this city."""
    env = {**os.environ, "GC_CITY": city}
    p = subprocess.run(["gc", "doctor", "--json", "--check", "house:city-storage"], cwd=city, env=env, capture_output=True, text=True)
    print(p.stdout[-1500:], p.stderr[-500:])
    return p.stdout


def with_gc(version, layout):
    """The check's exit code and text with a stand-in gc. The storage line is
    copied from the real `gc storage status`."""
    folder = f"{ROOT}/fake-gc"
    os.makedirs(folder, exist_ok=True)
    with open(f"{folder}/gc", "w") as f:
        f.write(f'#!/bin/sh\ncase "$1" in version) echo "{version}";; storage) echo "city: x"; echo "{layout}";; esac\n')
    os.chmod(f"{folder}/gc", 0o755)
    p = subprocess.run([CHECK], env={**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"}, capture_output=True, text=True)
    return p.returncode, p.stdout


out = doctor()
check("a city with single storage passes, and says what to read before an upgrade", "single storage; before you upgrade gc past 1.6" in out, out[-600:])

split = f"{ROOT}/split-city"
must("gc", "init", "--no-start", "--storage", "split", "--name", "splittest", split, cwd=ROOT)
shutil.copy(f"{CITY}/pack.toml", f"{split}/pack.toml")
must("env", f"GC_CITY={split}", "gc", "import", "install", cwd=split)
out = doctor(split)
check("a city with split storage gets a warning", "this city uses split storage" in out, out[-600:])

single = "[storage] configured: false"
equal("gc 1.6 passes", with_gc("1.6.1", single)[0], 0)
for version in ("1.7.0", "1.10.2", "2.0.0"):
    code, text = with_gc(version, single)
    equal(f"gc {version} gets a warning", (code, "have not been checked with" in text), (1, True))
equal("no answer about storage gets a warning", with_gc("1.6.1", "")[0], 1)
end()

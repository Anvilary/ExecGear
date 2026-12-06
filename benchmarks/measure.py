"""Compare blocking native, simulated yielding and ExecGear using local fixtures."""

import argparse
import hashlib
import json
import os
import platform
import select
import signal
import statistics
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
CASES = {
    "noop": ["true"],
    "paced": [PY, "-c", 'import time; print("start",flush=True);time.sleep(2.2);print("done")'],
    "failure": [PY, "-c", 'import sys; print("diagnostic",file=sys.stderr);raise SystemExit(23)'],
    **{name: [PY, "-u", str(ROOT / "benchmarks/workloads.py"), name]
       for name in ("build", "backup", "deploy", "data")},
}


def measure(name, mode, directory, env):
    path = directory / "receipt.log"
    args = CASES[name]
    if mode == "execgear":
        args = [PY, "-m", "execgear", "run", "--timeout", "90", "--", *args]
    start = time.perf_counter()
    wakeups = 0
    with path.open("wb") as out:
        p = sp.Popen(args, cwd=ROOT, env=env, stdout=out, stderr=sp.STDOUT, start_new_session=True)
        try:
            if mode == "yield_1s":
                with os.fdopen(os.pidfd_open(p.pid), "rb", buffering=0) as fd:
                    while not select.select([fd], [], [], 1)[0]:
                        wakeups += 1
                        if time.perf_counter() - start > 100:
                            raise TimeoutError("benchmark fixture exceeded outer limit")
            rc = p.wait(timeout=100)
        except BaseException:
            # For ExecGear, the inner deadline owns the detached workload. Send
            # TERM to the caller first so its normal cancellation path runs.
            if p.poll() is None:
                if mode == "execgear":
                    p.terminate()
                    try:
                        p.wait(timeout=5)
                    except sp.TimeoutExpired:
                        p.kill()
                        p.wait()
                else:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
            raise
    elapsed = time.perf_counter() - start
    expected = 23 if name in {"failure", "deploy"} else 0
    if rc != expected:
        raise RuntimeError(f"{name}/{mode}: unexpected exit {rc}: {path.read_bytes()[-1024:]!r}")
    receipt_bytes = None
    if mode == "execgear":
        receipt_bytes = path.stat().st_size
        result = json.loads(path.read_text())
        if result["returncode"] != rc or result["state"] != ("failed" if rc else "succeeded"):
            raise RuntimeError("unexpected ExecGear outcome")
        path = Path(result["log"])
        if result["bytes"] != path.stat().st_size:
            raise RuntimeError("log size mismatch")
    log = path.read_bytes()
    return {"mode": mode, "seconds": round(elapsed, 6), "returncode": rc, "simulated_wait_expirations": wakeups, "log_bytes": len(log), "sha256": hashlib.sha256(log).hexdigest(), "receipt_bytes": receipt_bytes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=["noop", "paced", "failure"])
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("trials must be positive")
    modes = ["direct", "yield_1s", "execgear"]
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, EXECGEAR_HOME=str(Path(tmp) / "state"), LC_ALL="C", PYTHONUNBUFFERED="1")
        for name in args.cases:
            samples = [measure(name, modes[(i+j) % 3], Path(tmp), env)
                       for i in range(args.trials) for j in range(3)]
            if len({s["sha256"] for s in samples}) != 1:
                raise RuntimeError(f"combined output differs: {name}")
            medians = {mode: statistics.median(s["seconds"] for s in samples if s["mode"] == mode)
                       for mode in modes}
            results[name] = {"median_seconds": medians, "samples": samples}
    print(json.dumps({"platform": platform.platform(), "python": platform.python_version(), "trials": args.trials, "cases": results}, indent=2))


if __name__ == "__main__":
    main()

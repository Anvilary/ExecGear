"""Linux process-level contract tests; each test owns a private temporary state root."""

import concurrent.futures
import json
import os
import signal
import subprocess as sp
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-m", "execgear"]
PY = sys.executable


class Jobs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "state"
        self.env = dict(os.environ, EXECGEAR_HOME=str(self.root), PYTHONPATH=str(ROOT))
        self.addCleanup(self.cleanup_jobs)

    def cleanup_jobs(self):
        for path in self.root.glob("*/state.json"):
            # Never signal a PID loaded from disk. Every test workload also has
            # a bounded lifetime or inner deadline in case the worker is lost.
            sp.run([*CLI, "cancel", path.parent.name], check=False, env=self.env,
                   stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=9)

    def cli(self, *args, check=False, **kw):
        return sp.run([*CLI, *args], env=self.env, capture_output=True,
                      check=check, timeout=9, **kw)

    def result(self, proc, code=0):
        self.assertEqual(proc.returncode, code, (proc.stdout, proc.stderr))
        return json.loads(proc.stdout)

    def start(self, *args):
        return self.cli("start", *args, check=True).stdout.decode().strip()

    def test_exact_bytes_and_bounded_tail(self):
        raw = bytes(range(256)) * 8192
        r = self.result(self.cli("run", "--", PY, "-c",
            'import os; os.write(1,bytes(range(256))*8192);os.write(2,b"LAST"); raise SystemExit(47)'), 47)
        self.assertEqual(r["state"], "failed")
        self.assertEqual(r["returncode"], 47)
        self.assertLessEqual(len(r["tail"]), 1024)
        self.assertTrue(r["tail"].endswith("LAST"))
        self.assertEqual(Path(r["log"]).read_bytes(), raw + b"LAST")
        self.assertEqual(r["bytes"], len(raw) + 4)

    def test_argv_cwd_env_stdin(self):
        self.env["SENTINEL"] = "ok"
        wd = self.root.parent
        r = self.result(self.cli("run", "--", PY, "-c",
            'import os,sys; print(os.getcwd(),os.environ["SENTINEL"],sys.argv[1],repr(input()) if sys.stdin.read() else "EOF")',
            "$HOME;not a command", cwd=wd))
        self.assertEqual(Path(r["log"]).read_text().strip(), f"{wd} ok $HOME;not a command EOF")
        self.assertNotIn("tail", r)

    def test_exec_error_is_not_child_exit(self):
        r = self.result(self.cli("run", "--", "/nonexistent-execgear-command"), 126)
        self.assertEqual(r["state"], "launch_error")
        self.assertIsNone(r["returncode"])

    def test_natural_signal_not_misclassified_as_timeout(self):
        r = self.result(self.cli("run", "--", PY, "-c",
            "import os,signal;os.kill(os.getpid(),signal.SIGTERM)"), 143)
        self.assertEqual((r["state"], r["returncode"]), ("failed", -15))

    def test_timeout_term_and_escalate_group(self):
        path = self.root.parent / "escaped"
        ready = self.root.parent / "term-handler-ready"
        code = f"""import os,signal,time,pathlib
signal.signal(signal.SIGTERM,signal.SIG_IGN)
if not os.fork():
 time.sleep(4.5);pathlib.Path({str(path)!r}).touch()
else:
 pathlib.Path({str(ready)!r}).touch();time.sleep(7)
"""
        r = self.result(self.cli("run", "--timeout", "2.5", "--", PY, "-c", code), 124)
        self.assertTrue(ready.exists(), "fixture did not install its TERM handler before the deadline")
        self.assertEqual((r["state"], r["returncode"]), ("timed_out", -9))
        time.sleep(2.1)
        self.assertFalse(path.exists())

    def test_cancellation_and_idempotent_terminal_wait(self):
        j = self.start("--timeout", "10", "--checkpoint", "ready", "--", PY, "-c",
            f'import signal,time,sys,subprocess; signal.signal(signal.SIGTERM,lambda *_:sys.exit(0)); subprocess.check_call({CLI!r}+["mark","ready"]);time.sleep(8)')
        self.assertEqual(self.result(self.cli("wait", j, "--until", "ready"))["state"], "checkpoint")
        r = self.result(self.cli("cancel", j), 130)
        self.assertEqual((r["state"], r["returncode"]), ("cancelled", 0))
        self.assertEqual(self.result(self.cli("wait", j), 130), r)
        self.assertEqual(self.result(self.cli("cancel", j), 130), r)

    def test_checkpoint_multiple_waiters_and_unreached(self):
        # Workload waits for explicit release, not a fragile scheduling interval.
        release = self.root.parent / "release"
        code = f'''import subprocess,time,pathlib
subprocess.check_call({CLI!r}+["mark","ready"])
end=time.monotonic()+5
while not pathlib.Path({str(release)!r}).exists() and time.monotonic()<end: time.sleep(.02)
'''
        j = self.start("--timeout", "6", "--checkpoint", "ready", "--checkpoint", "skipped", "--", PY, "-c", code)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            fs = [pool.submit(self.cli, "wait", j, "--until", "ready") for _ in range(3)]
            self.assertTrue(all(self.result(f.result())["checkpoint"] == "ready" for f in fs))
        release.touch()
        self.assertEqual(self.result(self.cli("wait", j, "--until", "skipped"))["state"], "succeeded")
        self.assertEqual(self.result(self.cli("wait", j, "--until", "ready"))["state"], "succeeded")

    def test_concurrent_jobs(self):
        path = self.root.parent
        js = [self.start("--timeout", "3", "--", PY, "-c",
            f"from pathlib import Path;import time;Path({str(path/i)!r}).touch();\nwhile not Path({str(path/k)!r}).exists():time.sleep(.02)")
              for i, k in [("a", "b"), ("b", "a")]]
        for j in js:
            self.assertEqual(self.result(self.cli("wait", j))["job"], j)

    def test_killed_observer_reconnects(self):
        release = self.root.parent / "release"
        p = sp.Popen([*CLI, "run", "--timeout", "5", "--checkpoint", "ready", "--", PY, "-c",
            f'import pathlib,time,subprocess; subprocess.check_call({CLI!r}+["mark","ready"]);\nwhile not pathlib.Path({str(release)!r}).exists(): time.sleep(.02)\nprint("done")'],
            env=self.env, stdout=sp.DEVNULL)
        try:
            j = self.wait_for_mark("ready")
            p.kill()
            p.wait(timeout=2)
            self.assertEqual(json.loads(self.cli("list").stdout)["job"], j)
            release.touch()
            r = self.result(self.cli("wait", j))
            self.assertEqual(Path(r["log"]).read_text(), "done\n")
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=2)

    def wait_for_mark(self, name):
        deadline = time.monotonic() + 4
        while not (paths := list(self.root.glob("*/mark-" + name))):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)
        return paths[0].parent.name

    def test_run_forwards_sigterm(self):
        p = sp.Popen([*CLI, "run", "--timeout", "5", "--checkpoint", "ready", "--", PY, "-c",
            f'import subprocess,time;subprocess.check_call({CLI!r}+["mark","ready"]);time.sleep(7)'],
            env=self.env, stdout=sp.PIPE)
        try:
            j = self.wait_for_mark("ready")
            p.terminate()
            out, _ = p.communicate(timeout=3)
            self.assertEqual(p.returncode, 130)
            self.assertEqual(json.loads(out)["job"], j)
        finally:
            if p.poll() is None:
                p.kill()
            p.communicate(timeout=2)

    def test_worker_crash_wakes_waiters_without_inventing_exit_code(self):
        # Kill only the worker of this bounded fixture. The command self-exits.
        j = self.start("--timeout", "3", "--checkpoint", "ready", "--", PY, "-c",
            f'import os,subprocess,time;print(os.getppid(),flush=True);subprocess.check_call({CLI!r}+["mark","ready"]);time.sleep(.8)')
        ready = self.result(self.cli("wait", j, "--until", "ready"))
        pid = int(Path(ready["log"]).read_text())
        # Use a pidfd for the test signal, not a stale disk PID.
        fd = os.pidfd_open(pid)
        try:
            signal.pidfd_send_signal(fd, signal.SIGKILL)
        finally:
            os.close(fd)
        for op in [("wait", j), ("wait", j, "--until", "ready"), ("cancel", j)]:
            r = self.result(self.cli(*op), 125)
            self.assertEqual(r["state"], "lost")
            self.assertIsNone(r["returncode"])
        time.sleep(.85)  # Fixture self-exits before temporary state is removed.

    def test_large_valid_timeout(self):
        self.result(self.cli("run", "--timeout", "604800", "--", "true"))

    def test_reject_invalid_arguments(self):
        for args in [("wait", "../.."), ("start", "--checkpoint", "../x", "--", "true"),
                     ("run", "--timeout", "nan", "--", "true"), ("run", "--timeout", "0", "--", "true"),
                     ("start", "--")]:
            self.assertNotEqual(self.cli(*args).returncode, 0)
        self.root.mkdir(exist_ok=True)
        self.root.chmod(0o755)
        self.assertNotEqual(self.cli("run", "--", "true").returncode, 0)
        self.root.chmod(0o700)

    def test_ignored_sigchld_preserves_nonzero_exit(self):
        # SIG_IGN survives exec; Python's usual Popen.wait fallback can report zero.
        wrapper = 'import os,signal,sys;signal.signal(signal.SIGCHLD,signal.SIG_IGN);os.execv(sys.argv[1],sys.argv[1:])'
        proc = sp.run([PY, "-c", wrapper, *CLI, "run", "--", PY, "-c", "raise SystemExit(47)"], check=False,
                      env=self.env, capture_output=True, timeout=9)
        r = self.result(proc, 47)
        self.assertEqual((r["state"], r["returncode"]), ("failed", 47))

    def test_sigterm_between_worker_launch_and_caller_attachment(self):
        # Deterministic interleaving: the production launch returns a real job,
        # then SIGTERM is delivered before run_job receives its handle.
        wrapper = '''import os,signal,sys
from execgear import cli
original=cli.launch
def launch(*a,**kw):
    d=original(*a,**kw)
    os.kill(os.getpid(),signal.SIGTERM)
    return d
cli.launch=launch
raise SystemExit(cli.main(sys.argv[1:]))
'''
        proc = sp.run([PY, "-c", wrapper, "run", "--timeout", "4", "--", PY, "-c", "import time;time.sleep(3)"], check=False,
                      env=self.env, capture_output=True, timeout=9)
        r = self.result(proc, 130)
        self.assertEqual(r["state"], "cancelled")
        self.assertEqual(self.result(self.cli("wait", r["job"]), 130), r)

    def test_sigint_before_admission_skips_workload(self):
        wrapper = '''import os,signal,sys
from execgear import cli
original=cli.launch
def launch(*a,**kw):
    os.kill(os.getpid(),signal.SIGINT)
    return original(*a,**kw)
cli.launch=launch
raise SystemExit(cli.main(sys.argv[1:]))
'''
        marker = self.root.parent / "ran"
        proc = sp.run([PY, "-c", wrapper, "run", "--timeout", "3", "--", PY, "-c",
                       f'from pathlib import Path; Path({str(marker)!r}).touch()'], check=False,
                      env=self.env, capture_output=True, timeout=9)
        r = self.result(proc, 130)
        self.assertEqual((r["state"], r["returncode"]), ("cancelled", None))
        self.assertFalse(marker.exists())

    def test_corrupt_state_never_reports_success(self):
        r = self.result(self.cli("run", "--", "true"))
        path = self.root / r["job"] / "state.json"
        state = json.loads(path.read_text())
        state["returncode"] = 47
        path.write_text(json.dumps(state))
        p = self.cli("wait", r["job"])
        self.assertEqual(p.returncode, 125)
        self.assertIn(b"inconsistent", p.stderr)
        self.assertEqual(p.stdout, b"")

    def test_impossible_returncodes_fail_closed(self):
        r = self.result(self.cli("run", "--", PY, "-c", "raise SystemExit(47)"), 47)
        path = self.root / r["job"] / "state.json"
        state = json.loads(path.read_text())
        for rc in (256, 512, -128, -signal.NSIG, True, 1.5):
            with self.subTest(rc=rc):
                path.write_text(json.dumps(state | {"returncode": rc}))
                p = self.cli("wait", r["job"])
                self.assertEqual(p.returncode, 125)
                self.assertIn(b"invalid return code", p.stderr)
                self.assertEqual(p.stdout, b"")
        for rc in (1, 255, -signal.SIGTERM, -(signal.NSIG - 1)):
            with self.subTest(rc=rc):
                path.write_text(json.dumps(state | {"returncode": rc}))
                self.assertEqual(self.result(self.cli("wait", r["job"]), rc if rc > 0 else 128 - rc)["returncode"], rc)

    def test_log_removed_or_replaced_before_finalization(self):
        for rc in (0, 47):
            for replace in (False, True):
                with self.subTest(rc=rc, replace=replace):
                    code = f"""import os, pathlib
p = pathlib.Path(os.environ["EXECGEAR_HOME"]) / os.environ["EXECGEAR_JOB"] / "output.log"
os.write(1, b"original")
p.unlink()
if {replace!r}:
    p.write_text("replacement")
raise SystemExit({rc})
"""
                    r = self.result(self.cli("run", "--timeout", "4", "--", PY, "-c", code), rc)
                    self.assertEqual(r["returncode"], rc)
                    self.assertEqual(r["state"], "failed" if rc else "succeeded")
                    self.assertEqual(r["bytes"], 8)
                    self.assertIn("diagnostic_error", r)
                    self.assertNotIn("tail", r)
                    self.assertEqual(self.result(self.cli("wait", r["job"]), rc), r)

    def test_list_continues_past_damaged_job(self):
        good = self.result(self.cli("run", "--", "true"))
        bad = self.root / ("0" * 32)
        bad.mkdir(mode=0o700)
        (bad / "gate-").touch()
        (bad / "state.json").write_text("invalid json")
        p = self.cli("list")
        self.assertEqual(p.returncode, 125)
        self.assertIn(bad.name.encode(), p.stderr)
        self.assertEqual([json.loads(line)["job"] for line in p.stdout.splitlines()], [good["job"]])

    def test_missing_log_preserves_authoritative_failure(self):
        r = self.result(self.cli("run", "--", PY, "-c", "raise SystemExit(47)"), 47)
        Path(r["log"]).unlink()
        recovered = self.result(self.cli("wait", r["job"]), 47)
        self.assertEqual(recovered["state"], "failed")
        self.assertIn("diagnostic_error", recovered)

    def test_metadata_log_path_is_not_trusted(self):
        r = self.result(self.cli("run", "--", PY, "-c", 'print("own output");raise SystemExit(47)'), 47)
        secret = self.root.parent / "secret"
        secret.write_text("do not read")
        path = self.root / r["job"] / "state.json"
        state = json.loads(path.read_text())
        state["log"] = str(secret)
        path.write_text(json.dumps(state))
        recovered = self.result(self.cli("wait", r["job"]), 47)
        self.assertEqual(recovered["tail"], "own output\n")
        self.assertEqual(recovered["log"], r["log"])

    def test_refuse_symlink_job_and_log(self):
        self.root.mkdir(mode=0o700)
        fake = self.root / ("a" * 32)
        fake.symlink_to(self.root.parent, target_is_directory=True)
        self.assertEqual(self.cli("wait", fake.name).returncode, 125)
        fake.unlink()
        r = self.result(self.cli("run", "--", PY, "-c", "raise SystemExit(7)"), 7)
        log = Path(r["log"])
        log.unlink()
        secret = self.root.parent / "secret"
        secret.write_text("do not read")
        log.symlink_to(secret)
        recovered = self.result(self.cli("wait", r["job"]), 7)
        self.assertIn("diagnostic_error", recovered)
        self.assertNotIn("tail", recovered)

    def test_concurrent_cancel_and_wait(self):
        j = self.start("--timeout", "4", "--checkpoint", "ready", "--", PY, "-c",
            f'import subprocess,time;subprocess.check_call({CLI!r}+["mark","ready"]);time.sleep(6)')
        self.result(self.cli("wait", j, "--until", "ready"))
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            fs = [pool.submit(self.cli, op, j) for op in ["wait", "cancel", "cancel", "wait", "cancel", "wait"]]
            results = [self.result(f.result(), 130) for f in fs]
        self.assertTrue(all(r == results[0] for r in results))

    def test_worker_import_uses_exact_package(self):
        # The installed CLI may run in an arbitrary checkout. A same-named
        # package in that cwd must not replace its detached worker.
        wd = self.root.parent / "checkout"
        wd.mkdir()
        shadow = wd / "execgear"
        shadow.mkdir()
        (shadow / "__init__.py").write_text('raise RuntimeError("shadow package")\n')
        wrapper = 'import sys; sys.path.insert(0,sys.argv.pop(1)); from execgear.cli import main; raise SystemExit(main())'
        proc = sp.run([PY, "-I", "-c", wrapper, str(ROOT), "run", "--", "true"], check=False,
                      cwd=wd, env=self.env, capture_output=True, timeout=9)
        self.assertEqual(self.result(proc)["state"], "succeeded")

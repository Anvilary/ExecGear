import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from execgear import control, jobs, state, supervisor


class Internals(unittest.TestCase):
    def test_worker_spawn_failure_is_retained_and_not_running(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"EXECGEAR_HOME": tmp}):
            with (patch.object(jobs.subprocess, "Popen", side_effect=OSError("injected admission failure")),
                  self.assertRaises(OSError)):
                jobs.launch(["true"], 1, [])
            d, = Path(tmp).iterdir()
            result = jobs.observe(d, block=False)
            self.assertEqual((result["state"], result["returncode"]), ("supervisor_error", None))
            self.assertIn("injected", result["error"])

    def test_cancel_intent_survives_saturated_fifo(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            os.mkfifo(d / "control", 0o600)
            fd = os.open(d / "control", os.O_RDWR | os.O_NONBLOCK)
            try:
                while True:
                    try:
                        os.write(fd, b"x" * 4096)
                    except BlockingIOError:
                        break
                self.assertTrue(control.request_cancel(d))
                self.assertTrue(control.cancel_pending(d))
            finally:
                os.close(fd)

    def test_missing_wait_status_does_not_invent_zero(self):
        class Child:
            pid = 123
            returncode = None
        p = Child()
        with (patch.object(supervisor.os, "waitpid", side_effect=ChildProcessError),
              self.assertRaises(ChildProcessError)):
            supervisor.reap(p)
        self.assertIsNone(p.returncode)

    def test_finish_without_diagnostics_preserves_outcome(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / ("a" * 32)
            d.mkdir(mode=0o700)
            state.finish(d, {"job": d.name, "checkpoints": []},
                         {"state": "failed", "returncode": 47})
            result = state.load_state(d)
            self.assertEqual(result["returncode"], 47)
            self.assertIsNone(result["bytes"])
            self.assertIn("diagnostic_error", result)

    def test_state_file_is_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            state.store(path, {"a": 1})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(path.read_text()), {"a": 1})

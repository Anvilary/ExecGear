"""Admit jobs, launch detached workers, and observe their lock-backed state."""

import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack
from pathlib import Path

from .control import request_cancel
from .state import NAME, finish, home, load, load_state, open_regular, store, valid_marks

LOCK = fcntl.flock
# Import the exact package used by the caller, not a same-named module in the
# workload's working directory or PYTHONPATH. -I also works on Python 3.10.
WORKER_BOOTSTRAP = (
    "import sys; sys.path.insert(0, sys.argv.pop(1)); "
    "from execgear.supervisor import worker_main; worker_main()"
)


def launch(cmd, timeout, marks, *, cancellation_requested=lambda: False):
    if not cmd or not hasattr(os, "pidfd_open"):
        raise ValueError("a command and Linux pidfd support are required")
    if not valid_marks(marks):
        raise ValueError("supply up to 16 unique checkpoint names")
    # Detect unsupported kernels or seccomp policy before admitting a workload.
    os.close(os.pidfd_open(os.getpid()))
    key = uuid.uuid4().hex
    root = home()
    d = root / key
    staging = root / ("." + key)
    staging.mkdir(mode=0o700)
    try:
        with ExitStack() as stack:
            gates = {}
            for name in ["", *marks]:
                fd = os.open(staging / ("gate-" + name), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                stack.callback(os.close, fd)
                LOCK(fd, fcntl.LOCK_EX)
                gates[name] = fd
            os.mkfifo(staging / "control", 0o600)
            fifo = os.open(staging / "control", os.O_RDWR | os.O_NONBLOCK)
            stack.callback(os.close, fifo)
            (staging / "output.log").touch(mode=0o600)
            state = {"job": key, "state": "running", "log": str(d / "output.log"), "started": time.time(), "checkpoints": marks}
            store(staging / "state.json", state)
            staging.rename(d)  # Discovery sees complete files with held locks.
            try:
                if cancellation_requested():
                    request_cancel(d)
                spec = json.dumps([str(d), timeout, gates, fifo])
                subprocess.Popen(
                    [sys.executable, "-I", "-c", WORKER_BOOTSTRAP,
                     str(Path(__file__).resolve().parent.parent), spec, *cmd],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    start_new_session=True, pass_fds=(*gates.values(), fifo),
                )
            except OSError as exc:
                # No worker was admitted. Retain the job handle and explicit failure.
                finish(d, state, {"state": "supervisor_error", "returncode": None, "error": str(exc)[:512]})
                raise
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return d


def observe(d, *, block, until=None):
    if until is not None and (not NAME.fullmatch(until) or until not in load_state(d)["checkpoints"]):
        raise ValueError("unknown checkpoint")
    with os.fdopen(open_regular(d / ("gate-" + (until or "")), os.O_RDONLY), "rb") as gate:
        released = True
        try:
            LOCK(gate, fcntl.LOCK_SH | (0 if block else fcntl.LOCK_NB))
        except BlockingIOError:
            released = False
        state = load_state(d)
        if state["state"] == "running" and released:
            if until and (d / ("mark-" + until)).exists():
                # A reached milestone alone is not proof the supervisor still lives.
                state = observe(d, block=False)
                if state["state"] == "running":
                    mark = load(d / ("mark-" + until))
                    if not isinstance(mark, dict) or mark.get("checkpoint") != until:
                        raise ValueError("invalid checkpoint metadata")
                    state.update(state="checkpoint", checkpoint=until)
            else:
                state.update(state="lost", returncode=None)
        return state

"""The detached worker is the sole owner of its workload's process group."""

import fcntl
import json
import os
import selectors
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

from .control import cancel_pending, request_cancel
from .state import finish, load_state, log_metadata, open_regular, store

GRACE = 1.0


def kill_group(p, sig):
    # The worker is single-threaded, owns the leader, and restores SIGCHLD to
    # SIG_DFL before spawning it. The unreaped leader's PID cannot be recycled.
    with suppress(ProcessLookupError):
        os.killpg(p.pid, sig)


def reap(p):
    # Unlike subprocess.wait(), waitpid does not substitute zero on ECHILD.
    # If the kernel cannot provide the authoritative status, fail closed.
    _, status = os.waitpid(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    return p.returncode


def supervise(d, timeout, gates, fifo, cmd):
    """Block on process death, explicit messages or the next real deadline."""
    if cancel_pending(d):
        return {"state": "cancelled", "returncode": None}
    env = dict(os.environ, EXECGEAR_JOB=d.name, EXECGEAR_HOME=str(d.parent))
    with (os.fdopen(open_regular(d / "output.log", os.O_WRONLY | os.O_APPEND), "ab", buffering=0) as log,
          selectors.DefaultSelector() as sel):
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                 start_new_session=True, env=env)
        except OSError as exc:
            return {"state": "launch_error", "returncode": None, "error": str(exc)[:512]}
        reason = None
        stopping = False
        deadline = time.monotonic() + timeout if timeout is not None else None
        try:
            fd = os.pidfd_open(p.pid)
            with os.fdopen(fd, "rb", buffering=0):
                sel.register(fd, selectors.EVENT_READ)
                sel.register(fifo, selectors.EVENT_READ)
                buf = b""
                while True:
                    remaining = None if deadline is None else max(0, deadline - time.monotonic())
                    ready = {k.fd for k, _ in sel.select(remaining)}
                    if fd in ready:
                        break  # Observable natural completion wins simultaneous events.
                    if fifo in ready:
                        buf += os.read(fifo, 4096)
                        *messages, buf = buf.split(b"\n")
                        for msg in messages:
                            if msg.startswith(b"mark:"):
                                try:
                                    name = msg[5:].decode("ascii")
                                except UnicodeDecodeError:
                                    continue
                                if name and name in gates:
                                    store(d / ("mark-" + name), {"checkpoint": name, "at": time.time()})
                                    fcntl.flock(gates.pop(name), fcntl.LOCK_UN)
                        # Only trusted local clients write the FIFO. Discard an
                        # overlong unterminated record rather than growing memory.
                        if len(buf) > 128:
                            buf = b""
                    expired = deadline is not None and time.monotonic() >= deadline
                    if reason is None:
                        if cancel_pending(d):
                            reason = "cancelled"
                        elif expired:
                            reason = "timed_out"
                    if reason and not stopping:
                        kill_group(p, signal.SIGTERM)
                        deadline = time.monotonic() + GRACE
                        stopping = True
                    elif stopping and expired:
                        break
        finally:
            # Even on natural leader exit, do not leave ordinary same-group helpers.
            # Signal while the leader's PID is still reserved, then reap it exactly once.
            kill_group(p, signal.SIGKILL)
            rc = reap(p)
        return ({"state": reason or ("succeeded" if rc == 0 else "failed"), "returncode": rc}
                | log_metadata(d, log.fileno()))


def worker_main():
    path, timeout, gates, fifo = json.loads(sys.argv[1])
    d = Path(path)
    # An ignored SIGCHLD survives exec() and causes kernel auto-reaping. Normalize
    # it BEFORE creating the workload so neither PID identity nor exit status is lost.
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, lambda *_: request_cancel(d))
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGTERM, signal.SIGCHLD})
    state = load_state(d)
    try:
        result = supervise(d, timeout, gates, fifo, sys.argv[2:])
    # This is the worker boundary: never turn an unexpected internal failure into success.
    except Exception as exc:  # noqa: BLE001
        result = {"state": "supervisor_error", "returncode": None, "error": str(exc)[:512]}
    finish(d, state, result)
    # Process exit releases all remaining gates only after publishing final state.

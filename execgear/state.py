"""Own the local state layout and validate persisted job metadata."""

import json
import os
import re
import signal
import stat
import tempfile
import time
from pathlib import Path

NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}")
JOB = re.compile(r"[0-9a-f]{32}")
TERMINAL = frozenset({"succeeded", "failed", "timed_out", "cancelled", "launch_error", "supervisor_error"})


def require_private_directory(path):
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError(f"not a private owned directory: {path}")
    return path


def home():
    root = Path(
        os.environ.get("EXECGEAR_HOME")
        or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "execgear"
    ).absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return require_private_directory(root)


def job_path(key):
    if not JOB.fullmatch(key):
        raise ValueError("invalid job id")
    path = home() / key
    try:
        return require_private_directory(path)
    except FileNotFoundError:
        raise ValueError("unknown job") from None


def open_regular(path, flags):
    """Reject symlinks and special files before using a job's data file."""
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"not a regular file: {path.name}")
    except BaseException:
        os.close(fd)
        raise
    return fd


def store(path, obj):
    # The temporary file is private and created exclusively in the same directory.
    # Atomic replacement is a visibility guarantee, not a power-loss transaction.
    fd, name = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(obj, stream)
            stream.write("\n")
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def load(path):
    with os.fdopen(open_regular(path, os.O_RDONLY), "r", encoding="utf-8") as stream:
        return json.load(stream)


def valid_marks(marks):
    return (isinstance(marks, list) and len(marks) <= 16
            and all(isinstance(m, str) and NAME.fullmatch(m) for m in marks)
            and len(set(marks)) == len(marks))


def load_state(d):
    state = load(d / "state.json")
    if not isinstance(state, dict) or state.get("job") != d.name or not valid_marks(state.get("checkpoints")):
        raise ValueError("invalid job metadata")
    phase = state.get("state")
    rc = state.get("returncode")
    if not isinstance(phase, str) or phase not in TERMINAL | {"running"}:
        raise ValueError("invalid persisted job state")
    if phase in TERMINAL:
        size = state.get("bytes")
        diagnostic = state.get("diagnostic_error")
        if ("returncode" not in state or "bytes" not in state
                or (size is None and not (isinstance(diagnostic, str) and diagnostic))
                or (size is not None and (type(size) is not int or size < 0))):
            raise ValueError("incomplete terminal job metadata")
        if rc is not None and (type(rc) is not int or not -(signal.NSIG - 1) <= rc <= 255):
            raise ValueError("invalid return code")
        if (phase == "succeeded" and rc != 0
                or phase == "failed" and (rc is None or rc == 0)
                or phase == "timed_out" and rc is None
                or phase in {"launch_error", "supervisor_error"} and rc is not None):
            raise ValueError("inconsistent terminal job metadata")
    elif "returncode" in state:
        raise ValueError("running job has a terminal return code")
    # Never follow a log path supplied by persisted metadata.
    state["log"] = str(d / "output.log")
    return state


def log_metadata(d, fd=None):
    """Capture diagnostic metadata without making it a prerequisite for an outcome."""
    try:
        if fd is None:
            with os.fdopen(open_regular(d / "output.log", os.O_RDONLY), "rb") as log:
                return {"bytes": os.fstat(log.fileno()).st_size}
        original = os.fstat(fd)
        metadata = {"bytes": original.st_size}
        try:
            current = (d / "output.log").lstat()
            if not stat.S_ISREG(current.st_mode) or not os.path.samestat(original, current):
                raise ValueError("output.log no longer identifies the original log")
        except (OSError, ValueError) as exc:
            metadata["diagnostic_error"] = str(exc)[:512]
        return metadata
    except (OSError, ValueError) as exc:
        return {"bytes": None, "diagnostic_error": str(exc)[:512]}


def finish(d, state, result):
    if "bytes" not in result:
        result = result | log_metadata(d)
    store(d / "state.json", state | result | {"finished": time.time()})

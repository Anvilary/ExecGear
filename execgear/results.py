"""Machine-readable receipts and unambiguous exit-code mapping."""

import json
import os

from .state import open_regular


def report(d, state, *, diagnostic=True):
    result = {k: state[k] for k in ("job", "state", "returncode", "log", "checkpoint", "bytes", "error", "diagnostic_error") if k in state}
    phase = state["state"]
    rc = state.get("returncode")
    if (diagnostic and "diagnostic_error" not in result
            and phase in {"failed", "cancelled", "timed_out", "supervisor_error", "lost"}):
        try:
            with os.fdopen(open_regular(d / "output.log", os.O_RDONLY), "rb") as log:
                log.seek(max(0, os.fstat(log.fileno()).st_size - 1024))
                result["tail"] = log.read(1024).decode(errors="replace")
        except (OSError, ValueError) as exc:
            # A missing log must not hide an otherwise authoritative outcome.
            result["diagnostic_error"] = str(exc)[:512]
    print(json.dumps(result, separators=(",", ":")), flush=True)
    if phase == "failed":
        return rc if rc >= 0 else 128 - rc
    return {"timed_out": 124, "cancelled": 130, "launch_error": 126, "lost": 125,
            "supervisor_error": 125, "running": 0, "checkpoint": 0, "succeeded": 0}[phase]

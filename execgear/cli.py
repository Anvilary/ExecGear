"""Public CLI and the foreground observer's signal handling."""

import argparse
import math
import os
import signal
import sys

from . import __version__
from .control import request_cancel, send
from .jobs import launch, observe
from .results import report
from .state import JOB, home, job_path, load_state


def duration(s):
    n = float(s)
    if not math.isfinite(n) or not 0 < n <= 604800:
        raise argparse.ArgumentTypeError("timeout must be positive and at most one week (seconds)")
    return n


def run_job(cmd, timeout, marks):
    d = None
    requested = False

    def forward(*_):
        nonlocal requested
        if not requested:
            requested = True
            if d is not None:
                request_cancel(d)

    # Install before admission. A signal received while launch is in progress
    # is latched, not lost between spawning the worker and attaching handlers.
    signals = (signal.SIGINT, signal.SIGTERM)
    previous = {sig: signal.getsignal(sig) for sig in signals}
    # Block during installation so neither of the two signals can hit a gap.
    old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, signals)
    try:
        for sig in signals:
            signal.signal(sig, forward)
        signal.pthread_sigmask(signal.SIG_SETMASK, old_mask - set(signals))
        d = launch(cmd, timeout, marks, cancellation_requested=lambda: requested)
        if requested:
            request_cancel(d)
        return report(d, observe(d, block=True))
    finally:
        signal.pthread_sigmask(signal.SIG_BLOCK, signals)
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)


def cli(argv=None):
    parser = argparse.ArgumentParser(description="Recoverable, noninteractive Linux command execution.")
    parser.add_argument("--version", action="version", version=f"execgear {__version__}")
    sub = parser.add_subparsers(dest="op", required=True)
    for op in ("run", "start"):
        p = sub.add_parser(op)
        p.add_argument("--timeout", type=duration)
        p.add_argument("--checkpoint", action="append", default=[])
        p.add_argument("cmd", nargs=argparse.REMAINDER)
    for op in ("wait", "status", "cancel"):
        p = sub.add_parser(op)
        p.add_argument("job")
        if op == "wait":
            p.add_argument("--until")
    p = sub.add_parser("mark")
    p.add_argument("name")
    sub.add_parser("list")
    args = parser.parse_args(argv)
    op = args.op
    if op in ("start", "run"):
        cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
        if op == "run":
            return run_job(cmd, args.timeout, args.checkpoint)
        d = launch(cmd, args.timeout, args.checkpoint)
        print(d.name, flush=True)
        return 0
    if op == "list":
        errors = False
        for path in sorted(home().iterdir()):
            if JOB.fullmatch(path.name):
                try:
                    d = job_path(path.name)
                    report(d, observe(d, block=False), diagnostic=False)
                except (ValueError, OSError) as exc:
                    print(f"execgear: job {path.name}: {exc}", file=sys.stderr)
                    errors = True
        return 125 if errors else 0
    if op == "mark":
        d = job_path(os.environ.get("EXECGEAR_JOB", ""))
        if args.name not in load_state(d)["checkpoints"]:
            raise ValueError("unknown checkpoint")
        return 0 if send(d, "mark:" + args.name) else 125
    d = job_path(args.job)
    if op == "cancel":
        state = observe(d, block=False)
        if state["state"] == "running":
            request_cancel(d)
        else:
            return report(d, state)
    return report(d, observe(d, block=op != "status", until=getattr(args, "until", None)))


def main(argv=None):
    try:
        return cli(argv)
    except (ValueError, OSError) as exc:
        print(f"execgear: {exc}", file=sys.stderr)
        return 125

"""One-way local control messages; cancellation intent survives FIFO saturation."""

import errno
import os
import stat


def send(d, message, *, already_pending=False):
    try:
        fd = os.open(d / "control", os.O_NONBLOCK | os.O_WRONLY | os.O_NOFOLLOW)
    except OSError as exc:
        if exc.errno == errno.ENXIO:
            return False  # No reader: completed or lost worker.
        raise
    try:
        if not stat.S_ISFIFO(os.fstat(fd).st_mode):
            raise ValueError("invalid control FIFO")
        os.write(fd, (message + "\n").encode("ascii"))  # Below PIPE_BUF.
    except BrokenPipeError:
        return False
    except BlockingIOError:
        if not already_pending:
            raise
        # A full FIFO is readable. The worker checks the persistent cancel intent
        # on every wake; the notification need not be added to a full queue.
    finally:
        os.close(fd)
    return True


def cancel_pending(d):
    return (d / "cancel-requested").exists()


def request_cancel(d):
    try:
        fd = os.open(d / "cancel-requested", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    return send(d, "cancel", already_pending=True)

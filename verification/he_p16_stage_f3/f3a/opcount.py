# F3-A operation counter (D-F3-9 complexity instrumentation).
#
# Counts comparison/index operations performed by the harness kernels.
# Used by the complexity tests (F3-T19/T20) as the PRIMARY linearity
# metric. Wall-clock time is never a mandatory criterion.

from __future__ import annotations

import threading
from contextlib import contextmanager

_LOCAL = threading.local()


def current_op_count() -> int:
    return getattr(_LOCAL, "ops", 0)


def reset_op_count() -> None:
    _LOCAL.ops = 0


def count_ops(n: int = 1) -> None:
    ops = getattr(_LOCAL, "ops", 0)
    _LOCAL.ops = ops + n


@contextmanager
def op_counting():
    """Context manager: reset the counter on entry, expose the total
    via current_op_count() inside the block."""
    reset_op_count()
    try:
        yield current_op_count
    finally:
        reset_op_count()

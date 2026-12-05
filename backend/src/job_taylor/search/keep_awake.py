"""Keep the computer awake while a search runs, and tell how long it slept anyway.

A search takes up to an hour or more and is often left alone. If Windows goes to sleep on its idle
timer, the run freezes, its signed-in browser windows die, and it wakes up hours later with stale
work. `keep_awake()` asks Windows not to idle-sleep (the display may still turn off) for as long as
the block runs. Closing a laptop lid still sleeps the machine, so `awake_seconds()` gives a clock
that stops during sleep: the run compares it with the wall clock and says so in its report.
Stdlib only; a no-op on other systems or on any error."""

import ctypes
import time
from contextlib import contextmanager

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def _kernel32():
    return getattr(ctypes, "windll", None) and ctypes.windll.kernel32


def _set_state(flags: int) -> None:
    try:
        k32 = _kernel32()
        if k32:
            k32.SetThreadExecutionState(ctypes.c_uint(flags))
    except Exception:  # pragma: no cover - never worth failing a search over
        pass


@contextmanager
def keep_awake():
    _set_state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    try:
        yield
    finally:
        _set_state(ES_CONTINUOUS)


def awake_seconds() -> float:
    """Seconds the system has been running, not counting time asleep (Windows). Elsewhere, or on any
    error, the ordinary monotonic clock."""
    try:
        k32 = _kernel32()
        if k32:
            ticks = ctypes.c_ulonglong(0)
            if k32.QueryUnbiasedInterruptTime(ctypes.byref(ticks)):
                return ticks.value / 1e7  # 100-nanosecond units
    except Exception:  # pragma: no cover
        pass
    return time.monotonic()


def slept_seconds(wall_start: float, awake_start: float) -> float:
    """How much longer the wall clock ran than the machine was awake since the two start readings."""
    return max(0.0, (time.time() - wall_start) - (awake_seconds() - awake_start))

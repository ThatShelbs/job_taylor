"""Keeping the computer awake during a search, and measuring the time it slept anyway."""

import pytest

from job_taylor.search import keep_awake as ka


class FakeKernel32:
    def __init__(self):
        self.calls: list[int] = []

    def SetThreadExecutionState(self, flags):
        self.calls.append(flags.value)  # a ctypes.c_uint
        return 0


def test_keep_awake_asks_for_the_system_then_releases_it(monkeypatch):
    fake = FakeKernel32()
    monkeypatch.setattr(ka, "_kernel32", lambda: fake)
    with ka.keep_awake():
        assert fake.calls == [ka.ES_CONTINUOUS | ka.ES_SYSTEM_REQUIRED]
    assert fake.calls == [ka.ES_CONTINUOUS | ka.ES_SYSTEM_REQUIRED, ka.ES_CONTINUOUS]


def test_keep_awake_releases_even_when_the_body_raises(monkeypatch):
    fake = FakeKernel32()
    monkeypatch.setattr(ka, "_kernel32", lambda: fake)
    with pytest.raises(RuntimeError, match="boom"):
        with ka.keep_awake():
            raise RuntimeError("boom")
    assert fake.calls == [ka.ES_CONTINUOUS | ka.ES_SYSTEM_REQUIRED, ka.ES_CONTINUOUS]


def test_without_kernel32_keep_awake_does_nothing_and_the_clock_still_runs(monkeypatch):
    monkeypatch.setattr(ka, "_kernel32", lambda: None)
    ran = []
    with ka.keep_awake():
        ran.append(1)
    assert ran == [1]
    first = ka.awake_seconds()
    second = ka.awake_seconds()
    assert isinstance(first, float) and isinstance(second, float) and second >= first


def test_slept_seconds_is_wall_time_minus_awake_time_and_never_negative(monkeypatch):
    monkeypatch.setattr(ka.time, "time", lambda: 6000.0)
    monkeypatch.setattr(ka, "awake_seconds", lambda: 350.0)
    assert ka.slept_seconds(5000.0, 250.0) == pytest.approx(900.0)  # wall +1000 s, awake +100 s
    assert ka.slept_seconds(5950.0, 250.0) == 0.0  # awake time ran ahead of the wall clock

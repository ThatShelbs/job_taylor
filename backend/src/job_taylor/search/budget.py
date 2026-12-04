"""A search run's time budget. The app gives the whole search subprocess a hard limit; the run is
told a slightly smaller budget so it can trim its optional work (more Claude lookups, more board
queries, more signed-in sites, a longer shortlist, company briefs) and still finish with what it
found, instead of being killed and losing everything. Trimming never pads: every trim is a note.

Each phase may run until a share of the budget has passed; the rest is kept for scoring,
verifying and writing the report. With no budget (the CLI default) nothing is trimmed."""

import time

from job_taylor.config import CLAUDE_TIMEOUT

# Share of the budget by which each optional phase must be done.
DISCOVER_BY = 0.35  # Claude careers-page lookups for the companies the probes could not place
SWEEP_BY = 0.55  # job-board sweep query groups
SITES_BY = 0.62  # start a signed-in site only before this point
CROSSWALK_BY = 0.72  # careers-page lookups for companies first seen on a job board
SHORT_SHORTLIST_AT = 0.25  # with less than this share left, score only `count` postings
RESEARCH_MIN_LEFT = 0.10  # company briefs need at least this share left
MIN_CALL_SECONDS = 60


class Budget:
    def __init__(self, seconds: float | None = None, start: float | None = None, clock=time.time):
        self.clock = clock
        self.start = clock() if start is None else start
        self.total = float(seconds) if seconds and seconds > 0 else None

    @property
    def limited(self) -> bool:
        return self.total is not None

    def elapsed(self) -> float:
        return self.clock() - self.start

    def deadline(self, share: float) -> float | None:
        """The clock time by which a phase with this share must be done (None: no budget)."""
        return self.start + self.total * share if self.total else None

    def past(self, share: float) -> bool:
        return bool(self.total) and self.clock() >= self.deadline(share)

    def left_share(self) -> float:
        """Share of the budget still left (1.0 with no budget)."""
        return max(0.0, 1 - self.elapsed() / self.total) if self.total else 1.0

    def stamp(self) -> str:
        return fmt_seconds(self.elapsed())


def fmt_seconds(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s // 60}m{s % 60:02d}s"


def call_timeout(deadline: float | None, clock=time.time) -> int | None:
    """A per-call Claude timeout that ends near a phase deadline (never under a minute, never over the
    configured CLAUDE_TIMEOUT). None: no deadline, use the default."""
    if deadline is None:
        return None
    return int(min(CLAUDE_TIMEOUT, max(MIN_CALL_SECONDS, deadline - clock())))


def out_of_time(deadline: float | None, clock=time.time) -> bool:
    return deadline is not None and clock() >= deadline

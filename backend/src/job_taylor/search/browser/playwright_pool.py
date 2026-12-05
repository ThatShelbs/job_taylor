"""One Playwright driver per thread, shared by everything that opens a browser on that thread.

Playwright's sync API allows only one running instance per thread: starting a second one while the
first is alive fails with "using Playwright Sync API inside the asyncio loop". A search keeps each
signed-in site's window open until the end and may render careers pages meanwhile, so every
browser on a thread borrows the same driver here, and the driver stops when the last one is done.
Each caller still launches and closes its own browser; only the driver is shared."""

import threading


class BrowserUnavailable(RuntimeError):
    pass


def _start_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover - depends on the install
        raise BrowserUnavailable("Playwright is not installed. Run: pip install -e backend") from exc
    return sync_playwright().start()


_start = _start_playwright  # tests swap in a fake
_local = threading.local()


def acquire():
    """This thread's Playwright, started on first use. Pair every call with `release()`."""
    if getattr(_local, "count", 0) == 0:
        _local.pw = _start()
        _local.count = 0
    _local.count += 1
    return _local.pw


def release() -> None:
    """Give back one `acquire()`; the driver stops when nothing on this thread uses it."""
    count = getattr(_local, "count", 0)
    if count <= 0:
        return
    _local.count = count - 1
    if _local.count == 0:
        pw, _local.pw = _local.pw, None
        try:
            pw.stop()
        except Exception:  # pragma: no cover - already gone
            pass

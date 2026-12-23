"""Deep and standard searches go back to boards saved by earlier runs before asking for new companies."""

from job_taylor.search.routes import RouteBook


def _route(book, name, *, on_role=None, board_total=None, status="resolved", **extra):
    rec = book.set(name, {"ats": "lever", "token": name.lower()}, method="probe", job_count=5, status=status)
    rec.update(extra)
    if on_role is not None or board_total is not None:
        rec["last_run"] = {"at": "2026-01-01", "board_total": board_total, "listed": on_role or 0, "on_role": on_role,
                           "blocked": False}
    return rec


def test_reusable_orders_and_excludes(tmp_path):
    book = RouteBook(tmp_path / "r.json")
    _route(book, "Never Run")
    _route(book, "Few Roles", on_role=1, board_total=40)
    _route(book, "Many Roles", on_role=6, board_total=60)
    _route(book, "Off Role", on_role=0, board_total=80)
    _route(book, "Mine", on_role=9, board_total=10)
    _route(book, "Passed On", on_role=9, board_total=10)
    _route(book, "Guess", status="empty", unconfirmed=True)
    book.set("Broken", {"ats": "lever", "token": "x"}, method="probe", job_count=None, status="failed")

    names = [c["name"] for c in book.reusable(["Mine", "Passed On"])]

    assert names == ["Many Roles", "Few Roles", "Never Run", "Off Role"]
    first = book.reusable(["Mine", "Passed On"])[0]
    assert first["origin"] == "known" and first["careers_url"] == ""


def test_reusable_skips_stale_routes(tmp_path):
    book = RouteBook(tmp_path / "r.json")
    _route(book, "Old Board", on_role=3, verified_at="2020-01-01T00:00:00+00:00")
    assert book.reusable() == []

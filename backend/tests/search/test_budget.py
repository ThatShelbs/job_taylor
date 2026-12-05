"""A search run's time budget: optional work is trimmed (and said so) instead of the run being killed,
and careers-page lookups run a few at a time."""

import json
import threading
import time
from types import SimpleNamespace

import httpx

from job_taylor.search import budget as budget_mod
from job_taylor.search import claude as claude_mod
from job_taylor.search import discovery, run, sweep
from job_taylor.search.http import Client
from job_taylor.search.prefs import Preferences
from job_taylor.search.routes import RouteBook

PAST = 0.0  # a deadline that has already gone by


def make_client(handler):
    return Client(transport=httpx.MockTransport(handler), sleep=lambda s: None)


def nothing(request: httpx.Request) -> httpx.Response:
    return httpx.Response(404)


def test_budget_shares_and_call_timeout():
    clock = [1000.0]
    b = budget_mod.Budget(100, start=1000.0, clock=lambda: clock[0])
    assert b.limited and not b.past(0.5) and b.left_share() == 1.0
    clock[0] = 1060.0
    assert b.past(0.5) and not b.past(0.7) and round(b.left_share(), 2) == 0.4
    assert b.stamp() == "1m00s"
    assert budget_mod.call_timeout(None) is None
    assert budget_mod.call_timeout(time.time() + 5) == budget_mod.MIN_CALL_SECONDS  # never under a minute
    assert budget_mod.call_timeout(time.time() + 10**6) == budget_mod.CLAUDE_TIMEOUT  # never over the setting
    unlimited = budget_mod.Budget(None)
    assert not unlimited.limited and not unlimited.past(0.0) and unlimited.deadline(0.5) is None


def test_sweep_skips_groups_after_its_deadline_and_says_so(monkeypatch):
    calls = []
    monkeypatch.setattr(claude_mod, "ask", lambda *a, **k: calls.append(1) or {"hits": []})
    queries = [{"q": f"Director {i}", "location": "Chicago, IL"} for i in range(12)]
    notes: list[str] = []
    hits = sweep.claude_sweep(queries, Preferences(titles=["Director"]), progress=lambda m: None, deadline=PAST, notes=notes)
    assert hits == [] and not calls
    assert notes and "0 of 3 query groups" in notes[0]


def test_discovery_skips_claude_after_its_deadline_and_saves_nothing(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(claude_mod, "ask", lambda *a, **k: calls.append(1) or {"companies": []})
    book = RouteBook(tmp_path / "routes.json")
    out = discovery.discover_routes(make_client(nothing), book, [{"name": "Nowhere Co"}], progress=lambda m: None, deadline=PAST)
    assert not calls
    assert out["Nowhere Co"]["status"] == "skipped" and "next search" in out["Nowhere Co"]["note"]
    assert "nowhere co" not in json.dumps(book.routes).lower()  # not remembered as a failure


def test_search_runs_skip_the_careers_link_lookup(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(claude_mod, "ask", lambda *a, **k: calls.append(1) or {"companies": []})
    book = RouteBook(tmp_path / "routes.json")
    book.set("Acme", {"ats": "greenhouse", "token": "acme"}, method="manual", job_count=4)
    discovery.discover_routes(make_client(nothing), book, [{"name": "Acme"}], progress=lambda m: None, backfill=False)
    assert not calls
    discovery.discover_routes(make_client(nothing), book, [{"name": "Acme"}], progress=lambda m: None)
    assert calls  # the standalone lookup still fills it in


def test_discovery_batches_run_side_by_side(tmp_path, monkeypatch):
    lock, live, peak = threading.Lock(), [0], [0]

    def slow_ask(*a, **k):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        time.sleep(0.2)
        with lock:
            live[0] -= 1
        return {"companies": []}

    monkeypatch.setattr(claude_mod, "ask", slow_ask)
    book = RouteBook(tmp_path / "routes.json")
    names = [{"name": f"Company {i}"} for i in range(25)]  # three batches of up to 10
    out = discovery.discover_routes(make_client(nothing), book, names, progress=lambda m: None)
    assert peak[0] > 1 and all(out[n["name"]]["status"] == "failed" for n in names)


def test_a_run_with_no_time_left_still_reports_what_it_found(tmp_path, monkeypatch, workspace):
    asked = []
    monkeypatch.setattr(claude_mod, "ask", lambda system, user, **k: asked.append(system[-200:]) or {})
    gh = {"jobs": [{"id": 1, "title": "Director, AI", "location": {"name": "Chicago, IL"},
                    "first_published": time.strftime("%Y-%m-%dT00:00:00Z"), "absolute_url": "https://b/1",
                    "content": "Lead the AI team. " * 30}]}

    def handler(req):
        if "greenhouse" in req.url.host and req.url.path.endswith("/jobs"):
            return httpx.Response(200, json=gh)
        if "greenhouse" in req.url.host:
            return httpx.Response(200, json={"id": 1})
        return httpx.Response(404)

    routes = tmp_path / "routes.json"
    book = RouteBook(routes)
    book.set("Acme", {"ats": "greenhouse", "token": "acme"}, method="manual", job_count=1)
    book.save()
    (tmp_path / "targets.json").write_text(json.dumps([{"name": "Acme"}, {"name": "Nowhere Co"}]), encoding="utf-8")
    (tmp_path / "prefs.json").write_text(json.dumps(
        {"titles": ["Director"], "home_location": "Chicago, IL", "radius_miles": 30, "sources": ["targets", "boards"],
         "depth": "standard"}), encoding="utf-8")
    lines: list[str] = []
    args = SimpleNamespace(prefs=str(tmp_path / "prefs.json"), targets=str(tmp_path / "targets.json"), routes=str(routes), store=None,
                           cache_dir=None, profile=str(workspace.latest("in_profile")), resume=str(workspace.latest("in_resume")),
                           fact_bank=str(workspace.fact_bank_path), count=3, depth="standard", sources=None, recency=14,
                           model=None, effort=None, budget_seconds=0.001)
    report = run.run_search(args, client=make_client(handler), progress=lines.append)

    assert not any("Task: SWEEP" in s or "Task: DISCOVER" in s for s in asked)  # no time for optional lookups
    assert any(c["company"] == "Acme" and c["status"] == "ok" for c in report["coverage"])
    assert any("Time ran short" in n for n in report["notes"])
    assert "company_briefs" not in report["source_counts"]
    assert lines and all(line.startswith("[") for line in lines)  # every progress line carries the elapsed time
    assert {"discovering", "careers_pages", "sweeping"} <= set(report["timings"])


def test_discovery_skips_a_company_when_time_runs_out_after_claude_replied(tmp_path, monkeypatch):
    asked = []

    def fake_ask(system, user, **k):
        asked.append(k)
        return {"companies": [{"name": "Nowhere Co", "careers_url": "https://nowhere.example/careers", "ats_url": "",
                               "search_url": "", "notes": ""}]}

    monkeypatch.setattr(claude_mod, "ask", fake_ask)
    checks = []
    # in time when the batch starts, out of time once its answer comes back
    monkeypatch.setattr(discovery, "out_of_time", lambda deadline: checks.append(deadline) or len(checks) > 1)
    routes = tmp_path / "routes.json"
    book = RouteBook(routes)
    lines: list[str] = []
    out = discovery.discover_routes(make_client(nothing), book, [{"name": "Nowhere Co"}], progress=lines.append,
                                    deadline=time.time() + 3600)
    assert len(asked) == 1 and len(checks) == 2  # Claude was asked; the answer was never checked
    assert out["Nowhere Co"]["status"] == "skipped" and out["Nowhere Co"]["note"] == discovery.SKIPPED_NOTE
    assert "nowhere" not in json.dumps(book.routes).lower()  # not remembered as a failure
    assert not book.recent_failure("Nowhere Co")
    assert "nowhere" not in json.dumps(RouteBook(routes).routes).lower()  # nor in the saved file
    assert any("Time ran short: 1 companies" in line for line in lines)


def test_careers_page_passes_its_timeout_to_the_last_resort_claude_call(monkeypatch):
    from job_taylor.search.connectors import careers_page

    asked = []
    monkeypatch.setattr(claude_mod, "ask", lambda system, user, **k: asked.append(k) or {"jobs": []})
    route = {"ats": "careers_page", "careers_url": "https://example.test/careers"}
    assert careers_page.list_jobs(make_client(nothing), route, "Acme", ["Director"], timeout=77) == []
    assert len(asked) == 1 and asked[0]["timeout"] == 77
    careers_page.list_jobs(make_client(nothing), route, "Acme", ["Director"])
    assert asked[1]["timeout"] is None  # no limit given: the configured default applies


def test_validate_gives_the_timeout_to_a_careers_page_route_only(monkeypatch):
    from job_taylor.search.connectors import careers_page, greenhouse

    seen = []
    monkeypatch.setattr(careers_page, "list_jobs",
                        lambda client, route, company, queries, **k: seen.append(k) or [{"id": "a"}, {"id": "b"}])
    page = {"ats": "careers_page", "careers_url": "https://example.test/careers"}
    assert discovery.validate(make_client(nothing), page, "Acme", 55) == 2
    assert discovery.validate(make_client(nothing), page, "Acme") == 2
    assert seen == [{"timeout": 55}, {}]

    calls = []

    def no_timeout_parameter(client, route, company, queries):  # a timeout keyword would be a TypeError
        calls.append(company)
        return [{"id": "1"}]

    monkeypatch.setattr(greenhouse, "list_jobs", no_timeout_parameter)
    assert discovery.validate(make_client(nothing), {"ats": "greenhouse", "token": "acme"}, "Acme", 55) == 1
    assert calls == ["Acme"]


def test_validate_timeout_reaches_claude_through_the_real_careers_page_connector(monkeypatch):
    asked = []
    monkeypatch.setattr(claude_mod, "ask", lambda system, user, **k: asked.append(k) or {"jobs": []})
    page = {"ats": "careers_page", "careers_url": "https://example.test/careers"}
    assert discovery.validate(make_client(nothing), page, "Acme", 61) is None  # nothing listed
    assert [k["timeout"] for k in asked] == [61]

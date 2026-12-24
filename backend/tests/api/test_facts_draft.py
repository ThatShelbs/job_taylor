"""Drafting the fact bank: by itself at the end of setup, or asked for under Evidence. A fake script
stands in for Claude's draft."""

import textwrap
import time

import pytest
import yaml

from job_taylor.api.routers.facts import supported_facts
from job_taylor.api.storage.facts import Fact, read_facts, write_facts
from job_taylor.api.storage.paths import Paths
from support import JOB_TEXT

DRAFT = [
    {"id": "F001", "employer": "Northwind Traders", "kind": "accomplishment",
     "text": "Built a customer churn model that cut churn 12% in one year.", "metrics": ["12%"],
     "tags": ["churn modeling", "data science"]},
    {"id": "F002", "employer": "general", "kind": "tool", "text": "SQL", "metrics": [], "tags": ["sql"]},
    {"id": "F003", "employer": "Northwind Traders", "kind": "accomplishment",
     "text": "Built a customer churn model that cut churn 45% in one year.", "metrics": ["45%"], "tags": []},
]

FAKE_DRAFT = textwrap.dedent("""\
    import sys, time
    from pathlib import Path
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    print("::stage drafting", flush=True)
    gate = Path(GATE)
    end = time.time() + 30  # never outlive a test that failed
    while not gate.exists() and time.time() < end:
        time.sleep(0.02)
    if gate.read_text() == "fail":
        sys.exit("claude CLI reported an error: Not logged in. Please run /login")
    out.write_text(DRAFT, encoding="utf-8")
    """)


@pytest.fixture
def draft(client, workspace, tmp_path, monkeypatch):
    """The draft stays unfinished until this is called with "ok" or "fail"."""
    gate, script = tmp_path / "gate", tmp_path / "fake_facts.py"
    script.write_text(f"GATE = {str(gate)!r}\nDRAFT = {yaml.safe_dump({'facts': DRAFT})!r}\n" + FAKE_DRAFT, encoding="utf-8")
    monkeypatch.setattr(Paths, "fact_bank_command", property(lambda self: [str(script)]))
    jobs = client.app.state.ctx.jobs

    def finish(how="ok"):
        job = jobs.running("fact_bank")
        gate.write_text(how)
        end = time.time() + 30
        while not job.done and time.time() < end:
            time.sleep(0.02)
        assert job.done
        gate.unlink()
        return job

    return finish


def test_setup_drafts_quietly_and_never_holds_up_a_resume(client, workspace, draft):
    workspace.fact_bank_path.unlink()
    assert client.post("/api/facts/first-draft").json() == {"started": True}
    assert client.post("/api/facts/first-draft").json() == {"started": False}, "one draft at a time"
    assert client.get("/api/jobs").json() == [], "nothing for the page to show"

    pid = client.post("/api/projects", json={"job_text": JOB_TEXT, "generate": True}).json()["project"]["id"]
    end = time.time() + 30
    while time.time() < end and client.get(f"/api/projects/{pid}").json()["project"]["active_job"]:
        time.sleep(0.05)
    assert client.get(f"/api/projects/{pid}").json()["project"]["has_result"], "the resume finished while the draft was running"
    assert not workspace.fact_bank_path.exists()

    assert draft().status == "succeeded"
    facts = client.get("/api/facts").json()["facts"]
    assert [f["text"] for f in facts] == [DRAFT[0]["text"], "SQL"], "a number the resume doesn't have is left out"
    assert facts[0]["tags"] == ["churn modeling"], "a tag can't vouch for a skill nobody claimed"


def test_a_failed_setup_draft_says_nothing_and_leaves_the_button_working(client, workspace, draft):
    workspace.fact_bank_path.unlink()
    client.post("/api/facts/first-draft")
    assert draft("fail").status == "failed"
    assert not workspace.fact_bank_path.exists()
    assert client.get("/api/jobs").json() == [] and client.get("/api/system").json()["active_jobs"] == []
    assert not list(workspace.scratch_dir.glob("fact_bank_*"))
    asked = client.post("/api/facts/draft", json={"force": False})
    assert asked.status_code == 200
    assert draft().status == "succeeded" and workspace.fact_bank_path.exists()


def test_setup_never_touches_a_bank_that_exists_or_an_unfinished_setup(client, workspace, draft):
    before = workspace.fact_bank_path.read_bytes()
    assert client.post("/api/facts/first-draft").json() == {"started": False}
    assert workspace.fact_bank_path.read_bytes() == before
    workspace.fact_bank_path.unlink()
    workspace.latest("in_profile").unlink()
    assert client.post("/api/facts/first-draft").json() == {"started": False}


def test_facts_saved_while_drafting_are_kept(client, workspace, draft):
    workspace.fact_bank_path.unlink()
    client.post("/api/facts/first-draft")
    mine = Fact(text="Won the 2019 sailing cup.", employer="general", kind="award", tags=["interview"])
    write_facts(workspace.fact_bank_path, [mine])
    draft()
    facts = read_facts(workspace.fact_bank_path)
    assert (facts[0].id, facts[0].text) == ("F001", mine.text)
    assert [f.id for f in facts] == ["F001", "F002", "F003"]


def test_asking_for_a_draft_shows_the_one_already_running(client, workspace, draft):
    workspace.fact_bank_path.unlink()
    client.post("/api/facts/first-draft")
    job = client.post("/api/facts/draft", json={"force": False}).json()
    assert [j["id"] for j in client.get("/api/jobs").json()] == [job["id"]], "now it is theirs, so it shows"
    draft()


def test_a_redraft_replaces_the_bank_only_once_it_is_ready(client, workspace, draft):
    before = workspace.fact_bank_path.read_bytes()
    assert client.post("/api/facts/draft", json={"force": False}).status_code == 409
    client.post("/api/facts/draft", json={"force": True})
    assert workspace.fact_bank_path.read_bytes() == before
    draft("fail")
    assert workspace.fact_bank_path.read_bytes() == before, "a failed redraft loses nothing"
    client.post("/api/facts/draft", json={"force": True})
    draft()
    assert len(read_facts(workspace.fact_bank_path)) == 2
    assert any(p.read_bytes() == before for p in workspace.archive_dir.glob("fact_bank-*.yaml"))


def test_only_facts_the_source_states_are_kept():
    source = "Skills\nSQL, Tableau\nHelped launch a pricing dashboard for the sales team.\nCut costs 18%."
    texts = ["Helped launch a pricing dashboard for the sales team.", "SQL", "Kubernetes",
             "Directed enterprise pricing strategy across global markets.", "Cut costs 18%.", "Cut costs 81%."]
    kept = supported_facts([Fact(text=t) for t in texts], source)
    assert [f.text for f in kept] == [texts[0], "SQL", "Cut costs 18%."]

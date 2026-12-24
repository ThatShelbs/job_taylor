"""The HTTP API, driven through FastAPI's test client with a fake pipeline."""

import json
import time

from fastapi.testclient import TestClient

from job_taylor.sample_data import demo_data
from support import EXAMPLES_DIR, JOB_TEXT


def test_api_requires_token_and_loopback_host(client):
    assert client.get("/api/health").status_code == 200
    bare = TestClient(client.app)
    assert bare.get("/api/projects").status_code == 403
    assert bare.get("/api/projects?t=tok").status_code == 200
    evil = TestClient(client.app, base_url="http://attacker.example")
    assert evil.get("/api/health", headers={"X-Job-Taylor-Token": "tok"}).status_code == 421


def test_api_profile_and_resume_flow(client, workspace):
    body = client.get("/api/profile").json()
    assert body["exists"] and body["profile"]["contact"]["name"] == "Jordan Rivera"
    body["profile"]["sections"].append({"title": "Certifications", "items": ["None yet, and that's fine"]})
    saved = client.put("/api/profile", json=body["profile"]).json()
    assert saved["backup"] and saved["profile"]["sections"][-1]["title"] == "Certifications"

    bad = {**body["profile"], "contact": {**body["profile"]["contact"], "email": "nope"}}
    assert client.put("/api/profile", json=bad).status_code == 400

    with open(EXAMPLES_DIR / "in_resume_example.docx", "rb") as fh:
        up = client.post("/api/resume/upload", files={"file": ("my resume.docx", fh)}).json()
    assert not up["needs_ai"] and up["structure"]["jobs"][0]["company"] == "Northwind Traders"
    confirmed = client.post("/api/resume/confirm", json={"structure": up["structure"], "upload_id": up["upload_id"]}).json()
    assert confirmed["file"] == "in_resume_Jordan-Rivera.docx"
    # The demo fact bank names Fabrikam Health, which this smaller resume doesn't have.
    assert any(i["employer"] == "Fabrikam Health" for i in confirmed["fact_bank_issues"])
    assert client.post("/api/resume/upload", files={"file": ("x.exe", b"MZ")}).status_code == 400


def test_api_project_generate_edit_render(client):
    created = client.post("/api/projects", json={"job_text": JOB_TEXT, "company": "Example Co.", "role": "Director"}).json()
    pid = created["project"]["id"]
    job = client.post(f"/api/projects/{pid}/generate").json()

    events = []
    with client.stream("GET", f"/api/jobs/{job['id']}/events") as resp:
        for line in resp.iter_lines():
            if line.startswith("event:"):
                events.append(line.split(":", 1)[1].strip())
            if events and events[-1] == "end" and line.startswith("data:"):
                final = json.loads(line[5:])
                break
    assert events[0] in ("lines", "status") and events[-1] == "end"
    assert final["status"] == "succeeded"

    detail = client.get(f"/api/projects/{pid}").json()
    assert detail["result"]["summary"] == demo_data.DEMO_RESULT["summary"]
    assert detail["project"]["last_generate"]["ok"] and not detail["project"]["inputs_changed"]
    assert [f["name"] for f in detail["outputs"]][0].startswith("out_resume_")
    store, run = client.app.state.ctx.store, detail["project"]["last_generate"]
    for before, changed in (("", []), ("older", ["fact_bank"])):  # the first fact list is the app's own doing
        store.touch(pid, last_generate={**run, "input_hashes": {**run["input_hashes"], "fact_bank": before}})
        assert client.get(f"/api/projects/{pid}").json()["project"]["inputs_changed"] == changed
    store.touch(pid, last_generate=run)

    result = detail["result"]
    result["summary"] = "Edited by hand."
    assert client.put(f"/api/projects/{pid}/result", json=result).json()["outputs_stale"] is True
    lint = client.post(f"/api/projects/{pid}/lint", json=result).json()
    assert "counts" in lint

    job = client.post(f"/api/projects/{pid}/render", json={"template": "compact"}).json()
    end = time.time() + 20
    while client.get(f"/api/jobs/{job['id']}").json()["status"] not in ("succeeded", "failed") and time.time() < end:
        time.sleep(0.05)
    detail = client.get(f"/api/projects/{pid}").json()
    assert detail["project"]["template"] == "compact" and detail["result"]["summary"] == "Edited by hand."
    assert detail["project"]["outputs_stale"] is False
    changed = client.patch(f"/api/projects/{pid}", json={"style": {**detail["project"]["style"], "density": "comfortable"}}).json()
    assert changed["outputs_stale"] is True, "a design change means the files no longer match"
    assert client.patch(f"/api/projects/{pid}", json={"notes": "called"}).json()["outputs_stale"] is True

    # typed while the files were being made: the newer words win, and the files count as behind them
    job = client.post(f"/api/projects/{pid}/render", json={}).json()
    result["summary"] = "Edited while rendering."
    client.put(f"/api/projects/{pid}/result", json=result)
    while client.get(f"/api/jobs/{job['id']}").json()["status"] not in ("succeeded", "failed") and time.time() < end + 20:
        time.sleep(0.05)
    detail = client.get(f"/api/projects/{pid}").json()
    assert detail["result"]["summary"] == "Edited while rendering." and detail["project"]["outputs_stale"] is True

    name = detail["outputs"][0]["name"]
    assert client.get(f"/api/projects/{pid}/files/{name}").status_code == 200
    assert client.get(f"/api/projects/{pid}/files/..%2Fproject.json").status_code == 404
    assert client.get(f"/api/projects/{pid}/report").text == "# Report"

    trash = client.delete(f"/api/projects/{pid}").json()["trash_id"]
    assert client.get(f"/api/projects/{pid}").status_code == 404
    assert client.post(f"/api/trash/{trash}/restore").status_code == 200



def test_api_design_defaults_and_project_style(client):
    system = client.get("/api/system").json()
    assert len(system["templates"]) == 9 and system["templates"][0]["spec"]["sections"]
    assert {i["key"] for i in system["design"]["inks"]} >= {"navy", "burgundy"}

    settings = client.get("/api/settings").json()
    settings.update(default_template="technical", default_style={"ink": "plum", "page_target": "1"})
    saved = client.put("/api/settings", json=settings).json()
    assert saved["default_style"]["ink"] == "plum"
    bad = {**settings, "default_style": {"ink": "#FFFF00"}}
    assert client.put("/api/settings", json=bad).status_code == 422

    project = client.post("/api/projects", json={"job_text": JOB_TEXT, "company": "Example Co."}).json()["project"]
    assert project["template"] == "technical"
    assert project["style"]["ink"] == "plum" and project["style"]["page_target"] == "1"
    assert project["resolved_style"]["ink"] == "4B2A5C"
    assert project["resolved_style"]["sections"][1]["label"] == "Technical Skills"

    pid = project["id"]
    style = {**project["style"], "template": "executive", "sections": [{"key": "education", "visible": False}]}
    patched = client.patch(f"/api/projects/{pid}", json={"style": style}).json()
    assert patched["template"] == "executive"
    assert {"key": "education", "label": "Education", "visible": False} in patched["resolved_style"]["sections"]
    assert client.patch(f"/api/projects/{pid}", json={"style": {"ink": "#FFFFF0"}}).status_code == 400
    assert client.patch(f"/api/projects/{pid}", json={"template": "minimal"}).json()["style"]["template"] == "minimal"


def test_read_link_fills_the_new_project_box_and_saves_nothing(client, monkeypatch):
    import httpx

    from job_taylor.api.routers import projects
    from job_taylor.search.http import Client

    page = ('<script type="application/ld+json">{"@type":"JobPosting","title":"Director, Data","description":"<p>'
            + "Lead the data team. " * 20 + '</p>","hiringOrganization":{"name":"Initech"}}</script>')
    monkeypatch.setattr(projects, "make_client", lambda: Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=page)), sleep=lambda s: None))
    r = client.post("/api/projects/read-link", json={"url": "https://careers.initech.test/jobs/1"}).json()
    assert (r["company"], r["role"], r["url"]) == ("Initech", "Director, Data", "https://careers.initech.test/jobs/1") and "Lead the data team" in r["text"]
    assert client.get("/api/projects").json() == [] and client.get("/api/job-search/postings").json() == []
    blocked = client.post("/api/projects/read-link", json={"url": "https://www.indeed.com/viewjob?jk=1"})
    assert blocked.status_code == 422 and "paste it instead" in blocked.json()["detail"]

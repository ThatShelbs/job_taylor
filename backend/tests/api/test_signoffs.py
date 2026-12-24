"""Signing off grey areas in the app: saved once, used everywhere, and easy to take back."""

import json

from support import JOB_TEXT

LINE = "Added incrementality tests to a program of 40+ A/B tests per year."


def save(client, *items):
    return client.post("/api/signoffs", json={"items": list(items)})


def lint(client, pid, result):
    return client.post(f"/api/projects/{pid}/lint", json=result).json()


def test_a_yes_backs_the_skill_and_its_line_and_can_be_taken_back(client, workspace):
    pid = client.post("/api/projects", json={"job_text": JOB_TEXT}).json()["project"]["id"]
    result = {"summary": "", "experience": [], "skills": ["Looker"]}
    assert lint(client, pid, result)["counts"]["warning"] == 1

    saved = save(client, {"skill": "Looker", "status": "yes"},
                 {"skill": "Incrementality Testing", "status": "yes", "line": LINE, "employer": "Northwind Traders"}).json()["items"]
    assert [s["n"] for s in saved] == [9001, 9002]
    assert lint(client, pid, result)["counts"]["warning"] == 0
    fact = client.get(f"/api/projects/{pid}/facts").json()["F9002"]
    assert fact["text"] == LINE and fact["employer"] == "Northwind Traders"

    cited = {**result, "skills": [], "experience": [{"company": "Northwind Traders", "bullets": [{"text": LINE, "ids": ["F9002"]}]}]}
    assert lint(client, pid, cited)["counts"] == {"error": 0, "warning": 0, "info": 0}
    assert client.delete("/api/signoffs/9002").status_code == 200
    after = lint(client, pid, cited)
    assert after["counts"]["error"] == 0 and "took back" in json.dumps(after), "an older resume is flagged, never blocked"
    assert client.delete("/api/signoffs/9002").status_code == 404
    assert save(client, {"skill": "BigQuery", "status": "yes"}).json()["items"][-1]["n"] == 9003, "a number is never reused"


def test_a_new_answer_replaces_the_old_one_and_a_repeat_changes_nothing(client):
    first = save(client, {"skill": "Looker", "status": "no"}).json()["items"]
    assert save(client, {"skill": "looker", "status": "no"}).json()["items"][0]["n"] == first[0]["n"]
    items = save(client, {"skill": "Looker", "status": "yes"}).json()["items"]
    assert [(i["skill"], i["status"]) for i in items] == [("Looker", "yes")]


def test_the_never_claim_list_still_wins(client, workspace):
    workspace.deny_path.write_text("(?i)looker\n", encoding="utf-8")
    refused = save(client, {"skill": "Looker", "status": "yes"})
    assert refused.status_code == 422 and "never-claim" in refused.json()["detail"]
    assert save(client, {"skill": "Looker", "status": "no"}).status_code == 200


def test_the_sample_persons_answers_go_with_the_sample(tmp_path):
    from job_taylor.api.services import demo
    from job_taylor.api.storage.paths import Paths

    paths = Paths(tmp_path)
    paths.ensure()
    paths.signoffs_path.write_text('{"items": []}', encoding="utf-8")
    paths.sample_marker.write_text('{"projects": []}', encoding="utf-8")
    demo.clear_sample(paths)
    assert not paths.signoffs_path.exists()


def test_a_detail_keeps_its_label_and_an_empty_one_is_not_saved(client):
    detail = {"skill": "Analysts hired", "kind": "detail", "status": "yes", "employer": "Northwind Traders"}
    items = save(client, {**detail, "line": "5 hired"}, {**detail, "skill": "Budget", "line": " "}).json()["items"]
    assert [i["line"] for i in items] == ["Analysts hired: 5 hired"]


def test_a_certificate_cannot_be_signed_off(client):
    assert save(client, {"skill": "PMP", "status": "yes"}).status_code == 422
    assert save(client, {"skill": "PMP", "status": "no"}).status_code == 200


def test_the_same_detail_at_two_jobs_is_two_answers(client):
    detail = {"skill": "Team size", "kind": "detail", "status": "yes"}
    items = save(client, {**detail, "employer": "Northwind Traders", "line": "7"}, {**detail, "employer": "Contoso Retail", "line": "3"}).json()["items"]
    assert [(i["employer"], i["line"]) for i in items] == [("Northwind Traders", "Team size: 7"), ("Contoso Retail", "Team size: 3")]


def test_a_declined_skill_typed_back_in_is_flagged(client):
    pid = client.post("/api/projects", json={"job_text": JOB_TEXT}).json()["project"]["id"]
    save(client, {"skill": "Stakeholder Management", "status": "no"})
    issue = lint(client, pid, {"summary": "", "experience": [], "skills": ["Stakeholder Management"]})["skills"]["0"][0]
    assert "keep this off" in issue["message"]

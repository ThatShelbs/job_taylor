"""Grey areas: what is proposed, what a yes or no changes, and what never becomes a one-tap claim."""

import json

import pytest

from job_taylor.pipeline import posting_match as pm
from job_taylor.pipeline import signoffs as so
from job_taylor.pipeline.posting_analysis import build_requirement_map, missing_skill_names
from job_taylor.pipeline.runtime import WARNINGS

BANK = {
    "F001": {"id": "F001", "employer": "Acme", "text": "Ran 40+ A/B tests per year.", "tags": [], "metrics": []},
    "F002": {"id": "F002", "employer": "Borealis", "text": "Built Tableau dashboards.", "tags": [], "metrics": []},
    "F003": {"id": "F003", "employer": "unassigned", "text": "Maybe did a thing.", "tags": [], "metrics": []},
}
SOURCE = "Ran 40+ A/B tests per year. Built Tableau dashboards. Hired and developed analysts."
COMPANIES = ["Acme", "Borealis"]


def req(term, tier="must", kind="hard", status="gap", tool=False):
    return {"term": term, "tier": tier, "kind": kind, "status": status, "ids": [], "tool": tool}


def check(item, r=None, deny=()):
    return pm.check_proposal(item, r or req("Incrementality testing"), BANK, SOURCE, COMPANIES, list(deny))


def yes(skill, line="", employer="general", term=None):
    return {"term": term or skill, "skill": skill, "status": "yes", "line": line, "employer": employer, "kind": "hard"}


@pytest.mark.parametrize("term", ["PMP certification", "Master's degree", "8+ years in analytics", "Active security clearance", "CPA", "RN license"])
def test_what_a_background_check_settles_is_never_a_one_tap_claim(term):
    for guess in ("basic", "close", "ask"):
        assert pm.check_proposal({"match": guess, "skill": term}, req(term), BANK, SOURCE, COMPANIES, []) is None
    unproven = {"match": "shown", "skill": term, "quote": "holds the one you want"}
    assert pm.check_proposal(unproven, req(term), BANK, SOURCE, COMPANIES, []) is None


def test_a_license_they_state_counts_for_the_one_the_posting_asks_for():
    source = SOURCE + "\nRegistered Nurse (RN), State of Ohio"
    said = {"match": "shown", "skill": "RN License", "quote": "Registered Nurse (RN), State of Ohio"}
    assert pm.check_proposal(said, req("Active RN license"), BANK, source, COMPANIES, [])["match"] == "shown"


def test_a_proposed_line_never_brings_a_new_figure_or_another_employer():
    good = check({"match": "close", "skill": "Incrementality Testing", "ids": ["F001"], "employer": "Acme",
                  "line": "Added incrementality tests to a program of 40+ A/B tests per year."})
    assert good["line"] and good["employer"] == "Acme"
    for line in ("Ran 90 incrementality tests.", "Ran incrementality tests at Borealis."):
        assert check({"match": "close", "skill": "X", "ids": ["F001"], "employer": "Acme", "line": line})["line"] == ""


def test_shown_needs_proof_and_a_tool_must_be_named():
    hiring = req("Hiring", kind="soft")
    assert check({"match": "shown", "skill": "Hiring", "quote": "hired and developed analysts"}, hiring)["match"] == "shown"
    assert check({"match": "shown", "skill": "Hiring", "quote": "hired forty people"}, hiring)["match"] == "close"
    assert check({"match": "shown", "skill": "Hiring", "ids": ["F003", "F999"]}, hiring)["match"] == "close"
    looker = check({"match": "shown", "skill": "Looker", "ids": ["F002"], "employer": "Borealis", "line": "Built Looker."}, req("Looker", tool=True))
    assert (looker["match"], looker["line"], looker["employer"]) == ("close", "", "general")


def test_never_claim_list_and_earlier_noes_are_not_proposed():
    import re
    assert check({"match": "close", "skill": "Looker"}, req("Looker", tool=True), [re.compile("looker", re.I)]) is None
    no = [{"skill": "Looker", "term": "Looker", "status": "no"}]
    assert pm.open_requirements([req("Looker"), req("BigQuery")], no) == [req("BigQuery")]


def test_an_unreadable_reply_costs_the_suggestions_not_the_resume(monkeypatch):
    monkeypatch.setattr(pm, "ask_for_json", lambda *a, **k: None)
    assert pm.match_requirements([req("Looker")], [], "m", BANK, SOURCE, COMPANIES, []) == []


def test_a_yes_is_source_material_everywhere(tmp_path):
    path = tmp_path / "signoffs.json"
    line = "Added incrementality tests to the program."
    path.write_text(json.dumps({"items": [yes("Looker"), yes("Incrementality Testing", line, "Acme"), {"bad": 1}]}), encoding="utf-8")
    signed = so.load_signoffs(path)
    bank = so.merge_into_bank(BANK, signed, COMPANIES)
    assert bank["F9002"]["text"] == line
    assert bank["F9002"]["employer"] == "Acme" and "F9001" not in bank, "a skill with no line can't be cited for a job"
    assert so.merge_into_bank(None, signed, COMPANIES) is None
    reqs = build_requirement_map({"tools": ["Looker"]}, SOURCE + so.signoff_text(signed), bank, {})
    assert reqs[0]["status"] == "covered"
    block = so.signoff_block(signed, bank, ["looker", "incrementality testing"])
    assert "- Looker\n" in block and "[F9002]" in block
    assert "Looker" not in so.signoff_block(signed, bank, ["python"]), "only where this posting asks for it"
    assert so.load_signoffs(tmp_path / "missing.json") == []


@pytest.mark.parametrize("before, after", [
    ("Built dashboards in Tableau and Looker for teams.", "Built dashboards in Tableau for teams."),
    ("Built Tableau and Looker dashboards.", "Built Tableau dashboards."),
    ("Built Looker and Tableau dashboards.", "Built Tableau dashboards."),
    ("Used Tableau, Looker, and SQL.", "Used Tableau, and SQL."),
])
def test_a_tool_confirmed_without_a_place_stays_out_of_a_jobs_history(before, after):
    assert so.keep_out_of_bullets({"Borealis": [before]}, [yes("Looker")], SOURCE) == {"Borealis": [after]}


def test_a_tool_confirmed_with_its_place_stays():
    signed = [yes("Looker", "Built Looker dashboards for sales.", "Acme")]
    assert so.keep_out_of_bullets({"Acme": ["Built Looker dashboards."]}, signed, SOURCE) == {"Acme": ["Built Looker dashboards."]}


def test_level_words_doubles_and_years_dont_hide_what_they_have():
    analysis = {"must_have": ["Expert SQL", "8+ years in analytics", "15+ years in analytics"], "tools": ["SQL"]}
    reqs = build_requirement_map(analysis, "11 years of experience. SQL.", None, {})
    assert [(r["term"], r["status"]) for r in reqs][:2] == [("Expert SQL", "covered"), ("8+ years in analytics", "covered")]
    assert reqs[2]["status"] != "covered" and len(reqs) == 3 and reqs[0]["tool"]


def test_backed_skills_the_draft_forgot_are_named():
    reqs = [{**req("Expert SQL", status="covered")}, {**req("Hiring", kind="soft", status="covered")}, req("Looker")]
    assert missing_skill_names(reqs, "Built things.") == ["Expert SQL"]


def test_a_tool_with_only_its_employer_can_be_told_there_and_nowhere_else():
    signed = [yes("Looker", employer="Acme")]
    bank = so.merge_into_bank(BANK, signed, COMPANIES)
    assert bank["F9001"]["employer"] == "Acme" and "Looker" in bank["F9001"]["text"]
    assert "- Looker at Acme [F9001]" in so.signoff_block(signed, bank, ["looker"])
    bullets = {"Acme": ["Built Looker and Tableau dashboards."], "Borealis": ["Built Looker and Tableau dashboards."]}
    assert so.keep_out_of_bullets(bullets, signed, SOURCE) == {**bullets, "Borealis": ["Built Tableau dashboards."]}


def test_a_skill_the_draft_reached_for_becomes_a_question():
    known = [{"skill": "Looker", "term": "Looker"}]
    asked = pm.unbacked_as_asks(["Looker", "Tableau", "Talent Development", "PMP"], SOURCE, known, [])
    assert [(a["skill"], a["match"]) for a in asked] == [("Talent Development", "ask")]


def test_a_detail_is_a_fact_about_one_job_and_never_a_skill():
    asked = pm.check_detail({"label": "Analysts hired", "ask": "How many?", "example": "5", "employer": "Acme", "ids": ["F001", "F9"]}, BANK, COMPANIES, [])
    assert (asked["match"], asked["ids"]) == ("detail", ["F001"])
    assert pm.check_detail({"label": "Analysts hired", "ask": "How many?", "employer": "Elsewhere"}, BANK, COMPANIES, []) is None
    signed = [{**yes("Analysts hired", "Analysts hired: 5, and 3 promoted", "Acme"), "kind": "detail"}]
    bank = so.merge_into_bank(BANK, signed, COMPANIES)
    block = so.signoff_block(signed, bank, [])
    assert "- Acme: Analysts hired: 5, and 3 promoted [F9001]" in block and "SIGNED OFF" not in block


def test_nothing_already_in_the_material_is_asked_about():
    assert check({"match": "close", "skill": "Tableau"}, req("BI tools", tool=True))["match"] == "shown"
    guessed = check({"match": "shown", "skill": "Hiring", "quote": "hired forty people"}, req("Hiring", kind="soft"))
    assert guessed["match"] == "close" and guessed["because"]


@pytest.mark.parametrize("item, requirement", [
    ({"skill": "PMP", "ids": ["F001"]}, req("PMP certification")),  # a real fact that says nothing about it
    ({"skill": "PMP", "quote": "hired and developed analysts"}, req("PMP certification")),
    ({"skill": "RN License", "quote": "hired and developed analysts"}, req("Active RN license")),
])
def test_a_license_is_only_shown_by_words_that_name_it(item, requirement):
    assert check({"match": "shown", **item}, requirement) is None


def test_a_cited_fact_has_to_be_about_the_skill():
    assert check({"match": "shown", "skill": "Snowflake", "ids": ["F002"]}, req("Cloud data warehouse"))["match"] == "close"


@pytest.mark.parametrize("term", [
    "RN", "Registered Nurse", "CDL", "BLS", "CCNA", "GED", "LCSW", "Juris Doctor", "BA in Economics", "Six Sigma Black Belt",
    "AWS Solutions Architect Associate", "Series 7", "Five years of SQL", "Manage $5M budget", "Team of 20", "50+ accounts",
])
def test_licenses_years_and_figures_are_never_offered(term):
    assert check({"match": "basic", "skill": term}, req("Something else")) is None


@pytest.mark.parametrize("term", ["Google Analytics 4", "Office 365", "HL7", "Time Series", "Care Coordination", "Budget Management", "Scrum"])
def test_ordinary_skills_still_are(term):
    assert check({"match": "close", "skill": term}, req("Something else"))["match"] == "close"


def test_a_yes_covers_only_what_they_saw():
    signed = [yes("Container Orchestration", term="Kubernetes or Docker Swarm")]
    assert "Kubernetes" not in so.signoff_text(signed)
    assert "Kubernetes" not in str(so.merge_into_bank(BANK, [{**signed[0], "employer": "Acme"}], COMPANIES))
    asked = [req("Kubernetes or Docker Swarm")]
    assert pm.open_requirements(asked, signed) == [], "answered, so not asked again"
    so.apply_signed(asked, signed)
    assert (asked[0]["status"], asked[0]["skill"]) == ("covered", "Container Orchestration")


def test_the_app_own_wording_is_not_their_material():
    signed = [yes("Looker", employer="Acme")]
    own = "\n".join(so.own_facts(so.merge_into_bank(BANK, signed, COMPANIES)))
    assert "Looker" not in own
    line = [yes("Incrementality Testing", "Added incrementality tests.", "Acme")]
    out = so.keep_out_of_bullets({"Borealis": ["Used Tableau and Looker."], "Acme": ["Used Tableau and Looker."]}, signed, own)
    assert out == {"Borealis": ["Used Tableau."], "Acme": ["Used Tableau and Looker."]}
    WARNINGS.clear()
    so.keep_out_of_bullets({"Borealis": ["Ran incrementality testing."], "Acme": ["Ran incrementality testing."]}, line, own)
    assert len(WARNINGS) == 1 and "Borealis" in WARNINGS[0]


def test_one_name_in_two_spellings_is_one_warning():
    WARNINGS.clear()
    signed = [yes("Readmission Reduction", term="Readmission reduction")]
    so.keep_out_of_bullets({"Acme": ["Supported readmission reduction on the unit."]}, signed, SOURCE)
    assert len(WARNINGS) == 1


def test_an_employer_no_longer_on_the_resume_is_not_every_employer():
    assert "F9001" not in so.merge_into_bank(BANK, [yes("Looker", employer="Acme Inc")], COMPANIES)


@pytest.mark.parametrize("bullet, name", [
    ("Built dashboards in Looker, cutting report time 30%.", "Looker"), ("Tracked defects in Jira and closed 40 per week.", "Jira"),
    ("Automated reporting and forecasting.", "Reporting"),
])
def test_a_sentence_is_never_broken_to_lift_a_name_out(bullet, name):
    assert so.keep_out_of_bullets({"Borealis": [bullet]}, [yes(name)], SOURCE) == {"Borealis": [bullet]}


def test_a_no_is_flagged_wherever_it_turns_up():
    WARNINGS.clear()
    no = [{"skill": "Change Management", "term": "Change Management", "status": "no"}]
    so.warn_declined(["Led change management for 3 sites."], no)
    assert len(WARNINGS) == 1
    assert "Change Management" in so.signoff_block(no, None, None).title()
    assert "Looker" in so.signoff_block([yes("Looker")], None, None), "sent even when the posting couldn't be read"


def test_an_approved_skill_is_not_asked_about_in_other_words():
    ask = {"skill": "Incrementality Testing", "term": "Geo lift tests", "match": "basic", "tier": "must"}
    assert pm.asks([ask], [yes("Incrementality Testing", "My own wording.")]) == []
    assert pm.asks([ask], [], ["Incrementality Testing"]) == [], "already on the resume"
    assert pm.asks([{**ask, "line": "Added incrementality tests."}], [], ["Incrementality Testing"])


def test_an_ordinary_skill_with_a_real_quote_is_not_asked_about():
    said = {"match": "shown", "skill": "People Development", "quote": "hired and developed analysts"}
    assert check(said, req("People development"))["match"] == "shown"
    assert check({**said, "skill": "Lattice"}, req("People development"))["match"] == "close", "a product stands on its own name"

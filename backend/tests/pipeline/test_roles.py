"""Someone promoted inside one company has two roles under one name. Each keeps its own work."""

import argparse

import pytest

from job_taylor.pipeline import generate as generate_module
from job_taylor.pipeline.factbank import format_fact_bank, validate_citations
from job_taylor.pipeline.parsing import parse_prior_resume
from job_taylor.pipeline.result import result_bullets_by_company, result_citations
from job_taylor.pipeline.roles import employer_of, fact_roles, role_labels, role_of, unique_companies
from job_taylor.pipeline.runtime import WARNINGS

DIRECTOR, ANALYST = "Northwind Traders (Director, Analytics)", "Northwind Traders (Senior Analyst)"
LED = "Lead a team of 7 analysts and data scientists."
AUTOMATED = "Automated weekly sales reporting, saving 10 hours per week."

RESUME = [
    ("Normal", "Experience"),
    ("Normal", "Northwind Traders | Denver, CO\t2019 - Present"), ("Normal", "Director, Analytics"),
    ("List Paragraph", LED),
    ("Normal", "Northwind Traders | Denver, CO\t2016 - 2019"), ("Normal", "Senior Analyst"),
    ("List Paragraph", AUTOMATED),
    ("Normal", "Contoso Retail | Denver, CO\t2014 - 2016"), ("Normal", "Analyst"),
    ("List Paragraph", "Built store-level demand forecasts."),
]
BANK = {
    "F001": {"id": "F001", "employer": "Northwind Traders", "text": LED},
    "F002": {"id": "F002", "employer": "Northwind Traders", "text": AUTOMATED},
    "F003": {"id": "F003", "employer": "Northwind Traders", "text": "Mentored interns every summer."},
}


@pytest.fixture
def jobs():
    WARNINGS.clear()
    return parse_prior_resume(RESUME)["jobs"]


def test_labels_are_unique_and_plain_when_they_can_be(jobs):
    assert role_labels(jobs) == [DIRECTOR, ANALYST, "Contoso Retail"]
    assert employer_of(jobs)[ANALYST] == "Northwind Traders"
    assert unique_companies(jobs) == ["Northwind Traders", "Contoso Retail"]
    twice = [{"company": "Acme", "title": "Analyst", "dates": "2020"}] * 3
    assert len(set(role_labels(twice))) == 3


def test_a_fact_is_tied_to_the_role_the_resume_gives_it(jobs):
    roles = fact_roles(BANK, jobs)
    assert roles == {"F001": DIRECTOR, "F002": ANALYST}, "an unplaced fact stays open to either role"
    assert f"F002 [{ANALYST}]" in format_fact_bank(BANK, roles)
    assert role_of("Built store-level demand forecasts.", "Contoso Retail", jobs) is None, "one role: nothing to settle"


def test_a_bullet_citing_the_other_roles_fact_is_dropped(jobs):
    drafted = {DIRECTOR: ["Led 7 people. [F001]", "Mentored interns. [F003]"], ANALYST: ["Led 7 people. [F001]", "Automated reporting. [F002]"]}
    kept, ids = validate_citations(drafted, BANK, employer_of(jobs), fact_roles(BANK, jobs))
    assert kept == {DIRECTOR: ["Led 7 people.", "Mentored interns."], ANALYST: ["Automated reporting."]}
    assert ids[ANALYST] == [["F002"]]
    assert any(DIRECTOR in w and "F001" in w for w in WARNINGS)


@pytest.mark.parametrize("bank", [BANK, None])
def test_generate_keeps_each_roles_own_work(jobs, bank, monkeypatch):
    """Even when the draft repeats the director's work under the earlier role."""
    cite = (lambda t, f: f"{t} [{f}]") if bank else (lambda t, f: t)
    monkeypatch.setattr(generate_module, "tailor_content", lambda *a, **k: {
        "summary": "Analytics leader.", "skills": ["SQL"], "draft": "",
        "bullets_by_company": {
            DIRECTOR: [cite(LED, "F001")], ANALYST: [cite(LED, "F001"), cite(AUTOMATED, "F002")],
            "Contoso Retail": ["Built store-level demand forecasts."],
        },
    })
    monkeypatch.setattr(generate_module, "collect_extra_sections", lambda *a: [])
    text = "\n".join(t for _, t in RESUME)
    ctx = {
        "fact_bank": bank, "parsed_resume": {"jobs": jobs, "education": []}, "resume_text": text, "source_text": text,
        "job_text": "Analyst", "deny_patterns": [], "deny_name": "", "profile_text": "", "profile_skills": {"tools": [], "skills": []},
        "profile_path": None, "resume_path": None, "contact": {}, "inputs": {},
    }
    args = argparse.Namespace(no_analysis=True, model="m", effort="low", template="classic", cover_letter=False)
    result = generate_module.generate(args, ctx)
    assert [[b["text"] for b in e["bullets"]] for e in result["experience"]] == [
        [LED], [AUTOMATED], ["Built store-level demand forecasts."],
    ]
    assert list(result_bullets_by_company(result)) == [DIRECTOR, ANALYST, "Contoso Retail"]
    assert result_citations(result)[(ANALYST, AUTOMATED)] == (["F002"] if bank else [])


def test_the_sample_fact_bank_keeps_whole_sentences():
    import yaml

    from job_taylor.sample_data import demo_data

    for fact in yaml.safe_load(demo_data.FACT_BANK)["facts"]:
        assert set(fact) == {"id", "employer", "kind", "text", "metrics", "tags"}, fact["id"]
        assert fact["text"].endswith("."), fact["text"]

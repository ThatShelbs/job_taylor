"""Claude's draft is read directly; the transcription call is only for one that strays."""

import json

import pytest

from job_taylor.pipeline import tailoring
from job_taylor.pipeline.draft_reader import read_draft, split_proof
from job_taylor.pipeline.tailoring import _try_parse_format_json

DIRECTOR, ANALYST = "Northwind Traders (Director, Analytics)", "Northwind Traders (Senior Analyst)"
LABELS = [DIRECTOR, ANALYST, "Contoso Retail"]
DRAFT = f"""## Summary

Analytics leader with **11 years** of experience.
Leads a team of 7.

## Experience

### {DIRECTOR}
- Lead a team of 7 analysts,
  partnering with finance. [F004, F010]
- Launched a **marketing mix model**. [F002]

### {ANALYST}
- Automated reporting. [F005]

### Contoso Retail
- Built demand forecasts. [F006]

## Skills
**Measurement:** Marketing Mix Modeling, A/B Testing
"""
EXPECTED = {
    DIRECTOR: ["Lead a team of 7 analysts, partnering with finance. [F004, F010]", "Launched a marketing mix model. [F002]"],
    ANALYST: ["Automated reporting. [F005]"],
    "Contoso Retail": ["Built demand forecasts. [F006]"],
}


@pytest.mark.parametrize("draft", [
    DRAFT,
    DRAFT.replace(f"### {DIRECTOR}", f"**{DIRECTOR}**").replace(f"### {ANALYST}", f"**{ANALYST}**"),
    DRAFT.replace("### Contoso Retail", "### Contoso Retail | Denver, CO"),
    DRAFT.replace("### ", "#### ").replace("- ", "* ").replace("## Skills", "---\n\n## Core Competencies"),
    DRAFT.replace(f"### {ANALYST}", "### NORTHWIND TRADERS: Senior Analyst"),
])
def test_reads_the_layout_and_small_variations(draft):
    got = read_draft(draft, LABELS)
    assert got == {"headline": "", "summary": "Analytics leader with 11 years of experience. Leads a team of 7.", "bullets_by_company": EXPECTED}


@pytest.mark.parametrize("line", ["Analytics Director | Forecasting", "**Analytics Director | Forecasting**"])
def test_reads_the_headline_even_in_bold(line):
    got = read_draft(f"## Headline\n{line}\n\n{DRAFT}", LABELS)
    assert got["headline"] == "Analytics Director | Forecasting" and got["bullets_by_company"] == EXPECTED


@pytest.mark.parametrize("draft", [
    DRAFT.replace("## Summary\n", ""),
    DRAFT.replace("- Automated reporting. [F005]", ""),
    DRAFT.replace(f"### {ANALYST}", "### Northwind Traders"),  # which of the two roles?
    DRAFT.replace("### Contoso Retail", "### Side Projects"),
])
def test_refuses_to_guess(draft):
    assert read_draft(draft, LABELS) is None


def test_names_in_other_scripts_stay_distinct():
    draft = "## Summary\nS.\n## Experience\n### 東京商事\n- Did X.\n### 大阪物産\n- Did Y.\n"
    assert read_draft(draft, ["東京商事", "大阪物産"])["bullets_by_company"] == {"東京商事": ["Did X."], "大阪物産": ["Did Y."]}


@pytest.fixture
def calls(monkeypatch):
    made = []
    monkeypatch.setattr(tailoring, "find_claude_cli", lambda: "claude")

    def fake(_bin, system, user, model=None, effort=None):
        made.append((system, effort))
        if "transcription tool" in system:
            return json.dumps({"summary": "S.", "bullets_by_company": {"Acme": ["Did X."]}})
        return fake.draft

    monkeypatch.setattr(tailoring, "invoke_claude", fake)
    fake.made = made
    return fake


def tailor(jobs):
    return tailoring.tailor_content("profile", "resume", "job", jobs, [], model="m", effort="high")


def test_a_clean_draft_takes_one_call(calls):
    calls.draft = "## Summary\nS.\n\n## Experience\n### Acme\n- Did X.\n\n## Skills\n**Tools:** SQL, Python\n"
    out = tailor([{"company": "Acme", "title": "Analyst"}])
    assert len(calls.made) == 1
    assert out["bullets_by_company"] == {"Acme": ["Did X."]} and out["skills"] == ["SQL", "Python"]


def test_a_messy_draft_falls_back_to_a_cheap_transcription(calls):
    calls.draft = "Here you go: S. At Acme: did X."
    assert tailor([{"company": "Acme", "title": "Analyst"}])["bullets_by_company"] == {"Acme": ["Did X."]}
    assert [effort for _, effort in calls.made] == ["high", "low"]


def test_transcribed_role_names_match_loosely():
    raw = json.dumps({"summary": "S.", "bullets_by_company": {"Northwind Traders - Director, Analytics": ["Led."]}})
    assert _try_parse_format_json(raw, LABELS)["bullets_by_company"][DIRECTOR] == ["Led."]


def test_skill_proof_is_taken_out_of_the_draft():
    draft, proof = split_proof(DRAFT + '\n## Skill proof\n- Complaint Resolution: "resolve complaints"\n- **Triage**: “sorted cases”\n')
    assert "proof" not in draft.lower() and read_draft(draft, LABELS)["bullets_by_company"] == EXPECTED
    assert proof == {"Complaint Resolution": "resolve complaints", "Triage": "sorted cases"}
    assert split_proof(DRAFT) == (DRAFT, {})

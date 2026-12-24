"""The line under the name: close to the posting, never above what they have held."""

import docx
import pytest

from job_taylor.pipeline.guards_quality import checked_headline
from job_taylor.pipeline.render.docx_builder import build_docx
from job_taylor.pipeline.result import result_to_docx_data
from job_taylor.sample_data import demo_data

TITLES, SOURCE = ["Director, Analytics", "Senior Data Analyst"], "Director, Analytics. 11 years of experience."


@pytest.mark.parametrize("line", [
    "Analytics Director | Product Analytics & Experimentation", "Director, Product Analytics | Forecasting", "Senior Data Analyst | SQL",
])
def test_the_postings_words_are_fine_at_a_level_they_held(line):
    assert checked_headline(line, TITLES, SOURCE) == line


@pytest.mark.parametrize("line", [
    "VP of Analytics | Forecasting", "Head of Analytics", "Chief Data Officer", "Analytics Director, MBA", "Analytics Director | 500 models", "x" * 111, "",
])
def test_a_level_credential_or_number_they_never_had_leaves_it_off(line):
    assert checked_headline(line, TITLES, SOURCE) == ""


def test_specialties_nothing_backs_are_taken_out():
    line = "Analytics Director | Forecasting, Pricing & Churn Modeling"
    assert checked_headline(line, TITLES, SOURCE + " Built a churn model.", ["Forecasting"]) == "Analytics Director | Forecasting & Churn Modeling"
    assert checked_headline("Analytics Director | Pricing", TITLES, SOURCE, []) == "Analytics Director"


def test_a_trimmed_headline_still_says_something():
    line, spare = "Senior Data Analyst | Customer Onboarding & Support", ["Account Setup", "Complaint Resolution", "Records"]
    assert checked_headline(line, TITLES, SOURCE + " Customer support.", spare, spare) == "Senior Data Analyst | Account Setup & Complaint Resolution"
    whole = "Senior Data Analyst | Customer Service & Support"
    assert checked_headline(whole, TITLES, SOURCE + " Customer service and support.", ["Customer Service"], []) == "Senior Data Analyst | Customer Service"


def test_it_sits_between_the_name_and_the_contact_line(tmp_path):
    for headline, expected in (("Analytics Director | Forecasting", True), ("", False)):
        build_docx(result_to_docx_data({**demo_data.DEMO_RESULT, "headline": headline}), tmp_path / "r.docx", "classic")
        lines = [p.text for p in docx.Document(str(tmp_path / "r.docx")).paragraphs]
        assert (lines[1] == headline) is expected and "@" in lines[2 if expected else 1]


@pytest.mark.parametrize("line, kept", [
    ("Operations Director | P&L Ownership & R&D Budgeting", "Operations Director | P&L Ownership & R&D Budgeting"),
    ("Senior Data Analyst | SQL | Python", "Senior Data Analyst | SQL | Python"),
    ("Senior Data Analyst, Kubernetes and Terraform", "Senior Data Analyst"),
    ("Director, Product Analytics | SQL", "Director, Product Analytics | SQL"),
])
def test_names_with_an_ampersand_and_skills_hung_on_the_title(line, kept):
    source = "P&L Ownership, R&D Budgeting, SQL, Python. Partnered with product teams on product analytics."
    assert checked_headline(line, [*TITLES, "Operations Director"], source, []) == kept


def test_what_they_said_no_to_stays_out_of_the_headline():
    assert checked_headline("Director, Analytics | Change Management", TITLES, "Led a team.", [], [], {"change management"}) == "Director, Analytics"

"""What counts as evidence for a skill, across professions. The second list matters most."""

import argparse

import pytest

from job_taylor.pipeline.generate import _own_words
from job_taylor.pipeline.skill_evidence import proven_by_quote, skill_supported, supported_form


@pytest.mark.parametrize("skill, evidence", [
    ("Experiment Design", "Designed an experimentation program running 40+ tests."),
    ("Experimentation Programs", "Designed an experimentation program."), ("Demand Forecast", "Built demand forecasts."),
    ("Reporting Automation", "Automated weekly sales reporting, replacing a manual task."),
    ("Cloud Migration", "Migrated 3 systems to the cloud."),
    ("Budget Management", "Managed vendor budgets with 7 engineers."),
    ("Dashboarding", "Created Tableau dashboards for program performance."),
    ("Churn Modeling", "Built a customer churn model that cut churn 12%."),
    ("Medication Administration", "Administered medications to 12 patients a shift."),
    ("Case Management", "Managed cases for 40 families."),
    ("Data Analysis", "Collected and analyzed data for the board."),
    ("Welding", "Welded structural steel to code."),
    ("C++", "Languages: C, C++, Go"), ("C", "Languages: C, C++, Go"), ("Go", "Wrote services in Go to handle payments."),
    ("R", "Python, R, SQL"), (".NET", "Built .NET services."), ("Node.js", "Node.js and React"),
    ("CI/CD", "Set up CI/CD pipelines."), ("CRM (Customer Relationship Management)", "Kept the CRM clean."),
    ("Stakeholder Management", "Led a team of 7."), ("Vendor Management", "Owned the vendor relationship."),
])
def test_supported(skill, evidence):
    assert skill_supported(skill, evidence)


@pytest.mark.parametrize("skill, evidence", [
    # words that only sit near each other in a list
    ("Critical Care", "critical thinking, patient care"), ("SQL Server", "SQL, server maintenance"),
    ("Google Cloud", "Google Docs, cloud storage"), ("Microsoft Project", "Microsoft Office, project tracking"),
    # product names and everyday words
    ("Power Automate", "Automated power reports."), ("Microsoft Teams", "Trained teams on Microsoft Excel."),
    ("React Native", "native plants and reaction times"), ("Spark", "Sparked interest."), ("Excel", "Excelled at sales."),
    ("Windows", "Cleaned window frames."), ("Java", "Wrote JavaScript."), ("Tableau Server", "Created Tableau dashboards."),
    # the wrong sense
    ("Machine Learning", "Learned machine setup on a Haas CNC."), ("Networking", "Terminated network cable."),
    ("Auditing", "Prepared binders for the annual audit."), ("Grading", "5th grade teacher"),
    ("Contracting", "6-month contract"), ("Accounting", "Managed accounts in new markets."),
    ("Engineering", "Partnered with 7 engineers."), ("Project Management", "Managed 3 project engineers."),
    ("Data Management", "Managed a team on the data floor."), ("Data Modeling", "Built a churn model on customer data."),
    # inside another name
    ("C", "C++, C#"), ("C", "Vitamin C drips"), ("R", "Supported R&D"), ("Go", "Go-to-market planning"), ("C", "C++ and Java"),
    # said not to have it
    ("Python", "No experience with Python."), ("Kubernetes", "I have never used Kubernetes"), ("Python", "I haven't used Python much"),
    # "own" is not in "known"
    ("Vendor Management", "Known for punctuality downtown."), ("Enterprise Resource Planning", "Led a team of 7."),
])
def test_not_supported(skill, evidence):
    assert not skill_supported(skill, evidence)


def test_only_the_backed_part_of_a_skill_is_kept():
    assert supported_form("Python (PyTorch, TensorFlow)", "Used Python daily.") == "Python"
    assert supported_form("Python (PyTorch)", "Used Python and PyTorch.") == "Python (PyTorch)"


def test_questions_and_listed_gaps_are_never_evidence(tmp_path):
    notes = tmp_path / "interview_notes.txt"
    notes.write_text("Q: Have you used Kubernetes?\nA: No, but I ran Docker in production.\n\nConfirmed skill: Helm.", encoding="utf-8")
    insights = tmp_path / "posting_insights.txt"
    insights.write_text("Gaps (do not claim these): Terraform", encoding="utf-8")
    said = _own_words(argparse.Namespace(extra_context=notes, posting_insights=insights))
    assert "Docker" in said and "Helm" in said
    assert "Kubernetes" not in said and "Terraform" not in said


def test_a_short_form_in_the_material_backs_the_long_one():
    assert skill_supported("Basic Life Support (BLS)", "Certifications: RN, BLS")
    assert not skill_supported("Basic Life Support (BLS)", "Taught life skills.")


def test_their_own_words_prove_a_skill_they_never_named():
    said = "- Handle patient billing questions and resolve complaints.\nRegistered Nurse, Medical-Surgical\nNo experience with Python"
    proof = {
        "Complaint Resolution": "resolve complaints", "Medical-Surgical Nursing": "Registered Nurse, Medical-Surgical",
        "Phone Support": "answered 60 calls",  # not in the material
        "Billing Support": "Handle patient billing questions",
        "Zendesk": "resolve complaints",  # theirs, but not about the skill
        "Python": "experience with Python",  # they said they don't have it
    }
    assert proven_by_quote(proof, said) == ["Complaint Resolution", "Medical-Surgical Nursing", "Billing Support"]


def test_a_near_twin_or_a_certificate_is_not_proven_by_a_shared_word():
    said = "Kept donor lists in Google Sheets. Supported project managers."
    assert proven_by_quote({"Google Analytics": "Google Sheets", "Project Management Professional (PMP)": "project managers"}, said) == []


def test_an_ordinary_skill_may_be_said_in_other_words_but_a_listed_tool_may_not():
    said = "Trained new nursing assistants. Automated power reports."
    assert proven_by_quote({"Staff Training": "Trained new nursing assistants"}, said) == ["Staff Training"]
    assert proven_by_quote({"Zendesk Guide": "Trained new nursing assistants"}, said, ["Zendesk"]) == []

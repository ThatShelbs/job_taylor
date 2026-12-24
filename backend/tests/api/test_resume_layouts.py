"""Importing people's own resumes: 19 ways to lay out the same jobs, for four careers, as
wrapped PDF text and as Word paragraphs. Every employer, title, place, date and bullet must
come back exactly."""

import textwrap

import pytest

from job_taylor.api.storage.resume_ingest import heuristic_parse, ingest, verify
from job_taylor.pipeline.render.docx_builder import build_docx
from job_taylor.pipeline.render.templates import TEMPLATES, as_options
from job_taylor.pipeline.result import result_to_docx_data
from job_taylor.sample_data import demo_data

LONG = ("Rebuilt the monthly close process with finance and engineering so that regional leaders in Dallas and Austin "
        "could see results in 3 days instead of 11")
LONG_WITH_CAPITALS = ("Coordinated onboarding for new hires across Marketing Operations, Customer Success and Sales "
                      "Enablement, including Salesforce and Tableau training")

# (company, place, title, start, end, bullets): fictional people at names that are hard to tell from titles.
CAREERS = {
    "nurse": [
        ("St. Mary's Hospital", "Tulsa, OK", "Registered Nurse, ICU", "Mar 2020", "Present", ["Cared for 5 patients per shift", LONG_WITH_CAPITALS]),
        ("Mercy Clinic", "Tulsa, OK", "Medical Assistant", "June 2016", "February 2020", ["Roomed 30 patients a day"]),
    ],
    "engineer": [
        ("Partners HealthCare", "Boston, MA", "Senior Software Engineer II", "2021", "Present", [LONG, "Cut page load 40%"]),
        ("Lead Bank", "Kansas City, MO", "Software Engineer", "2018", "2021", ["Shipped the mobile deposit flow", LONG_WITH_CAPITALS]),
        ("Yahoo!", "Remote", "QA Analyst", "2016", "2018", ["Automated 200 regression tests"]),
    ],
    "promoted": [
        ("Procter & Gamble", "Cincinnati, OH", "Director, Customer Analytics", "Jan 2019", "Present", ["Led a team of 12", LONG]),
        ("Procter & Gamble", "Cincinnati, OH", "Senior Manager, Consumer Insights", "Aug 2015", "Jan 2019", ["Ran the brand tracker"]),
        ("Ernst & Young LLP", "Chicago, IL", "Consultant", "Jul 2011", "Jul 2015", ["Advised 9 retail clients", LONG_WITH_CAPITALS]),
    ],
    "retail": [
        ("The Home Depot", "Reno, NV", "Store Manager", "05/2017", "Present", ["Managed 45 associates and a $30M store", LONG_WITH_CAPITALS]),
        ("Blue Bottle Coffee", "Oakland, CA", "Barista", "08/2014", "04/2017", ["Served 300 customers a day"]),
    ],
}


def layout(header, mark="• "):
    def lines(jobs):
        out = []
        for c, place, t, start, end, bullets in jobs:
            out += header(c, place, t, f"{start} - {end}") + [mark + b for b in bullets]
        return out

    return lines


def stacked(company_dated):
    """Titles stacked under one employer line, the usual way to show a promotion."""

    def lines(jobs):
        out, previous = [], None
        for c, place, t, start, end, bullets in jobs:
            if c != previous:
                here = [j for j in jobs if j[0] == c]
                out.append(f"{c}, {place}" + (f"\t{here[-1][3]} - {here[0][4]}" if company_dated else ""))
            out += [f"{t}\t{start} - {end}", *("• " + b for b in bullets)]
            previous = c
        return out

    return lines


LAYOUTS = {
    "company | place, dates / title": layout(lambda c, p, t, d: [f"{c} | {p}\t{d}", t]),
    "title, dates / company, place": layout(lambda c, p, t, d: [f"{t}\t{d}", f"{c}, {p}"]),
    "company, place / title, dates": layout(lambda c, p, t, d: [f"{c}, {p}", f"{t}\t{d}"]),
    "title / company | place | dates": layout(lambda c, p, t, d: [t, f"{c} | {p} | {d}"]),
    "title / company / place / dates": layout(lambda c, p, t, d: [t, c, p, d]),
    "dates / title / company, place": layout(lambda c, p, t, d: [d, t, f"{c}, {p}"]),
    "title | company | place | dates": layout(lambda c, p, t, d: [f"{t} | {c} | {p} | {d}"]),
    "title, company, place / dates": layout(lambda c, p, t, d: [f"{t}, {c}, {p}", d]),
    "title, company (place) dates": layout(lambda c, p, t, d: [f"{t}, {c} ({p}) {d}"]),
    "company (place) - title - dates": layout(lambda c, p, t, d: [f"{c} ({p}) - {t} - {d}"]),
    "dates, company, place / title": layout(lambda c, p, t, d: [f"{d}   {c}, {p}", t]),
    "title - company / place | dates": layout(lambda c, p, t, d: [f"{t} - {c}", f"{p} | {d}"]),
    "no bullet marks": layout(lambda c, p, t, d: [f"{c} | {p}\t{d}", t], mark=""),
    "stacked titles, dated employer": stacked(True),
    "stacked titles, undated employer": stacked(False),
}
UPPERCASE = {"COMPANY / title | place | dates": layout(lambda c, p, t, d: [c.upper(), f"{t} | {p} | {d}"])}
NO_PLACE = {
    "company / title / dates": layout(lambda c, p, t, d: [c, t, d]),
    "company – title (dates)": layout(lambda c, p, t, d: [f"{c} – {t} ({d})"]),
    "title at company, dates": layout(lambda c, p, t, d: [f"{t} at {c}, {d}"]),
}


@pytest.mark.parametrize("wrapped", [True, False], ids=["pdf", "word"])
@pytest.mark.parametrize("name", [*LAYOUTS, *UPPERCASE, *NO_PLACE])
def test_every_layout_reads_exactly(name, wrapped):
    for career, jobs in CAREERS.items():
        lines = {**LAYOUTS, **UPPERCASE, **NO_PLACE}[name](jobs)
        if wrapped:
            lines = [piece for line in lines for piece in (textwrap.wrap(line, 92) if len(line) > 92 else [line.replace("\t", " ")])]
        text = "\n".join(["Sam Doe", "", "Experience", *lines, "", "Education", "State University 2010"])
        structure = heuristic_parse(text, wrapped=wrapped)
        assert [(j.company, j.location, j.title, j.dates, j.bullets) for j in structure.jobs] == [
            (c.upper() if name in UPPERCASE else c, "" if name in NO_PLACE else p, t, f"{start} - {end}", bullets)
            for c, p, t, start, end, bullets in jobs
        ], career
        assert not structure.incomplete()


@pytest.mark.parametrize("template", TEMPLATES)
def test_our_own_resumes_import_cleanly(template, tmp_path):
    path = tmp_path / "resume.docx"
    build_docx(result_to_docx_data(demo_data.DEMO_RESULT), path, as_options(template))
    structure = ingest(path)
    assert [(j.company, j.title, j.dates, j.bullets) for j in structure.jobs] == [
        (e["company"], e["title"], e["dates"], [b["text"] for b in e["bullets"]]) for e in demo_data.DEMO_RESULT["experience"]
    ]
    assert not structure.flags and not structure.incomplete()


def read(body):
    text = "Sam Doe\nExperience\n" + body
    return verify(heuristic_parse(text), text)


def test_other_ways_people_write_dates_and_titles():
    s = read("Marketing Manager, Brightside Ltd, London, UK\nSept 2018 to date\n• Ran campaigns.\n"
             "Intern, Contoso Retail, Summer 2011\n• Filed reports.\n"
             "Brightside | Remote | 2009 - 2010\nHappiness Hero\n• Answered 60 tickets a day.\n• Grew sales from 2009 - 2010 by 8%.\n")
    assert [(j.company, j.title, j.dates) for j in s.jobs] == [
        ("Brightside Ltd", "Marketing Manager", "Sept 2018 to date"), ("Contoso Retail", "Intern", "Summer 2011"),
        ("Brightside", "Happiness Hero", "2009 - 2010"),
    ]
    assert len(s.jobs[2].bullets) == 2, "a date range inside a bullet is not a new job"


def test_what_cannot_be_read_is_reported_not_dropped():
    freelance = read("Freelance Designer   2015 - Present\n• Logos for 40 clients.\n")
    assert freelance.incomplete() and [f.path for f in freelance.flags] == ["jobs.0.company"]
    undated = read("Contoso Retail, Dallas, TX\nAnalyst\n• Built reports.\nBrightside  2014 - 2016\nManager\n• Ran a team.\n")
    assert undated.incomplete() and "Built reports." in undated.unread
    assert read("Contoso Retail\nAnalyst\n• Built reports.\n").incomplete()


SCHOOLS = [
    ("University of Tulsa", "Tulsa, OK", "Bachelor of Science in Biology", "2012"),
    ("Ohio State University", "Columbus, OH", "MBA", "2008 - 2010"),
    ("University of California, Berkeley", "Berkeley, CA", "B.A. Economics", "May 2006"),
    ("MIT", "Cambridge, MA", "Ph.D. in Physics", "2001"),
]


@pytest.mark.parametrize("lines", [
    lambda s, p, d, y: [f"{s}, {p}\t{y}", d],
    lambda s, p, d, y: [f"{d}\t{y}", f"{s}, {p}"],
    lambda s, p, d, y: [f"{d}, {s}, {p}, {y}"],
    lambda s, p, d, y: [f"{d} | {s} | {p} | {y}"],
    lambda s, p, d, y: [s, p, d, y],
    lambda s, p, d, y: [y, d, f"{s}, {p}"],
    lambda s, p, d, y: [f"{s} | {p}", f"{d}, {y}"],
    lambda s, p, d, y: [f"{d} from {s} ({p}) {y}"],
])
def test_schools_and_degrees_in_any_order(lines):
    body = "\n".join(line for school in SCHOOLS for line in lines(*school))
    got = heuristic_parse(f"Sam Doe\nEducation\n{body}").education
    assert [(e.institution, e.location, e.degree, e.dates) for e in got] == SCHOOLS


def test_education_keeps_honors_and_second_degrees():
    text = ("Sam Doe\nEducation\nPurdue University, West Lafayette, IN\nM.S. Statistics, 2012\nGPA: 3.9, magna cum laude\n"
            "B.S. Mathematics, 2010\nExpected May 2026, BS Nursing, University of Iowa")
    assert [(e.institution, e.degree, e.dates) for e in heuristic_parse(text).education] == [
        ("Purdue University", "M.S. Statistics, GPA: 3.9, magna cum laude", "2012"),
        ("Purdue University", "B.S. Mathematics", "2010"),
        ("University of Iowa", "BS Nursing", "May 2026"),
    ]


def test_dates_written_as_a_sentence_are_pointed_out():
    from job_taylor.api.storage.resume_ingest import Job, ResumeStructure

    text = "Harbor Hotel Manager Since the autumn of 2019 Jan 2015 to date 05/2017 - Present"
    s = ResumeStructure(jobs=[Job(company="Harbor Hotel", title="Manager", dates=d) for d in
                              ("Since the autumn of 2019", "Jan 2015 to date", "05/2017 - Present")])
    assert [f.path for f in verify(s, text).flags] == ["jobs.0.dates"]


@pytest.mark.parametrize("bullet_style", ["List Bullet", "List Paragraph"])
def test_a_file_that_only_resembles_our_own_layout_loses_nothing(tmp_path, bullet_style):
    """The strict reader skips Word styles it doesn't know: every bullet went missing, and nothing was flagged."""
    import docx

    d = docx.Document()
    for text, style in [
        ("Dana Whitfield", "Normal"), ("Austin, TX | dana@example.com | 512-555-0142", "Normal"), ("EXPERIENCE", "Normal"),
        ("Contoso Freight | Austin, TX\t2019 - Present", "Normal"), ("Operations Manager", "Normal"),
        ("Cut late deliveries 22% across 14 routes.", bullet_style), ("Led a team of 12 dispatchers.", bullet_style),
    ]:
        d.add_paragraph(text, style=style)
    path = tmp_path / "resume.docx"
    d.save(path)
    read = ingest(path)
    assert [(j.company, j.title, len(j.bullets)) for j in read.jobs] == [("Contoso Freight", "Operations Manager", 2)]
    assert any("dana@example.com" in line for line in read.contact_lines)

"""Reading one posting from a pasted link."""

import json

import httpx
import pytest

from job_taylor.search import render
from job_taylor.search.http import Client
from job_taylor.search.importer import CLOSED, UNREADABLE, ImportFailed, import_url

BODY = "<p>" + "You will lead the data team. Requirements: 8 years of experience in analytics. " * 10 + "</p>"
GREENHOUSE = {"id": 42, "title": "Head of Data", "content": BODY, "company_name": "Initech", "absolute_url": "https://initech.com/jobs?gh_jid=42"}


def importing(url, pages):
    """Import against a tiny fake web: {url substring: json | html | status}. Returns (posting, urls fetched)."""
    seen = []

    def handler(req):
        seen.append(str(req.url))
        for part, answer in pages.items():
            if part in str(req.url):
                if isinstance(answer, int):
                    return httpx.Response(answer)
                return httpx.Response(200, json=answer) if isinstance(answer, dict) else httpx.Response(200, text=answer)
        return httpx.Response(404)

    client = Client(transport=httpx.MockTransport(handler), sleep=lambda s: None)
    return import_url(client, url), [u for u in seen if "robots.txt" not in u]


def test_workday_asks_for_the_one_posting_only():
    info = {"title": "Director, Analytics", "jobDescription": BODY, "location": "Remote", "jobReqId": "R1"}
    p, seen = importing("https://initech.wd1.myworkdayjobs.com/en-US/Careers/job/Remote/Director_R1/apply?source=x",
                        {"/wday/cxs/initech/Careers/job/Remote/Director_R1": {"jobPostingInfo": info, "hiringOrganization": {"name": "1010 Initech Labs, Inc."}}})
    assert (p["title"], p["company"], p["req_id"]) == ("Director, Analytics", "Initech Labs", "R1") and "lead the data team" in p["description_text"]
    assert len(seen) == 1, "paging the board is slow and gets throttled"


def test_greenhouse_behind_the_companys_own_site():
    p, _ = importing("https://careers.initech.com/roles/42?gh_jid=42", {"boards/initech/jobs/42": GREENHOUSE, "careers.initech.com": "<h1>Head of Data</h1>"})
    assert (p["title"], p["company"]) == ("Head of Data", "Initech")


def test_workable_short_link():
    page = '<link rel="alternate" href="https://apply.workable.com/initech/j/AB12">'
    jobs = {"jobs": [{"shortcode": "AB12", "title": "Analyst", "url": "https://apply.workable.com/j/AB12", "description": BODY}]}
    p, _ = importing("https://apply.workable.com/j/AB12", {"accounts/initech": jobs, "/j/AB12": page})
    assert (p["title"], p["company"]) == ("Analyst", "Initech")


def test_structured_data_on_any_careers_page():
    ld = {"@type": "JobPosting", "title": "Director, Data", "description": BODY, "hiringOrganization": {"name": "Initech"}}
    p, _ = importing("https://initech.test/jobs/1", {"initech.test": f'<script type="application/ld+json">{json.dumps(ld)}</script>'})
    assert (p["title"], p["company"]) == ("Director, Data", "Initech")


def test_a_plain_page_that_reads_like_a_posting():
    html = f'<meta property="og:site_name" content="Initech &amp; Co"><h1>Lab Manager</h1>{BODY}<p>Benefits. Apply now.</p>'
    p, _ = importing("https://initech.test/jobs/2", {"initech.test": html})
    assert (p["title"], p["company"]) == ("Lab Manager", "Initech & Co") and "Requirements" in p["description_text"]


def test_a_page_built_by_javascript_is_rendered(monkeypatch):
    monkeypatch.setattr(render, "render", lambda url: render.Rendered(url, f"<h1>Lab Manager</h1>{BODY}<p>Benefits</p>", "", [], []))
    p, _ = importing("https://initech.test/jobs/3", {"initech.test": "<div id=root></div>"})
    assert p["title"] == "Lab Manager"


@pytest.mark.parametrize("url, pages, message", [
    ("https://www.linkedin.com/jobs/view/1", {}, "paste it instead"),
    ("https://jobs.lever.co/initech/abc", {"lever.co": 404}, CLOSED),
    ("https://boards.greenhouse.io/initech/jobs/7", {"greenhouse": 429}, "isn't answering"),
    ("https://initech.test/about", {"initech.test": "<h1>About us</h1><p>We make software.</p>"}, UNREADABLE),
])
def test_says_what_to_do_when_it_cannot(url, pages, message):
    with pytest.raises(ImportFailed, match=message.split(".")[0].replace("?", r"\?")):
        importing(url, pages)


def test_structured_data_that_leaves_the_company_out():
    ld = {"@type": "JobPosting", "title": "Director, Data", "description": BODY}
    p, _ = importing("https://careers.initech.com/jobs/1", {"initech.com": f'<script type="application/ld+json">{json.dumps(ld)}</script>'})
    assert p["company"] == "Initech"

"""Import one posting from its link: a careers page or applicant-tracking link (never a job board
such as LinkedIn or Indeed, which are not fetched). Used wherever a person pastes a link, so a
posting rarely has to be copied by hand."""

import html as htmllib
import re
from urllib.parse import urlsplit

from . import discovery
from . import render as rendering
from .connectors import careers_page, connector_for, greenhouse
from .normalize import html_to_text, new_posting, norm_company, with_pay
from .routes import known_company

NOT_FETCHED = ("indeed.", "glassdoor.", "ziprecruiter.", "linkedin.")
CLOSED = "That posting is no longer on the company's job board. It may be closed."
UNREADABLE = "Couldn't read a job posting on that page. Copy the posting's text and paste it instead."
# A page is only taken for a posting when it reads like one.
_POSTING_WORDS = re.compile(
    r"responsibilit|qualification|requirement|what you.ll|you will|about the (?:role|job|team|position)|experience (?:in|with)|"
    r"years of|we.re looking for|equal opportunity|benefits|apply", re.I
)


class ImportFailed(ValueError):
    pass


def _pretty(token: str) -> str:
    return re.sub(r"[-_]+", " ", token).strip().title()


def _company_from(route: dict, url: str) -> str:
    token = route.get("token") or route.get("tenant") or urlsplit(url).netloc.split(".")[0]
    return _pretty(token)


def _domain_name(url: str) -> str:
    return rendering.site_of(url).split(".")[0]


def _everyday_name(company: str) -> str:
    """"1010 Gilead Sciences, Inc." is how payroll files a company, not what people call it."""
    return re.sub(r",?\s+(?:inc|llc|l\.l\.c|ltd|limited|corp|corporation|plc|gmbh|llp|lp)\.?$", "", re.sub(r"^\d+\s*[-:]?\s+(?=\D)", "", company), flags=re.I)


def _done(posting: dict, route: dict, url: str) -> dict:
    if route.get("ats") == "workday":
        posting["company"] = known_company(route) or _everyday_name(posting["company"])
    posting["company"] = posting["company"] or _company_from(route, url)
    posting["route"] = route
    posting["origin"] = "imported"
    return posting


def _from_board(client, route: dict, url: str) -> dict | None:
    """The posting on its applicant-tracking board: asked for directly where the board allows it."""
    conn = connector_for(route)
    if hasattr(conn, "fetch_one"):
        posting = conn.fetch_one(client, route, url)
        return _done(posting, route, url) if posting else None
    key = norm_company(url)
    for p in conn.list_jobs(client, route, _company_from(route, url), []):
        ext = str(p.get("external_id", ""))
        if ext and (ext in url or url.rstrip("/") == p["url"].rstrip("/") or norm_company(p["url"]) == key):
            conn.hydrate(client, route, p)
            return _done(p, route, url)
    return None


def _meta(html: str, name: str) -> str:
    tag = re.search(rf'<meta[^>]+(?:property|name)=["\']{name}["\'][^>]*>', html, re.I)
    content = re.search(r'content=(["\'])(.*?)\1', tag.group(0), re.S) if tag else None
    return htmllib.unescape(content.group(2)).strip() if content else ""


def _from_page(html: str, url: str) -> dict | None:
    """The posting a page describes in its structured data."""
    found = careers_page.jsonld_postings(html)
    if not found:
        return None
    p = careers_page.posting_from_jsonld(found[0], "", url)
    if len(p["description_text"]) < 200:  # some sites publish only a teaser there
        text = rendering.main_text(html, p["title"])
        if len(text) > len(p["description_text"]) and _POSTING_WORDS.search(text):
            p["description_text"] = text
    p["company"] = p["company"] or _meta(html, "og:site_name") or _pretty(_domain_name(url))
    return p if p["title"] and p["description_text"] else None


def _from_text(html: str, url: str) -> dict | None:
    """The posting as plain page text, when the page clearly is one."""
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.I | re.S)
    title = html_to_text(heading.group(1)).strip() if heading else ""
    title = title or re.split(r"\s+[|–—-]\s+", _meta(html, "og:title"))[0]
    text = rendering.main_text(html, title)
    if not title or len(title) > 150 or len(text) < 600 or len({m.lower() for m in _POSTING_WORDS.findall(text)}) < 3:
        return None
    p = new_posting(source=careers_page.NAME, ats=careers_page.NAME, company=_meta(html, "og:site_name") or _pretty(_domain_name(url)),
                    title=title, external_id=url, url=url, apply_url=url, description_text=text)
    return with_pay(p, text)


def _embedded_board(client, html: str, url: str) -> dict | None:
    """A posting on the company's own site that is served by a board behind it."""
    route = discovery.fingerprint(html)
    if "gh_jid=" in url:  # Greenhouse's own link parameter: the board is named after the company
        tokens = [route["token"]] if route and route["ats"] == "greenhouse" else []
        for token in dict.fromkeys([*tokens, _domain_name(url)]):
            posting = greenhouse.fetch_one(client, {"ats": "greenhouse", "token": token}, url)
            if posting:
                return _done(posting, {"ats": "greenhouse", "token": token}, url)
        return None
    return _from_board(client, route, url) if route and route["ats"] != "workday" else None


def import_url(client, url: str) -> dict:
    url = url.strip()
    host = urlsplit(url).netloc.lower()
    if not host or not url.lower().startswith(("http://", "https://")):
        raise ImportFailed("That does not look like a web address. Paste a full link that starts with https://.")
    if any(h in host for h in NOT_FETCHED):
        raise ImportFailed(
            "Job Taylor does not read job-board pages. Copy the posting's text and paste it instead, "
            "or use the link from the company's own careers page."
        )
    route = discovery.fingerprint(url)
    if route:
        with client.watch() as w:
            posting = _from_board(client, route, url)
        if posting and posting["description_text"]:
            return posting
        if w["trouble"]:
            raise ImportFailed("That company's job board isn't answering right now. Copy the posting's text and paste it instead.")
        raise ImportFailed(CLOSED if not posting else UNREADABLE)

    own = {"ats": "careers_page", "careers_url": url}
    html = client.get_text(url, robots=True) or ""
    posting = _from_page(html, url)
    if not posting and (html or "gh_jid=" in url):
        posting = _embedded_board(client, html, url)
        if posting:
            return posting
    if not posting and client.allowed_by_robots(url):
        page = rendering.render(url)  # a page built by JavaScript
        markup = page.html if page else html
        posting = _from_page(markup, url) or _from_text(markup, url)
    if not posting:
        raise ImportFailed(UNREADABLE)
    return _done(posting, own, url)

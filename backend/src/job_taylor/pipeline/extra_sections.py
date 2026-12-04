"""Optional resume sections (Certifications, Projects, Awards, Volunteer,
Publications, Languages), copied verbatim from the candidate's own profile and
prior resume. Nothing here is written by a model, so nothing can be invented:
the user decides in the Design tab which of them to show."""

import re

from .sources import paras_and_name

# Heading text (lowercased, trailing colon dropped) -> section key.
ALIASES = {
    "certifications": r"certifications?|licen[sc]es?( (and|&) certifications?)?|certifications? (and|&) licen[sc]es?|credentials",
    "projects": r"(selected |key |personal |academic )?projects?",
    "awards": r"(recent |selected )?awards?|honou?rs?( (and|&) awards?)?|awards? (and|&) honou?rs?|recognition",
    "volunteer": r"volunteer(ing| work| experience)?|community (involvement|service)",
    "publications": r"publications?( (and|&) presentations?)?|presentations?|papers",
    "languages": r"languages?|language skills",
}
TITLES = {
    "certifications": "Certifications",
    "projects": "Projects",
    "awards": "Awards",
    "volunteer": "Volunteer Experience",
    "publications": "Publications",
    "languages": "Languages",
}
_PATTERNS = {key: re.compile(rf"^(?:{rx})$", re.IGNORECASE) for key, rx in ALIASES.items()}
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def section_key(heading: str) -> str | None:
    text = heading.strip().rstrip(":").strip()
    return next((key for key, rx in _PATTERNS.items() if rx.match(text)), None)


# Other headings that end an optional section in a prior resume.
_OTHER_HEADINGS = {
    "summary", "professional summary", "executive summary", "profile", "objective", "education",
    "experience", "professional experience", "work experience", "relevant experience", "skills",
    "core competencies", "technical skills", "software/tools", "tools", "applicant info", "contact",
}


def _collect(paras: list, profile_layout: bool) -> dict:
    """In the profile every Normal line is a heading; in a prior resume only a
    recognizable heading is, and any other line is content."""
    found: dict = {}
    current = None
    for style, text in paras:
        text = (text or "").strip()
        if not text:
            continue
        if style == "Normal" or style.startswith("Heading"):
            key = section_key(text)
            heading = text.rstrip(":").strip().lower()
            if key or profile_layout or style.startswith("Heading") or heading in _OTHER_HEADINGS:
                current = key
                if key:
                    found.setdefault(key, [])
                continue
        if current:
            found[current].append(text)
    return found


def collect_extra_sections(profile, resume=None) -> list:
    """[{key, title, items}] from the profile (Normal headings, List Paragraph items)
    and the prior resume, in SECTION order, deduplicated case-insensitively."""
    merged: dict = {}
    sources = [(profile, True)] + ([(resume, False)] if resume is not None else [])
    for source, strict in sources:
        try:
            paras, _ = paras_and_name(source)
        except Exception:  # an unreadable optional source never stops a run
            continue
        for key, items in _collect(paras, strict).items():
            bucket = merged.setdefault(key, [])
            seen = {i.lower() for i in bucket}
            for item in items:
                item = re.sub(r"\s+", " ", item).strip(" •-")
                if item and item.lower() not in seen:
                    bucket.append(item)
                    seen.add(item.lower())
    return [
        {"key": key, "title": TITLES[key], "items": merged[key]}
        for key in TITLES
        if merged.get(key)
    ]


def career_years(jobs: list, this_year: int) -> float | None:
    """Years since the earliest dated role started, for the 1-vs-2-page default."""
    years = [int(y) for job in jobs for y in _YEAR_RE.findall(job.get("dates") or "")]
    return float(this_year - min(years)) if years else None

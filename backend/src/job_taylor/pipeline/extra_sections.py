"""Optional resume sections (Certifications, Projects, Awards, Volunteer,
Publications, Languages), copied verbatim from the candidate's own profile and
prior resume. Nothing here is written by a model, so nothing can be invented:
the user decides in the Design tab which of them to show."""

import re

from .roles import shared_words
from .runtime import warn
from .skill_evidence import is_checkable, states_license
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


def _tells(text: str, other: str, share: float) -> bool:
    """True when `other` already says what `text` says, figures included."""
    numbers = set(re.findall(r"\d+", text))
    return numbers <= set(re.findall(r"\d+", other)) and shared_words(text, other) >= share


def without_repeats(sections: list, bullets_by_role: dict, companies: list) -> tuple:
    """(sections, bullets_by_role) with nothing said twice.

    A profile's Projects list is often work done at an employer ("Contoso: automated weekly
    reporting") that an Experience bullet already tells; such a line is left out. A line no bullet
    tells always stays. The other way round, a bullet that is only an award (or certificate) already
    listed in its own section is dropped."""
    bullets = [b for bs in bullets_by_role.values() for b in bs]
    employer = re.compile(rf"^(?:{'|'.join(re.escape(c) for c in companies)})\s*(?:[:,|]|\s[–-]\s)\s*", re.IGNORECASE)
    kept_sections, listed = [], []
    for section in sections:
        items = section["items"]
        if section["key"] == "projects":
            own = [employer.sub("", item) if companies else item for item in items]
            # A short line is a title: it goes only with the detail under it, never by itself.
            told = [len(line.split()) > 3 and any(_tells(line, b, 0.6) for b in bullets) for line in own]
            for i in range(len(items) - 2, -1, -1):
                told[i] = told[i] or (len(own[i].split()) <= 3 and told[i + 1])
            items = [item for item, gone in zip(items, told) if not gone]
            if any(told):
                print(f"  Left {sum(told)} project line(s) out: the Experience section already tells them.")
        else:
            listed += items
        if items:
            kept_sections.append({**section, "items": items})
    kept_bullets = {}
    for role, bs in bullets_by_role.items():
        fresh = [b for b in bs if not any(_tells(b, item, 0.8) for item in listed)]
        kept_bullets[role] = fresh or bs
        for b in bs if fresh else []:
            if b not in fresh:
                warn(f"left out a bullet under {role} that only repeats another section: {b[:80]}")
    return kept_sections, kept_bullets


def career_years(jobs: list, this_year: int) -> float | None:
    """Years since the earliest dated role started, for the 1-vs-2-page default."""
    years = [int(y) for job in jobs for y in _YEAR_RE.findall(job.get("dates") or "")]
    return float(this_year - min(years)) if years else None


def without_certifications(skills: list, sections: list) -> list:
    """The skills minus any license or certificate the Certifications section on the page already
    names: "RN License" beside "Registered Nurse, State of Ohio" reads as padding."""
    named = [i for s in sections if s["key"] == "certifications" for i in s["items"]]
    return [s for s in skills if not (is_checkable(s) and any(states_license(s, i) for i in named))]

"""Resume file -> text -> structure, with no Claude involved: pull the text out of a
.pdf/.docx/.txt, then parse it heuristically (section headings, date-range entry
headers, bullet markers, wrapped-line joining)."""

import re
from pathlib import Path

from job_taylor.pipeline.sources import open_docx

from .education import parse_education
from .experience import parse_experience
from .models import IngestError, OtherSection, ResumeStructure

BULLET_CHARS = "•●▪◦‣∙·■□➢➤►–-*"
BULLET_RE = re.compile(rf"^\s*[{re.escape(BULLET_CHARS)}]\s+|^\s*[•●▪◦]\s*")


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        try:
            pages = PdfReader(str(path)).pages
        except Exception as exc:  # pypdf raises many types on malformed files
            raise IngestError(f"Could not read that PDF ({exc}).") from None
        text = "\n".join((page.extract_text() or "") for page in pages).strip()
        if not text:
            raise IngestError("That PDF has no selectable text (it may be a scanned image). Upload the Word version instead.")
        return text
    if suffix == ".docx":
        d = open_docx(path)
        lines = []
        for p in d.paragraphs:
            if not p.text.strip():
                continue
            is_list = p.style.name.lower().startswith("list") or p._p.pPr is not None and p._p.pPr.numPr is not None
            lines.append(("• " if is_list and not BULLET_RE.match(p.text) else "") + p.text.rstrip())
        for table in d.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    lines.append("\t".join(dict.fromkeys(cells)))
        return "\n".join(lines)
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="replace")
    raise IngestError("Upload a .pdf or .docx resume.")


# ---------------------------------------------------------------------------
# Heuristic parser
# ---------------------------------------------------------------------------

SECTION_ALIASES = {
    "summary": {"summary", "professional summary", "profile", "professional profile", "about", "about me",
                "career summary", "executive summary", "objective", "overview"},
    "experience": {"experience", "professional experience", "work experience", "employment",
                   "employment history", "work history", "career history", "relevant experience",
                   "professional background", "career experience", "employment experience", "selected experience",
                   "professional history", "additional experience", "experience and achievements",
                   "experience & achievements", "relevant work experience", "related experience"},
    "education": {"education", "education & training", "education and training", "academic background"},
    "skills": {"skills", "core competencies", "technical skills", "skills & tools", "skills and tools",
               "competencies", "key skills", "areas of expertise", "tools", "technologies", "core skills",
               "technical proficiencies", "technical expertise", "expertise", "skills & expertise",
               "skills and expertise", "skills & abilities", "skills and abilities", "software", "technical skills & tools"},
}
OTHER_SECTIONS = {"projects", "awards", "certifications", "publications", "volunteer", "volunteering",
                  "honors", "honors & awards", "awards & recognition", "languages", "interests",
                  "leadership", "patents", "presentations", "speaking", "affiliations", "training",
                  "licenses & certifications", "licenses and certifications", "certifications & licenses",
                  "certifications and licenses", "professional development", "volunteer experience",
                  "selected projects", "personal projects", "community involvement", "professional affiliations",
                  "memberships", "awards and honors", "awards & honors", "honors and awards", "references",
                  "activities", "additional information", "hobbies", "coursework", "relevant coursework"}

def _heading_key(line: str) -> str | None:
    key = re.sub(r"[:#*_]+", "", line).strip().lower()
    key = re.sub(r"\s+", " ", key)
    if not key or len(key) > 40:
        return None
    for section, aliases in SECTION_ALIASES.items():
        if key in aliases:
            return section
    if key in OTHER_SECTIONS:
        return "other"
    return None


def _is_bullet(line: str) -> bool:
    return bool(BULLET_RE.match(line))


def _strip_bullet(line: str) -> str:
    return BULLET_RE.sub("", line, count=1).strip()


def heuristic_parse(text: str, wrapped: bool = True) -> ResumeStructure:
    sections: dict = {}
    order: list = []
    other_titles: dict = {}
    current = "_header"
    sections[current] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        key = _heading_key(line) if line.strip() and not _is_bullet(line) else None
        if key:
            current = key if key != "other" else f"other:{line.strip().rstrip(':').strip()}"
            if key == "other":
                other_titles[current] = line.strip().rstrip(":").strip().title()
            sections.setdefault(current, [])
            order.append(current)
            continue
        sections[current].append(line)

    structure = ResumeStructure(source="heuristic", raw_text=text)
    structure.contact_lines = [l.strip() for l in sections.get("_header", []) if l.strip()]
    structure.summary = " ".join(
        _strip_bullet(l) if _is_bullet(l) else l.strip() for l in sections.get("summary", []) if l.strip()
    )

    structure.jobs, structure.unread = parse_experience(sections.get("experience", []), _is_bullet, _strip_bullet, wrapped)
    structure.education = parse_education(sections.get("education", []), _is_bullet, _strip_bullet)
    if sections.get("skills"):
        structure.other_sections.append(
            OtherSection(title="Skills", lines=[_strip_bullet(l) for l in sections["skills"] if l.strip()])
        )
    for key in order:
        if key.startswith("other:") and sections.get(key):
            structure.other_sections.append(
                OtherSection(title=other_titles[key], lines=[_strip_bullet(l) for l in sections[key] if l.strip()])
            )
    return structure

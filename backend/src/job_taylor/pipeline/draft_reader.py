"""Reading Claude's draft directly. The draft follows a fixed layout (prompts.PIPELINE_OUTPUT_CONTRACT), so no
second Claude call is needed to turn it into data, and nothing can be lost or reworded on the
way. Returns None when a draft strays from the layout; tailoring.py then falls back to a
transcription call."""

import re

from .skill_lists import SKILLS_SECTION_HEADING_RE

_SUMMARY_RE = re.compile(r"^(professional |executive |career )?(summary|profile)$", re.IGNORECASE)
_PROOF_HEADING_RE = re.compile(r"^#*\s*\**skill proof\**:?\s*$", re.IGNORECASE | re.MULTILINE)
_PROOF_RE = re.compile(r"^\s*[-*•]\s*\**([^:\"“]+?)\**\s*:\**\s*[\"“](.+?)[\"”]", re.MULTILINE)
_HEADLINE_RE = re.compile(r"^(resume |professional )?headline$", re.IGNORECASE)
_EXPERIENCE_RE = re.compile(r"^(professional |work |relevant )?experience$", re.IGNORECASE)
_HEADING_RE = re.compile(r"^(#{1,6}\s+\S.*|\*\*[^*]+\*\*:?)$")
_BULLET_RE = re.compile(r"^[-*•]\s+(.*)$")


def role_key(text: str) -> str:
    """Letters and digits only, so "Acme (Director)" and "ACME - Director" compare equal."""
    return re.sub(r"[\W_]+", "", text.lower())


def _plain(text: str) -> str:
    """Text without markdown emphasis."""
    return re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), text).strip()


def _match_role(heading: str, labels: list) -> str | None:
    """The role a heading names: the label itself, or the label then more detail ("Acme | Denver, CO")."""
    key = role_key(heading)
    exact = next((label for label in labels if role_key(label) == key), None)
    if exact:
        return exact
    lowered = heading.lower()
    starts = [
        label for label in labels
        if lowered.startswith(label.lower()) and re.match(r"\s*(\||,|:|-|–|—|\(|\t)", heading[len(label):])
    ]
    return max(starts, key=len) if starts else None


def split_proof(draft: str) -> tuple:
    """(the resume part, {skill: the words quoted for it})."""
    found = _PROOF_HEADING_RE.search(draft)
    if not found:
        return draft, {}
    return draft[: found.start()].rstrip(), dict(_PROOF_RE.findall(draft[found.end():]))


def read_draft(draft: str, labels: list) -> dict | None:
    """{"headline", "summary", "bullets_by_company"} from a draft that covers every role in `labels`, else None."""
    headline, summary, bullets, where = [], [], {label: [] for label in labels}, None
    for raw in draft.splitlines():
        line = raw.strip()
        if not line or re.fullmatch(r"[-*_]{3,}", line):
            continue
        heading = re.sub(r"^#{1,6}\s*|\*\*", "", line).strip().rstrip(":").strip()
        if _HEADING_RE.match(line) or role_key(heading) in {role_key(label) for label in labels}:
            role = _match_role(heading, labels)
            if role:
                where = role
            elif _HEADLINE_RE.match(heading):
                where = "headline"
            elif _SUMMARY_RE.match(heading):
                where = "summary"
            elif SKILLS_SECTION_HEADING_RE.match(heading):
                where = "skills"
            elif _EXPERIENCE_RE.match(heading):
                where = "experience"
            elif where == "headline" and not headline:
                headline.append(heading)  # the line itself, set in bold
            elif where != "skills":
                return None  # a heading we don't know: don't guess whose bullets follow
            continue
        if where == "headline":
            headline.append(_plain(line))
        elif where == "summary":
            summary.append(_plain(line))
        elif where in bullets:
            bullet = _BULLET_RE.match(line)
            if bullet:
                bullets[where].append(_plain(bullet.group(1)))
            elif bullets[where]:
                bullets[where][-1] += " " + _plain(line)  # a wrapped line
    if not summary or not all(bullets.values()):
        return None
    return {"headline": " ".join(headline[:1]), "summary": " ".join(summary), "bullets_by_company": bullets}

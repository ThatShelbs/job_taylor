"""Deterministic validation/correction guards: cheap, precise checks that don't depend
on LLM self-compliance (inflated years, cross-employer bullets, unsupported numbers,
overclaiming phrasing, the never-claim list, em dashes)."""

import re
import sys
from pathlib import Path

from job_taylor.config import DO_NOT_CLAIM_EXAMPLE, DO_NOT_CLAIM_PATH

from .runtime import warn
from .skill_evidence import skill_supported, supported_form

YEARS_RE = re.compile(r"(\d+)\+?\s*years?\s+of\s+experience", re.IGNORECASE)


# The summary phrases tenure more loosely than the source ("15+ years leading",
# "over 12 years"), so match any "N years" there, not only "N years of experience".
SUMMARY_YEARS_RE = re.compile(r"(\d+)\+?\s*years?\b", re.IGNORECASE)


def fix_years_of_experience(summary: str, resume_text: str) -> str:
    source_match = YEARS_RE.search(resume_text)
    if not source_match:
        return summary
    source_years = int(source_match.group(1))

    def correct(match: re.Match) -> str:
        generated_years = int(match.group(1))
        if generated_years <= source_years + 2:
            return match.group(0)
        print(
            f"  Correcting inflated experience claim: '{match.group(0)}' -> "
            f"'{source_years}...' (source resume states {source_years} years)"
        )
        return str(source_years) + match.group(0)[len(match.group(1)):]

    return SUMMARY_YEARS_RE.sub(correct, summary)


# Generic first words that shouldn't be treated as a company's identifying
# keyword (would cause false-positive matches against unrelated bullets).
_GENERIC_COMPANY_WORDS = {"the", "american", "national", "united", "global", "first"}


def company_keywords(name: str) -> list:
    """Distinctive name(s) to search for — the full name, and its first word
    if that word is specific enough to be a reliable signal on its own (e.g.
    "Allstate" from "Allstate Insurance Company")."""
    keywords = [name]
    first_word = name.split()[0] if name.split() else ""
    if len(first_word) >= 4 and first_word.lower() not in _GENERIC_COMPANY_WORDS:
        keywords.append(first_word)
    return keywords


def strip_cross_employer_mentions(bullets_by_company: dict, employers: dict | None = None) -> dict:
    """`employers` maps a role label to its company, so two roles at one employer don't count as each other's rival."""
    employers = employers or {}
    companies = list(bullets_by_company.keys())
    names = {c: employers.get(c, c) for c in companies}
    other_keywords = {
        company: [
            (names[other], kw) for other in companies if names[other] != names[company] for kw in company_keywords(names[other])
        ]
        for company in companies
    }
    cleaned = {}
    for company, bullets in bullets_by_company.items():
        kept = []
        for bullet in bullets:
            hit = next(
                (other for other, kw in other_keywords[company] if kw.lower() in bullet.lower()),
                None,
            )
            if hit:
                warn(
                    f"dropped a bullet under {company} that mentioned "
                    f"{hit} (cross-employer content is not allowed): {bullet[:80]}..."
                )
                continue
            kept.append(bullet)
        cleaned[company] = kept
    return cleaned


NUMBER_RE = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s*[%KMB]?\+?")


def warn_unsupported_numbers(text: str, label: str, source_text: str) -> None:
    source_digits = {re.sub(r"[^\d]", "", n) for n in NUMBER_RE.findall(source_text)}
    for match in NUMBER_RE.findall(text):
        digits = re.sub(r"[^\d]", "", match)
        if len(digits) < 2:
            continue  # skip single-digit numbers (e.g. "3 direct reports") — too noisy to check
        if digits not in source_digits:
            warn(f"'{match}' in {label} was not found in the source documents, please verify.")


def warn_unverified_skills(skills: list, evidence: str) -> None:
    """Warn-only check, used when re-rendering a result the user may have edited by hand."""
    for skill in skills:
        if not skill_supported(skill, evidence):
            warn(f"skill '{skill}' isn't in your profile, resume, or fact bank, please verify.")


def drop_unverified_skills(skills: list, source_text: str, extra_evidence: str = "") -> list:
    """Remove skills the candidate's own material does not support, and say so.

    A hard, checkable skill (a tool, language, platform, method name) must be named, or plainly
    described, in the profile, prior resume, fact bank, or confirmed interview answers;
    otherwise it is dropped, because a recruiter can verify it in one question. So are unsupported
    names in brackets: "Python (PyTorch)" becomes "Python". A soft skill (leadership, stakeholder
    influence, ownership) is kept when that material shows leadership
    or ownership work, since it can be spoken to with a story."""
    evidence = source_text + "\n" + extra_evidence
    kept = []
    for skill in skills:
        if not re.sub(r"\([^)]*\)", "", skill).strip():
            continue
        backed = supported_form(skill, evidence)
        if backed:
            if backed not in kept:
                kept.append(backed)
        else:
            warn(f"kept '{skill}' off the skills list until you say it's yours: nothing in your material says it.")
    return kept


_SELF_TALK_RE = re.compile(
    r"^correction:|\b(?:final|revised|corrected|rewritten|updated) (?:summary|version|bullet|headline|draft|line)(?=:| (?:below|follows|is)\b)|\bscratch that\b|"
    r"\blet me (?:re|fix|correct|try)|\bno [\"“']\w+[\"”'] allowed\b|"
    r"\b(?:word|sentence) count\b|^here(?:'s| is) the\b",
    re.IGNORECASE,
)


def drop_self_talk(text: str) -> str:
    """A draft that corrects itself in mid-line ("Correction: ... Final summary below. ...") keeps
    only the finished try: what follows the last note to itself, or what came before the first."""
    cited = re.search(r"\s*\[[^\]]*\]\s*$", text)
    sentences = re.split(r"(?<=[.!?:])\s+", (text[: cited.start()] if cited else text).strip())
    notes = [i for i, s in enumerate(sentences) if _SELF_TALK_RE.search(s)]
    if not notes:
        return text
    after, before = " ".join(sentences[notes[-1] + 1 :]), " ".join(sentences[: notes[0]])
    kept = after if len(after.split()) >= 5 else before
    if not kept:
        return text
    warn(f"removed a drafting note from the text, please read it once: {kept[:80]}...")
    return kept + (cited.group().rstrip() if cited else "")


ANALOGY_RE = re.compile(
    r"\b(analogous to|directly applicable to|the same \w+ (?:used|applied) for)\b",
    re.IGNORECASE,
)


def warn_analogy_phrasing(bullets_by_company: dict) -> None:
    for company, bullets in bullets_by_company.items():
        for bullet in bullets:
            if ANALOGY_RE.search(bullet):
                warn(
                    f"a bullet under {company} uses comparison phrasing that "
                    f"may overclaim relevance to unfamiliar terms, please review: {bullet[:100]}..."
                )


def load_deny_patterns(path: Path | None = None) -> list:
    """Compile the hard "never claim" list. Missing file means no deny list."""
    path = path or DO_NOT_CLAIM_PATH
    if not path.exists() and path == DO_NOT_CLAIM_PATH:
        path = DO_NOT_CLAIM_EXAMPLE  # fresh download: fall back to the starter list
    if not path.exists():
        return []
    patterns = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            patterns.append(re.compile(line, re.IGNORECASE))
        except re.error as exc:
            sys.exit(f"Invalid regex in {path.name}: {line!r} ({exc})")
    return patterns


def find_deny_violations(
    summary: str, bullets_by_company: dict, skills: list, patterns: list, extra_sections: list | None = None
) -> list:
    """Return (location, pattern, text) for every prohibited-claim match. Unlike
    the warn_* checks, a hit here is a hard failure: these are T4 claims
    (credentials, role identities, unsupported tools) that must never ship."""
    sections = [("summary", summary)]
    sections += [(f"bullet under {c}", b) for c, bs in bullets_by_company.items() for b in bs]
    sections += [("skills", s) for s in skills]
    sections += [
        (section.get("title") or section.get("key", "a section"), item)
        for section in extra_sections or []
        for item in section.get("items") or []
    ]
    return [
        (where, p.pattern, text)
        for where, text in sections
        for p in patterns
        if p.search(text)
    ]


def remove_em_dashes(text: str) -> str:
    """Backstop for the "no em dashes" style rule — prompt compliance isn't
    guaranteed, so replace any that slip through with a comma (safe for the
    fragment-style clauses resume bullets/summaries use)."""
    text = re.sub(r"\s*—\s*", ", ", text)
    # A spaced en dash (" – ") is the same tell; an unspaced one ("2019–2021")
    # is a range and stays.
    text = re.sub(r"\s+–\s+", ", ", text)
    return re.sub(r",\s*,", ",", text)

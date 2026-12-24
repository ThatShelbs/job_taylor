"""Telling apart several roles at one employer (a promotion), so work done in one role is
never printed under another. Everything downstream keys bullets by a role's label: the
company name when it is unique, else "Company (Title)"."""

import re

from .runtime import warn

MATCH = 0.6  # share of a text's words found in a source bullet for the two to be the same work
MARGIN = 0.25  # how far ahead of the next-best role that match must be


def role_labels(jobs: list) -> list:
    """One unique label per role, in order. `jobs` are parsed roles or a result's experience entries."""
    labels = []
    companies = [job["company"] for job in jobs]
    for job in jobs:
        label = job["company"]
        if companies.count(label) > 1:
            label = f"{job['company']} ({job.get('title') or job.get('dates') or 'role'})"
            if label in labels:
                label = f"{job['company']} ({job.get('title', '')}, {job.get('dates', '')})"
        base, n = label, 2
        while label in labels:
            label, n = f"{base} #{n}", n + 1
        labels.append(label)
    return labels


def employer_of(jobs: list) -> dict:
    """role label -> company name."""
    return {label: job["company"] for label, job in zip(role_labels(jobs), jobs)}


def unique_companies(jobs: list) -> list:
    return list(dict.fromkeys(job["company"] for job in jobs))


def _words(text: str) -> set:
    return {w[:6] for w in re.findall(r"[a-z]{4,}|\d[\d,.]*", text.lower())}


def shared_words(text: str, other: str) -> float:
    """The share of `text`'s own words that `other` also says (0 to 1)."""
    words = _words(text)
    return len(words & _words(other)) / len(words) if words else 0.0


def role_of(text: str, company: str, jobs: list) -> str | None:
    """The role at `company` whose own source bullets clearly describe this work. None when the
    company has one role, or when no role (or more than one) matches."""
    roles = [(label, job) for label, job in zip(role_labels(jobs), jobs) if job["company"] == company]
    words = _words(text)
    if len(roles) < 2 or not words:
        return None
    scored = sorted(
        ((max((len(words & _words(b)) / len(words) for b in job["source_bullets"]), default=0.0), label) for label, job in roles),
        reverse=True,
    )
    (best, label), (second, _) = scored[0], scored[1]
    return label if best >= MATCH and best - second >= MARGIN else None


def fact_roles(fact_bank: dict | None, jobs: list) -> dict:
    """fact id -> role label, for facts from an employer with several roles where the prior resume settles it."""
    found = {fid: role_of(str(f["text"]), f["employer"], jobs) for fid, f in (fact_bank or {}).items()}
    return {fid: label for fid, label in found.items() if label}


def drop_other_role_work(bullets_by_role: dict, jobs: list) -> dict:
    """For an employer with several roles: drop a bullet that repeats another role's bullet, or
    that the prior resume plainly places in a different role. Bullets are otherwise unchanged."""
    employers, kept, seen = employer_of(jobs), {}, set()
    for label, bullets in bullets_by_role.items():
        company = employers.get(label, label)
        kept[label] = []
        for bullet in bullets:
            owner = role_of(bullet, company, jobs)
            key = (company, " ".join(bullet.lower().split()))
            if owner and owner != label:
                warn(f"dropped a bullet under {label} that describes work from {owner}: {bullet[:80]}...")
            elif label != company and key in seen:
                warn(f"dropped a bullet under {label} that repeats one from another role there: {bullet[:80]}...")
            else:
                seen.add(key)
                kept[label].append(bullet)
    return kept

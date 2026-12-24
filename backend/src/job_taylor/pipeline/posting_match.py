"""Matching the posting's open requirements to the candidate's nearest real work. One Claude call
proposes (rules: .claude/skills/posting-match); this module checks every proposal against the
material, applies the ones the material already proves, and leaves the rest for the candidate to
sign off. Nothing here puts a grey-area claim on a resume by itself."""

import re
from concurrent.futures import ThreadPoolExecutor

from job_taylor.claude_cli import ask_for_json
from job_taylor.config import POSTING_MATCH_SKILL_PATH

from .factbank import format_fact_bank
from .guards import NUMBER_RE, company_keywords, remove_em_dashes
from .prompts import load_skill
from .runtime import warn
from .signoffs import approved, declined_names
from .skill_evidence import about, is_checkable, is_soft_skill, skill_supported, states_license

ITEMS_PER_CALL, MAX_CALLS = 12, 2
MAX_DETAILS = 5
MAX_ASKS = 24  # everything in one sitting beats a second round of questions
_ORDER = {"detail": 0, "basic": 1, "close": 2, "ask": 3}
_TIERS = {"must": 0, "tool": 1, "competency": 2, "nice": 3}


def open_requirements(requirements: list, signoffs: list) -> list:
    """The ones worth matching: not already backed, and not already answered."""
    no = declined_names(signoffs) | {str(s.get("term") or "").lower() for s in approved(signoffs)}
    return [
        r for r in requirements
        if r["status"] != "covered" and r["term"].lower() not in no
    ]


def _digits(text: str) -> set:
    return {re.sub(r"\D", "", n) for n in NUMBER_RE.findall(text)}


def _clean(value, limit: int) -> str:
    return remove_em_dashes(re.sub(r"\s+", " ", str(value or "")).strip())[:limit]


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def check_proposal(item: dict, req: dict, bank: dict, source_text: str, companies: list, deny: list) -> dict | None:
    """One proposal, made safe to show: real ids only, no figure or employer that isn't theirs, and
    "shown" only with proof. None when there is nothing to propose."""
    match = str(item.get("match") or "").lower()
    skill = _clean(item.get("skill"), 60) or req["term"]
    checkable = is_checkable(skill) or is_checkable(req["term"])
    if match not in ("shown", "basic", "close", "ask") or (checkable and match != "shown"):
        return None
    ids = [i for i in map(str, item.get("ids") or []) if i in bank and bank[i]["employer"] != "unassigned"][:4]
    employer = item.get("employer") if item.get("employer") in companies else "general"
    line = "" if req.get("tool") else _clean(item.get("line"), 260)
    if line:
        basis = " ".join(bank[i]["text"] for i in ids) if ids else source_text
        others = [kw for c in companies if c != employer for kw in company_keywords(c)]
        if _digits(line) - _digits(basis) or any(kw.lower() in line.lower() for kw in others):
            line = ""
    if any(p.search(t) for p in deny for t in (skill, line) if t):
        return None
    because = _clean(item.get("because"), 220)
    if not checkable and not is_soft_skill(skill) and skill_supported(skill, source_text):
        match = "shown"  # named in their material already, so there is nothing to ask
    elif match == "shown":
        quote = str(item.get("quote") or "")
        real = len(_squash(quote)) >= 6 and _squash(quote) in _squash(source_text)
        proof = " ".join([*(bank[i]["text"] for i in ids), quote if real else ""]).strip()
        if checkable:
            if not proof or not states_license(skill, proof):
                return None  # a license is on the page or it isn't
        elif not proof or req.get("tool") or not (req["kind"] == "soft" or about(skill, req["term"]) or about(skill, proof)):
            match = "close"
            because = because or "Your material comes close to this without saying it outright. Is it yours?"
    if not line:
        employer = "general"  # knowing a tool says nothing about where it was used
    return {
        "term": req["term"], "skill": skill, "kind": req["kind"], "tier": req["tier"], "match": match,
        "because": because, "ids": ids, "employer": employer, "line": line,
    }


def check_detail(item: dict, bank: dict, companies: list, deny: list) -> dict | None:
    """A question whose answer is a number or a few words, about one real job."""
    label, ask, employer = _clean(item.get("label"), 60), _clean(item.get("ask"), 200), item.get("employer")
    if not label or not ask or employer not in companies or any(p.search(label) for p in deny):
        return None
    return {
        "term": label, "skill": label, "kind": "soft", "tier": "must", "match": "detail", "because": ask, "employer": employer,
        "ids": [i for i in map(str, item.get("ids") or []) if i in bank][:2], "line": "", "example": _clean(item.get("example"), 60),
    }


def _ask(message: str, model: str | None, effort: str | None) -> tuple:
    try:
        reply = ask_for_json(load_skill(POSTING_MATCH_SKILL_PATH), message, model, effort) or {}
        items = reply.get("items")
        problem = "" if isinstance(items, list) else "the reply could not be read"
    except SystemExit as exc:
        problem = str(exc)[:80]
    if problem:
        warn(f"could not look for some close matches to this posting ({problem}).")
        return [], []
    details = reply.get("details")
    return items, details if isinstance(details, list) else []


def match_requirements(
    requirements: list, signoffs: list, material: str, bank: dict | None, source_text: str, companies: list,
    deny: list, model: str | None = None, effort: str | None = None,
) -> list:
    """Proposals for every open requirement. Advisory: any failure returns none and says so."""
    todo = open_requirements(requirements, signoffs)
    if not todo:
        return []
    head = (
        f"{material}\n\nFACT BANK:\n{format_fact_bank(bank) if bank else '(none)'}\n\n"
        f"EMPLOYERS: {', '.join(companies)}\n\nWHAT THE POSTING ASKS FOR:\n"
    )
    numbered = [f"{i}. {r['term']}{' (named tool)' if r.get('tool') else ''}" for i, r in enumerate(todo, 1)]
    # A long list is split over calls that run side by side, so this finishes before the draft does.
    parts = max(1, min(MAX_CALLS, -(-len(numbered) // ITEMS_PER_CALL)))
    with ThreadPoolExecutor(parts) as pool:
        wanted = "\n\nDETAILS WANTED"
        replies = list(pool.map(
            lambda k: _ask(head + "\n".join(numbered[k::parts]) + (wanted if k == 0 else ""), model, effort), range(parts)
        ))
    items = [item for found, _ in replies for item in found]
    proposals, seen = [], set()
    for item in items:
        n = item.get("n") if isinstance(item, dict) else None
        if not isinstance(n, int) or not 1 <= n <= len(todo):
            continue
        p = check_proposal(item, todo[n - 1], bank or {}, source_text, companies, deny)
        if p and p["skill"].lower() not in seen:
            seen.add(p["skill"].lower())
            proposals.append(p)
    known = {(s["skill"].lower(), s.get("employer")) for s in signoffs if s.get("kind") == "detail"}
    details = [check_detail(d, bank or {}, companies, deny) for _, found in replies for d in found if isinstance(d, dict)]
    return proposals + [d for d in details if d and (d["skill"].lower(), d["employer"]) not in known][:MAX_DETAILS]


def unbacked_as_asks(skills: list, evidence: str, proposals: list, deny: list) -> list:
    known = {n.lower() for p in proposals for n in (p["skill"], p["term"])}
    return [
        {
            "term": s, "skill": s, "kind": "soft" if is_soft_skill(s) else "hard", "tier": "nice", "match": "ask", "ids": [],
            "because": "It suits this job, but nothing in your material says it. Is it yours?", "employer": "general", "line": "",
        }
        for s in skills
        if s.lower() not in known and not skill_supported(re.sub(r"\s*\([^)]*\)", "", s), evidence)
        and not is_checkable(s) and not any(p.search(s) for p in deny)
    ]


def apply_shown(requirements: list, proposals: list) -> None:
    """Requirements the material already proves under another name become covered, in place."""
    shown = {p["term"]: p for p in proposals if p["match"] == "shown"}
    for r in requirements:
        p = shown.get(r["term"])
        if p and r["status"] != "covered":
            r.update(status="covered", ids=p["ids"], skill=p["skill"])


def asks(proposals: list, signoffs: list, on_resume: list | tuple = ()) -> list:
    """What to put to the candidate, everyday skills first, then by how much the posting wants it.
    A skill already on the resume is only worth asking about when there is wording to add."""
    listed = {s.lower() for s in on_resume}
    proposals = [p for p in proposals if p.get("line") or p["match"] == "detail" or p["skill"].lower() not in listed]
    done = declined_names(signoffs) | {s["skill"].lower() for s in approved(signoffs)}
    grey = [p for p in proposals if p["match"] in _ORDER and (p["match"] == "detail" or p["skill"].lower() not in done)]
    return sorted(grey, key=lambda p: (_ORDER[p["match"]], _TIERS.get(p["tier"], 9)))[:MAX_ASKS]

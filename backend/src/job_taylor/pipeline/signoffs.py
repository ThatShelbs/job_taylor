"""What the candidate signed off on: grey-area skills and wording the app proposed and they said yes
or no to. A yes is their own word, so it counts as source material in every later run; a no keeps the
skill off and is never asked again. The file is `signoffs.json`, next to the profile."""

import json
import re
from pathlib import Path

from .runtime import warn

SIGNED_OFF = "signed off"
FIRST_ID = 9001  # far above any hand-kept fact, and still a valid citation


def load_signoffs(path: Path | None) -> list:
    if not path or not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = data.get("items") if isinstance(data, dict) else None
    return [s for s in items or [] if isinstance(s, dict) and s.get("skill") and s.get("status") in ("yes", "no")]


def approved(signoffs: list) -> list:
    return [s for s in signoffs if s["status"] == "yes"]


def _names(s: dict) -> list:
    return list(dict.fromkeys(n for n in (s["skill"], s.get("term")) if n))


def declined_names(signoffs: list) -> set:
    """Lowercased names they said no to, unless they also said yes to the same one elsewhere."""
    yes = {n.lower() for s in approved(signoffs) for n in _names(s)}
    return {n.lower() for s in signoffs if s["status"] == "no" for n in _names(s)} - yes


def signoff_text(signoffs: list) -> str:
    """Everything they said yes to, one per line, as they saw it: the posting's own term for it isn't
    in here, because nobody showed them that."""
    return "\n".join(s["line"] if s.get("kind") == "detail" else "; ".join(x for x in (s["skill"], s.get("line")) if x) for s in approved(signoffs))


def apply_signed(requirements: list, signoffs: list) -> None:
    """Requirements they already answered with a yes are covered, in place."""
    said = {str(s.get("term") or s["skill"]).lower(): s["skill"] for s in approved(signoffs) if s.get("kind") != "detail"}
    for r in requirements:
        if r["status"] != "covered" and r["term"].lower() in said:
            r.update(status="covered", skill=said[r["term"].lower()])


def _numbered(signoffs: list) -> list:
    return [(f"F{s.get('n') or FIRST_ID + i}", s) for i, s in enumerate(approved(signoffs))]


def _employer(s: dict) -> str:
    """The job they tied it to, or "" for none."""
    return "" if s.get("employer") in (None, "", "general") else s["employer"]


def merge_into_bank(bank: dict | None, signoffs: list, companies: list) -> dict | None:
    """The fact bank plus each signed-off line as a citable fact. A skill with neither a line nor an
    employer is not one: nobody said at which job it was used. Without a bank nothing is added, since a
    bank holding only these would be taken for the whole career."""
    if not bank:
        return bank
    merged = dict(bank)
    for fid, s in _numbered(signoffs):
        at = _employer(s)
        if fid in merged or not (s.get("line") or at):
            continue
        if at and at not in companies:
            continue  # an employer renamed since: warn_unplaced() says so
        merged[fid] = {
            "id": fid, "employer": at or "general", "kind": SIGNED_OFF, "metrics": [],
            "tags": [] if s.get("kind") == "detail" else [s["skill"]], "text": s.get("line") or f"Used {s['skill']} in this job.",
        }
    return merged


def own_facts(bank: dict | None) -> list:
    """The bank's facts without the signed-off ones."""
    return [f["text"] for f in (bank or {}).values() if f.get("kind") != SIGNED_OFF]


_LISTED = r"[A-Z][\w+#.]*"


def _lift_out(name: str, bullet: str) -> str | None:
    """The bullet without `name`, when it plainly sits in a list of names. None when it doesn't."""
    n = rf"(?i:{re.escape(name)})(?!\w)"
    for pattern, kept in (
        (rf"\b({_LISTED}),? (?:and|or|&) {n}", r"\1"),
        (rf"\b({_LISTED}), {n}(?=,)", r"\1"),
        (rf"(?<!\w){n} (?:and|or|&) (?={_LISTED})", ""),
        (rf"(?<!\w){n}, (?={_LISTED}(?:,| and | or | & ))", ""),
    ):
        shorter, found = re.subn(pattern, kept, bullet, count=1)
        if found:
            return shorter
    return None


def _claims(name: str, bullet: str) -> bool:
    """The bullet names it as a skill. A single everyday word in lower case ("reporting") is just a word."""
    exact = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", bullet)
    return exact is not None or (" " in name and _has(name, bullet))


def keep_out_of_bullets(bullets_by_role: dict, signoffs: list, own_material: str) -> dict:
    """A signed-off skill is only told at the job they tied it to, and one tied to none stays in the
    skills list. "Tableau and Looker dashboards" becomes "Tableau dashboards"; when the name can't be
    lifted out cleanly the bullet is left alone and flagged. `own_material` leaves the sign-offs out."""
    places: dict = {}
    for s in approved(signoffs):
        if s.get("kind") == "detail" or (s.get("line") and not _employer(s)):
            continue
        for name in {n.lower(): n for n in reversed(_names(s))}.values():  # the skill's own spelling wins
            if not _has(name, own_material):
                places.setdefault(name, set()).add(_employer(s))
    out = {}
    for role, bullets in bullets_by_role.items():
        out[role] = []
        for bullet in bullets:
            for name, jobs in places.items():
                if not _claims(name, bullet) or any(at and (role == at or role.startswith(f"{at} (")) for at in jobs):
                    continue
                shorter = _lift_out(name, bullet)
                if shorter is None:
                    warn(f"check that {name} is true for {role}. You said yes to it, but not at that job: {bullet[:80]}...")
                bullet = shorter or bullet
            out[role].append(bullet)
    return out


def _has(name: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I) is not None


def warn_unplaced(signoffs: list, companies: list) -> None:
    for s in approved(signoffs):
        if (at := _employer(s)) and at not in companies:
            warn(f"your sign-off on {s['skill']} names {at}, which isn't an employer on your resume, so no bullet uses it.")


def warn_declined(texts: list, signoffs: list) -> None:
    """Anything they asked to keep off that still turned up in the text."""
    for name in sorted(declined_names(signoffs)):
        if hit := next((t for t in texts if t and _has(name, t)), None):
            warn(f"you asked to keep {name} off your resume, and it is in this line: {hit[:80]}...")


def signoff_block(signoffs: list, bank: dict | None, wanted: list | None) -> str:
    """What the drafting call is told. `wanted` holds the lowercased requirement terms of this
    posting, so a yes given for another job is only used where this one asks for it. None when it couldn't be read."""
    lines, details = [], []
    for number, s in _numbered(signoffs):
        if wanted is not None and s.get("kind") != "detail" and not any(n.lower() in wanted for n in _names(s)):
            continue
        fid = number if number in (bank or {}) else ""
        where = f" at {s['employer']}" if s.get("employer") not in (None, "", "general") else ""
        if s.get("kind") == "detail":
            details.append(f"- {s.get('employer')}: {s['line']}" + (f" [{fid}]" if fid else ""))
            continue
        lines.append(f"- {s['skill']}" + where + (f": {s['line']}" if s.get("line") else "") + (f" [{fid}]" if fid else ""))
    out = []
    if lines:
        out.append(
            "SIGNED OFF BY THE CANDIDATE for this kind of role. They confirmed these and can speak to them, so they "
            "are source material. Every one belongs on this resume: a tool, method or field in the skills list, and any wording "
            "given here worked into a bullet under that employer. One without an employer never goes in an "
            "employer's bullet:\n" + "\n".join(lines)
        )
    if details:
        out.append(
            "DETAILS THE CANDIDATE JUST GAVE, with the scale and results recruiters look for. Work each one that matters to "
            "this posting into the bullet about that work and cite its id. Never list one as a skill, except a product it names:\n" + "\n".join(details)
        )
    no = sorted(declined_names(signoffs))
    if no:
        out.append("The candidate asked to keep these off their resume: " + ", ".join(no))
    return "\n\n".join(out)

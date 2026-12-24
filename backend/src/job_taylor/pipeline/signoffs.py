"""What the candidate signed off on: grey-area skills and wording the app proposed and they said yes
or no to. A yes is their own word, so it counts as source material in every later run; a no keeps the
skill off and is never asked again. The file is `signoffs.json`, next to the profile."""

import json
import re
from pathlib import Path

from .runtime import warn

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
    """Everything they said yes to, one per line, to check skills, numbers and requirements against."""
    return "\n".join("; ".join([*_names(s), s.get("line") or ""]).rstrip("; ") for s in approved(signoffs))


def merge_into_bank(bank: dict | None, signoffs: list, companies: list) -> dict | None:
    """The fact bank plus each signed-off line as a citable fact. A skill signed off with neither a
    line nor an employer is not one: nobody said at which job it was used. Without a bank nothing is added, since a bank
    holding only these would be taken for the whole career."""
    if not bank:
        return bank
    merged = dict(bank)
    for i, s in enumerate(approved(signoffs)):
        fid = f"F{s.get('n') or FIRST_ID + i}"
        if fid in merged or not _placed(s):
            continue
        employer = s.get("employer") if s.get("employer") in companies else "general"
        merged[fid] = {
            "id": fid, "employer": employer, "kind": "signed off", "metrics": [], "tags": _names(s),
            "text": s.get("line") or f"Used {s['skill']} in this job.",
        }
    return merged


def _placed(s: dict) -> bool:
    """They said where: wording, or at least the employer."""
    return bool(s.get("line")) or s.get("employer") not in (None, "", "general")


def keep_out_of_bullets(bullets_by_role: dict, signoffs: list, own_material: str) -> dict:
    """A skill confirmed without saying where belongs in the skills list, not in one job's history.
    "Tableau and Looker dashboards" becomes "Tableau dashboards"; when the name can't be lifted out
    cleanly, the bullet is flagged."""
    placed = "\n".join([own_material, *(s["line"] for s in approved(signoffs) if s.get("line"))])
    names = [(n, s.get("employer") or "") for s in approved(signoffs) if not s.get("line") for n in _names(s)]
    names = [(n, at) for n, at in names if not _has(n, placed)]
    out = {}
    for role, bullets in bullets_by_role.items():
        out[role] = []
        for bullet in bullets:
            for name in (n for n, at in names if _has(n, bullet) and not (_placed({"employer": at}) and role.startswith(at))):
                n = re.escape(name)
                bullet = re.sub(rf",? (?:and|or|&) {n}(?!\w)|, {n}(?!\w)|(?<!\w){n}(?:,| and| or| &) ", "", bullet, count=1, flags=re.I)
                if _has(name, bullet):
                    warn(f"a bullet under {role} says you used {name} there, which you never confirmed: {bullet[:80]}...")
            out[role].append(bullet)
    return out


def _has(name: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I) is not None


def signoff_block(signoffs: list, bank: dict | None, wanted: list) -> str:
    """What the drafting call is told. `wanted` holds the lowercased requirement terms of this
    posting, so a yes given for another job is only used where this one asks for it."""
    ids = {tuple(f["tags"]): fid for fid, f in (bank or {}).items() if f.get("kind") == "signed off"}
    lines, details = [], []
    for s in approved(signoffs):
        if s.get("kind") != "detail" and not any(n.lower() in wanted for n in _names(s)):
            continue
        fid = ids.get(tuple(_names(s)))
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
            "this posting into the bullet about that work and cite its id. Never list one as a skill:\n" + "\n".join(details)
        )
    no = sorted(declined_names(signoffs))
    if no:
        out.append("The candidate asked to keep these off their resume: " + ", ".join(no))
    return "\n\n".join(out)

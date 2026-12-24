"""The candidate's yes and no to grey-area skills (signoffs.json, beside the profile). The pipeline
reads the same file through pipeline/signoffs.py."""

import json
from pathlib import Path

from pydantic import BaseModel

from job_taylor.pipeline.signoffs import FIRST_ID, load_signoffs

from .fs import atomic_write_text


class SignOff(BaseModel):
    term: str = ""
    skill: str
    kind: str = "hard"  # hard | soft | detail
    status: str  # yes | no
    line: str = ""
    employer: str = "general"
    n: int = 0  # its fact number, never reused, so an older resume keeps citing the right line
    decided: str = ""


def read_signoffs(path: Path) -> list[SignOff]:
    return [SignOff(**{k: v for k, v in s.items() if k in SignOff.model_fields}) for s in load_signoffs(path)]


def _next_number(path: Path) -> int:
    try:
        return int(json.loads(path.read_text(encoding="utf-8")).get("next", FIRST_ID))
    except (OSError, ValueError, AttributeError):
        return FIRST_ID


def _write(path: Path, items: list[SignOff], next_number: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"next": next_number, "items": [i.model_dump() for i in items]}
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2))


def _key(s: SignOff) -> tuple:
    """A skill is decided once. A detail belongs to its job: "Team size" is a different number at each."""
    return s.skill.lower(), s.employer if s.kind == "detail" else ""


def save_decisions(path: Path, decisions: list[SignOff]) -> list[SignOff]:
    """Add these decisions. A newer answer about the same skill replaces the older one; a changed line
    gets a new number, because an earlier resume may cite the old wording."""
    items, number = {_key(i): i for i in read_signoffs(path)}, _next_number(path)
    for d in decisions:
        old = items.get(_key(d))
        if old and (old.status, old.line, old.employer) == (d.status, d.line, d.employer):
            continue
        items[_key(d)] = d.model_copy(update={"n": number})
        number += 1
    _write(path, list(items.values()), number)
    return list(items.values())


def forget(path: Path, n: int) -> bool:
    items = read_signoffs(path)
    kept = [i for i in items if i.n != n]
    if len(kept) == len(items):
        return False
    _write(path, kept, _next_number(path))
    return True

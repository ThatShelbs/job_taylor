"""Grey-area skills the candidate signed off on, or said no to. Saved once, used by every later resume."""

import re

from fastapi import APIRouter, HTTPException

from job_taylor.pipeline.factbank import snap_employer
from job_taylor.pipeline.guards import load_deny_patterns, remove_em_dashes
from job_taylor.pipeline.skill_evidence import is_checkable

from ..context import Ctx
from ..schemas import SignOffsBody
from ..storage import signoffs as store
from ..storage.projects import now

router = APIRouter(prefix="/api/signoffs", tags=["signoffs"])


def _clean(text: str, limit: int) -> str:
    return remove_em_dashes(re.sub(r"\s+", " ", text or "").strip())[:limit]


@router.get("")
def list_signoffs(ctx: Ctx):
    return {"items": store.read_signoffs(ctx.paths.signoffs_path)}


@router.post("")
def save_signoffs(ctx: Ctx, body: SignOffsBody):
    companies = ctx.companies()
    deny = load_deny_patterns(ctx.paths.deny_path)
    decisions = []
    for d in body.items:
        skill, line = _clean(d.skill, 60), _clean(d.line, 400)
        if not skill or d.status not in ("yes", "no"):
            continue
        if d.status == "yes" and (hit := next((p for p in deny for t in (skill, line) if t and p.search(t)), None)):
            raise HTTPException(422, f"“{skill}” matches your never-claim list ({hit.pattern}). Change the wording, or edit that list under Evidence.")
        if d.status == "yes" and d.kind != "detail" and is_checkable(skill):
            raise HTTPException(422, f"Employers check things like “{skill}”, so it can't be signed off here. If you have it, add it to your profile.")
        if d.kind == "detail" and d.status == "yes":
            if not line:
                continue  # an empty answer is no answer
            line = line if line.startswith(f"{skill}: ") else f"{skill}: {line}"
        employer = snap_employer(d.employer, companies) or "general"
        decisions.append(store.SignOff(
            term=_clean(d.term, 80) or skill, skill=skill, kind=d.kind if d.kind in ("soft", "detail") else "hard", status=d.status,
            line=line if d.status == "yes" else "", employer=employer if d.status == "yes" and employer != "unassigned" else "general",
            decided=now(),
        ))
    items = store.save_decisions(ctx.paths.signoffs_path, decisions)
    ctx.invalidate_sources()
    return {"items": items}


@router.delete("/{n}")
def forget_signoff(ctx: Ctx, n: int):
    if not store.forget(ctx.paths.signoffs_path, n):
        raise HTTPException(404, "That one is already gone.")
    ctx.invalidate_sources()
    return {"items": store.read_signoffs(ctx.paths.signoffs_path)}

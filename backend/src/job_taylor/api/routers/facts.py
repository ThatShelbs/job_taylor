"""Evidence: the fact bank and the never-claim list."""

import re
import uuid

from fastapi import APIRouter, HTTPException

from job_taylor.pipeline.coverage import contains_term
from job_taylor.pipeline.guards import NUMBER_RE
from job_taylor.pipeline.roles import shared_words
from job_taylor.pipeline.skill_evidence import skill_supported
from job_taylor.pipeline.sources import read_docx_text

from ..context import AppContext, Ctx
from ..schemas import DraftFactsBody, FactsBody, PhraseBody, TextBody
from ..services import pipeline_runner
from ..services.jobs import Job
from ..storage import facts as facts_mod
from ..storage import profile_store

router = APIRouter(prefix="/api", tags=["evidence"])


def facts_payload(ctx: AppContext) -> dict:
    items = facts_mod.read_facts(ctx.paths.fact_bank_path)
    comps = ctx.companies()
    return {
        "exists": ctx.paths.fact_bank_path.exists(),
        "facts": [f.model_dump() for f in items],
        "companies": comps,
        "kinds": facts_mod.FACT_KINDS,
        "employer_issues": facts_mod.employer_issues(items, comps),
    }


@router.get("/facts")
def get_facts(ctx: Ctx):
    return facts_payload(ctx)


@router.put("/facts")
def put_facts(ctx: Ctx, body: FactsBody):
    if ctx.paths.fact_bank_path.exists():
        profile_store.backup(ctx.paths.fact_bank_path, ctx.paths.archive_dir)
    facts_mod.write_facts(ctx.paths.fact_bank_path, body.facts)
    ctx.invalidate_sources()
    return facts_payload(ctx)


CLOSE_WORDING = 0.75  # share of a drafted fact's words that one line of the source must also use


def _digits(text: str) -> set[str]:
    return {re.sub(r"\D", "", n) for n in NUMBER_RE.findall(text)}


def supported_facts(drafted: list[facts_mod.Fact], source: str) -> list[facts_mod.Fact]:
    """The drafted facts the profile and resume really state. Nobody has to read a draft before it is
    used as evidence, so a fact with a number the source lacks, or that no single line of it says in
    close to the same words, is left out, and so is a tag that would vouch for a skill the source doesn't."""
    numbers, lines = _digits(source), [line for line in source.splitlines() if line.strip()]
    kept = []
    for fact in drafted:
        if not _digits(fact.text) <= numbers:
            continue
        close = max((shared_words(fact.text, f"{line} {fact.employer}") for line in lines), default=0)
        if close < CLOSE_WORDING and not contains_term(fact.text.lower(), source.lower()):  # "SQL" is too short to compare by words
            continue
        fact.tags = [t for t in fact.tags if skill_supported(t, source)]
        fact.metrics = [m for m in fact.metrics if _digits(m) <= numbers]
        kept.append(fact)
    return kept


def start_draft(ctx: AppContext, *, replace: bool = False, quiet: bool = False) -> Job:
    """Draft the fact bank in its own lane, so it never holds up a resume. Claude writes to a scratch file and
    only a checked draft is installed. Unless asked to replace the bank, anything saved
    there in the meantime (by hand, or from interview answers) stays and the draft is added after it."""
    pp, rp = ctx.require_inputs()
    bank, s = ctx.paths.fact_bank_path, ctx.settings()
    out = ctx.paths.scratch_dir / f"fact_bank_{uuid.uuid4().hex[:8]}.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)

    def install(_job: Job) -> None:
        try:
            source = "\n".join(read_docx_text(p) for p in ctx.require_inputs())
        except SystemExit as exc:
            raise ValueError(str(exc)) from None
        facts = supported_facts(facts_mod.read_facts(out), source)
        if not facts:
            raise ValueError("nothing in the draft matched your resume and profile closely enough")
        if bank.exists():
            if not replace:
                mine = facts_mod.read_facts(bank)
                known = {f.text.lower() for f in mine}
                facts = [*mine, *(f.model_copy(update={"id": ""}) for f in facts if f.text.lower() not in known)]
            profile_store.backup(bank, ctx.paths.archive_dir)
        facts_mod.write_facts(bank, facts)
        ctx.invalidate_sources()

    return ctx.jobs.submit(
        "fact_bank", "Drafting your fact bank",
        [*ctx.paths.fact_bank_command, "--profile", str(pp), "--resume", str(rp), "--out", str(out)],
        timeout=s.timeout_seconds * 3 + 60,
        env=pipeline_runner.job_env(ctx, s),
        on_success=install,
        on_finish=lambda _job: out.unlink(missing_ok=True),
        lane="facts",
        quiet=quiet,
    )


@router.post("/facts/draft")
def draft_facts(ctx: Ctx, body: DraftFactsBody):
    job = ctx.jobs.running("fact_bank")
    if job:  # the one setup started, most likely: show it instead of refusing
        job.quiet = False
        return job.summary()
    ctx.require_inputs()
    if ctx.paths.fact_bank_path.exists() and not body.force:
        raise HTTPException(409, "You already have a fact bank. Confirm to replace it (a backup is kept).")
    try:
        return start_draft(ctx, replace=body.force).summary()
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/facts/first-draft")
def first_draft(ctx: Ctx):
    """Setup calls this once the resume and profile are confirmed. It never touches an existing bank,
    and if the draft fails nothing is said: resumes work without one, and Evidence can draft it later."""
    ready = ctx.profile_path() and ctx.resume_path()
    if not ready or ctx.paths.fact_bank_path.exists() or ctx.jobs.running("fact_bank"):
        return {"started": False}
    try:
        start_draft(ctx, quiet=True)
    except RuntimeError:
        return {"started": False}
    return {"started": True}


@router.get("/guardrails")
def get_guardrails(ctx: Ctx):
    text = facts_mod.read_deny_text(ctx.paths.deny_path)
    return {"text": text, "patterns": facts_mod.check_deny_text(text)}


@router.put("/guardrails")
def put_guardrails(ctx: Ctx, body: TextBody):
    facts_mod.write_deny_text(ctx.paths.deny_path, body.text)
    ctx.invalidate_sources()
    return get_guardrails(ctx)


@router.post("/guardrails/test")
def test_guardrails(body: PhraseBody):
    return {"matches": facts_mod.match_phrase(body.text, body.phrase), "patterns": facts_mod.check_deny_text(body.text)}

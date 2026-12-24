"""The Claude-backed half of a run: draft, structure, validate, and assemble the result."""

import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from job_taylor.config import DRAFT_EFFORT, EFFORT

from .cover_letter import draft_cover_letter, validate_cover_letter
from .coverage import keyword_coverage
from .extra_sections import career_years, collect_extra_sections, without_certifications, without_repeats
from .factbank import fact_evidence, split_citation, validate_citations
from .guards import (
    drop_unverified_skills,
    find_deny_violations,
    fix_years_of_experience,
    remove_em_dashes,
    strip_cross_employer_mentions,
    warn_analogy_phrasing,
    warn_unsupported_numbers,
)
from .guards_quality import (
    checked_headline,
    find_tell_bullets,
    limit_bullets_by_recency,
    normalize_text,
    warn_ai_tells,
    warn_bullet_quality,
    warn_unsupported_title,
)
from .posting_analysis import (
    analyze_posting,
    apply_acronym_pairs,
    audit_requirements,
    build_requirement_map,
    missing_skill_names,
    positioning_missing,
    priorities_block,
)
from .posting_match import apply_shown, asks, match_requirements, unbacked_as_asks
from .render.templates import BULLET_LIMITS, as_options, length_brief, resolve_bullet_length, resolve_style
from .result import RESULT_SCHEMA, report_deny_violations
from .roles import drop_other_role_work, employer_of, fact_roles, role_labels, unique_companies
from .runtime import stage, warn
from .signoffs import apply_signed, declined_names, keep_out_of_bullets, own_facts, signoff_block, warn_declined, warn_unplaced
from .skill_evidence import proven_by_quote, skill_supported
from .skill_lists import build_skill_groups, merge_and_sort_skills
from .tailoring import tailor_content
from .voice_pass import apply_voice_pass


def _tidy(text: str) -> str:
    """Plain-text cleanup applied to every generated line: no em dashes, no invisible or curly characters."""
    return remove_em_dashes(normalize_text(text))


def _draft_output_text(tailored: dict) -> str:
    bullets = (split_citation(b)[0] for bs in tailored["bullets_by_company"].values() for b in bs)
    return "\n".join([tailored["summary"], *bullets, *tailored["skills"]])


def _leading_bullets(tailored: dict) -> list:
    return [split_citation(bs[0])[0] for bs in tailored["bullets_by_company"].values() if bs]


def _read_extra_context(args: argparse.Namespace) -> str:
    """Interview answers (or any notes) the user supplied for this run, as a labeled block."""
    path = getattr(args, "extra_context", None)
    if not path or not path.exists():
        return ""
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return ""
    return (
        "CANDIDATE INTERVIEW NOTES (the candidate's own words, given for this application; true and "
        "usable as source material, but still never add a figure or tool they did not state):\n" + text
    )


def _own_words(args: argparse.Namespace) -> str:
    """Only what the candidate said in those notes. The questions name skills they may not have, and
    the posting insights list gaps, so neither is ever evidence."""
    path = getattr(args, "extra_context", None)
    if not path or not path.exists():
        return ""
    lines = path.read_text(encoding="utf-8").splitlines()
    return "\n".join(re.sub(r"^A:\s*", "", line) for line in lines if not line.startswith("Q:"))


def _read_posting_insights(args: argparse.Namespace) -> str:
    """Hints from the job search about this posting (fit angle, matched facts, gaps), already labeled."""
    path = getattr(args, "posting_insights", None)
    if not path or not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def generate(args: argparse.Namespace, ctx: dict) -> dict:
    """The Claude-backed half: draft, structure, and validate. Returns a result dict."""
    fact_bank = ctx["fact_bank"]
    parsed_resume = ctx["parsed_resume"]
    resume_text, job_text = ctx["resume_text"], ctx["job_text"]
    deny_patterns = ctx["deny_patterns"]

    analysis, requirements, extra = None, [], ""
    signoffs = ctx.get("signoffs") or []
    matcher, matching = ThreadPoolExecutor(1), None
    if not getattr(args, "no_analysis", False):
        stage("drafting")
        print("Reading the posting...")
        analysis = analyze_posting(job_text, args.model, args.effort)
        if analysis:
            requirements = build_requirement_map(analysis, ctx["source_text"], fact_bank, ctx["profile_skills"])
            apply_signed(requirements, signoffs)
            extra = priorities_block(analysis, requirements)
            # Runs beside the drafting call, so looking for close matches adds no wait.
            matching = matcher.submit(
                match_requirements, requirements, signoffs, f"PROFILE:\n{ctx['profile_text']}\n\nPRIOR RESUME:\n{resume_text}",
                fact_bank, ctx["source_text"], ctx["companies"], deny_patterns, args.model, args.effort,
            )
            states = [r["status"] for r in requirements]
            print(
                f"  {len(requirements)} requirements: {states.count('covered')} supported, "
                f"{states.count('positionable')} positionable, "
                f"{states.count('adjacent')} related, {states.count('gap')} gaps."
            )
    notes = ("\n\n").join(x for x in (_read_extra_context(args), _read_posting_insights(args)) if x)
    signed = signoff_block(signoffs, fact_bank, [r["term"].lower() for r in requirements] if requirements else None)
    notes = "\n\n".join(x for x in (signed, notes) if x)
    if notes:
        extra = f"{extra}\n\n{notes}" if extra else notes
    style = as_options(getattr(args, "style", None) or args.template)
    years = career_years(parsed_resume["jobs"], datetime.now().year)
    brief = length_brief(style, years)
    extra = f"{extra}\n\n{brief}" if extra else brief
    max_recent, max_old = BULLET_LIMITS[resolve_bullet_length(style, years)]

    def draft(extra_context: str) -> dict:
        return tailor_content(
            ctx["profile_text"],
            resume_text,
            job_text,
            parsed_resume["jobs"],
            deny_patterns,
            fact_bank,
            model=args.model,
            effort=DRAFT_EFFORT if args.effort == EFFORT else args.effort,
            extra_context=extra_context,
        )

    print(f"Tailoring content with {args.model} (effort={args.effort})...")
    tailored = draft(extra)
    proposals = matching.result() if matching else []
    matcher.shutdown(wait=False)
    apply_shown(requirements, proposals)
    if positioning_missing(analysis, requirements, tailored["summary"], _leading_bullets(tailored)):
        print("  First draft reads like an individual contributor for a senior role; redrafting once...")
        revision = (
            f"{extra}\n\nREVISION NOTE: this is a senior role and the draft shows no ownership, "
            "leadership, or stakeholder-influence positioning. Rework the summary and each role's first "
            "bullets to lead with that, using only cited facts and the duties of titles the candidate "
            "held. Add no named executive, headcount, dollar figure, or tool."
        )
        second = draft(revision)
        if not positioning_missing(analysis, requirements, second["summary"], _leading_bullets(second)):
            tailored = second

    stage("validating")
    summary = fix_years_of_experience(tailored["summary"], resume_text)
    summary = _tidy(summary)
    bullets_by_company = tailored["bullets_by_company"]
    jobs = parsed_resume["jobs"]
    employers = employer_of(jobs)
    citations = {}
    if fact_bank:
        bullets_by_company, cited = validate_citations(
            bullets_by_company, fact_bank, employers, fact_roles(fact_bank, jobs)
        )
        # Key by final (em-dash-cleaned) text: later steps only drop bullets,
        # so this stays correct where position-based lists would not.
        citations = {
            (c, _tidy(b)): ids
            for c, bs in bullets_by_company.items()
            for b, ids in zip(bs, cited[c])
        }
    else:
        bullets_by_company = {c: [split_citation(b)[0] for b in bs] for c, bs in bullets_by_company.items()}
    bullets_by_company = strip_cross_employer_mentions(bullets_by_company, employers)
    bullets_by_company = drop_other_role_work(bullets_by_company, jobs)
    bullets_by_company = {c: [_tidy(b) for b in bs] for c, bs in bullets_by_company.items()}
    material = "\n".join([ctx["profile_text"], resume_text, *own_facts(fact_bank)])
    trimmed = keep_out_of_bullets(bullets_by_company, signoffs, material)
    citations.update({
        (c, new): citations[(c, old)]
        for c, bs in bullets_by_company.items() for old, new in zip(bs, trimmed[c]) if (c, old) in citations
    })
    bullets_by_company = trimmed
    bullets_by_company = limit_bullets_by_recency(
        bullets_by_company, parsed_resume["jobs"], datetime.now().year, max_recent, max_old
    )
    if getattr(args, "voice_pass", False):
        samples = [b for job in parsed_resume["jobs"] for b in job["source_bullets"]]
        rewrites = apply_voice_pass(find_tell_bullets(bullets_by_company), samples, args.model, args.effort)
        if rewrites:
            bullets_by_company = {
                c: [rewrites.get((c, b), b) for b in bs] for c, bs in bullets_by_company.items()
            }
            citations = {(c, rewrites.get((c, b), b)): ids for (c, b), ids in citations.items()}
    warn_analogy_phrasing(bullets_by_company)
    warn_ai_tells(summary, bullets_by_company)
    warn_bullet_quality(summary, bullets_by_company)

    profile_skills = ctx["profile_skills"]
    forgotten = missing_skill_names(requirements, _draft_output_text(tailored))
    skills = [normalize_text(s) for s in merge_and_sort_skills(tailored["skills"] + forgotten, profile_skills, job_text)]
    facts_and_answers = "\n".join([fact_evidence(fact_bank), _own_words(args)])
    proven = [r["skill"] for r in requirements if r["status"] == "covered" and r.get("skill")]
    quoted = proven_by_quote(tailored.get("skill_proof") or {}, ctx["source_text"] + "\n" + facts_and_answers, [r["term"] for r in requirements if r.get("tool")])
    proven += quoted
    evidence = "\n".join([facts_and_answers, *proven])
    headline = checked_headline(
        _tidy(tailored.get("headline") or ""), [j["title"] for j in jobs], ctx["source_text"] + "\n" + facts_and_answers, proven, quoted,
        declined_names(signoffs),
    )
    # A skill the draft reached for and nothing backs is a question for the candidate, not a silent cut.
    proposals += unbacked_as_asks(skills, ctx["source_text"] + "\n" + evidence, proposals, deny_patterns)
    skills = drop_unverified_skills(skills, ctx["source_text"], evidence)
    no = declined_names(signoffs)
    skills = [s for s in skills if s.lower() not in no]
    if analysis:
        skills = apply_acronym_pairs(skills, analysis["acronym_pairs"], job_text)
        warn_unsupported_title(summary, analysis["target_title"], ctx["source_text"])
    warn_unplaced(signoffs, unique_companies(jobs))
    warn_declined([headline, summary, *(b for bs in bullets_by_company.values() for b in bs)], signoffs)
    own_evidence = ctx["source_text"] + "\n" + fact_evidence(fact_bank)

    source_text = ctx["source_text"] + "\n" + _own_words(args)
    warn_unsupported_numbers(summary, "the summary", source_text)
    for company, bullets in bullets_by_company.items():
        for bullet in bullets:
            warn_unsupported_numbers(bullet, f"a bullet under {company}", source_text)

    shown = {key for key, _, visible in resolve_style(style).sections if visible}
    extra_sections = collect_extra_sections(ctx["profile_path"], ctx["resume_path"])
    hidden = [s for s in extra_sections if s["key"] not in shown]
    extra_sections, bullets_by_company = without_repeats(
        [s for s in extra_sections if s["key"] in shown], bullets_by_company, unique_companies(jobs)
    )
    skills = without_certifications(skills, extra_sections)
    skill_groups = build_skill_groups(skills, tailored["draft"])
    extra_sections += hidden  # kept with the result, so the Design tab can still show them
    violations = find_deny_violations("\n".join(x for x in (headline, summary) if x), bullets_by_company, skills, deny_patterns, extra_sections)
    if violations:
        report_deny_violations(violations, ctx["deny_name"])

    experience = []
    for label, job in zip(role_labels(jobs), jobs):
        bullets = bullets_by_company.get(label)
        if not bullets:
            warn(
                f"no tailored bullets survived for {label}; using the prior "
                "resume's bullets for it unchanged."
            )
            bullets = job["source_bullets"]
            bullets_by_company[label] = bullets
        experience.append(
            {
                "company": job["company"],
                "location": job["location"],
                "dates": job["dates"],
                "title": job["title"],
                "bullets": [
                    {"text": b, "ids": citations.get((label, b), [])} for b in bullets
                ],
            }
        )

    output_text = "\n".join([headline, summary, *(b for bs in bullets_by_company.values() for b in bs), *skills])
    # A license is on the page in its own section, so the posting's ask for it is met there.
    output_text += "\n" + "\n".join(i for s in extra_sections if s["key"] == "certifications" and s["key"] in shown for i in s["items"])
    covered, missing = keyword_coverage(job_text, output_text, profile_skills, fact_bank)
    requirement_audit = audit_requirements(requirements, output_text, experience)
    print(
        f"Keyword coverage: {len(covered)}/{len(covered) + len(missing)} posting terms you "
        "have appear in the resume."
    )
    if missing:
        print(f"  Not used: {', '.join(missing)}")

    cover_letter = None
    if args.cover_letter:
        stage("cover_letter")
        print("Drafting cover letter...")
        cover_letter = validate_cover_letter(
            draft_cover_letter(
                summary, bullets_by_company, job_text, fact_bank, deny_patterns, args.model, args.effort
            ),
            fact_bank,
            source_text,
        )
        if not cover_letter:
            sys.exit("Every cover letter paragraph failed validation. Nothing was archived; re-run.")
        cl_violations = find_deny_violations(
            "\n".join(text for text, _ in cover_letter), {}, [], deny_patterns
        )
        if cl_violations:
            report_deny_violations([("cover letter", p, t) for _, p, t in cl_violations], ctx["deny_name"])

    return {
        "schema": RESULT_SCHEMA,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model": args.model,
        "effort": args.effort,
        "template": style.template,
        "style": style.to_dict(),
        "inputs": ctx["inputs"],
        "contact": ctx["contact"],
        "headline": headline,
        "summary": summary,
        "education": parsed_resume["education"],
        "experience": experience,
        "skills": skills,
        "skill_groups": skill_groups,
        "extra_sections": extra_sections,
        "requirements": requirement_audit,
        "signoffs": asks(proposals, signoffs, skills),
        # The ones a later check can't work out from the material alone.
        "proven_skills": [s for s in skills if not skill_supported(s, own_evidence)],
        "cover_letter": [{"text": t, "ids": ids} for t, ids in cover_letter] if cover_letter else None,
        "coverage": {"covered": covered, "missing": missing},
        "page_count": None,
        "draft": tailored["draft"],
    }

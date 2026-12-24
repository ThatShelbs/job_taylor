"""The drafting call, producing only the parts that need judgment: the summary, per-employer
bullets, skills. The draft is read directly (draft_reader.py); a narrow JSON-transcription
call is the fallback for one that strays from the layout."""

import json
import re
import sys

from job_taylor.claude_cli import find_claude_cli, invoke_claude, strip_code_fence

from .draft_reader import read_draft, role_key, split_proof
from .factbank import format_fact_bank
from .guards import drop_self_talk
from .prompts import CITATION_CONTRACT, FORMAT_SYSTEM_PROMPT, PIPELINE_OUTPUT_CONTRACT, load_tailoring_rules
from .roles import fact_roles, role_labels
from .runtime import stage
from .skill_lists import extract_skills_from_draft


def _flatten_skills(value) -> list:
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, dict):
        flat = []
        for group in value.values():
            flat.extend(_flatten_skills(group))
        return flat
    return []


def _try_parse_format_json(raw: str, companies: list) -> dict | None:
    match = re.search(r"<RESUME_JSON>(.*?)</RESUME_JSON>", raw, re.DOTALL)
    text = strip_code_fence(match.group(1) if match else raw)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None

    summary = ""
    for key in ("summary", "professional_summary", "resume_summary"):
        if parsed.get(key):
            summary = parsed[key]
            break

    raw_bullets = parsed.get("bullets_by_company") or {}
    # Match on letters and digits only, since the model copies names back loosely.
    normalized = {role_key(k): v for k, v in raw_bullets.items()}
    bullets_by_company = {}
    for company in companies:
        bullets_by_company[company] = list(normalized.get(role_key(company)) or [])

    skills = []
    for key in ("skills", "core_skills", "skill_list"):
        if parsed.get(key):
            skills = _flatten_skills(parsed[key])
            break

    return {"summary": summary, "bullets_by_company": bullets_by_company, "skills": skills}


def _transcribe_with_claude(claude_bin: str, draft: str, companies: list, model: str | None) -> dict:
    """The fallback for a draft that strayed from the layout: one narrow call that copies it into JSON."""
    print("  The draft needs a second pass to structure it...")
    raw = ""
    for attempt in range(3):
        raw = invoke_claude(claude_bin, FORMAT_SYSTEM_PROMPT, draft, model, "low")  # copying, not judgment
        parsed = _try_parse_format_json(raw, companies)
        if parsed and parsed["summary"] and any(parsed["bullets_by_company"].values()):
            return parsed
        print(f"  Attempt {attempt + 1} did not return usable structured data, retrying...")
    sys.exit(f"Could not get usable structured data after 3 attempts. Last raw response:\n{raw}")


def tailor_content(
    profile_text: str,
    resume_text: str,
    job_text: str,
    jobs: list,
    deny_patterns: list,
    fact_bank: dict | None = None,
    model: str | None = None,
    effort: str | None = None,
    extra_context: str = "",
) -> dict:
    claude_bin = find_claude_cli()
    companies = role_labels(jobs)
    company_block = "\n".join(companies)
    contract = PIPELINE_OUTPUT_CONTRACT.replace("{company_block}", company_block)
    if fact_bank:
        contract += CITATION_CONTRACT
    draft_system_prompt = load_tailoring_rules() + contract

    user_message = f"""PROFILE (source of truth for accomplishments, skills, and details):
{profile_text}

PRIOR RESUME (source of truth for which bullets belong to which employer):
{resume_text}

JOB POSTING (tailor emphasis, ordering, and phrasing to this):
{job_text}"""
    if fact_bank:
        user_message += f"""

FACT BANK (authoritative, employer-tagged facts; build every bullet from these and cite their ids):
{format_fact_bank(fact_bank, fact_roles(fact_bank, jobs))}"""
    if extra_context:
        user_message += f"\n\n{extra_context}"
    if deny_patterns:
        prohibited = "\n".join(f"- {p.pattern}" for p in deny_patterns)
        user_message += f"""

PROHIBITED CLAIMS (tier T4; case-insensitive regular expressions, and any match rejects the resume):
{prohibited}"""

    stage("drafting")
    print("  Drafting tailored content...")
    draft = invoke_claude(claude_bin, draft_system_prompt, user_message, model, effort)

    draft, proof = split_proof(draft)
    stage("structuring")
    parsed = read_draft(draft, companies)
    if parsed:
        parsed["skills"] = []
    else:
        parsed = _transcribe_with_claude(claude_bin, draft, companies, model)

    # The draft's own skills section is the reliable source; the transcription call
    # sometimes drops whole categories, so its list is only used when the draft has none.
    draft_skills = extract_skills_from_draft(draft)
    if draft_skills:
        parsed["skills"] = draft_skills

    parsed["summary"] = drop_self_talk(parsed["summary"])
    parsed["headline"] = drop_self_talk(parsed.get("headline") or "")
    parsed["bullets_by_company"] = {c: [drop_self_talk(b) for b in bs] for c, bs in parsed["bullets_by_company"].items()}
    parsed["draft"], parsed["skill_proof"] = draft, proof
    return parsed

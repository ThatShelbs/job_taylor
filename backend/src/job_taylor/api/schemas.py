"""Request bodies for the HTTP API."""

from pydantic import BaseModel

from .storage import facts as facts_mod
from .storage import resume_ingest


class NewProject(BaseModel):
    job_text: str
    company: str = ""
    role: str = ""
    name: str = ""
    url: str = ""
    template: str | None = None
    style: dict | None = None
    cover_letter: bool | None = None
    generate: bool = False


class ProjectPatch(BaseModel):
    name: str | None = None
    company: str | None = None
    role: str | None = None
    url: str | None = None
    status: str | None = None
    notes: str | None = None
    applied_on: str | None = None
    outcome_stage: int | None = None
    template: str | None = None
    style: dict | None = None
    cover_letter: bool | None = None


class TextBody(BaseModel):
    text: str


class RenderBody(BaseModel):
    template: str | None = None
    style: dict | None = None


class ResumeConfirm(BaseModel):
    structure: resume_ingest.ResumeStructure
    upload_id: str | None = None


class FactsBody(BaseModel):
    facts: list[facts_mod.Fact]


class DraftFactsBody(BaseModel):
    force: bool = False


class InterviewAnswer(BaseModel):
    question: str
    text: str = ""
    employer: str = "general"


class InterviewAnswers(BaseModel):
    answers: list[InterviewAnswer] = []


class SignOffDecision(BaseModel):
    skill: str
    term: str = ""  # the posting's own words for it
    kind: str = "hard"  # hard | soft | detail (a number or result, given as the line)
    status: str  # yes | no
    line: str = ""  # the resume wording they agreed to, if any
    employer: str = "general"


class SignOffsBody(BaseModel):
    items: list[SignOffDecision]


class PhraseBody(BaseModel):
    text: str
    phrase: str


class ApiKeyBody(BaseModel):
    key: str


class OpenFolderBody(BaseModel):
    target: str = "data"


# -- job search ---------------------------------------------------------------------------------

class SearchBody(BaseModel):
    count: int = 5
    depth: str | None = None
    sources: list[str] | None = None
    recency_days: int | None = None


class SuggestBody(BaseModel):
    count: int = 30
    clusters: list[str] | None = None


class TargetIn(BaseModel):
    name: str
    careers_url: str = ""
    cluster: str = ""
    rationale: str = ""


class TargetsImportBody(BaseModel):
    text: str = ""
    items: list[TargetIn] | None = None


class TargetPatch(BaseModel):
    name: str | None = None
    careers_url: str | None = None
    notes: str | None = None


class AcceptSuggestionsBody(BaseModel):
    names: list[str]


class DiscoverBody(BaseModel):
    force: bool = False


class PostingPatch(BaseModel):
    stage: str | None = None
    dismiss_reason: str | None = None
    notes: str | None = None


class LinkBody(BaseModel):
    url: str


class TailorBody(BaseModel):
    generate: bool = True
    template: str | None = None
    style: dict | None = None
    cover_letter: bool | None = None
    skip_verify: bool = False

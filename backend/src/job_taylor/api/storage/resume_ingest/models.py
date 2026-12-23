"""The resume structure shared by every ingestion step."""

from pydantic import BaseModel


class Education(BaseModel):
    institution: str = ""
    location: str = ""
    dates: str = ""
    degree: str = ""


class Job(BaseModel):
    company: str = ""
    location: str = ""
    dates: str = ""
    title: str = ""
    bullets: list[str] = []


class OtherSection(BaseModel):
    title: str
    lines: list[str] = []


class Flag(BaseModel):
    path: str  # e.g. "jobs.0.bullets.2"
    message: str


class ResumeStructure(BaseModel):
    summary: str = ""
    education: list[Education] = []
    jobs: list[Job] = []
    other_sections: list[OtherSection] = []
    flags: list[Flag] = []
    source: str = ""  # "docx" | "heuristic" | "ai" | "current"
    source_file: str = ""
    raw_text: str = ""
    contact_lines: list[str] = []
    unread: list[str] = []  # experience lines the parser could not place under any job

    def incomplete(self) -> bool:
        """The deterministic reading missed something, so a second look by Claude is worth it."""
        return not self.jobs or bool(self.unread) or any(not j.company or not j.title for j in self.jobs)


class IngestError(ValueError):
    pass

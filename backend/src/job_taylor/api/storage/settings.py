"""App preferences (model, effort, timeout, default template), kept in
app_settings.json. These become pipeline flags per run; .env still
works for the CLI."""

import json
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from job_taylor.config import EFFORT, MODEL
from job_taylor.pipeline.render.templates import DEFAULT_TEMPLATE, TEMPLATES, StyleOptions, validate_style

from .fs import atomic_write_text

MODEL_CHOICES = ["sonnet", "opus", "haiku"]
EFFORT_CHOICES = ["low", "medium", "high"]


class Settings(BaseModel):
    model: str = Field(default_factory=lambda: MODEL)
    effort: str = Field(default_factory=lambda: EFFORT)
    timeout_seconds: int = Field(default=900, ge=60, le=3600)
    default_template: str = DEFAULT_TEMPLATE
    # Design options new projects start from (ink, font, sections, length...); the
    # template itself is default_template.
    default_style: dict = {}
    cover_letter_default: bool = False
    interview_default: bool = False

    @field_validator("model")
    @classmethod
    def _model(cls, v: str) -> str:
        v = v.strip()
        if not v or any(c.isspace() for c in v):
            raise ValueError("model must be a single word such as 'sonnet'")
        return v

    @field_validator("effort")
    @classmethod
    def _effort(cls, v: str) -> str:
        if v not in EFFORT_CHOICES:
            raise ValueError(f"effort must be one of {', '.join(EFFORT_CHOICES)}")
        return v

    @field_validator("default_template")
    @classmethod
    def _template(cls, v: str) -> str:
        if v not in TEMPLATES:
            raise ValueError(f"unknown template '{v}'")
        return v

    @field_validator("default_style")
    @classmethod
    def _style(cls, v: dict) -> dict:
        return validate_style(v).to_dict() if v else {}

    def style_for_new(self, template: str | None = None, style: dict | None = None) -> dict:
        """The options a new project starts with: an explicit style, else the saved
        default, with `template` (or the default template) on top."""
        base = style if style is not None else self.default_style
        return StyleOptions.from_dict({**base, "template": template or (style or {}).get("template")
                                       or self.default_template}).to_dict()


def load_settings(path: Path) -> Settings:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    try:
        return Settings(**data)
    except ValueError:
        # A hand-edited design default must not wipe every other preference.
        try:
            return Settings(**{k: v for k, v in data.items() if k != "default_style"})
        except ValueError:
            return Settings()


def save_settings(path: Path, settings: Settings) -> None:
    atomic_write_text(path, settings.model_dump_json(indent=2))

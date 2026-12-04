"""Resume templates and the style options layered on top of them.

Every template and every option stays inside the ATS-safe envelope from
docs/resume-best-practices.md: one column, no tables or text boxes, nothing in
the header/footer layer, standard fonts, standard section headings. Heading
rules and bands are paragraph borders and shading, which parsers ignore.

This module is the single source of truth for the look: the .docx builder reads
the resolved spec, and the API sends the same resolved spec to the web app's
live preview (`spec_to_dict`), so the two cannot drift.
"""

import re
from dataclasses import asdict, dataclass, field, replace

# --- Building blocks -------------------------------------------------------------

# Print-safe inks: each reaches at least 7:1 contrast on white, so headings stay
# readable printed in grayscale or photocopied.
INKS = {
    "navy": ("Navy", "1F2A44"),
    "teal": ("Teal", "0F5E63"),
    "cobalt": ("Cobalt", "1F4E8C"),
    "slate": ("Slate", "2F4858"),
    "forest": ("Forest", "1F4D3A"),
    "burgundy": ("Burgundy", "7A1F2B"),
    "plum": ("Plum", "4B2A5C"),
    "charcoal": ("Charcoal", "333333"),
    "black": ("Black", "000000"),
}

# Standard fonts that ship with Word on Windows and macOS, with the stack the
# web preview uses (metric-compatible fallbacks first).
FONTS = {
    "Calibri": "Calibri, Carlito, 'Segoe UI', sans-serif",
    "Arial": "Arial, Helvetica, 'Liberation Sans', sans-serif",
    "Verdana": "Verdana, 'DejaVu Sans', sans-serif",
    "Cambria": "Cambria, Caladea, Georgia, serif",
    "Georgia": "Georgia, 'Times New Roman', serif",
    "Garamond": "Garamond, 'EB Garamond', 'Times New Roman', serif",
    "Times New Roman": "'Times New Roman', Tinos, Times, serif",
}

SECTION_KEYS = (
    "summary",
    "skills",
    "experience",
    "education",
    "certifications",
    "projects",
    "awards",
    "volunteer",
    "publications",
    "languages",
)

# Only conventional headings: recruiters and ATS parsers both pattern-match on them.
HEADING_CHOICES = {
    "summary": ("Summary", "Professional Summary", "Executive Summary", "Profile"),
    "skills": ("Skills", "Core Competencies", "Technical Skills", "Skills & Tools"),
    "experience": ("Experience", "Professional Experience", "Work Experience", "Relevant Experience"),
    "education": ("Education", "Education & Training"),
    "certifications": ("Certifications", "Licenses & Certifications"),
    "projects": ("Projects", "Selected Projects"),
    "awards": ("Awards", "Honors & Awards"),
    "volunteer": ("Volunteer Experience", "Volunteering", "Community Involvement"),
    "publications": ("Publications", "Publications & Presentations"),
    "languages": ("Languages",),
}

RULE_STYLES = ("under", "double", "left_bar", "band", "none")
SKILLS_LAYOUTS = ("comma", "pipe", "grouped_inline", "grouped_stacked")
DENSITIES = ("comfortable", "standard", "compact", "tight")  # "tight" is only used by fit-to-page
USER_DENSITIES = DENSITIES[:3]
PAGE_TARGETS = ("auto", "1", "2")
BULLET_LENGTHS = ("auto", "concise", "standard", "detailed")
SUMMARY_LENGTHS = ("short", "standard")

# (max bullets for recent roles, max for roles that ended 12+ years ago), and the range
# the tailoring prompt asks for. "standard" matches the skill's long-standing 3-5.
BULLET_LIMITS = {"concise": (3, 2), "standard": (5, 2), "detailed": (6, 3)}
BULLET_RANGES = {"concise": "2-3", "standard": "3-5", "detailed": "4-6"}
SUMMARY_RANGES = {"short": "2", "standard": "2-4"}

MIN_CONTRAST = 4.5  # WCAG AA for body-size text on white
MIN_BODY_PT = 10.0  # density never shrinks text below this (or the template's own size)
MIN_MARGIN_IN = 0.5


def _hex(value: str) -> str:
    return value.lstrip("#").upper()


def contrast_ratio(hex_color: str, background: str = "FFFFFF") -> float:
    """WCAG contrast ratio between two #RRGGBB colors."""

    def luminance(h: str) -> float:
        h = _hex(h)
        channels = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    a, b = sorted((luminance(hex_color), luminance(background)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def tint(hex_color: str, amount: float) -> str:
    """Mix a color toward white: 0 keeps it, 1 is white."""
    h = _hex(hex_color)
    channels = [int(h[i : i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(c + (255 - c) * amount):02X}" for c in channels)


HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")


def resolve_ink(value: str | None) -> str | None:
    """A preset key or a hex color -> RRGGBB. Raises ValueError for anything else,
    including a color too light to read or print."""
    if not value:
        return None
    if value in INKS:
        return INKS[value][1]
    if not HEX_RE.match(value):
        raise ValueError(f"ink must be one of {', '.join(INKS)} or a #RRGGBB color, not {value!r}")
    ratio = contrast_ratio(value)
    if ratio < MIN_CONTRAST:
        raise ValueError(
            f"ink {value} is too light to read or print ({ratio:.1f}:1 on white; it needs {MIN_CONTRAST}:1)"
        )
    return _hex(value)


# --- Templates -------------------------------------------------------------------

_EXTRA_ORDER = ("certifications", "projects", "awards", "volunteer", "publications", "languages")


@dataclass(frozen=True)
class TemplateSpec:
    """Everything that differs between the resume templates (and, once options are
    applied by resolve_style, the exact look one document renders with)."""

    key: str
    label: str
    description: str
    best_for: str = ""
    font: str = "Calibri"
    body_size: float = 10.5
    name_size: float = 22
    contact_size: float = 9.5
    section_size: float = 11.5
    entry_title_size: float = 10
    ink: str = "1F2A44"  # name and section headings
    accent: str = "1F2A44"  # company line in title-first layouts
    muted: str = "444444"  # contact line, dates, italic titles
    # "ink": rule in the ink color; "light": a pale tint of the ink.
    rule_tone: str = "ink"
    rule_color: str | None = None  # filled by resolve_style
    rule_size: int = 6  # eighths of a point
    rule_style: str = "under"
    name_rule: bool = False  # a rule under the contact line
    margin_tb: float = 0.55
    margin_lr: float = 0.75
    name_align: str = "center"
    name_small_caps: bool = False
    section_all_caps: bool = True
    section_small_caps: bool = False
    section_space_before: float = 12
    section_space_after: float = 4
    body_space_after: float = 4
    bullet_space_after: float = 3
    bullet_indent: float = 0.2
    job_space_after: float = 8
    contact_space_after: float = 10
    # "company_first": Company | Location + dates, then an italic title line.
    # "title_first": bold title + dates, then Company | Location in the accent color.
    entry_layout: str = "company_first"
    skills_layout: str = "grouped_stacked"
    section_order: tuple = ("summary", "education", "experience", "skills", *_EXTRA_ORDER)
    heading_labels: dict = field(default_factory=dict)
    page_target: str = "auto"
    density: str = "standard"
    # Filled by resolve_style: ((key, label, visible), ...) in render order.
    sections: tuple = ()


TEMPLATES = {
    "classic": TemplateSpec(
        key="classic",
        label="Classic",
        description="Centered navy header and ruled section headings. The original design.",
        best_for="Most roles; a safe default anywhere.",
    ),
    "modern": TemplateSpec(
        key="modern",
        label="Modern",
        description="Left-aligned header with a teal accent, role titles leading each entry.",
        best_for="Tech, product, marketing and startups.",
        font="Arial",
        body_size=10,
        name_size=24,
        contact_size=9,
        section_size=11,
        ink="0F5E63",
        accent="0F5E63",
        muted="555B66",
        rule_tone="light",
        rule_size=4,
        margin_tb=0.6,
        margin_lr=0.7,
        name_align="left",
        section_all_caps=False,
        section_space_before=11,
        contact_space_after=8,
        entry_layout="title_first",
    ),
    "compact": TemplateSpec(
        key="compact",
        label="Compact",
        description="Serif, tighter margins and spacing. Fits a long career on fewer pages.",
        best_for="Long careers and many roles.",
        font="Cambria",
        body_size=10,
        name_size=18,
        contact_size=9,
        section_size=10.5,
        entry_title_size=9.5,
        ink="1A1A1A",
        accent="1A1A1A",
        muted="4A4A4A",
        rule_size=4,
        margin_tb=0.5,
        margin_lr=0.6,
        name_small_caps=True,
        section_all_caps=False,
        section_small_caps=True,
        section_space_before=8,
        section_space_after=3,
        body_space_after=2,
        bullet_space_after=1.5,
        bullet_indent=0.18,
        job_space_after=5,
        contact_space_after=6,
    ),
    "executive": TemplateSpec(
        key="executive",
        label="Executive",
        description="Georgia serif, burgundy small caps and a double rule, with room to breathe.",
        best_for="Directors and executives with 10+ years.",
        font="Georgia",
        body_size=10.5,
        name_size=24,
        contact_size=9.5,
        section_size=11.5,
        ink="7A1F2B",
        accent="7A1F2B",
        muted="4A4A4A",
        rule_style="double",
        rule_size=4,
        margin_tb=0.65,
        margin_lr=0.8,
        name_small_caps=True,
        section_all_caps=False,
        section_small_caps=True,
        section_space_before=14,
        section_space_after=5,
        job_space_after=9,
        contact_space_after=12,
        entry_layout="title_first",
        section_order=("summary", "experience", "education", "skills", "certifications", "awards",
                       "publications", "volunteer", "projects", "languages"),
        heading_labels={"summary": "Executive Summary", "experience": "Professional Experience",
                        "skills": "Core Competencies"},
        skills_layout="grouped_inline",
        page_target="2",
    ),
    "minimal": TemplateSpec(
        key="minimal",
        label="Minimal",
        description="Black text, no rules or color, bold headings and whitespace. The plainest parse.",
        best_for="Conservative employers and strict ATS portals.",
        font="Calibri",
        body_size=10.5,
        name_size=20,
        contact_size=9.5,
        section_size=11,
        ink="000000",
        accent="000000",
        muted="333333",
        rule_style="none",
        margin_tb=0.6,
        margin_lr=0.8,
        name_align="left",
        section_space_before=14,
        section_order=("summary", "experience", "education", "skills", *_EXTRA_ORDER),
        skills_layout="comma",
    ),
    "technical": TemplateSpec(
        key="technical",
        label="Technical",
        description="Skills up front, projects before education, cobalt accent. Built for keyword scans.",
        best_for="Engineering, data and IT roles.",
        font="Arial",
        body_size=10,
        name_size=22,
        contact_size=9,
        section_size=10.5,
        entry_title_size=9.5,
        ink="1F4E8C",
        accent="1F4E8C",
        muted="4F5866",
        rule_tone="light",
        rule_size=6,
        margin_tb=0.55,
        margin_lr=0.65,
        name_align="left",
        name_rule=True,
        section_space_before=10,
        section_space_after=3,
        body_space_after=3,
        bullet_space_after=2,
        job_space_after=6,
        contact_space_after=8,
        entry_layout="title_first",
        section_order=("summary", "skills", "experience", "projects", "education", "certifications",
                       "publications", "awards", "volunteer", "languages"),
        heading_labels={"skills": "Technical Skills"},
        skills_layout="grouped_inline",
    ),
    "early_career": TemplateSpec(
        key="early_career",
        label="Early Career",
        description="Education first, projects and volunteering shown, one page by default.",
        best_for="Students, new graduates and early-career moves.",
        font="Calibri",
        body_size=10.5,
        name_size=22,
        contact_size=9.5,
        section_size=11,
        ink="1F4D3A",
        accent="1F4D3A",
        muted="4A4A4A",
        rule_size=4,
        margin_tb=0.6,
        margin_lr=0.75,
        section_order=("summary", "education", "experience", "projects", "skills", "volunteer",
                       "awards", "certifications", "languages", "publications"),
        skills_layout="comma",
        page_target="1",
    ),
    "traditional": TemplateSpec(
        key="traditional",
        label="Traditional",
        description="Times New Roman in black, centered capitals and thin rules. Formal and familiar.",
        best_for="Law, finance, government and academia.",
        font="Times New Roman",
        body_size=11,
        name_size=18,
        contact_size=10,
        section_size=11,
        entry_title_size=10.5,
        ink="000000",
        accent="000000",
        muted="333333",
        rule_size=4,
        margin_tb=0.7,
        margin_lr=0.9,
        section_space_before=12,
        section_order=("summary", "experience", "education", "skills", "certifications", "publications",
                       "awards", "volunteer", "projects", "languages"),
        heading_labels={"experience": "Professional Experience"},
        skills_layout="comma",
    ),
    "hybrid": TemplateSpec(
        key="hybrid",
        label="Hybrid",
        description="Core competencies after the summary, slate left-bar headings. Leads with what transfers.",
        best_for="Career changers and generalists.",
        font="Verdana",
        body_size=9.5,
        name_size=20,
        contact_size=8.5,
        section_size=10.5,
        entry_title_size=9.5,
        ink="2F4858",
        accent="2F4858",
        muted="505A63",
        rule_style="left_bar",
        rule_size=24,
        margin_tb=0.55,
        margin_lr=0.7,
        name_align="left",
        section_space_before=12,
        bullet_space_after=2.5,
        entry_layout="title_first",
        section_order=("summary", "skills", "experience", "education", "certifications", "projects",
                       "volunteer", "awards", "publications", "languages"),
        heading_labels={"skills": "Core Competencies"},
        skills_layout="grouped_inline",
    ),
}

DEFAULT_TEMPLATE = "classic"


def get_template(key: str | None) -> TemplateSpec:
    return TEMPLATES.get(key or DEFAULT_TEMPLATE, TEMPLATES[DEFAULT_TEMPLATE])


# --- Options ---------------------------------------------------------------------


@dataclass(frozen=True)
class SectionChoice:
    key: str
    visible: bool = True
    label: str | None = None


@dataclass(frozen=True)
class StyleOptions:
    """What a user chooses on top of a template. Every field left at its default
    means "as the template designed it"."""

    template: str = DEFAULT_TEMPLATE
    ink: str | None = None  # preset key or #RRGGBB
    font: str | None = None
    heading_rule: str | None = None  # one of RULE_STYLES
    density: str = "standard"
    page_target: str | None = None  # None = the template's
    sections: tuple = ()  # SectionChoice, in order; missing keys keep the template's place
    skills_layout: str | None = None
    # Content length: applied by the next tailoring run, not by a re-render.
    bullets_per_role: str = "auto"
    summary_length: str = "standard"

    @classmethod
    def from_dict(cls, data: dict | None, problems: list | None = None) -> "StyleOptions":
        """Build options from JSON, dropping (and noting in `problems`) anything
        invalid, so a hand-edited or older file never stops a render."""
        data = data or {}
        notes: list = [] if problems is None else problems

        def pick(name: str, allowed, default):
            value = data.get(name, default)
            if value is None or value in allowed:
                return value
            notes.append(f"{name} {value!r} is not one of {', '.join(map(str, allowed))}; using the default")
            return default

        template = data.get("template") or DEFAULT_TEMPLATE
        if template not in TEMPLATES:
            notes.append(f"unknown template {template!r}; using {DEFAULT_TEMPLATE}")
            template = DEFAULT_TEMPLATE
        ink = data.get("ink") or None
        if ink:
            try:
                resolve_ink(ink)
            except ValueError as exc:
                notes.append(str(exc))
                ink = None
        page_target = data.get("page_target")
        page_target = None if page_target is None else str(page_target)
        sections, seen = [], set()
        for raw in data.get("sections") or []:
            key = raw.get("key") if isinstance(raw, dict) else None
            if key not in SECTION_KEYS or key in seen:
                if key not in seen:
                    notes.append(f"unknown section {key!r} ignored")
                continue
            seen.add(key)
            label = raw.get("label") or None
            if label and label not in HEADING_CHOICES[key]:
                notes.append(f"heading {label!r} is not a standard {key} heading; using the template's")
                label = None
            sections.append(SectionChoice(key, bool(raw.get("visible", True)), label))
        return cls(
            template=template,
            ink=ink,
            font=pick("font", FONTS, None),
            heading_rule=pick("heading_rule", RULE_STYLES, None),
            density=pick("density", USER_DENSITIES, "standard") or "standard",
            page_target=pick_value(page_target, PAGE_TARGETS, notes, "page_target"),
            sections=tuple(sections),
            skills_layout=pick("skills_layout", SKILLS_LAYOUTS, None),
            bullets_per_role=pick("bullets_per_role", BULLET_LENGTHS, "auto") or "auto",
            summary_length=pick("summary_length", SUMMARY_LENGTHS, "standard") or "standard",
        )

    def to_dict(self) -> dict:
        data = asdict(self)
        data["sections"] = [asdict(s) for s in self.sections]
        return data


def pick_value(value, allowed, notes: list, name: str):
    if value is None or value in allowed:
        return value
    notes.append(f"{name} {value!r} is not one of {', '.join(allowed)}; using the template's")
    return None


def validate_style(data: dict | None) -> StyleOptions:
    """Strict parse for the API: any problem is an error the user should see."""
    problems: list = []
    options = StyleOptions.from_dict(data, problems)
    if problems:
        raise ValueError("; ".join(problems))
    return options


def as_options(style) -> StyleOptions:
    """Accept StyleOptions, a dict, a bare template key, or None."""
    if isinstance(style, StyleOptions):
        return style
    if isinstance(style, dict):
        return StyleOptions.from_dict(style)
    return StyleOptions(template=style if style in TEMPLATES else DEFAULT_TEMPLATE)


# Spacing multipliers and size/margin steps for each density, relative to the template.
_DENSITY = {
    "comfortable": {"space": 1.2, "body": 0.5, "margin": 0.05},
    "standard": {"space": 1.0, "body": 0.0, "margin": 0.0},
    "compact": {"space": 0.7, "body": -0.5, "margin": -0.1},
    "tight": {"space": 0.5, "body": -0.5, "margin": -1.0},
}
_SPACE_FIELDS = (
    "section_space_before",
    "section_space_after",
    "body_space_after",
    "bullet_space_after",
    "job_space_after",
    "contact_space_after",
)


def _apply_density(spec: TemplateSpec, density: str) -> TemplateSpec:
    step = _DENSITY.get(density, _DENSITY["standard"])
    changes = {name: round(getattr(spec, name) * step["space"], 2) for name in _SPACE_FIELDS}

    def size(value: float, floor: float) -> float:
        # Never below the floor, unless the template itself was already smaller.
        return max(min(floor, value), value + step["body"])

    changes["body_size"] = size(spec.body_size, MIN_BODY_PT)
    changes["entry_title_size"] = size(spec.entry_title_size, MIN_BODY_PT - 0.5)
    changes["contact_size"] = size(spec.contact_size, MIN_BODY_PT - 1)
    for name in ("margin_tb", "margin_lr"):
        value = getattr(spec, name)
        changes[name] = max(min(MIN_MARGIN_IN, value), round(value + step["margin"], 2))
    return replace(spec, density=density, **changes)


def resolve_sections(spec: TemplateSpec, choices: tuple = ()) -> tuple:
    """The template's section order with the user's order, visibility and labels
    applied. Keys the user didn't mention keep their place after the ones they did."""
    labels = {k: spec.heading_labels.get(k) or HEADING_CHOICES[k][0] for k in SECTION_KEYS}
    ordered = [c for c in choices if c.key in SECTION_KEYS]
    named = {c.key for c in ordered}
    ordered += [SectionChoice(k) for k in spec.section_order if k not in named]
    ordered += [SectionChoice(k) for k in SECTION_KEYS if k not in named and k not in spec.section_order]
    return tuple((c.key, c.label or labels[c.key], c.visible) for c in ordered)


def resolve_style(style=None, density: str | None = None) -> TemplateSpec:
    """The exact look to render: the template with every option applied.
    `density` overrides the options' density (fit-to-page steps through them)."""
    options = as_options(style)
    spec = get_template(options.template)
    ink = None
    try:
        ink = resolve_ink(options.ink)
    except ValueError:
        ink = None
    if ink:
        spec = replace(spec, ink=ink, accent=ink)
    if options.font in FONTS:
        spec = replace(spec, font=options.font)
    if options.heading_rule in RULE_STYLES:
        spec = replace(spec, rule_style=options.heading_rule)
    if options.skills_layout in SKILLS_LAYOUTS:
        spec = replace(spec, skills_layout=options.skills_layout)
    if options.page_target in PAGE_TARGETS:
        spec = replace(spec, page_target=options.page_target)
    rule_color = None
    if spec.rule_style != "none":
        rule_color = tint(spec.ink, 0.72) if spec.rule_tone == "light" else spec.ink
    spec = replace(spec, rule_color=rule_color, sections=resolve_sections(spec, options.sections))
    return _apply_density(spec, density or options.density)


def spec_to_dict(spec: TemplateSpec) -> dict:
    """JSON for the web app's live preview and template picker."""
    data = asdict(spec)
    data["font_stack"] = FONTS.get(spec.font, spec.font)
    data["section_order"] = list(spec.section_order)
    data["sections"] = [{"key": k, "label": label, "visible": v} for k, label, v in spec.sections]
    return data


def next_density(density: str) -> str | None:
    """The next tighter density for fit-to-page, or None at the tightest."""
    i = DENSITIES.index(density) if density in DENSITIES else 1
    return DENSITIES[i + 1] if i + 1 < len(DENSITIES) else None


# --- Content length --------------------------------------------------------------


def resolve_page_target(style, years_of_experience: float | None) -> int | None:
    """1 or 2 pages. "auto" follows the ResumeGo finding: one page under ~10 years
    of experience, two at 10+. None when years are unknown and nothing was chosen."""
    target = resolve_style(style).page_target
    if target in ("1", "2"):
        return int(target)
    if years_of_experience is None:
        return None
    return 1 if years_of_experience < 10 else 2


def resolve_bullet_length(style, years_of_experience: float | None = None) -> str:
    """The bullets-per-role setting to draft with. "auto" stays at the standard 3-5
    unless the page target is an explicit one page."""
    options = as_options(style)
    if options.bullets_per_role in BULLET_LIMITS:
        return options.bullets_per_role
    explicit = resolve_style(options).page_target
    return "concise" if explicit == "1" else "standard"


def length_brief(style, years_of_experience: float | None = None) -> str:
    """A short, numbers-only brief for the tailoring prompt. The rules for honoring
    it live in the resume-tailoring skill ("Length targets")."""
    options = as_options(style)
    bullets = resolve_bullet_length(options, years_of_experience)
    pages = resolve_page_target(options, years_of_experience)
    lines = ["LENGTH TARGET (layout settings the candidate chose; see 'Length targets'):"]
    if pages:
        lines.append(f"- Page target: {pages} page{'s' if pages > 1 else ''}")
    lines.append(f"- Bullets per recent role: {BULLET_RANGES[bullets]}")
    lines.append(f"- Summary: {SUMMARY_RANGES[options.summary_length]} sentences")
    return "\n".join(lines)


def design_choices() -> dict:
    """Every option the web app's Design panel offers, from the same tables the
    renderer validates against."""
    return {
        "inks": [{"key": k, "label": label, "hex": f"#{h}"} for k, (label, h) in INKS.items()],
        "fonts": [{"name": name, "stack": stack} for name, stack in FONTS.items()],
        "sections": [{"key": k, "labels": list(HEADING_CHOICES[k])} for k in SECTION_KEYS],
        "rule_styles": list(RULE_STYLES),
        "skills_layouts": list(SKILLS_LAYOUTS),
        "densities": list(USER_DENSITIES),
        "page_targets": list(PAGE_TARGETS),
        "bullet_lengths": list(BULLET_LENGTHS),
        "bullet_ranges": BULLET_RANGES,
        "summary_lengths": list(SUMMARY_LENGTHS),
        "min_contrast": MIN_CONTRAST,
    }

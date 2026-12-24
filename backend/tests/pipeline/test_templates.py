"""Resume templates, design options and fit-to-page."""

import docx
import pytest

from job_taylor.pipeline.extra_sections import career_years, collect_extra_sections, without_repeats
from job_taylor.pipeline.render import fit
from job_taylor.pipeline.render.ats_lint import lint_docx
from job_taylor.pipeline.render.docx_builder import build_docx
from job_taylor.pipeline.render.templates import (
    INKS,
    TEMPLATES,
    StyleOptions,
    contrast_ratio,
    length_brief,
    resolve_bullet_length,
    resolve_page_target,
    resolve_style,
    spec_to_dict,
    validate_style,
)
from job_taylor.pipeline.result import result_to_docx_data
from job_taylor.pipeline.runtime import WARNINGS
from job_taylor.sample_data import demo_data


def demo_data_with_extras() -> dict:
    data = result_to_docx_data(demo_data.DEMO_RESULT)
    data["extra_sections"] = [
        {"key": "certifications", "title": "Certifications", "items": ["Certified Analytics Professional, 2021"]},
        {"key": "languages", "title": "Languages", "items": ["Spanish (conversational)", "English"]},
    ]
    return data


def headings(path) -> list:
    return [p.text for p in docx.Document(str(path)).paragraphs if p.style.name.startswith("Heading")]


def test_there_are_nine_templates_with_distinct_looks():
    assert len(TEMPLATES) == 9
    looks = {(s.font, s.ink, s.rule_style, s.entry_layout, s.section_order) for s in TEMPLATES.values()}
    assert len(looks) == 9


def test_every_preset_ink_is_print_safe():
    for _, hex_color in INKS.values():
        assert contrast_ratio(hex_color) >= 7


def test_custom_ink_needs_contrast():
    assert resolve_style({"ink": "#7A1F2B"}).ink == "7A1F2B"
    with pytest.raises(ValueError, match="too light"):
        validate_style({"ink": "#F0E68C"})
    problems = []
    assert StyleOptions.from_dict({"ink": "#F0E68C"}, problems).ink is None and problems


def test_options_apply_on_top_of_the_template():
    spec = resolve_style({"template": "modern", "ink": "burgundy", "font": "Georgia", "skills_layout": "pipe"})
    assert (spec.font, spec.ink, spec.accent, spec.skills_layout) == ("Georgia", "7A1F2B", "7A1F2B", "pipe")
    assert spec.entry_layout == "title_first", "the template's structure is kept"
    assert spec.rule_color != spec.ink, "modern's light rule is a tint of the new ink"


def test_density_never_goes_below_the_floors():
    for key in TEMPLATES:
        tight = resolve_style(key, density="tight")
        base = TEMPLATES[key]
        assert tight.body_size >= min(10, base.body_size)
        assert tight.margin_lr >= min(0.5, base.margin_lr) and tight.margin_tb >= min(0.5, base.margin_tb)
    assert resolve_style({"density": "comfortable"}).section_space_before > resolve_style(None).section_space_before


def test_sections_reorder_hide_and_relabel(tmp_path):
    style = {
        "template": "classic",
        "sections": [
            {"key": "skills", "label": "Core Competencies"},
            {"key": "experience", "label": "Professional Experience"},
            {"key": "education", "visible": False},
        ],
    }
    out = tmp_path / "r.docx"
    build_docx(demo_data_with_extras(), out, style)
    assert headings(out) == ["Core Competencies", "Professional Experience", "Summary", "Certifications", "Languages"]
    text = "\n".join(p.text for p in docx.Document(str(out)).paragraphs)
    assert "Certified Analytics Professional, 2021" in text and "Spanish (conversational), English" in text
    WARNINGS.clear()
    lint_docx(out, demo_data_with_extras(), resolve_style(style))
    assert not any("heading" in w for w in WARNINGS), "the chosen labels count as the standard headings"


def test_non_standard_heading_is_rejected():
    with pytest.raises(ValueError):
        validate_style({"sections": [{"key": "summary", "label": "About Me!"}]})


@pytest.mark.parametrize("layout", ["comma", "pipe", "grouped_inline", "grouped_stacked"])
def test_skills_layouts_keep_every_skill(tmp_path, layout):
    out = tmp_path / f"{layout}.docx"
    data = demo_data_with_extras()
    build_docx(data, out, {"skills_layout": layout})
    text = "\n".join(p.text for p in docx.Document(str(out)).paragraphs)
    for skill in data["skills"]:
        assert skill in text
    if layout == "pipe":
        assert " | ".join(data["skills"][:2]) in text


@pytest.mark.parametrize("rule", ["under", "double", "left_bar", "band", "none"])
def test_heading_rules_are_paragraph_formatting_only(tmp_path, rule):
    out = tmp_path / f"{rule}.docx"
    build_docx(demo_data_with_extras(), out, {"heading_rule": rule})
    d = docx.Document(str(out))
    assert not d.tables and not d.inline_shapes
    assert "Summary" in headings(out)


def test_spec_to_dict_is_json_ready():
    import json

    data = spec_to_dict(resolve_style("hybrid"))
    json.dumps(data)
    assert data["sections"][1] == {"key": "skills", "label": "Core Competencies", "visible": True}
    assert data["font_stack"].startswith("Verdana")


def test_length_targets():
    assert resolve_page_target(None, 6) == 1 and resolve_page_target(None, 14) == 2
    assert resolve_page_target({"page_target": "2"}, 3) == 2
    assert resolve_page_target("early_career", 20) == 1, "the template's own target"
    assert resolve_bullet_length(None) == "standard"
    assert resolve_bullet_length({"page_target": "1"}) == "concise"
    assert resolve_bullet_length({"bullets_per_role": "detailed", "page_target": "1"}) == "detailed"
    brief = length_brief({"page_target": "1", "summary_length": "short"}, 4)
    assert "Page target: 1 page" in brief and "2-3" in brief and "Summary: 2 sentences" in brief
    assert career_years([{"dates": "Jan 2015 - Present"}, {"dates": "2010 - 2014"}], 2026) == 16


def test_fit_steps_density_until_it_fits():
    seen = []

    def render(spec):
        seen.append(spec.density)
        return 2 if spec.density in ("standard", "compact") else 1

    spec, pages = fit.fit_to_pages(None, 1, render)
    assert seen == ["standard", "compact", "tight"] and pages == 1 and spec.density == "tight"


def test_fit_gives_up_without_dropping_content():
    spec, pages = fit.fit_to_pages({"density": "compact"}, 1, lambda s: 3)
    assert pages == 3 and spec.density == "tight"
    spec, pages = fit.fit_to_pages(None, None, lambda s: 3)
    assert spec.density == "standard", "no target, no refitting"


def test_a_nearly_empty_last_page_is_pulled_back(tmp_path):
    made = tmp_path / "resume.pdf"

    def run(pages, lines):
        def render(spec):
            made.write_text(spec.density)
            if isinstance(pages[spec.density], Exception):
                raise pages[spec.density]
            return pages[spec.density]

        spec, n = fit.fit_to_pages(None, 2, render, lambda: lines, (made,))
        return spec.density, n, made.read_text()

    assert run({"standard": 2, "compact": 2, "tight": 1}, 5) == ("tight", 1, "tight")
    assert run({"standard": 2, "compact": 1}, 30) == ("standard", 2, "standard"), "a real second page is left alone"
    assert run({"standard": 2, "compact": 2, "tight": 2}, 5) == ("standard", 2, "standard"), "the normal files come back"
    assert run({"standard": 2, "compact": RuntimeError("Word closed")}, 5) == ("standard", 2, "standard"), "a good PDF is never lost"


def test_nothing_is_said_twice_and_nothing_is_lost():
    projects = lambda *items: [{"key": "projects", "title": "Projects", "items": list(items)}]  # noqa: E731
    left = lambda items, bullets, companies: [i for s in without_repeats(projects(*items), bullets, companies)[0] for i in s["items"]]  # noqa: E731
    told = {"Contoso Retail": ["Built store-level demand forecasts that reduced stockouts 18%.", "Built a churn model that cut churn 12% in one year."]}
    assert left(["Contoso Retail: built store-level demand forecasts", "Built a churn model that cut churn 12%", "Open-source chess engine in Rust"],
                told, ["Contoso Retail"]) == ["Open-source chess engine in Rust"]
    # no bullet tells it, so it stays, whoever it was for
    sepsis = "Mercy Hospital: led sepsis protocol rollout, cut mortality 18%"
    assert left([sepsis], {"Mercy Hospital": ["Cared for 12 patients a shift."]}, ["Mercy Hospital"]) == [sepsis]
    assert left(["Cut churn 30% for a nonprofit"], {"X": ["Cut churn 12% for a retailer."]}, ["X"]) == ["Cut churn 30% for a nonprofit"]
    assert left(["Square - open-source geometry library"], {"Square": ["Ran payments."]}, ["Square"]) == ["Square - open-source geometry library"]
    title = ["Mercy Hospital: Sepsis Tracker", "Built a bedside screening tool used by 40 nurses"]
    assert left(title, {"Mercy Hospital": ["Introduced a sepsis tracker."]}, ["Mercy Hospital"]) == title, "a title keeps its detail line"

    awards = [{"key": "awards", "title": "Awards", "items": ["Contoso Impact Award (2024)"]}]
    kept, by_role = without_repeats(awards, {"A": ["Ran X.", "Received the Contoso Impact Award (2024)."], "B": ["Won the Contoso Impact Award (2024)."]}, ["A", "B"])
    assert kept == awards and by_role == {"A": ["Ran X."], "B": ["Won the Contoso Impact Award (2024)."]}, "a role is never left with no bullets"


def test_extra_sections_are_copied_verbatim():
    profile = [
        ("Normal", "Applicant info"), ("List Paragraph", "Ada Lovelace"),
        ("Normal", "Licenses & Certifications"), ("List Paragraph", "PMP, 2019"),
        ("Normal", "Skills"), ("List Paragraph", "SQL"),
    ]
    resume = [
        ("Normal", "Experience"), ("List Paragraph", "Did X."),
        ("Normal", "Honors & Awards"), ("Normal", "Analyst of the Year, 2020"),
        ("Normal", "Certifications"), ("List Paragraph", "pmp, 2019"),
        ("Normal", "Education"), ("Normal", "State University"),
    ]
    sections = collect_extra_sections(profile, resume)
    assert sections == [
        {"key": "certifications", "title": "Certifications", "items": ["PMP, 2019"]},
        {"key": "awards", "title": "Awards", "items": ["Analyst of the Year, 2020"]},
    ]

"""Writing a finished run: archiving superseded outputs, then the .docx/.pdf files and
the tailoring report."""

import re
import shutil
from datetime import datetime
from pathlib import Path

from job_taylor.config import ARCHIVE_DIR, CREATE_DIR, EFFORT, MODEL
from job_taylor.layout import REPO_ROOT

from .extra_sections import career_years
from .render.ats_lint import lint_docx, lint_pdf_text
from .render.docx_builder import build_cover_letter_docx, build_docx
from .render.fit import fit_to_pages
from .render.pdf import convert_to_pdf, count_pdf_pages, last_page_lines
from .render.templates import as_options, resolve_page_target, resolve_style
from .report import write_report
from .result import result_bullets_by_company, result_citations, result_to_docx_data
from .runtime import WARNINGS, stage, warn


def slugify_name(first: str, last: str) -> str:
    def clean(part: str) -> str:
        part = part.strip().lower()
        part = re.sub(r"[^a-z0-9]+", "-", part)
        return part.strip("-")

    return f"{clean(first)}-{clean(last)}"


OUTPUT_PREFIXES = ("out_resume_", "out_cover_letter_")


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def archive_existing_outputs(create_dir: Path | None = None, archive_dir: Path | None = None) -> None:
    create_dir = create_dir or CREATE_DIR
    archive_dir = archive_dir or ARCHIVE_DIR
    archive_dir.mkdir(parents=True, exist_ok=True)
    create_dir.mkdir(parents=True, exist_ok=True)

    archive_time = datetime.now().strftime("%H-%M-%S")
    for prefix in OUTPUT_PREFIXES:
        for docx_file in create_dir.glob(f"{prefix}*.docx"):
            archived_name = f"{docx_file.stem}-{archive_time}{docx_file.suffix}"
            shutil.move(str(docx_file), str(archive_dir / archived_name))
            print(f"Archived {docx_file.name} -> {archive_dir.name}/{archived_name}")

        for report_file in create_dir.glob(f"{prefix}*_report.md"):
            base = report_file.name[: -len("_report.md")]
            archived_name = f"{base}-{archive_time}_report.md"
            shutil.move(str(report_file), str(archive_dir / archived_name))
            print(f"Archived {report_file.name} -> {archive_dir.name}/{archived_name}")

        for pdf_file in create_dir.glob(f"{prefix}*.pdf"):
            pdf_file.unlink()
            print(f"Removed superseded {pdf_file.name} (only .docx versions are archived)")


def write_outputs(
    result: dict,
    out_dir: Path,
    archive_dir: Path | None,
    style,
    no_pdf: bool,
    fact_bank: dict | None = None,
) -> Path:
    """Archive whatever is in out_dir, then write the resume (and cover letter)
    .docx/.pdf plus the tailoring report. `style` is StyleOptions, its dict form or
    a template key. Returns the report path."""
    options = as_options(style)
    data = result_to_docx_data(result)
    today = datetime.now().strftime("%Y-%m-%d")
    slug = slugify_name(data["first_name"], data["last_name"])
    base_name = f"out_resume_{slug}_{today}"
    cl_base_name = f"out_cover_letter_{slug}_{today}"
    page_count = None

    archive_existing_outputs(out_dir, archive_dir)
    stage("rendering")
    docx_path = out_dir / f"{base_name}.docx"
    pdf_path = out_dir / f"{base_name}.pdf"
    spec = resolve_style(options)
    build_docx(data, docx_path, spec)
    print(f"Wrote {display_path(docx_path)}")
    lint_docx(docx_path, data, spec)

    if not no_pdf:
        stage("pdf")
        years = career_years(result.get("experience") or [], datetime.now().year)
        target = resolve_page_target(options, years)
        explicit = spec.page_target in ("1", "2")

        written = [spec]

        def render(candidate) -> int:
            if candidate != written[0]:  # the first .docx is already written and linted
                build_docx(data, docx_path, candidate)
                written[0] = candidate
            convert_to_pdf(docx_path, pdf_path)
            return count_pdf_pages(pdf_path)

        try:
            spec, page_count = fit_to_pages(
                options, target, render, None if explicit else lambda: last_page_lines(pdf_path), (docx_path, pdf_path)
            )
            print(f"Wrote {display_path(pdf_path)}")
        except Exception as exc:  # docx2pdf requires MS Word via COM automation
            warn(f"could not generate {pdf_path.name} ({exc}). The .docx was still created.")
            if explicit:
                warn(f"without a PDF the {spec.page_target}-page target could not be checked or fitted.")
        else:
            lint_pdf_text(pdf_path, data, spec)
            print(f"Resume length: {page_count} page(s)")
            if explicit and page_count > target:
                warn(
                    f"the resume runs {page_count} pages against your {target}-page target, even at the "
                    "tightest spacing; show fewer bullets per role or hide a section."
                )
            elif page_count > 2:
                warn(f"the resume runs {page_count} pages; consider cutting the weakest bullets.")
    result["applied_density"] = spec.density

    if result.get("cover_letter"):
        paragraphs = [p["text"] for p in result["cover_letter"]]
        cl_docx = out_dir / f"{cl_base_name}.docx"
        cl_pdf = out_dir / f"{cl_base_name}.pdf"
        build_cover_letter_docx(data, paragraphs, cl_docx, options)
        print(f"Wrote {display_path(cl_docx)}")
        if not no_pdf:
            try:
                convert_to_pdf(cl_docx, cl_pdf)
                print(f"Wrote {display_path(cl_pdf)}")
                if count_pdf_pages(cl_pdf) > 1:
                    warn(f"the cover letter runs {count_pdf_pages(cl_pdf)} pages; it should fit on one.")
            except Exception as exc:
                warn(f"could not generate {cl_pdf.name} ({exc}). The .docx was still created.")

    result["page_count"] = page_count
    result["template"] = options.template
    result["style"] = options.to_dict()
    report_path = out_dir / f"{base_name}_report.md"
    coverage = result.get("coverage") or {}
    write_report(
        report_path,
        result.get("inputs") or {},
        result.get("model", MODEL),
        result.get("effort", EFFORT),
        WARNINGS,
        (coverage.get("covered", []), coverage.get("missing", [])),
        result_bullets_by_company(result),
        result_citations(result),
        fact_bank,
        result.get("draft", ""),
        cover_letter=[(p["text"], p.get("ids") or []) for p in result.get("cover_letter") or []] or None,
        page_count=page_count,
        requirements=result.get("requirements"),
    )
    return report_path

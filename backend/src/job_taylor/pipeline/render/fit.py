"""Fit-to-page: when the exported PDF runs past the page target, re-render at the
next tighter density (spacing, then margins, never content) and export again."""

from collections.abc import Callable
from pathlib import Path

from .templates import TemplateSpec, next_density, resolve_style

MAX_FIT_TRIES = 3
SPILL_LINES = 8  # a last page this short looks like a mistake


def fit_to_pages(
    style,
    target: int | None,
    render: Callable[[TemplateSpec], int],
    last_page_lines: Callable[[], int] | None = None,
    files: tuple[Path, ...] = (),
) -> tuple[TemplateSpec, int]:
    """`render(spec)` writes the .docx and PDF and returns the page count.
    Returns the spec that was used last and its page count. With `last_page_lines`, a last page
    that holds only a few lines is pulled back onto the page before it when tighter spacing allows. If it can't be, or an export fails on
    the way, `files` are put back exactly as they were."""
    spec = resolve_style(style)
    pages = render(spec)
    tries = 0
    while target and pages > target and tries < MAX_FIT_TRIES:
        density = next_density(spec.density)
        if density is None:
            break
        tries += 1
        spec = resolve_style(style, density=density)
        print(f"  {pages} pages against a {target}-page target; re-rendering at {density} density...")
        pages = render(spec)
    if last_page_lines and pages > 1 and next_density(spec.density) and last_page_lines() <= SPILL_LINES:
        print(f"  The last page holds only a few lines; trying to fit {pages - 1}...")
        good = [(f, f.read_bytes()) for f in files]
        density = next_density(spec.density)
        try:
            while density:
                tighter = resolve_style(style, density=density)
                if render(tighter) < pages:
                    return tighter, pages - 1
                density = next_density(density)
        except Exception as exc:  # the files already made are fine; keep them
            print(f"  Kept the normal spacing ({exc}).")
        for f, content in good:
            f.write_bytes(content)
    return spec, pages

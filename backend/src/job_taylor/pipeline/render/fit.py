"""Fit-to-page: when the exported PDF runs past the page target, re-render at the
next tighter density (spacing, then margins, never content) and export again."""

from collections.abc import Callable

from .templates import TemplateSpec, next_density, resolve_style

MAX_FIT_TRIES = 3


def fit_to_pages(
    style,
    target: int | None,
    render: Callable[[TemplateSpec], int],
) -> tuple[TemplateSpec, int]:
    """`render(spec)` writes the .docx and PDF and returns the page count.
    Returns the spec that was used last and its page count."""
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
    return spec, pages

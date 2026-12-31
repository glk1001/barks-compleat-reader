#!/usr/bin/env python
# ruff: noqa: T201

"""Generate the pages of the essay on censorship from ``docs/why-uncensored.md``.

Usage:
    uv run scripts/generate_why_uncensored_pages.py
    uv run scripts/generate_why_uncensored_pages.py --output-dir "/path/to/Reader Files/Various/documents/why-uncensored"

The markdown is laid out as the how-to's pages are (``generate_how_to_pages.py``, whose
renderer this uses), each page drawn over its background art and written as
``page-1.jpg``, ``page-2.jpg``, ...: 2120x3200 pixels, the finished pages, with no
image-editor step. Pages left in the output directory by an earlier, longer run are
removed.

The backgrounds are listed in page order in ``scripts/page_backgrounds.py``. More pages
than there are backgrounds is an error: list another. ``--background``, once per page,
uses other files instead.

The default output directory is ``docs/why-uncensored-pages`` (gitignored); name the
Reader's ``Various/documents/why-uncensored`` directory to replace the pages there. After
replacing them, ``uv run scripts/generated_files.py --record why-uncensored`` and commit the
record, which the corpus validator holds the pages and their sources to.

All styling (margins, fonts, the sheet behind the text) is in
``scripts/why-uncensored-style.css``.
"""  # noqa: E501

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from generate_how_to_pages import HowToPagesError, render_page_images, write_pages_over
from page_backgrounds import WHY_UNCENSORED_BACKGROUNDS

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MD = REPO_ROOT / "docs" / "why-uncensored.md"
DEFAULT_CSS = REPO_ROOT / "scripts" / "why-uncensored-style.css"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "docs" / "why-uncensored-pages"


def build_pages(
    md_path: Path, css_path: Path, backgrounds: list[Path], output_dir: Path
) -> list[Path]:
    """Render the essay to one finished JPEG per page.

    Args:
        md_path: Path to the essay's markdown source.
        css_path: Path to the stylesheet controlling page size and typography.
        backgrounds: The art for each page, in page order; each is stretched to the
            page size. Ones past the last page are not used.
        output_dir: Directory to write the ``page-N.jpg`` files into (created if
            absent; its earlier page files are removed first).

    Returns:
        The written paths, in page order.

    Raises:
        HowToPagesError: If there are more pages than backgrounds, or a background a
            page needs is not there. Nothing is written or removed.

    """
    return write_pages_over(
        render_page_images(md_path, css_path),
        backgrounds,
        output_dir,
        "The essay",
        "list another in scripts/page_backgrounds.py",
    )


app = typer.Typer(add_completion=False)


@app.command()
def main(
    md: Annotated[Path, typer.Option(help="Markdown source file.")] = DEFAULT_MD,
    css: Annotated[
        Path, typer.Option(help="Stylesheet controlling page size and fonts.")
    ] = DEFAULT_CSS,
    output_dir: Annotated[
        Path,
        typer.Option(help="Directory to write the page-N.jpg files into."),
    ] = DEFAULT_OUTPUT_DIR,
    background: Annotated[
        list[Path] | None,
        typer.Option(help="The art for a page, once per page in order, in place of the listed."),
    ] = None,
) -> None:
    """Generate the essay's pages: its markdown over each page's background, as JPEGs."""
    for path in (md, css):
        if not path.is_file():
            typer.echo(f"File not found: {path}", err=True)
            raise typer.Exit(1)

    try:
        written = build_pages(md, css, background or list(WHY_UNCENSORED_BACKGROUNDS), output_dir)
    except HowToPagesError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    print(f"Wrote {len(written)} page(s) to {output_dir}:")
    for path in written:
        print(f"  {path.name}")


if __name__ == "__main__":
    app()

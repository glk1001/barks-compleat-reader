#!/usr/bin/env python
# ruff: noqa: T201

"""Generate the Reader's censorship-fixes pages from ``censorship-fixes.csv``.

Usage:
    uv run scripts/generate_censorship_pages.py
    uv run scripts/generate_censorship_pages.py --output-dir "/path/to/Reader Files/Various/documents/censorship-fixes"

The CSV's fixes are written as two tables (``censorship_table.py``), the censorship
put back and the printing errors mended, and laid out in fixed-size pages, 2120x3200
pixels as the stylesheet's page size has it. Each page is laid over its background
art and written as ``page-1.jpg``, ``page-2.jpg``, ...: the finished pages, with no
browser screenshot and no image-editor step. Pages left in the output directory by
an earlier run are removed.

A row that repeats the one above shows ditto marks, but the first row of a page is
written in full, and which rows those are is known only once the pages are laid out.
So the layout is done again for each page in turn, until every page starts with a row
written in full.

The backgrounds are made by hand, of the panels the fixes are to, and are in the
repo: ``docs/censorship-backgrounds/page-1.jpg``, ``page-2.jpg``, ..., each stretched
to the page size (``scripts/page_backgrounds.py``). More pages than there are
backgrounds is an error: add the next file. ``--background``, once per page, uses
other files instead.

The default output directory is ``docs/censorship-pages`` (gitignored); name the
Reader's ``Various/documents/censorship-fixes`` directory to replace the pages the app
shows. After replacing them, ``uv run scripts/generated_files.py --record
censorship-fixes`` and commit the record: the corpus validator reports the pages as
stale from the moment the CSV, the stylesheet, the table's code or a background
changes until that is done.

All styling — page size, margins, fonts, colours, column widths — lives in
``scripts/censorship-style.css``. Edit that file to taste; no code changes needed.
"""  # noqa: E501

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from barks_fantagraphics.censorship_fixes import (
    CENSORSHIP_FIXES_CSV,
    CensorshipFixesError,
    read_censorship_fixes,
)
from censorship_table import ROW_ID_PREFIX, Section, document_html, table_sections
from generate_how_to_pages import HowToPagesError, pdf_page_images, write_pages_over
from page_backgrounds import CENSORSHIP_BACKGROUNDS_DIR, numbered_backgrounds
from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration

if TYPE_CHECKING:
    from PIL import Image
    from weasyprint.document import Document

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSS = REPO_ROOT / "scripts" / "censorship-style.css"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "docs" / "censorship-pages"


def _lay_out(html_doc: str, css_path: Path) -> Document:
    # The stylesheet's @font-face rules load only through a shared font configuration.
    font_config = FontConfiguration()
    return HTML(string=html_doc, base_url=str(css_path.parent)).render(
        stylesheets=[CSS(filename=str(css_path), font_config=font_config)],
        font_config=font_config,
    )


def _first_rows(document: Document) -> list[int]:
    """Return the number of the first table row on each page that has one."""
    firsts: list[int] = []
    for page in document.pages:
        rows = [
            int(anchor.removeprefix(ROW_ID_PREFIX))
            for anchor in page.anchors
            if anchor.startswith(ROW_ID_PREFIX)
        ]
        if rows:
            firsts.append(min(rows))
    return firsts


def lay_out_pages(sections: list[Section], css_path: Path) -> tuple[Document, list[int]]:
    """Lay the tables out in pages, each starting with a row written in full.

    A row's dittos stand for the row above, so the first row of a page must have none;
    written in full it may be taller, which moves every break after it. So the breaks
    are fixed one page at a time, from the front, laying the document out again after
    each.

    Args:
        sections: The tables (`table_sections`).
        css_path: Path to the stylesheet controlling page size and typography.

    Returns:
        The laid-out document, and the numbers of the rows that start a page part-way
        through a table, in order.

    """
    table_starts = {section.rows[0][0] for section in sections}
    page_starts: list[int] = []
    while True:
        document = _lay_out(document_html(sections, page_starts), css_path)
        unmarked = [
            row
            for row in _first_rows(document)
            if row not in table_starts and row not in page_starts
        ]
        if not unmarked:
            return document, page_starts
        page_starts.append(min(unmarked))


def render_page_images(sections: list[Section], css_path: Path) -> list[Image.Image]:
    """Lay the tables out in pages and draw each as a transparent-background image.

    Args:
        sections: The tables (`table_sections`).
        css_path: Path to the stylesheet controlling page size and typography.

    Returns:
        The pages in order, each an RGBA image of the stylesheet's page size in pixels.

    """
    document, _page_starts = lay_out_pages(sections, css_path)
    pdf_bytes = document.write_pdf()
    assert pdf_bytes is not None  # write_pdf returns the bytes when given no target
    return pdf_page_images(pdf_bytes)


def build_pages(
    csv_path: Path, css_path: Path, backgrounds: list[Path], output_dir: Path
) -> list[Path]:
    """Render the CSV's fixes to one finished JPEG per page.

    Args:
        csv_path: Path to the censorship-fixes CSV.
        css_path: Path to the stylesheet controlling page size and typography.
        backgrounds: The art for each page, in page order; each is stretched to the
            page size. Ones past the last page are not used.
        output_dir: Directory to write the ``page-N.jpg`` files into (created if
            absent; its earlier page files are removed first).

    Returns:
        The written paths, in page order.

    Raises:
        CensorshipFixesError: If the CSV cannot be read.
        HowToPagesError: If there are more pages than backgrounds, or a background a
            page needs is not there. Nothing is written or removed.

    """
    sections = table_sections(read_censorship_fixes(csv_path))
    pages = render_page_images(sections, css_path)
    return write_pages_over(
        pages,
        backgrounds,
        output_dir,
        "The censorship fixes' document",
        "add the next page-N.jpg to docs/censorship-backgrounds",
    )


app = typer.Typer(add_completion=False)


@app.command()
def main(
    csv: Annotated[Path, typer.Option(help="The censorship-fixes CSV.")] = CENSORSHIP_FIXES_CSV,
    css: Annotated[
        Path, typer.Option(help="Stylesheet controlling page size and fonts.")
    ] = DEFAULT_CSS,
    output_dir: Annotated[
        Path,
        typer.Option(help="Directory to write the page-N.jpg files into."),
    ] = DEFAULT_OUTPUT_DIR,
    background: Annotated[
        list[Path] | None,
        typer.Option(help="The art for a page, once per page in order, in place of the repo's."),
    ] = None,
) -> None:
    """Generate the censorship fixes' pages: the tables over each page's background."""
    if not css.is_file():
        typer.echo(f"CSS file not found: {css}", err=True)
        raise typer.Exit(1)

    try:
        written = build_pages(
            csv, css, background or numbered_backgrounds(CENSORSHIP_BACKGROUNDS_DIR), output_dir
        )
    except (CensorshipFixesError, HowToPagesError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    print(f"Wrote {len(written)} page(s) to {output_dir}:")
    for path in written:
        print(f"  {path.name}")


if __name__ == "__main__":
    app()

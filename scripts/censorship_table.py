"""The censorship fixes as the tables the Reader's document shows, in HTML.

The fixes are the rows of ``censorship-fixes.csv`` (`barks_fantagraphics.censorship_fixes`).
They are shown as two tables, the censorship put back and the printing errors mended,
each in the CSV's own order, which is book order. ``generate_censorship_pages.py`` lays
the HTML out in pages; this module has no layout in it, so it needs no WeasyPrint.

A value that repeats the row above is not written again: a ditto mark stands for it,
or a blank for the volume, which heads a block of rows and is not a thing to say "same
as above" about. The first row of a page always carries its values in full, so the
caller says which rows start a page.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Collection

    from barks_fantagraphics.censorship_fixes import CensorshipFixRow

TITLE = "Censorship Fixes and Other Changes"
SUBTITLE = (
    "What Fantagraphics censored or misprinted, and what the Reader shows in its place."
    " Volume, Image and Fanta Page say where a fix is in the Fantagraphics library;"
    " Page-Panel says where it is in the story."
)

# Each table: the CSV's Error_type and the heading over its rows, in document order.
SECTIONS: tuple[tuple[str, str], ...] = (
    ("censorship", "Censorship Fixes"),
    ("error", "Printing and Coloring Fixes"),
)

DITTO_MARK = '"'
ROW_ID_PREFIX = "row-"


@dataclass(frozen=True, slots=True)
class _Column:
    """One drawn column: its heading, its CSS class, its value and how a repeat shows."""

    label: str
    css_class: str
    value: Callable[[CensorshipFixRow], str]
    # What stands for a value that repeats the row above; None for one always written.
    on_repeat: str | None = DITTO_MARK
    # A repeat counts only within one story: two stories often share a fix
    # ("[wrong hat colour]"), and a ditto across them reads as one group.
    within_story: bool = False


def page_panel(row: CensorshipFixRow) -> str:
    """Join a fix's page and panel into the one reference that is drawn.

    Page 11 panel 5 reads as "11-5". A whole-story row has neither and is blank, a
    whole-page row has no panel and is just "3", and a two-panel row is "6-7,8".
    """
    if not row.comic_page:
        return ""
    return f"{row.comic_page}-{row.panel}" if row.panel else row.comic_page


COLUMNS: tuple[_Column, ...] = (
    _Column("Volume", "volume", lambda row: str(row.volume), on_repeat=""),
    _Column("Image", "image", lambda row: row.image),
    _Column("Fanta Page", "fanta-page", lambda row: row.fanta_page),
    # Always written: it is what identifies the row.
    _Column("Page-Panel", "page-panel", page_panel, on_repeat=None),
    _Column("Story", "story", lambda row: row.story),
    # The two share "change" and each has a class of its own, for the stylesheet to
    # colour what was printed apart from what the Reader shows.
    _Column("Change From", "change change-from", lambda row: row.change_from, within_story=True),
    _Column("Change To", "change change-to", lambda row: row.change_to, within_story=True),
)


@dataclass(frozen=True, slots=True)
class Section:
    """One table: its heading and its fixes, each with its number in the document."""

    heading: str
    rows: tuple[tuple[int, CensorshipFixRow], ...]


def table_sections(rows: list[CensorshipFixRow]) -> list[Section]:
    """Split the fixes into the tables there are, numbering the rows through them all.

    Args:
        rows: The CSV's rows, in its order.

    Returns:
        A section for each of `SECTIONS` that has rows, in that order, then one for any
        other Error_type, headed by the value itself, so that no row is dropped.

    """
    headings = dict(SECTIONS)
    others = dict.fromkeys(row.error_type for row in rows if row.error_type not in headings)
    sections: list[Section] = []
    number = 0
    for error_type in (*headings, *others):
        chosen = [row for row in rows if row.error_type == error_type]
        if not chosen:
            continue
        numbered = tuple(enumerate(chosen, start=number))
        number += len(chosen)
        sections.append(Section(headings.get(error_type, error_type), numbered))
    return sections


def row_cells(row: CensorshipFixRow, above: CensorshipFixRow | None) -> list[str]:
    """Return a fix's cells as drawn: a value that repeats the row above is not rewritten.

    A blank never takes a ditto: two whole-story rows share an empty Image, and a mark
    under an empty cell claims there was a value to repeat.

    Args:
        row: The fix.
        above: The fix drawn above it on the same page of the same table, if there is one.

    Returns:
        One cell per column of `COLUMNS`.

    """
    cells: list[str] = []
    for column in COLUMNS:
        value = column.value(row)
        repeats = (
            above is not None
            and column.on_repeat is not None
            and value != ""
            and value == column.value(above)
            and (not column.within_story or row.story == above.story)
        )
        cells.append(column.on_repeat or "" if repeats else value)
    return cells


def _table_html(section: Section, page_starts: Collection[int]) -> str:
    head = "".join(
        f'<th class="{column.css_class}">{escape(column.label)}</th>' for column in COLUMNS
    )
    body: list[str] = []
    above: CensorshipFixRow | None = None
    for number, row in section.rows:
        starts_page = number in page_starts
        cells = row_cells(row, None if starts_page else above)
        tds = "".join(
            f'<td class="{column.css_class}">{escape(cell)}</td>'
            for column, cell in zip(COLUMNS, cells, strict=True)
        )
        css_class = ' class="page-start"' if starts_page else ""
        body.append(f'<tr id="{ROW_ID_PREFIX}{number}"{css_class}>{tds}</tr>')
        above = row
    return (
        f"<table>\n<thead><tr>{head}</tr></thead>\n<tbody>\n" + "\n".join(body) + "\n</tbody>\n"
        "</table>"
    )


def document_html(sections: list[Section], page_starts: Collection[int] = ()) -> str:
    """Write the whole document: its title, then each table under its heading.

    Args:
        sections: The tables (`table_sections`).
        page_starts: The numbers of the rows that start a page part-way through a
            table. Each is marked ``page-start`` for the stylesheet to break before,
            and carries its values in full.

    Returns:
        The HTML document. Every table after the first is a ``section.new-page``; every
        row has the id ``row-N``, N its number, for the layout to be asked where it fell.

    """
    parts = [f"<h1>{escape(TITLE)}</h1>", f'<p class="subtitle">{escape(SUBTITLE)}</p>']
    for index, section in enumerate(sections):
        css_class = ' class="new-page"' if index else ""
        parts.append(
            f"<section{css_class}>\n<h2>{escape(section.heading)}</h2>\n"
            f"{_table_html(section, page_starts)}\n</section>"
        )
    return (
        '<!DOCTYPE html>\n<html lang="en-US"><head><meta charset="utf-8"></head>\n<body>\n'
        + "\n".join(parts)
        + "\n</body></html>\n"
    )

"""The tables that go in each file, and the `sources` table, which is made from their rights."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from .page_tables import PAGES
from .panel_tables import PANEL_SCORES, PANEL_TAGS, PANELS
from .schema import Column, Release, Rights, Row, Table
from .speech_table import SPEECH
from .tag_tables import PAGE_TAGS, PLACES, TAG_HEADINGS, TAGS, TITLE_TAGS
from .text_tables import CENSORSHIP_FIXES, EXTRA_INFO, LEDGER, QUOTE_BALLOONS, QUOTES
from .title_tables import (
    BIBLIOGRAPHY_TABLE,
    COVERS,
    ISSUES,
    PAYMENTS,
    TITLES,
    VOLUME_TITLES,
    VOLUMES,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

# What `column_name` says on the row that is for the table.
WHOLE_TABLE: Final = "*"

# Each table comes after the ones it refers to. These are made from the repo alone.
_REPO_TABLES: Final[tuple[Table, ...]] = (
    ISSUES,
    TITLES,
    COVERS,
    BIBLIOGRAPHY_TABLE,
    PAYMENTS,
    VOLUMES,
    VOLUME_TITLES,
    PAGES,
    TAGS,
    TAG_HEADINGS,
    TITLE_TAGS,
    PAGE_TAGS,
    PLACES,
    QUOTES,
    QUOTE_BALLOONS,
    LEDGER,
    EXTRA_INFO,
    CENSORSHIP_FIXES,
)

# These are made from the files for each page under ~/Books, which few machines have.
_SPEECH_TABLES: Final[tuple[Table, ...]] = (PANELS, PANEL_TAGS, PANEL_SCORES, SPEECH)

_DATA_TABLES: Final = _REPO_TABLES + _SPEECH_TABLES


def _get_source_row(table: Table, column_name: str, about: str, rights: Rights) -> Row:
    return {
        "table_name": table.name,
        "column_name": column_name,
        "about": about,
        "source": rights.source,
        "credit": rights.credit or None,
        "rights": rights.rights,
        "release": rights.release.value,
        "why": rights.why or None,
    }


def _get_source_rows(tables: Sequence[Table]) -> list[Row]:
    rows: list[Row] = []
    for table in tables:
        rows.append(_get_source_row(table, WHOLE_TABLE, table.about, table.rights))
        rows.extend(
            _get_source_row(table, column.name, column.about, column.rights)
            for column in table.columns
            if column.rights is not None
        )
    return rows


_SOURCES: Final = Table(
    name="sources",
    about="Where a table of this file came from, and whether it may be released",
    columns=(
        Column("table_name", "The table"),
        Column("column_name", "A column with rights of its own, or * for the rest of the table"),
        Column("about", "What one row of the table is, or what the column holds"),
        Column("source", "What it was made from"),
        Column("credit", "Who is to be credited; empty for our own work", is_optional=True),
        Column("rights", "Whose it is"),
        Column("release", "public or private"),
        Column("why", "Why it is private", is_optional=True),
    ),
    key=("table_name", "column_name"),
    rights=Rights(
        source="barks_fantagraphics.data_export",
        credit="",
        rights="Our own work",
        release=Release.PUBLIC,
    ),
    get_rows=list,
)

# Every name a table of the export has, whichever file it is in.
TABLE_NAMES: Final = frozenset({table.name for table in _DATA_TABLES} | {_SOURCES.name})


def _get_public_part(table: Table) -> Table:
    """Return a public table without its private columns, and what refers to private tables."""
    columns = tuple(
        column
        for column in table.columns
        if column.rights is None or column.rights.release == Release.PUBLIC
    )
    names = [column.name for column in columns]
    public_tables = {other.name for other in _DATA_TABLES if other.rights.release == Release.PUBLIC}
    return replace(
        table,
        columns=columns,
        references=tuple(ref for ref in table.references if ref.table in public_tables),
        get_rows=lambda: [{name: row[name] for name in names} for row in table.get_rows()],
    )


def get_tables(release: Release, *, with_speech: bool = False) -> tuple[Table, ...]:
    """Return the tables of one of the two files, each after the ones it refers to.

    Args:
        release: Which file: the private one has everything, and the public one only the
            tables and columns that are marked public.
        with_speech: Whether to add the panels and the speech, which are not in the repo.

    Returns:
        The tables, `sources` last. It lists only what is in the same file.

    """
    data_tables = _DATA_TABLES if with_speech else _REPO_TABLES
    if release == Release.PUBLIC:
        data_tables = tuple(
            _get_public_part(table)
            for table in data_tables
            if table.rights.release == Release.PUBLIC
        )
    listed = (*data_tables, _SOURCES)
    return (*data_tables, replace(_SOURCES, get_rows=lambda: _get_source_rows(listed)))

"""Every table of the export, and the `sources` table, which is made from their rights."""

from __future__ import annotations

from typing import Final

from .schema import Column, Release, Rights, Row, Table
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

# What `column_name` says on the row that is for the table.
WHOLE_TABLE: Final = "*"

# Each table comes after the ones it refers to.
_DATA_TABLES: Final[tuple[Table, ...]] = (
    ISSUES,
    TITLES,
    COVERS,
    BIBLIOGRAPHY_TABLE,
    PAYMENTS,
    VOLUMES,
    VOLUME_TITLES,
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


def _get_source_rows() -> list[Row]:
    rows: list[Row] = []
    for table in TABLES:
        rows.append(_get_source_row(table, WHOLE_TABLE, table.about, table.rights))
        rows.extend(
            _get_source_row(table, column.name, column.about, column.rights)
            for column in table.columns
            if column.rights is not None
        )
    return rows


SOURCES: Final = Table(
    name="sources",
    about="Where a table came from, and whether it may be released",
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
    get_rows=_get_source_rows,
)

TABLES: Final[tuple[Table, ...]] = (*_DATA_TABLES, SOURCES)

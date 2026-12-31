"""What a table of the export is: its columns, its key, its rows, and its rights."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

type Cell = str | int | float | None
type Row = dict[str, Cell]


class Release(StrEnum):
    """Which files something goes in: ``PUBLIC`` is in both of them."""

    PUBLIC = "public"
    PRIVATE = "private"


class SqlType(StrEnum):
    """The SQLite types the export uses."""

    TEXT = "TEXT"
    INTEGER = "INTEGER"
    REAL = "REAL"


@dataclass(frozen=True, slots=True)
class Rights:
    """Where something came from, and whether it may be released.

    Attributes:
        source: The module or file it comes from, and what that was made from.
        credit: Who is to be credited for it; "" for our own work.
        rights: Whose it is, in a few words.
        release: Which files it goes in.
        why: Why it is private; "" for what is public.

    """

    source: str
    credit: str
    rights: str
    release: Release
    why: str = ""


@dataclass(frozen=True, slots=True)
class Column:
    """One column of a table.

    Attributes:
        name: Its name.
        about: What it holds, in a sentence; it goes in the file, beside the column.
        type: Its SQLite type.
        is_optional: Whether it can be empty, which means unknown or not applicable.
        rights: Its own rights, where they are not those of its table.

    """

    name: str
    about: str
    type: SqlType = SqlType.TEXT
    is_optional: bool = False
    rights: Rights | None = None


@dataclass(frozen=True, slots=True)
class Reference:
    """Columns of a table that hold the key of a row in another.

    Attributes:
        columns: The columns, in the order of the other table's key.
        table: The other table's name.

    """

    columns: tuple[str, ...]
    table: str


@dataclass(frozen=True, slots=True)
class Table:
    """One table of the export.

    Attributes:
        name: Its name.
        about: What one row is, in a sentence.
        columns: Its columns, the key's first.
        key: The columns no two rows agree on.
        rights: Where it came from, and whether it may be released.
        get_rows: Builds its rows, in any order: the writers sort them by the key.
        references: The rows of other tables it points to.

    """

    name: str
    about: str
    columns: tuple[Column, ...]
    key: tuple[str, ...]
    rights: Rights
    get_rows: Callable[[], list[Row]]
    references: tuple[Reference, ...] = ()

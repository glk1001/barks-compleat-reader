"""Write the tables to a SQLite file.

Every table is ``WITHOUT ROWID``. SQLite otherwise numbers the rows in the order they came,
and for the titles that would be their place in the ``Titles`` enum, which must not get out:
it moves when a title is added.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from .schema import Column, Row, Table


class ExportError(Exception):
    """The export would not be right, and was not written."""


def get_sorted_rows(table: Table) -> list[Row]:
    """Return a table's rows in the order of its key.

    Args:
        table: The table.

    Returns:
        Its rows, each with the table's columns in their order.

    Raises:
        ExportError: A row does not have just the columns of the table.

    """
    names = [column.name for column in table.columns]
    rows = table.get_rows()
    for row in rows:
        if row.keys() != set(names):
            msg = f'A row of "{table.name}" has the columns {list(row)}, not {names}.'
            raise ExportError(msg)
    in_order = sorted(rows, key=lambda row: tuple(row[name] for name in table.key))
    return [{name: row[name] for name in names} for row in in_order]


def _get_column_sql(column: Column, *, is_last: bool) -> str:
    not_null = "" if column.is_optional else " NOT NULL"
    return f"    {column.name} {column.type}{not_null}{'' if is_last else ','} -- {column.about}"


def get_create_table_sql(table: Table) -> str:
    """Return the statement that creates a table, with what each column holds beside it.

    SQLite keeps the text as it is, so whoever opens the file can read it there.
    """
    constraints = [f"    PRIMARY KEY ({', '.join(table.key)})"]
    constraints += [
        f"    FOREIGN KEY ({', '.join(reference.columns)}) REFERENCES {reference.table}"
        for reference in table.references
    ]
    lines = [
        f"CREATE TABLE {table.name} ( -- {table.about}",
        *(_get_column_sql(column, is_last=False) for column in table.columns),
        ",\n".join(constraints),
        ") STRICT, WITHOUT ROWID",
    ]
    return "\n".join(lines)


def write_sqlite(tables: Sequence[Table], file: Path) -> dict[str, int]:
    """Write tables to a new SQLite file, in place of any that is there.

    The old file is replaced only by a finished one, so a failed export leaves it alone.

    Args:
        tables: The tables, each after the ones it refers to.
        file: The file; its folder is made if it is missing.

    Returns:
        How many rows each table has, by name.

    Raises:
        ExportError: The rows break a rule of their table: a key twice, a key of nothing in
            another table, or an empty cell where there may be none.

    """
    file.parent.mkdir(parents=True, exist_ok=True)
    unfinished = file.with_name(f"{file.name}.unfinished")
    unfinished.unlink(missing_ok=True)
    counts: dict[str, int] = {}
    try:
        with closing(sqlite3.connect(unfinished)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            for table in tables:
                connection.execute(get_create_table_sql(table))
                rows = get_sorted_rows(table)
                _insert_rows(connection, table, rows)
                counts[table.name] = len(rows)
            connection.commit()
        unfinished.replace(file)
    finally:
        unfinished.unlink(missing_ok=True)
    return counts


def _insert_rows(connection: sqlite3.Connection, table: Table, rows: list[Row]) -> None:
    values = ", ".join(f":{column.name}" for column in table.columns)
    for row in rows:
        try:
            connection.execute(f"INSERT INTO {table.name} VALUES ({values})", row)  # noqa: S608
        except sqlite3.Error as error:
            msg = f'"{table.name}" cannot hold the row {row}: {error}.'
            raise ExportError(msg) from error

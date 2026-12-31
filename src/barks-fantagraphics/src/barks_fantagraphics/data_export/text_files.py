"""Write the tables of a SQLite file as JSON and as CSV, a file for each table.

They are read back from the SQLite file, so the three cannot differ.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING, Final

from .errors import ExportError
from .tables import TABLE_NAMES

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from .schema import Cell, Table

_FORMATS: Final = ("json", "csv")


def check_text_folders(folder: Path) -> None:
    """Check that `json/` and `csv/` in a folder have only files an export makes.

    An export empties the two first: a table that has become private since the last one must
    not stay in the public folder. So nothing else may be in them.

    Args:
        folder: The folder they are in; it and they can be missing.

    Raises:
        ExportError: One of them has some other file.

    """
    for name in _FORMATS:
        ours = {f"{table}.{name}" for table in TABLE_NAMES}
        files = (folder / name).iterdir() if (folder / name).is_dir() else ()
        if others := sorted(file.name for file in files if file.name not in ours):
            msg = f'No export makes these files in "{folder / name}": {", ".join(others)}.'
            raise ExportError(msg)


def _empty_folder(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in TABLE_NAMES:
        (folder / f"{name}.{folder.name}").unlink(missing_ok=True)


def _write_json(file: Path, names: list[str], rows: list[tuple[Cell, ...]]) -> None:
    lines = (
        json.dumps(dict(zip(names, row, strict=True)), ensure_ascii=False, allow_nan=False)
        for row in rows
    )
    file.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8", newline="\n")


def _write_csv(file: Path, names: list[str], rows: list[tuple[Cell, ...]]) -> None:
    with file.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(names)
        writer.writerows(rows)


def write_json_and_csv(sqlite_file: Path, tables: Sequence[Table]) -> None:
    """Write each table of a SQLite file to `json/` and `csv/` beside it.

    An unknown is null in the JSON and an empty cell in the CSV. An earlier export's files
    go first (`check_text_folders`).

    Args:
        sqlite_file: The file to read.
        tables: Its tables.

    """
    folders = {name: sqlite_file.parent / name for name in _FORMATS}
    for folder in folders.values():
        _empty_folder(folder)
    with closing(sqlite3.connect(sqlite_file)) as connection:
        for table in tables:
            names = [column.name for column in table.columns]
            query = (
                f"SELECT {', '.join(names)} FROM {table.name} "  # noqa: S608
                f"ORDER BY {', '.join(table.key)}"
            )
            rows = connection.execute(query).fetchall()
            _write_json(folders["json"] / f"{table.name}.json", names, rows)
            _write_csv(folders["csv"] / f"{table.name}.csv", names, rows)

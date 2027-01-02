"""The file a wall of pictures comes in: its table, and the tiles the table names. Kivy-free.

A wall (the sound effects', the characters', the signs', the splashes', the silhouettes', the
irregular panels') is one zip in Reader Files. Its table is JSON, a row for each tile in the order
the wall shows them, and the tiles are pictures encrypted as the panels zip's are. What a row says
is the wall's own affair, but that it has the story its picture is from, which is written by its
title and not its number.
``scripts/wall_zip.py`` writes the file, and nothing here changes it.
"""

from __future__ import annotations

import json
import zipfile
import zlib
from dataclasses import asdict
from typing import TYPE_CHECKING, Any, ClassVar, Final, Protocol

from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from dataclasses import Field
    from pathlib import Path

WALL_TABLE: Final = "tiles.json"
TILES_DIR: Final = "tiles"


class WallFileError(ValueError):
    """A wall's file is not one that can be read."""


class TableRow(Protocol):
    """A tile as a wall's table has it: a dataclass, with the story its picture is from."""

    __dataclass_fields__: ClassVar[dict[str, Field[Any]]]

    @property
    def title(self) -> Titles:
        """The story."""


def table_to_json(tiles: Iterable[TableRow]) -> str:
    """Return a wall's table as its file has it.

    Args:
        tiles: The tiles, in the order the wall shows them.

    """
    rows = [{**asdict(tile), "title": ENUM_TO_STR_TITLE[tile.title]} for tile in tiles]
    return json.dumps(rows, indent=1) + "\n"


def table_from_json[Tile](text: str, make_tile: Callable[..., Tile]) -> tuple[Tile, ...]:
    """Read a wall's table.

    Args:
        text: The table, as ``table_to_json`` writes it.
        make_tile: Makes a tile of a row, whose fields it is called with.

    Returns:
        The tiles, in the order the wall shows them.

    Raises:
        WallFileError: The text is not such a table, or has a title there is not.

    """
    try:
        rows = json.loads(text)
        return tuple(make_tile(**{**row, "title": STR_TITLE_TO_ENUM[row["title"]]}) for row in rows)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        msg = f"Not a wall's table: {exc!r}."
        raise WallFileError(msg) from exc


def read_table[Tile](file: Path, make_tile: Callable[..., Tile]) -> tuple[Tile, ...]:
    """Read the tiles from a wall's file.

    Args:
        file: The file.
        make_tile: Makes a tile of a row, whose fields it is called with.

    Returns:
        The tiles, in the order the wall shows them.

    Raises:
        WallFileError: The file cannot be read, or has no table that can.

    """
    try:
        with zipfile.ZipFile(file) as opened:
            text = opened.read(WALL_TABLE).decode("utf-8")
    except (
        OSError,
        KeyError,
        UnicodeDecodeError,
        zipfile.BadZipFile,
        # What `zipfile` lets by when a member is damaged, cut short, encrypted, or packed in
        # a way it does not know (`NotImplementedError`, a RuntimeError).
        zlib.error,
        EOFError,
        RuntimeError,
    ) as exc:
        msg = f'Cannot read the wall in "{file}": {exc}.'
        raise WallFileError(msg) from exc
    return table_from_json(text, make_tile)

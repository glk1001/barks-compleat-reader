"""Writing the file the app reads a wall of pictures from (``core/wall_file.py``)."""

from __future__ import annotations

import zipfile
from typing import TYPE_CHECKING, Final, Protocol

from barks_reader.core.wall_file import WALL_TABLE, TableRow, table_to_json
from cryptography.fernet import Fernet

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

# The environment's name for the key, which the panels zip's pictures are encrypted with.
KEY_VARIABLE: Final = "BARKS_ZIPS_KEY"


class PicturedRow(TableRow, Protocol):
    """A row of a wall's table, with the name its picture has in the file."""

    @property
    def image(self) -> str:
        """The name."""


def write_wall_file(
    wall_file: Path, table: Sequence[PicturedRow], picture: Callable[[str], bytes], key: str
) -> None:
    """Write a wall's file, its pictures encrypted.

    Args:
        wall_file: The file. One already there is replaced only when the new one is whole.
        table: The tiles, in order.
        picture: Returns the content of a picture the table names.
        key: The key the panels zip's pictures are encrypted with.

    """
    fernet = Fernet(key)
    part = wall_file.with_suffix(".part")
    # An encrypted picture is base64, a third longer than it was: deflating takes that off.
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(WALL_TABLE, table_to_json(table))
        # Two tiles may have been given one picture by hand.
        for image in sorted({tile.image for tile in table}):
            archive.writestr(image, fernet.encrypt(picture(image)))
    part.replace(wall_file)

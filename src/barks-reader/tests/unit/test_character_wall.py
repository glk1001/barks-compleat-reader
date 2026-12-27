"""Tests for the wall of characters: the reading of its tiles."""

from __future__ import annotations

import zipfile
from typing import TYPE_CHECKING

from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.character_wall import CharacterTile, read_characters
from barks_reader.core.wall_file import WALL_TABLE, table_to_json

if TYPE_CHECKING:
    from pathlib import Path


def test_the_wall_is_read_from_its_file(tmp_path: Path) -> None:
    tiles = (
        CharacterTile(
            name="Professor Mollicule",
            stories=1,
            title=Titles.LOST_IN_THE_ANDES,
            page="7",
            volume=7,
            fanta_page="042",
            panel=3,
            image="tiles/professor-mollicule.jpg",
            aspect=1.1,
        ),
        CharacterTile("Donald", 0, Titles.IF_THE_HAT_FITS, None, 7, "112", 1, "tiles/d.jpg", 1.0),
    )
    file = tmp_path / "Characters.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))

    assert read_characters(file) == tiles

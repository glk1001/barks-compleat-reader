"""The wall of characters: its tiles, and the file in Reader Files they come in. Kivy-free.

A tile is one character Barks drew, with a picture of them cut from a panel. The wall is one
zip, as ``wall_file.py`` has it. ``scripts/generate_character_tiles.py`` makes it, and
nothing here changes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .wall_file import read_table

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles


@dataclass(frozen=True, slots=True)
class CharacterTile:
    """One character's place on the wall.

    Attributes:
        name: The character's tag, or for Donald, Scrooge and the nephews, who have none,
            the name the wall gives them.
        stories: How many stories are tagged with the character: 0 for one with no tag.
        title: The story the picture is from.
        page: The page of the story it is on, to offer when the story is opened; None for
            a one-pager.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file.
        aspect: The picture's width over its height.

    """

    name: str
    stories: int
    title: Titles
    page: str | None
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float


def read_characters(file: Path) -> tuple[CharacterTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_characters_file`` gives it.

    Returns:
        The tiles, in the order the wall opens in.

    Raises:
        WallFileError: The file cannot be read, or has no table that can.

    """
    return read_table(file, CharacterTile)

"""The wall of signs and headlines: its tiles, and the file they come in. Kivy-free.

A tile is something Barks lettered in a scene for his ducks to read, a shop's sign or a
newspaper's headline, with a picture of it cut from its panel. The wall is one zip, as
``wall_file.py`` has it. ``scripts/generate_sign_tiles.py`` makes it, and nothing here
changes it.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .reader_consts_and_types import SIGNS_NODE_TEXT
from .reader_formatter import get_display_title_str
from .wall import Wall, WallCaption, WallOrder
from .wall_file import WallFileError, read_table

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles

# What a sign may be, in the order the wall goes through them.
SIGN_KINDS: Final = (
    "Shops and businesses",
    "For sale",
    "Warnings and notices",
    "Newspapers",
    "Books and diplomas",
    "Posters and shows",
    "Letters and notes",
    "Labels and patents",
    "Places and signposts",
    "The McDucks and the Beagle Boys",
)
# The most of a sign's words that are said beside its panel, which has them all.
_WORDS_LENGTH: Final = 60
# Ornaments Barks lettered that the app's font has not got, and would draw as boxes.
_NOT_IN_THE_FONT: Final = str.maketrans("", "", "☆◇")


@dataclass(frozen=True, slots=True)
class SignTile:
    """One sign's place on the wall.

    Attributes:
        name: Its words, all of them, on one line.
        kind: What it is, one of ``SIGN_KINDS``.
        title: The story it is in.
        page: The page of the story it is on, to offer when the story is opened; None for
            a one-pager.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file.
        aspect: The picture's width over its height.

    """

    name: str
    kind: str
    title: Titles
    page: str | None
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float


def sign_caption(tile: SignTile) -> WallCaption:
    """Return what is said of a tile: the sign's words, what kind it is, and its story.

    A long letter or price list is cut short, at a word, as its panel is beside them.
    """
    year = BARKS_TITLE_INFO[tile.title].submitted_year
    return WallCaption(
        name=textwrap.shorten(
            tile.name.translate(_NOT_IN_THE_FONT), _WORDS_LENGTH, placeholder="…"
        ),
        count=tile.kind,
        story=f"{get_display_title_str(tile.title)}, {year}",
    )


def read_sign_wall(file: Path) -> tuple[SignTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_signs_file`` gives it.

    Returns:
        The tiles, in the order the wall opens in: by the year of the story.

    Raises:
        WallFileError: The file cannot be read, or has no table that can, or has a kind
            there is not: it was made for another version of the app.

    """
    tiles = read_table(file, SignTile)
    if unknown := sorted({tile.kind for tile in tiles} - set(SIGN_KINDS)):
        msg = f'"{file}" has signs of no known kind: {", ".join(unknown)}.'
        raise WallFileError(msg)
    return tiles


def _place_of_kind(tile: SignTile) -> int:
    return SIGN_KINDS.index(tile.kind)


BY_YEAR: WallOrder[SignTile] = WallOrder("By year")
# Those of a kind stay by year.
BY_KIND = WallOrder("By kind", key=_place_of_kind)

# Between the sound effects' and the characters': a sign is read, but has a scene about it.
SIGNS_WALL: Wall[SignTile] = Wall(
    title=SIGNS_NODE_TEXT,
    rows_across=4.8,
    orders=(BY_YEAR, BY_KIND),
    read=read_sign_wall,
    caption=sign_caption,
)

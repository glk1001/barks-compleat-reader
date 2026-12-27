"""The wall of sound effects: its tiles, and the file in Reader Files they come in. Kivy-free.

A tile is one word Barks lettered as a noise, with a picture of it cut from a page. The
wall is one zip, as ``wall_file.py`` has it. ``scripts/generate_sound_effect_tiles.py`` makes
it, and nothing here changes it.
"""
# cspell:ignore BAWOOM

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .reader_consts_and_types import SOUND_EFFECTS_NODE_TEXT
from .reader_formatter import get_display_title_str
from .wall import Wall, WallCaption, WallOrder
from .wall_file import read_table

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles


@dataclass(frozen=True, slots=True)
class SoundEffectTile:
    """One word's place on the wall.

    Attributes:
        word: The word, in capitals, with no letter more than twice running.
        count: How many sound effects in all the stories it is in.
        also: The words with no tile of their own that are in this one's picture.
        title: The story the picture is from.
        page: The page of the story it is on, to offer when the story is opened; None for
            a one-pager.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file.
        aspect: The picture's width over its height.

    """

    word: str
    count: int
    also: tuple[str, ...]
    title: Titles
    page: str | None
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float

    @property
    def name(self) -> str:
        """The word, as any wall's tile is named."""
        return self.word


def tile_caption(tile: SoundEffectTile) -> WallCaption:
    """Return what is said of a tile, with the words that are named by its picture alone."""
    times = {1: "once", 2: "twice"}.get(tile.count, f"{tile.count} times")
    *others, last = tile.also or ("",)
    also = f"{', '.join(others)} and {last}" if others else last
    year = BARKS_TITLE_INFO[tile.title].submitted_year
    return WallCaption(
        name=tile.word,
        count=f"lettered {times}{', here with ' if also else ''}{also}",
        story=f"{get_display_title_str(tile.title)}, {year}",
    )


def _tile(*, also: Iterable[str], **fields: Any) -> SoundEffectTile:  # noqa: ANN401
    return SoundEffectTile(also=tuple(also), **fields)


def read_wall(file: Path) -> tuple[SoundEffectTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_sound_effects_file`` gives it.

    Returns:
        The tiles, in the order the wall shows them.

    Raises:
        WallFileError: The file cannot be read, or has no table that can.

    """
    return read_table(file, _tile)


def _filing(tile: SoundEffectTile) -> tuple[str, str]:
    """By the alphabet a hyphen counts for nothing, so that BA-WOOM is beside BAWOOM."""
    return tile.word.replace("-", ""), tile.word


MOST_USED: WallOrder[SoundEffectTile] = WallOrder("Most used")
A_TO_Z = WallOrder("A to Z", key=_filing)

# At this height of row a comic page has some 38 tiles.
SOUND_EFFECTS_WALL = Wall(
    title=SOUND_EFFECTS_NODE_TEXT,
    rows_across=6.1,
    orders=(MOST_USED, A_TO_Z),
    read=read_wall,
    caption=tile_caption,
)

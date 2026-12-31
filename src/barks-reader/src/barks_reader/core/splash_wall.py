"""The wall of splash pages: its tiles, and the file they come in. Kivy-free.

A tile is a splash worth hanging on a wall, picked by eye: the big panel, whole, with the
corners it gave up left dark. The wall is one zip, as ``wall_file.py`` has it.
``scripts/generate_splash_tiles.py`` makes it from the picks in ``scripts/splash_choices.txt``,
and nothing here changes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_tags import BARKS_TAGGED_PAGES, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .reader_consts_and_types import SPLASHES_NODE_TEXT
from .reader_formatter import get_display_title_str
from .wall import Wall, WallCaption, WallOrder
from .wall_file import WallFileError, read_table

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles

# What is said of each kind of splash, in the order the wall goes through them.
_KIND_NAMES: Final = {
    Tags.SPLASH_FULL: "Full splash",
    Tags.SPLASH_CUT: "Cut splash",
    Tags.SPLASH_TITLE: "Title splash",
}
_KINDS: Final = tuple(_KIND_NAMES)


@dataclass(frozen=True, slots=True)
class SplashTile:
    """One splash's place on the wall.

    Attributes:
        title: The story it is in.
        page: The page of the story it is on, to offer when the story is opened.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file.
        aspect: The picture's width over its height.

    """

    title: Titles
    page: str
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float

    @property
    def name(self) -> str:
        """The story and the page: a story may have several splashes on the wall."""
        return f"{ENUM_TO_STR_TITLE[self.title]}, page {self.page}"


def get_kind_of_splash(tile: SplashTile) -> Tags | None:
    """Return the tag of a tile's kind of splash, or None if its page is not tagged as one."""
    for kind in _KINDS:
        if tile.page in BARKS_TAGGED_PAGES.get((kind, tile.title), ()):
            return kind
    return None


def splash_caption(tile: SplashTile) -> WallCaption:
    """Return what is said of a tile: its story, what kind of splash it is, and its page."""
    kind = get_kind_of_splash(tile)
    return WallCaption(
        name=get_display_title_str(tile.title),
        count="" if kind is None else _KIND_NAMES[kind],
        story=f"Page {tile.page}, {BARKS_TITLE_INFO[tile.title].submitted_year}",
    )


def read_splash_wall(file: Path) -> tuple[SplashTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_splashes_file`` gives it.

    Returns:
        The tiles, in the order the wall opens in: by the year of the story.

    Raises:
        WallFileError: The file cannot be read, or has no table that can, or has a page that
            is not tagged as a splash: it was made for another version of the app.

    """
    tiles = read_table(file, SplashTile)
    if strays := [tile.name for tile in tiles if get_kind_of_splash(tile) is None]:
        msg = f'"{file}" has pages that are no splash: {"; ".join(strays)}.'
        raise WallFileError(msg)
    return tiles


def _place_of_kind(tile: SplashTile) -> int:
    kind = get_kind_of_splash(tile)
    return len(_KINDS) if kind is None else _KINDS.index(kind)


BY_YEAR: WallOrder[SplashTile] = WallOrder("By year")
# Those of a kind stay by year.
BY_KIND = WallOrder("By kind", key=_place_of_kind)

# The largest tiles of any wall: these are whole panels, of half a page and more.
SPLASH_WALL: Wall[SplashTile] = Wall(
    title=SPLASHES_NODE_TEXT,
    rows_across=2.4,
    orders=(BY_YEAR, BY_KIND),
    read=read_splash_wall,
    caption=splash_caption,
)

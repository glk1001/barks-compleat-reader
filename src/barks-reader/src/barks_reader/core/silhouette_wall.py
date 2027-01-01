"""The wall of silhouettes: its tiles, and the file they come in. Kivy-free.

A tile is a panel Barks drew in silhouette, whole, picked by eye. The wall is one zip, as
``wall_file.py`` has it. ``scripts/generate_silhouette_tiles.py`` makes it from the picks in
``scripts/silhouette_choices.txt``, and nothing here changes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .reader_consts_and_types import SILHOUETTES_NODE_TEXT
from .reader_formatter import get_display_title_str
from .wall import Wall, WallCaption, WallOrder
from .wall_file import WallFileError, read_table

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles

# What a silhouette may be, in the order the wall goes through them. In a classic the
# silhouette is the point of the picture.
SILHOUETTE_KINDS: Final = ("Classic", "Light and dark", "Far off", "Scenery")


@dataclass(frozen=True, slots=True)
class SilhouetteTile:
    """One silhouette's place on the wall.

    Attributes:
        title: The story it is in.
        page: The page of the story it is on, to offer when the story is opened; None for
            a one-pager.
        kind: What kind of silhouette it is, one of ``SILHOUETTE_KINDS``.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file.
        aspect: The picture's width over its height.

    """

    title: Titles
    page: str | None
    kind: str
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float

    @property
    def name(self) -> str:
        """The story, the page and the panel: a page may have several on the wall."""
        page = "" if self.page is None else f"page {self.page}, "
        return f"{ENUM_TO_STR_TITLE[self.title]}, {page}panel {self.panel}"


def silhouette_caption(tile: SilhouetteTile) -> WallCaption:
    """Return what is said of a tile: its story, what kind of silhouette it is, and its page."""
    year = str(BARKS_TITLE_INFO[tile.title].submitted_year)
    return WallCaption(
        name=get_display_title_str(tile.title),
        count=tile.kind,
        story=year if tile.page is None else f"Page {tile.page}, {year}",
    )


def read_silhouette_wall(file: Path) -> tuple[SilhouetteTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_silhouettes_file`` gives it.

    Returns:
        The tiles, in the order the wall opens in: by the year of the story.

    Raises:
        WallFileError: The file cannot be read, or has no table that can, or has a kind
            there is not: it was made for another version of the app.

    """
    tiles = read_table(file, SilhouetteTile)
    if unknown := sorted({tile.kind for tile in tiles} - set(SILHOUETTE_KINDS)):
        msg = f'"{file}" has silhouettes of no known kind: {", ".join(unknown)}.'
        raise WallFileError(msg)
    return tiles


def _place_of_kind(tile: SilhouetteTile) -> int:
    return SILHOUETTE_KINDS.index(tile.kind)


BY_YEAR: WallOrder[SilhouetteTile] = WallOrder("By year")
# Those of a kind stay by year.
BY_KIND = WallOrder("By kind", key=_place_of_kind)

# Whole panels, as the splashes are, but ordinary ones: some four of them go across a page.
SILHOUETTE_WALL: Wall[SilhouetteTile] = Wall(
    title=SILHOUETTES_NODE_TEXT,
    rows_across=5.6,
    orders=(BY_YEAR, BY_KIND),
    read=read_silhouette_wall,
    caption=silhouette_caption,
)

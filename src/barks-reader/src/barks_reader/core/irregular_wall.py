"""The wall of irregular panels: its tiles, and the file they come in. Kivy-free.

A tile is a panel Barks drew in some other shape than a rectangle, picked by eye. The wall is one
zip, as ``wall_file.py`` has it. Its tiles have shapes, which ``wall_shapes.py`` draws by.
``scripts/generate_irregular_tiles.py`` makes the file from the picks in
``scripts/irregular_choices.txt``, and nothing here changes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .reader_consts_and_types import IRREGULAR_PANELS_NODE_TEXT
from .reader_formatter import get_display_title_str
from .wall import Wall, WallCaption, WallOrder
from .wall_file import WallFileError, read_table
from .wall_shapes import Shape, WallShapes

if TYPE_CHECKING:
    from pathlib import Path

# What shape a panel may be, in the order the wall goes through them. An inset is a large panel
# with a smaller one set into a corner of it, however that corner is cut; a stepped one has
# square corners too, and no panel set into it.
IRREGULAR_KINDS: Final = ("Slanted", "Zigzag", "Inset", "Stepped", "Round")

# The slate the panels hang on. A panel with black art at its edge would melt into the other
# walls' ground, and its shape with it.
IRREGULAR_GROUND: Final = "#3c4a56"

# The rocket bomb, which is marked out from the rest: its story, page and panel. Irregular panels
# before it keep to their row, or trade a corner with the next; none drives down between those
# below (docs/plans/irregular-panels-wall.md).
_FIRST_OUT_OF_THE_GRID: Final = (Titles.DONALD_MINES_HIS_OWN_BUSINESS, "9", 6)
_FIRST_OUT_OF_THE_GRID_TEXT: Final = ("The first panel to break", "right out of the grid")


@dataclass(frozen=True, slots=True)
class IrregularTile:
    """One irregular panel's place on the wall.

    Attributes:
        title: The story it is in.
        page: The page of the story it is on, to offer when the story is opened; None for
            a one-pager.
        kind: What shape it is, one of ``IRREGULAR_KINDS``.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file. It is the rectangle round the panel, with
            what its neighbors have there.
        aspect: The picture's width over its height.
        shape: The panel's shape, as parts of its page.

    """

    title: Titles
    page: str | None
    kind: str
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float
    shape: Shape

    @property
    def name(self) -> str:
        """The story, the page and the panel: a page may have several on the wall."""
        page = "" if self.page is None else f"page {self.page}, "
        return f"{ENUM_TO_STR_TITLE[self.title]}, {page}panel {self.panel}"


def _is_first_out_of_the_grid(tile: IrregularTile) -> bool:
    return (tile.title, tile.page, tile.panel) == _FIRST_OUT_OF_THE_GRID


def irregular_note(tile: IrregularTile) -> str | None:
    """Return what is written at a tile on the wall, which is so for the rocket bomb alone."""
    return "\n".join(_FIRST_OUT_OF_THE_GRID_TEXT) if _is_first_out_of_the_grid(tile) else None


def irregular_caption(tile: IrregularTile) -> WallCaption:
    """Return what is said of a tile: its story, what shape it is, and its page."""
    year = str(BARKS_TITLE_INFO[tile.title].submitted_year)
    place = year if tile.page is None else f"Page {tile.page}, {year}"
    name = get_display_title_str(tile.title)
    if _is_first_out_of_the_grid(tile):
        return WallCaption(name, " ".join(_FIRST_OUT_OF_THE_GRID_TEXT), f"{tile.kind}. {place}")
    return WallCaption(name=name, count=tile.kind, story=place)


def _make_tile(shape: list[list[float]], **fields: Any) -> IrregularTile:  # noqa: ANN401
    """Make a tile of its row in the table, where its shape is in lists."""
    return IrregularTile(shape=tuple((x, y) for x, y in shape), **fields)


def read_irregular_wall(file: Path) -> tuple[IrregularTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_irregular_panels_file`` gives it.

    Returns:
        The tiles, in the order the wall opens in: by the year of the story.

    Raises:
        WallFileError: The file cannot be read, or has no table that can, or has a kind
            there is not: it was made for another version of the app.

    """
    tiles = read_table(file, _make_tile)
    if unknown := sorted({tile.kind for tile in tiles} - set(IRREGULAR_KINDS)):
        msg = f'"{file}" has irregular panels of no known kind: {", ".join(unknown)}.'
        raise WallFileError(msg)
    return tiles


def _place_of_kind(tile: IrregularTile) -> int:
    return IRREGULAR_KINDS.index(tile.kind)


BY_YEAR: WallOrder[IrregularTile] = WallOrder("By year")
# Those of a kind stay by year.
BY_KIND = WallOrder("By kind", key=_place_of_kind)

# The shape is what is looked at, and a small one loses it: some three of them go across a page.
IRREGULAR_WALL: Wall[IrregularTile] = Wall(
    title=IRREGULAR_PANELS_NODE_TEXT,
    rows_across=3.0,
    orders=(BY_YEAR, BY_KIND),
    read=read_irregular_wall,
    caption=irregular_caption,
    ground=IRREGULAR_GROUND,
    shapes=WallShapes(shape_of=lambda tile: tile.shape, note_of=irregular_note),
)

"""What a wall of pictures is: its tiles, their orders, and what is said of each. Kivy-free.

A wall (the sound effects', the characters', the signs', the splashes', the silhouettes', the
irregular panels') is a full-window screen of tiles, each a picture cut from a panel, which opens
the story it is from. The walls look and work alike, so all of that is shared: how the tiles are
laid and where each key goes (``wall_layout.py``), their pictures (``wall_pictures.py``), the
whole panel (``wall_panels.py``), the shapes of tiles that have them (``wall_shapes.py``), the
file they come in (``wall_file.py``) and the screen (``ui/wall_screen.py``). A `Wall` is what is
left: what one wall has that another has not.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

    from barks_fantagraphics.barks_tags import Tags
    from barks_fantagraphics.barks_titles import Titles

    from .wall_shapes import WallShapes

# The near-black that a wall is on, seen between its tiles.
DARK_GROUND: Final = "#141414"


class WallTile(Protocol):
    """A tile of any wall."""

    @property
    def name(self) -> str:
        """What the tile is of, as the log names it: a word, a character, a sign, a page."""

    @property
    def title(self) -> Titles:
        """The story the picture is from."""

    @property
    def page(self) -> str | None:
        """The page of the story to offer when it is opened; None for a one-pager."""

    @property
    def volume(self) -> int:
        """The Fantagraphics volume the picture is in."""

    @property
    def fanta_page(self) -> str:
        """The page of the volume, as its files are named: "042"."""

    @property
    def panel(self) -> int:
        """The panel of that page, from 1."""

    @property
    def image(self) -> str:
        """The picture's name in the wall's file."""

    @property
    def aspect(self) -> float:
        """The picture's width over its height."""


@dataclass(frozen=True, slots=True)
class WallCaption:
    """What is said of the tile in focus: its name, how often it is met, and its story."""

    name: str
    count: str
    story: str


@dataclass(frozen=True, slots=True)
class WallOrder[Tile: WallTile]:
    """An order a wall can be hung in.

    Attributes:
        text: Its name, as the bar's button has it.
        key: What the tiles are sorted by; None for the order of the wall's file.

    """

    text: str
    key: Callable[[Tile], Any] | None = None

    def arrange(self, tiles: Iterable[Tile]) -> tuple[Tile, ...]:
        """Return the tiles in this order.

        Args:
            tiles: The tiles, in the order of the wall's file.

        """
        return tuple(tiles if self.key is None else sorted(tiles, key=self.key))


def _no_tag(_tile: WallTile) -> Tags | None:
    return None


@dataclass(frozen=True, slots=True)
class Wall[Tile: WallTile]:
    """One wall.

    Attributes:
        title: The title in its screen's bar, which is its row in the tree.
        rows_across: How many rows' height the wall is wide, which is how large its tiles are:
            the more, the smaller.
        orders: The orders it can be hung in. It opens in the first, and a button in the bar
            gives the next.
        read: Reads its tiles from its file, or raises `WallFileError`.
        caption: Returns what is said of a tile.
        tag_of: Returns the tag whose stories a tile stands for: a button beside what is said
            of such a tile goes to their list in the tree. None where there is no list to go
            to, as on a wall of anything but tags.
        ground: What color the wall is on, as "#141414".
        shapes: The shapes of its tiles, where they are not rectangles. Such a wall has a button
            that shows their neighbors, and beside it the whole page with the panel lit.

    """

    title: str
    rows_across: float
    orders: tuple[WallOrder[Tile], ...]
    read: Callable[[Path], tuple[Tile, ...]]
    caption: Callable[[Tile], WallCaption]
    tag_of: Callable[[Tile], Tags | None] = _no_tag
    ground: str = DARK_GROUND
    shapes: WallShapes | None = None

    @property
    def log_name(self) -> str:
        """What its log lines begin with: "Sound effects"."""
        return self.title.capitalize()

    def order_after(self, order: WallOrder[Tile]) -> WallOrder[Tile]:
        """Return the order the bar's button gives next; with only one, that one."""
        return self.orders[(self.orders.index(order) + 1) % len(self.orders)]

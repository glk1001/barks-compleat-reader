"""A wall of pictures as it is drawn: a scroll pane packed with its tiles.

Where each tile goes is ``core.wall_layout``'s. A wall is some eighteen pages long,
so only the rows in view and a few either side of them are there as widgets, with their
pictures: the rest are made as the reader comes near, and let go as the reader leaves.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_kivy_ui.scrolling import ReaderScrollView
from kivy.animation import Animation
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.widget import Widget

from barks_reader.core.nav_focus import log_nav_focus
from barks_reader.core.wall_pictures import WallPictureLoader, WantedPicture

from .adapters import KivyClockScheduler
from .panel_texture_loader import pil_to_texture

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from PIL import Image

    from barks_reader.core.wall import WallTile
    from barks_reader.core.wall_layout import TileBox, WallLayout

# Between the tiles and the scroll bar, which is drawn over the pane's right edge.
_BAR_GAP = 4  # dp
# The rows kept ready above the view and below it.
_ROWS_READY = 8
# How much of the next row is left showing past the one in focus, to say there is more.
_PEEK = 0.35
_SCROLL_SECS = 0.2

# A tile before its picture comes: a brick a little lighter than the page's ground.
_BRICK_COLOR = (0.13, 0.13, 0.13, 1.0)
# The frame is the comics' own yellow, not the theme's paler ring: it has to stand out from
# pictures of every color. The black line inside it does that where the drawing is yellow.
_FRAME_COLOR = (1.0, 0.82, 0.0, 1.0)
_FRAME_EDGE_COLOR = (0.0, 0.0, 0.0, 1.0)
_FRAME_WIDTH = 5  # dp
_FRAME_GROUP = "wall_focus"


class WallTileButton(ButtonBehavior, Widget):
    """One tile: its picture, all of it a button.

    Args:
        name: What it is of.
        box: Where it is on the wall.
        wall_height: How tall the wall is: a widget's place is counted from its foot.

    """

    # What the log's focus line and a GUI test's tap name the tile by.
    text = StringProperty()

    def __init__(self, name: str, box: TileBox, wall_height: int) -> None:
        super().__init__(
            size_hint=(None, None),
            size=(box.width, box.height),
            pos=(box.left, wall_height - box.top - box.height),
        )
        self.text = name
        canvas = self.canvas
        assert canvas is not None  # Kivy sets it in Widget.__init__.
        with canvas:
            self._color = Color(*_BRICK_COLOR)
            self._picture = Rectangle(pos=self.pos, size=self.size)
        self.has_picture = False

    def put_up(self, picture: Image.Image | None) -> None:
        """Show the tile's picture; None leaves the bare brick, and it is not asked for again."""
        self.has_picture = True
        if picture is not None:
            self._color.rgba = (1, 1, 1, 1)
            self._picture.texture = pil_to_texture(picture)

    def frame(self, *, is_on: bool) -> None:
        """Put the frame of the tile in focus on, inside the tile's edges, or take it off."""
        canvas = self.canvas
        assert canvas is not None
        canvas.after.remove_group(_FRAME_GROUP)
        if not is_on:
            return
        with canvas.after:
            wide = dp(_FRAME_WIDTH)
            for color, width, inset in (
                (_FRAME_EDGE_COLOR, dp(1), wide + dp(0.5)),
                (_FRAME_COLOR, wide, wide / 2),
            ):
                left, right = self.x + inset, self.right - inset
                foot, top = self.y + inset, self.top - inset
                Color(*color, group=_FRAME_GROUP)
                Line(
                    points=(left, foot, left, top, right, top, right, foot),
                    close=True,
                    width=width / 2,
                    joint="miter",
                    group=_FRAME_GROUP,
                )


class WallView(ReaderScrollView):
    """The scroll pane the wall is in."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._wall = Widget(size_hint=(None, None))
        self.add_widget(self._wall)
        self._loader = WallPictureLoader(KivyClockScheduler(), self._on_picture)
        self._tiles: tuple[WallTile, ...] = ()
        self._file: Path | None = None
        self._layout: WallLayout | None = None
        self._on_tile: Callable[[int], None] = lambda _index: None
        self._on_up: Callable[[], None] | None = None
        # The tiles there are widgets for, by their place on the wall.
        self._shown: dict[int, WallTileButton] = {}
        self._focus: int | None = None
        # The tile whose row is kept ready though the view is still on its way to it.
        self._going_to: int | None = None
        # The scroll on its way to the tile in focus.
        self._scroll: Animation | None = None
        self.bind(scroll_y=self._fill, height=self._fill)

    @property
    def room(self) -> int:
        """How wide the wall can be, clear of the scroll bar."""
        return max(int(self.width - self.bar_width - dp(_BAR_GAP)), 0)

    @property
    def shown(self) -> dict[int, WallTileButton]:
        """The tiles there are widgets for, by their place on the wall."""
        return self._shown

    def hang(
        self,
        file: Path,
        tiles: tuple[WallTile, ...],
        layout: WallLayout,
        on_tile: Callable[[int], None],
        on_up: Callable[[], None],
    ) -> None:
        """Hang the wall, in place of any there.

        Args:
            file: The wall's file, with the tiles' pictures.
            tiles: The tiles.
            layout: Where each goes.
            on_tile: Called with a tile's place on the wall when it is tapped.
            on_up: Called once, when every tile in view has its picture.

        """
        self.clear()
        self._file, self._tiles, self._layout = file, tiles, layout
        self._on_tile, self._on_up = on_tile, on_up
        self._wall.size = (layout.width, layout.height)

    def clear(self) -> None:
        """Take the wall down, and let its pictures go."""
        self._stop_scrolling()
        self._loader.cancel()
        self._wall.clear_widgets()
        self._shown = {}
        self._layout = None
        self._focus = self._going_to = None
        self._on_up = None

    def focus_tile(self, index: int | None) -> None:
        """Put the frame on a tile, whose row `bring_into_view` has made; None takes it off."""
        if self._focus is not None and (tile := self._shown.get(self._focus)) is not None:
            tile.frame(is_on=False)
        self._focus = index
        if index is not None and index in self._shown:
            self._shown[index].frame(is_on=True)
            log_nav_focus(self._shown[index])

    def bring_into_view(self, index: int, *, at_once: bool = False) -> None:
        """Scroll until all of a tile's row is in view, with a little of the row past it.

        Smoothly, unless the last step's scroll is still running: a key is being held,
        and the view would fall behind the tile in focus.

        Args:
            index: The tile's place on the wall.
            at_once: Go straight there, and with its row in the middle.

        """
        layout = self._layout
        if layout is None:
            return
        is_held = self._scroll is not None
        self._stop_scrolling()
        row = layout.rows[layout.row_of(index)]
        past = layout.height - self.height  # how far the wall can scroll
        view_top = self._view_top()
        if at_once:
            wanted = row.top - (self.height - row.height) / 2
        else:
            peek = row.height * _PEEK
            wanted = min(max(view_top, row.top + row.height + peek - self.height), row.top - peek)
        wanted = min(max(wanted, 0), max(past, 0))
        self._going_to = index
        scroll_y = 1.0 if past <= 0 else 1.0 - wanted / past
        if at_once or is_held or wanted == view_top:
            self.scroll_y = scroll_y
        else:
            self._scroll = Animation(scroll_y=scroll_y, d=_SCROLL_SECS, t="out_quad")
            self._scroll.bind(on_complete=self._stop_scrolling)
            self._scroll.start(self)
        self._fill()

    def _stop_scrolling(self, *_args: object) -> None:
        scroll, self._scroll = self._scroll, None
        if scroll is not None:
            scroll.cancel(self)

    def _view_top(self) -> float:
        """How far down the wall the top of the view is."""
        return (1.0 - self.scroll_y) * max(self._wall.height - self.height, 0)

    def _fill(self, *_args: object) -> None:
        """Make the tiles near the view, let go of those far from it, and ask for pictures."""
        layout = self._layout
        if layout is None or not layout.rows:
            return
        top = self._view_top()
        in_view = layout.rows_between(top, top + self.height)
        near = set(_spread(in_view, len(layout.rows)))
        if self._going_to is not None:
            row = layout.row_of(self._going_to)
            near |= set(_spread(range(row, row + 1), len(layout.rows)))
        wanted = {index for row in near for index in layout.tiles_in(range(row, row + 1))}
        if wanted == self._shown.keys():
            return
        for index in self._shown.keys() - wanted:
            self._wall.remove_widget(self._shown.pop(index))
        for index in sorted(wanted - self._shown.keys()):
            self._shown[index] = self._make(index, layout)
        self._ask_for_pictures(top, layout)

    def _make(self, index: int, layout: WallLayout) -> WallTileButton:
        tile = WallTileButton(self._tiles[index].name, layout.boxes[index], layout.height)
        tile.bind(on_release=lambda _tile: self._on_tile(index))
        tile.frame(is_on=index == self._focus)
        self._wall.add_widget(tile)
        return tile

    def _ask_for_pictures(self, view_top: float, layout: WallLayout) -> None:
        """Ask for the pictures the tiles have not got, the nearest to the reader first.

        That is to the tile in focus, or to the middle of a view scrolled away from it.
        """
        if self._file is None:
            return
        boxes = layout.boxes
        middle = view_top + self.height / 2
        if self._going_to is not None:
            box = boxes[self._going_to]
            if view_top <= box.top + box.height / 2 <= view_top + self.height:
                middle = box.top + box.height / 2
        bare = [index for index, tile in self._shown.items() if not tile.has_picture]
        bare.sort(key=lambda i: (abs(boxes[i].top + boxes[i].height / 2 - middle), i))
        self._loader.want(
            self._file,
            [
                WantedPicture(i, self._tiles[i].image, (boxes[i].width, boxes[i].height))
                for i in bare
            ],
        )

    def _on_picture(self, wanted: WantedPicture, picture: Image.Image | None) -> None:
        """Put a picture on its tile, unless the tile has gone, or changed its size.

        One still on its way when the wall was hung in another order is for the tile that was
        at its place before.
        """
        tile = self._shown.get(wanted.index)
        if tile is None or tuple(tile.size) != wanted.size:
            return
        if self._tiles[wanted.index].image != wanted.image:
            return
        tile.put_up(picture)
        if self._on_up is not None and self._view_is_full():
            on_up, self._on_up = self._on_up, None
            on_up()

    def _view_is_full(self) -> bool:
        """Whether every tile in view has its picture, or is known to have none."""
        layout = self._layout
        assert layout is not None  # A tile has just been given its picture.
        top = self._view_top()
        in_view = layout.tiles_in(layout.rows_between(top, top + self.height))
        return all((tile := self._shown.get(i)) and tile.has_picture for i in in_view)


def _spread(rows: range, count: int) -> range:
    """Return the rows with those kept ready either side of them."""
    return range(max(rows.start - _ROWS_READY, 0), min(rows.stop + _ROWS_READY, count))

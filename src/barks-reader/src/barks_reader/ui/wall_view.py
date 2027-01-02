"""A wall of pictures as it is drawn: a scroll pane packed with its tiles.

Where each tile goes is ``core.wall_layout``'s. A wall is some eighteen pages long,
so only the rows in view and a few either side of them are there as widgets, with their
pictures: the rest are made as the reader comes near, and let go as the reader leaves.

The tiles of a wall of irregular panels have shapes (``core.wall_shapes``): the wall's ground shows
where a panel gave up a corner, or what its neighbors have there, dimmed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_fantagraphics.comics_consts import INTRO_PUB_TEXT_ITALIC_FONT_FILE
from barks_kivy_ui.scrolling import ReaderScrollView
from kivy.animation import Animation
from kivy.graphics import Color, Line, Rectangle, SmoothLine
from kivy.metrics import dp
from kivy.properties import NumericProperty, StringProperty  # ty: ignore[import-not-found]
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.widget import Widget

from barks_reader.core.nav_focus import log_nav_focus
from barks_reader.core.wall_pictures import WallPictureLoader, WantedPicture
from barks_reader.core.wall_shapes import (
    FRAME_RGB,
    MARK_RGB,
    NEIGHBORS_SHARE,
    grown,
    note_words,
    place_of_note,
    placed,
    size_drawn,
    turned_words,
)

from .adapters import KivyClockScheduler
from .panel_texture_loader import pil_to_texture

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from PIL import Image

    from barks_reader.core.wall import WallTile
    from barks_reader.core.wall_layout import TileBox, WallLayout
    from barks_reader.core.wall_shapes import Shape, WallShapes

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
_FRAME_COLOR = (*(level / 255 for level in FRAME_RGB), 1.0)
_FRAME_EDGE_COLOR = (0.0, 0.0, 0.0, 1.0)
_FRAME_WIDTH = 5  # dp
_FRAME_GROUP = "wall_focus"

# The panel of a tile that is marked out is this much smaller each way, in dp, for a line to go
# round it a little way off, with the ground between. In focus that line is the frame.
_MARK_ROOM = 7
_MARK_OFF = 5.3
_MARK_WIDTH = 3.2
_MARK_WIDTH_IN_FOCUS = 4
_CREAM = (*(level / 255 for level in MARK_RGB), 1.0)
# What is written at it, along the edge of the corner it leaves empty: how far past the line, and
# how large, smaller where there is no room for it.
_NOTE_OFF = 6  # dp
_NOTE_SIZES = (14, 13, 12, 11, 10)  # dp
_NEIGHBORS_SECS = 0.3


class WallTileButton(ButtonBehavior, Widget):
    """One tile: its picture, all of it a button.

    Args:
        name: What it is of.
        box: Where it is on the wall.
        wall_height: How tall the wall is: a widget's place is counted from its foot.
        shape: The shape its picture is cut to, if any.
        note: What is written at it, for one that is marked out.

    """

    # What the log's focus line and a GUI test's tap name the tile by.
    text = StringProperty()

    def __init__(
        self,
        name: str,
        box: TileBox,
        wall_height: int,
        shape: Shape | None = None,
        note: str | None = None,
    ) -> None:
        super().__init__(
            size_hint=(None, None),
            size=(box.width, box.height),
            pos=(box.left, wall_height - box.top - box.height),
        )
        self.text = name
        room = 0 if note is None else round(dp(_MARK_ROOM))
        # The size its picture is drawn.
        self.picture_size = (max(box.width - 2 * room, 1), max(box.height - 2 * room, 1))
        self.shape = shape
        # The panel's corners, in pixels from the tile's top left.
        self._corners = None if shape is None else placed(shape, room, room, *self.picture_size)
        pos = (self.x + room, self.y + room)
        canvas = self.canvas
        assert canvas is not None  # Kivy sets it in Widget.__init__.
        with canvas:
            self._neighbors_color = Color(1, 1, 1, 0)
            self._neighbors = Rectangle(pos=pos, size=self.picture_size)
            # A brick would be a rectangle: a tile with a shape is not there until its picture is.
            self._color = Color(*(_BRICK_COLOR if shape is None else (0, 0, 0, 0)))
            self._picture = Rectangle(pos=pos, size=self.picture_size)
        self._mark_color: Color | None = None
        self._mark_line: SmoothLine | None = None
        self._note_color: Color | None = None
        if note is not None and self._corners is not None:
            self._mark_out(self._corners, note)
        self.has_picture = False
        # Whether what its neighbors have round its panel is there to show. Kivy gives a rectangle
        # with no texture a white one.
        self.has_neighbors = False

    def _from_the_foot(self, corners: Shape) -> list[float]:
        """Return some corners of the tile as a canvas has them, one after the other."""
        return [part for x, y in corners for part in (self.x + x, self.top - y)]

    def _mark_out(self, corners: Shape, note: str) -> None:
        """Put the line round the panel, and the note in the corner that it leaves empty."""
        canvas = self.canvas
        assert canvas is not None
        with canvas:
            self._mark_color = Color(*_CREAM)
            self._mark_line = SmoothLine(
                points=self._from_the_foot(grown(corners, dp(_MARK_OFF))),
                close=True,
                width=dp(_MARK_WIDTH) / 2,
            )
        for points in _NOTE_SIZES:
            words = note_words(note, INTRO_PUB_TEXT_ITALIC_FONT_FILE, dp(points))
            clear = dp(_MARK_OFF + _MARK_WIDTH / 2 + _NOTE_OFF)
            place = place_of_note(corners, self.size, size_drawn(words), clear)
            if place is None:
                continue
            turned = turned_words(words, place.angle)
            # On whole pixels: between them, the letters would blur.
            left = round(self.x + place.center[0] - turned.width / 2)
            foot = round(self.top - place.center[1] - turned.height / 2)
            with canvas:
                self._note_color = Color(1, 1, 1, 1)
                Rectangle(texture=pil_to_texture(turned), pos=(left, foot), size=turned.size)
            return

    def put_up(self, picture: Image.Image | None, *, with_neighbors: bool = False) -> None:
        """Show the tile's picture; None leaves the bare brick, and it is not asked for again.

        Args:
            picture: The picture. What its shape leaves out is there still, but transparent.
            with_neighbors: Whether to have that ready too, for `show_neighbors`.

        """
        self.has_picture = True
        if picture is None:
            return
        self._color.rgba = (1, 1, 1, 1)
        self._picture.texture = pil_to_texture(picture)
        if with_neighbors:
            self._neighbors.texture = pil_to_texture(picture.convert("RGB").convert("RGBA"))
            self.has_neighbors = True

    def show_neighbors(self, share: float) -> None:
        """Show what the neighbors have round the panel, over the wall's ground.

        The note is where a neighbor is, and gives way to it.

        Args:
            share: How much of their own color they have, from 0 to `NEIGHBORS_SHARE`.

        """
        self._neighbors_color.a = share if self.has_neighbors else 0
        if self._note_color is not None:
            self._note_color.a = 1 - share / NEIGHBORS_SHARE

    def drop_neighbors(self) -> None:
        """Let go of what the neighbors have."""
        self.has_neighbors = False
        self._neighbors.texture = None
        self._neighbors_color.a = 0

    def frame(self, *, is_on: bool) -> None:
        """Put the frame of the tile in focus on, or take it off.

        It is inside the edges of a tile that is a rectangle, and along the edge of a panel with a
        shape: the wall's gap has room for the half of it that is outside. On a tile marked out,
        the line that is there is the frame.
        """
        canvas = self.canvas
        assert canvas is not None
        if self._mark_color is not None and self._mark_line is not None:
            self._mark_color.rgba = _FRAME_COLOR if is_on else _CREAM
            self._mark_line.width = dp(_MARK_WIDTH_IN_FOCUS if is_on else _MARK_WIDTH) / 2
        canvas.after.remove_group(_FRAME_GROUP)
        if not is_on:
            return
        wide = dp(_FRAME_WIDTH)
        with canvas.after:
            if self._corners is None:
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
            elif self._mark_color is None:
                corners = self._from_the_foot(self._corners)
                for color, width in ((_FRAME_EDGE_COLOR, wide + dp(2)), (_FRAME_COLOR, wide)):
                    Color(*color, group=_FRAME_GROUP)
                    SmoothLine(points=corners, close=True, width=width / 2, group=_FRAME_GROUP)


class WallView(ReaderScrollView):
    """The scroll pane the wall is in."""

    # How much of their own color the neighbors of its panels have now: 0 while they are hidden.
    neighbors_share = NumericProperty(0)

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._wall = Widget(size_hint=(None, None))
        self.add_widget(self._wall)
        self._loader = WallPictureLoader(KivyClockScheduler(), self._on_picture)
        self._tiles: tuple[WallTile, ...] = ()
        self._file: Path | None = None
        self._layout: WallLayout | None = None
        self._shapes: WallShapes | None = None
        self._has_neighbors = False
        self._fade: Animation | None = None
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
        shapes: WallShapes | None = None,
    ) -> None:
        """Hang the wall, in place of any there.

        Args:
            file: The wall's file, with the tiles' pictures.
            tiles: The tiles.
            layout: Where each goes.
            on_tile: Called with a tile's place on the wall when it is tapped.
            on_up: Called once, when every tile in view has its picture.
            shapes: The shapes of the tiles, where they are not rectangles.

        """
        self.clear()
        self._file, self._tiles, self._layout = file, tiles, layout
        self._on_tile, self._on_up = on_tile, on_up
        self._shapes = shapes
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

    def show_neighbors(self, *, is_on: bool, at_once: bool = False) -> None:
        """Show what the neighbors of the panels have in the gaps of the wall, or hide it.

        No tile moves. It fades in and out, unless it is to be there at once.

        Args:
            is_on: Whether to show it.
            at_once: Whether it is not to fade.

        """
        fade, self._fade = self._fade, None
        if fade is not None:
            fade.cancel(self)
        self._has_neighbors = is_on
        if is_on and self._layout is not None:
            # Theirs is in the tiles' own pictures, which have been let go since.
            for tile in self._shown.values():
                tile.has_picture = tile.has_picture and tile.has_neighbors
            self._ask_for_pictures(self._view_top(), self._layout)
        share = NEIGHBORS_SHARE if is_on else 0
        if at_once:
            self.neighbors_share = share
            self._drop_the_hidden()
            return
        self._fade = Animation(neighbors_share=share, d=_NEIGHBORS_SECS)
        self._fade.bind(on_complete=self._drop_the_hidden)
        self._fade.start(self)

    def on_neighbors_share(self, _instance: Widget, share: float) -> None:
        """Show the neighbors of the tiles there are as much as is said now."""
        for tile in self._shown.values():
            tile.show_neighbors(share)

    def _drop_the_hidden(self, *_args: object) -> None:
        self._fade = None
        if not self._has_neighbors:
            for tile in self._shown.values():
                tile.drop_neighbors()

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
        of, shapes = self._tiles[index], self._shapes
        shape, note = (None, None) if shapes is None else (shapes.shape_of(of), shapes.note_of(of))
        tile = WallTileButton(of.name, layout.boxes[index], layout.height, shape, note)
        tile.show_neighbors(self.neighbors_share)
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
                WantedPicture(
                    i, self._tiles[i].image, self._shown[i].picture_size, self._shown[i].shape
                )
                for i in bare
            ],
        )

    def _on_picture(self, wanted: WantedPicture, picture: Image.Image | None) -> None:
        """Put a picture on its tile, unless the tile has gone, or changed its size.

        One still on its way when the wall was hung in another order is for the tile that was
        at its place before.
        """
        tile = self._shown.get(wanted.index)
        if tile is None or tile.picture_size != wanted.size:
            return
        if self._tiles[wanted.index].image != wanted.image:
            return
        tile.put_up(picture, with_neighbors=self._has_neighbors)
        tile.show_neighbors(self.neighbors_share)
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

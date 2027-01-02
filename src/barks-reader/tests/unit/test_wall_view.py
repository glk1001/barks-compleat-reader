"""Tests for a wall of pictures as drawn: the tiles there are, their pictures, the frame.

The widgets are real and no window is made: a mock stands in for the picture loader, and for
the texture a picture becomes.
"""
# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.sound_effects import SoundEffectTile
from barks_reader.core.wall_layout import WallLayout, lay_the_wall
from barks_reader.core.wall_pictures import WantedPicture
from barks_reader.core.wall_shapes import NEIGHBORS_SHARE, WallShapes
from barks_reader.ui import wall_view as view_module
from barks_reader.ui.wall_view import WallView
from kivy.graphics import Line, SmoothLine
from kivy.graphics.texture import Texture  # ty: ignore[import-not-found]
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Iterator

_FILE = Path("wall.zip")
_TILES = tuple(
    SoundEffectTile(f"W{i}", 1, (), Titles.TRICK_OR_TREAT, "3", 1, "010", 1, f"tiles/{i}.jpg", 1.5)
    for i in range(400)
)
_WIDTH = 800
_HEIGHT = 1000
# Of 1.5 wide to 1 tall at 800 pixels, four to a row: a hundred rows.
_IN_A_ROW = 4


@pytest.fixture
def layout() -> WallLayout:
    made = lay_the_wall([tile.aspect for tile in _TILES], _WIDTH, 3, 6.1)
    assert len(made.rows) == len(_TILES) // _IN_A_ROW
    return made


@pytest.fixture
def view() -> Iterator[WallView]:
    with (
        patch.object(view_module, "WallPictureLoader"),
        patch.object(view_module, "pil_to_texture", return_value=None),
        patch.object(view_module, "Animation") as animation,
    ):
        animation.side_effect = lambda **_kwargs: MagicMock()
        yield WallView(size_hint=(None, None), size=(_WIDTH, _HEIGHT))


@pytest.fixture
def on_tile() -> MagicMock:
    return MagicMock()


@pytest.fixture
def on_up() -> MagicMock:
    return MagicMock()


@pytest.fixture
def hung(view: WallView, layout: WallLayout, on_tile: MagicMock, on_up: MagicMock) -> WallView:
    view.hang(_FILE, _TILES, layout, on_tile, on_up)
    view.bring_into_view(0, at_once=True)
    return view


def _rows_shown(view: WallView, layout: WallLayout) -> list[int]:
    return sorted({layout.row_of(index) for index in view.shown})


def _asked_for(view: WallView) -> list[WantedPicture]:
    file, wanted = view._loader.want.call_args.args
    assert file == _FILE
    return wanted


def _is_framed(view: WallView, index: int) -> bool:
    tile = view.shown[index]
    assert tile.canvas is not None
    return any(isinstance(each, Line) for each in tile.canvas.after.children)


def _in_view(view: WallView, layout: WallLayout, index: int) -> bool:
    box, top = layout.boxes[index], view._view_top()
    return top <= box.top and box.top + box.height <= top + view.height


class TestTheTiles:
    def test_the_room_for_the_wall_is_clear_of_the_scroll_bar(self, view: WallView) -> None:
        assert _WIDTH - 2 * view.bar_width < view.room < _WIDTH - view.bar_width

    def test_before_it_has_a_width_there_is_no_room(self, view: WallView) -> None:
        view.width = 5
        assert view.room == 0

    def test_only_the_rows_in_view_and_a_few_past_them_are_made(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        rows = _rows_shown(hung, layout)
        in_view = layout.rows_between(0, _HEIGHT)
        assert rows == list(range(in_view.stop + view_module._ROWS_READY))
        assert len(hung._wall.children) == len(hung.shown) == len(rows) * _IN_A_ROW

    def test_a_scroll_makes_the_rows_come_to_and_lets_the_others_go(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        hung.bring_into_view(200, at_once=True)
        rows = _rows_shown(hung, layout)
        assert layout.row_of(200) in rows
        assert rows[0] > view_module._ROWS_READY
        assert rows == list(range(rows[0], rows[-1] + 1))
        assert len(hung._wall.children) == len(hung.shown)

    def test_a_scroll_by_hand_keeps_the_row_in_focus(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        hung.scroll_y = 0.0
        rows = _rows_shown(hung, layout)
        assert 0 in rows
        assert len(layout.rows) - 1 in rows
        assert len(rows) < len(layout.rows) / 2

    def test_a_tile_is_where_the_layout_puts_it(self, hung: WallView, layout: WallLayout) -> None:
        tile, box = hung.shown[6], layout.boxes[6]
        assert tuple(tile.size) == (box.width, box.height)
        assert tile.x == box.left
        assert tile.top == layout.height - box.top
        assert tile.text == "W6"

    def test_a_tap_on_a_tile_says_which(self, hung: WallView, on_tile: MagicMock) -> None:
        hung.shown[6].dispatch("on_release")
        on_tile.assert_called_once_with(6)

    def test_taken_down_it_has_no_tiles_and_loads_no_more(self, hung: WallView) -> None:
        hung._loader.cancel.reset_mock()
        hung.clear()
        assert hung.shown == {}
        assert hung._wall.children == []
        hung._loader.cancel.assert_called_once_with()
        hung.scroll_y = 0.5  # nothing to fill
        assert hung.shown == {}


class TestThePictures:
    def test_every_bare_tile_asks_for_its_picture_at_its_size(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        wanted = _asked_for(hung)
        assert {each.index for each in wanted} == hung.shown.keys()
        first = wanted[0]
        assert first == WantedPicture(
            0, "tiles/0.jpg", (layout.boxes[0].width, layout.boxes[0].height)
        )

    def test_the_nearest_to_the_tile_in_focus_come_first(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        hung.bring_into_view(200, at_once=True)
        rows = [layout.row_of(each.index) for each in _asked_for(hung)]
        away = [abs(row - layout.row_of(200)) for row in rows]
        assert away == sorted(away)

    def test_scrolled_away_from_the_focus_the_middle_of_the_view_comes_first(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        hung.scroll_y = 0.5
        box = layout.boxes[_asked_for(hung)[0].index]
        middle = hung._view_top() + _HEIGHT / 2
        assert box.top - box.height <= middle <= box.top + 2 * box.height

    def test_a_tile_with_its_picture_does_not_ask_again(self, hung: WallView) -> None:
        for each in _asked_for(hung):
            hung._on_picture(each, MagicMock())
        shown = set(hung.shown)
        hung.bring_into_view(60, at_once=True)
        assert {each.index for each in _asked_for(hung)} == hung.shown.keys() - shown

    def test_a_picture_that_could_not_be_read_leaves_the_brick_and_is_not_asked_for_again(
        self, hung: WallView
    ) -> None:
        brick = tuple(hung.shown[0]._color.rgba)
        hung._on_picture(_asked_for(hung)[0], None)
        assert hung.shown[0].has_picture
        assert tuple(hung.shown[0]._color.rgba) == brick

    def test_a_picture_for_a_tile_gone_or_changed_in_size_is_let_go(self, hung: WallView) -> None:
        hung._on_picture(WantedPicture(399, "tiles/399.jpg", (10, 10)), MagicMock())
        hung._on_picture(WantedPicture(0, "tiles/0.jpg", (10, 10)), MagicMock())
        assert not hung.shown[0].has_picture

    def test_a_picture_on_its_way_when_the_order_changed_is_let_go(
        self, hung: WallView, layout: WallLayout, on_tile: MagicMock, on_up: MagicMock
    ) -> None:
        """The tile now at its place is of the same size, but is another."""
        late = _asked_for(hung)[0]
        hung.hang(_FILE, _TILES[::-1], layout, on_tile, on_up)
        hung.bring_into_view(0, at_once=True)
        now = next(each for each in _asked_for(hung) if each.index == late.index)
        assert now.size == late.size

        hung._on_picture(late, MagicMock())
        assert not hung.shown[late.index].has_picture
        hung._on_picture(now, MagicMock())
        assert hung.shown[late.index].has_picture

    def test_it_says_once_that_it_is_up_when_every_tile_in_view_has_its_picture(
        self, hung: WallView, layout: WallLayout, on_up: MagicMock
    ) -> None:
        in_view = layout.tiles_in(layout.rows_between(0, _HEIGHT))
        wanted = {each.index: each for each in _asked_for(hung)}
        for index in in_view[:-1]:
            hung._on_picture(wanted[index], MagicMock())
        on_up.assert_not_called()
        hung._on_picture(wanted[in_view[-1]], MagicMock())
        on_up.assert_called_once_with()
        hung._on_picture(wanted[in_view[-1] + 1], MagicMock())
        on_up.assert_called_once_with()


class TestTheFrame:
    def test_it_is_on_the_tile_in_focus_alone_and_is_logged(
        self, hung: WallView, loguru_sink: list[str]
    ) -> None:
        hung.focus_tile(0)
        hung.focus_tile(1)
        assert [index for index in hung.shown if _is_framed(hung, index)] == [1]
        assert any('WallTileButton "W1"' in line for line in loguru_sink)

    def test_none_takes_it_off(self, hung: WallView) -> None:
        hung.focus_tile(0)
        hung.focus_tile(None)
        assert not _is_framed(hung, 0)

    def test_it_is_inside_the_tile(self, hung: WallView) -> None:
        """Outside, the tiles beside it would be drawn over it."""
        hung.focus_tile(5)
        tile = hung.shown[5]
        assert tile.canvas is not None
        lines = [each for each in tile.canvas.after.children if isinstance(each, Line)]
        for line in lines:
            xs, ys = line.points[::2], line.points[1::2]
            assert min(xs) - line.width >= tile.x
            assert max(xs) + line.width <= tile.right
            assert min(ys) - line.width >= tile.y
            assert max(ys) + line.width <= tile.top

    def test_a_tile_made_again_in_focus_has_its_frame(self, hung: WallView) -> None:
        hung.bring_into_view(200, at_once=True)
        hung.focus_tile(200)
        hung._going_to = None
        hung.scroll_y = 1.0
        assert 200 not in hung.shown
        hung.bring_into_view(200, at_once=True)
        assert _is_framed(hung, 200)


class TestScrolling:
    def test_a_tile_in_view_moves_nothing(self, hung: WallView) -> None:
        hung.bring_into_view(9)
        assert hung._scroll is None
        assert hung.scroll_y == 1.0

    def test_a_step_out_of_view_scrolls_smoothly_to_show_the_row_and_some_of_the_next(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        below = layout.rows[layout.rows_between(0, _HEIGHT).stop - 1]
        hung.bring_into_view(below.first)
        assert hung._scroll is not None
        assert hung.scroll_y == 1.0  # on its way
        wanted = view_module.Animation.call_args.kwargs["scroll_y"]
        hung._stop_scrolling()
        hung.scroll_y = wanted
        assert _in_view(hung, layout, below.first)
        foot = hung._view_top() + _HEIGHT
        assert below.top + below.height < foot < below.top + 1.5 * below.height

    def test_a_step_while_the_last_is_still_scrolling_goes_straight_there(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        """A held key: the view would fall behind the tile in focus."""
        hung.bring_into_view(40)
        first = hung._scroll
        hung.bring_into_view(44)
        first.cancel.assert_called_once_with(hung)
        assert hung._scroll is None
        assert _in_view(hung, layout, 44)

    @pytest.mark.parametrize(("index", "scroll_y"), [(0, 1.0), (399, 0.0)])
    def test_it_stops_at_the_ends(self, hung: WallView, index: int, scroll_y: float) -> None:
        hung.scroll_y = 0.5
        hung.bring_into_view(index, at_once=True)
        assert hung.scroll_y == scroll_y

    def test_gone_to_at_once_a_tile_is_in_the_middle(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        hung.bring_into_view(200, at_once=True)
        box = layout.boxes[200]
        middle = hung._view_top() + _HEIGHT / 2
        assert box.top + box.height / 2 == pytest.approx(middle)

    def test_a_wall_shorter_than_the_view_stays_at_its_top(
        self, view: WallView, on_tile: MagicMock, on_up: MagicMock
    ) -> None:
        few = _TILES[:6]
        view.hang(_FILE, few, lay_the_wall([1.5] * 6, _WIDTH, 3, 6.1), on_tile, on_up)
        view.bring_into_view(5, at_once=True)
        assert view.scroll_y == 1.0
        assert len(view.shown) == 6

    def test_with_no_wall_there_is_nothing_to_bring(self, view: WallView) -> None:
        view.bring_into_view(3)
        assert view.shown == {}


# A panel with its lower right corner cut off, for a note to go in.
_SHAPE = ((0.0, 0.0), (1.0, 0.0), (1.0, 0.2), (0.2, 1.0), (0.0, 1.0))
_MARKED = 2


def _note_of(tile: SoundEffectTile) -> str | None:
    return "A note" if tile is _TILES[_MARKED] else None


class TestTilesWithShapes:
    @pytest.fixture
    def shaped(self, view: WallView, layout: WallLayout) -> WallView:
        shapes = WallShapes(lambda _tile: _SHAPE, _note_of)
        view.hang(_FILE, _TILES, layout, MagicMock(), MagicMock(), shapes)
        view.bring_into_view(0, at_once=True)
        return view

    def _put_up(self, view: WallView, *indexes: int) -> None:
        for index in indexes:
            tile = view.shown[index]
            picture = Image.new("RGBA", tile.picture_size)
            view._on_picture(
                WantedPicture(index, _TILES[index].image, tile.picture_size, _SHAPE), picture
            )

    def test_their_pictures_are_asked_for_cut_to_their_shapes(
        self, hung: WallView, layout: WallLayout
    ) -> None:
        assert {wanted.shape for wanted in _asked_for(hung)} == {None}
        shapes = WallShapes(lambda _tile: _SHAPE, _note_of)
        hung.hang(_FILE, _TILES, layout, MagicMock(), MagicMock(), shapes)
        hung.bring_into_view(0, at_once=True)
        assert {wanted.shape for wanted in _asked_for(hung)} == {_SHAPE}

    def test_there_is_no_brick_before_the_picture(self, shaped: WallView) -> None:
        tile = shaped.shown[0]
        assert tile._color.a == 0
        self._put_up(shaped, 0)
        assert tuple(tile._color.rgba) == (1, 1, 1, 1)

    def test_the_frame_goes_round_the_shape(self, shaped: WallView) -> None:
        shaped.focus_tile(0)
        tile = shaped.shown[0]
        assert tile.canvas is not None
        lines = [each for each in tile.canvas.after.children if isinstance(each, SmoothLine)]
        assert len(lines) == 2
        points = lines[-1].points
        corners = set(zip(points[::2], points[1::2], strict=True))
        assert (tile.x, tile.top) in corners
        assert (tile.right, tile.y) not in corners

    def test_one_marked_out_is_smaller_with_a_line_round_it_that_is_its_frame(
        self, shaped: WallView
    ) -> None:
        tile = shaped.shown[_MARKED]
        assert tile.picture_size[0] < tile.width
        assert (_MARKED, tile.picture_size) in [(w.index, w.size) for w in _asked_for(shaped)]
        assert tile._mark_color is not None
        assert tuple(tile._mark_color.rgba) == pytest.approx(view_module._CREAM)
        shaped.focus_tile(_MARKED)
        assert tuple(tile._mark_color.rgba) == pytest.approx(view_module._FRAME_COLOR)
        assert not _is_framed(shaped, _MARKED)
        shaped.focus_tile(0)
        assert tuple(tile._mark_color.rgba) == pytest.approx(view_module._CREAM)

    def test_a_note_there_is_no_room_for_is_left_out(
        self, view: WallView, layout: WallLayout
    ) -> None:
        shapes = WallShapes(lambda _tile: _SHAPE, lambda _tile: "A note too long by far " * 9)
        view.hang(_FILE, _TILES, layout, MagicMock(), MagicMock(), shapes)
        view.bring_into_view(0, at_once=True)
        assert view.shown[0]._mark_color is not None
        assert view.shown[0]._note_color is None


class TestTheNeighbors:
    """What they have round each panel, which is in the tiles' own pictures."""

    @pytest.fixture
    def shaped(self, view: WallView, layout: WallLayout) -> Iterator[WallView]:
        shapes = WallShapes(lambda _tile: _SHAPE, _note_of)
        view.hang(_FILE, _TILES, layout, MagicMock(), MagicMock(), shapes)
        view.bring_into_view(0, at_once=True)
        texture = Texture.create(size=(1, 1))
        with patch.object(view_module, "pil_to_texture", return_value=texture):
            for index in list(view.shown):
                self._put_up(view, index)
            yield view

    def _put_up(self, view: WallView, index: int) -> None:
        size = view.shown[index].picture_size
        view._on_picture(
            WantedPicture(index, _TILES[index].image, size, _SHAPE), Image.new("RGBA", size)
        )

    def _fade_to(self, view: WallView, share: float) -> None:
        """Go to the end of the fade that was started last, as the clock would."""
        fade = view._fade
        assert isinstance(fade, MagicMock)
        view.neighbors_share = share
        fade.bind.call_args.kwargs["on_complete"]()

    def test_at_first_there_are_none(self, shaped: WallView) -> None:
        assert not any(tile.has_neighbors for tile in shaped.shown.values())
        assert shaped.neighbors_share == 0

    def test_shown_every_picture_is_asked_for_again_and_has_them(self, shaped: WallView) -> None:
        shaped.show_neighbors(is_on=True)
        assert {wanted.index for wanted in _asked_for(shaped)} == set(shaped.shown)
        self._put_up(shaped, 0)
        assert shaped.shown[0].has_neighbors
        assert shaped.shown[0]._neighbors_color.a == 0  # they fade in
        self._fade_to(shaped, NEIGHBORS_SHARE)
        assert shaped.shown[0]._neighbors_color.a == pytest.approx(NEIGHBORS_SHARE)
        # One whose picture is still to come would be a white box.
        assert shaped.shown[1]._neighbors_color.a == 0
        self._put_up(shaped, 1)
        assert shaped.shown[1]._neighbors_color.a == pytest.approx(NEIGHBORS_SHARE)

    def test_hidden_they_fade_out_and_are_let_go(self, shaped: WallView) -> None:
        shaped.show_neighbors(is_on=True, at_once=True)
        self._put_up(shaped, 0)
        shaped.show_neighbors(is_on=False)
        assert shaped.shown[0].has_neighbors
        self._fade_to(shaped, 0)
        assert not shaped.shown[0].has_neighbors
        assert shaped.shown[0].has_picture

    def test_changed_again_before_it_ends_a_fade_is_dropped(self, shaped: WallView) -> None:
        shaped.show_neighbors(is_on=True)
        fade = shaped._fade
        assert isinstance(fade, MagicMock)
        shaped.show_neighbors(is_on=False, at_once=True)
        fade.cancel.assert_called_once_with(shaped)
        assert shaped.neighbors_share == 0

    def test_a_note_gives_way_to_them(self, shaped: WallView) -> None:
        note = shaped.shown[_MARKED]._note_color
        assert note is not None
        assert note.a == 1
        shaped.show_neighbors(is_on=True, at_once=True)
        assert note.a == 0
        shaped.show_neighbors(is_on=False, at_once=True)
        assert note.a == 1

    def test_set_before_there_is_a_wall_they_are_there_when_it_is_hung(
        self, view: WallView, layout: WallLayout
    ) -> None:
        view.show_neighbors(is_on=True, at_once=True)
        shapes = WallShapes(lambda _tile: _SHAPE, _note_of)
        view.hang(_FILE, _TILES, layout, MagicMock(), MagicMock(), shapes)
        view.bring_into_view(0, at_once=True)
        texture = Texture.create(size=(1, 1))
        with patch.object(view_module, "pil_to_texture", return_value=texture):
            self._put_up(view, 0)
        assert view.shown[0]._neighbors_color.a == pytest.approx(NEIGHBORS_SHARE)

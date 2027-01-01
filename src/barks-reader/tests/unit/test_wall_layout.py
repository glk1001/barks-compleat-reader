"""Tests for how a wall of pictures is laid, and where each key goes on it."""
# ruff: noqa: PLR2004

from __future__ import annotations

import itertools

import pytest
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_UP,
)
from barks_reader.core.wall_layout import (
    Outcome,
    TileBox,
    WallCursor,
    WallLayout,
    WallRow,
    lay_the_wall,
)
from hypothesis import given
from hypothesis import strategies as st

_GAP = 3
_ROWS_ACROSS = 6.1
_KEY_TAB = 9

# The shapes the wall's tiles are cut to, and the widths a page may have.
_ASPECTS = st.lists(st.floats(0.8, 2.2), min_size=1, max_size=60)
_WIDTHS = st.integers(300, 2000)


@pytest.fixture
def wall() -> WallLayout:
    """Return three rows of ten pixels: of three tiles, of two, and of three again."""
    boxes = (
        TileBox(0, 0, 30, 10),
        TileBox(32, 0, 30, 10),
        TileBox(64, 0, 36, 10),
        TileBox(0, 12, 49, 10),
        TileBox(51, 12, 49, 10),
        TileBox(0, 24, 20, 10),
        TileBox(22, 24, 20, 10),
        TileBox(44, 24, 56, 10),
    )
    rows = (WallRow(0, 3, 0, 10), WallRow(3, 5, 12, 10), WallRow(5, 8, 24, 10))
    return WallLayout(100, 34, boxes, rows)


# The property tests are at module level, not methods of the classes below: mutmut calls
# pytest.main() many times in one process, and a class's @given then trips Hypothesis's
# differing_executors check, which stops the whole mutation run (docs/mutation-testing.md).


@given(aspects=_ASPECTS, width=_WIDTHS)
def test_every_tile_is_laid_once_and_in_order(aspects: list[float], width: int) -> None:
    wall = lay_the_wall(aspects, width, _GAP, _ROWS_ACROSS)
    assert len(wall.boxes) == len(aspects)
    laid = [index for row in wall.rows for index in range(row.first, row.end)]
    assert laid == list(range(len(aspects)))


@given(aspects=_ASPECTS, width=_WIDTHS)
def test_every_row_fills_the_width_with_the_gap_between_its_tiles(
    aspects: list[float], width: int
) -> None:
    wall = lay_the_wall(aspects, width, _GAP, _ROWS_ACROSS)
    for row in wall.rows:
        boxes = wall.boxes[row.first : row.end]
        assert boxes[0].left == 0
        assert boxes[-1].left + boxes[-1].width == width
        for before, after in itertools.pairwise(boxes):
            assert after.left - (before.left + before.width) == _GAP
        assert {(box.top, box.height) for box in boxes} == {(row.top, row.height)}


@given(aspects=_ASPECTS, width=_WIDTHS)
def test_the_rows_are_one_under_another_down_to_the_walls_foot(
    aspects: list[float], width: int
) -> None:
    wall = lay_the_wall(aspects, width, _GAP, _ROWS_ACROSS)
    assert wall.rows[0].top == 0
    for above, below in itertools.pairwise(wall.rows):
        assert below.top - (above.top + above.height) == _GAP
    assert wall.rows[-1].top + wall.rows[-1].height == wall.height


@given(aspects=st.lists(st.floats(0.8, 2.2), min_size=20, max_size=60), data=st.data())
def test_as_many_up_as_down_is_the_tile_it_was(aspects: list[float], data: st.DataObject) -> None:
    """The rows' tiles do not line up, and going by each one's own middle would drift."""
    wall = lay_the_wall(aspects, 800, _GAP, _ROWS_ACROSS)
    start = data.draw(st.integers(0, len(aspects) - 1))
    cursor = WallCursor(wall, start)
    steps = len(wall.rows) - 1 - wall.row_of(start)
    for _ in range(steps):
        cursor.press(KEY_DOWN)
    assert wall.row_of(cursor.index) == len(wall.rows) - 1
    for _ in range(steps):
        cursor.press(KEY_UP)
    assert cursor.index == start


class TestTheRows:
    def test_a_tile_keeps_its_shape(self) -> None:
        aspects = [0.9, 1.3, 2.0, 1.1] * 10
        wall = lay_the_wall(aspects, 800, _GAP, _ROWS_ACROSS)
        for box, aspect in zip(wall.boxes, aspects, strict=True):
            assert box.width / box.height == pytest.approx(aspect, abs=0.03)

    def test_no_row_is_left_with_a_few_tiles_drawn_huge(self) -> None:
        """Filling each row in turn would leave the thirteenth tile a row of its own."""
        wall = lay_the_wall([1.5] * 13, 800, _GAP, _ROWS_ACROSS)
        assert [row.end - row.first for row in wall.rows] in ([4, 4, 5], [4, 5, 4], [5, 4, 4])

    def test_the_rows_are_near_a_sixth_of_the_width_in_height(self) -> None:
        wall = lay_the_wall([1.0, 1.5, 1.8, 1.2, 1.4] * 20, 800, _GAP, _ROWS_ACROSS)
        assert all(100 < row.height < 165 for row in wall.rows)

    def test_fewer_rows_across_make_larger_tiles(self) -> None:
        wall = lay_the_wall([1.0, 0.8, 1.2, 0.9, 1.1] * 20, 800, _GAP, 4)
        assert all(170 < row.height < 240 for row in wall.rows)

    def test_a_wall_of_no_tiles_has_no_height(self) -> None:
        assert lay_the_wall([], 800, _GAP, _ROWS_ACROSS) == WallLayout(800, 0, (), ())


class TestWhatIsInView:
    def test_the_row_of_each_tile(self, wall: WallLayout) -> None:
        assert [wall.row_of(index) for index in range(8)] == [0, 0, 0, 1, 1, 2, 2, 2]

    @pytest.mark.parametrize(
        ("top", "foot", "rows"),
        [
            (0, 34, range(3)),
            (0, 11, range(1)),
            (5, 13, range(2)),
            (11, 23, range(1, 2)),
            (23, 100, range(2, 3)),
            (10, 11, range(1, 1)),
            (40, 90, range(3, 3)),
        ],
    )
    def test_the_rows_any_part_of_which_is_between(
        self, wall: WallLayout, top: float, foot: float, rows: range
    ) -> None:
        assert wall.rows_between(top, foot) == rows

    def test_the_tiles_in_some_rows(self, wall: WallLayout) -> None:
        assert wall.tiles_in(range(1, 3)) == range(3, 8)
        assert wall.tiles_in(range(2, 2)) == range(0)


class TestTheKeys:
    def test_it_starts_on_the_first_tile_or_the_one_it_is_given(self, wall: WallLayout) -> None:
        assert WallCursor(wall).index == 0
        assert WallCursor(wall, 6).index == 6

    def test_right_and_left_run_on_from_row_to_row_and_stop_at_the_ends(
        self, wall: WallLayout
    ) -> None:
        cursor = WallCursor(wall)
        assert cursor.press(KEY_LEFT) is Outcome.NOTHING
        for index in range(1, 8):
            assert cursor.press(KEY_RIGHT) is Outcome.TILE
            assert cursor.index == index
        assert cursor.press(KEY_RIGHT) is Outcome.NOTHING
        assert cursor.press(KEY_LEFT) is Outcome.TILE
        assert cursor.index == 6

    def test_down_and_up_go_to_the_tile_under_or_over(self, wall: WallLayout) -> None:
        cursor = WallCursor(wall, 2)
        assert cursor.press(KEY_DOWN) is Outcome.TILE
        assert cursor.index == 4
        assert cursor.press(KEY_DOWN) is Outcome.TILE
        assert cursor.index == 7
        assert cursor.press(KEY_DOWN) is Outcome.NOTHING
        assert cursor.index == 7

    def test_up_from_the_first_row_does_nothing(self, wall: WallLayout) -> None:
        cursor = WallCursor(wall, 1)
        assert cursor.press(KEY_UP) is Outcome.NOTHING
        assert cursor.index == 1

    def test_a_step_across_sets_out_from_a_new_place(self, wall: WallLayout) -> None:
        cursor = WallCursor(wall, 0)
        cursor.press(KEY_DOWN)
        cursor.press(KEY_RIGHT)
        assert cursor.index == 4
        cursor.press(KEY_UP)
        assert cursor.index == 2

    @pytest.mark.parametrize("key", [KEY_ENTER, KEY_NUMPAD_ENTER])
    def test_return_opens_the_story_of_the_tile(self, wall: WallLayout, key: int) -> None:
        cursor = WallCursor(wall, 3)
        assert cursor.press(key) is Outcome.OPEN_STORY
        assert cursor.index == 3

    def test_escape_goes_to_the_bar_and_leaves_the_focus(self, wall: WallLayout) -> None:
        cursor = WallCursor(wall, 3)
        assert cursor.press(KEY_ESCAPE) is Outcome.TO_THE_BAR
        assert cursor.index == 3

    def test_another_key_does_nothing(self, wall: WallLayout) -> None:
        assert WallCursor(wall, 3).press(_KEY_TAB) is Outcome.NOTHING


class TestTaps:
    def test_the_first_tap_moves_the_focus_and_the_next_opens_the_story(
        self, wall: WallLayout
    ) -> None:
        cursor = WallCursor(wall)
        assert cursor.choose(5) is Outcome.TILE
        assert cursor.index == 5
        assert cursor.choose(5) is Outcome.OPEN_STORY
        assert cursor.choose(2) is Outcome.TILE

    def test_down_after_a_tap_goes_from_the_tile_tapped(self, wall: WallLayout) -> None:
        cursor = WallCursor(wall, 0)
        cursor.press(KEY_DOWN)
        cursor.choose(4)
        cursor.press(KEY_DOWN)
        assert cursor.index == 7

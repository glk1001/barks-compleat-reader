"""Tests for a wall's tiles that are not rectangles, and for what is drawn by their shapes."""
# ruff: noqa: PLR2004

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.comics_consts import INTRO_PUB_TEXT_ITALIC_FONT_FILE
from barks_reader.core.wall_shapes import (
    FRAME_RGB,
    MARK_RGB,
    box_round,
    cut_to_shape,
    grown,
    lit_page,
    note_words,
    place_of_note,
    placed,
    shape_mask,
    size_drawn,
    turned_words,
)
from PIL import Image

if TYPE_CHECKING:
    from barks_reader.core.wall_shapes import Shape

_SQUARE: Shape = ((10, 10), (30, 10), (30, 30), (10, 30))
_TRIANGLE: Shape = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
# The lower right corner is cut off, from (40, 100) up to (100, 60).
_CUT: Shape = ((0, 0), (100, 0), (100, 60), (40, 100), (0, 100))


def _pixel(picture: Image.Image, at: tuple[int, int]) -> tuple[int, ...]:
    pixel = picture.getpixel(at)
    assert isinstance(pixel, tuple)
    return pixel


def test_the_box_round_a_shape_just_holds_it() -> None:
    assert box_round(((3, 5), (1, 9), (4, 2))) == (1, 2, 4, 9)


def test_a_shape_placed_fills_its_place() -> None:
    shape = ((3, 5), (1, 9), (5, 1))
    assert placed(shape, 100, 200, 40, 80) == ((120, 240), (100, 280), (140, 200))


class TestGrown:
    @pytest.mark.parametrize("shape", [_SQUARE, _SQUARE[::-1]], ids=["one way", "the other way"])
    def test_every_side_moves_out_or_in(self, shape: Shape) -> None:
        assert box_round(grown(shape, 2)) == pytest.approx((8, 8, 32, 32))
        assert box_round(grown(shape, -2)) == pytest.approx((12, 12, 28, 28))

    def test_a_corner_that_goes_in_stays_as_far_from_the_shape(self) -> None:
        bent: Shape = ((0, 0), (20, 0), (20, 20), (10, 20), (10, 10), (0, 10))
        assert grown(bent, 1)[4] == pytest.approx((9, 11))

    def test_a_sharp_corner_does_not_run_away(self) -> None:
        spike: Shape = ((0, 0), (1000, 1), (0, 2))
        assert grown(spike, 2)[1][0] <= 1000 + 2 * 3.01

    def test_a_corner_given_twice_is_one(self) -> None:
        assert grown((_SQUARE[0], *_SQUARE), 2) == grown(_SQUARE, 2)


def test_a_mask_is_opaque_inside_the_shape_alone_and_smooth_at_its_edge() -> None:
    mask = shape_mask(((0, 0), (40, 0), (0, 40)), (40, 40))
    assert mask.size == (40, 40)
    assert (mask.getpixel((5, 5)), mask.getpixel((35, 35))) == (255, 0)
    edge = mask.getpixel((20, 19))
    assert isinstance(edge, int)
    assert 0 < edge < 255


def test_a_picture_cut_to_its_shape_has_what_was_cut_away_still() -> None:
    cut = cut_to_shape(Image.new("RGB", (40, 20), (10, 20, 30)), _TRIANGLE)
    assert _pixel(cut, (2, 2)) == (10, 20, 30, 255)
    assert _pixel(cut, (38, 18)) == (10, 20, 30, 0)
    assert _pixel(cut.convert("RGB"), (38, 18)) == (10, 20, 30)


def test_a_page_is_dimmed_but_for_its_panel_which_has_a_frame() -> None:
    page = Image.new("RGB", (100, 200), (200, 100, 0))
    shape = tuple((x / 100, y / 200) for x, y in _SQUARE)
    lit = lit_page(page, shape, "#000000", 3)
    assert lit.size == page.size
    assert _pixel(lit, (12, 12)) == (200, 100, 0)  # no frame inside the panel
    assert _pixel(lit, (8, 20)) == FRAME_RGB
    assert _pixel(lit, (80, 150)) == (60, 30, 0)


class TestTheNote:
    @pytest.mark.parametrize("corners", [_CUT, _CUT[::-1]], ids=["one way", "the other way"])
    def test_it_runs_along_the_edge_of_the_empty_corner(self, corners: Shape) -> None:
        place = place_of_note(corners, (100, 100), (20, 6), 2)
        assert place is not None
        assert place.angle == pytest.approx(math.degrees(math.atan2(40, 60)))
        # Its middle is as far from the edge as it is to be clear, and half the words' height.
        along = (60 / math.hypot(60, 40), -40 / math.hypot(60, 40))
        x, y = place.center[0] - 40, place.center[1] - 100
        assert -x * along[1] + y * along[0] == pytest.approx(5)

    def test_it_is_along_the_slanted_edge_though_another_corner_is_further_right(self) -> None:
        """As the rocket bomb's upper right one is, by a hair."""
        leaning = ((0, 0), (100.5, 0), *_CUT[2:])
        assert place_of_note(leaning, (101, 100), (20, 6), 2) == place_of_note(
            _CUT, (101, 100), (20, 6), 2
        )

    def test_it_has_none_where_there_is_no_room(self) -> None:
        assert place_of_note(_CUT, (100, 100), (70, 6), 2) is None
        assert place_of_note(_CUT, (100, 100), (20, 30), 2) is None

    def test_it_has_none_where_no_corner_is_empty(self) -> None:
        assert place_of_note(_SQUARE, (40, 40), (1, 1), 0) is None

    def test_its_words_are_as_large_as_their_font_and_line_count_make_them(self) -> None:
        one = size_drawn(note_words("first panel", INTRO_PUB_TEXT_ITALIC_FONT_FILE, 14))
        two = size_drawn(note_words("first panel\nout", INTRO_PUB_TEXT_ITALIC_FONT_FILE, 14))
        half = size_drawn(note_words("first panel", INTRO_PUB_TEXT_ITALIC_FONT_FILE, 7))
        assert one[0] == two[0]
        assert two[1] > 1.8 * one[1]
        assert half[0] == pytest.approx(one[0] / 2, rel=0.05)

    def test_turned_they_take_the_room_they_are_said_to_and_are_cream(self) -> None:
        words = note_words("The first panel", INTRO_PUB_TEXT_ITALIC_FONT_FILE, 14)
        width, height = size_drawn(words)
        turned = turned_words(words, 90)
        assert turned.size == pytest.approx((height, width), abs=1.5)
        assert _pixel(turned_words(words, 30), (0, 0)) == (*MARK_RGB, 0)
        opacity = turned.getchannel("A").getextrema()
        assert opacity[0] == 0
        assert opacity[1] > 200  # ty: ignore[unsupported-operator]

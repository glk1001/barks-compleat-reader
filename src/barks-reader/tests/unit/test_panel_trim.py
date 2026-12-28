"""Tests for trimming a panel cut from its page down to its art."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_reader.core.panel_trim import art_mask, is_rectangle, outline_art_mask, trimmed
from PIL import Image, ImageDraw

if TYPE_CHECKING:
    from collections.abc import Sequence

_CREAM = (247, 240, 225)
_RED = (230, 30, 40)
_BLACK = (0, 0, 0)
_BLUE = (40, 110, 220)
_BROWN = (150, 90, 60)
_OPAQUE = 255
_CLEAR = 0
_SIZE = (300, 200)
# The panels drawn here: this much cream gutter, then this much black border.
_GUTTER = 6
_BORDER = 4
# Where they are cut: past the gutter, the border, and the margin for its paler pixels.
_CUT = _GUTTER + _BORDER + 2


def _panel(
    size: tuple[int, int] = _SIZE, lean: int = 0, gutter: int = _GUTTER, border: int = _BORDER
) -> Image.Image:
    """Return a box round a red panel with a black border, on cream; its sides may lean."""
    box = Image.new("RGB", size, _CREAM)
    width, height = size
    inside = gutter + border
    ImageDraw.Draw(box).polygon(
        [
            (gutter + lean, gutter),
            (width - 1 - gutter, gutter),
            (width - 1 - gutter - lean, height - 1 - gutter),
            (gutter, height - 1 - gutter),
        ],
        fill=_BLACK,
    )
    ImageDraw.Draw(box).polygon(
        [
            (inside + lean, inside),
            (width - 1 - inside, inside),
            (width - 1 - inside - lean, height - 1 - inside),
            (inside, height - 1 - inside),
        ],
        fill=_RED,
    )
    return box


def _alpha(mask: Image.Image, at: tuple[int, int]) -> int:
    value = mask.getpixel(at)
    assert isinstance(value, int)
    return value


def _colours(panel: Image.Image) -> set[tuple[int, ...]]:
    """Return the colours of a trimmed panel's opaque pixels."""
    colours = panel.getcolors(panel.width * panel.height) or []
    return {
        tuple(colour[:3])
        for _, colour in colours
        if isinstance(colour, tuple) and colour[3] == _OPAQUE
    }


class TestTheBorder:
    def test_the_gutter_and_the_border_are_cut_away(self) -> None:
        mask = art_mask(_panel())
        assert _alpha(mask, (2, 100)) == _CLEAR  # the gutter
        assert _alpha(mask, (_GUTTER + 1, 100)) == _CLEAR  # the border
        assert _alpha(mask, (_CUT - 1, 100)) == _CLEAR  # its paler inside edge
        assert _alpha(mask, (_CUT, 100)) == _OPAQUE
        assert _alpha(mask, (150, _CUT)) == _OPAQUE

    def test_what_is_left_is_only_the_art(self) -> None:
        box = _panel()
        panel = trimmed(box, art_mask(box))
        assert panel.size == (_SIZE[0] - 2 * _CUT, _SIZE[1] - 2 * _CUT)
        assert _colours(panel) == {_RED}

    def test_a_leaning_border_is_cut_past_where_it_leans_furthest(self) -> None:
        box = _panel(lean=2)
        assert _colours(trimmed(box, art_mask(box))) == {_RED}

    def test_art_that_breaks_out_over_the_border_is_kept(self) -> None:
        """A sound effect's letters over the top border: the paper around them goes."""
        box = _panel()
        ImageDraw.Draw(box).rectangle((120, 0, 150, 40), fill=_BLUE)
        mask = art_mask(box)
        assert _alpha(mask, (135, 1)) == _OPAQUE
        assert _alpha(mask, (60, 1)) == _CLEAR
        assert _alpha(mask, (60, _GUTTER + 1)) == _CLEAR

    def test_a_border_that_dark_art_runs_into_is_still_cut(self) -> None:
        """Black art against the border hides how thick it is: it is taken as usual."""
        box = _panel()
        ImageDraw.Draw(box).rectangle((_GUTTER, 0, 60, _SIZE[1] - 1), fill=_BLACK)
        mask = art_mask(box)
        assert _alpha(mask, (2, 100)) == _CLEAR
        assert _alpha(mask, (_GUTTER + 6, 100)) == _CLEAR
        assert _alpha(mask, (40, 100)) == _OPAQUE

    def test_dark_colour_is_art_and_not_the_borders_ink(self) -> None:
        box = _panel()
        inside = _GUTTER + _BORDER
        ImageDraw.Draw(box).rectangle((inside, inside, 60, _SIZE[1] - 1 - inside), fill=_BROWN)
        assert _alpha(art_mask(box), (_CUT, 100)) == _OPAQUE

    def test_a_panel_with_no_border_is_left_whole(self) -> None:
        """A sky with no border round it, on paper: the paper is the panel's own."""
        box = Image.new("RGB", _SIZE, _CREAM)
        ImageDraw.Draw(box).ellipse((100, 60, 200, 140), fill=_RED)
        assert art_mask(box).getextrema() == (_OPAQUE, _OPAQUE)

    def test_a_line_leaning_more_than_a_border_does_is_not_one(self) -> None:
        """Real borders lean under 1%: an edge whose line leans 5% is art, and left."""
        box = _panel(lean=10)
        mask = art_mask(box)
        assert _alpha(mask, (2, 100)) == _OPAQUE  # the left gutter, by a leaning line
        assert _alpha(mask, (150, 2)) == _CLEAR  # the top, which does not lean

    def test_an_edge_mostly_without_a_border_is_left(self) -> None:
        box = Image.new("RGB", _SIZE, _RED)
        ImageDraw.Draw(box).rectangle((0, 0, _GUTTER - 1, 30), fill=_CREAM)
        ImageDraw.Draw(box).rectangle((_GUTTER, 0, _GUTTER + _BORDER - 1, 30), fill=_BLACK)
        assert art_mask(box).getextrema() == (_OPAQUE, _OPAQUE)

    def test_a_border_further_in_than_the_band_is_not_looked_for(self) -> None:
        """5% of 300 is 15: a border past it is art, a frame drawn in the picture."""
        box = _panel(gutter=20)
        assert art_mask(box).getextrema() == (_OPAQUE, _OPAQUE)

    def test_on_a_bigger_scan_the_lengths_grow_with_it(self) -> None:
        box = _panel((600, 400), gutter=2 * _GUTTER, border=2 * _BORDER)
        mask = art_mask(box, scale=2.0)
        assert _alpha(mask, (2 * _CUT - 1, 200)) == _CLEAR
        assert _alpha(mask, (2 * _CUT, 200)) == _OPAQUE


class TestTheOutline:
    # An L: the box's left half, and its bottom half.
    _L_SHAPE = ((0, 0), (50, 0), (50, 50), (100, 50), (100, 100), (0, 100))

    def test_inside_the_outline_and_its_border_is_kept(self) -> None:
        mask = outline_art_mask(self._L_SHAPE, (101, 101), (0, 0), (1.0, 1.0))
        assert _alpha(mask, (25, 25)) == _OPAQUE
        assert _alpha(mask, (75, 75)) == _OPAQUE
        assert _alpha(mask, (75, 25)) == _CLEAR  # outside the L
        assert _alpha(mask, (2, 25)) == _CLEAR  # on its border

    def test_it_is_moved_to_the_box_and_scaled_to_the_scan(self) -> None:
        outline = [(100 + x, 50 + y) for x, y in self._L_SHAPE]
        mask = outline_art_mask(outline, (202, 202), (200, 100), (2.0, 2.0))
        assert _alpha(mask, (50, 50)) == _OPAQUE
        assert _alpha(mask, (150, 50)) == _CLEAR
        assert _alpha(mask, (150, 150)) == _OPAQUE

    @pytest.mark.parametrize(
        ("outline", "expected"),
        [
            pytest.param([(0, 0), (500, 0), (500, 500), (0, 500)], True, id="square"),
            pytest.param([(0, 0), (500, 9), (491, 500), (9, 491)], True, id="by hand"),
            pytest.param([(0, 0), (500, 0), (500, 500)], False, id="triangle"),
            pytest.param(_L_SHAPE, False, id="L"),
            # KA-RASH's own, of volume 9: its left side leans by a half.
            pytest.param(
                [(864, 1509), (1973, 1515), (1972, 878), (1200, 875)], False, id="leaning side"
            ),
            pytest.param([(0, 0), (500, 50), (500, 500), (0, 500)], False, id="leaning top"),
        ],
    )
    def test_a_rectangle_has_four_corners_and_no_leaning_side(
        self, outline: Sequence[tuple[int, int]], expected: bool
    ) -> None:
        assert is_rectangle(outline) is expected


class TestTrimmed:
    def test_it_is_cut_down_to_what_the_mask_keeps(self) -> None:
        box = Image.new("RGB", (100, 80), _RED)
        mask = Image.new("L", (100, 80), _CLEAR)
        mask.paste(_OPAQUE, (10, 20, 60, 70))
        panel = trimmed(box, mask)
        assert panel.mode == "RGBA"
        assert panel.size == (50, 50)
        assert _colours(panel) == {_RED}

    def test_what_is_cleared_inside_it_is_transparent(self) -> None:
        box = Image.new("RGB", (100, 80), _RED)
        mask = Image.new("L", (100, 80), _OPAQUE)
        mask.paste(_CLEAR, (0, 0, 10, 10))
        panel = trimmed(box, mask)
        assert panel.size == (100, 80)
        assert panel.getpixel((5, 5)) == (*_RED, _CLEAR)

    def test_with_nothing_kept_the_box_is_whole(self) -> None:
        box = Image.new("RGB", (100, 80), _RED)
        assert trimmed(box, Image.new("L", (100, 80), _CLEAR)).size == (100, 80)

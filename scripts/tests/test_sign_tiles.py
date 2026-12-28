"""Tests for the reading of the wall of signs' choices, and the finding of each line's sign."""

from __future__ import annotations

from dataclasses import replace

import pytest
from sign_tiles import CHOICES_FILE, Sign, SignLine, left_off, pick_signs, read_signs
from sound_effect_tiles import Box, ChoicesError, Place
from wall_crops import Crop, Picture

PLACE = Place(9, "152", 8)
ELSEWHERE = Place(9, "157", 3)
# A panel whose hundredths are ten pixels each.
PANEL = Box(100, 200, 1100, 1200)
CROP = Crop(30, 30, 60, 60)
# Lettering on the border of its panel, or out past it, at each side.
AT_AN_EDGE = {
    "on the top border": Box(400, 201, 700, 300),
    "past the left": Box(80, 600, 400, 700),
    "past the top": Box(400, 180, 700, 300),
    "past the right": Box(800, 600, 1120, 700),
    "past the foot": Box(400, 1100, 700, 1220),
}
LINE = SignLine("KEEP OUT!", "Warnings and notices", Picture(PLACE))


def sign(words: str = "KEEP OUT!", place: Place = PLACE, **changes: object) -> Sign:
    """Return some lettering in the middle of a panel."""
    one = Sign(words, "Lost in the Andes!", "7", place, Box(400, 600, 700, 700), PANEL)
    return replace(one, **changes)


class TestReadSigns:
    def test_each_line_is_under_its_heading(self) -> None:
        text = (
            "# A note\n\n[For sale]\nPIES = 9/152/8\n\n"
            "[Warnings and notices]\nKEEP OUT! = 9/152/8 @ 30 30 60 60  # a head over it"
        )
        assert read_signs(text) == [
            SignLine("PIES", "For sale", Picture(PLACE)),
            SignLine("KEEP OUT!", "Warnings and notices", Picture(PLACE, CROP), "a head over it"),
        ]

    @pytest.mark.parametrize("words", ["$1 = 4 PIES", "ROOM #9", '"PIES" + CAKES'])
    def test_the_words_may_have_the_line_s_own_marks_in_them(self, words: str) -> None:
        (line,) = read_signs(f"[For sale]\n{words} = 9/152/8  # note")
        assert (line.words, line.note) == (words, "note")

    @pytest.mark.parametrize("line", ["PIES", "PIES = 9/152", "= 9/152/8", "PIES = drop"])
    def test_a_line_that_is_no_sign_is_refused(self, line: str) -> None:
        with pytest.raises(ChoicesError, match="Line 2 is not"):
            read_signs(f"[For sale]\n{line}")

    def test_a_line_under_no_heading_is_refused(self) -> None:
        with pytest.raises(ChoicesError, match=r'Line 1 is under no "\[heading\]"'):
            read_signs("PIES = 9/152/8")

    def test_a_kind_there_is_not_is_refused(self) -> None:
        with pytest.raises(ChoicesError, match=r'Line 1 is not one of the kinds .*"\[Pies\]"'):
            read_signs("[Pies]\nPIES = 9/152/8")

    def test_the_same_words_twice_are_refused(self) -> None:
        with pytest.raises(ChoicesError, match='Line 3 is a second one for "PIES"'):
            read_signs("[For sale]\nPIES = 9/152/8\nPIES = 9/157/3")

    def test_the_repo_s_own_file_can_be_read(self) -> None:
        assert read_signs(CHOICES_FILE.read_text(encoding="utf-8"))


class TestPickSigns:
    def test_the_lettering_s_own_box_is_cut_where_the_line_has_none(self) -> None:
        (tile,) = pick_signs([LINE], [sign()])
        assert tile.crop == sign().crop
        assert tile.cut_box.overlap(sign().box) == sign().box

    @pytest.mark.parametrize("lettering", AT_AN_EDGE.values(), ids=AT_AN_EDGE)
    def test_lettering_at_its_panel_s_edge_is_cut_whole(self, lettering: Box) -> None:
        (tile,) = pick_signs([LINE], [sign(box=lettering)])
        assert tile.cut_box.overlap(lettering) == lettering

    @pytest.mark.parametrize("lettering", AT_AN_EDGE.values(), ids=AT_AN_EDGE)
    def test_the_box_proposed_for_it_can_be_a_line_s(self, lettering: Box) -> None:
        crop = sign(box=lettering).crop
        (line,) = read_signs(f"[For sale]\nPIES = {PLACE} @ {crop}")
        assert line.picture.crop == crop

    def test_a_line_s_box_is_cut_as_it_stands(self) -> None:
        (tile,) = pick_signs([replace(LINE, picture=Picture(PLACE, CROP))], [sign()])
        assert tile.crop == CROP
        assert tile.cut_box == CROP.box_in(PANEL)

    def test_the_same_words_in_other_panels_are_there_to_choose_the_biggest_first(self) -> None:
        small = sign(place=ELSEWHERE)
        big = sign(place=Place(1, "010", 1), box=Box(200, 300, 900, 900))
        again = sign(box=Box(400, 600, 500, 700))
        other_points = sign("KEEP OUT", Place(2, "010", 1))
        (tile,) = pick_signs([LINE], [small, big, again, other_points, sign()])
        assert tile.sign == sign()
        assert tile.others == (big, small)

    def test_every_line_whose_sign_is_not_there_is_named(self) -> None:
        lines = [LINE, replace(LINE, words="PIES"), replace(LINE, words="CAKES")]
        with pytest.raises(ChoicesError, match=r'"PIES" is not lettered at 9/152/8; "CAKES" is'):
            pick_signs(lines, [sign()])


def test_what_is_left_off_is_what_no_tile_says() -> None:
    signs = [
        sign(),
        sign("Keep out", ELSEWHERE),
        sign("PIES"),
        sign("PIES", ELSEWHERE, box=Box(200, 300, 900, 900)),
        sign("HOT PIES"),
        sign("..."),
    ]
    off = left_off(signs, pick_signs([LINE], signs))
    assert [(one.words, one.place) for one in off] == [("HOT PIES", PLACE), ("PIES", ELSEWHERE)]

"""Tests for the reading and the working out of the boxes the walls' tiles are cut from."""

from __future__ import annotations

import pytest
from sound_effect_tiles import Box, ChoicesError, Place
from wall_crops import WHOLE_PANEL, Crop, Picture, entries, inside_border, read_picture

PLACE = Place(9, "152", 8)
# A panel whose hundredths are ten pixels each.
PANEL = Box(100, 200, 1100, 1200)


@pytest.mark.parametrize("picture", [Picture(PLACE), Picture(PLACE, Crop(30, 30, 60, 60))])
def test_a_picture_is_written_as_it_is_read(picture: Picture) -> None:
    assert read_picture(str(picture), 1) == picture


@pytest.mark.parametrize("text", ["", "drop", "9/152", "9/152/8 @ 1 2 3", "9/152/8 1 2 3 4"])
def test_anything_else_is_no_picture(text: str) -> None:
    assert read_picture(text, 1) is None


@pytest.mark.parametrize("box", ["60 30 30 60", "30 30 101 60", "30 30 34 60"])
def test_a_box_that_is_no_box_of_the_panel_is_refused(box: str) -> None:
    with pytest.raises(ChoicesError, match="Line 7 has a box that is too small, or not in"):
        read_picture(f"9/152/8 @ {box}", 7)


def test_a_box_of_the_page_is_the_part_of_the_panel_it_is() -> None:
    crop = Crop(10, 20, 60, 90)
    box = crop.box_in(PANEL)
    assert box == Box(200, 400, 700, 1100)
    assert Crop.of(box, PANEL) == crop


@pytest.mark.parametrize(
    ("box", "crop"),
    [
        (Box(90, 190, 600, 700), Crop(0, 0, 50, 50)),
        (Box(600, 700, 1120, 1220), Crop(50, 50, 100, 100)),
    ],
    ids=["left and top", "right and foot"],
)
def test_what_breaks_out_of_the_panel_is_no_part_of_it(box: Box, crop: Crop) -> None:
    assert Crop.of(box, PANEL) == crop
    assert read_picture(f"9/152/8 @ {crop}", 1) == Picture(PLACE, crop)


def test_the_whole_panel_is_without_its_border() -> None:
    assert WHOLE_PANEL.box_in(PANEL) == inside_border(PANEL) == Box(108, 208, 1092, 1192)


def test_the_lines_that_say_something_have_their_number_and_their_note() -> None:
    text = "# By kind\n\nZippo = 9/152/8  # which?\nAnnie = drop"
    assert list(entries(text)) == [
        (3, "Zippo = 9/152/8", "which?"),
        (4, "Annie = drop", ""),
    ]

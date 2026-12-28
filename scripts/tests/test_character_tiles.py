"""Tests for the ranking of the wall of characters' panels, and the box each tile is cut from."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from character_tiles import (
    BOXES_FILE,
    CHOICES_FILE,
    MAX_ASPECT,
    MIN_ASPECT,
    Sighting,
    check_names,
    picture_of,
    ranked,
    read_notes,
    read_own_pictures,
    read_pictures,
    tile_crop,
)
from sound_effect_tiles import Box, ChoicesError, Place
from wall_crops import WHOLE_PANEL, Crop, Picture

if TYPE_CHECKING:
    from pathlib import Path

PLACE = Place(9, "152", 8)
OTHER_PLACE = Place(9, "157", 3)
# A panel whose hundredths are ten pixels each.
PANEL = Box(100, 200, 1100, 1200)
CROP = Crop(30, 30, 60, 60)


def sighting(number: int = 1, **changes: object) -> Sighting:
    """Return a panel the character speaks in alone."""
    one = Sighting(
        title="Lost in the Andes!",
        story_page="7",
        place=Place(7, "042", number),
        panel=PANEL,
        lines=("HELLO!",),
        is_placed=True,
    )
    return replace(one, **changes)


class TestRanked:
    @pytest.mark.parametrize(
        "worse",
        [
            {"is_placed": False},
            {"others": ("Donald",)},
            {"panel": Box(0, 0, 300, 300)},
            {"panel": Box(0, 0, 2000, 700)},
            {"texts": (Box(100, 200, 1100, 900),)},
        ],
        ids=["nothing points to them", "in company", "small", "wide", "full of words"],
    )
    def test_a_panel_less_likely_to_do_comes_after(self, worse: dict[str, object]) -> None:
        poor, good = sighting(1, **worse), sighting(2)
        assert ranked([poor, good]) == [good, poor]

    def test_panels_the_character_is_only_marked_on_come_last_in_page_order(self) -> None:
        silent = [sighting(panel, lines=(), is_placed=False) for panel in (3, 2)]
        speaking = sighting(4, is_placed=False, others=("Donald", "Scrooge", "Daisy"))
        assert ranked([*silent, speaking]) == [speaking, silent[1], silent[0]]

    def test_one_a_story_has_the_best_of_each(self) -> None:
        poor, good = sighting(1, others=("Donald",)), sighting(2)
        elsewhere = sighting(3, title="Vacation Time", is_placed=False)
        assert ranked([poor, elsewhere, good], one_a_story=True) == [good, elsewhere]


class TestReadPictures:
    def test_each_kind_of_line(self) -> None:
        text = (
            "# A note\n\nZippo = 9/152/8\nSharky = 9/152/8 @ 30 30 60 60\nJoe (Pool Sharks) = drop"
        )
        assert read_pictures(text) == {
            "Zippo": Picture(PLACE),
            "Sharky": Picture(PLACE, CROP),
            "Joe (Pool Sharks)": None,
        }

    def test_a_picture_is_written_as_it_is_read(self) -> None:
        for picture in (Picture(PLACE), Picture(PLACE, CROP)):
            assert read_pictures(f"Zippo = {picture}") == {"Zippo": picture}

    @pytest.mark.parametrize(
        "line",
        [
            "Zippo",
            "Zippo = 9/152",
            "= 9/152/8",
            "Zippo = 9/152/8 @ 1 2 3",
            "Zippo = 9/152/8 1 2 3 4",
            "Zippo = zippo.gif",
            "Zippo = 9/152/8 zippo.png",
            "Zippo = drop with zippo.png",
            "Zippo = ../zippo.png",
        ],
    )
    def test_a_line_that_is_neither_is_refused(self, line: str) -> None:
        with pytest.raises(ChoicesError, match="Line 1 is not"):
            read_pictures(line)

    @pytest.mark.parametrize("box", ["60 30 30 60", "30 60 60 30", "30 30 101 60", "30 30 34 60"])
    def test_a_box_that_is_no_box_of_the_panel_is_refused(self, box: str) -> None:
        with pytest.raises(ChoicesError, match="Line 1 has a box that is too small, or not in"):
            read_pictures(f"Zippo = 9/152/8 @ {box}")

    def test_what_follows_a_hash_is_a_doubt(self) -> None:
        text = "# By the alphabet\nSharky = drop\nZippo = 9/152/8  # one of three: which?\n"
        assert read_pictures(text) == {"Sharky": None, "Zippo": Picture(PLACE)}
        assert read_notes(text) == {"Zippo": "one of three: which?"}

    @pytest.mark.parametrize("line", ["Zippo = 9/152/8", "Zippo = zippo.png"])
    def test_a_second_line_for_a_name_is_refused(self, line: str) -> None:
        with pytest.raises(ChoicesError, match='Line 2 is a second one for "Zippo"'):
            read_pictures(f"Zippo = drop\n{line}")

    def test_a_picture_of_the_maintainer_s_own_is_named_with_or_without_a_panel(self) -> None:
        text = (
            "Zippo = Zippo the clown.PNG\n"
            "Sharky = 9/152/8 @ 30 30 60 60 with sharky.jpg  # sharper\n"
            "Annie = 9/152/8\n"
            "Ajax = drop"
        )
        assert read_own_pictures(text) == {"Zippo": "Zippo the clown.PNG", "Sharky": "sharky.jpg"}
        assert read_pictures(text) == {
            "Sharky": Picture(PLACE, CROP),
            "Annie": Picture(PLACE),
            "Ajax": None,
        }

    def test_a_name_that_is_no_character_is_refused(self) -> None:
        check_names({"Zippo": None}, ["Zippo", "Sharky"], CHOICES_FILE)
        with pytest.raises(ChoicesError, match=r"character_tile_choices.txt has names .*: Zip\."):
            check_names({"Zip": None}, ["Zippo"], CHOICES_FILE)

    @pytest.mark.parametrize("file", [BOXES_FILE, CHOICES_FILE])
    def test_the_repo_s_own_files_can_be_read(self, file: Path) -> None:
        assert read_pictures(file.read_text(encoding="utf-8"))


class TestPictureOf:
    proposed = Picture(PLACE, CROP)

    def test_the_proposed_one_with_no_choice(self) -> None:
        assert picture_of("Zippo", self.proposed, {"Sharky": None}) == self.proposed
        assert picture_of("Zippo", None, {}) is None

    @pytest.mark.parametrize(
        ("choice", "expected"),
        [
            (None, None),
            (Picture(PLACE, Crop(1, 2, 50, 60)), Picture(PLACE, Crop(1, 2, 50, 60))),
            (Picture(PLACE), proposed),
            (Picture(OTHER_PLACE), Picture(OTHER_PLACE, WHOLE_PANEL)),
        ],
        ids=["dropped", "a box", "the same panel", "another panel"],
    )
    def test_a_choice_wins(self, choice: Picture | None, expected: Picture | None) -> None:
        assert picture_of("Zippo", self.proposed, {"Zippo": choice}) == expected


class TestTileCrop:
    def test_a_margin_is_added_all_round(self) -> None:
        assert tile_crop(CROP, PANEL, []) == Crop(28, 28, 62, 62)

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (Box(300, 400, 800, 475), Crop(28, 30, 62, 62)),
            (Box(725, 400, 900, 900), Crop(28, 28, 60, 62)),
        ],
        ids=["above", "at the right"],
    )
    def test_the_margin_stops_at_a_balloon(self, text: Box, expected: Crop) -> None:
        assert tile_crop(CROP, PANEL, [text]) == expected

    def test_a_balloon_already_in_the_box_does_not_stop_it(self) -> None:
        assert tile_crop(CROP, PANEL, [Box(450, 450, 650, 550)]) == Crop(28, 28, 62, 62)

    def test_it_stays_inside_the_panel_s_border(self) -> None:
        assert tile_crop(WHOLE_PANEL, PANEL, []) == Crop(1, 1, 99, 99)

    @pytest.mark.parametrize(
        "crop", [Crop(45, 10, 55, 90), Crop(1, 10, 11, 90), Crop(10, 45, 90, 55)]
    )
    def test_a_box_too_narrow_or_too_low_is_given_a_tile_s_shape(self, crop: Crop) -> None:
        box = tile_crop(crop, PANEL, []).box_in(PANEL)
        assert MIN_ASPECT - 0.03 <= box.width / box.height <= MAX_ASPECT + 0.05
        whole = crop.box_in(PANEL)
        assert box.overlap(whole) == whole

    def test_it_is_widened_away_from_a_balloon(self) -> None:
        # What is wanted is some 45 more wide, and there are 38 at the left.
        narrow, text = Crop(40, 30, 50, 70), Box(640, 200, 1100, 1200)
        assert tile_crop(narrow, PANEL, [text]).right <= 52  # noqa: PLR2004
        assert tile_crop(narrow, PANEL, []).right > 58  # noqa: PLR2004

    def test_it_is_widened_over_balloons_where_there_is_no_other_way(self) -> None:
        narrow = Crop(40, 10, 50, 90)
        texts = [Box(640, 200, 1100, 1200), Box(100, 200, 460, 1200)]
        box = tile_crop(narrow, PANEL, texts).box_in(PANEL)
        assert box.width / box.height >= MIN_ASPECT - 0.03

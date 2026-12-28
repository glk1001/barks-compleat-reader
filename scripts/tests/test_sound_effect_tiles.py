"""Tests for the picking and cutting of the sound effects wall's tiles."""

# cspell:ignore BZZZZZ Bzzz CLIK CLUK TOCK

from __future__ import annotations

from collections import Counter

import pytest
from sound_effect_tiles import (
    CHOICES_FILE,
    MAX_ASPECT,
    MIN_ASPECT,
    Box,
    ChoicesError,
    Lettering,
    Place,
    crop_box,
    pick_tiles,
    ranked,
    read_choices,
    wall_counts,
    wall_words,
)

PANEL = Box(100, 100, 1000, 700)


def lettered(
    *words: str,
    page: str = "010",
    panel: int = 1,
    group_id: str = "1",
    size: int = 100,
    at: tuple[int, int] = (300, 300),
    num_lettered: int = 1,
) -> Lettering:
    """Return a sound effect twice as wide as it is tall, at a corner of PANEL's page."""
    x, y = at
    box = Box(x, y, x + 2 * size, y + size)
    place = Place(1, page, panel)
    return Lettering("A Story", "3", place, group_id, words, num_lettered, box, PANEL)


def test_the_box_around_some_lettering_is_upright_and_in_whole_pixels() -> None:
    """The OCR has four corners, which lean as the lettering does."""
    leaning = [[110.4, 52.0], [300.6, 40.2], [310.0, 98.7], [120.0, 111.0]]
    assert Box.around(leaning) == Box(110, 40, 310, 111)


class TestWallWords:
    def test_a_letter_drawn_out_is_cut_to_two(self) -> None:
        assert wall_words("BZZZZZ") == wall_words("Bzzz!") == ("BZZ",)

    def test_a_double_letter_and_a_single_are_two_words(self) -> None:
        assert wall_words("POOF POF") == ("POOF", "POF")

    def test_a_word_said_again_is_there_once(self) -> None:
        assert wall_words("RAP! RAP! TAP!") == ("RAP", "TAP")

    def test_two_that_are_one_when_cut_are_there_once(self) -> None:
        assert wall_words("RRRR RRR") == ("RR",)

    def test_counts_are_of_effects(self) -> None:
        assert wall_counts(["BANG! BANG!", "BANG!", "POW"]) == Counter({"BANG": 2, "POW": 1})


class TestCropBox:
    def test_takes_in_some_of_the_drawing(self) -> None:
        lettering = Box(400, 300, 600, 400)

        crop = crop_box(lettering, PANEL)

        assert crop.overlap(PANEL) == crop
        assert crop.overlap(lettering) == lettering
        assert crop.width > lettering.width
        assert crop.height > lettering.height

    @pytest.mark.parametrize(
        "lettering",
        [Box(200, 380, 900, 420), Box(500, 200, 540, 600), Box(500, 300, 600, 400)],
        ids=["wide", "tall", "square"],
    )
    def test_is_a_tiles_shape(self, lettering: Box) -> None:
        crop = crop_box(lettering, PANEL)

        assert MIN_ASPECT - 0.01 <= crop.width / crop.height <= MAX_ASPECT + 0.01

    def test_by_the_border_is_moved_and_not_made_smaller(self) -> None:
        in_the_middle = crop_box(Box(400, 300, 600, 400), PANEL)

        in_the_corner = crop_box(Box(110, 110, 310, 210), PANEL)

        assert (in_the_corner.width, in_the_corner.height) == (
            in_the_middle.width,
            in_the_middle.height,
        )
        assert in_the_corner.overlap(PANEL) == in_the_corner

    def test_lettering_out_of_its_panel_is_kept_whole(self) -> None:
        lettering = Box(60, 80, 400, 250)

        assert crop_box(lettering, PANEL).overlap(lettering) == lettering

    def test_lettering_as_big_as_its_panel_is_the_panel(self) -> None:
        assert crop_box(PANEL, PANEL) == PANEL


class TestLettering:
    def test_is_in_its_panel(self) -> None:
        assert lettered("POW").is_in_its_panel

    def test_is_in_some_other_panel(self) -> None:
        assert not lettered("POW", at=(1100, 300)).is_in_its_panel

    def test_the_same_spot_of_two_pages_is_two_pictures(self) -> None:
        assert not lettered("POW", page="010").is_same_picture_as(lettered("POW", page="011"))

    def test_side_by_side_is_one_picture_and_far_apart_is_two(self) -> None:
        pow_ = lettered("POW", at=(200, 200))

        assert pow_.is_same_picture_as(lettered("BAM", at=(230, 210)))
        assert not pow_.is_same_picture_as(lettered("BAM", at=(700, 500)))


class TestRanked:
    def test_the_biggest_is_first(self) -> None:
        small, big = lettered("POW", size=50), lettered("POW", panel=2, size=150)

        assert ranked("POW", [small, big]) == [big, small]

    def test_alone_is_before_bigger_with_another_word(self) -> None:
        alone, crowded = lettered("POW", size=50), lettered("POW", "BAM", panel=2, size=150)

        assert ranked("POW", [crowded, alone]) == [alone, crowded]

    def test_once_is_before_bigger_and_said_again(self) -> None:
        once, again = lettered("POW", size=50), lettered("POW", panel=2, size=150, num_lettered=3)
        crowded = lettered("POW", "BAM", panel=3, size=200, num_lettered=2)

        assert ranked("POW", [crowded, again, once]) == [once, again, crowded]

    def test_a_panel_is_there_once_for_the_better(self) -> None:
        small, big = lettered("POW", size=50), lettered("POW", group_id="2", size=150)

        assert ranked("POW", [small, big]) == [big]


class TestReadChoices:
    def test_reads_places_and_drops(self) -> None:
        text = "# A comment\n\nSNAP = 12/045/7\nKA-POW=drop\n"

        assert read_choices(text) == {"SNAP": Place(12, "045", 7), "KA-POW": None}

    def test_a_place_is_written_as_it_is_read(self) -> None:
        assert read_choices(f"SNAP = {Place(12, '045', 7)}") == {"SNAP": Place(12, "045", 7)}

    @pytest.mark.parametrize("line", ["SNAP", "SNAP = ", "SNAP = 12/045", "= drop", "SNAP drop"])
    def test_a_line_that_cannot_be_read(self, line: str) -> None:
        with pytest.raises(ChoicesError, match="Line 2"):
            read_choices(f"# A comment\n{line}\n")

    def test_a_second_choice_for_a_word(self) -> None:
        with pytest.raises(ChoicesError, match='second choice for "SNAP"'):
            read_choices("SNAP = drop\nSNAP = 12/045/7\n")

    def test_the_choices_made_can_be_read(self) -> None:
        read_choices(CHOICES_FILE.read_text(encoding="utf-8"))


class TestPickTiles:
    def test_the_most_used_is_first_then_by_the_alphabet(self) -> None:
        letterings = [
            lettered(word, page=page) for word, page in (("ZIP", "1"), ("POW", "2"), ("BAM", "3"))
        ]

        tiles = pick_tiles(letterings, {"POW": 5, "ZIP": 1, "BAM": 1}, {})

        assert [(tile.word, tile.count) for tile in tiles] == [("POW", 5), ("BAM", 1), ("ZIP", 1)]

    def test_a_tile_has_the_words_other_letterings(self) -> None:
        big, small = lettered("POW", size=150), lettered("POW", page="011", size=50)

        (tile,) = pick_tiles([small, big], {"POW": 2}, {})

        assert (tile.lettering, tile.others) == (big, (small,))

    def test_a_word_with_other_letterings_leaves_a_picture_to_one_without(self) -> None:
        both = lettered("TICK", "CLIK", size=150)
        tick = lettered("TICK", "TOCK", page="011", size=50)

        tiles = pick_tiles([both, tick], {"TICK": 2, "CLIK": 1, "TOCK": 1}, {})

        # TOCK, with one lettering, is before TICK, with two, and has the other picture.
        assert {tile.word: tile.lettering for tile in tiles} == {"CLIK": both, "TOCK": tick}

    def test_a_word_whose_picture_is_taken_is_on_that_tile(self) -> None:
        both = lettered("CLIK", "CLUK")

        (tile,) = pick_tiles([both], {"CLIK": 1, "CLUK": 1}, {})

        assert (tile.word, tile.also) == ("CLIK", ("CLUK",))

    def test_a_choice_is_the_picture(self) -> None:
        big, small = lettered("POW", size=150), lettered("POW", page="011", size=50)

        (tile,) = pick_tiles([big, small], {"POW": 2}, {"POW": small.place})

        assert (tile.lettering, tile.others) == (small, (big,))

    def test_a_choice_takes_the_picture_from_another_word(self) -> None:
        both = lettered("TICK", "CLIK")
        tick = lettered("TICK", page="011")

        (tile,) = pick_tiles([both, tick], {"TICK": 2, "CLIK": 1}, {"TICK": both.place})

        assert (tile.word, tile.lettering, tile.also) == ("TICK", both, ("CLIK",))

    def test_a_dropped_word_has_no_tile_and_is_on_no_other(self) -> None:
        tiles = pick_tiles([lettered("CLIK", "CLUK")], {"CLIK": 1, "CLUK": 1}, {"CLIK": None})

        assert [(tile.word, tile.also) for tile in tiles] == [("CLUK", ())]

    def test_a_choice_for_a_word_lettered_nowhere(self) -> None:
        with pytest.raises(ChoicesError, match='"BAM", which is lettered nowhere'):
            pick_tiles([lettered("POW")], {"POW": 1}, {"BAM": None})

    def test_a_choice_of_a_place_without_the_word(self) -> None:
        with pytest.raises(ChoicesError, match="1/099/3, where it is not lettered"):
            pick_tiles([lettered("POW")], {"POW": 1}, {"POW": Place(1, "099", 3)})

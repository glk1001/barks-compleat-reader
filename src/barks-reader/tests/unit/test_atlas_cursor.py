"""Tests for where the reader is in the atlas and what each key does from there."""
# ruff: noqa: SLF001

from __future__ import annotations

from unittest.mock import patch

import pytest
from barks_reader.core import atlas_cursor as cursor_module
from barks_reader.core.atlas import (
    ARROW_KEYS,
    OPPOSITE_ARROW,
    REGIONS,
    ROW_SHARE,
    Pin,
    Region,
    arrow_moves,
    build_pins,
    pins_in,
    pins_in_no_region,
)
from barks_reader.core.atlas_cursor import AtlasCursor, Outcome, things_on
from barks_reader.core.atlas_map import ATLAS_MAPS, AtlasMap
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_TAB,
    KEY_UP,
)

PINS = build_pins()
WORLD = ATLAS_MAPS[0]
NORTH_AMERICA, EUROPE = REGIONS[0], REGIONS[2]
EUROPE_MAP = ATLAS_MAPS[3]


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


ITALY = _pin("Italy")
GREECE = _pin("Greece")
ATLANTIS = _pin("Atlantis")


@pytest.fixture
def cursor() -> AtlasCursor:
    return AtlasCursor(PINS)


@pytest.fixture
def in_europe(cursor: AtlasCursor) -> AtlasCursor:
    assert cursor.choose(EUROPE) is Outcome.INTO_REGION
    return cursor


class TestWhatTheFocusCanBeOn:
    def test_on_the_world_the_regions_and_then_the_pins_in_none(self) -> None:
        assert things_on(WORLD, PINS) == (*REGIONS, *pins_in_no_region(PINS))

    @pytest.mark.parametrize("region", REGIONS, ids=lambda region: region.name)
    def test_on_a_region_its_pins(self, region: Region) -> None:
        its_map = next(each for each in ATLAS_MAPS if each.region == region)
        assert things_on(its_map, PINS) == pins_in(region, PINS)


class TestWhereItStarts:
    def test_on_the_world_with_the_focus_on_its_first_region(self, cursor: AtlasCursor) -> None:
        assert cursor.atlas_map == WORLD
        assert cursor.focus == NORTH_AMERICA
        assert cursor.pin is None
        assert cursor.story_index is None
        assert cursor.story is None

    @pytest.mark.parametrize("region", REGIONS, ids=lambda region: region.name)
    def test_a_region_starts_on_the_pin_with_the_most_stories_but_never_home(
        self, region: Region
    ) -> None:
        cursor = AtlasCursor(PINS)
        cursor.choose(region)
        held = pins_in(region, PINS)
        most = max(len(pin.stories) for pin in held if pin != _pin("Duckburg"))
        # The first of them, when several have as many.
        assert cursor.focus == next(pin for pin in held if len(pin.stories) == most)

    def test_a_region_with_nothing_but_duckburg_starts_there(self) -> None:
        cursor = AtlasCursor((_pin("Duckburg"),))
        cursor.choose(NORTH_AMERICA)
        assert cursor.focus == _pin("Duckburg")

    def test_north_america_starts_on_alaska_and_europe_on_italy(self) -> None:
        cursor = AtlasCursor(PINS)
        cursor.choose(NORTH_AMERICA)
        assert cursor.focus == _pin("Alaska")
        cursor.back()
        cursor.choose(EUROPE)
        assert cursor.focus == ITALY

    def test_a_region_with_no_pins_has_nothing_in_focus_and_no_key_does_anything(self) -> None:
        cursor = AtlasCursor(())
        assert cursor.press(KEY_ENTER) is Outcome.INTO_REGION
        assert cursor.focus is None
        assert cursor.pin is None
        for key in (*ARROW_KEYS, KEY_ENTER):
            assert cursor.press(key) is Outcome.NOTHING
        assert cursor.press(KEY_ESCAPE) is Outcome.OUT_OF_REGION


class TestTheArrows:
    def test_an_arrow_moves_the_focus_to_what_lies_that_way(self, cursor: AtlasCursor) -> None:
        assert cursor.press(KEY_RIGHT) is Outcome.FOCUS
        assert cursor.focus == ATLANTIS
        assert cursor.pin == ATLANTIS
        assert cursor.press(KEY_RIGHT) is Outcome.FOCUS
        assert cursor.focus == EUROPE

    def test_an_arrow_with_nothing_that_way_does_nothing(self, cursor: AtlasCursor) -> None:
        for _ in range(len(things_on(WORLD, PINS))):
            if cursor.press(KEY_LEFT) is Outcome.NOTHING:
                break
        here = cursor.focus
        assert cursor.press(KEY_LEFT) is Outcome.NOTHING
        assert cursor.focus == here

    @pytest.mark.parametrize("each", ATLAS_MAPS, ids=lambda each: each.name)
    def test_the_arrows_reach_everything_on_every_map(self, each: AtlasMap) -> None:
        cursor = AtlasCursor(PINS)
        if each.region is not None:
            cursor.choose(each.region)
        assert cursor.focus is not None
        seen = {cursor.focus}
        waiting = [cursor.focus]
        while waiting:
            here = waiting.pop()
            for key in ARROW_KEYS:
                # Put there as a tap would: with no way back for an arrow to retrace.
                cursor._focus[each] = here
                cursor._trail.clear()
                moved = cursor.press(key) is Outcome.FOCUS
                there = cursor.focus
                if moved and there is not None and there not in seen:
                    seen.add(there)
                    waiting.append(there)
        assert seen == set(things_on(each, PINS))

    def test_a_key_that_is_no_key_of_the_atlas_does_nothing(self, cursor: AtlasCursor) -> None:
        assert cursor.press(KEY_TAB) is Outcome.NOTHING
        assert cursor.focus == NORTH_AMERICA


def _one_way_moves(cursor: AtlasCursor) -> list[tuple[Pin, int, Pin]]:
    """Return the moves on the cursor's map that the moves alone do not lead back from."""
    moves = cursor._moves_on(cursor.atlas_map)
    return [
        (here, key, there)
        for here, steps in moves.items()
        for key, there in steps.items()
        if isinstance(here, Pin)
        and isinstance(there, Pin)
        and moves[there].get(OPPOSITE_ARROW[key]) != here
    ]


class TestTheWayBack:
    """The opposite arrow, pressed next, goes back to where the focus came from."""

    @pytest.fixture
    def in_north_america(self, cursor: AtlasCursor) -> AtlasCursor:
        cursor.choose(NORTH_AMERICA)
        return cursor

    def test_right_goes_along_the_row_and_left_comes_back_along_it(
        self, in_north_america: AtlasCursor
    ) -> None:
        """The case it was asked for: Kakimaw Country and the land of the Peeweegahs."""
        in_north_america.choose(_pin("Kakimaw Country"))
        assert in_north_america.press(KEY_RIGHT) is Outcome.FOCUS
        assert in_north_america.focus == _pin("the land of the Peeweegahs")
        assert in_north_america.press(KEY_LEFT) is Outcome.FOCUS
        assert in_north_america.focus == _pin("Kakimaw Country")

    @pytest.mark.parametrize("region", REGIONS, ids=lambda region: region.name)
    def test_it_comes_back_from_every_move_the_moves_alone_would_not(self, region: Region) -> None:
        cursor = AtlasCursor(PINS)
        cursor.choose(region)
        one_way = _one_way_moves(cursor)
        assert one_way, "no move on this map needs the way back"
        for here, key, there in one_way:
            cursor.choose(here)
            assert cursor.press(key) is Outcome.FOCUS
            assert cursor.focus == there
            assert cursor.press(OPPOSITE_ARROW[key]) is Outcome.FOCUS
            assert cursor.focus == here

    def test_it_goes_back_a_step_at_a_time_as_far_as_the_arrows_came(
        self, in_north_america: AtlasCursor
    ) -> None:
        in_north_america.choose(_pin("Puget Sound"))
        came = [in_north_america.focus]
        for _ in range(3):
            in_north_america.press(KEY_RIGHT)
            came.append(in_north_america.focus)
        assert len(set(came)) == len(came)

        back = []
        for _ in range(3):
            in_north_america.press(KEY_LEFT)
            back.append(in_north_america.focus)
        assert back == came[-2::-1]

    def test_a_turn_on_the_way_is_gone_back_round(self, in_north_america: AtlasCursor) -> None:
        start = _pin("Kakimaw Country")
        in_north_america.choose(start)
        in_north_america.press(KEY_RIGHT)
        corner = in_north_america.focus
        assert in_north_america.press(KEY_DOWN) is Outcome.FOCUS
        assert in_north_america.focus not in (start, corner)

        in_north_america.press(KEY_UP)
        assert in_north_america.focus == corner
        in_north_america.press(KEY_LEFT)
        assert in_north_america.focus == start

    def test_back_at_the_start_the_arrow_goes_on_by_the_moves(
        self, in_north_america: AtlasCursor
    ) -> None:
        in_north_america.choose(_pin("Kakimaw Country"))
        in_north_america.press(KEY_RIGHT)
        in_north_america.press(KEY_LEFT)
        assert in_north_america._trail == []
        assert in_north_america.press(KEY_LEFT) is Outcome.FOCUS
        assert in_north_america.focus == _pin("Puget Sound")

    def test_gone_back_the_same_arrow_goes_forward_to_the_same_place(
        self, in_north_america: AtlasCursor
    ) -> None:
        in_north_america.choose(_pin("Kakimaw Country"))
        for key in (KEY_RIGHT, KEY_LEFT, KEY_RIGHT):
            in_north_america.press(key)
        assert in_north_america.focus == _pin("the land of the Peeweegahs")

    def test_a_press_that_goes_nowhere_leaves_the_way_back(
        self, in_north_america: AtlasCursor
    ) -> None:
        in_north_america.choose(_pin("North Pacific"))
        in_north_america.press(KEY_DOWN)
        assert in_north_america.focus == _pin("Hawaii")
        assert in_north_america.press(KEY_DOWN) is Outcome.NOTHING
        in_north_america.press(KEY_UP)
        assert in_north_america.focus == _pin("North Pacific")

    def test_into_a_pins_stories_and_out_again_keeps_the_way_back(
        self, in_north_america: AtlasCursor
    ) -> None:
        in_north_america.choose(_pin("Kakimaw Country"))
        in_north_america.press(KEY_RIGHT)
        # Up and Down in the list are the list's, and leave no trail of their own.
        for key in (KEY_ENTER, KEY_DOWN, KEY_UP, KEY_LEFT, KEY_ESCAPE):
            in_north_america.press(key)
        assert in_north_america.focus == _pin("the land of the Peeweegahs")
        in_north_america.press(KEY_LEFT)
        assert in_north_america.focus == _pin("Kakimaw Country")

    def test_a_tap_on_another_pin_leaves_no_way_back(self, in_north_america: AtlasCursor) -> None:
        here, key, there = _one_way_moves(in_north_america)[0]
        fresh = AtlasCursor(PINS)
        fresh.choose(NORTH_AMERICA)
        fresh.choose(there)
        fresh.press(OPPOSITE_ARROW[key])
        assert fresh.focus != here

        # Round by a tap on the pin the arrow came from, and on the one it led to.
        in_north_america.choose(here)
        in_north_america.press(key)
        in_north_america.choose(_pin("Hawaii"))
        in_north_america.press(KEY_UP)
        in_north_america.choose(there)
        in_north_america.press(OPPOSITE_ARROW[key])
        assert in_north_america.focus == fresh.focus

    def test_a_move_made_on_another_map_is_not_gone_back_on_this_one(self) -> None:
        """A pin in two regions' boxes is on both their maps: the way to it on one is not."""
        latin_america = _pin("Latin America")
        south_america = REGIONS[1]
        cursor = AtlasCursor(PINS)
        cursor.choose(NORTH_AMERICA)
        came_from = next(
            (here, key)
            for here, steps in cursor._moves_on(cursor.atlas_map).items()
            for key, there in steps.items()
            if there == latin_america
        )
        cursor.choose(came_from[0])
        cursor.press(came_from[1])
        assert cursor.focus == latin_america
        cursor.back()
        cursor.choose(south_america)
        cursor.choose(latin_america)
        cursor.press(OPPOSITE_ARROW[came_from[1]])

        fresh = AtlasCursor(PINS)
        fresh.choose(south_america)
        fresh.choose(latin_america)
        fresh.press(OPPOSITE_ARROW[came_from[1]])
        assert cursor.focus == fresh.focus
        assert cursor.focus != came_from[0]

    def test_on_the_world_too(self, cursor: AtlasCursor) -> None:
        cursor.press(KEY_RIGHT)
        cursor.press(KEY_RIGHT)
        assert cursor.focus == EUROPE
        cursor.press(KEY_LEFT)
        assert cursor.focus == ATLANTIS
        cursor.press(KEY_LEFT)
        assert cursor.focus == NORTH_AMERICA

    def test_only_so_many_steps_are_kept(self, in_north_america: AtlasCursor) -> None:
        in_north_america.choose(_pin("Puget Sound"))
        with patch.object(cursor_module, "_LONGEST_TRAIL", 2):
            for _ in range(3):
                assert in_north_america.press(KEY_RIGHT) is Outcome.FOCUS
        assert [step.came_from for step in in_north_america._trail] == [
            _pin("Kakimaw Country"),
            _pin("the land of the Peeweegahs"),
        ]


class TestWhichMapsHaveRows:
    def test_a_regions_pins_stand_in_rows_and_the_worlds_things_do_not(self) -> None:
        asked: list[float] = []

        def moves(spots: dict, level: float) -> dict:
            asked.append(level)
            return arrow_moves(spots, level)

        cursor = AtlasCursor(PINS)
        with patch.object(cursor_module, "arrow_moves", side_effect=moves):
            cursor.press(KEY_RIGHT)
            cursor.choose(EUROPE)
            cursor.press(KEY_RIGHT)
        # A thirty-third of the square each map is fitted in, for a region.
        assert asked == [0.0, ROW_SHARE * 1000]

    def test_on_the_world_south_america_does_not_leap_to_australasia(
        self, cursor: AtlasCursor
    ) -> None:
        cursor.press(KEY_DOWN)
        assert cursor.focus == REGIONS[1]
        cursor.press(KEY_RIGHT)
        assert cursor.focus == REGIONS[3]  # Africa


class TestReturn:
    @pytest.mark.parametrize("key", [KEY_ENTER, KEY_NUMPAD_ENTER])
    def test_on_a_region_it_goes_into_the_region(self, cursor: AtlasCursor, key: int) -> None:
        assert cursor.press(key) is Outcome.INTO_REGION
        assert cursor.atlas_map == ATLAS_MAPS[1]
        assert isinstance(cursor.focus, Pin)

    def test_on_a_pin_of_the_world_it_goes_into_the_pins_stories(self, cursor: AtlasCursor) -> None:
        cursor.press(KEY_RIGHT)
        assert cursor.press(KEY_ENTER) is Outcome.INTO_STORIES
        assert cursor.atlas_map == WORLD
        assert cursor.story_index == 0
        assert cursor.story == ATLANTIS.stories[0]

    def test_on_a_pin_of_a_region_it_goes_into_the_pins_stories(
        self, in_europe: AtlasCursor
    ) -> None:
        assert in_europe.press(KEY_ENTER) is Outcome.INTO_STORIES
        assert in_europe.story == ITALY.stories[0]

    def test_on_a_story_it_chooses_the_story_and_stays_on_it(self, in_europe: AtlasCursor) -> None:
        in_europe.press(KEY_ENTER)
        in_europe.press(KEY_DOWN)
        assert in_europe.press(KEY_ENTER) is Outcome.OPEN_STORY
        assert in_europe.story == ITALY.stories[1]
        assert in_europe.focus == ITALY
        assert in_europe.atlas_map == EUROPE_MAP


class TestTheStories:
    def test_up_and_down_step_through_the_list_and_stop_at_its_ends(
        self, in_europe: AtlasCursor
    ) -> None:
        in_europe.press(KEY_ENTER)
        assert in_europe.press(KEY_UP) is Outcome.NOTHING
        for index in range(1, len(ITALY.stories)):
            assert in_europe.press(KEY_DOWN) is Outcome.STORY
            assert in_europe.story_index == index
        assert in_europe.press(KEY_DOWN) is Outcome.NOTHING
        assert in_europe.press(KEY_UP) is Outcome.STORY
        assert in_europe.story_index == len(ITALY.stories) - 2

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT])
    def test_left_and_right_do_nothing_in_the_list(self, in_europe: AtlasCursor, key: int) -> None:
        in_europe.press(KEY_ENTER)
        assert in_europe.press(key) is Outcome.NOTHING
        assert in_europe.focus == ITALY
        assert in_europe.story_index == 0


class TestEscape:
    def test_from_the_stories_it_goes_back_to_the_pin(self, in_europe: AtlasCursor) -> None:
        in_europe.press(KEY_ENTER)
        assert in_europe.press(KEY_ESCAPE) is Outcome.OUT_OF_STORIES
        assert in_europe.story_index is None
        assert in_europe.focus == ITALY
        assert in_europe.atlas_map == EUROPE_MAP

    def test_from_a_region_it_goes_back_to_the_world_with_that_region_in_focus(
        self, in_europe: AtlasCursor
    ) -> None:
        assert in_europe.press(KEY_ESCAPE) is Outcome.OUT_OF_REGION
        assert in_europe.atlas_map == WORLD
        assert in_europe.focus == EUROPE

    def test_on_the_world_it_sends_the_keys_to_the_bar_and_changes_nothing(
        self, cursor: AtlasCursor
    ) -> None:
        assert cursor.press(KEY_ESCAPE) is Outcome.TO_THE_BAR
        assert cursor.atlas_map == WORLD
        assert cursor.focus == NORTH_AMERICA

    def test_from_the_stories_of_a_pin_of_the_world_it_takes_two(self, cursor: AtlasCursor) -> None:
        cursor.press(KEY_RIGHT)
        cursor.press(KEY_ENTER)
        assert cursor.press(KEY_ESCAPE) is Outcome.OUT_OF_STORIES
        assert cursor.press(KEY_ESCAPE) is Outcome.TO_THE_BAR


class TestWhatItRemembers:
    def test_a_region_gone_back_into_has_the_focus_where_it_was_left(
        self, in_europe: AtlasCursor
    ) -> None:
        in_europe.choose(GREECE)
        in_europe.back()
        assert in_europe.press(KEY_ENTER) is Outcome.INTO_REGION
        assert in_europe.focus == GREECE

    def test_each_region_keeps_its_own(self, in_europe: AtlasCursor) -> None:
        in_europe.choose(GREECE)
        in_europe.back()
        in_europe.choose(NORTH_AMERICA)
        assert in_europe.focus == _pin("Alaska")
        in_europe.back()
        in_europe.choose(EUROPE)
        assert in_europe.focus == GREECE


class TestTaps:
    def test_a_tap_on_a_region_goes_into_it(self, cursor: AtlasCursor) -> None:
        assert cursor.choose(EUROPE) is Outcome.INTO_REGION
        assert cursor.atlas_map == EUROPE_MAP

    def test_a_tap_on_a_pin_gives_it_the_focus(self, in_europe: AtlasCursor) -> None:
        assert in_europe.choose(GREECE) is Outcome.FOCUS
        assert in_europe.focus == GREECE
        assert in_europe.story_index is None

    def test_a_tap_on_a_pin_takes_the_focus_out_of_a_list(self, in_europe: AtlasCursor) -> None:
        in_europe.press(KEY_ENTER)
        assert in_europe.choose(GREECE) is Outcome.FOCUS
        assert in_europe.story_index is None
        # On the pin whose list it was in, too.
        in_europe.press(KEY_ENTER)
        assert in_europe.choose(GREECE) is Outcome.FOCUS
        assert in_europe.story_index is None

    def test_a_tap_on_a_lone_pin_of_the_world_gives_it_the_focus(self, cursor: AtlasCursor) -> None:
        assert cursor.choose(ATLANTIS) is Outcome.FOCUS
        assert cursor.atlas_map == WORLD
        assert cursor.pin == ATLANTIS

    def test_a_tap_on_a_thing_that_is_not_on_the_map_does_nothing(
        self, cursor: AtlasCursor
    ) -> None:
        # A dot on the world; and on a region, another region's pin.
        assert cursor.choose(GREECE) is Outcome.NOTHING
        assert cursor.focus == NORTH_AMERICA
        cursor.choose(EUROPE)
        assert cursor.choose(_pin("Duckburg")) is Outcome.NOTHING
        assert cursor.choose(NORTH_AMERICA) is Outcome.NOTHING
        assert cursor.focus == ITALY

    @pytest.mark.parametrize("index", [0, 2, len(ITALY.stories) - 1])
    def test_a_tap_on_a_story_chooses_it(self, in_europe: AtlasCursor, index: int) -> None:
        assert in_europe.choose_story(index) is Outcome.OPEN_STORY
        assert in_europe.story == ITALY.stories[index]

    @pytest.mark.parametrize("index", [-1, len(ITALY.stories)])
    def test_a_tap_on_a_story_that_is_not_there_does_nothing(
        self, in_europe: AtlasCursor, index: int
    ) -> None:
        assert in_europe.choose_story(index) is Outcome.NOTHING
        assert in_europe.story_index is None

    def test_a_tap_on_a_story_while_a_region_has_the_focus_does_nothing(
        self, cursor: AtlasCursor
    ) -> None:
        assert cursor.choose_story(0) is Outcome.NOTHING

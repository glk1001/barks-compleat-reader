"""Tests for the atlas's pins and regions, and for where an arrow key takes the focus."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_fantagraphics.barks_tags import BARKS_TAGGED_TITLES, Tags, get_story_places
from barks_fantagraphics.barks_tags_data import (
    BARKS_PLACE_CAPTIONS,
    BARKS_PLACE_POSITIONS,
    BARKS_PLACE_STORY_POSITIONS,
    BARKS_PLACES_OFF_THE_ATLAS,
    BARKS_PLACES_OFF_THE_EARTH,
)
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core import atlas
from barks_reader.core.atlas import (
    ARROW_KEYS,
    OFF_EARTH,
    OPPOSITE_ARROW,
    REGIONS,
    ROW_SHARE,
    Pin,
    PinStory,
    Region,
    arrow_moves,
    build_pins,
    pins_in,
    pins_in_no_region,
)
from barks_reader.core.atlas_map import ATLAS_MAPS, map_view, spot_of
from barks_reader.core.atlas_outlines import UNITS_PER_DEGREE, load_outlines
from barks_reader.core.atlas_projection import MapBox, world_view
from barks_reader.core.atlas_sky import JUPITER
from barks_reader.core.keys import KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_UP
from hypothesis import given
from hypothesis import strategies as st

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

type Spot = tuple[float, float]

# Three stories, in the order the tag data lists them: earliest first.
FIRST, SECOND, THIRD = Titles.TRALLA_LA, Titles.LOST_IN_THE_ANDES, Titles.NO_SUCH_VARMINT
WIDE, FINE, OFF = Tags.SOUTH_SEAS, Tags.HAWAII, Tags.BARNACLE_BAY
# The regions that are a part of the globe: all but the last, the chart of the sky.
ON_EARTH = REGIONS[:-1]
SOUTH_SEAS = ON_EARTH[-1]


@pytest.fixture(scope="module")
def pins() -> tuple[Pin, ...]:
    return build_pins()


def _pins_of(
    stories: dict[Tags, list[Titles]],
    *,
    spots: dict[tuple[Tags, Titles], Spot] | None = None,
    captions: dict[tuple[Tags, Titles], str] | None = None,
    own_places: dict[Titles, list[Tags]] | None = None,
) -> tuple[Pin, ...]:
    """Build the pins of a small table of each place's stories.

    Every place that lists a story is one of the story's own, unless told otherwise.
    """
    if own_places is None:
        own_places = {}
        for tag, titles in stories.items():
            for title in titles:
                own_places.setdefault(title, []).append(tag)
    with (
        patch.object(atlas, "BARKS_PLACE_PARENTS", dict.fromkeys(stories)),
        patch.object(atlas, "BARKS_TAGGED_TITLES", stories),
        patch.object(atlas, "BARKS_PLACE_POSITIONS", {WIDE: (-17.5, -150.0), FINE: (20.0, -157.0)}),
        patch.object(atlas, "BARKS_PLACES_OFF_THE_ATLAS", frozenset({OFF})),
        patch.object(atlas, "BARKS_PLACE_STORY_POSITIONS", spots or {}),
        patch.object(atlas, "BARKS_PLACE_CAPTIONS", captions or {}),
        patch.object(atlas, "get_story_places", return_value=own_places),
    ):
        return build_pins()


class TestPinsFromASmallTable:
    def test_a_place_is_a_pin_named_for_it_with_its_stories_in_order(self) -> None:
        (pin,) = _pins_of({WIDE: [FIRST, SECOND]})

        assert pin == Pin(
            WIDE, "South Seas", -17.5, -150.0, (PinStory(FIRST, None), PinStory(SECOND, None))
        )

    def test_a_story_s_own_name_for_the_place_goes_with_the_story(self) -> None:
        (pin,) = _pins_of({WIDE: [FIRST, SECOND]}, captions={(WIDE, SECOND): "Tabu Yama"})

        assert pin.label == "South Seas"
        assert pin.stories == (PinStory(FIRST, None), PinStory(SECOND, "Tabu Yama"))

    def test_a_story_with_a_spot_of_its_own_has_a_pin_named_as_the_story_names_it(self) -> None:
        place, island = _pins_of(
            {WIDE: [FIRST, SECOND]},
            spots={(WIDE, SECOND): (-9.5, -139.5)},
            captions={(WIDE, SECOND): "Tabu Yama"},
        )

        assert place == Pin(WIDE, "South Seas", -17.5, -150.0, (PinStory(FIRST, None),))
        assert island == Pin(WIDE, "Tabu Yama", -9.5, -139.5, (PinStory(SECOND, "Tabu Yama"),))

    def test_a_place_whose_every_story_has_its_own_spot_has_no_pin_itself(self) -> None:
        found = _pins_of(
            {WIDE: [FIRST, SECOND]},
            spots={(WIDE, FIRST): (-20.0, -130.0), (WIDE, SECOND): (-9.5, -139.5)},
            captions={(WIDE, FIRST): "an island", (WIDE, SECOND): "Tabu Yama"},
        )

        assert [pin.label for pin in found] == ["an island", "Tabu Yama"]

    def test_stories_that_share_a_spot_and_its_name_share_a_pin(self) -> None:
        (pin,) = _pins_of(
            {WIDE: [FIRST, SECOND]},
            spots={(WIDE, FIRST): (-9.5, -139.5), (WIDE, SECOND): (-9.5, -139.5)},
            captions={(WIDE, FIRST): "Tabu Yama", (WIDE, SECOND): "Tabu Yama"},
        )

        assert [story.title for story in pin.stories] == [FIRST, SECOND]

    def test_stories_at_one_spot_under_two_names_have_a_pin_each(self) -> None:
        found = _pins_of(
            {WIDE: [FIRST, SECOND]},
            spots={(WIDE, FIRST): (-9.5, -139.5), (WIDE, SECOND): (-9.5, -139.5)},
            captions={(WIDE, FIRST): "Tabu Yama", (WIDE, SECOND): "the pearl island"},
        )

        assert [pin.label for pin in found] == ["Tabu Yama", "the pearl island"]

    def test_a_story_is_on_the_pin_of_each_of_its_own_places(self) -> None:
        wide, fine = _pins_of({WIDE: [FIRST, SECOND], FINE: [SECOND, THIRD]})

        assert [story.title for story in wide.stories] == [FIRST, SECOND]
        assert [story.title for story in fine.stories] == [SECOND, THIRD]

    def test_a_story_listed_by_a_place_that_is_not_its_own_is_not_on_its_pin(self) -> None:
        # A place lists the stories of the places within it: the story is on the finer pin.
        wide, fine = _pins_of(
            {WIDE: [FIRST, SECOND], FINE: [SECOND]}, own_places={FIRST: [WIDE], SECOND: [FINE]}
        )

        assert [story.title for story in wide.stories] == [FIRST]
        assert [story.title for story in fine.stories] == [SECOND]

    def test_a_place_left_off_the_atlas_has_no_pin(self) -> None:
        found = _pins_of({OFF: [FIRST], WIDE: [SECOND]})

        assert [pin.tag for pin in found] == [WIDE]

    def test_a_place_with_no_story_of_its_own_has_no_pin(self) -> None:
        assert _pins_of({WIDE: [], FINE: [FIRST]}) == _pins_of({FINE: [FIRST]})

    def test_a_place_no_story_is_tagged_with_has_no_pin(self) -> None:
        with (
            patch.object(atlas, "BARKS_PLACE_PARENTS", {WIDE: None}),
            patch.object(atlas, "BARKS_TAGGED_TITLES", {}),
        ):
            assert build_pins() == ()

    def test_the_pins_come_in_the_order_of_the_table_of_places(self) -> None:
        found = _pins_of({FINE: [FIRST], WIDE: [SECOND]})

        assert [pin.tag for pin in found] == [FINE, WIDE]


class TestThePinsThereAre:
    def test_every_story_is_on_a_pin_for_each_of_its_own_places(
        self, pins: tuple[Pin, ...]
    ) -> None:
        for title, places in get_story_places().items():
            for tag in places:
                holding = [
                    pin
                    for pin in pins
                    if pin.tag == tag and title in {s.title for s in pin.stories}
                ]
                wanted = 0 if tag in BARKS_PLACES_OFF_THE_ATLAS else 1
                assert len(holding) == wanted, f"{title.name} in {tag.value}"

    def test_no_story_is_on_a_pin_that_is_not_its_own_place(self, pins: tuple[Pin, ...]) -> None:
        own_places = get_story_places()

        for pin in pins:
            for story in pin.stories:
                assert pin.tag in own_places[story.title]

    def test_a_pin_is_at_its_place_or_at_its_story_s_own_spot(self, pins: tuple[Pin, ...]) -> None:
        for pin in pins:
            spot = (pin.latitude, pin.longitude)
            if pin.off_earth:
                continue
            own = {BARKS_PLACE_STORY_POSITIONS.get((pin.tag, story.title)) for story in pin.stories}
            if own == {None}:
                assert spot == BARKS_PLACE_POSITIONS[pin.tag]
                assert pin.label == pin.tag.value
            else:
                assert own == {spot}
                assert {story.caption for story in pin.stories} == {pin.label}

    def test_every_story_carries_its_own_name_for_the_place(self, pins: tuple[Pin, ...]) -> None:
        for pin in pins:
            for story in pin.stories:
                assert story.caption == BARKS_PLACE_CAPTIONS.get((pin.tag, story.title))

    def test_a_pin_s_stories_are_in_the_order_the_place_lists_them(
        self, pins: tuple[Pin, ...]
    ) -> None:
        for pin in pins:
            listed = BARKS_TAGGED_TITLES[pin.tag]
            places = [listed.index(story.title) for story in pin.stories]
            assert places == sorted(places), pin.label

    def test_no_pin_is_empty_and_no_two_are_the_same(self, pins: tuple[Pin, ...]) -> None:
        assert all(pin.stories for pin in pins)
        assert len({(pin.tag, pin.label, pin.latitude, pin.longitude) for pin in pins}) == len(pins)

    def test_tralla_la_has_a_pin_of_its_own_and_is_not_on_the_himalayas(
        self, pins: tuple[Pin, ...]
    ) -> None:
        (valley,) = [pin for pin in pins if pin.label == "Tralla La"]
        (mountains,) = [pin for pin in pins if pin.label == "Himalayas"]

        assert valley.tag is Tags.HIMALAYAS
        assert valley.stories == (PinStory(Titles.TRALLA_LA, "Tralla La"),)
        assert Titles.TRALLA_LA not in {story.title for story in mountains.stories}
        assert (valley.latitude, valley.longitude) != (mountains.latitude, mountains.longitude)

    def test_a_place_left_off_the_atlas_has_no_pin(self, pins: tuple[Pin, ...]) -> None:
        assert not {pin.tag for pin in pins} & BARKS_PLACES_OFF_THE_ATLAS

    def test_a_place_off_the_earth_has_a_pin_on_the_sky(self, pins: tuple[Pin, ...]) -> None:
        sky = {pin.label: pin for pin in pins if pin.off_earth}

        assert {pin.tag for pin in sky.values()} == BARKS_PLACES_OFF_THE_EARTH
        assert pins_in(OFF_EARTH, pins) == tuple(sky.values())
        assert {label: [story.title for story in pin.stories] for label, pin in sky.items()} == {
            "Valhalla": [Titles.MYTHTIC_MYSTERY],
            "The Golden Moon": [Titles.TWENTY_FOUR_CARAT_MOON_THE],
            "The Moon": [
                Titles.MAD_CHEMIST_THE,
                Titles.ROCKET_RACE_TO_THE_MOON,
                Titles.FORBIDIUM_MONEY_BIN_THE,
            ],
            "The Asteroids": [Titles.ISLAND_IN_THE_SKY],
            "Jupiter": [Titles.GYROS_IMAGINATION_INVENTION],
            "The Dream Planet": [Titles.ON_THE_DREAM_PLANET],
        }

    def test_a_pin_off_the_earth_is_at_its_body_across_and_up_the_chart(
        self, pins: tuple[Pin, ...]
    ) -> None:
        jupiter = next(pin for pin in pins if pin.label == "Jupiter")

        assert (jupiter.longitude, jupiter.latitude) == (JUPITER.across, JUPITER.up)


def _expected_box(name: str) -> tuple[float, float, float, float]:
    """Return a region's box: west, south, east, north.

    As accepted in the positions review, but for North America's foot, raised from 5.
    """
    return {
        "North America": (-170, 6.5, -50, 75),
        "South America": (-92, -57, -32, 15),
        "Europe": (-12, 34, 45, 68),
        "Africa": (-20, -37, 55, 38),
        "Asia": (25, -5, 150, 62),
        "Australasia and the South Seas": (108, -50, 360 - 98, 25),
    }[name]


def _pin_at(latitude: float, longitude: float) -> Pin:
    return Pin(WIDE, "somewhere", latitude, longitude, (PinStory(FIRST, None),))


class TestTheRegions:
    def test_there_are_the_six_accepted_in_the_review_and_then_the_sky(self) -> None:
        assert len(ON_EARTH) == 6  # noqa: PLR2004
        assert [region.name for region in REGIONS if region.off_earth] == ["Off Earth"]
        assert REGIONS[-1] == OFF_EARTH
        for region in ON_EARTH:
            box = region.box
            assert (box.west, box.south, box.east, box.north) == _expected_box(region.name)

    def test_one_is_marked_at_the_middle_of_its_box_unless_told_where(self) -> None:
        # Made here: the app's own are made as the module loads, before a test can look.
        box = MapBox(10, -40, 30, 60)

        assert atlas._region("Here", box) == Region("Here", box, 10.0, 20.0)  # noqa: SLF001
        told = atlas._region("There", box, marked_at=(-25.0, 12.0))  # noqa: SLF001
        assert told == Region("There", box, -25.0, 12.0)

    def test_only_the_south_seas_run_across_the_antimeridian(self) -> None:
        assert [region.name for region in REGIONS if region.box.seam is not None] == [
            "Australasia and the South Seas"
        ]

    def test_each_is_marked_on_the_world_at_a_spot_inside_it(self) -> None:
        for region in ON_EARTH:
            assert region.box.holds(region.longitude, region.latitude), region.name

    def test_all_but_the_south_seas_are_marked_at_their_middle(self) -> None:
        for region in ON_EARTH[:-1]:
            box = region.box
            assert region.longitude == pytest.approx((box.west + box.east) / 2)
            assert region.latitude == pytest.approx((box.south + box.north) / 2)

    def test_the_south_seas_are_marked_on_australia_not_at_the_edge_of_the_world(self) -> None:
        view = world_view(1000, 1000)
        middle = view.spot(185 - 360, -12.5)[0]
        marked = view.spot(SOUTH_SEAS.longitude, SOUTH_SEAS.latitude)[0]

        assert middle < 0.02 * view.width
        assert 0.8 * view.width < marked < 0.95 * view.width

    def test_no_land_is_cut_by_a_seam_between_its_box_s_latitudes(self) -> None:
        # Land that straddles the seam would be drawn torn across the whole map.
        land = load_outlines().regions.land
        for region in REGIONS:
            box = region.box
            if box.seam is None:
                continue
            seam = box.seam * UNITS_PER_DEGREE
            south, north = box.south * UNITS_PER_DEGREE, box.north * UNITS_PER_DEGREE
            for run in land:
                points, named = run.points, run.triangles
                for at in range(0, len(named), 3):
                    corners = [named[at + side] * 2 for side in range(3)]
                    longitudes = [points[corner] for corner in corners]
                    latitudes = [points[corner + 1] for corner in corners]
                    straddles = min(longitudes) < seam <= max(longitudes)
                    shows = max(latitudes) >= south and min(latitudes) <= north
                    assert not (straddles and shows), region.name

    def test_a_pin_shows_in_a_region_whose_box_holds_it(self) -> None:
        north_america, south_america = REGIONS[0], REGIONS[1]
        duckburg, panama = _pin_at(40.8, -124.1), _pin_at(8.7, -80.0)

        assert north_america.holds(duckburg)
        assert not south_america.holds(duckburg)
        assert north_america.holds(panama)
        assert south_america.holds(panama)

    def test_the_south_seas_hold_pins_on_both_sides_of_the_antimeridian(self) -> None:
        assert SOUTH_SEAS.holds(_pin_at(-11.0, 166.0))
        assert SOUTH_SEAS.holds(_pin_at(-7.1, -161.1))
        assert SOUTH_SEAS.holds(_pin_at(-27.0, -108.0))
        assert not SOUTH_SEAS.holds(_pin_at(-27.0, -90.0))
        assert not SOUTH_SEAS.holds(_pin_at(-27.0, 100.0))

    def test_the_sky_holds_no_place_on_the_earth_and_the_earth_none_in_the_sky(self) -> None:
        # The same numbers, which fall within Africa's box and within the chart's.
        here = _pin_at(20.0, 22.0)
        there = replace(here, off_earth=True)

        assert [region.name for region in REGIONS if region.holds(here)] == ["Africa"]
        assert [region.name for region in REGIONS if region.holds(there)] == ["Off Earth"]

    def test_pins_in_a_region_keep_their_order(self, pins: tuple[Pin, ...]) -> None:
        for region in REGIONS:
            found = pins_in(region, pins)

            assert found == tuple(pin for pin in pins if region.holds(pin))
            assert found, region.name

    def test_every_pin_shows_in_a_region_or_on_the_world_alone(self, pins: tuple[Pin, ...]) -> None:
        in_a_region = {pin for region in REGIONS for pin in pins_in(region, pins)}
        loose = set(pins_in_no_region(pins))

        assert in_a_region | loose == set(pins)
        assert not in_a_region & loose

    def test_the_pins_in_no_region_are_the_few_the_plan_names(self, pins: tuple[Pin, ...]) -> None:
        loose = {pin.label for pin in pins_in_no_region(pins)}

        # The map of the world gives each of these a stop of its own among the regions:
        # room for a few. More than a few wants a region, or a wider box.
        assert {"Antarctica", "Arctic Ocean", "Atlantis", "Indian Ocean"} <= loose
        assert len(loose) <= 8, sorted(loose)  # noqa: PLR2004


def _reachable[T](moves: Mapping[T, Mapping[int, T]], start: T) -> set[T]:
    """Return what the moves lead to from a start, never turning straight back.

    The arrow opposite to the one just pressed goes back to where the focus came from
    (the cursor's rule), so what the moves say it does cannot be counted on.
    """
    first: tuple[T, int | None] = (start, None)
    seen = {first}
    waiting = [first]
    while waiting:
        here, came_by = waiting.pop()
        for key, there in moves[here].items():
            if came_by is not None and key == OPPOSITE_ARROW[came_by]:
                continue
            if (there, key) not in seen:
                seen.add((there, key))
                waiting.append((there, key))
    return {thing for thing, _ in seen}


def _all_reach_all[T](moves: Mapping[T, Mapping[int, T]]) -> bool:
    return all(_reachable(moves, start) == set(moves) for start in moves)


CROSS: dict[str, Spot] = {
    "middle": (0, 0),
    "west": (-10, 1),
    "east": (10, -1),
    "north": (1, 10),
    "south": (-1, -10),
}
# Three on a slant and one off to the side of it: from each of the three, whichever way
# the fourth lies, another of the three lies that way at half the cost, so by sight no
# arrow ever reaches it.
STRANDED: dict[str, Spot] = {"top": (4, 2), "middle": (3, 1), "bottom": (2, 0), "aside": (1, 3)}


class TestWhereAnArrowGoes:
    def test_to_what_lies_that_way(self) -> None:
        assert arrow_moves(CROSS)["middle"] == {
            KEY_LEFT: "west",
            KEY_RIGHT: "east",
            KEY_UP: "north",
            KEY_DOWN: "south",
        }

    def test_nowhere_when_nothing_lies_that_way(self) -> None:
        moves = arrow_moves(CROSS)

        assert KEY_LEFT not in moves["west"]
        assert KEY_UP not in moves["north"]
        assert moves["west"][KEY_RIGHT] == "middle"

    def test_what_is_exactly_level_is_not_up_or_down(self) -> None:
        moves = arrow_moves({"left": (0, 0), "right": (10, 0)})

        assert moves == {"left": {KEY_RIGHT: "right"}, "right": {KEY_LEFT: "left"}}

    def test_the_nearest_ahead_wins(self) -> None:
        moves = arrow_moves({"here": (0, 0), "near": (5, 1), "far": (9, 0)})

        assert moves["here"][KEY_RIGHT] == "near"
        assert moves["near"][KEY_RIGHT] == "far"

    def test_what_is_ahead_wins_over_what_is_nearer_but_more_to_the_side(self) -> None:
        # A step to the side counts for two ahead: 3 ahead and 4 to the side is 11, and
        # 8 ahead and 1 to the side is 10, though the first is nearer as the crow flies.
        moves = arrow_moves({"here": (0, 0), "aside": (3, 4), "ahead": (8, 1)})

        assert moves["here"][KEY_RIGHT] == "ahead"
        assert moves["here"][KEY_UP] == "aside"

    def test_a_thing_up_to_twice_as_far_to_the_side_as_ahead_still_lies_that_way(self) -> None:
        moves = arrow_moves({"here": (0, 0), "aside": (3, 6)})

        assert moves["here"] == {KEY_RIGHT: "aside", KEY_UP: "aside"}

    def test_a_thing_farther_to_the_side_than_that_does_not_and_the_arrow_does_nothing(
        self,
    ) -> None:
        """Not a leap to the side: Down from Hawaii once landed across the Gulf of Mexico."""
        moves = arrow_moves({"here": (0, 0), "aside": (3, 7), "level": (-9, 0)})

        assert moves["here"] == {KEY_UP: "aside", KEY_LEFT: "level"}

    def test_the_spots_scale_does_not_matter(self) -> None:
        larger = {name: (x * 37.5, y * 37.5) for name, (x, y) in CROSS.items()}

        assert arrow_moves(larger) == arrow_moves(CROSS)
        assert arrow_moves(larger, 2 * 37.5) == arrow_moves(CROSS, 2)

    def test_nothing_and_one_thing_alone_have_no_moves(self) -> None:
        assert arrow_moves({}) == {}
        assert arrow_moves({"alone": (3, 4)}) == {"alone": {}}

    def test_only_the_four_arrows_move(self) -> None:
        keys = {key for steps in arrow_moves(CROSS).values() for key in steps}

        assert keys == set(ARROW_KEYS) == {KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN}

    def test_each_arrow_has_its_opposite(self) -> None:
        assert set(OPPOSITE_ARROW) == set(ARROW_KEYS)
        assert all(OPPOSITE_ARROW[OPPOSITE_ARROW[key]] == key for key in ARROW_KEYS)
        assert OPPOSITE_ARROW[KEY_LEFT] == KEY_RIGHT
        assert OPPOSITE_ARROW[KEY_UP] == KEY_DOWN


# A row: the far end is level with this end, and a nearer thing lies a little below.
ROW: dict[str, Spot] = {"here": (0, 0), "near": (5, -4), "far": (40, 2)}


class TestALevelThingFirst:
    def test_an_arrow_goes_along_its_row_however_far_past_what_is_nearer(self) -> None:
        moves = arrow_moves(ROW, 3)

        assert moves["here"][KEY_RIGHT] == "far"
        # And back along it: the same row seen from its other end.
        assert moves["far"][KEY_LEFT] == "here"

    def test_with_no_row_asked_for_the_nearer_thing_wins(self) -> None:
        assert arrow_moves(ROW)["here"][KEY_RIGHT] == "near"

    def test_with_no_row_asked_for_not_even_a_thing_exactly_level_is_in_one(self) -> None:
        moves = arrow_moves({"here": (0, 0), "far": (40, 0), "near": (5, 3)})

        assert moves["here"][KEY_RIGHT] == "near"

    def test_of_two_in_the_row_the_nearer_wins_whichever_is_the_more_level(self) -> None:
        moves = arrow_moves({"here": (0, 0), "first": (10, 2), "second": (20, 0)}, 3)

        assert moves["here"][KEY_RIGHT] == "first"
        assert moves["first"][KEY_RIGHT] == "second"

    def test_a_thing_as_far_to_the_side_as_the_row_is_wide_is_out_of_it(self) -> None:
        on_the_edge = {"here": (0, 0), "near": (5, -4), "far": (40, 3)}

        assert arrow_moves(on_the_edge, 3)["here"][KEY_RIGHT] == "near"
        assert arrow_moves(on_the_edge, 3.01)["here"][KEY_RIGHT] == "far"

    def test_up_and_down_go_along_a_column_the_same_way(self) -> None:
        moves = arrow_moves({"here": (0, 0), "near": (4, 5), "far": (-2, 40)}, 3)

        assert moves["here"][KEY_UP] == "far"
        assert moves["far"][KEY_DOWN] == "here"

    def test_what_is_behind_is_in_no_row(self) -> None:
        moves = arrow_moves({"here": (0, 0), "behind": (-10, 1)}, 3)

        assert KEY_RIGHT not in moves["here"]
        # Level across is not above or below, however wide the row.
        assert moves["here"] == {KEY_LEFT: "behind"}


class TestOfTwoAsNear:
    def test_the_one_given_first_wins(self) -> None:
        moves = arrow_moves({"here": (0, 0), "upper": (5, 1), "lower": (5, -1)})

        assert moves["here"][KEY_RIGHT] == "upper"


class TestWhenSightWouldStrandSomething:
    def test_by_sight_the_one_aside_is_never_reached(self) -> None:
        by_sight = atlas._moves_by_sight(STRANDED, 0.0)  # noqa: SLF001

        assert "aside" not in {there for steps in by_sight.values() for there in steps.values()}
        assert not atlas._all_reach_all(by_sight)  # noqa: SLF001

    def test_the_map_falls_back_to_plain_order_and_everything_is_reached(self) -> None:
        moves = arrow_moves(STRANDED)

        assert _all_reach_all(moves)
        # Left and Right step from side to side, and Up and Down from bottom to top.
        assert [moves[name].get(KEY_RIGHT) for name in ("aside", "bottom", "middle", "top")] == [
            "bottom",
            "middle",
            "top",
            None,
        ]
        assert [moves[name].get(KEY_DOWN) for name in ("aside", "top", "middle", "bottom")] == [
            "top",
            "middle",
            "bottom",
            None,
        ]

    def test_a_thing_reached_only_by_turning_straight_back_counts_as_stranded(self) -> None:
        """The opposite arrow goes back the way the focus came, not where the moves say.

        Here Right leads from the first to the second, and only Left leads on from
        there: pressed after that Right, it goes back to the first.
        """
        round_trip = {
            "first": {KEY_RIGHT: "second"},
            "second": {KEY_LEFT: "third"},
            "third": {KEY_RIGHT: "first"},
        }
        onward = {**round_trip, "second": {KEY_UP: "third"}}

        assert not atlas._all_reach_all(round_trip)  # noqa: SLF001
        assert atlas._all_reach_all(onward)  # noqa: SLF001

    def test_plain_order_goes_by_where_things_are_and_not_by_what_they_are_or_the_order_given(
        self,
    ) -> None:
        moves = atlas._moves_in_order({"a": (5, 0), "b": (0, 0)})  # noqa: SLF001

        # Side by side: the one to the left comes first up as well as across.
        assert moves == {
            "b": {KEY_RIGHT: "a", KEY_UP: "a"},
            "a": {KEY_LEFT: "b", KEY_DOWN: "b"},
        }

    def test_two_things_at_one_spot_are_stepped_through_in_the_order_given(self) -> None:
        moves = arrow_moves({"first": (5, 5), "second": (5, 5), "third": (9, 5)})

        assert moves["first"][KEY_RIGHT] == "second"
        assert moves["second"][KEY_RIGHT] == "third"
        assert moves["second"][KEY_LEFT] == "first"
        assert _all_reach_all(moves)


# At module level, not in TestWhenSightWouldStrandSomething: mutmut runs pytest many times in one
# process, and a @given method fails there from the second run on
# (test_wiki_integration.py says why).
@given(
    st.lists(st.tuples(st.integers(-20, 20), st.integers(-20, 20)), min_size=0, max_size=14),
    st.sampled_from([0.0, 1.5, 4.0]),
)
def test_every_thing_can_be_reached_from_every_other_wherever_they_are(
    places: list[tuple[int, int]], level: float
) -> None:
    spots = dict(enumerate(places))

    moves = arrow_moves(spots, level)

    assert set(moves) == set(spots)
    assert _all_reach_all(moves)


@given(
    st.lists(
        st.tuples(st.integers(-20, 20), st.integers(-20, 20)),
        min_size=2,
        max_size=14,
        unique=True,
    ),
    st.sampled_from([0.0, 1.5, 4.0]),
)
def test_an_arrow_never_goes_backwards(places: list[tuple[int, int]], level: float) -> None:
    spots = dict(enumerate(places))
    ahead = {KEY_LEFT: (-1, 0), KEY_RIGHT: (1, 0), KEY_UP: (0, 1), KEY_DOWN: (0, -1)}

    for here, steps in arrow_moves(spots, level).items():
        for key, there in steps.items():
            across = spots[there][0] - spots[here][0]
            up = spots[there][1] - spots[here][1]
            assert across * ahead[key][0] + up * ahead[key][1] >= 0


def _name(thing: Pin | Region) -> str:
    return thing.name if isinstance(thing, Region) else thing.label


def _views(pins: tuple[Pin, ...]) -> Iterator[tuple[str, dict[Pin | Region, Spot], float]]:
    """Yield each map the reader sees: what the focus can rest on, where, and how wide a row is.

    A region's pins stand in rows; the world's few things do not (`AtlasCursor`).
    """
    world = world_view(1000, 1000)
    on_the_world: dict[Pin | Region, Spot] = {
        thing: spot_of(thing, world) for thing in (*REGIONS, *pins_in_no_region(pins))
    }
    yield "the world", on_the_world, 0.0
    for each in ATLAS_MAPS[1:]:
        region = each.region
        assert region is not None
        view = map_view(each, 1000, 1000)
        yield (
            region.name,
            {pin: view.spot(pin.longitude, pin.latitude) for pin in pins_in(region, pins)},
            ROW_SHARE * 1000,
        )


class TestTheArrowsOnTheRealMaps:
    def test_every_pin_and_region_can_be_reached_from_every_other(
        self, pins: tuple[Pin, ...]
    ) -> None:
        for name, spots, level in _views(pins):
            assert _all_reach_all(arrow_moves(spots, level)), name

    def test_no_map_has_had_to_fall_back_to_plain_order(self, pins: tuple[Pin, ...]) -> None:
        # Not a fault if this fails: the arrows still reach everything. But a map in plain
        # order moves less well than one by sight, and a new pin has just made one so.
        for name, spots, level in _views(pins):
            assert arrow_moves(spots, level) == atlas._moves_by_sight(spots, level), name  # noqa: SLF001

    def test_on_the_world_the_arrows_go_between_neighbors(self, pins: tuple[Pin, ...]) -> None:
        (_world, spots, level), *_ = _views(pins)
        named = {_name(thing): thing for thing in spots}
        moves = arrow_moves(spots, level)

        def after(start: str, key: int) -> str:
            return _name(moves[named[start]][key])

        assert after("North America", KEY_DOWN) == "South America"
        assert after("Europe", KEY_DOWN) == "Africa"
        assert after("Africa", KEY_UP) == "Europe"
        assert after("Europe", KEY_RIGHT) == "Asia"
        assert after("Asia", KEY_LEFT) == "Europe"
        assert after("Asia", KEY_RIGHT) == "Off Earth"
        assert after("Off Earth", KEY_LEFT) == "Asia"
        assert after("Off Earth", KEY_DOWN) == "Australasia and the South Seas"
        assert after("Indian Ocean", KEY_RIGHT) == "Australasia and the South Seas"
        assert after("North America", KEY_UP) == "Arctic Ocean"
        assert after("Africa", KEY_DOWN) == "Antarctica"
        # With no rows, South America does not leap to Australasia over Africa.
        assert after("South America", KEY_RIGHT) == "Africa"
        # And nothing leaps to the side: there is nothing above Europe.
        assert KEY_UP not in moves[named["Europe"]]

    def test_off_the_earth_the_arrows_go_along_the_top_and_down_to_jupiter(
        self, pins: tuple[Pin, ...]
    ) -> None:
        *_, (name, spots, level) = _views(pins)
        assert name == "Off Earth"
        named = {_name(thing): thing for thing in spots}
        moves = arrow_moves(spots, level)

        def after(start: str, key: int) -> str:
            return _name(moves[named[start]][key])

        assert after("Valhalla", KEY_RIGHT) == "The Asteroids"
        assert after("The Asteroids", KEY_RIGHT) == "The Dream Planet"
        assert after("The Asteroids", KEY_DOWN) == "Jupiter"
        assert after("The Dream Planet", KEY_DOWN) == "Jupiter"
        assert after("Jupiter", KEY_LEFT) == "The Moon"
        assert after("The Moon", KEY_UP) == "The Golden Moon"
        assert after("The Golden Moon", KEY_UP) == "Valhalla"

    def test_in_north_america_the_arrows_go_along_the_rows_the_eye_sees(
        self, pins: tuple[Pin, ...]
    ) -> None:
        """The case the rule was changed for (2026-12-13).

        Right from Kakimaw Country went to Idaho, the nearest pin but below it, where
        the eye reads the land of the Peeweegahs as the next along.
        """
        _world, (_name_of_it, spots, level), *_ = _views(pins)
        named = {_name(thing): thing for thing in spots}
        moves = arrow_moves(spots, level)

        def along(start: str, key: int) -> list[str]:
            row = [start]
            while key in moves[named[row[-1]]]:
                row.append(_name(moves[named[row[-1]]][key]))
            return row

        assert along("Puget Sound", KEY_RIGHT) == [
            "Puget Sound",
            "Kakimaw Country",
            "the land of the Peeweegahs",
            "Newfoundland",
        ]
        assert along("the land of the Peeweegahs", KEY_LEFT)[:3] == [
            "the land of the Peeweegahs",
            "Kakimaw Country",
            "Puget Sound",
        ]
        assert along("British Columbia", KEY_RIGHT)[:3] == [
            "British Columbia",
            "Canada",
            "Labrador",
        ]
        # No leap to the side: nothing is below Hawaii.
        assert KEY_DOWN not in moves[named["Hawaii"]]

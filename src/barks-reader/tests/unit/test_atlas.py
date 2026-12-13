"""Tests for the atlas's pins and regions, and for where an arrow key takes the focus."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_fantagraphics.barks_tags import BARKS_TAGGED_TITLES, Tags, get_story_places
from barks_fantagraphics.barks_tags_data import (
    BARKS_PLACE_CAPTIONS,
    BARKS_PLACE_POSITIONS,
    BARKS_PLACE_STORY_POSITIONS,
    BARKS_PLACES_OFF_THE_ATLAS,
)
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core import atlas
from barks_reader.core.atlas import (
    ARROW_KEYS,
    REGIONS,
    Pin,
    PinStory,
    Region,
    arrow_moves,
    build_pins,
    pins_in,
    pins_in_no_region,
)
from barks_reader.core.atlas_outlines import UNITS_PER_DEGREE, load_outlines
from barks_reader.core.atlas_projection import region_view, world_view
from barks_reader.core.keys import KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_UP
from hypothesis import given
from hypothesis import strategies as st

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

type Spot = tuple[float, float]

# Three stories, in the order the tag data lists them: earliest first.
FIRST, SECOND, THIRD = Titles.TRALLA_LA, Titles.LOST_IN_THE_ANDES, Titles.NO_SUCH_VARMINT
WIDE, FINE, OFF = Tags.SOUTH_SEAS, Tags.HAWAII, Tags.MOON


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


def _expected_box(name: str) -> tuple[float, float, float, float]:
    """Return a region's box as accepted in the positions review: west, south, east, north."""
    return {
        "North America": (-170, 5, -50, 75),
        "South America": (-92, -57, -32, 15),
        "Europe": (-12, 34, 45, 68),
        "Africa": (-20, -37, 55, 38),
        "Asia": (25, -5, 150, 62),
        "Australasia and the South Seas": (108, -50, 360 - 98, 25),
    }[name]


def _pin_at(latitude: float, longitude: float) -> Pin:
    return Pin(WIDE, "somewhere", latitude, longitude, (PinStory(FIRST, None),))


class TestTheRegions:
    def test_there_are_the_six_accepted_in_the_review(self) -> None:
        assert len(REGIONS) == 6  # noqa: PLR2004
        for region in REGIONS:
            box = region.box
            assert (box.west, box.south, box.east, box.north) == _expected_box(region.name)

    def test_only_the_south_seas_run_across_the_antimeridian(self) -> None:
        assert [region.name for region in REGIONS if region.box.seam is not None] == [
            "Australasia and the South Seas"
        ]

    def test_each_is_marked_on_the_world_at_a_spot_inside_it(self) -> None:
        for region in REGIONS:
            assert region.box.holds(region.longitude, region.latitude), region.name

    def test_all_but_the_south_seas_are_marked_at_their_middle(self) -> None:
        for region in REGIONS[:-1]:
            box = region.box
            assert region.longitude == pytest.approx((box.west + box.east) / 2)
            assert region.latitude == pytest.approx((box.south + box.north) / 2)

    def test_the_south_seas_are_marked_on_australia_not_at_the_edge_of_the_world(self) -> None:
        south_seas = REGIONS[-1]
        view = world_view(1000, 1000)
        middle = view.spot(185 - 360, -12.5)[0]
        marked = view.spot(south_seas.longitude, south_seas.latitude)[0]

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
        south_seas = REGIONS[-1]

        assert south_seas.holds(_pin_at(-11.0, 166.0))
        assert south_seas.holds(_pin_at(-7.1, -161.1))
        assert south_seas.holds(_pin_at(-27.0, -108.0))
        assert not south_seas.holds(_pin_at(-27.0, -90.0))
        assert not south_seas.holds(_pin_at(-27.0, 100.0))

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
    seen = {start}
    waiting = [start]
    while waiting:
        for there in moves[waiting.pop()].values():
            if there not in seen:
                seen.add(there)
                waiting.append(there)
    return seen


def _all_reach_all[T](moves: Mapping[T, Mapping[int, T]]) -> bool:
    return all(_reachable(moves, start) == set(moves) for start in moves)


CROSS: dict[str, Spot] = {
    "middle": (0, 0),
    "west": (-10, 1),
    "east": (10, -1),
    "north": (1, 10),
    "south": (-1, -10),
}
# Three on a slant and one in the corner they turn about: from the middle one the corner
# is exactly as near and as far to the side as an end of the slant, both ways, and loses
# both times, so by sight no arrow ever reaches it.
STRANDED: dict[str, Spot] = {"top": (6, 12), "middle": (3, 9), "bottom": (0, 6), "corner": (0, 12)}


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
        moves = arrow_moves({"here": (0, 0), "aside": (3, 5), "ahead": (10, 0)})

        assert moves["here"][KEY_RIGHT] == "ahead"
        assert moves["here"][KEY_UP] == "aside"

    def test_with_nothing_ahead_it_goes_to_what_lies_that_way_at_all(self) -> None:
        moves = arrow_moves({"here": (0, 0), "aside": (3, 5)})

        assert moves["here"] == {KEY_RIGHT: "aside", KEY_UP: "aside"}

    def test_of_two_to_the_side_a_step_to_the_side_counts_for_two_ahead(self) -> None:
        # Neither is within the right angle about the arrow. One is 2 ahead and 9 to the
        # side, the other 5 ahead and 6 to the side: 20 against 17.
        moves = arrow_moves({"here": (0, 0), "wide": (2, 9), "narrower": (5, 6)})

        assert moves["here"][KEY_RIGHT] == "narrower"

    def test_the_spots_scale_does_not_matter(self) -> None:
        larger = {name: (x * 37.5, y * 37.5) for name, (x, y) in CROSS.items()}

        assert arrow_moves(larger) == arrow_moves(CROSS)

    def test_nothing_and_one_thing_alone_have_no_moves(self) -> None:
        assert arrow_moves({}) == {}
        assert arrow_moves({"alone": (3, 4)}) == {"alone": {}}

    def test_only_the_four_arrows_move(self) -> None:
        keys = {key for steps in arrow_moves(CROSS).values() for key in steps}

        assert keys == set(ARROW_KEYS) == {KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN}


class TestWhenSightWouldStrandSomething:
    def test_by_sight_the_corner_is_never_reached(self) -> None:
        by_sight = atlas._moves_by_sight(STRANDED)  # noqa: SLF001

        assert "corner" not in {there for steps in by_sight.values() for there in steps.values()}

    def test_the_map_falls_back_to_plain_order_and_everything_is_reached(self) -> None:
        moves = arrow_moves(STRANDED)

        assert _all_reach_all(moves)
        # Left and Right step from side to side, and Up and Down from bottom to top.
        assert [moves[name].get(KEY_RIGHT) for name in ("bottom", "corner", "middle", "top")] == [
            "corner",
            "middle",
            "top",
            None,
        ]
        assert [moves[name].get(KEY_DOWN) for name in ("top", "corner", "middle", "bottom")] == [
            "corner",
            "middle",
            "bottom",
            None,
        ]

    def test_two_things_at_one_spot_are_stepped_through_in_the_order_given(self) -> None:
        moves = arrow_moves({"first": (5, 5), "second": (5, 5), "third": (9, 5)})

        assert moves["first"][KEY_RIGHT] == "second"
        assert moves["second"][KEY_RIGHT] == "third"
        assert moves["second"][KEY_LEFT] == "first"
        assert _all_reach_all(moves)

    @given(st.lists(st.tuples(st.integers(-20, 20), st.integers(-20, 20)), min_size=0, max_size=14))
    def test_every_thing_can_be_reached_from_every_other_wherever_they_are(
        self, places: list[tuple[int, int]]
    ) -> None:
        spots = dict(enumerate(places))

        moves = arrow_moves(spots)

        assert set(moves) == set(spots)
        assert _all_reach_all(moves)

    @given(
        st.lists(
            st.tuples(st.integers(-20, 20), st.integers(-20, 20)),
            min_size=2,
            max_size=14,
            unique=True,
        )
    )
    def test_an_arrow_never_goes_backwards(self, places: list[tuple[int, int]]) -> None:
        spots = dict(enumerate(places))
        ahead = {KEY_LEFT: (-1, 0), KEY_RIGHT: (1, 0), KEY_UP: (0, 1), KEY_DOWN: (0, -1)}

        for here, steps in arrow_moves(spots).items():
            for key, there in steps.items():
                across = spots[there][0] - spots[here][0]
                up = spots[there][1] - spots[here][1]
                assert across * ahead[key][0] + up * ahead[key][1] >= 0


def _name(thing: Pin | Region) -> str:
    return thing.name if isinstance(thing, Region) else thing.label


def _views(pins: tuple[Pin, ...]) -> Iterator[tuple[str, dict[Pin | Region, Spot]]]:
    """Yield each map the reader sees, with what the focus can rest on and where it is."""
    world = world_view(1000, 1000)
    on_the_world: dict[Pin | Region, Spot] = {
        thing: world.spot(thing.longitude, thing.latitude)
        for thing in (*REGIONS, *pins_in_no_region(pins))
    }
    yield "the world", on_the_world
    for region in REGIONS:
        view = region_view(region.box, 1000, 1000)
        yield (
            region.name,
            {pin: view.spot(pin.longitude, pin.latitude) for pin in pins_in(region, pins)},
        )


class TestTheArrowsOnTheRealMaps:
    def test_every_pin_and_region_can_be_reached_from_every_other(
        self, pins: tuple[Pin, ...]
    ) -> None:
        for name, spots in _views(pins):
            assert _all_reach_all(arrow_moves(spots)), name

    def test_no_map_has_had_to_fall_back_to_plain_order(self, pins: tuple[Pin, ...]) -> None:
        # Not a fault if this fails: the arrows still reach everything. But a map in plain
        # order moves less well than one by sight, and a new pin has just made one so.
        for name, spots in _views(pins):
            assert arrow_moves(spots) == atlas._moves_by_sight(spots), name  # noqa: SLF001

    def test_on_the_world_the_arrows_go_between_neighbors(self, pins: tuple[Pin, ...]) -> None:
        (_world, spots), *_ = _views(pins)
        named = {_name(thing): thing for thing in spots}
        moves = arrow_moves(spots)

        def after(start: str, key: int) -> str:
            return _name(moves[named[start]][key])

        assert after("North America", KEY_DOWN) == "South America"
        assert after("Europe", KEY_DOWN) == "Africa"
        assert after("Africa", KEY_UP) == "Europe"
        assert after("Europe", KEY_RIGHT) == "Asia"
        assert after("Asia", KEY_LEFT) == "Europe"
        assert after("Asia", KEY_RIGHT) == "Australasia and the South Seas"
        assert after("North America", KEY_UP) == "Arctic Ocean"
        assert after("Africa", KEY_DOWN) == "Antarctica"

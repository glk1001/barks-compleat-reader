"""Tests for what a map of the atlas shows: its meshes, lines, marks and labels."""
# ruff: noqa: PLR2004

from __future__ import annotations

import math
from array import array
from itertools import batched, pairwise
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_reader.core import atlas_map
from barks_reader.core.atlas import REGIONS, Pin, build_pins, pins_in, pins_in_no_region
from barks_reader.core.atlas_map import (
    ATLAS_MAPS,
    MAX_LINE_POINTS,
    MAX_MESH_INDICES,
    WIDE_MAP_SHAPE,
    WORLD_NAME,
    AtlasMap,
    LabelRoom,
    Mark,
    MarkKind,
    corner_moon,
    dashes,
    ink_lines,
    is_wide,
    label_in_focus,
    land_meshes,
    map_view,
    mark_at,
    marks_on,
    place_labels,
    region_at,
    sea_mesh,
    sea_tile,
    within,
)
from barks_reader.core.atlas_outlines import TriangleRun, load_outlines
from barks_reader.core.atlas_projection import MapView, region_shape
from barks_reader.core.atlas_read import NOTHING_READ, pin_read_state
from barks_reader.core.atlas_sky import JUPITER
from barks_reader.core.read_state import ReadState, ReadStates
from hypothesis import given
from hypothesis import strategies as st

if TYPE_CHECKING:
    from collections.abc import Sequence

    from barks_reader.core.atlas import Region
    from barks_reader.core.atlas_map import Rect
    from barks_reader.core.atlas_outlines import AtlasOutlines

WORLD = ATLAS_MAPS[0]
SOUTH_SEAS = ATLAS_MAPS[6]
SKY = ATLAS_MAPS[-1]
# The regions' maps that are a part of the globe: all but the last, the chart of the sky.
ON_EARTH = ATLAS_MAPS[1:-1]


class _FlatView(MapView):
    """A map on which a degree is a pixel, from nought east and nought north."""

    def __init__(self, width: float, height: float) -> None:
        self.width = width
        self.height = height

    def spot(self, longitude: float, latitude: float) -> tuple[float, float]:
        return (longitude, latitude)

    def position(self, across: float, up: float) -> tuple[float, float] | None:
        return (across, up)

    def spots(self, positions: Sequence[int]) -> list[float]:
        return [value / 100 for value in positions]

    def edge(self) -> list[float]:
        return [0.0, 0.0, self.width, 0.0, self.width, self.height, 0.0, self.height]


def _degrees(*values: float) -> array[int]:
    """Return positions as the outlines hold them: hundredths of a degree."""
    return array("h", [round(value * 100) for value in values])


def _run(points: Sequence[float], triangles: Sequence[int]) -> TriangleRun:
    return TriangleRun(_degrees(*points), array("H", triangles))


@pytest.fixture(scope="module")
def outlines() -> AtlasOutlines:
    return load_outlines()


@pytest.fixture(scope="module")
def pins() -> tuple[Pin, ...]:
    return build_pins()


class TestTheMaps:
    def test_the_world_is_first_and_then_each_region(self) -> None:
        assert ATLAS_MAPS[0] == AtlasMap(WORLD_NAME, None)
        assert [each.region for each in ATLAS_MAPS[1:]] == list(REGIONS)
        assert [each.name for each in ATLAS_MAPS[1:]] == [region.name for region in REGIONS]

    def test_the_world_is_about_twice_as_wide_as_tall_and_fills_the_width(self) -> None:
        view = map_view(WORLD, 800, 800)
        assert view.width == pytest.approx(800)
        assert view.width / view.height == pytest.approx(2.05, abs=0.01)

    @pytest.mark.parametrize("each", ATLAS_MAPS[1:], ids=lambda each: each.name)
    def test_a_region_fits_its_space_and_fills_one_side_of_it(self, each: AtlasMap) -> None:
        view = map_view(each, 800, 600)
        assert view.width <= 800 + 1e-6
        assert view.height <= 600 + 1e-6
        assert view.width == pytest.approx(800) or view.height == pytest.approx(600)

    def test_a_region_is_its_own_boxes_map(self) -> None:
        north_america = ATLAS_MAPS[1]
        assert north_america.region is not None
        box = north_america.region.box
        view = map_view(north_america, 800, 600)
        assert view.spot(box.west, box.south) == pytest.approx((0, 0))
        assert view.spot(box.east, box.north) == pytest.approx((view.width, view.height))


class TestTheSea:
    def test_it_is_a_fan_about_the_middle_that_closes_on_its_first_point(self) -> None:
        sea = sea_mesh(_FlatView(40, 20), 10, 20)
        points = [tuple(sea.vertices[at : at + 2]) for at in range(0, len(sea.vertices), 4)]
        assert points == [(20, 10), (0, 0), (40, 0), (40, 20), (0, 20), (0, 0)]
        assert sea.indices == [0, 1, 2, 3, 4, 5]

    def test_each_point_says_which_part_of_a_tile_falls_on_it(self) -> None:
        sea = sea_mesh(_FlatView(40, 20), 10, 20)
        tiles = [tuple(sea.vertices[at + 2 : at + 4]) for at in range(0, len(sea.vertices), 4)]
        # Four tiles across and one up: the texture repeats past one.
        assert tiles == [(2, 0.5), (0, 0), (4, 0), (4, 1), (0, 1), (0, 0)]

    def test_the_worlds_sea_is_its_oval(self) -> None:
        view = map_view(WORLD, 800, 800)
        sea = sea_mesh(view, 9, 18)
        assert len(sea.vertices) == 4 * (len(view.edge()) // 2 + 2)

    def test_the_worlds_sea_closes_on_the_first_point_of_its_edge(self) -> None:
        view = map_view(WORLD, 800, 800)
        sea = sea_mesh(view, 9, 18)
        assert sea.vertices[-4:] == sea.vertices[4:8]
        assert tuple(sea.vertices[4:6]) == tuple(view.edge()[:2])


class TestTheLand:
    def test_a_triangle_on_the_map_is_drawn_from_its_own_points(self) -> None:
        land = [_run([1, 1, 5, 1, 1, 5], [0, 1, 2])]
        (mesh,) = land_meshes(land, _FlatView(10, 10))
        assert mesh.vertices == [1, 1, 0, 0, 5, 1, 0, 0, 1, 5, 0, 0]
        assert mesh.indices == [0, 1, 2]

    @pytest.mark.parametrize(
        "points",
        [
            [-5, 1, -1, 1, -3, 5],  # to the west
            [11, 1, 15, 1, 13, 5],  # to the east
            [1, -5, 5, -5, 3, -1],  # to the south
            [1, 11, 5, 11, 3, 15],  # to the north
        ],
    )
    def test_a_triangle_wholly_off_the_map_is_left_out(self, points: list[float]) -> None:
        assert land_meshes([_run(points, [0, 1, 2])], _FlatView(10, 10)) == []

    def test_a_triangle_partly_on_the_map_is_kept_whole(self) -> None:
        land = [_run([-5, 5, 5, 5, -5, 15], [0, 1, 2])]
        (mesh,) = land_meshes(land, _FlatView(10, 10))
        assert mesh.indices == [0, 1, 2]

    @pytest.mark.parametrize("triangle", [[0, 1, 2], [1, 0, 2], [1, 2, 0]])
    def test_one_point_on_the_map_keeps_a_triangle_whichever_point_it_is(
        self, triangle: list[int]
    ) -> None:
        # The first point is on the map, the others south of it.
        land = [_run([5, 5, 4, -5, 6, -5], triangle)]
        assert len(land_meshes(land, _FlatView(10, 10))) == 1

    @pytest.mark.parametrize(
        "points",
        [
            [-5, 1, 0, 3, -5, 5],  # the western edge
            [15, 1, 10, 3, 15, 5],  # the eastern
            [1, -5, 3, 0, 5, -5],  # the southern
            [1, 15, 3, 10, 5, 15],  # the northern
        ],
    )
    def test_a_triangle_that_only_touches_the_maps_edge_is_kept(self, points: list[float]) -> None:
        assert len(land_meshes([_run(points, [0, 1, 2])], _FlatView(10, 10))) == 1

    def test_a_mesh_holds_only_the_points_its_triangles_use(self) -> None:
        # Four points; the first triangle, which alone uses the first point, is off the map.
        land = [_run([-9, -9, -8, -9, -8, -8, 5, 5, 6, 5, 5, 6], [0, 1, 2, 3, 4, 5])]
        (mesh,) = land_meshes(land, _FlatView(10, 10))
        assert mesh.vertices == [5, 5, 0, 0, 6, 5, 0, 0, 5, 6, 0, 0]
        assert mesh.indices == [0, 1, 2]

    def test_triangles_that_share_points_share_them_in_the_mesh(self) -> None:
        land = [_run([1, 1, 5, 1, 1, 5, 5, 5], [0, 1, 2, 1, 3, 2])]
        (mesh,) = land_meshes(land, _FlatView(10, 10))
        assert len(mesh.vertices) == 4 * 4
        assert mesh.indices == [0, 1, 2, 1, 3, 2]

    def test_more_triangles_than_one_mesh_takes_make_several(self) -> None:
        land = [_run([1, 1, 5, 1, 1, 5, 5, 5], [0, 1, 2, 1, 3, 2, 0, 3, 2])]
        with patch.object(atlas_map, "_MAX_MESH_TRIANGLES", 2):
            first, second = land_meshes(land, _FlatView(10, 10))
        assert first.indices == [0, 1, 2, 1, 3, 2]
        # The second mesh starts its own count of points.
        assert second.indices == [0, 1, 2]
        assert second.vertices == [1, 1, 0, 0, 5, 5, 0, 0, 1, 5, 0, 0]

    def test_each_run_makes_its_own_meshes(self) -> None:
        run = _run([1, 1, 5, 1, 1, 5], [0, 1, 2])
        assert len(land_meshes([run, run], _FlatView(10, 10))) == 2

    def test_the_world_keeps_every_triangle(self, outlines: AtlasOutlines) -> None:
        meshes = land_meshes(outlines.world.land, map_view(WORLD, 1600, 1600))
        drawn = sum(len(mesh.indices) for mesh in meshes)
        assert drawn == sum(len(run.triangles) for run in outlines.world.land)

    @pytest.mark.parametrize("each", ATLAS_MAPS, ids=lambda each: each.name)
    def test_every_mesh_of_the_real_maps_is_one_kivy_can_draw(
        self, outlines: AtlasOutlines, each: AtlasMap
    ) -> None:
        land = (outlines.world if each.region is None else outlines.regions).land
        meshes = land_meshes(land, map_view(each, 1600, 1200))
        assert meshes
        for mesh in meshes:
            assert 0 < len(mesh.indices) <= MAX_MESH_INDICES
            assert len(mesh.indices) % 3 == 0
            assert max(mesh.indices) == len(mesh.vertices) // 4 - 1

    def test_a_region_draws_far_less_than_all_the_land(self, outlines: AtlasOutlines) -> None:
        europe = ATLAS_MAPS[3]
        meshes = land_meshes(outlines.regions.land, map_view(europe, 1600, 1200))
        drawn = sum(len(mesh.indices) for mesh in meshes)
        assert drawn < sum(len(run.triangles) for run in outlines.regions.land) / 4

    def test_no_land_is_stretched_across_the_map_over_the_antimeridian(
        self, outlines: AtlasOutlines
    ) -> None:
        """A triangle torn by the seam would be as wide as the map."""
        view = map_view(SOUTH_SEAS, 1600, 1200)
        for mesh in land_meshes(outlines.regions.land, view):
            across = mesh.vertices[0::4]
            for a, b, c in batched(mesh.indices, 3, strict=True):
                xs = (across[a], across[b], across[c])
                assert max(xs) - min(xs) < view.width / 4


class TestInkLines:
    def test_a_line_on_the_map_is_drawn_as_it_is(self) -> None:
        assert ink_lines([_degrees(1, 1, 5, 1, 5, 5)], _FlatView(10, 10)) == [[1, 1, 5, 1, 5, 5]]

    def test_a_line_off_the_map_is_left_out(self) -> None:
        assert ink_lines([_degrees(11, 1, 15, 1, 15, 5)], _FlatView(10, 10)) == []

    def test_a_step_right_across_the_map_is_kept_though_both_its_ends_are_off(self) -> None:
        assert ink_lines([_degrees(-5, 5, 15, 5)], _FlatView(10, 10)) == [[-5, 5, 15, 5]]

    @pytest.mark.parametrize("line", [[0, 1, 0, 5], [10, 1, 10, 5], [1, 0, 5, 0], [1, 10, 5, 10]])
    def test_a_line_along_the_maps_edge_is_kept(self, line: list[float]) -> None:
        assert ink_lines([_degrees(*line)], _FlatView(10, 10)) == [line]

    def test_a_line_that_leaves_the_map_and_comes_back_is_two(self) -> None:
        line = _degrees(1, 1, 5, 1, 5, 20, 5, 30, 8, 30, 8, 9, 8, 1)
        assert ink_lines([line], _FlatView(10, 10)) == [
            [1, 1, 5, 1, 5, 20],
            [8, 30, 8, 9, 8, 1],
        ]

    def test_a_long_line_is_cut_where_one_ends_the_next_begins(self) -> None:
        line = _degrees(*(value for at in range(8) for value in (at, 1)))
        with patch.object(atlas_map, "MAX_LINE_POINTS", 4):
            found = ink_lines([line], _FlatView(10, 10))
        assert found == [
            [0, 1, 1, 1, 2, 1, 3, 1],
            [3, 1, 4, 1, 5, 1, 6, 1],
            [6, 1, 7, 1],
        ]

    def test_a_line_just_as_long_as_one_takes_is_not_cut(self) -> None:
        line = _degrees(*(value for at in range(4) for value in (at, 1)))
        with patch.object(atlas_map, "MAX_LINE_POINTS", 4):
            assert len(ink_lines([line], _FlatView(10, 10))) == 1

    @pytest.mark.parametrize("each", ATLAS_MAPS, ids=lambda each: each.name)
    def test_no_coast_of_the_real_maps_is_too_long_to_draw_wide(
        self, outlines: AtlasOutlines, each: AtlasMap
    ) -> None:
        coasts = (outlines.world if each.region is None else outlines.regions).coasts
        found = ink_lines(coasts, map_view(each, 1600, 1200))
        assert found
        assert all(4 <= len(line) <= 2 * MAX_LINE_POINTS for line in found)


class TestDashes:
    def test_a_line_is_dashed_from_its_start(self) -> None:
        found = dashes([_degrees(0, 5, 10, 5)], _FlatView(10, 10), dash=3, gap=2)
        assert found == [[0, 5, 3, 5], [5, 5, 8, 5]]

    def test_a_dash_begun_at_the_lines_end_is_drawn_as_far_as_the_line_goes(self) -> None:
        found = dashes([_degrees(0, 5, 7, 5)], _FlatView(10, 10), dash=3, gap=2)
        assert found == [[0, 5, 3, 5], [5, 5, 7, 5]]

    def test_a_line_that_ends_in_a_gap_ends_with_no_dash(self) -> None:
        found = dashes([_degrees(0, 5, 4, 5)], _FlatView(10, 10), dash=3, gap=2)
        assert found == [[0, 5, 3, 5]]

    def test_a_dash_bends_where_its_line_does(self) -> None:
        found = dashes([_degrees(0, 5, 2, 5, 2, 9)], _FlatView(10, 10), dash=3, gap=2)
        assert found == [[0, 5, 2, 5, 2, 6], [2, 8, 2, 9]]

    def test_the_beat_carries_over_the_lines_points(self) -> None:
        one_step = dashes([_degrees(0, 5, 10, 5)], _FlatView(10, 10), dash=3, gap=2)
        many = dashes([_degrees(0, 5, 1, 5, 4, 5, 6, 5, 10, 5)], _FlatView(10, 10), dash=3, gap=2)
        assert [(dash[:2], dash[-2:]) for dash in many] == [
            (dash[:2], dash[-2:]) for dash in one_step
        ]

    def test_a_border_off_the_map_has_no_dashes(self) -> None:
        assert dashes([_degrees(20, 5, 30, 5)], _FlatView(10, 10), dash=3, gap=2) == []

    def test_each_stretch_on_the_map_starts_its_own_beat(self) -> None:
        line = _degrees(0, 5, 4, 5, 4, 30, 8, 30, 8, 5, 8, 1)
        found = dashes([line], _FlatView(10, 10), dash=3, gap=2)
        assert found[0][:2] == [0, 5]
        assert [8, 30] in [dash[:2] for dash in found]

    def test_the_real_borders_make_dashes_of_no_more_than_their_length(
        self, outlines: AtlasOutlines
    ) -> None:
        europe = ATLAS_MAPS[3]
        found = dashes(outlines.regions.borders, map_view(europe, 1600, 1200), dash=10, gap=7)
        assert len(found) > 100
        for dash in found:
            points = list(zip(dash[0::2], dash[1::2], strict=True))
            length = sum(
                ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 for (x0, y0), (x1, y1) in pairwise(points)
            )
            assert length <= 10 + 1e-6


class TestMarks:
    @pytest.mark.parametrize("each", ATLAS_MAPS[1:], ids=lambda each: each.name)
    def test_a_region_has_a_pin_for_each_place_its_box_holds(
        self, pins: tuple[Pin, ...], each: AtlasMap
    ) -> None:
        assert each.region is not None
        view = map_view(each, 800, 600)
        marks = marks_on(each, pins, view)
        assert [mark.pin for mark in marks] == list(pins_in(each.region, pins))
        assert {mark.kind for mark in marks} == {MarkKind.PIN}
        for mark in marks:
            assert mark.pin is not None
            assert (mark.x, mark.y) == view.spot(mark.pin.longitude, mark.pin.latitude)
            assert 0 <= mark.x <= view.width
            assert 0 <= mark.y <= view.height

    def test_the_world_names_the_regions_pins_the_places_apart_and_dots_the_rest(
        self, pins: tuple[Pin, ...]
    ) -> None:
        view = map_view(WORLD, 800, 800)
        marks = marks_on(WORLD, pins, view)
        regions = [mark for mark in marks if mark.kind is MarkKind.REGION]
        pinned = [mark for mark in marks if mark.kind is MarkKind.PIN]
        dotted = [mark for mark in marks if mark.kind is MarkKind.DOT]
        assert [mark.region for mark in regions] == list(REGIONS)
        assert [mark.pin for mark in pinned] == list(pins_in_no_region(pins))
        assert len(pinned) == 4
        # A place off the Earth is on the chart of the sky alone.
        assert [mark.pin for mark in dotted] == [
            pin for pin in pins if not pin.off_earth and pin not in pins_in_no_region(pins)
        ]
        assert {mark.pin for mark in pinned}.isdisjoint(mark.pin for mark in dotted)

    def test_a_region_is_named_where_the_region_says(self, pins: tuple[Pin, ...]) -> None:
        view = map_view(WORLD, 800, 800)
        first = marks_on(WORLD, pins, view)[0]
        assert (first.x, first.y) == view.spot(REGIONS[0].longitude, REGIONS[0].latitude)

    def test_a_mark_shows_its_places_name_or_its_regions(self, pins: tuple[Pin, ...]) -> None:
        pin = pins[0]
        assert Mark(MarkKind.PIN, 0, 0, pin=pin).label == pin.label
        assert Mark(MarkKind.REGION, 0, 0, region=REGIONS[0]).label == REGIONS[0].name
        assert Mark(MarkKind.DOT, 0, 0).label == ""

    def test_a_mark_counts_its_places_stories(self, pins: tuple[Pin, ...]) -> None:
        pin = max(pins, key=lambda each: len(each.stories))
        assert Mark(MarkKind.PIN, 0, 0, pin=pin).story_count == len(pin.stories) > 1
        assert Mark(MarkKind.REGION, 0, 0, region=REGIONS[0]).story_count == 0

    @pytest.mark.parametrize("each", ATLAS_MAPS, ids=lambda each: each.name)
    def test_with_no_reading_history_every_mark_is_unread(
        self, pins: tuple[Pin, ...], each: AtlasMap
    ) -> None:
        marks = marks_on(each, pins, map_view(each, 800, 600))
        assert {mark.read for mark in marks} == {ReadState.UNREAD}
        assert marks == marks_on(each, pins, map_view(each, 800, 600), NOTHING_READ)

    def test_a_regions_pins_say_how_far_the_reader_has_got_with_their_places(
        self, pins: tuple[Pin, ...]
    ) -> None:
        read = ReadStates(
            finished=frozenset({"The Prize of Pizarro"}), left_mid_way=("Lost in the Andes!",)
        )
        south_america = ATLAS_MAPS[2]
        marks = marks_on(south_america, pins, map_view(south_america, 800, 600), read)
        by_name = {mark.label: mark.read for mark in marks}
        assert by_name["Andes"] is ReadState.FINISHED
        assert by_name["Peru"] is ReadState.PART_READ
        assert by_name["Plain Awful"] is ReadState.PART_READ
        assert by_name["Volcanovia"] is ReadState.UNREAD
        for mark in marks:
            assert mark.pin is not None
            assert mark.read is pin_read_state(mark.pin, read)

    def test_the_worlds_dots_and_pins_say_it_too_and_its_regions_names_do_not(
        self, pins: tuple[Pin, ...]
    ) -> None:
        read = ReadStates(
            finished=frozenset({"The Prize of Pizarro", "The Secret of Atlantis"}),
            left_mid_way=("Lost in the Andes!",),
        )
        marks = marks_on(WORLD, pins, map_view(WORLD, 800, 800), read)
        dots = {mark.label: mark.read for mark in marks if mark.kind is MarkKind.DOT}
        assert dots["Andes"] is ReadState.FINISHED
        assert dots["Peru"] is ReadState.PART_READ
        assert dots["Volcanovia"] is ReadState.UNREAD
        pinned = {mark.label: mark.read for mark in marks if mark.kind is MarkKind.PIN}
        assert pinned["Atlantis"] is ReadState.FINISHED
        assert pinned["Antarctica"] is ReadState.UNREAD
        named = [mark.read for mark in marks if mark.kind is MarkKind.REGION]
        assert named == [ReadState.UNREAD] * len(REGIONS)

    def test_the_focus_can_be_on_a_pin_or_a_regions_name_and_never_on_a_dot(
        self, pins: tuple[Pin, ...]
    ) -> None:
        pin = pins[0]
        assert Mark(MarkKind.PIN, 0, 0, pin=pin).thing == pin
        assert Mark(MarkKind.REGION, 0, 0, region=REGIONS[0]).thing == REGIONS[0]
        assert Mark(MarkKind.DOT, 0, 0, pin=pin).thing is None


ROOM = LabelRoom(width=200, height=100, pin_radius=5, dot_radius=2, gap=3)
SIZE = (40.0, 10.0)


def _pin(x: float, y: float, stories: int = 1) -> Mark:
    some = build_pins()[0]
    pin = Pin(some.tag, f"at {x}, {y}", 0.0, 0.0, some.stories[:1] * stories)
    return Mark(MarkKind.PIN, x, y, pin=pin)


def _overlap(a: Rect, b: Rect) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


class TestLabels:
    def test_a_label_goes_to_the_right_of_its_pin(self) -> None:
        assert place_labels([_pin(100, 50)], [SIZE], ROOM) == [(108, 45, 40, 10)]

    def test_at_the_right_edge_it_goes_to_the_left(self) -> None:
        assert place_labels([_pin(190, 50)], [SIZE], ROOM) == [(142, 45, 40, 10)]

    def test_with_both_sides_taken_it_goes_above_then_below(self) -> None:
        # Pins close by on either side stand where the label would go.
        beside = [_pin(120, 50), _pin(80, 50)]
        above = place_labels([_pin(100, 50), *beside], [SIZE, (1, 1), (1, 1)], ROOM)[0]
        assert above == (80, 58, 40, 10)
        over = _pin(100, 65)
        below = place_labels([_pin(100, 50), *beside, over], [SIZE, (1, 1), (1, 1), (1, 1)], ROOM)[
            0
        ]
        assert below == (80, 32, 40, 10)

    def test_then_it_tries_the_corners(self) -> None:
        crowd = [_pin(120, 50), _pin(80, 50), _pin(100, 65), _pin(100, 35)]
        sizes = [SIZE, *[(1.0, 1.0)] * len(crowd)]
        assert place_labels([_pin(100, 50), *crowd], sizes, ROOM)[0] == (105, 55, 40, 10)

    # What a label's eight places about a pin at (100, 50) are, in the order they are
    # tried, and for each a spot that is in it and in no other.
    PLACES = (
        ((108, 45), (130, 50)),  # to the right
        ((52, 45), (70, 50)),  # to the left
        ((80, 58), (100, 63)),  # above
        ((80, 32), (100, 37)),  # below
        ((105, 55), (130, 60)),  # the corners: above to the right
        ((55, 55), (70, 60)),  # above to the left
        ((105, 35), (130, 40)),  # below to the right
        ((55, 35), (70, 40)),  # below to the left
    )

    @pytest.mark.parametrize("taken", range(len(PLACES) + 1))
    def test_each_place_is_tried_once_those_before_it_are_taken(self, taken: int) -> None:
        dots = [Mark(MarkKind.DOT, *spot) for _, spot in self.PLACES[:taken]]
        label, *_ = place_labels([_pin(100, 50), *dots], [SIZE, *[(0.0, 0.0)] * taken], ROOM)
        expected = (*self.PLACES[taken][0], *SIZE) if taken < len(self.PLACES) else None
        assert label == expected

    @pytest.mark.parametrize("touching", [(128, 57), (128, 43), (150, 50)])
    def test_a_label_may_touch_what_is_beside_it(self, touching: tuple[float, float]) -> None:
        dot = Mark(MarkKind.DOT, *touching)
        assert place_labels([_pin(100, 50), dot], [SIZE, (0, 0)], ROOM)[0] == (108, 45, 40, 10)

    @pytest.mark.parametrize(
        ("pin", "width", "height", "box"),
        [
            ((100, 50), 148, 100, (108, 45, 40, 10)),  # up to the right edge
            ((48, 50), 60, 100, (0, 45, 40, 10)),  # to the left
            ((25, 50), 50, 68, (5, 58, 40, 10)),  # to the top
            ((25, 18), 50, 30, (5, 0, 40, 10)),  # to the bottom
        ],
    )
    def test_a_label_may_reach_the_maps_very_edge(
        self, pin: tuple[float, float], width: float, height: float, box: Rect
    ) -> None:
        room = LabelRoom(width, height, pin_radius=5, dot_radius=2, gap=3)
        assert place_labels([_pin(*pin)], [SIZE], room) == [box]

    def test_a_label_with_no_room_anywhere_is_left_off(self) -> None:
        cramped = LabelRoom(width=30, height=30, pin_radius=5, dot_radius=2, gap=3)
        assert place_labels([_pin(15, 15)], [SIZE], cramped) == [None]

    def test_a_label_keeps_clear_of_a_label_already_placed(self) -> None:
        first, second = place_labels([_pin(100, 50), _pin(100, 56)], [SIZE, SIZE], ROOM)
        assert first == (108, 45, 40, 10)
        assert second is not None
        assert not _overlap(first, second)

    def test_the_pin_with_more_stories_chooses_first(self) -> None:
        few, many = _pin(100, 50, stories=1), _pin(100, 56, stories=3)
        first, second = place_labels([few, many], [SIZE, SIZE], ROOM)
        assert second == (108, 51, 40, 10)
        assert first != (108, 45, 40, 10)

    def test_a_dot_has_no_label_and_keeps_labels_off_it(self) -> None:
        dot = Mark(MarkKind.DOT, 115, 50)
        label, none = place_labels([_pin(100, 50), dot], [SIZE, (0, 0)], ROOM)
        assert none is None
        assert label == (52, 45, 40, 10)

    def test_a_regions_name_is_centred_on_its_mark(self) -> None:
        region = Mark(MarkKind.REGION, 100, 50, region=REGIONS[0])
        assert place_labels([region], [SIZE], ROOM) == [(80, 45, 40, 10)]

    def test_a_regions_name_is_moved_onto_the_map(self) -> None:
        region = Mark(MarkKind.REGION, 195, 98, region=REGIONS[0])
        assert place_labels([region], [SIZE], ROOM) == [(160, 90, 40, 10)]

    def test_a_regions_name_wider_than_the_map_starts_at_its_edge(self) -> None:
        region = Mark(MarkKind.REGION, 100, 50, region=REGIONS[0])
        assert place_labels([region], [(300.0, 10.0)], ROOM) == [(0, 45, 300, 10)]

    @pytest.mark.parametrize(
        ("at", "size", "corner"),
        [
            ((5, 50), SIZE, (0, 45)),  # over the left edge
            ((100, 2), SIZE, (80, 0)),  # over the bottom
            ((198, 50), (300.0, 10.0), (0, 45)),  # wider than the map, and to its right
            ((100, 98), (40.0, 150.0), (80, 0)),  # taller, and towards its top
        ],
    )
    def test_a_regions_name_goes_no_further_in_than_the_edge(
        self, at: tuple[float, float], size: tuple[float, float], corner: tuple[float, float]
    ) -> None:
        region = Mark(MarkKind.REGION, *at, region=REGIONS[0])
        assert place_labels([region], [size], ROOM) == [(*corner, *size)]

    def test_a_regions_name_tries_its_own_spot_then_steps_aside_and_up_and_down(self) -> None:
        region = Mark(MarkKind.REGION, 100, 50, region=REGIONS[0])
        tried = list(atlas_map._about_the_middle(region, SIZE, ROOM))  # noqa: SLF001
        # Half its width to the right and to the left, at each of five heights.
        assert tried == [(x, y, *SIZE) for y in (45, 55, 35, 65, 25) for x in (80, 100, 60)]

    def test_a_regions_name_moves_off_the_places_under_it(self) -> None:
        region = Mark(MarkKind.REGION, 100, 50, region=REGIONS[0])
        dot = Mark(MarkKind.DOT, 100, 50)
        box, _ = place_labels([region, dot], [SIZE, (0, 0)], ROOM)
        assert box is not None
        assert not _overlap(box, (98, 48, 4, 4))

    def test_a_regions_name_is_shown_even_when_every_place_for_it_is_taken(self) -> None:
        region = Mark(MarkKind.REGION, 15, 15, region=REGIONS[0])
        crowded = LabelRoom(width=30, height=30, pin_radius=5, dot_radius=2, gap=3)
        dots = [Mark(MarkKind.DOT, x, y) for x in range(2, 30, 4) for y in range(2, 30, 4)]
        boxes = place_labels([region, *dots], [(20.0, 10.0), *[(0.0, 0.0)] * len(dots)], crowded)
        assert boxes[0] is not None

    def test_a_pins_label_keeps_clear_of_a_regions_name(self) -> None:
        region = Mark(MarkKind.REGION, 130, 50, region=REGIONS[0])
        name, label = place_labels([region, _pin(100, 50)], [SIZE, SIZE], ROOM)
        assert name == (110, 45, 40, 10)
        assert label == (52, 45, 40, 10)

    # So low that a label has room only to the right and to the left of its pin.
    STRIP = LabelRoom(width=200, height=26, pin_radius=5, dot_radius=2, gap=3)

    def test_a_label_moves_to_leave_another_its_only_place(self) -> None:
        # The second pin's label has room only on its left, where the first one's goes.
        boxes = place_labels([_pin(100, 13, stories=2), _pin(160, 13)], [SIZE, SIZE], self.STRIP)
        assert boxes == [(52, 8, 40, 10), (112, 8, 40, 10)]

    def test_a_label_with_nowhere_else_to_go_stays_and_the_other_is_left_off(self) -> None:
        # As above, but the first pin is too near the left edge for a label there.
        boxes = place_labels([_pin(45, 13, stories=2), _pin(103, 13)], [SIZE, (90, 10)], self.STRIP)
        assert boxes == [(53, 8, 40, 10), None]

    def test_every_label_with_a_clear_place_has_it_before_any_moves_for_another(self) -> None:
        # The first pin's label could move to the left for the second's, but the third's
        # has room only there: it has its place, for all that its pin has the fewest stories.
        marks = [_pin(100, 13, stories=3), _pin(160, 13, stories=2), _pin(40, 13)]
        boxes = place_labels(marks, [SIZE] * 3, self.STRIP)
        assert boxes == [(108, 8, 40, 10), None, (48, 8, 40, 10)]

    def test_a_regions_name_does_not_move_for_a_pins_label(self) -> None:
        region = Mark(MarkKind.REGION, 130, 13, region=REGIONS[0])
        boxes = place_labels([region, _pin(160, 13)], [SIZE, SIZE], self.STRIP)
        assert boxes == [(110, 8, 40, 10), None]

    # A pin whose label has room only on its right, over two small labels, or its left.
    LOW = LabelRoom(width=264, height=21, pin_radius=1, dot_radius=1, gap=1)
    BETWEEN = (_pin(200, 10.5), _pin(252, 6.5, stories=2), _pin(252, 14.5, stories=2))
    BETWEEN_SIZES = (SIZE, (20.0, 3.0), (20.0, 3.0))

    def test_two_labels_move_for_one(self) -> None:
        on_the_left = Mark(MarkKind.DOT, 180, 10.5)
        marks, sizes = [*self.BETWEEN, on_the_left], [*self.BETWEEN_SIZES, (0.0, 0.0)]
        own, *small, _dot = place_labels(marks, sizes, self.LOW)
        assert own == (202, 5.5, 40, 10)
        assert small == [(242, 8.5, 20, 3), (242, 16.5, 20, 3)]

    def test_as_few_labels_move_as_need_be(self) -> None:
        on_the_left = _pin(140, 10.5, stories=2)
        marks, sizes = [*self.BETWEEN, on_the_left], [*self.BETWEEN_SIZES, (20.0, 10.0)]
        own, *small, left = place_labels(marks, sizes, self.LOW)
        assert own == (158, 5.5, 40, 10)
        assert small == [(230, 5, 20, 3), (230, 13, 20, 3)]
        assert left == (118, 5.5, 20, 10)

    def test_the_fewest_labels_move_whichever_side_they_are_on(self) -> None:
        # As above, the other way round: two labels on the left, and one on the right.
        marks = [
            _pin(64, 10.5),
            _pin(12, 6.5, stories=2),
            _pin(12, 14.5, stories=2),
            _pin(112, 10.5, stories=2),
            Mark(MarkKind.DOT, 125, 10.5),
        ]
        sizes = [SIZE, *[(20.0, 3.0)] * 3, (0.0, 0.0)]
        own, *small, right, _dot = place_labels(marks, sizes, self.LOW)
        assert own == (66, 5.5, 40, 10)
        assert small == [(14, 5, 20, 3), (14, 13, 20, 3)]
        assert right == (113, 11.5, 20, 3)

    def test_on_the_map_of_asia_every_pin_has_its_label(self, pins: tuple[Pin, ...]) -> None:
        """At the size of a 4K screen's spread, where Pakistan's left Itsa Faka's no place."""
        asia = next(each for each in ATLAS_MAPS if each.name == "Asia")
        unit = 2.245
        view = map_view(asia, 1704, 879)
        marks = marks_on(asia, pins, view)
        # The widths of the app's own type for the pins that crowd one another.
        widths = {"Itsa Faka": 132, "Pakistan": 128, "Tralla La": 126, "Persia": 98}
        widths |= {"Himalayas": 150, "Iraq": 67, "Bagdad": 113, "Damascus": 149, "Egypt": 89}
        sizes = [(widths.get(mark.label, len(mark.label) * 13.0 + 18), 40.0) for mark in marks]
        room = LabelRoom(view.width, view.height, 5 * unit, 2.6 * unit, 3 * unit)
        boxes = place_labels(marks, sizes, room)
        assert [mark.label for mark, box in zip(marks, boxes, strict=True) if box is None] == []

    @pytest.mark.parametrize("each", ATLAS_MAPS, ids=lambda each: each.name)
    def test_on_the_real_maps_nearly_every_pin_has_its_label(
        self, pins: tuple[Pin, ...], each: AtlasMap
    ) -> None:
        """At the size of the app's usual window, with type about as wide as the app's."""
        view = map_view(each, 760, 570)
        marks = marks_on(each, pins, view)
        sizes = [(len(mark.label) * 6.6 + 8, 17.0) for mark in marks]
        room = LabelRoom(view.width, view.height, pin_radius=5, dot_radius=2.6, gap=3)
        boxes = place_labels(marks, sizes, room)
        pinned = [box for mark, box in zip(marks, boxes, strict=True) if mark.kind is MarkKind.PIN]
        assert sum(box is None for box in pinned) <= 4
        assert sum(box is not None for box in pinned) >= 0.85 * len(pinned)


# At module level, not in TestLabels: mutmut runs pytest many times in one
# process, and a @given method fails there from the second run on
# (test_wiki_integration.py says why).
@given(
    spots=st.lists(
        st.tuples(st.integers(0, 200), st.integers(0, 100), st.sampled_from(list(MarkKind))),
        max_size=25,
        unique_by=lambda spot: spot[:2],
    ),
    width=st.integers(5, 80),
)
def test_no_label_lies_over_another_or_over_another_place_or_off_the_map(
    spots: list[tuple[int, int, MarkKind]], width: int
) -> None:
    marks = [
        Mark(kind, x, y, region=REGIONS[0]) if kind is MarkKind.REGION else Mark(kind, x, y)
        for x, y, kind in spots
    ]
    boxes = place_labels(marks, [(float(width), 10.0)] * len(marks), ROOM)

    assert len(boxes) == len(marks)
    for at, (mark, box) in enumerate(zip(marks, boxes, strict=True)):
        if mark.kind is MarkKind.DOT:
            assert box is None
        if mark.kind is MarkKind.REGION:
            assert box is not None
        if box is None:
            continue
        assert box[0] >= 0
        assert box[1] >= 0
        assert box[0] + box[2] <= ROOM.width
        assert box[1] + box[3] <= ROOM.height
        if mark.kind is not MarkKind.PIN:
            continue
        for other_at, (other, other_box) in enumerate(zip(marks, boxes, strict=True)):
            if other_at == at:
                continue
            if other_box is not None:
                assert not _overlap(box, other_box)
            if other.kind is not MarkKind.REGION:
                radius = ROOM.pin_radius if other.kind is MarkKind.PIN else ROOM.dot_radius
                reach = (other.x - radius, other.y - radius, 2 * radius, 2 * radius)
                assert not _overlap(box, reach)


class TestTheLabelInFocus:
    CRAMPED = LabelRoom(width=30, height=30, pin_radius=5, dot_radius=2, gap=3)

    def test_a_label_with_a_place_of_its_own_keeps_it(self) -> None:
        marks = [_pin(100, 50)]
        placed = place_labels(marks, [SIZE], ROOM)
        assert label_in_focus(marks, [SIZE], ROOM, placed, 0) == placed[0] == (108, 45, 40, 10)

    def test_a_label_left_off_the_map_is_given_a_place_on_it(self) -> None:
        marks = [_pin(15, 15)]
        placed = place_labels(marks, [(20.0, 10.0)], self.CRAMPED)
        assert placed == [None]
        box = label_in_focus(marks, [(20.0, 10.0)], self.CRAMPED, placed, 0)
        assert box is not None
        assert box[0] >= 0
        assert box[1] >= 0
        assert box[0] + box[2] <= self.CRAMPED.width
        assert box[1] + box[3] <= self.CRAMPED.height

    def test_it_takes_the_place_that_lies_over_the_least(self) -> None:
        # Crowded on every side but below: pins to the right, the left and above.
        marks = [_pin(100, 50, stories=1), *[_pin(x, y, stories=5) for x, y in CROWD]]
        sizes = [SIZE] * len(marks)
        placed = place_labels(marks, sizes, ROOM)
        assert placed[0] is None
        box = label_in_focus(marks, sizes, ROOM, placed, 0)
        assert box is not None
        in_the_way = [other for other in placed[1:] if other is not None and _overlap(box, other)]
        every_other = [
            sum(other is not None and _overlap(found, other) for other in placed[1:])
            for found in _places_about(marks[0])
        ]
        assert len(in_the_way) <= min(every_other)

    def test_a_dot_has_no_label_in_focus_either(self) -> None:
        marks = [Mark(MarkKind.DOT, 10, 10)]
        assert label_in_focus(marks, [(0.0, 0.0)], ROOM, [None], 0) is None

    def test_a_regions_name_keeps_its_place(self) -> None:
        marks = [Mark(MarkKind.REGION, 100, 50, region=REGIONS[0])]
        placed = place_labels(marks, [SIZE], ROOM)
        assert label_in_focus(marks, [SIZE], ROOM, placed, 0) == placed[0]


CROWD = [(125, 50), (75, 50), (100, 62), (100, 38), (125, 62), (75, 62), (125, 38), (75, 38)]


def _places_about(mark: Mark) -> list[Rect]:
    """Return the eight places about a pin, as `place_labels` tries them in `ROOM`."""
    width, height = SIZE
    beside, corner = ROOM.pin_radius + ROOM.gap, ROOM.pin_radius
    return [
        (mark.x + beside, mark.y - height / 2, width, height),
        (mark.x - beside - width, mark.y - height / 2, width, height),
        (mark.x - width / 2, mark.y + beside, width, height),
        (mark.x - width / 2, mark.y - beside - height, width, height),
        (mark.x + corner, mark.y + corner, width, height),
        (mark.x - corner - width, mark.y + corner, width, height),
        (mark.x + corner, mark.y - corner - height, width, height),
        (mark.x - corner - width, mark.y - corner - height, width, height),
    ]


class TestOffTheEarth:
    """The chart of the sky, and the moon that stands for it on the map of the world."""

    @pytest.mark.parametrize(
        ("space", "size"),
        [
            ((762, 570), (762, 570)),  # the top half of one page
            ((1523, 786), (1523, 786)),  # across the two-page spread
            ((3000, 500), (1050, 500)),  # no longer than its longest
            ((500, 900), (500, 400)),  # and no squarer than its squarest
        ],
    )
    def test_the_chart_fills_its_space_unless_that_is_very_long_or_very_square(
        self, space: tuple[float, float], size: tuple[float, float]
    ) -> None:
        view = map_view(SKY, *space)
        assert (view.width, view.height) == pytest.approx(size)

    def test_a_spot_on_the_chart_is_a_share_of_its_width_and_height(self) -> None:
        view = map_view(SKY, 800, 500)
        assert view.spot(0, 0) == pytest.approx((0, 0))
        assert view.spot(100, 50) == pytest.approx((800, 500))
        assert view.spot(25, 10) == pytest.approx((200, 100))

    def test_a_pin_is_in_the_middle_of_its_planet_and_knows_how_large_it_is(
        self, pins: tuple[Pin, ...]
    ) -> None:
        view = map_view(SKY, 800, 500)
        marks = {mark.label: mark for mark in marks_on(SKY, pins, view)}
        assert len(marks) == 6
        jupiter = marks["Jupiter"]
        assert (jupiter.x, jupiter.y) == view.spot(JUPITER.across, JUPITER.up)
        assert jupiter.body == pytest.approx(JUPITER.radius * 500)
        # The belt has no one body: its pin is on the belt, and no more.
        assert marks["The Asteroids"].body == 0

    def test_nothing_on_the_earth_is_on_a_body(self, pins: tuple[Pin, ...]) -> None:
        marks = marks_on(WORLD, pins, map_view(WORLD, 800, 800))
        assert [mark.label for mark in marks if mark.body] == ["Off Earth"]
        europe = ATLAS_MAPS[3]
        assert not any(mark.body for mark in marks_on(europe, pins, map_view(europe, 800, 600)))

    def test_the_worlds_moon_is_in_the_corner_the_globe_leaves(self) -> None:
        view = map_view(WORLD, 800, 800)
        x, y, radius = corner_moon(view)
        assert x + radius < view.width
        assert y + radius < view.height
        # Off the globe all round.
        for step in range(12):
            turn = step * math.pi / 6
            assert view.position(x + radius * math.cos(turn), y + radius * math.sin(turn)) is None

    @pytest.mark.parametrize("size", [(762, 570), (1523, 786)])
    def test_the_moons_name_is_under_it(
        self, pins: tuple[Pin, ...], size: tuple[float, float]
    ) -> None:
        view = map_view(WORLD, *size)
        marks = marks_on(WORLD, pins, view)
        room = LabelRoom(view.width, view.height, pin_radius=5, dot_radius=2, gap=3)
        at = next(at for at, mark in enumerate(marks) if mark.body)
        moon, name = marks[at], (70.0, 20.0)
        sizes = [name if mark.region else (0.0, 0.0) for mark in marks]
        box = place_labels(marks, sizes, room)[at]
        assert box is not None
        left, foot, width, height = box
        assert foot + height == pytest.approx(moon.y - moon.body - 3)
        # Centred under it, but for what would fall off the map.
        assert left == pytest.approx(min(moon.x - width / 2, view.width - width))

    def test_a_planets_label_is_clear_of_the_planet(self) -> None:
        planet = Mark(MarkKind.PIN, 60, 50, body=20)
        (box,) = place_labels([planet], [SIZE], ROOM)
        assert box == (60 + 20 + ROOM.gap, 45, *SIZE)

    def test_a_label_keeps_off_a_planet_that_is_not_its_own(self) -> None:
        pin = Mark(MarkKind.PIN, 60, 50)
        beside = Mark(MarkKind.PIN, 100, 50, body=30)
        box, _ = place_labels([pin, beside], [SIZE, (0, 0)], ROOM)
        assert box is not None
        assert box[0] + box[2] <= 60  # to the left, and not over the planet

    def test_a_tap_anywhere_on_a_planet_is_on_its_pin(self) -> None:
        marks = [Mark(MarkKind.PIN, 60, 50, body=30), Mark(MarkKind.PIN, 150, 50)]
        assert mark_at(marks, [None, None], (60, 79), 5) == 0
        assert mark_at(marks, [None, None], (60, 81), 5) is None

    def test_a_tap_where_two_overlap_is_on_the_one_whose_middle_is_nearer(self) -> None:
        moon, golden = Mark(MarkKind.PIN, 60, 50, body=30), Mark(MarkKind.PIN, 90, 50, body=20)
        assert mark_at([moon, golden], [None, None], (80, 50), 5) == 1
        assert mark_at([moon, golden], [None, None], (72, 50), 5) == 0

    def test_a_body_nearer_but_too_small_to_hold_the_tap_does_not_hide_one_that_does(self) -> None:
        large, small = Mark(MarkKind.PIN, 60, 50, body=40), Mark(MarkKind.PIN, 105, 50)
        assert mark_at([large, small], [None, None], (90, 50), 5) == 0

    def test_a_tap_on_the_worlds_moon_is_on_the_region(self, pins: tuple[Pin, ...]) -> None:
        view = map_view(WORLD, 800, 800)
        marks = marks_on(WORLD, pins, view)
        x, y, radius = corner_moon(view)
        at = mark_at(marks, [None] * len(marks), (x + 0.9 * radius, y), 1)
        assert at is not None
        assert marks[at].thing == REGIONS[-1]


class TestWhichRegionATapIsIn:
    """On the map of the world, a tap that is on no mark: anywhere within a region."""

    VIEW = map_view(ATLAS_MAPS[0], 1000, 500)
    MARKS = marks_on(ATLAS_MAPS[0], build_pins(), VIEW)
    NO_NAMES: tuple[None, ...] = (None,) * len(MARKS)
    # Europe's, Africa's and Asia's maps all show eastern Turkey.
    IN_THREE = (40.0, 36.0)

    def _region(self, place: tuple[float, float], boxes: Sequence[Rect | None]) -> Region | None:
        at = region_at(self.VIEW, self.MARKS, boxes, self.VIEW.spot(*place))
        return None if at is None else self.MARKS[at].region

    def _name_at(self, region: Region, spot: tuple[float, float]) -> list[Rect | None]:
        """Return every name left off but one region's, its middle at a spot."""
        boxes: list[Rect | None] = list(self.NO_NAMES)
        at = next(at for at, mark in enumerate(self.MARKS) if mark.region is region)
        boxes[at] = (spot[0] - 20, spot[1] - 5, 40, 10)
        return boxes

    @pytest.mark.parametrize(
        ("place", "region"),
        [
            ((-55.0, -10.0), REGIONS[1]),  # Brazil
            ((-100.0, 45.0), REGIONS[0]),  # the Dakotas
            ((10.0, 50.0), REGIONS[2]),  # Germany
            ((20.0, -20.0), REGIONS[3]),  # Botswana
            ((90.0, 50.0), REGIONS[4]),  # Siberia
            ((135.0, -25.0), REGIONS[5]),  # Australia
        ],
    )
    def test_a_tap_on_a_regions_land_is_in_the_region(
        self, place: tuple[float, float], region: Region
    ) -> None:
        assert self._region(place, self.NO_NAMES) is region

    @pytest.mark.parametrize(
        ("place", "region"),
        [
            ((-155.0, 30.0), REGIONS[0]),  # the Pacific north of Hawaii
            ((-150.0, -20.0), REGIONS[5]),  # the South Seas, across the antimeridian
            ((179.0, 0.0), REGIONS[5]),
            ((-179.0, 0.0), REGIONS[5]),
        ],
    )
    def test_a_tap_on_the_sea_a_regions_map_shows_is_in_the_region(
        self, place: tuple[float, float], region: Region
    ) -> None:
        assert self._region(place, self.NO_NAMES) is region

    @pytest.mark.parametrize("place", [(-35.0, 30.0), (0.0, -60.0), (80.0, -40.0), (0.0, 85.0)])
    def test_a_tap_in_no_region_is_in_none(self, place: tuple[float, float]) -> None:
        assert self._region(place, self.NO_NAMES) is None

    def test_a_tap_off_the_map_is_in_none(self) -> None:
        for spot in ((2.0, 2.0), (-5.0, 250.0), (500.0, 600.0)):
            assert region_at(self.VIEW, self.MARKS, self.NO_NAMES, spot) is None

    def test_where_regions_overlap_it_is_in_the_one_whose_name_is_nearest(self) -> None:
        spot = self.VIEW.spot(*self.IN_THREE)
        for region in (REGIONS[2], REGIONS[3], REGIONS[4]):
            assert region.box.holds(*self.IN_THREE)
            # That region's name alone is drawn, and right at the tap: the others are
            # as far off as their regions' own spots.
            assert self._region(self.IN_THREE, self._name_at(region, spot)) is region

    def test_a_name_with_no_room_to_be_drawn_is_as_near_as_its_regions_own_spot(self) -> None:
        spot = self.VIEW.spot(*self.IN_THREE)
        holders = [mark for mark in self.MARKS if mark.region in REGIONS[2:5]]
        nearest = min(holders, key=lambda mark: math.hypot(mark.x - spot[0], mark.y - spot[1]))
        assert self._region(self.IN_THREE, self.NO_NAMES) is nearest.region

    def test_a_name_nearer_but_of_a_region_the_tap_is_not_in_does_not_count(self) -> None:
        brazil = (-55.0, -10.0)
        boxes = self._name_at(REGIONS[3], self.VIEW.spot(*brazil))
        assert self._region(brazil, boxes) is REGIONS[1]

    def test_a_names_distance_is_from_its_middle(self) -> None:
        # The tap is at the middle of Europe's name, and a pixel from Africa's own spot.
        tap = self.IN_THREE
        marks = (
            Mark(MarkKind.REGION, 0, 0, region=REGIONS[2]),
            Mark(MarkKind.REGION, tap[0] + 1, tap[1], region=REGIONS[3]),
        )
        name = (tap[0] - 30, tap[1] - 15, 60.0, 30.0)
        assert region_at(_FlatView(360, 180), marks, (name, None), tap) == 0

    def test_a_regions_own_map_has_no_region_to_tap(self) -> None:
        europe = ATLAS_MAPS[3]
        view = map_view(europe, 600, 600)
        marks = marks_on(europe, build_pins(), view)
        assert region_at(view, marks, (None,) * len(marks), (300.0, 300.0)) is None

    def test_a_spot_within_a_region_is_named_for_the_region(self) -> None:
        assert within(REGIONS[1]) == "within South America"
        assert len({within(region) for region in REGIONS}) == len(REGIONS)

    def test_a_map_with_no_marks_has_none_either(self) -> None:
        assert region_at(self.VIEW, (), (), (500.0, 250.0)) is None

    def test_the_tap_is_worked_back_to_its_position_by_the_map_it_is_on(self) -> None:
        """Whatever the map's projection: here a degree is a pixel."""
        flat = _FlatView(360, 180)
        marks = (Mark(MarkKind.REGION, 0, 0, region=REGIONS[2]),)
        assert region_at(flat, marks, (None,), (10.0, 50.0)) == 0
        assert region_at(flat, marks, (None,), (10.0, 20.0)) is None


class TestWhichMarkATapIsOn:
    MARKS = (
        _pin(50, 50),
        _pin(150, 50),
        Mark(MarkKind.DOT, 100, 20),
        Mark(MarkKind.REGION, 100, 80, region=REGIONS[0]),
    )
    BOXES = ((58.0, 45.0, 40.0, 10.0), None, None, (80.0, 75.0, 40.0, 10.0))

    def _at(self, x: float, y: float, reach: float = 12) -> int | None:
        return mark_at(self.MARKS, self.BOXES, (x, y), reach)

    def test_a_tap_on_a_pin_is_on_it(self) -> None:
        assert self._at(50, 50) == 0
        assert self._at(150, 50) == 1

    def test_a_tap_near_a_pin_is_on_it_as_far_as_a_finger_reaches(self) -> None:
        assert self._at(150, 62) == 1
        assert self._at(150, 62.5) is None
        assert self._at(150, 62.5, reach=20) == 1

    def test_a_tap_between_two_pins_is_on_the_nearer(self) -> None:
        marks = (_pin(50, 50), _pin(60, 50))
        assert mark_at(marks, (None, None), (54, 50), 12) == 0
        assert mark_at(marks, (None, None), (56, 50), 12) == 1

    def test_a_tap_on_a_label_is_on_its_mark(self) -> None:
        assert self._at(90, 50) == 0
        assert self._at(58, 45) == 0
        assert self._at(98, 55) == 0

    def test_a_label_holds_a_tap_on_its_edge_and_none_outside_it(self) -> None:
        # The region's name, which has no pin near it to take the tap instead.
        for edge in ((80, 80), (120, 80), (100, 75), (100, 85)):
            assert self._at(*edge) == 3
        for outside in ((77, 80), (123, 80), (100, 60), (100, 88)):
            assert self._at(*outside) is None

    def test_a_tap_on_a_regions_name_is_on_the_region(self) -> None:
        assert self._at(100, 80) == 3
        # Its own spot counts for nothing without its name: it is no pin.
        assert mark_at(self.MARKS, (None, None, None, None), (100, 80), 12) is None

    def test_a_dot_takes_no_tap(self) -> None:
        assert self._at(100, 20) is None

    def test_a_tap_on_nothing_is_on_nothing(self) -> None:
        assert self._at(190, 95) is None

    def test_a_map_with_no_marks_takes_no_tap(self) -> None:
        assert mark_at((), (), (10, 10), 12) is None


class TestTheSeaTile:
    SEA = (10, 20, 30)
    DOT = (200, 210, 220)

    def _pixel(self, tile: bytes, side: int, column: int, row: int) -> tuple[int, ...]:
        at = 4 * (row * side + column)
        return tuple(tile[at : at + 4])

    def test_it_is_twice_as_tall_as_wide_with_four_bytes_a_pixel(self) -> None:
        assert len(sea_tile(8, self.SEA, self.DOT)) == 8 * 16 * 4

    def test_every_pixel_is_solid(self) -> None:
        assert set(sea_tile(8, self.SEA, self.DOT)[3::4]) == {255}

    def test_there_is_a_dot_in_the_middle_of_the_lower_half(self) -> None:
        tile = sea_tile(16, self.SEA, self.DOT)
        assert self._pixel(tile, 16, 8, 8) == (*self.DOT, 255)

    def test_the_dot_of_the_upper_half_is_half_a_tile_across_split_by_the_edges(self) -> None:
        tile = sea_tile(16, self.SEA, self.DOT)
        assert self._pixel(tile, 16, 0, 24) == (*self.DOT, 255)
        assert self._pixel(tile, 16, 15, 24) == (*self.DOT, 255)
        assert self._pixel(tile, 16, 8, 24) == (*self.SEA, 255)

    def test_each_dot_is_the_same_on_every_side(self) -> None:
        side = 16
        tile = sea_tile(side, self.SEA, self.DOT)
        for half in (0, side):
            for row in range(side):
                for column in range(side):
                    here = self._pixel(tile, side, column, half + row)
                    assert here == self._pixel(tile, side, side - 1 - column, half + row)
                    assert here == self._pixel(tile, side, column, half + side - 1 - row)

    def test_a_dot_reaches_a_fifth_of_the_tiles_width(self) -> None:
        # 3.2 pixels of 16, from the middle at 8: the third pixel across is all dot, and
        # the fourth, whose own middle is 3.5 away, has no more than the dot's rim.
        tile = sea_tile(16, self.SEA, self.DOT)
        assert self._pixel(tile, 16, 10, 8) == (*self.DOT, 255)
        assert self.SEA[0] < self._pixel(tile, 16, 11, 8)[0] < self.DOT[0] / 2

    def test_between_the_dots_is_sea(self) -> None:
        tile = sea_tile(16, self.SEA, self.DOT)
        assert self._pixel(tile, 16, 0, 0) == (*self.SEA, 255)
        assert self._pixel(tile, 16, 8, 16) == (*self.SEA, 255)

    def test_a_dots_rim_is_blended(self) -> None:
        tile = sea_tile(32, self.SEA, self.DOT)
        reds = {tile[at] for at in range(0, len(tile), 4)}
        assert len(reds) > 2
        assert min(reds) == self.SEA[0]
        assert max(reds) == self.DOT[0]


class TestWhichMapsAreWide:
    """On the two-page spread a wide map lies across both pages."""

    def test_the_worlds_is(self) -> None:
        assert is_wide(ATLAS_MAPS[0]) is True
        assert ATLAS_MAPS[0].region is None

    @pytest.mark.parametrize(
        ("name", "wide"),
        [
            ("North America", True),
            ("South America", False),
            ("Europe", False),
            ("Africa", False),
            ("Asia", True),
            ("Australasia and the South Seas", True),
            ("Off Earth", True),
        ],
    )
    def test_a_regions_is_if_it_is_much_wider_than_tall(self, name: str, wide: bool) -> None:
        (the_map,) = (each for each in ATLAS_MAPS if each.name == name)
        assert is_wide(the_map) is wide

    def test_one_of_just_the_shape_is_wide(self) -> None:
        europe = ATLAS_MAPS[3]
        assert europe.region is not None
        with patch.object(atlas_map, "WIDE_MAP_SHAPE", region_shape(europe.region.box)):
            assert is_wide(europe) is True

    def test_every_region_is_one_or_the_other_by_a_clear_margin(self) -> None:
        """None is so near the line that a small change to its box would move it."""
        shapes = [region_shape(each.region.box) for each in ON_EARTH if each.region]
        assert len(shapes) == len(REGIONS) - 1
        assert all(abs(shape - WIDE_MAP_SHAPE) > 0.1 for shape in shapes), shapes

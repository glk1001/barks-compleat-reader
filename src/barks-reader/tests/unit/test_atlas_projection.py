"""Tests for the atlas's two projections and the maps fitted to a space."""

from __future__ import annotations

import math

import pytest
from barks_reader.core import atlas_projection
from barks_reader.core.atlas_outlines import UNITS_PER_DEGREE
from barks_reader.core.atlas_projection import (
    MOST_STRETCH,
    MapBox,
    MapView,
    region_shape,
    region_view,
    world_view,
)

NORTH_AMERICA = MapBox(-170, 5, -50, 75)
# Width over height of its map drawn true to shape: 120 degrees east, narrowed for the
# middle latitude, over 70 north.
NORTH_AMERICAS_SHAPE = 120 * math.cos(math.radians(40)) / 70
SOUTH_SEAS = MapBox(108, -50, 262, 25, seam=-30)
HALF_TURN = 180
# Width over height of the Equal Earth map of the whole globe.
EQUAL_EARTH_SHAPE = 2.05458

SOME_POSITIONS = [
    (0.0, 0.0),
    (-124.1, 40.8),
    (151.2, -33.9),
    (179.99, 67.5),
    (-179.99, -16.5),
    (-30.01, 10.0),
    (-29.99, 10.0),
    (12.34, 89.99),
    (-70.0, -89.99),
]


def _hundredths(places: list[tuple[float, float]]) -> list[int]:
    return [round(value * UNITS_PER_DEGREE) for place in places for value in place]


def _cell_area(view: MapView, longitude: float, latitude: float, size: float) -> float:
    """Return the area on the map of a small cell of the grid."""
    corners = [
        view.spot(longitude, latitude),
        view.spot(longitude + size, latitude),
        view.spot(longitude + size, latitude + size),
        view.spot(longitude, latitude + size),
    ]
    doubled = sum(
        a[0] * b[1] - b[0] * a[1] for a, b in zip(corners, [*corners[1:], corners[0]], strict=True)
    )
    return abs(doubled) / 2


class TestTheWorld:
    def test_the_map_keeps_the_shape_of_the_projection(self) -> None:
        view = world_view(1000, 1000)

        assert view.width == pytest.approx(1000)
        assert view.width / view.height == pytest.approx(EQUAL_EARTH_SHAPE, rel=1e-5)

    def test_a_wide_space_is_filled_to_its_height(self) -> None:
        view = world_view(4000, 300)

        assert view.height == pytest.approx(300)
        assert view.width == pytest.approx(300 * EQUAL_EARTH_SHAPE, rel=1e-5)

    def test_the_middle_of_the_globe_is_the_middle_of_the_map(self) -> None:
        view = world_view(1000, 1000)

        assert view.spot(0, 0) == pytest.approx((view.width / 2, view.height / 2))

    def test_the_equator_runs_from_side_to_side_and_the_poles_are_top_and_bottom(self) -> None:
        view = world_view(1000, 1000)

        assert view.spot(-180, 0) == pytest.approx((0, view.height / 2))
        assert view.spot(180, 0) == pytest.approx((view.width, view.height / 2))
        assert view.spot(0, 90) == pytest.approx((view.width / 2, view.height))
        assert view.spot(0, -90) == pytest.approx((view.width / 2, 0))

    def test_east_is_right_and_north_is_up(self) -> None:
        view = world_view(1000, 1000)
        x, y = view.spot(-124.1, 40.8)

        assert view.spot(-100, 40.8)[0] > x
        assert view.spot(-124.1, 50)[1] > y

    def test_a_pole_is_a_line_narrower_than_the_equator(self) -> None:
        view = world_view(1000, 1000)
        pole = view.spot(180, 90)[0] - view.spot(-180, 90)[0]

        assert 0.5 * view.width < pole < 0.7 * view.width

    @pytest.mark.parametrize("latitude", [-80.0, -45.0, 20.0, 60.0, 85.0])
    @pytest.mark.parametrize("longitude", [-170.0, 0.0, 90.0])
    def test_every_part_of_the_globe_has_its_true_share_of_the_map(
        self, longitude: float, latitude: float
    ) -> None:
        view = world_view(100_000, 100_000)
        size = 0.5

        def true_share(south: float) -> float:
            return math.sin(math.radians(south + size)) - math.sin(math.radians(south))

        at_the_equator = _cell_area(view, 0, 0, size) / true_share(0)
        here = _cell_area(view, longitude, latitude, size) / true_share(latitude)

        assert here == pytest.approx(at_the_equator, rel=1e-3)

    def test_the_edge_is_the_curved_outline_of_the_whole_globe(self) -> None:
        view = world_view(1000, 1000)
        edge = view.edge()
        across, up = edge[0::2], edge[1::2]

        assert min(across) == pytest.approx(0)
        assert max(across) == pytest.approx(view.width)
        assert min(up) == pytest.approx(0)
        assert max(up) == pytest.approx(view.height)
        # A point every five degrees from pole to pole, up one side and down the other.
        assert len(edge) == 2 * 2 * (180 // 5 + 1)
        # Curved: at the poles the sides are well in from the corners.
        assert across[up.index(max(up))] < 0.85 * view.width
        # And the same on both sides of the middle.
        assert sorted(across) == pytest.approx(sorted(view.width - x for x in across))


class TestARegion:
    def test_the_box_fills_the_map_from_corner_to_corner(self) -> None:
        view = region_view(NORTH_AMERICA, 1000, 1000)

        assert view.spot(-170, 5) == pytest.approx((0, 0))
        assert view.spot(-50, 75) == pytest.approx((view.width, view.height))
        assert view.edge() == pytest.approx(
            [0, 0, view.width, 0, view.width, view.height, 0, view.height]
        )

    def test_a_degree_east_is_narrowed_for_the_middle_latitude(self) -> None:
        """In a space of the map's own shape, where nothing is stretched."""
        view = region_view(NORTH_AMERICA, 10_000 * NORTH_AMERICAS_SHAPE, 10_000)
        east = view.spot(-99, 40)[0] - view.spot(-100, 40)[0]
        north = view.spot(-100, 41)[1] - view.spot(-100, 40)[1]

        assert east / north == pytest.approx(math.cos(math.radians(40)))

    def test_the_grid_is_plain(self) -> None:
        view = region_view(NORTH_AMERICA, 1000, 1000)
        step = view.spot(-99, 40)[0] - view.spot(-100, 40)[0]

        assert view.spot(-60, 70)[0] - view.spot(-61, 70)[0] == pytest.approx(step)
        assert view.spot(-60, 10)[0] - view.spot(-61, 10)[0] == pytest.approx(step)

    def test_its_shape_is_its_width_over_its_height_with_the_degrees_east_narrowed(self) -> None:
        assert region_shape(NORTH_AMERICA) == pytest.approx(NORTH_AMERICAS_SHAPE)
        assert pytest.approx(1.313, abs=0.001) == NORTH_AMERICAS_SHAPE

    @pytest.mark.parametrize("height", [400, 1000, 3000])
    def test_in_a_space_of_its_own_shape_the_map_fills_it_and_keeps_its_shape(
        self, height: float
    ) -> None:
        view = region_view(NORTH_AMERICA, height * NORTH_AMERICAS_SHAPE, height)

        assert (view.width, view.height) == pytest.approx((height * NORTH_AMERICAS_SHAPE, height))

    @pytest.mark.parametrize(("width", "height"), [(1000, 1000), (3000, 400), (400, 3000)])
    def test_the_map_is_as_large_as_fits_and_never_larger_than_its_space(
        self, width: float, height: float
    ) -> None:
        view = region_view(NORTH_AMERICA, width, height)

        assert view.width <= width + 1e-9
        assert view.height <= height + 1e-9
        assert view.width == pytest.approx(width) or view.height == pytest.approx(height)

    def test_with_a_little_room_to_spare_it_is_stretched_to_fill_the_space(self) -> None:
        """A space a tenth taller than the map's shape: the map is drawn a tenth taller."""
        width = 1000.0
        height = 1.1 * width / NORTH_AMERICAS_SHAPE
        view = region_view(NORTH_AMERICA, width, height)

        assert (view.width, view.height) == pytest.approx((width, height))

    def test_it_is_stretched_no_more_than_a_fifth_however_tall_the_space(self) -> None:
        width = 400.0
        view = region_view(NORTH_AMERICA, width, 3000)

        assert pytest.approx(1.2) == MOST_STRETCH
        assert view.width == pytest.approx(width)
        assert view.height == pytest.approx(MOST_STRETCH * width / NORTH_AMERICAS_SHAPE)

    def test_nor_more_than_a_fifth_however_wide(self) -> None:
        height = 400.0
        view = region_view(NORTH_AMERICA, 3000, height)

        assert view.height == pytest.approx(height)
        assert view.width == pytest.approx(MOST_STRETCH * height * NORTH_AMERICAS_SHAPE)

    def test_a_stretched_map_still_runs_from_corner_to_corner_of_its_box(self) -> None:
        view = region_view(NORTH_AMERICA, 400, 3000)

        assert view.spot(-170, 5) == pytest.approx((0, 0))
        assert view.spot(-50, 75) == pytest.approx((view.width, view.height))
        assert view.position(view.width / 2, view.height / 2) == pytest.approx((-110, 40))

    def test_across_the_antimeridian_the_far_side_follows_on(self) -> None:
        view = region_view(SOUTH_SEAS, 1000, 1000)
        degree = view.spot(171, 0)[0] - view.spot(170, 0)[0]

        # Fiji's two halves, and the Cook Islands beyond them.
        assert view.spot(-179, -17)[0] - view.spot(179, -17)[0] == pytest.approx(2 * degree)
        assert view.spot(-161.1, -7.1)[0] == pytest.approx(view.spot(198.9, -7.1)[0])
        assert view.spot(-98, 25) == pytest.approx((view.width, view.height))

    def test_only_what_is_west_of_the_seam_is_moved(self) -> None:
        view = region_view(SOUTH_SEAS, 1000, 1000)
        degree = view.spot(171, 0)[0] - view.spot(170, 0)[0]

        assert view.spot(-29.99, 0)[0] < 0
        assert view.spot(-30.01, 0)[0] - view.spot(-29.99, 0)[0] == pytest.approx(359.98 * degree)

    def test_what_is_on_the_seam_itself_is_not_moved(self) -> None:
        view = region_view(SOUTH_SEAS, 1000, 1000)
        assert SOUTH_SEAS.seam is not None
        here = view.spot(SOUTH_SEAS.seam, 0)

        assert here[0] < 0
        assert view.spots(_hundredths([(SOUTH_SEAS.seam, 0)])) == pytest.approx(here)


class TestTheWayBackFromASpot:
    """A tap is at a spot: `position` says what on the globe falls there."""

    VIEWS = (
        world_view(1000, 1000),
        world_view(640, 200),
        region_view(NORTH_AMERICA, 800, 600),
        region_view(SOUTH_SEAS, 800, 600),
    )

    @pytest.mark.parametrize("view", VIEWS[:2])
    @pytest.mark.parametrize("place", SOME_POSITIONS)
    def test_on_the_world_a_positions_spot_leads_back_to_the_position(
        self, view: MapView, place: tuple[float, float]
    ) -> None:
        assert view.position(*view.spot(*place)) == pytest.approx(place, abs=1e-6)

    @pytest.mark.parametrize("place", [(-124.1, 40.8), (-170.0, 5.0), (-50.0, 75.0)])
    def test_in_a_region_it_does_too(self, place: tuple[float, float]) -> None:
        view = self.VIEWS[2]
        assert view.position(*view.spot(*place)) == pytest.approx(place)

    @pytest.mark.parametrize("place", [(151.2, -33.9), (179.5, 0.0), (-179.5, 0.0), (-98.0, 24.9)])
    def test_across_the_antimeridian_the_far_side_comes_back_as_a_western_longitude(
        self, place: tuple[float, float]
    ) -> None:
        view = self.VIEWS[3]
        found = view.position(*view.spot(*place))
        assert found == pytest.approx(place)
        assert found is not None
        assert abs(found[0]) <= HALF_TURN

    def test_the_antimeridian_itself_comes_back_as_180_east(self) -> None:
        # A degree to a pixel, so that the spot is exactly on it.
        view = atlas_projection._RegionView(SOUTH_SEAS, 1.0, 1.0)  # noqa: SLF001
        assert view.position(HALF_TURN - SOUTH_SEAS.west, 50) == (HALF_TURN, 0)

    def test_the_poles_and_the_sides_of_the_world_are_still_on_it(self) -> None:
        view = self.VIEWS[0]
        top = view.position(view.width / 2, view.height)
        assert top == pytest.approx((0.0, 90.0), abs=1e-4)
        assert view.position(view.width / 2, 0) == pytest.approx((0.0, -90.0), abs=1e-4)
        assert view.position(0, view.height / 2) == pytest.approx((-180.0, 0.0), abs=1e-6)
        assert view.position(view.width, view.height / 2) == pytest.approx((180.0, 0.0), abs=1e-6)

    @pytest.mark.parametrize(
        ("across", "up"),
        [
            (0.5, 1.01),  # above the north pole's line
            (0.5, -0.01),  # below the south pole's
            (-0.01, 0.5),  # west of the western side
            (1.01, 0.5),  # east of the eastern
            (0.02, 0.98),  # in the corner the curved side leaves
            (0.98, 0.02),
        ],
    )
    def test_a_spot_off_the_world_is_nowhere(self, across: float, up: float) -> None:
        view = self.VIEWS[0]
        assert view.position(across * view.width, up * view.height) is None

    @pytest.mark.parametrize(("across", "up"), [(-1, 10), (10, -1), (801, 10), (10, 601)])
    def test_a_spot_off_a_regions_map_is_nowhere(self, across: float, up: float) -> None:
        for view in self.VIEWS[2:]:
            assert view.position(across * view.width / 800, up * view.height / 600) is None


class TestManyPositionsAtOnce:
    @pytest.mark.parametrize(
        "view",
        [
            world_view(1234, 987),
            region_view(NORTH_AMERICA, 1234, 987),
            region_view(SOUTH_SEAS, 1234, 987),
        ],
        ids=["world", "region", "region across the antimeridian"],
    )
    def test_each_falls_where_it_would_alone(self, view: MapView) -> None:
        packed = _hundredths(SOME_POSITIONS)

        one_by_one = [
            value
            for at in range(0, len(packed), 2)
            for value in view.spot(packed[at] / UNITS_PER_DEGREE, packed[at + 1] / UNITS_PER_DEGREE)
        ]

        assert view.spots(packed) == pytest.approx(one_by_one)

    @pytest.mark.parametrize(
        "view", [world_view(100, 100), region_view(SOUTH_SEAS, 100, 100)], ids=["world", "region"]
    )
    def test_none_gives_none(self, view: MapView) -> None:
        assert view.spots([]) == []


class TestABox:
    @pytest.mark.parametrize(
        "edges",
        [(10, 0, 10, 20), (10, 0, 5, 20), (0, 20, 10, 20), (0, 30, 10, 20)],
    )
    def test_its_west_and_south_edges_come_first(self, edges: tuple[int, int, int, int]) -> None:
        with pytest.raises(ValueError, match="west and south edges first"):
            MapBox(*edges)

    @pytest.mark.parametrize(
        ("edges", "seam"),
        [((0, -91, 10, 20), None), ((0, 0, 10, 91), None), ((-100, 0, 261, 20), -110)],
    )
    def test_it_stays_on_the_globe(
        self, edges: tuple[int, int, int, int], seam: int | None
    ) -> None:
        with pytest.raises(ValueError, match="off the globe"):
            MapBox(*edges, seam=seam)

    def test_across_the_antimeridian_it_must_name_its_seam(self) -> None:
        with pytest.raises(ValueError, match="only then"):
            MapBox(108, -50, 262, 25)

    def test_elsewhere_it_has_no_seam(self) -> None:
        with pytest.raises(ValueError, match="only then"):
            MapBox(-170, 5, -50, 75, seam=100)

    @pytest.mark.parametrize("seam", [108, 150, -98, -150, 180])
    def test_its_seam_is_outside_it(self, seam: int) -> None:
        with pytest.raises(ValueError, match="outside its box"):
            MapBox(108, -50, 262, 25, seam=seam)

    @pytest.mark.parametrize("seam", [-97, -30, 107])
    def test_a_seam_anywhere_outside_it_will_do(self, seam: int) -> None:
        assert MapBox(108, -50, 262, 25, seam=seam).seam == seam

    def test_it_holds_what_is_within_it_and_on_its_edges(self) -> None:
        box = MapBox(-10, 0, 10, 20)

        assert box.holds(0, 10)
        assert box.holds(-10, 0)
        assert box.holds(10, 20)

    @pytest.mark.parametrize(
        ("longitude", "latitude"), [(-10.1, 10), (10.1, 10), (0, -0.1), (0, 20.1)]
    )
    def test_it_does_not_hold_what_is_past_an_edge(self, longitude: float, latitude: float) -> None:
        assert not MapBox(-10, 0, 10, 20).holds(longitude, latitude)

    def test_across_the_antimeridian_it_holds_both_sides(self) -> None:
        assert SOUTH_SEAS.holds(166, -11)
        assert SOUTH_SEAS.holds(180, 0)
        assert SOUTH_SEAS.holds(-180, 0)
        assert SOUTH_SEAS.holds(-161.1, -7.1)
        assert SOUTH_SEAS.holds(-98, 25)

    @pytest.mark.parametrize("longitude", [-97.9, -30.1, -29.9, 0, 107.9])
    def test_across_the_antimeridian_it_does_not_hold_the_rest_of_the_globe(
        self, longitude: float
    ) -> None:
        assert not SOUTH_SEAS.holds(longitude, 0)

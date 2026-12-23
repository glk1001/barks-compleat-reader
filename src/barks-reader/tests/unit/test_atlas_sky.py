"""Tests for the atlas's chart of the sky: what is on it, and how it is drawn."""
# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_tags import BARKS_TAGGED_TITLES
from barks_fantagraphics.barks_tags_data import BARKS_PLACES_OFF_THE_EARTH
from barks_reader.core import atlas_sky_drawing as drawing
from barks_reader.core.atlas_map import ATLAS_MAPS, MAX_LINE_POINTS, map_view
from barks_reader.core.atlas_outlines import load_outlines
from barks_reader.core.atlas_sky import (
    ASTEROIDS,
    BODIES,
    CHART_BOX,
    EARTH,
    GOLDEN_MOON,
    JUPITER,
    MARS,
    MOON,
    PLUTO,
    Body,
    body_named,
    chart_measure,
)
from barks_reader.core.atlas_sky_drawing import Fill, Stroke, captions, moon_shapes, sky_shapes

if TYPE_CHECKING:
    from barks_reader.core.atlas_outlines import AtlasOutlines
    from barks_reader.core.atlas_sky_drawing import Shape

SKY = ATLAS_MAPS[-1]
# The chart on one page and across the two-page spread, and at its squarest and longest.
SIZES = [(762.0, 570.0), (1523.0, 786.0), (1000.0, 800.0), (1050.0, 500.0)]


@pytest.fixture(scope="module")
def outlines() -> AtlasOutlines:
    return load_outlines()


def _spots(shape: Shape) -> list[tuple[float, float]]:
    values = shape.points if isinstance(shape, Stroke) else shape.mesh.vertices
    step = 2 if isinstance(shape, Stroke) else 4
    return list(zip(values[0::step], values[1::step], strict=True))


def _area(shape: Fill) -> float:
    spots, corners = _spots(shape), shape.mesh.indices
    total = 0.0
    for at in range(0, len(corners), 3):
        (ax, ay), (bx, by), (cx, cy) = (spots[corner] for corner in corners[at : at + 3])
        total += abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    return total


class TestTheBodies:
    def test_every_story_off_the_earth_is_on_one_body(self) -> None:
        for tag in BARKS_PLACES_OFF_THE_EARTH:
            for title in BARKS_TAGGED_TITLES[tag]:
                holding = [b for b in BODIES if b.tag is tag and b.title in (None, title)]
                assert len(holding) == 1, title.name

    def test_a_body_for_one_story_is_for_one_its_place_lists(self) -> None:
        for body in BODIES:
            if body.title is not None:
                assert body.tag is not None
                assert body.title in BARKS_TAGGED_TITLES[body.tag], body.name

    def test_each_is_on_the_chart_and_found_by_its_name(self) -> None:
        for body in BODIES:
            assert CHART_BOX.holds(body.across, body.up)
            assert body_named(body.name) is body

    @pytest.mark.parametrize("size", SIZES)
    def test_none_is_cut_off_but_the_earth_and_none_touch_but_the_two_moons(
        self, size: tuple[float, float]
    ) -> None:
        view, measure = map_view(SKY, *size), chart_measure(*size)
        at = {body: (*view.spot(body.across, body.up), body.radius * measure) for body in BODIES}
        for body, (x, y, radius) in at.items():
            inside = min(x, view.width - x, y, view.height - y) - radius
            assert (inside > 0) is (body is not EARTH), body.name

        def gap(one: Body, other: Body) -> float:
            (x, y, r), (p, q, s) = at[one], at[other]
            return math.hypot(p - x, q - y) - r - s

        touching = [
            {one.name, other.name}
            for place, one in enumerate(BODIES)
            for other in BODIES[place + 1 :]
            if gap(one, other) < 0
        ]
        assert touching == [{GOLDEN_MOON.name, MOON.name}]

    @pytest.mark.parametrize("size", SIZES)
    def test_the_golden_moon_peeks_round_the_moon_with_its_pin_in_sight(
        self, size: tuple[float, float]
    ) -> None:
        view, measure = map_view(SKY, *size), chart_measure(*size)
        x, y = view.spot(MOON.across, MOON.up)
        p, q = view.spot(GOLDEN_MOON.across, GOLDEN_MOON.up)
        assert math.hypot(p - x, q - y) > MOON.radius * measure

    def test_a_long_chart_is_measured_by_its_height_and_a_square_one_by_its_width(self) -> None:
        assert chart_measure(2000, 1000) == 1000
        assert chart_measure(1000, 1000) == pytest.approx(1000 / 1.45)


class TestTheDrawing:
    def test_the_same_sky_is_drawn_every_time(self, outlines: AtlasOutlines) -> None:
        view = map_view(SKY, 762, 570)
        assert sky_shapes(view, outlines.world, 1) == sky_shapes(view, outlines.world, 1)

    def test_a_chart_twice_the_size_has_everything_in_the_same_place(
        self, outlines: AtlasOutlines
    ) -> None:
        small = sky_shapes(map_view(SKY, 762, 570), outlines.world, 1)
        large = sky_shapes(map_view(SKY, 1524, 1140), outlines.world, 2)
        assert len(small) == len(large)
        for one, other in zip(small, large, strict=True):
            assert one.colour == other.colour
            for (x, y), (p, q) in zip(_spots(one), _spots(other), strict=True):
                assert (2 * x, 2 * y) == pytest.approx((p, q))

    def test_every_shape_is_one_kivy_can_draw(self, outlines: AtlasOutlines) -> None:
        for shape in sky_shapes(map_view(SKY, 3046, 1572), outlines.world, 4):
            if isinstance(shape, Stroke):
                assert 4 <= len(shape.points) <= 2 * MAX_LINE_POINTS
                assert shape.width > 0
            else:
                assert 0 < len(shape.mesh.indices) < 65_535
                assert len(shape.mesh.indices) % 3 == 0
                assert max(shape.mesh.indices) < len(shape.mesh.vertices) / 4

    def test_the_stars_are_behind_everything(self, outlines: AtlasOutlines) -> None:
        first, *rest = sky_shapes(map_view(SKY, 762, 570), outlines.world, 1)
        assert first.colour == drawing._STAR
        assert drawing._STAR not in {shape.colour for shape in rest}

    def test_the_moon_is_drawn_over_the_golden_moon(self, outlines: AtlasOutlines) -> None:
        colours = [s.colour for s in sky_shapes(map_view(SKY, 762, 570), outlines.world, 1)]
        assert colours.index(drawing._GOLD) < colours.index(drawing._MOON)

    def test_an_orbit_goes_through_each_of_the_planets_round_the_sun(
        self, outlines: AtlasOutlines
    ) -> None:
        view = map_view(SKY, 1523, 786)
        dashes = [
            shape for shape in sky_shapes(view, outlines.world, 2) if shape.colour == drawing._ORBIT
        ]
        for body in (MARS, JUPITER, PLUTO):
            x, y = view.spot(body.across, body.up)
            nearest = min(math.hypot(p - x, q - y) for dash in dashes for p, q in _spots(dash))
            assert nearest < 12, body.name

    def test_the_asteroids_are_about_their_pin(self, outlines: AtlasOutlines) -> None:
        view = map_view(SKY, 1523, 786)
        (belt,) = [
            shape
            for shape in sky_shapes(view, outlines.world, 2)
            if shape.colour == drawing._ASTEROID
        ]
        x, y = view.spot(ASTEROIDS.across, ASTEROIDS.up)
        assert sum(math.hypot(p - x, q - y) < 100 for p, q in _spots(belt)) > 30

    def test_each_planet_with_no_pin_is_named_just_under_it(self) -> None:
        view = map_view(SKY, 1000, 600)
        named = {caption.text: caption for caption in captions(view, 5)}
        assert set(named) == {body.name for body in BODIES if body.tag is None}
        x, y = view.spot(MARS.across, MARS.up)
        assert named["Mars"].x == x
        assert named["Mars"].top == pytest.approx(y - MARS.radius * 600 - 5)
        # The Earth's middle is hard by the edge: a name under that would be cut off.
        assert named["Earth"].x > view.spot(EARTH.across, EARTH.up)[0] + 20


class TestAGlobe:
    GLOBE = drawing._Globe(100, 100, 50, 1)

    def _away(self, shape: Shape) -> list[float]:
        return [math.hypot(x - 100, y - 100) for x, y in _spots(shape)]

    def test_nothing_is_drawn_outside_it_but_its_glow(self, outlines: AtlasOutlines) -> None:
        globe = self.GLOBE
        every = [
            *globe.plain(drawing._MARS),
            *globe.moon(),
            *globe.jupiter(),
            *globe.dream_planet(),
            *globe.earth(outlines.world),
        ]
        assert max(away for shape in every for away in self._away(shape)) <= 50 + 1e-6
        for glowing in (globe.golden_moon(), globe.valhalla()):
            glow, *rest = glowing
            assert min(self._away(glow)) > 50
            assert max(away for shape in rest for away in self._away(shape)) <= 50 + 1e-6

    def test_its_dark_side_is_a_crescent_away_from_the_light(self) -> None:
        *_, shadow, outline = self.GLOBE.plain(drawing._MARS)
        assert isinstance(shadow, Fill)
        assert shadow.colour == drawing._SHADOW
        # What two discs of one size do not share: worked out from how far apart they are.
        apart = 50 * math.hypot(*drawing._LIT_FROM)
        shared = 2 * 50**2 * math.acos(apart / 100) - apart / 2 * math.sqrt(4 * 50**2 - apart**2)
        assert _area(shadow) == pytest.approx(math.pi * 50**2 - shared, rel=0.01)
        # Lit from the upper left: the shadow is to the lower right.
        across = [x for x, _ in _spots(shadow)]
        up = [y for _, y in _spots(shadow)]
        assert sum(across) / len(across) > 110
        assert sum(up) / len(up) < 100
        assert isinstance(outline, Stroke)
        assert outline.closed

    def test_a_band_is_as_much_of_the_disc_as_lies_between_its_edges(self) -> None:
        band, *edges = self.GLOBE._band(-0.2, 0.3, drawing._DREAMS_STRIPES)
        assert isinstance(band, Fill)
        assert {round(min(y for _, y in _spots(band))), round(max(y for _, y in _spots(band)))} == {
            90,
            115,
        }

        def under(level: float) -> float:
            return level * math.sqrt(1 - level**2) + math.asin(level)

        assert _area(band) == pytest.approx(50**2 * (under(0.3) - under(-0.2)), rel=0.01)
        assert [{round(y) for _, y in _spots(edge)} for edge in edges] == [{90}, {115}]

    def test_the_small_moon_of_the_world_is_a_moon_in_its_corner(self) -> None:
        view = map_view(ATLAS_MAPS[0], 800, 800)
        shapes = moon_shapes(view, 1)
        assert shapes[0].colour == drawing._MOON
        spots = [spot for shape in shapes for spot in _spots(shape)]
        assert min(x for x, _ in spots) > 0.9 * view.width
        assert max(x for x, _ in spots) < view.width
        assert max(y for _, y in spots) < view.height


class TestTheEarth:
    GLOBE = drawing._Globe(0, 0, 1, 0.01)

    def test_the_americas_are_on_the_half_that_shows(self) -> None:
        for longitude, latitude in ((-90, 40), (-60, -5), (-75, 5), (-100, 60)):
            x, y, near = drawing._from_space(longitude, latitude)
            assert near > 0
            assert x > 0
            assert math.hypot(x, y) < 1

    def test_the_far_side_does_not_show(self) -> None:
        assert drawing._from_space(80, 20)[2] < 0  # India
        middle = drawing._from_space(-112, 22)
        assert middle == pytest.approx((0, 0, 1))

    def test_north_is_up(self) -> None:
        assert drawing._from_space(-112, 60)[1] > 0 > drawing._from_space(-112, -20)[1]

    def test_land_over_the_edge_is_drawn_as_far_as_the_edge(self) -> None:
        assert drawing._drawn_in(0.3, 0.4, 0.8) == (0.3, 0.4)
        assert drawing._drawn_in(0.3, 0.4, -0.8) == pytest.approx((0.6, 0.8))

    def test_a_coast_that_goes_behind_the_earth_stops_there_and_starts_again(self) -> None:
        there = [-11200, 2200, -11000, 2200]
        behind = [6800, -2200, 7000, -2200]
        assert [len(line) for line in self.GLOBE._coast([*there, *behind, *there])] == [4, 4]
        assert list(self.GLOBE._coast(behind)) == []
        # One point on this side is no line.
        assert list(self.GLOBE._coast([*there[:2], *behind])) == []

    def test_a_long_coast_is_cut_where_the_next_piece_begins(self) -> None:
        points = [value for at in range(1500) for value in (-11200 + at, 2200)]
        first, second = self.GLOBE._coast(points)
        assert len(first) == 2 * MAX_LINE_POINTS
        assert first[-2:] == second[:2]
        assert len(first) + len(second) == 2 * 1501

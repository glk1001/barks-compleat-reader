"""How the atlas's chart of the sky is drawn, as numbers for Kivy. Kivy-free.

A night sky with stars, dashed orbits and a belt of asteroids, and the planets over them,
each a flat colour in an ink outline with a side in ink shadow, as Barks shades a globe.
The colours are the stories' own where a story shows the place: Gus's Pluto is orange and
the planet behind it green with white stripes, the golden moon is yellow, and Valhalla is
dark, a blob that takes in light, with hills of grey green.

The stars, the asteroids and the craters are scattered by chance, but by the same chance
every time: a chart drawn again at another size has them all in the same places.

Everything is handed over as shapes in the order they are drawn (`sky_shapes`): a `Fill`
is triangles of one colour and a `Stroke` a line. What the chart holds and where is
``core.atlas_sky``.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from itertools import batched, pairwise
from typing import TYPE_CHECKING

from .atlas_map import MAX_LINE_POINTS, TriangleMesh, corner_moon, dashes_along
from .atlas_sky import (
    ASTEROIDS,
    DREAM_PLANET,
    EARTH,
    GOLDEN_MOON,
    JUPITER,
    MARS,
    MOON,
    PLUTO,
    VALHALLA,
    Body,
    chart_measure,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from .atlas_outlines import OutlineSet
    from .atlas_projection import MapView

type Colour = tuple[float, float, float, float]
type _Point = tuple[float, float]


def _colour(red: int, green: int, blue: int, opacity: float = 1.0) -> Colour:
    return (red / 255, green / 255, blue / 255, opacity)


# The sky lets a little of what is behind the chart through, as the maps' sea does.
SKY = _colour(0x17, 0x22, 0x50, 0.8)
_STAR = _colour(0xFF, 0xFF, 0xFF)
_ORBIT = _colour(0xC9, 0xD6, 0xF2)
_ASTEROID = _colour(0xE3, 0xC0, 0x6B)
_INK = _colour(0x14, 0x14, 0x14)
_SHADOW = _colour(0x14, 0x14, 0x14, 0.6)
_SEA = _colour(0x8C, 0xCF, 0xE6)
_LAND = _colour(0xF7, 0xD7, 0x74)
_MOON = _colour(0xDD, 0xDD, 0xD6)
_MOONS_CRATERS = _colour(0xC2, 0xC2, 0xBC)
_GOLD = _colour(0xF9, 0xDC, 0x32)
_GOLDS_CRATERS = _colour(0xEE, 0xC4, 0x1E)
_GOLDS_GLOW = _colour(0xFF, 0xF0, 0x9A)
_VALHALLA = _colour(0x5C, 0x7A, 0x6A)
_VALHALLA_HILLS = _colour(0x8E, 0xA8, 0x8C)
_VALHALLA_GLOW = _colour(0x9A, 0x93, 0xC4)
_MARS = _colour(0xD8, 0x5B, 0x3C)
_PLUTO = _colour(0xE8, 0x8B, 0x55)
_JUPITER = _colour(0xF2, 0xB4, 0x8C)
_JUPITER_BANDS = _colour(0xD9, 0x7B, 0x5A)
_JUPITER_MIDDLE = _colour(0xF7, 0xDD, 0xB8)
_JUPITER_SPOT = _colour(0xC9, 0x3A, 0x2A)
_DREAM = _colour(0x7F, 0xC8, 0x7A)
_DREAMS_STRIPES = _colour(0xF3, 0xF3, 0xE6)

# Sizes in pixels for a chart whose `ink` is one, which grow with it.
_OUTLINE = 0.8
_DETAIL = 0.4
_ORBIT_INK = 0.4
_ORBIT_DASH = 5.0
_ORBIT_GAP = 4.0
_STAR_SIZES = (0.5, 0.7, 0.7, 1.1)
_ASTEROID_SIZES = (0.8, 0.8, 1.2, 1.6, 2.6, 3.6)
_LEAST_OUTLINED_ASTEROID = 1.5
_GLOW = 1.6

_STARS = 230
_STARS_SIDES = 8
_ASTEROIDS = 420
# How far the asteroids stray from the middle of their belt, as a share of the width.
_BELT_SPREAD = 0.022

# What everything goes round is off the chart to the left, in shares of its size.
_SUN = (-0.55, 0.38)
# The part of an orbit that can cross the chart, either side of level, in radians.
_ORBIT_REACH = 1.3
_ORBIT_STEPS = 160

_ROUND = 72  # sides
_CRATER_SIDES = 20
# The lit side of a globe is a disc of its own size moved this far, across and up.
_LIT_FROM = (-0.32, 0.16)
_SHADOW_STEPS = 36

# The Earth is seen from over this spot, in degrees north and east: the Americas are on
# its right half, which is the half on the chart.
_EARTH_SEEN_FROM = (22.0, -112.0)


@dataclass(frozen=True, slots=True)
class Fill:
    """Triangles of one colour.

    Attributes:
        colour: The colour, with its opacity.
        mesh: The triangles.

    """

    colour: Colour
    mesh: TriangleMesh


@dataclass(frozen=True, slots=True)
class Stroke:
    """A line of one colour.

    Attributes:
        colour: The colour, with its opacity.
        points: Across then up of each point, in pixels.
        width: Half its thickness, as Kivy gives a line's width.
        closed: Whether its end is joined to its start.

    """

    colour: Colour
    points: list[float]
    width: float
    closed: bool = False


type Shape = Fill | Stroke


@dataclass(frozen=True, slots=True)
class Caption:
    """The name of a body that has no pin, to be written on the chart.

    Attributes:
        text: The name.
        x: Where the middle of it goes, across in pixels.
        top: Where the top of it goes, up from the chart's foot.

    """

    text: str
    x: float
    top: float


def sky_shapes(view: MapView, outlines: OutlineSet, ink: float) -> list[Shape]:
    """Return what is drawn on the chart of the sky, the furthest back first.

    Args:
        view: The chart at its size in pixels.
        outlines: The land and the coasts of the Earth.
        ink: How thick a line a pixel wide at the atlas's reference size is.

    """
    drawn = {
        EARTH: lambda globe: globe.earth(outlines),
        VALHALLA: lambda globe: globe.valhalla(),
        GOLDEN_MOON: lambda globe: globe.golden_moon(),
        MOON: lambda globe: globe.moon(),
        MARS: lambda globe: globe.plain(_MARS),
        JUPITER: lambda globe: globe.jupiter(),
        PLUTO: lambda globe: globe.plain(_PLUTO),
        DREAM_PLANET: lambda globe: globe.dream_planet(),
    }
    return [
        *_stars(view, ink),
        *_orbits(view, ink),
        *_belt(view, ink),
        *(shape for body, draw in drawn.items() for shape in draw(_globe_of(body, view, ink))),
    ]


def moon_shapes(view: MapView, ink: float) -> list[Shape]:
    """Return the small moon in the corner of the map of the world.

    Args:
        view: The map of the world at its size in pixels.
        ink: As for `sky_shapes`.

    """
    return _Globe(*corner_moon(view), ink).moon()


def captions(view: MapView, gap: float) -> list[Caption]:
    """Return the names of the bodies that are on the chart only to say where the rest are.

    Args:
        view: The chart at its size in pixels.
        gap: How far under a body its name starts, in pixels.

    """
    found = []
    for body in (EARTH, MARS, PLUTO):
        x, y = view.spot(body.across, body.up)
        radius = body.radius * chart_measure(view.width, view.height)
        # The Earth's middle is hard by the chart's edge: its name is moved in from it.
        aside = radius * 0.2 if body is EARTH else 0.0
        found.append(Caption(body.name, x + aside, y - radius - gap))
    return found


def _globe_of(body: Body, view: MapView, ink: float) -> _Globe:
    x, y = view.spot(body.across, body.up)
    return _Globe(x, y, body.radius * chart_measure(view.width, view.height), ink)


@dataclass(frozen=True, slots=True)
class _Globe:
    """A planet or a moon where it is drawn: its middle, its radius, and the ink's width."""

    x: float
    y: float
    radius: float
    ink: float

    def plain(self, colour: Colour) -> list[Shape]:
        return self._shaded([Fill(colour, _polygon(self._disc()))])

    def moon(self) -> list[Shape]:
        return self._shaded(
            [Fill(_MOON, _polygon(self._disc())), *self._craters(_MOONS_CRATERS, 14, seed=8)]
        )

    def golden_moon(self) -> list[Shape]:
        return self._shaded(
            [
                self._glow(_GOLDS_GLOW),
                Fill(_GOLD, _polygon(self._disc())),
                *self._craters(_GOLDS_CRATERS, 9, seed=3),
            ]
        )

    def valhalla(self) -> list[Shape]:
        return self._shaded(
            [
                self._glow(_VALHALLA_GLOW),
                Fill(_VALHALLA, _polygon(self._disc())),
                *self._craters(_VALHALLA_HILLS, 8, seed=12),
            ]
        )

    def dream_planet(self) -> list[Shape]:
        return self._shaded(
            [
                Fill(_DREAM, _polygon(self._disc())),
                *self._band(-0.6, -0.2, _DREAMS_STRIPES),
                *self._band(0.2, 0.6, _DREAMS_STRIPES),
            ]
        )

    def jupiter(self) -> list[Shape]:
        spot = [
            (self.x + self.radius * (0.25 + 0.25 * a), self.y + self.radius * (-0.3 + 0.12 * b))
            for a, b in _circle(_CRATER_SIDES)
        ]
        return self._shaded(
            [
                Fill(_JUPITER, _polygon(self._disc())),
                *self._band(0.5, 0.75, _JUPITER_BANDS),
                *self._band(0.0, 0.25, _JUPITER_MIDDLE),
                *self._band(-0.25, 0.0, _JUPITER_BANDS),
                *self._band(-0.75, -0.5, _JUPITER_BANDS),
                Fill(_JUPITER_SPOT, _polygon(spot)),
                self._outline(spot),
            ]
        )

    def earth(self, outlines: OutlineSet) -> list[Shape]:
        shapes: list[Shape] = [Fill(_SEA, _polygon(self._disc()))]
        for run in outlines.land:
            points = [_from_space(*at) for at in _degrees(run.points)]
            # A triangle over the edge of the globe is drawn as far as the edge.
            spots = [self._at(*_drawn_in(x, y, near)) for x, y, near in points]
            kept = [
                corners
                for corners in batched(run.triangles, 3, strict=True)
                if any(points[corner][2] > 0 for corner in corners)
            ]
            if kept:
                shapes.append(Fill(_LAND, _mesh(spots, kept)))
        shapes += (
            Stroke(_INK, stretch, _DETAIL * self.ink)
            for line in outlines.coasts
            for stretch in self._coast(line)
        )
        return self._shaded(shapes)

    def _coast(self, line: Sequence[int]) -> Iterator[list[float]]:
        """Yield the stretches of a coast on the side of the Earth that is seen."""
        stretch: list[float] = []
        for x, y, near in (_from_space(*at) for at in _degrees(line)):
            if near > 0:
                stretch += self._at(x, y)
            if near <= 0 or len(stretch) == 2 * MAX_LINE_POINTS:
                if len(stretch) > 2:  # noqa: PLR2004
                    yield stretch
                stretch = stretch[-2:] if near > 0 else []
        if len(stretch) > 2:  # noqa: PLR2004
            yield stretch

    def _at(self, x: float, y: float) -> _Point:
        """Return a spot given in the globe's own measure: its middle, and a radius of one."""
        return (self.x + self.radius * x, self.y + self.radius * y)

    def _disc(self, larger_by: float = 0.0) -> list[_Point]:
        grown = 1 + larger_by / self.radius
        return [self._at(a * grown, b * grown) for a, b in _circle(_ROUND)]

    def _glow(self, colour: Colour) -> Fill:
        return Fill(colour, _polygon(self._disc((_GLOW + _OUTLINE) * self.ink)))

    def _outline(self, spots: Sequence[_Point], width: float = _DETAIL) -> Stroke:
        return Stroke(
            _INK, [value for spot in spots for value in spot], width * self.ink, closed=True
        )

    def _band(self, foot: float, top: float, colour: Colour) -> list[Shape]:
        """Return a band from side to side, its foot and top in the globe's own measure."""
        turns = [
            math.asin(foot) + (math.asin(top) - math.asin(foot)) * step / _CRATER_SIDES
            for step in range(_CRATER_SIDES + 1)
        ]
        right = [self._at(math.cos(turn), math.sin(turn)) for turn in turns]
        left = [self._at(-math.cos(turn), math.sin(turn)) for turn in reversed(turns)]
        return [
            Fill(colour, _polygon([*right, *left])),
            *(
                Stroke(_INK, [*one, *other], _DETAIL * self.ink)
                for one, other in ((right[0], left[-1]), (right[-1], left[0]))
            ),
        ]

    def _craters(self, colour: Colour, count: int, *, seed: int) -> Iterator[Shape]:
        """Yield craters scattered over the globe, none of them over its edge."""
        chance = random.Random(seed)  # the same moon every time
        for _ in range(count):
            size = chance.uniform(0.05, 0.17)
            away = (0.94 - size) * math.sqrt(chance.random())
            turn = chance.uniform(0, 2 * math.pi)
            x, y = away * math.cos(turn), away * math.sin(turn)
            spots = [self._at(x + size * a, y + size * b) for a, b in _circle(_CRATER_SIDES)]
            yield Fill(colour, _polygon(spots))
            yield self._outline(spots)

    def _shaded(self, shapes: list[Shape]) -> list[Shape]:
        """Return a globe's shapes with its dark side over them, and its outline."""
        across, up = _LIT_FROM
        apart = math.hypot(across, up)
        away = math.atan2(-up, -across)
        # The dark side is the disc less the lit one: a strip between the two edges, from
        # one of the spots where they cross to the other.
        spots: list[_Point] = []
        for step in range(_SHADOW_STEPS + 1):
            along = 2 * step / _SHADOW_STEPS - 1
            outer = away + along * math.acos(-apart / 2)
            inner = away + along * math.acos(apart / 2)
            spots.append(self._at(math.cos(outer), math.sin(outer)))
            spots.append(self._at(across + math.cos(inner), up + math.sin(inner)))
        strip = [(at, at + 1, at + 2) for at in range(len(spots) - 2)]
        return [
            *shapes,
            Fill(_SHADOW, _mesh(spots, strip)),
            self._outline(self._disc(), _OUTLINE),
        ]


def _stars(view: MapView, ink: float) -> list[Shape]:
    chance = random.Random(5)  # the same sky every time
    stars = []
    for _ in range(_STARS):
        x, y = chance.random() * view.width, chance.random() * view.height
        size = chance.choice(_STAR_SIZES) * ink
        stars.append([(x + size * a, y + size * b) for a, b in _circle(_STARS_SIDES)])
    return [Fill(_STAR, _polygon(*stars))]


def _arc(view: MapView, through: _Point, reach: Callable[[int], float]) -> Iterator[_Point]:
    """Yield the spots of an orbit through a spot, one for each step's angle."""
    sun_x, sun_y = _SUN[0] * view.width, _SUN[1] * view.height
    radius = math.hypot(through[0] - sun_x, through[1] - sun_y)
    for step in range(_ORBIT_STEPS + 1):
        turn = reach(step)
        yield (sun_x + radius * math.cos(turn), sun_y + radius * math.sin(turn))


def _orbits(view: MapView, ink: float) -> list[Shape]:
    """Return the orbits of the planets as dashes, those on the chart alone."""
    shapes: list[Shape] = []
    for body in (MARS, JUPITER, PLUTO):
        spots = _arc(
            view,
            view.spot(body.across, body.up),
            lambda step: _ORBIT_REACH * (2 * step / _ORBIT_STEPS - 1),
        )
        line = [value for spot in spots for value in spot]
        shapes += (
            Stroke(_ORBIT, dash, _ORBIT_INK * ink)
            for dash in dashes_along(line, _ORBIT_DASH * ink, _ORBIT_GAP * ink)
            if 0 <= dash[1] <= view.height or 0 <= dash[-1] <= view.height
        )
    return shapes


def _belt(view: MapView, ink: float) -> list[Shape]:
    """Return the asteroids, scattered along an orbit of their own."""
    chance = random.Random(6)  # the same belt every time
    sun_x, sun_y = _SUN[0] * view.width, _SUN[1] * view.height
    x, y = view.spot(ASTEROIDS.across, ASTEROIDS.up)
    radius = math.hypot(x - sun_x, y - sun_y)
    rocks: list[list[_Point]] = []
    outlined: list[Shape] = []
    for _ in range(_ASTEROIDS):
        turn = chance.uniform(-_ORBIT_REACH, _ORBIT_REACH)
        away = radius + chance.gauss(0, _BELT_SPREAD) * view.width
        size = chance.choice(_ASTEROID_SIZES)
        sides = chance.randint(5, 7)
        middle = (sun_x + away * math.cos(turn), sun_y + away * math.sin(turn))
        rock = []
        for a, b in _circle(sides):
            reach = size * ink * chance.uniform(0.7, 1.2)
            rock.append((middle[0] + reach * a, middle[1] + reach * b))
        if not 0 <= middle[1] <= view.height:
            continue
        rocks.append(rock)
        if size > _LEAST_OUTLINED_ASTEROID:
            line = [value for spot in rock for value in spot]
            outlined.append(Stroke(_INK, line, _DETAIL * ink, closed=True))
    return [Fill(_ASTEROID, _polygon(*rocks)), *outlined]


def _circle(sides: int) -> list[_Point]:
    """Return the corners of a shape as good as round, about nothing, a radius of one."""
    turns = (2 * math.pi * side / sides for side in range(sides))
    return [(math.cos(turn), math.sin(turn)) for turn in turns]


def _polygon(*polygons: Sequence[_Point]) -> TriangleMesh:
    """Return shapes that bulge nowhere inwards as one mesh: a fan about a corner of each."""
    spots: list[_Point] = []
    triangles: list[tuple[int, int, int]] = []
    for polygon in polygons:
        first = len(spots)
        spots += polygon
        triangles += ((first, one, other) for one, other in pairwise(range(first + 1, len(spots))))
    return _mesh(spots, triangles)


def _mesh(spots: Sequence[_Point], triangles: Sequence[tuple[int, ...]]) -> TriangleMesh:
    vertices = [value for x, y in spots for value in (x, y, 0.0, 0.0)]
    return TriangleMesh(vertices, [corner for corners in triangles for corner in corners])


def _degrees(values: Sequence[int]) -> Iterator[_Point]:
    """Yield the outlines' positions, longitude then latitude, in degrees."""
    for longitude, latitude in batched(values, 2, strict=True):
        yield (longitude / 100, latitude / 100)


def _from_space(longitude: float, latitude: float) -> tuple[float, float, float]:
    """Return where a position is on the Earth seen from far off.

    Returns:
        Across and up from the middle of a globe with a radius of one; and how far
        towards whoever looks, which is less than nothing on the side turned away.

    """
    over, east = (math.radians(value) for value in _EARTH_SEEN_FROM)
    up = math.radians(latitude)
    turn = math.radians(longitude) - east
    return (
        math.cos(up) * math.sin(turn),
        math.cos(over) * math.sin(up) - math.sin(over) * math.cos(up) * math.cos(turn),
        math.sin(over) * math.sin(up) + math.cos(over) * math.cos(up) * math.cos(turn),
    )


def _drawn_in(x: float, y: float, near: float) -> _Point:
    """Return a spot of the Earth's side turned away as the nearest one on its edge."""
    if near >= 0:
        return (x, y)
    away = math.hypot(x, y) or 1.0
    return (x / away, y / away)

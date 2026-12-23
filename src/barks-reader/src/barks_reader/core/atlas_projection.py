"""Where a longitude and a latitude fall on the atlas's maps.

The atlas has two kinds of map. The world is drawn in the Equal Earth projection: the
whole globe in one picture with curved sides, every country at its true share of the
area. A region is a plain grid of longitude and latitude, narrowed to suit the
region's middle latitude so that the land there keeps its shape.

A `MapView` is one such map at a size in pixels: it turns a position into a spot
measured from the map's bottom left corner, and a spot, as a tap's, back into the
position that falls there. The positions it is given in bulk are the outlines' own
(`core/atlas_outlines.py`): whole hundredths of a degree.

A region may run across the antimeridian, as the South Seas do from New Guinea to the
Americas: its box then has an eastern edge beyond 180 degrees, and names a seam, a
longitude well outside the box. Everything west of the seam is drawn a turn of the
globe further east. Land that straddles the seam is torn in two, so the seam must lie
where no land in the box's latitudes crosses it.
"""

# cspell:ignore Savric

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .atlas_outlines import UNITS_PER_DEGREE

if TYPE_CHECKING:
    from collections.abc import Sequence

# Equal Earth (Savric, Patterson and Jenny, 2018): the polynomial's four terms.
_A1 = 1.340264
_A2 = -0.081106
_A3 = 0.000893
_A4 = 0.003796
_M = math.sqrt(3) / 2

_HALF_TURN = 180.0
_FULL_TURN = 360.0
_POLE = 90.0
_EDGE_STEP = 5
_UNIT = 1 / UNITS_PER_DEGREE
# Working a spot on the map of the world back to its latitude goes by steps, each
# nearer: it is there, to a millionth of a degree, in four or five. A tap is rare
# enough that every one takes them all.
_STEPS_BACK = 8


@dataclass(frozen=True, slots=True)
class MapBox:
    """The part of the globe a region's map shows.

    Attributes:
        west: The western edge, in degrees east.
        south: The southern edge, in degrees north.
        east: The eastern edge; beyond 180 when the box runs across the antimeridian.
        north: The northern edge.
        seam: For a box across the antimeridian, the longitude west of which
            everything is drawn a turn of the globe further east. None otherwise.

    """

    west: float
    south: float
    east: float
    north: float
    seam: float | None = None

    def __post_init__(self) -> None:
        """Refuse a box that has no area, or runs off the globe, or lacks its seam."""
        if not (self.west < self.east and self.south < self.north):
            msg = f"A map's box must have its west and south edges first: {self}"
            raise ValueError(msg)
        if self.east - self.west > _FULL_TURN or abs(self.south) > _POLE or abs(self.north) > _POLE:
            msg = f"A map's box runs off the globe: {self}"
            raise ValueError(msg)
        if (self.east > _HALF_TURN) != (self.seam is not None):
            msg = f"A map's box has a seam when it crosses the antimeridian, and only then: {self}"
            raise ValueError(msg)
        if self.seam is not None and not self.east - _FULL_TURN < self.seam < self.west:
            msg = f"A map's seam must be outside its box: {self}"
            raise ValueError(msg)

    def holds(self, longitude: float, latitude: float) -> bool:
        """Say whether a position is in the box, its edges included.

        Args:
            longitude: Degrees east, from 180 west to 180 east.
            latitude: Degrees north.

        """
        if self.seam is not None and longitude < self.seam:
            longitude += _FULL_TURN
        return self.west <= longitude <= self.east and self.south <= latitude <= self.north


class MapView(ABC):
    """A map at a size in pixels: where each position on it falls.

    Attributes:
        width: The map's width in pixels.
        height: Its height.

    """

    width: float
    height: float

    @abstractmethod
    def spot(self, longitude: float, latitude: float) -> tuple[float, float]:
        """Return where a position falls, from the map's bottom left corner.

        Args:
            longitude: Degrees east.
            latitude: Degrees north.

        """

    @abstractmethod
    def position(self, across: float, up: float) -> tuple[float, float] | None:
        """Return the position that falls at a spot on the map: the other way from `spot`.

        Args:
            across: The spot, from the map's left edge in pixels.
            up: The same, from its bottom edge.

        Returns:
            Degrees east, from 180 west to 180 east, and degrees north; None for a
            spot that is off the map.

        """

    @abstractmethod
    def spots(self, positions: Sequence[int]) -> list[float]:
        """Return where each of the outlines' positions falls.

        Args:
            positions: Longitude then latitude of each, in hundredths of a degree.

        Returns:
            Across then up for each, in the order given.

        """

    @abstractmethod
    def edge(self) -> list[float]:
        """Return the map's own outline, the sea's shape: across then up for each point."""


# The most a region's map is stretched one way to fill its space: a region is drawn up
# to a fifth wider, or taller, than true to its shape. An ordinary flat map of the world
# widens North America by more.
MOST_STRETCH = 1.2


def world_view(width: float, height: float) -> MapView:
    """Return the map of the world, as large as fits a space and keeps its shape.

    Args:
        width: The space's width in pixels.
        height: Its height.

    """
    return _WorldView(min(width / _WORLD_WIDTH, height / _WORLD_HEIGHT))


def region_shape(box: MapBox) -> float:
    """Return how many times as wide as tall a region's map is, drawn true to shape.

    Args:
        box: The part of the globe the map shows.

    """
    return (box.east - box.west) * _narrowing(box) / (box.north - box.south)


def region_view(box: MapBox, width: float, height: float) -> MapView:
    """Return the map of a region, as large as fits a space and all but keeps its shape.

    The way the map has room to spare it is stretched, by no more than `MOST_STRETCH`:
    a wide region is drawn a little taller in a tall space, a tall one a little wider
    in a wide space.

    Args:
        box: The part of the globe to show.
        width: The space's width in pixels.
        height: Its height.

    """
    across = width / ((box.east - box.west) * _narrowing(box))
    up = height / (box.north - box.south)
    most = min(across, up) * MOST_STRETCH
    return _RegionView(box, _narrowing(box) * min(across, most), min(up, most))


def chart_view(box: MapBox, width: float, height: float) -> MapView:
    """Return the chart of a box that is no part of the globe, over the whole of a space.

    Args:
        box: The chart's own measure, across and up.
        width: The chart's width in pixels.
        height: Its height.

    """
    return _RegionView(box, width / (box.east - box.west), height / (box.north - box.south))


def _narrowing(box: MapBox) -> float:
    """Return how much narrower than at the equator a degree of longitude is in a box."""
    return math.cos(math.radians((box.south + box.north) / 2))


def _equal_earth(longitude: float, latitude: float) -> tuple[float, float]:
    """Return a position on the Equal Earth map of a globe of radius one."""
    theta = math.asin(_M * math.sin(math.radians(latitude)))
    theta2 = theta * theta
    theta6 = theta2 * theta2 * theta2
    x = (
        math.radians(longitude)
        * math.cos(theta)
        / (_M * (_A1 + 3 * _A2 * theta2 + theta6 * (7 * _A3 + 9 * _A4 * theta2)))
    )
    y = theta * (_A1 + _A2 * theta2 + theta6 * (_A3 + _A4 * theta2))
    return x, y


def _from_equal_earth(x: float, y: float) -> tuple[float, float] | None:
    """Return the position at a spot on the Equal Earth map of a globe of radius one.

    None for a spot above or below the poles, or beyond the map's curved sides.
    """
    if abs(y) > _WORLD_HEIGHT / 2:
        return None
    # Newton's method on the polynomial that gives the height from theta.
    theta = y
    for _ in range(_STEPS_BACK):
        theta2 = theta * theta
        theta6 = theta2 * theta2 * theta2
        slope = _A1 + 3 * _A2 * theta2 + theta6 * (7 * _A3 + 9 * _A4 * theta2)
        theta -= (theta * (_A1 + _A2 * theta2 + theta6 * (_A3 + _A4 * theta2)) - y) / slope
    theta2 = theta * theta
    slope = _A1 + 3 * _A2 * theta2 + theta2**3 * (7 * _A3 + 9 * _A4 * theta2)
    longitude = math.degrees(_M * x * slope / math.cos(theta))
    if abs(longitude) > _HALF_TURN:
        return None
    # A spot on a pole's own line is a hair past one for the rounding.
    return longitude, math.degrees(math.asin(max(-1.0, min(1.0, math.sin(theta) / _M))))


_WORLD_WIDTH = 2 * _equal_earth(_HALF_TURN, 0)[0]
_WORLD_HEIGHT = 2 * _equal_earth(0, _POLE)[1]


class _WorldView(MapView):
    def __init__(self, scale: float) -> None:
        self._scale = scale
        self.width = _WORLD_WIDTH * scale
        self.height = _WORLD_HEIGHT * scale

    def spot(self, longitude: float, latitude: float) -> tuple[float, float]:
        x, y = _equal_earth(longitude, latitude)
        return self.width / 2 + x * self._scale, self.height / 2 + y * self._scale

    def position(self, across: float, up: float) -> tuple[float, float] | None:
        return _from_equal_earth(
            (across - self.width / 2) / self._scale, (up - self.height / 2) / self._scale
        )

    def spots(self, positions: Sequence[int]) -> list[float]:
        # One loop with the projection written out: a call for each of the world's
        # fourteen thousand points is most of what this would otherwise cost.
        found = [0.0] * len(positions)
        across, up, scale = self.width / 2, self.height / 2, self._scale
        to_radians = math.radians(_UNIT)
        sin, asin, cos = math.sin, math.asin, math.cos
        for at in range(0, len(positions), 2):
            theta = asin(_M * sin(positions[at + 1] * to_radians))
            theta2 = theta * theta
            theta6 = theta2 * theta2 * theta2
            x = (
                positions[at]
                * to_radians
                * cos(theta)
                / (_M * (_A1 + 3 * _A2 * theta2 + theta6 * (7 * _A3 + 9 * _A4 * theta2)))
            )
            found[at] = across + x * scale
            found[at + 1] = (
                up + theta * (_A1 + _A2 * theta2 + theta6 * (_A3 + _A4 * theta2)) * scale
            )
        return found

    def edge(self) -> list[float]:
        # Up the eastern side and down the western: the poles are straight lines, so
        # the two sides' ends join along them.
        latitudes = range(-int(_POLE), int(_POLE) + 1, _EDGE_STEP)
        east = [self.spot(_HALF_TURN, latitude) for latitude in latitudes]
        west = [self.spot(-_HALF_TURN, latitude) for latitude in reversed(latitudes)]
        return [value for point in (*east, *west) for value in point]


class _RegionView(MapView):
    def __init__(self, box: MapBox, across: float, up: float) -> None:
        """Make the map of a box at so many pixels a degree across, and so many up."""
        self._west = box.west
        self._south = box.south
        self._seam = box.seam
        self._across = across
        self._up = up
        self.width = (box.east - box.west) * self._across
        self.height = (box.north - box.south) * self._up

    def spot(self, longitude: float, latitude: float) -> tuple[float, float]:
        if self._seam is not None and longitude < self._seam:
            longitude += _FULL_TURN
        return (longitude - self._west) * self._across, (latitude - self._south) * self._up

    def position(self, across: float, up: float) -> tuple[float, float] | None:
        if not (0 <= across <= self.width and 0 <= up <= self.height):
            return None
        longitude = self._west + across / self._across
        if longitude > _HALF_TURN:
            longitude -= _FULL_TURN
        return longitude, self._south + up / self._up

    def spots(self, positions: Sequence[int]) -> list[float]:
        across, up = self._across * _UNIT, self._up * _UNIT
        left, bottom = -self._west * self._across, -self._south * self._up
        longitudes, latitudes = positions[0::2], positions[1::2]
        found = [0.0] * len(positions)
        if self._seam is None:
            found[0::2] = [left + longitude * across for longitude in longitudes]
        else:
            seam = self._seam * UNITS_PER_DEGREE
            turned = left + _FULL_TURN * self._across
            found[0::2] = [
                (turned if longitude < seam else left) + longitude * across
                for longitude in longitudes
            ]
        found[1::2] = [bottom + latitude * up for latitude in latitudes]
        return found

    def edge(self) -> list[float]:
        return [0.0, 0.0, self.width, 0.0, self.width, self.height, 0.0, self.height]

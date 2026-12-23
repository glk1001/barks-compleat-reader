"""What is on the atlas's chart of the sky, and where. Kivy-free.

The stories set off the Earth have no latitude and longitude. The atlas gives them a map
of their own, after the ones Barks drew: the wall chart in *Island in the Sky* (Earth,
Mars, the asteroids and Jupiter in a row) and Gus's diagram in *On the Dream Planet*
(his planet behind Pluto). Earth is at the left, and the rest go outwards from it in the
order the stories give them. It is not to scale.

A place on the chart is given in the chart's own measure, a hundred across and fifty up
from its bottom left corner (`CHART_BOX`), whatever shape it is drawn. The size of a body
is a share of the chart's (`chart_measure`), so that it is round on a chart of any shape.
How the bodies look is in ``core.atlas_sky_drawing``.
"""

from __future__ import annotations

from dataclasses import dataclass

from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles

from .atlas_projection import MapBox

CHART_BOX = MapBox(0, 0, 100, 50)

# The chart fills the space it is given, but is never squarer or longer than this: how
# many times as wide as tall.
SQUAREST_CHART = 1.25
LONGEST_CHART = 2.1

# The chart is as tall as its measure when it is this many times as wide, or wider.
_MEASURED_SHAPE = 1.45


@dataclass(frozen=True, slots=True)
class Body:
    """Something on the chart: a planet, a moon, or the belt of asteroids.

    Attributes:
        name: What it is called, on its label or under it.
        across: Where its middle is, in the chart's measure.
        up: The same, up from the chart's foot.
        radius: How large it is, as a share of `chart_measure`; nothing for the belt,
            which has no one body.
        tag: The place whose stories are set there; None when no story is.
        title: The one story of the place that is set there; None for all of them.

    """

    name: str
    across: float
    up: float
    radius: float
    tag: Tags | None = None
    title: Titles | None = None


EARTH = Body("Earth", 2.0, 19.5, 0.27)
# In the shadow of the Earth, where it has slipped to from behind the Moon.
VALHALLA = Body("Valhalla", 23.5, 41.0, 0.055, Tags.OUTER_SPACE, Titles.MYTHTIC_MYSTERY)
MOON = Body("The Moon", 28.0, 21.5, 0.092, Tags.MOON)
# It hides beyond the regular moon, and has been seen peeking round its edge.
GOLDEN_MOON = Body(
    "The Golden Moon", 32.6, 26.7, 0.058, Tags.OUTER_SPACE, Titles.TWENTY_FOUR_CARAT_MOON_THE
)
MARS = Body("Mars", 47.5, 17.0, 0.036)
ASTEROIDS = Body("The Asteroids", 58.5, 40.5, 0.0, Tags.OUTER_SPACE, Titles.ISLAND_IN_THE_SKY)
JUPITER = Body("Jupiter", 76.5, 17.0, 0.15, Tags.OUTER_SPACE, Titles.GYROS_IMAGINATION_INVENTION)
PLUTO = Body("Pluto", 87.5, 34.5, 0.036)
# Pluto is between it and the Earth, which is why nobody had seen it.
DREAM_PLANET = Body(
    "The Dream Planet", 94.2, 42.0, 0.052, Tags.OUTER_SPACE, Titles.ON_THE_DREAM_PLANET
)

# In the order they are drawn: the Moon goes over the golden moon behind it.
BODIES: tuple[Body, ...] = (
    EARTH,
    VALHALLA,
    GOLDEN_MOON,
    MOON,
    MARS,
    ASTEROIDS,
    JUPITER,
    PLUTO,
    DREAM_PLANET,
)


def chart_measure(width: float, height: float) -> float:
    """Return what the size of a body on the chart is a share of, in pixels.

    Args:
        width: The chart's width in pixels.
        height: Its height.

    """
    return min(width / _MEASURED_SHAPE, height)


def body_named(name: str) -> Body:
    """Return the body of a name.

    Args:
        name: The name; there must be a body of it.

    """
    return next(body for body in BODIES if body.name == name)

"""The atlas's pins and regions, and where an arrow key takes the focus. Kivy-free.

A pin is a place with the stories set there: the stories for which it is the most
specific place they are tagged with. A story that sits somewhere of its own within a
wide place (the island of one South Seas story among all the South Seas) has a pin to
itself, named as the story names the spot. The places, their spots and the stories'
own names for them are tag data (`barks_fantagraphics.barks_tags_data`).

The reader sees the world first, and then a region: one of six boxes of longitude and
latitude. A pin shows in every region whose box holds it, so no table says which
region a place belongs to. A few pins are in no box and are reached on the world map.

The seventh region is off the Earth: a chart of the sky, for the stories set on the
Moon and beyond it. What is on it, and where, is in ``core.atlas_sky``.

On a map the focus moves by sight: an arrow takes it to what lies that way. Nothing
else in the app moves the focus by geometry (`focus_cursors` steps through lists and
grids), so the rule is here: `arrow_moves`.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from barks_fantagraphics.barks_tags import BARKS_TAGGED_TITLES, Tags, get_story_places
from barks_fantagraphics.barks_tags_data import (
    BARKS_PLACE_CAPTIONS,
    BARKS_PLACE_PARENTS,
    BARKS_PLACE_POSITIONS,
    BARKS_PLACE_STORY_POSITIONS,
    BARKS_PLACES_OFF_THE_ATLAS,
    BARKS_PLACES_OFF_THE_EARTH,
)

from .atlas_projection import MapBox
from .atlas_sky import BODIES, CHART_BOX
from .keys import KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_UP

if TYPE_CHECKING:
    from collections.abc import Mapping

    from barks_fantagraphics.barks_titles import Titles

type Spot = tuple[float, float]


@dataclass(frozen=True, slots=True)
class PinStory:
    """A story on a pin.

    Attributes:
        title: The story.
        caption: The story's own name for the place ("Tralla La"), where it has one.

    """

    title: Titles
    caption: str | None


@dataclass(frozen=True, slots=True)
class Pin:
    """A spot on the atlas and the stories set there.

    Attributes:
        tag: The place.
        label: The place's name; for a story with a spot of its own, the story's name
            for that spot.
        latitude: Degrees north; off the Earth, how far up the chart of the sky, in
            the chart's own measure.
        longitude: Degrees east; off the Earth, how far across the chart.
        stories: The stories set there, earliest first.
        off_earth: Whether the place is off the Earth, on the chart of the sky.

    """

    tag: Tags
    label: str
    latitude: float
    longitude: float
    stories: tuple[PinStory, ...]
    off_earth: bool = False


@dataclass(frozen=True, slots=True)
class Region:
    """One of the views the world is divided into.

    Attributes:
        name: What the reader is shown.
        box: The part of the globe its map shows; off the Earth, the chart of the sky.
        latitude: Where the region is marked on the map of the world: degrees north.
            Nothing goes by it off the Earth: that is marked beside the globe.
        longitude: The same: degrees east.
        off_earth: Whether its map is the chart of the sky.

    """

    name: str
    box: MapBox
    latitude: float
    longitude: float
    off_earth: bool = False

    def holds(self, pin: Pin) -> bool:
        """Say whether a pin shows on the region's map."""
        return pin.off_earth == self.off_earth and self.box.holds(pin.longitude, pin.latitude)


def _region(name: str, box: MapBox, marked_at: tuple[float, float] | None = None) -> Region:
    """Return a region, marked at the middle of its box unless told where."""
    latitude, longitude = marked_at or ((box.south + box.north) / 2, (box.west + box.east) / 2)
    return Region(name, box, latitude, longitude)


OFF_EARTH = Region("Off Earth", CHART_BOX, 0.0, 0.0, off_earth=True)

# The boxes are the ones accepted in docs/plans/atlas-positions.md, but that North America
# ends at 6.5 north and not at 5: Emeraldville and British Guiana, both on South America's
# map, were cut in half by its foot. The last runs across
# the antimeridian, from Sumatra to the Americas: its seam is in the Atlantic, where no
# land between its latitudes is cut. The middle of that box is in the open Pacific, at the
# very edge of the map of the world, so it is marked on Australia instead.
REGIONS: tuple[Region, ...] = (
    _region("North America", MapBox(-170, 6.5, -50, 75)),
    _region("South America", MapBox(-92, -57, -32, 15)),
    _region("Europe", MapBox(-12, 34, 45, 68)),
    _region("Africa", MapBox(-20, -37, 55, 38)),
    _region("Asia", MapBox(25, -5, 150, 62)),
    _region(
        "Australasia and the South Seas",
        MapBox(108, -50, 262, 25, seam=-30),
        marked_at=(-25.0, 135.0),
    ),
    OFF_EARTH,
)


def build_pins() -> tuple[Pin, ...]:
    """Return every pin of the atlas: in the order of the table of places, then the sky's.

    A place left off the atlas has no pin, and neither has a place whose every story
    has a finer place or a spot of its own.
    """
    own_places = get_story_places()
    pins: list[Pin] = []
    for tag in BARKS_PLACE_PARENTS:
        if tag in BARKS_PLACES_OFF_THE_ATLAS or tag in BARKS_PLACES_OFF_THE_EARTH:
            continue
        set_here = [title for title in BARKS_TAGGED_TITLES.get(tag, ()) if tag in own_places[title]]
        at_the_place: list[PinStory] = []
        at_own_spots: dict[tuple[tuple[float, float], str], list[PinStory]] = {}
        for title in set_here:
            caption = BARKS_PLACE_CAPTIONS.get((tag, title))
            spot = BARKS_PLACE_STORY_POSITIONS.get((tag, title))
            if spot is None:
                at_the_place.append(PinStory(title, caption))
            else:
                # The tag validation holds a story with a spot to a caption to label it.
                label = BARKS_PLACE_CAPTIONS[tag, title]
                at_own_spots.setdefault((spot, label), []).append(PinStory(title, label))
        if at_the_place:
            pins.append(Pin(tag, tag.value, *BARKS_PLACE_POSITIONS[tag], tuple(at_the_place)))
        pins.extend(
            Pin(tag, label, *spot, tuple(stories))
            for (spot, label), stories in at_own_spots.items()
        )
    return (*pins, *_pins_off_earth())


def _pins_off_earth() -> tuple[Pin, ...]:
    """Return the pins of the chart of the sky: one on each body with a story."""
    pins: list[Pin] = []
    for body in BODIES:
        if body.tag is None:
            continue
        stories = tuple(
            PinStory(title, BARKS_PLACE_CAPTIONS.get((body.tag, title)))
            for title in BARKS_TAGGED_TITLES.get(body.tag, ())
            if body.title in (None, title)
        )
        if stories:
            pins.append(Pin(body.tag, body.name, body.up, body.across, stories, off_earth=True))
    return tuple(pins)


def pins_in(region: Region, pins: tuple[Pin, ...]) -> tuple[Pin, ...]:
    """Return the pins that show on a region's map."""
    return tuple(pin for pin in pins if region.holds(pin))


def pins_in_no_region(pins: tuple[Pin, ...]) -> tuple[Pin, ...]:
    """Return the pins that show on no region's map: the map of the world has them."""
    return tuple(pin for pin in pins if not any(region.holds(pin) for region in REGIONS))


ARROW_KEYS = (KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN)
# Across and up, for a step towards each arrow.
_TOWARDS: dict[int, tuple[int, int]] = {
    KEY_LEFT: (-1, 0),
    KEY_RIGHT: (1, 0),
    KEY_UP: (0, 1),
    KEY_DOWN: (0, -1),
}
# The arrow that undoes each arrow.
OPPOSITE_ARROW: dict[int, int] = {
    KEY_LEFT: KEY_RIGHT,
    KEY_RIGHT: KEY_LEFT,
    KEY_UP: KEY_DOWN,
    KEY_DOWN: KEY_UP,
}
# How far to the side of a pin another may be and still be level with it, as a share of
# the side of the square a region's map is fitted in. About a label and a half's height.
ROW_SHARE = 0.03
# How much a step to the side counts against one towards the arrow, for a thing that
# is not level.
_SIDEWAYS_COST = 2.0
# How many steps to the side, for each one towards the arrow, a thing may be and still
# lie that way.
_WIDEST = 2.0


def arrow_moves[T](spots: Mapping[T, Spot], level: float = 0.0) -> dict[T, dict[int, T]]:
    """Return where each arrow key takes the focus from each thing on a map.

    An arrow goes along its own row or column first: to the nearest thing ahead that is
    level, however far. With nothing level it goes to the nearest thing that lies that
    way, where a step to the side counts for two ahead and a thing more than twice as
    far to the side as ahead does not lie that way at all. With nothing that way the
    arrow does nothing (decided 2026-12-13, from pictures of all three rules tried).

    That rule can leave a thing that no arrow reaches. Then the whole map falls back to
    plain order, where Left and Right step through everything from side to side, and Up
    and Down from bottom to top: every thing can be reached from every other, which a
    remote with six keys needs before it needs the shortest way.

    Args:
        spots: Each thing and where it is on the map: across, then up.
        level: How far to the side of a thing another must be to be no longer level
            with it, in the spots' own measure. Nothing is level when this is nothing.

    Returns:
        For each thing, the thing each arrow key moves to. A key with nothing that way
        is left out.

    """
    by_sight = _moves_by_sight(spots, level)
    if _all_reach_all(by_sight):
        return by_sight
    return _moves_in_order(spots)


def _moves_by_sight[T](spots: Mapping[T, Spot], level: float) -> dict[T, dict[int, T]]:
    moves: dict[T, dict[int, T]] = {}
    for here, (x, y) in spots.items():
        moves[here] = {}
        for key, (towards_x, towards_y) in _TOWARDS.items():
            # A level thing before one that is not; then the least cost.
            best: tuple[bool, float] | None = None
            for there, (there_x, there_y) in spots.items():
                ahead = (there_x - x) * towards_x + (there_y - y) * towards_y
                if ahead <= 0:
                    continue
                aside = abs((there_x - x) * towards_y - (there_y - y) * towards_x)
                if aside < level:
                    found = (False, ahead)
                elif aside <= _WIDEST * ahead:
                    found = (True, ahead + _SIDEWAYS_COST * aside)
                else:
                    continue
                if best is None or found < best:
                    best = found
                    moves[here][key] = there
    return moves


def _all_reach_all[T](moves: dict[T, dict[int, T]]) -> bool:
    """Say whether the moves lead from every thing to every other.

    Never by the arrow opposite to the one just pressed: that one goes back to where
    the focus came from (`AtlasCursor`), whatever the moves say it does.
    """
    return all(len(_reached(start, moves)) == len(moves) for start in moves)


def _reached[T](start: T, moves: dict[T, dict[int, T]]) -> set[T]:
    """Return what the moves lead to from a thing the focus starts on."""
    # A thing, and the arrow that led to it: what can be reached from there depends on both.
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


def _moves_in_order[T](spots: Mapping[T, Spot]) -> dict[T, dict[int, T]]:
    moves: dict[T, dict[int, T]] = {here: {} for here in spots}
    given = {here: place for place, here in enumerate(spots)}
    across = sorted(spots, key=lambda here: (spots[here][0], spots[here][1], given[here]))
    up = sorted(spots, key=lambda here: (spots[here][1], spots[here][0], given[here]))
    for ordered, back_key, forward_key in ((across, KEY_LEFT, KEY_RIGHT), (up, KEY_DOWN, KEY_UP)):
        for before, after in pairwise(ordered):
            moves[before][forward_key] = after
            moves[after][back_key] = before
    return moves

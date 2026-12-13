"""The atlas's pins and regions, and where an arrow key takes the focus. Kivy-free.

A pin is a place with the stories set there: the stories for which it is the most
specific place they are tagged with. A story that sits somewhere of its own within a
wide place (the island of one South Seas story among all the South Seas) has a pin to
itself, named as the story names the spot. The places, their spots and the stories'
own names for them are tag data (`barks_fantagraphics.barks_tags_data`).

The reader sees the world first, and then a region: one of six boxes of longitude and
latitude. A pin shows in every region whose box holds it, so no table says which
region a place belongs to. A few pins are in no box and are reached on the world map.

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
)

from .atlas_projection import MapBox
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
        latitude: Degrees north.
        longitude: Degrees east.
        stories: The stories set there, earliest first.

    """

    tag: Tags
    label: str
    latitude: float
    longitude: float
    stories: tuple[PinStory, ...]


@dataclass(frozen=True, slots=True)
class Region:
    """One of the views the world is divided into.

    Attributes:
        name: What the reader is shown.
        box: The part of the globe its map shows.
        latitude: Where the region is marked on the map of the world: degrees north.
        longitude: The same: degrees east.

    """

    name: str
    box: MapBox
    latitude: float
    longitude: float

    def holds(self, pin: Pin) -> bool:
        """Say whether a pin shows on the region's map."""
        return self.box.holds(pin.longitude, pin.latitude)


def _region(name: str, box: MapBox, marked_at: tuple[float, float] | None = None) -> Region:
    """Return a region, marked at the middle of its box unless told where."""
    latitude, longitude = marked_at or ((box.south + box.north) / 2, (box.west + box.east) / 2)
    return Region(name, box, latitude, longitude)


# The boxes are the ones accepted in docs/plans/atlas-positions.md. The last runs across
# the antimeridian, from Sumatra to the Americas: its seam is in the Atlantic, where no
# land between its latitudes is cut. The middle of that box is in the open Pacific, at the
# very edge of the map of the world, so it is marked on Australia instead.
REGIONS: tuple[Region, ...] = (
    _region("North America", MapBox(-170, 5, -50, 75)),
    _region("South America", MapBox(-92, -57, -32, 15)),
    _region("Europe", MapBox(-12, 34, 45, 68)),
    _region("Africa", MapBox(-20, -37, 55, 38)),
    _region("Asia", MapBox(25, -5, 150, 62)),
    _region(
        "Australasia and the South Seas",
        MapBox(108, -50, 262, 25, seam=-30),
        marked_at=(-25.0, 135.0),
    ),
)


def build_pins() -> tuple[Pin, ...]:
    """Return every pin of the atlas, in the order of the table of places.

    A place left off the atlas has no pin, and neither has a place whose every story
    has a finer place or a spot of its own.
    """
    own_places = get_story_places()
    pins: list[Pin] = []
    for tag in BARKS_PLACE_PARENTS:
        if tag in BARKS_PLACES_OFF_THE_ATLAS:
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
# How much a step to the side counts against one towards the arrow, for a target that
# is more to the side than ahead.
_SIDEWAYS_COST = 2.0


def arrow_moves[T](spots: Mapping[T, Spot]) -> dict[T, dict[int, T]]:
    """Return where each arrow key takes the focus from each thing on a map.

    An arrow goes to the nearest thing ahead: within a right angle about the arrow if
    anything is, and otherwise to whatever lies that way at all, the less to the side
    the better. That rule can leave a thing that no arrow reaches. Then the whole map
    falls back to plain order, where Left and Right step through everything from side
    to side, and Up and Down from bottom to top: every thing can be reached from every
    other, which a remote with six keys needs before it needs the shortest way.

    Args:
        spots: Each thing and where it is on the map: across, then up.

    Returns:
        For each thing, the thing each arrow key moves to. A key with nothing that way
        is left out.

    """
    by_sight = _moves_by_sight(spots)
    if _all_reach_all(by_sight):
        return by_sight
    return _moves_in_order(spots)


def _moves_by_sight[T](spots: Mapping[T, Spot]) -> dict[T, dict[int, T]]:
    moves: dict[T, dict[int, T]] = {}
    for here, (x, y) in spots.items():
        moves[here] = {}
        for key, (towards_x, towards_y) in _TOWARDS.items():
            best: tuple[bool, float] | None = None
            for there, (there_x, there_y) in spots.items():
                ahead = (there_x - x) * towards_x + (there_y - y) * towards_y
                if ahead <= 0:
                    continue
                aside = abs((there_x - x) * towards_y - (there_y - y) * towards_x)
                found = (
                    (False, ahead * ahead + aside * aside)
                    if aside <= ahead
                    else (True, (ahead + _SIDEWAYS_COST * aside) ** 2)
                )
                if best is None or found < best:
                    best = found
                    moves[here][key] = there
    return moves


def _all_reach_all[T](moves: dict[T, dict[int, T]]) -> bool:
    """Say whether the moves lead from every thing to every other."""
    if not moves:
        return True
    back: dict[T, list[T]] = {here: [] for here in moves}
    for here, steps in moves.items():
        for there in steps.values():
            back[there].append(here)
    start = next(iter(moves))
    forward = {here: list(steps.values()) for here, steps in moves.items()}
    return all(len(_reached(start, links)) == len(moves) for links in (forward, back))


def _reached[T](start: T, links: dict[T, list[T]]) -> set[T]:
    seen = {start}
    waiting = [start]
    while waiting:
        for there in links[waiting.pop()]:
            if there not in seen:
                seen.add(there)
                waiting.append(there)
    return seen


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

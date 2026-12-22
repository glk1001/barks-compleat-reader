"""Where the reader is in the atlas, and what each key does from there. Kivy-free.

The reader is on one of the atlas's maps with the focus on one thing on it: on the map
of the world a region or one of the few pins in no region, on a region's map one of
its pins. From a pin the focus can go into the list of the pin's stories, and from
there a story can be opened.

| Where | Arrows | Return | Escape |
|---|---|---|---|
| The world | to the thing that way | into the region; on a pin, into its stories | to the bar |
| A region | to the pin that way | into the pin's stories | back to the world |
| A pin's stories | Up and Down the list | open the story | back to the pin |

A tap does what the keys would have had to: on a region's name it enters the region,
on a pin it puts the focus there, on a story it opens the story.

An arrow goes where `arrow_moves` says, with one exception: the arrow opposite to the
one just pressed goes back to where the focus came from, and pressed again, to where it
was before that. The way back is the way that was come (decided 2026-12-13: the moves
alone often lead back by another way, since what is nearest one way from a pin need not
have that pin nearest the other way).

The cursor only says what happened (`Outcome`); the screen draws it. It keeps the pin
each map was left on, so a map gone back to has the focus where it was.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import TYPE_CHECKING, NamedTuple

from barks_fantagraphics.barks_tags import Tags

from .atlas import (
    ARROW_KEYS,
    OPPOSITE_ARROW,
    REGIONS,
    ROW_SHARE,
    Pin,
    Region,
    arrow_moves,
    pins_in,
    pins_in_no_region,
)
from .atlas_map import ATLAS_MAPS, AtlasMap, map_view
from .keys import KEY_DOWN, KEY_ENTER, KEY_NUMPAD_ENTER, KEY_UP, is_escape_key

if TYPE_CHECKING:
    from .atlas import PinStory

# What the focus can be on: a region's name on the map of the world, or a pin.
type Focusable = Region | Pin

# Where an arrow goes depends on the shape of a map and not on its size, so the moves
# are worked out once, on a map fitted to a square of this side.
_MOVES_MAP_SIDE = 1000.0
# How many moves back the opposite arrows can retrace: more than anyone will.
_LONGEST_TRAIL = 100


class _Step(NamedTuple):
    """One move an arrow made, kept so that the opposite arrow can undo it."""

    atlas_map: AtlasMap
    came_from: Focusable
    key: int
    arrived_at: Focusable


class Outcome(Enum):
    """What a key or a tap did.

    `NOTHING`: nothing; the key has no use where the reader is.
    `FOCUS`: the focus moved to another thing on the same map.
    `INTO_REGION`: the reader went from the world into a region: another map.
    `OUT_OF_REGION`: back from a region to the world: another map.
    `INTO_STORIES`: the focus went from a pin into its list of stories.
    `OUT_OF_STORIES`: back from the list to its pin.
    `STORY`: the focus moved to another story of the list.
    `OPEN_STORY`: the reader chose the story that has the focus.
    `TO_THE_BAR`: Escape with nothing left to leave: the keys go to the bar.
    """

    NOTHING = auto()
    FOCUS = auto()
    INTO_REGION = auto()
    OUT_OF_REGION = auto()
    INTO_STORIES = auto()
    OUT_OF_STORIES = auto()
    STORY = auto()
    OPEN_STORY = auto()
    TO_THE_BAR = auto()


def things_on(atlas_map: AtlasMap, pins: tuple[Pin, ...]) -> tuple[Focusable, ...]:
    """Return what the focus can be on, on a map.

    Args:
        atlas_map: The map.
        pins: Every pin of the atlas.

    Returns:
        A region's pins; for the world, the regions and then the pins in no region.
        The world's other places are dots, too small to hold the focus.

    """
    if atlas_map.region is not None:
        return pins_in(atlas_map.region, pins)
    return (*REGIONS, *pins_in_no_region(pins))


class AtlasCursor:
    """The map the reader is on, what has the focus there, and what a key does.

    A new cursor is on the map of the world with the focus on its first region.

    Args:
        pins: Every pin of the atlas.

    """

    def __init__(self, pins: tuple[Pin, ...]) -> None:
        self._pins = pins
        self._map = ATLAS_MAPS[0]
        # What had the focus on each map when it was last shown.
        self._focus: dict[AtlasMap, Focusable] = {}
        self._story: int | None = None
        self._moves: dict[AtlasMap, dict[Focusable, dict[int, Focusable]]] = {}
        # The moves the arrows have made to where the focus is, the last one last.
        self._trail: list[_Step] = []

    @property
    def atlas_map(self) -> AtlasMap:
        """The map the reader is on."""
        return self._map

    @property
    def focus(self) -> Focusable | None:
        """What has the focus on the map; None only on a map with nothing on it."""
        return self._focus_on(self._map)

    @property
    def pin(self) -> Pin | None:
        """The pin that has the focus; None when a region has it."""
        focus = self.focus
        return focus if isinstance(focus, Pin) else None

    @property
    def story_index(self) -> int | None:
        """Which of the pin's stories has the focus; None while the pin itself has it."""
        return self._story

    @property
    def story(self) -> PinStory | None:
        """The story that has the focus; None while the pin itself has it."""
        pin = self.pin
        if pin is None or self._story is None:
            return None
        return pin.stories[self._story]

    def press(self, key: int) -> Outcome:
        """Do what a key does where the reader is.

        Args:
            key: The key's code.

        Returns:
            What it did.

        """
        if is_escape_key(key):
            return self.back()
        if key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            return self._go_in()
        if key in ARROW_KEYS:
            return self._step_stories(key) if self._story is not None else self._move(key)
        return Outcome.NOTHING

    def back(self) -> Outcome:
        """Leave what the reader is in: the list for its pin, a region for the world.

        Returns:
            `OUT_OF_STORIES` or `OUT_OF_REGION`; on the world, `TO_THE_BAR` and
            nothing changes.

        """
        if self._story is not None:
            self._story = None
            return Outcome.OUT_OF_STORIES
        region = self._map.region
        if region is None:
            return Outcome.TO_THE_BAR
        self._map = ATLAS_MAPS[0]
        # The world shows the region just left as the one to go into again.
        self._focus[self._map] = region
        return Outcome.OUT_OF_REGION

    def choose(self, thing: Focusable) -> Outcome:
        """Do what a tap on something on the map does.

        Args:
            thing: What was tapped.

        Returns:
            `INTO_REGION` for a region, which is entered; `FOCUS` for a pin, which
            takes the focus (from its own list of stories too); `NOTHING` for a thing
            that is not on this map.

        """
        if thing not in things_on(self._map, self._pins):
            return Outcome.NOTHING
        self._story = None
        self._focus[self._map] = thing
        return self._enter(thing) if isinstance(thing, Region) else Outcome.FOCUS

    def choose_story(self, index: int) -> Outcome:
        """Do what a tap on a story of the focused pin does: choose it.

        Args:
            index: Which of the pin's stories.

        Returns:
            `OPEN_STORY`, with the focus on that story; `NOTHING` when no pin has
            the focus or it has no such story.

        """
        pin = self.pin
        if pin is None or not 0 <= index < len(pin.stories):
            return Outcome.NOTHING
        self._story = index
        return Outcome.OPEN_STORY

    def _focus_on(self, atlas_map: AtlasMap) -> Focusable | None:
        """Return what has the focus on a map, choosing it the first time it is asked."""
        if atlas_map not in self._focus:
            if atlas_map.region is None:
                # The world starts on its first region.
                self._focus[atlas_map] = REGIONS[0]
            else:
                held = pins_in(atlas_map.region, self._pins)
                if not held:
                    return None
                # A region starts on the pin with the most stories: the first of
                # them, when several have as many. Never on Duckburg if there is
                # another: it is home, and its few tagged stories are not all of those
                # set there.
                self._focus[atlas_map] = max(
                    held, key=lambda pin: (pin.tag is not Tags.DUCKBURG, len(pin.stories))
                )
        return self._focus[atlas_map]

    def _go_in(self) -> Outcome:
        if self._story is not None:
            return Outcome.OPEN_STORY
        focus = self.focus
        if focus is None:
            return Outcome.NOTHING
        if isinstance(focus, Region):
            return self._enter(focus)
        self._story = 0
        return Outcome.INTO_STORIES

    def _enter(self, region: Region) -> Outcome:
        self._map = next(each for each in ATLAS_MAPS if each.region == region)
        return Outcome.INTO_REGION

    def _move(self, key: int) -> Outcome:
        focus = self.focus
        if focus is None:
            return Outcome.NOTHING
        if self._trail:
            last = self._trail[-1]
            if (last.atlas_map, last.arrived_at) != (self._map, focus):
                # The focus got here some other way, a tap or another map: no way back.
                self._trail.clear()
            elif key == OPPOSITE_ARROW[last.key]:
                self._trail.pop()
                self._focus[self._map] = last.came_from
                return Outcome.FOCUS
        there = self._moves_on(self._map)[focus].get(key)
        if there is None:
            return Outcome.NOTHING
        self._trail.append(_Step(self._map, focus, key, there))
        del self._trail[:-_LONGEST_TRAIL]
        self._focus[self._map] = there
        return Outcome.FOCUS

    def _step_stories(self, key: int) -> Outcome:
        """Move up or down the list, stopping at its ends; Left and Right do nothing."""
        pin = self.pin
        assert pin is not None  # A story has the focus only within a pin's list.
        assert self._story is not None
        step = {KEY_UP: -1, KEY_DOWN: 1}.get(key, 0)
        there = min(max(self._story + step, 0), len(pin.stories) - 1)
        if there == self._story:
            return Outcome.NOTHING
        self._story = there
        return Outcome.STORY

    def _moves_on(self, atlas_map: AtlasMap) -> dict[Focusable, dict[int, Focusable]]:
        if atlas_map not in self._moves:
            view = map_view(atlas_map, _MOVES_MAP_SIDE, _MOVES_MAP_SIDE)
            # A region's pins stand in rows and columns to the eye. The world's ten
            # things are too few and too far apart: a row there leaps from South
            # America to Australasia over Africa.
            level = 0.0 if atlas_map.region is None else ROW_SHARE * _MOVES_MAP_SIDE
            self._moves[atlas_map] = arrow_moves(
                {
                    thing: view.spot(thing.longitude, thing.latitude)
                    for thing in things_on(atlas_map, self._pins)
                },
                level,
            )
        return self._moves[atlas_map]

"""What the atlas's page shows under its map, for whatever has the focus. Kivy-free.

For a pin: the place's name and its stories, each with its year and, where the story
has a name of its own for the place ("Tralla La"), that name, and whether the reader
has read it. For a region on the map of the world: its name and the names of its
places, so the reader can see what is in it before going in. Each is counted, and
the count says how many of the stories are read once any is.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from barks_fantagraphics.barks_tags import BARKS_TAGGED_PAGES
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .atlas import Pin, Region, pins_in
from .atlas_read import NOTHING_READ, story_read_state
from .read_state import ReadState
from .reader_formatter import get_display_title_str

if TYPE_CHECKING:
    from collections.abc import Iterable

    from barks_fantagraphics.barks_titles import Titles

    from .atlas import PinStory
    from .read_state import ReadStates


@dataclass(frozen=True, slots=True)
class StoryLine:
    """One story of a pin, as its row shows it.

    Attributes:
        title: The story.
        text: Its title as the app shows a title.
        year: The year Barks sent it in, which is the order the list is in.
        caption: The story's own name for the place; None when it has none, or when
            the pin or the story is already named by it.
        pages: The pages of the story marked for the place, first to last; empty
            when none is.
        read: How far the reader has got with it.

    """

    title: Titles
    text: str
    year: int
    caption: str | None
    pages: tuple[str, ...]
    read: ReadState = ReadState.UNREAD


@dataclass(frozen=True, slots=True)
class PlaceShown:
    """What the page shows for the thing that has the focus.

    Attributes:
        name: The place's name, or the region's.
        counts: How much is there, in words: "3 stories", "33 places, 59 stories";
            and how much of it is read, once any is: "3 stories, 1 read".
        stories: A pin's stories, earliest first; empty for a region.
        places: The names of a region's places, in the order of the alphabet; empty
            for a pin.

    """

    name: str
    counts: str
    stories: tuple[StoryLine, ...]
    places: tuple[str, ...]


def place_shown(
    thing: Region | Pin, pins: tuple[Pin, ...], read_states: ReadStates = NOTHING_READ
) -> PlaceShown:
    """Return what the page shows for a pin or a region.

    Args:
        thing: What has the focus.
        pins: Every pin of the atlas.
        read_states: What the reading history says of every story; by default, that
            none is read.

    """
    if isinstance(thing, Pin):
        lines = tuple(_story_line(thing, story, read_states) for story in thing.stories)
        return PlaceShown(
            name=thing.label,
            counts=(_counted(len(lines), "story", "stories") + _read(line.read for line in lines)),
            stories=lines,
            places=(),
        )
    held = pins_in(thing, pins)
    # A story set in two of the region's places is one story.
    stories = {story.title for pin in held for story in pin.stories}
    return PlaceShown(
        name=thing.name,
        counts=(
            f"{_counted(len(held), 'place', 'places')}, "
            f"{_counted(len(stories), 'story', 'stories')}"
            + _read(story_read_state(title, read_states) for title in stories)
        ),
        stories=(),
        places=tuple(sorted({pin.label for pin in held}, key=str.casefold)),
    )


def _story_line(pin: Pin, story: PinStory, read_states: ReadStates) -> StoryLine:
    info = BARKS_TITLE_INFO[story.title]
    said_already = (pin.label.casefold(), info.get_title_str().casefold())
    caption = story.caption
    if caption is not None and caption.casefold() in said_already:
        caption = None
    return StoryLine(
        title=story.title,
        text=get_display_title_str(story.title),
        year=info.submitted_year,
        caption=caption,
        pages=tuple(BARKS_TAGGED_PAGES.get((pin.tag, story.title), ())),
        read=story_read_state(story.title, read_states),
    )


def _read(states: Iterable[ReadState]) -> str:
    """Return how many of some stories are finished, as the end of a count; nothing for none."""
    finished = sum(state is ReadState.FINISHED for state in states)
    return f", {finished} read" if finished else ""


def _counted(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"

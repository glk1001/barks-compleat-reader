"""What the atlas's page shows under its map, for whatever has the focus. Kivy-free.

For a pin: the place's name and its stories, each with its year and, where the story
has a name of its own for the place ("Tralla La"), that name. For a region on the map
of the world: its name and the names of its places, so the reader can see what is in
it before going in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from barks_fantagraphics.barks_tags import BARKS_TAGGED_PAGES
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .atlas import Pin, Region, pins_in
from .reader_formatter import get_display_title_str

if TYPE_CHECKING:
    from barks_fantagraphics.barks_titles import Titles

    from .atlas import PinStory


@dataclass(frozen=True, slots=True)
class StoryLine:
    """One story of a pin, as its row shows it.

    Attributes:
        title: The story.
        text: Its title as the app shows a title.
        year: The year Barks sent it in, which is the order the list is in.
        caption: The story's own name for the place; None when it has none, or when
            the pin is already named by it.
        pages: The pages of the story marked for the place, first to last; empty
            when none is.

    """

    title: Titles
    text: str
    year: int
    caption: str | None
    pages: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PlaceShown:
    """What the page shows for the thing that has the focus.

    Attributes:
        name: The place's name, or the region's.
        counts: How much is there, in words: "3 stories", "33 places, 59 stories".
        stories: A pin's stories, earliest first; empty for a region.
        places: The names of a region's places, in the order of the alphabet; empty
            for a pin.

    """

    name: str
    counts: str
    stories: tuple[StoryLine, ...]
    places: tuple[str, ...]


def place_shown(thing: Region | Pin, pins: tuple[Pin, ...]) -> PlaceShown:
    """Return what the page shows for a pin or a region.

    Args:
        thing: What has the focus.
        pins: Every pin of the atlas.

    """
    if isinstance(thing, Pin):
        return PlaceShown(
            name=thing.label,
            counts=_counted(len(thing.stories), "story", "stories"),
            stories=tuple(_story_line(thing, story) for story in thing.stories),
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
        ),
        stories=(),
        places=tuple(sorted({pin.label for pin in held}, key=str.casefold)),
    )


def _story_line(pin: Pin, story: PinStory) -> StoryLine:
    return StoryLine(
        title=story.title,
        text=get_display_title_str(story.title),
        year=BARKS_TITLE_INFO[story.title].submitted_year,
        caption=None if story.caption == pin.label else story.caption,
        pages=tuple(BARKS_TAGGED_PAGES.get((pin.tag, story.title), ())),
    )


def _counted(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"

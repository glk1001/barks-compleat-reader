"""The wallpaper behind the atlas's place panel: a picture from one of its stories. Kivy-free.

Behind a pin's stories, a picture from one of those stories. Behind a region's places,
on the map of the world, one from any story set anywhere in the region. Chosen as the
tree's wallpaper is for a tag in Categories: by the app's one image selector, which
remembers what it has shown lately, from the kinds of picture the tree's wallpaper
uses.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_fantagraphics.fanta_comics_info import get_fanta_info

from .atlas import Pin, Region, pins_in
from .view_pipeline import TOP_VIEW_IMAGE_TYPES

if TYPE_CHECKING:
    from barks_fantagraphics.barks_titles import Titles

    from .image_selector import ImageInfo, ImageSelector


def wallpaper_titles(thing: Region | Pin, pins: tuple[Pin, ...]) -> tuple[Titles, ...]:
    """Return the stories a place's wallpaper may come from.

    Args:
        thing: The pin or the region that has the focus.
        pins: Every pin of the atlas.

    Returns:
        A pin's stories; for a region, the stories of all its places, each once, in
        the order the places hold them.

    """
    held = (thing,) if isinstance(thing, Pin) else pins_in(thing, pins)
    return tuple(dict.fromkeys(story.title for pin in held for story in pin.stories))


def pick_wallpaper(
    thing: Region | Pin, pins: tuple[Pin, ...], image_selector: ImageSelector
) -> ImageInfo:
    """Pick the picture to hang behind a place.

    Args:
        thing: The pin or the region that has the focus.
        pins: Every pin of the atlas.
        image_selector: The app's image selector, shared so that what it has shown
            lately is remembered across the app.

    Returns:
        A picture from one of the place's stories; the selector's stand-in when it
        finds none.

    """
    stories = [get_fanta_info(title) for title in wallpaper_titles(thing, pins)]
    return image_selector.get_random_image(
        [story for story in stories if story is not None],
        file_types=TOP_VIEW_IMAGE_TYPES,
        use_only_edited_if_possible=True,
    )

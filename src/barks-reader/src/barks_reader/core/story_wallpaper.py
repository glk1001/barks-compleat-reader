"""A wallpaper from some stories, as the atlas and the Ledger hang behind a page. Kivy-free.

Chosen as the tree's wallpaper is for a tag in Categories: by the app's one image selector,
which remembers what it has shown lately, from the kinds of picture the tree's wallpaper uses.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_fantagraphics.fanta_comics_info import get_fanta_info

from .view_pipeline import TOP_VIEW_IMAGE_TYPES

if TYPE_CHECKING:
    from collections.abc import Iterable

    from barks_fantagraphics.barks_titles import Titles

    from .image_selector import ImageInfo, ImageSelector


def pick_from_stories(titles: Iterable[Titles], image_selector: ImageSelector) -> ImageInfo:
    """Pick a picture from one of some stories.

    Args:
        titles: The stories. One that is in no volume has no picture, and is passed over.
        image_selector: The app's image selector, shared so that what it has shown
            lately is remembered across the app.

    Returns:
        A picture from one of the stories; the selector's stand-in when it finds none.

    """
    stories = [get_fanta_info(title) for title in titles]
    return image_selector.get_random_image(
        [story for story in stories if story is not None],
        file_types=TOP_VIEW_IMAGE_TYPES,
        use_only_edited_if_possible=True,
    )

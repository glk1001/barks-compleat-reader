"""The wall of characters: its tiles, and the file in Reader Files they come in. Kivy-free.

A tile is one character Barks drew, with a picture of them cut from a panel. The wall is one
zip, as ``wall_file.py`` has it. ``scripts/generate_character_tiles.py`` makes it, and
nothing here changes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_tags import BARKS_ROLE_NAMES, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .index_headings import index_sort_key, tag_heading
from .reader_consts_and_types import CHARACTERS_NODE_TEXT
from .reader_formatter import get_display_title_str
from .wall import Wall, WallCaption, WallOrder
from .wall_file import WallFileError, read_table

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles


# How often Uncle Scrooge is met: he has no tag to count his stories by, and is not, as Donald
# and the nephews are, in nearly all of them.
_SCROOGE: Final = "Uncle Scrooge"
_SCROOGE_IS_IN: Final = "in all his own stories, and many of Donald's"
_IN_NEARLY_ALL: Final = "in nearly every story"


@dataclass(frozen=True, slots=True)
class CharacterTile:
    """One character's place on the wall.

    Attributes:
        name: The character's tag, or for Donald, Scrooge and the nephews, who have none,
            the name the wall gives them.
        stories: How many stories are tagged with the character: 0 for one with no tag.
        title: The story the picture is from.
        page: The page of the story it is on, to offer when the story is opened; None for
            a one-pager.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        image: The picture's name in the wall's file.
        aspect: The picture's width over its height.

    """

    name: str
    stories: int
    title: Titles
    page: str | None
    volume: int
    fanta_page: str
    panel: int
    image: str
    aspect: float


def character_caption(tile: CharacterTile) -> WallCaption:
    """Return what is said of a tile: the character, how many stories they are in, and this one.

    Of a character in one story there is only the story to say. A tag that names the story
    too, to tell two of a name apart, as "Butch (Pool Sharks)", is cut to the name where that
    is the story beside it.
    """
    name = tile.name.removesuffix(f" ({ENUM_TO_STR_TITLE[tile.title]})")
    if tile.stories == 0:
        count = _SCROOGE_IS_IN if tile.name == _SCROOGE else _IN_NEARLY_ALL
    else:
        count = f"in {tile.stories} stories" if tile.stories > 1 else ""
        role = BARKS_ROLE_NAMES.get((Tags(tile.name), tile.title))
        name = f"{name}, as {role}" if role else name
    year = BARKS_TITLE_INFO[tile.title].submitted_year
    return WallCaption(name=name, count=count, story=f"{get_display_title_str(tile.title)}, {year}")


def read_characters(file: Path) -> tuple[CharacterTile, ...]:
    """Read the tiles from the wall's file.

    Args:
        file: The file, as ``SystemFilePaths.get_characters_file`` gives it.

    Returns:
        The tiles, in the order the wall opens in.

    Raises:
        WallFileError: The file cannot be read, or has no table that can, or names a tag
            there is not: it was made for another version of the app.

    """
    tiles = read_table(file, CharacterTile)
    tags = {tag.value for tag in Tags}
    if unknown := [tile.name for tile in tiles if tile.stories and tile.name not in tags]:
        msg = f'"{file}" has characters with no tag: {", ".join(unknown)}.'
        raise WallFileError(msg)
    return tiles


def _tag_with_a_list(tile: CharacterTile) -> Tags | None:
    """Return the character's tag if there is a list to go to: more than the picture's story."""
    return Tags(tile.name) if tile.stories > 1 else None


def _filing(tile: CharacterTile) -> str:
    """Where the Main Index has the character: most by surname, so Mr. Growl is under G."""
    heading = tag_heading(Tags(tile.name)) if tile.stories else tile.name
    return index_sort_key(heading)


MOST_STORIES: WallOrder[CharacterTile] = WallOrder("Most stories")
A_TO_Z = WallOrder("A to Z", key=_filing)

# Faces want larger tiles than words do: at this height of row a comic page has some 20.
CHARACTERS_WALL: Wall[CharacterTile] = Wall(
    title=CHARACTERS_NODE_TEXT,
    rows_across=3.6,
    orders=(MOST_STORIES, A_TO_Z),
    read=read_characters,
    caption=character_caption,
    tag_of=_tag_with_a_list,
)

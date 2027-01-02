"""Cutting whole panels for a wall's tiles, or the rectangles round them.

The walls of splashes, of silhouettes and of irregular panels have such tiles. Which panels those
are is each wall's own to say. The other walls' tiles are parts of panels, and ``wall_cutting.py``
cuts those.
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_fantagraphics.comics_consts import PageType
from barks_reader.core.wall_panels import cut_from_page
from comic_utils.comic_consts import PNG_FILE_EXT
from PIL import Image
from wall_cutting import CutTile, sharp_page_image_file, tile_from

if TYPE_CHECKING:
    from collections.abc import Sequence

    from barks_fantagraphics.comics_database import ComicsDatabase
    from barks_reader.core.comic_book_page_info import ComicLayoutBuilder

# What a panel gave up to its neighbors is filled with: the ground the wall is on
# (`wall_screen.kv`).
_WALL_GROUND: Final = "#141414"
# An upscaled page is some 300 MB when decoded, and there may be two of it for a moment.
_MOST_WORKERS: Final = 4


class PickedPanel(NamedTuple):
    """A panel picked for a wall, and where it is.

    Attributes:
        title: The story it is in.
        page: The page of the story, as the reader numbers it; "1" for a one-pager.
        volume: The Fantagraphics volume it is in.
        fanta_page: The page of the volume, as its files are named: "042".
        panel: The panel of that page, from 1.
        segments_file: The page's panel-segments file.

    """

    title: Titles
    page: str
    volume: int
    fanta_page: str
    panel: int
    segments_file: Path


def order_drawn(title: Titles) -> tuple[int, int]:
    """Return a story's place by its year, a year's stories in the order Barks drew them."""
    return BARKS_TITLE_INFO[title].submitted_year, title


def volume_pages(
    comics_database: ComicsDatabase, builder: ComicLayoutBuilder, title: Titles
) -> tuple[int, dict[str, str]]:
    """Return a story's volume, and the page of it each page of the story is.

    Args:
        comics_database: Where the stories' pages are.
        builder: Lays the stories' pages out as the reader does.
        title: The story.

    """
    comic = comics_database.get_comic_book(ENUM_TO_STR_TITLE[title])
    pages = {
        page.display_page_num: Path(page.srce_page.page_filename).stem
        for page in builder.build(comic).page_map.values()
        if page.page_type == PageType.BODY
    }
    return comic.get_fanta_volume(), pages


def _page_image_of(comics_database: ComicsDatabase, picked: PickedPanel) -> Path:
    """Return the sharpest finished page there is. A story restored by hand has only its fixes."""
    file = sharp_page_image_file(comics_database, picked.volume, picked.fanta_page)
    if file.is_file():
        return file
    fixes = comics_database.get_fantagraphics_fixes_volume_image_dir(picked.volume)
    by_hand = fixes / (picked.fanta_page + PNG_FILE_EXT)
    return by_hand if by_hand.is_file() else file


def cut_whole_panel(page_image: Path, picked: PickedPanel, height: int) -> CutTile:
    """Cut a panel from its page, with the corners it gave up as dark as the wall.

    Args:
        page_image: The restored page, of any size.
        picked: The panel.
        height: The most pixels the tile is to have down it.

    """
    # An upscaled page has more pixels than Pillow takes for a safe picture's.
    Image.MAX_IMAGE_PIXELS = None
    segments = json.loads(picked.segments_file.read_text(encoding="utf-8"))
    with Image.open(page_image) as page:
        panel = cut_from_page(page.convert("RGB"), segments, picked.panel, for_a_tile=True)
    return tile_from(panel, height, _WALL_GROUND)


def cut_whole_panels(
    comics_database: ComicsDatabase, picks: Sequence[PickedPanel], height: int
) -> list[CutTile]:
    """Return the tile of every panel, in their order, none higher than `height` pixels."""
    pages = [_page_image_of(comics_database, picked) for picked in picks]
    with ProcessPoolExecutor(max_workers=_MOST_WORKERS) as pool:
        return list(pool.map(cut_whole_panel, pages, picks, [height] * len(picks)))


def cut_part_of_page(
    page_image: Path, part: tuple[float, float, float, float], height: int
) -> CutTile:
    """Cut a rectangle out of a page, whatever it has there.

    Args:
        page_image: The restored page, of any size.
        part: The rectangle's left, top, right and foot, as parts of the page.
        height: The most pixels the tile is to have down it.

    """
    Image.MAX_IMAGE_PIXELS = None  # as above
    left, top, right, foot = part
    with Image.open(page_image) as page:
        box = (
            round(left * page.width),
            round(top * page.height),
            round(right * page.width),
            round(foot * page.height),
        )
        return tile_from(page.crop(box), height)


def cut_parts_of_pages(
    comics_database: ComicsDatabase,
    picks: Sequence[PickedPanel],
    parts: Sequence[tuple[float, float, float, float]],
    height: int,
) -> list[CutTile]:
    """Return the rectangle round every panel as a tile, in their order.

    Args:
        comics_database: Where the volumes' directories are.
        picks: The panels.
        parts: The rectangle of each, as ``cut_part_of_page``.
        height: The most pixels a tile is to have down it.

    """
    pages = [_page_image_of(comics_database, picked) for picked in picks]
    with ProcessPoolExecutor(max_workers=_MOST_WORKERS) as pool:
        return list(pool.map(cut_part_of_page, pages, parts, [height] * len(picks)))

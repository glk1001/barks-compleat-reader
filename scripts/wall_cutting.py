"""Cutting the tiles of the walls of characters and of signs from the restored pages.

Which panel a tile is from, and with what box, is each wall's own to say (``wall_crops.py``). A
tile is cut from the page at four times its size, where that has been made, which is what
makes a small figure or small lettering sharp. The review pages have the panels as well, from
the page at its own size, to choose from.
"""
# cspell:ignore chunksize getbands

from __future__ import annotations

import base64
import io
import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from typing import TYPE_CHECKING, Any, Final, NamedTuple

from barks_fantagraphics.comic_book_info import (
    ONE_PAGERS,
    get_one_pager_fanta_vol_and_page,
    get_one_pager_file,
)
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.comics_database import ComicsDatabase
    from sound_effect_tiles import Box, Place

# A tile's height in pixels: a row of the wall on a page as tall as a 4K screen. It is lower
# where there is less of the drawing than that.
TILE_HEIGHT: Final = 400
_TILE_QUALITY: Final = 88
_PANEL_HEIGHT: Final = 340
_PANEL_QUALITY: Final = 62

# The one-pagers by their page. The index has one under the story it is printed beside.
_ONE_PAGER_AT: Final = {
    (volume, f"{page:03}"): title
    for title in ONE_PAGERS
    for volume, page in [get_one_pager_fanta_vol_and_page(title)]
    if volume and page
}


class CutTile(NamedTuple):
    """A tile as the app has it: a JPEG, and its width over its height."""

    image: bytes
    aspect: float


def one_pager_at(volume: int, page: str) -> Titles | None:
    """Return the one-pager a page of a volume is, or None if it is a story's."""
    return _ONE_PAGER_AT.get((volume, page))


def page_file(volume: int, page: str, get_dir: Callable[[int], Path], suffix: str) -> Path:
    """Return a page's file in one of the volumes' trees: a one-pager's may be elsewhere.

    Args:
        volume: The page's volume.
        page: The page, as its files are named: "042".
        get_dir: Returns a volume's directory in the tree.
        suffix: What follows the page in the file's name.

    """
    one_pager = one_pager_at(volume, page)
    if one_pager is not None:
        return get_one_pager_file(one_pager, get_dir, suffix)
    return get_dir(volume) / f"{page}{suffix}"


def page_image_file(comics_database: ComicsDatabase, volume: int, page: str) -> Path:
    """Return where a volume's restored page is, whether or not it is there."""
    get_dir = comics_database.get_fantagraphics_restored_volume_image_dir
    return page_file(volume, page, get_dir, ".png")


def sharp_page_image_file(comics_database: ComicsDatabase, volume: int, page: str) -> Path:
    """Return where a volume's restored page is, four times the size if it has been made so."""
    get_dir = comics_database.get_fantagraphics_restored_upscayled_volume_image_dir
    file = page_file(volume, page, get_dir, ".png")
    return file if file.is_file() else page_image_file(comics_database, volume, page)


def tile_from(picture: Image.Image, height: int = TILE_HEIGHT, ground: str = "white") -> CutTile:
    """Return a picture as a tile, no bigger than it was.

    Args:
        picture: The picture.
        height: The most pixels the tile is to have down it.
        ground: The colour of what is transparent in the picture.

    """
    if "A" in picture.getbands() or "transparency" in picture.info:
        whole = picture.convert("RGBA")
        picture = Image.alpha_composite(Image.new("RGBA", whole.size, ground), whole)
    picture = picture.convert("RGB")
    if picture.height > height:
        width = max(round(height * picture.width / picture.height), 1)
        picture = picture.resize((width, height), Image.Resampling.LANCZOS)
    data = io.BytesIO()
    picture.save(data, "JPEG", quality=_TILE_QUALITY)
    return CutTile(data.getvalue(), round(picture.width / picture.height, 4))


def cut_from_page(
    page_image: Path, sharp_image: Path, boxes: Mapping[str, Box]
) -> dict[str, CutTile]:
    """Cut one page's tiles.

    Args:
        page_image: The restored page, whose pixels the boxes are in.
        sharp_image: The same page at another size, to cut from.
        boxes: The rectangle of each tile on it, by the tile's name.

    Returns:
        Each tile, by name.

    """
    # An upscaled page has more pixels than Pillow takes for a safe picture's.
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(page_image) as opened:
        width, height = opened.size
    with Image.open(sharp_image) as page:
        across, down = page.width / width, page.height / height
        return {
            name: tile_from(
                page.crop(
                    (
                        round(box.x0 * across),
                        round(box.y0 * down),
                        round(box.x1 * across),
                        round(box.y1 * down),
                    )
                )
            )
            for name, box in boxes.items()
        }


def cut_from_pages(
    comics_database: ComicsDatabase, on_page: Mapping[tuple[int, str], Mapping[str, Box]]
) -> dict[str, CutTile]:
    """Cut the tiles of a wall.

    Args:
        comics_database: Where the volumes' directories are.
        on_page: The rectangles to cut from each page, as ``cut_from_page``, by its volume and
            number.

    Returns:
        Each tile, by name.

    """
    cuts = {}
    page_images = [page_image_file(comics_database, *place) for place in on_page]
    sharp_images = [sharp_page_image_file(comics_database, *place) for place in on_page]
    # Half the processors: the decoding is most of the work, and a page is some 300 MB then.
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 2) // 2, 1)) as pool:
        for on_one in pool.map(cut_from_page, page_images, sharp_images, on_page.values()):
            cuts |= on_one
    return cuts


def encoded_panels(page_image: Path, panels: Mapping[Place, Box]) -> dict[Place, str]:
    """Return a page's panels as pictures that go inside an HTML page.

    Args:
        page_image: The restored page.
        panels: The panels to have, and the rectangle of each.

    Returns:
        Each, as a data URI.

    """
    with Image.open(page_image) as opened:
        page = opened.convert("RGB")
    encoded = {}
    for place, box in panels.items():
        size = (round(_PANEL_HEIGHT * box.width / box.height), _PANEL_HEIGHT)
        picture = page.crop(box).resize(size, Image.Resampling.LANCZOS)
        data = io.BytesIO()
        picture.save(data, "WEBP", quality=_PANEL_QUALITY)
        encoded[place] = _data_uri("webp", data.getvalue())
    return encoded


def encode_panels(comics_database: ComicsDatabase, panels: Mapping[Place, Box]) -> dict[Place, str]:
    """Return panels of any pages, as ``encoded_panels`` does those of one."""
    on_page: dict[Path, dict[Place, Box]] = defaultdict(dict)
    for place, box in panels.items():
        on_page[page_image_file(comics_database, *place[:2])][place] = box
    # Half the processors: the decoding is most of the work, and a page is some 20 MB.
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 2) // 2, 1)) as pool:
        pages = pool.map(encoded_panels, on_page.keys(), on_page.values(), chunksize=8)
        return {place: data for page in pages for place, data in page.items()}


def cut_in_page(cut: CutTile | None) -> dict[str, Any] | None:
    """Return a tile as a review page has it, inside the page; None if there is none."""
    if cut is None:
        return None
    return {"image": _data_uri("jpeg", cut.image), "aspect": cut.aspect}


def _data_uri(kind: str, data: bytes) -> str:
    return f"data:image/{kind};base64," + base64.b64encode(data).decode()

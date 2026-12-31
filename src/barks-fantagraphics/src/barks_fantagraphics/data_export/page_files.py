"""Find the files made for each page of the volumes, which are outside the repo."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

from barks_fantagraphics.comic_book import get_page_str
from barks_fantagraphics.comic_book_info import (
    ONE_PAGER_COLLECTION_VOLUME,
    get_located_one_pagers,
    get_one_pager_collection_slot,
    get_one_pager_fanta_vol_and_page,
)
from barks_fantagraphics.fanta_comics_info import FIRST_VOLUME_NUMBER, LAST_VOLUME_NUMBER

from .errors import ExportError
from .page_tables import PAGES

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

_IMAGE_DIGITS: Final = 3

type PageKey = tuple[int, str]


def _get_home_of_each_staged_page() -> dict[PageKey, PageKey]:
    """Return the one-pagers' pages in the "All One-Pagers" collection, and their own pages."""
    homes: dict[PageKey, PageKey] = {}
    for title in get_located_one_pagers():
        volume, page = get_one_pager_fanta_vol_and_page(title)
        slot = get_one_pager_collection_slot(title)
        assert volume is not None
        assert page is not None
        assert slot is not None
        homes[ONE_PAGER_COLLECTION_VOLUME, get_page_str(slot)] = (volume, get_page_str(page))
    return homes


def iter_page_files(
    what: str, get_volume_dir: Callable[[int], Path], suffix: str
) -> Iterator[tuple[int, str, Path]]:
    """Yield the file of each page that has one, in a tree with a folder for each volume.

    A one-pager can have a second copy among the pages of the "All One-Pagers" collection.
    It is used only when there is none under the one-pager's own page.

    Args:
        what: What the files are, for the errors: "speech".
        get_volume_dir: The folder of a volume.
        suffix: What follows the page number in a file's name.

    Yields:
        The volume, the scan's number and the file.

    Raises:
        ExportError: There are none at all, or one is for a page that no title has.

    """
    files: dict[PageKey, Path] = {}
    for volume in range(FIRST_VOLUME_NUMBER, LAST_VOLUME_NUMBER + 1):
        for file in get_volume_dir(volume).glob(f"{'[0-9]' * _IMAGE_DIGITS}{suffix}"):
            files[volume, file.name[:_IMAGE_DIGITS]] = file
    if not files:
        msg = f'There are no files of {what} in "{get_volume_dir(FIRST_VOLUME_NUMBER).parent}".'
        raise ExportError(msg)

    for staged, home in _get_home_of_each_staged_page().items():
        if staged in files:
            files.setdefault(home, files.pop(staged))

    pages = {(row["volume"], row["image"]) for row in PAGES.get_rows()}
    for (volume, image), file in files.items():
        if (volume, image) not in pages:
            msg = f'No title has page {image} of volume {volume}, but there is "{file}".'
            raise ExportError(msg)
        yield volume, image, file


def read_json(file: Path) -> dict[str, Any]:
    """Return what a page's JSON file holds.

    Raises:
        ExportError: It is not JSON.

    """
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except ValueError as error:
        msg = f'Cannot read "{file}": {error}.'
        raise ExportError(msg) from error

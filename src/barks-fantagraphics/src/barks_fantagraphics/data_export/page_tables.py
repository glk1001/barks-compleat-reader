"""The table of pages: which scan of which volume is which page of which title."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_covers import BARKS_COVERS, get_cover_location, get_cover_title
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM
from barks_fantagraphics.comic_book import get_page_str
from barks_fantagraphics.comic_book_info import (
    SYNTHETIC_TITLES,
    get_located_one_pagers,
    get_one_pager_fanta_vol_and_page,
    get_one_pager_issue_page,
)
from barks_fantagraphics.comics_consts import RESTORABLE_PAGE_TYPES
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.pages import get_page_num_str, get_srce_and_dest_pages_in_order
from barks_fantagraphics.printed_pages import get_printed_page

from .schema import Cell, Column, Reference, Release, Rights, Row, SqlType, Table
from .title_tables import TITLE_ABOUT, TITLE_REFERENCE
from .values import get_words

if TYPE_CHECKING:
    from collections.abc import Iterator

VOLUME: Final = Column("volume", "The Fantagraphics volume", SqlType.INTEGER)
IMAGE: Final = Column("image", "The scan's number in the volume: 040")
PAGE_REFERENCE: Final = Reference(("volume", "image"), "pages")


def _get_row(
    volume: int, image: str, title: str, page_type: str, *, story_page: Cell, issue_page: Cell
) -> Row:
    return {
        "volume": volume,
        "image": image,
        "title": title,
        "type": page_type,
        "story_page": story_page,
        "issue_page": issue_page,
        "printed_page": get_printed_page(volume, image),
    }


def _iter_one_pager_rows() -> Iterator[Row]:
    for title in get_located_one_pagers():
        volume, page = get_one_pager_fanta_vol_and_page(title)
        assert volume is not None
        assert page is not None
        yield _get_row(
            volume,
            get_page_str(page),
            ENUM_TO_STR_TITLE[title],
            "one-pager",
            story_page=None,
            issue_page=get_one_pager_issue_page(title),
        )


def _iter_cover_rows() -> Iterator[Row]:
    for cover in BARKS_COVERS:
        if location := get_cover_location(cover):
            volume, page = location
            title = ENUM_TO_STR_TITLE[get_cover_title(cover)]
            yield _get_row(
                volume, get_page_str(page), title, "cover", story_page=None, issue_page=None
            )


def _iter_story_rows() -> Iterator[Row]:
    """Yield the pages in each story's ini file that are of the book, one-pagers too."""
    comics_database = ComicsDatabase(for_building_comics=False)
    for title in comics_database.get_all_story_titles():
        if STR_TITLE_TO_ENUM[title] in SYNTHETIC_TITLES:
            continue
        comic = comics_database.get_comic_book(title)
        pages = get_srce_and_dest_pages_in_order(comic, get_full_paths=False)
        for scan, page in zip(pages.srce_pages, pages.dest_pages, strict=True):
            if scan.page_type in RESTORABLE_PAGE_TYPES:
                yield _get_row(
                    comics_database.get_fanta_volume_int(title),
                    Path(scan.page_filename).stem,
                    title,
                    get_words(scan.page_type),
                    story_page=get_page_num_str(page),
                    issue_page=None,
                )


@cache
def _get_page_rows() -> list[Row]:
    """Return the rows, made once: every table with a page in it asks for them."""
    rows = [*_iter_one_pager_rows(), *_iter_cover_rows()]
    # A story's comic can take in a one-pager from the same issue: that page is the one-pager's.
    taken = {(row["volume"], row["image"]) for row in rows}
    rows += [row for row in _iter_story_rows() if (row["volume"], row["image"]) not in taken]
    return rows


PAGES: Final = Table(
    name="pages",
    about="A page Barks drew, or an article's, as scanned from a Fantagraphics volume",
    columns=(
        VOLUME,
        IMAGE,
        Column("title", TITLE_ABOUT),
        Column("type", "body, front matter, back matter, one-pager or cover"),
        Column(
            "story_page",
            "The page of the story in the Reader; empty for a one-pager or a cover",
            is_optional=True,
        ),
        Column(
            "issue_page",
            "For a one-pager, the page of the issue it was first in, if known",
            SqlType.INTEGER,
            is_optional=True,
        ),
        Column(
            "printed_page",
            "The page printed in the volume, if it has one",
            is_optional=True,
            rights=Rights(
                source="printed_pages.py, which began with the printed pages of INDUCKS",
                credit="INDUCKS",
                rights="Facts from others' research",
                release=Release.PRIVATE,
                why="Began as INDUCKS data, whose license is to be read",
            ),
        ),
    ),
    key=("volume", "image"),
    rights=Rights(
        source="data/story-titles/*.ini, comic_book_info.py and barks_covers.py",
        credit="",
        rights="Our own work",
        release=Release.PUBLIC,
    ),
    get_rows=_get_page_rows,
    references=(TITLE_REFERENCE, Reference(("volume",), "volumes")),
)

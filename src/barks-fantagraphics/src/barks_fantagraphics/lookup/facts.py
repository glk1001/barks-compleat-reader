"""Look up titles and pages in the tables of the data export, made from the modules each time."""

from __future__ import annotations

import difflib
from functools import cache
from typing import TYPE_CHECKING, Any, Final

from comic_utils.comic_consts import JPG_FILE_EXT, PNG_FILE_EXT

from barks_fantagraphics.barks_tags import BARKS_TAG_ALIASES, BARKS_TAG_GROUPS_ALIASES
from barks_fantagraphics.barks_tags_data import SPLASH_KINDS
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from barks_fantagraphics.comic_book import get_page_str
from barks_fantagraphics.comic_book_info import (
    BARKS_TITLE_INFO,
    get_one_pager_file,
)
from barks_fantagraphics.data_export.page_tables import PAGES
from barks_fantagraphics.data_export.tag_tables import PAGE_TAGS, TITLE_TAGS
from barks_fantagraphics.data_export.text_tables import EXTRA_INFO
from barks_fantagraphics.data_export.title_tables import (
    COVERS,
    ISSUES,
    PAYMENTS,
    TITLES,
    VOLUME_TITLES,
    VOLUMES,
)
from barks_fantagraphics.title_search import BarksTitleSearch, when_submitted, words_only

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Sequence
    from pathlib import Path

    from barks_fantagraphics.comics_database import ComicsDatabase
    from barks_fantagraphics.data_export.schema import Cell, Row, Table

type Facts = dict[str, Any]

KINDS: Final = ("story", "one-pager", "cover", "article")

_MAX_SUGGESTIONS: Final = 3
_MAX_LISTED: Final = 20
_SPLASH_KIND_OF_TAG: Final = {
    tag.value: tag.value.removesuffix(" splashes") for tag in SPLASH_KINDS
}


class NotFoundError(Exception):
    """Nothing has what was asked for. The message says so, and what comes near to it."""


@cache
def _get_rows_by(table: Table, column: str) -> dict[Cell, list[Row]]:
    rows_by: dict[Cell, list[Row]] = {}
    for row in table.get_rows():
        rows_by.setdefault(row[column], []).append(row)
    return rows_by


def _get_rows(table: Table, value: Cell, column: str = "title") -> list[Row]:
    return _get_rows_by(table, column).get(value, [])


def _get_row(table: Table, value: Cell, column: str = "title") -> Row:
    """Return the one row with a value, or an empty one where there is none."""
    rows = _get_rows(table, value, column)
    assert len(rows) <= 1, f'{table.name} has {len(rows)} rows for "{value}".'
    return rows[0] if rows else {}


@cache
def _get_all_titles() -> tuple[Titles, ...]:
    """Return every title but the two collections, in the order Barks handed them in."""
    titles = (STR_TITLE_TO_ENUM[str(row["title"])] for row in TITLES.get_rows())
    return tuple(sorted(titles, key=when_submitted))


@cache
def _get_titles_by_words() -> dict[str, list[Titles]]:
    titles_by_words: dict[str, list[Titles]] = {}
    for title in _get_all_titles():
        titles_by_words.setdefault(words_only(ENUM_TO_STR_TITLE[title]), []).append(title)
    return titles_by_words


def get_title_summary(title: Titles) -> Facts:
    """Return what a list says of a title. An unknown is None."""
    name = ENUM_TO_STR_TITLE[title]
    row = _get_row(TITLES, name)
    payment = _get_row(PAYMENTS, name)
    return {
        "number": BARKS_TITLE_INFO[title].chronological_number,
        "title": name,
        "display_title": BARKS_TITLE_INFO[title].get_display_title(),
        "kind": row["kind"],
        "issue": row["issue"],
        "issue_date": _get_row(ISSUES, row["issue"], "issue").get("date"),
        "submitted": row["submitted"],
        "submitted_is_guess": bool(row["submitted_is_guess"]),
        "volume": _get_row(VOLUME_TITLES, name).get("volume"),
        "pages": len(_get_rows(PAGES, name)) or None,
        "payment": payment.get("amount"),
        "accepted": payment.get("accepted"),
    }


def find_titles(text: str) -> list[Facts]:
    """Return the titles a text finds, as the Reader's title search does.

    Articles are found too, which the Reader leaves out, but only by their whole title.

    Args:
        text: Words of a title, an issue ("CS 104") or "covers".

    Returns:
        A summary of each. One whose whole title is the text comes first, and the rest in the
        order Barks handed them in.

    """
    exact = _get_titles_by_words().get(words_only(text), [])
    found = BarksTitleSearch().find_titles(text)
    return [get_title_summary(title) for title in dict.fromkeys((*exact, *found))]


def get_near_titles(text: str) -> list[str]:
    """Return the titles spelled most like a text, the nearest first."""
    near = difflib.get_close_matches(words_only(text), _get_titles_by_words(), _MAX_SUGGESTIONS)
    return [ENUM_TO_STR_TITLE[title] for words in near for title in _get_titles_by_words()[words]]


def get_not_found_message(what: str, suggestions: Iterable[str]) -> str:
    """Return what to say when there is no such thing, with what may have been meant."""
    listed = ", ".join(f'"{suggestion}"' for suggestion in suggestions)
    return f"{what} Did you mean {listed}?" if listed else what


def resolve_title(text: str) -> Titles:
    """Return the one title a text means: its whole title, or words only it has.

    Args:
        text: The title, in any case and without regard to punctuation, or a part of it.

    Returns:
        The title.

    Raises:
        NotFoundError: The text finds no title, or more than one.

    """
    if text in STR_TITLE_TO_ENUM and STR_TITLE_TO_ENUM[text] in _get_all_titles():
        return STR_TITLE_TO_ENUM[text]
    found = _get_titles_by_words().get(words_only(text)) or BarksTitleSearch().find_titles(text)
    if not found:
        raise NotFoundError(get_not_found_message(f'No title is "{text}".', get_near_titles(text)))
    if len(found) > 1:
        listed = "".join(f"\n  {ENUM_TO_STR_TITLE[title]}" for title in found[:_MAX_LISTED])
        more = len(found) - _MAX_LISTED
        rest = f"\n  and {more} more" if more > 0 else ""
        msg = f'"{text}" could be any of {len(found)} titles:{listed}{rest}'
        raise NotFoundError(msg)
    return found[0]


def _get_titles_with_tag(tag: str) -> set[Titles]:
    item, titles = BarksTitleSearch.get_titles_from_alias_tag(tag.lower())
    if item is None:
        aliases = (*BARKS_TAG_ALIASES, *BARKS_TAG_GROUPS_ALIASES)
        suggestions = [
            match.label for match in BarksTitleSearch.get_tags_matching(tag)[:_MAX_SUGGESTIONS]
        ] or difflib.get_close_matches(tag.lower(), aliases, _MAX_SUGGESTIONS)
        raise NotFoundError(get_not_found_message(f'No tag is "{tag}".', suggestions))
    return set(titles)


def list_titles(
    *,
    years: Collection[int] = (),
    volumes: Collection[int] = (),
    tags: Sequence[str] = (),
    kinds: Collection[str] = (),
) -> list[Facts]:
    """Return the titles that are everything asked for; what is left empty is not asked for.

    Args:
        years: The years Barks handed them in.
        volumes: The Fantagraphics volumes they are in.
        tags: Tags, groups of tags or their other names. A title must have them all.
        kinds: Of `KINDS`.

    Returns:
        A summary of each, in the order Barks handed them in.

    Raises:
        NotFoundError: There is no such tag.

    """
    titles = set(_get_all_titles())
    for tag in tags:
        titles &= _get_titles_with_tag(tag)
    summaries = (get_title_summary(title) for title in _get_all_titles() if title in titles)
    return [
        summary
        for summary in summaries
        if (not years or int((summary["submitted"] or "0")[:4]) in years)
        and (not volumes or summary["volume"] in volumes)
        and (not kinds or summary["kind"] in kinds)
    ]


def _get_tag_facts(name: str) -> list[Facts]:
    """Return a title's tags, without the places that are there only as part of another."""
    pages_of: dict[Cell, list[Cell]] = {}
    for row in _get_rows(PAGE_TAGS, name):
        pages_of.setdefault(row["tag"], []).append(row["page"])
    return [
        {"tag": row["tag"], "role_name": row["role_name"], "pages": pages_of.get(row["tag"], [])}
        for row in _get_rows(TITLE_TAGS, name)
        if not row["is_derived"]
    ]


def get_title_facts(title: Titles) -> Facts:
    """Return all that `barks title` says of a title. An unknown is None."""
    name = ENUM_TO_STR_TITLE[title]
    summary = get_title_summary(title)
    row = _get_row(TITLES, name)
    in_volume = _get_row(VOLUME_TITLES, name)
    return summary | {
        "is_barks_title": bool(row["is_barks_title"]),
        "barks_role": row["barks_role"],
        "issue_series": _get_row(ISSUES, row["issue"], "issue").get("series"),
        "payment_pages": _get_row(PAYMENTS, name).get("pages"),
        "volume_name": _get_row(VOLUMES, summary["volume"], "volume").get("name"),
        "series": in_volume.get("series"),
        "colorist": in_volume.get("colorist"),
        "images": [page["image"] for page in _get_rows(PAGES, name)],
        "covers": [cover["title"] for cover in _get_rows(COVERS, name, "illustrates")],
        "illustrates": _get_row(COVERS, name).get("illustrates"),
        "tags": _get_tag_facts(name),
        "note": _get_row(EXTRA_INFO, name).get("note"),
    }


def _get_page_facts(page: Row) -> Facts:
    name = str(page["title"])
    summary = get_title_summary(STR_TITLE_TO_ENUM[name])
    return {
        "volume": page["volume"],
        "image": page["image"],
        "title": name,
        "display_title": summary["display_title"],
        "issue": summary["issue"],
        "type": page["type"],
        "story_page": page["story_page"],
        "title_pages": summary["pages"],
        "issue_page": page["issue_page"],
        "printed_page": page["printed_page"],
    }


def get_volume_page(volume: int, page_num: int) -> Facts:
    """Return which page of which title a scan of a volume is.

    Args:
        volume: The Fantagraphics volume.
        page_num: The scan's number in it.

    Returns:
        What is known of the page.

    Raises:
        NotFoundError: No title has that page.

    """
    image = get_page_str(page_num)
    for page in _get_rows(PAGES, volume, "volume"):
        if page["image"] == image:
            return _get_page_facts(page)
    msg = f"No title has page {image} of volume {volume}."
    raise NotFoundError(msg)


def get_title_page(title: Titles, page: str = "1") -> Facts:
    """Return where a page of a title is.

    Args:
        title: The title.
        page: The page's number as the Reader shows it. A one-pager and a cover have only 1.

    Returns:
        What is known of the page.

    Raises:
        NotFoundError: The title has no such page, or is in no volume.

    """
    name = ENUM_TO_STR_TITLE[title]
    pages = _get_rows(PAGES, name)
    if not pages:
        msg = f'"{name}" is in no Fantagraphics volume.'
        raise NotFoundError(msg)
    for row in pages:
        if (row["story_page"] or "1") == page:
            return _get_page_facts(row)
    msg = f'"{name}" has no page {page}: it has {len(pages)}.'
    raise NotFoundError(msg)


def get_page_image(comics_database: ComicsDatabase, page: Facts) -> Path | None:
    """Return the file of a page's image: the restored one, or the scan if it has none.

    Args:
        comics_database: Knows where the volumes' folders are.
        page: The page, as `get_volume_page` returns it.

    Returns:
        The file, or None where this machine has neither.

    """
    volume, image = page["volume"], page["image"]
    title = STR_TITLE_TO_ENUM[page["title"]]
    get_restored_dir = comics_database.get_fantagraphics_restored_volume_image_dir
    if page["type"] == "one-pager":
        restored = get_one_pager_file(title, get_restored_dir, PNG_FILE_EXT)
    else:
        restored = get_restored_dir(volume) / f"{image}{PNG_FILE_EXT}"
    scan = comics_database.get_fantagraphics_volume_image_dir(volume) / f"{image}{JPG_FILE_EXT}"
    return next((file for file in (restored, scan) if file.is_file()), None)


def list_splashes(*, volumes: Collection[int] = (), title: Titles | None = None) -> list[Facts]:
    """Return the splash pages, by their tags.

    Args:
        volumes: The Fantagraphics volumes to look in; all of them if empty.
        title: The title to look in; all of them if None.

    Returns:
        What is known of each page, and the kind of splash it has (full, cut or title), in the
        order of the volumes' pages.

    """
    titles = _get_all_titles() if title is None else (title,)
    splashes = []
    for name in map(ENUM_TO_STR_TITLE.__getitem__, titles):
        kinds = {
            row["page"]: _SPLASH_KIND_OF_TAG[str(row["tag"])]
            for row in _get_rows(PAGE_TAGS, name)
            if row["tag"] in _SPLASH_KIND_OF_TAG
        }
        splashes += [
            _get_page_facts(page) | {"splash": kinds[page["story_page"]]}
            for page in _get_rows(PAGES, name)
            if page["story_page"] in kinds and (not volumes or page["volume"] in volumes)
        ]
    return sorted(splashes, key=lambda page: (page["volume"], page["image"]))

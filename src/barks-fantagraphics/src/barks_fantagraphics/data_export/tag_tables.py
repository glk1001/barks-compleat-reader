"""The tables of the tags, of the titles and pages that have them, and of the places."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_tags import (
    BARKS_UNLISTED_TAGS,
    get_place_ancestors,
    get_story_places,
)
from barks_fantagraphics.barks_tags_data import (
    BARKS_HEARD_ONLY,
    BARKS_PLACE_CAPTIONS,
    BARKS_PLACE_PARENTS,
    BARKS_PLACE_POSITIONS,
    BARKS_PLACE_STORY_POSITIONS,
    BARKS_ROLE_NAMES,
    BARKS_TAG_CATEGORIES,
    BARKS_TAG_GROUPS,
    BARKS_TAGGED_PAGES,
    BARKS_TAGGED_TITLES,
)
from barks_fantagraphics.barks_tags_enums import Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles

from .schema import Column, Reference, Release, Rights, Row, SqlType, Table
from .title_tables import TITLE_ABOUT, TITLE_REFERENCE

if TYPE_CHECKING:
    from collections.abc import Iterator

# The reader's own picks, which the app puts in, and the tag that is only the sum of others.
LEFT_OUT_TAGS: Final = frozenset({Tags.PERSONAL_FAVOURITES}) | BARKS_UNLISTED_TAGS

_NOWHERE: Final = (None, None)

_OUR_TAGS: Final = Rights(
    source="barks_tags_enums.py and barks_tags_data.py",
    credit="",
    rights="Our own work",
    release=Release.PUBLIC,
)
_TAG_USES: Final = Rights(
    source="barks_tags_data.py: our own reading, and lists by others",
    credit="INDUCKS; cbarks.dk; everygeek.net; Peter Schilling, Carl Barks' Duck",
    rights="Our own work and facts from others' research, not told apart",
    release=Release.PRIVATE,
    why="Some came from INDUCKS, whose license is to be read, and nothing records which",
)
_TAG_REFERENCE: Final = Reference(("tag",), "tags")
_IS_DERIVED: Final = Column(
    "is_derived",
    "1 for a place that is there only because it contains another the story is set in",
    SqlType.INTEGER,
)


def _iter_tagged() -> Iterator[tuple[Tags, Titles]]:
    return (
        (tag, title)
        for tag, titles in BARKS_TAGGED_TITLES.items()
        if tag not in LEFT_OUT_TAGS
        for title in titles
    )


def _get_derived() -> set[tuple[Tags, Titles]]:
    story_places = get_story_places()
    return {
        (tag, title)
        for tag, title in _iter_tagged()
        if tag in BARKS_PLACE_PARENTS and tag not in story_places[title]
    }


def _get_tag_rows() -> list[Row]:
    return [{"tag": tag.value} for tag in Tags if tag not in LEFT_OUT_TAGS]


def _get_tag_heading_rows() -> list[Row]:
    return [
        {
            "heading": heading.value,
            "member": member.value,
            "heading_kind": heading_kind,
            "member_kind": "tag" if isinstance(member, Tags) else "group",
        }
        for heading_kind, headings in (
            ("category", BARKS_TAG_CATEGORIES),
            ("group", BARKS_TAG_GROUPS),
        )
        for heading, members in headings.items()
        for member in members
        if member not in LEFT_OUT_TAGS
    ]


def _get_title_tag_rows() -> list[Row]:
    derived = _get_derived()
    rows: list[Row] = []
    for tagged in _iter_tagged():
        tag, title = tagged
        latitude, longitude = BARKS_PLACE_STORY_POSITIONS.get(tagged, _NOWHERE)
        rows.append(
            {
                "title": ENUM_TO_STR_TITLE[title],
                "tag": tag.value,
                "is_derived": int(tagged in derived),
                "role_name": BARKS_ROLE_NAMES.get(tagged),
                "heard_only": int(tagged in BARKS_HEARD_ONLY),
                "caption": BARKS_PLACE_CAPTIONS.get(tagged),
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    return rows


def _get_page_tag_rows() -> list[Row]:
    derived = _get_derived()
    return [
        {
            "title": ENUM_TO_STR_TITLE[title],
            "tag": tag.value,
            "page": page,
            "is_derived": int((tag, title) in derived),
        }
        for (tag, title), pages in BARKS_TAGGED_PAGES.items()
        if tag not in LEFT_OUT_TAGS
        for page in pages
    ]


def _get_place_rows() -> list[Row]:
    rows: list[Row] = []
    for tag, parent in BARKS_PLACE_PARENTS.items():
        latitude, longitude = BARKS_PLACE_POSITIONS.get(tag, _NOWHERE)
        rows.append(
            {
                "tag": tag.value,
                "parent": parent.value,
                "region": get_place_ancestors(tag)[-1].value,
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    return rows


TAGS: Final = Table(
    name="tags",
    about="A character, place, theme or thing that titles are tagged with",
    columns=(Column("tag", "Its name, which is its key"),),
    key=("tag",),
    rights=_OUR_TAGS,
    get_rows=_get_tag_rows,
)

TAG_HEADINGS: Final = Table(
    name="tag_headings",
    about="A tag, or a group of tags, listed under a heading; a tag can be under several",
    columns=(
        Column("heading", "The category or group: Places, Africa"),
        Column("member", "The tag or group listed under it"),
        Column("heading_kind", "category or group"),
        Column("member_kind", "tag or group"),
    ),
    key=("heading", "member"),
    rights=_OUR_TAGS,
    get_rows=_get_tag_heading_rows,
)

TITLE_TAGS: Final = Table(
    name="title_tags",
    about="A tag that a title has",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("tag", "The tag"),
        _IS_DERIVED,
        Column("role_name", "The name a character goes by in this story", is_optional=True),
        Column("heard_only", "1 for a character heard but not drawn", SqlType.INTEGER),
        Column("caption", "What this story calls the place", is_optional=True),
        Column(
            "latitude",
            "Where in the place this story is set, if it has a spot of its own; it can be a guess",
            SqlType.REAL,
            is_optional=True,
        ),
        Column("longitude", "East is positive", SqlType.REAL, is_optional=True),
    ),
    key=("title", "tag"),
    rights=_TAG_USES,
    get_rows=_get_title_tag_rows,
    references=(TITLE_REFERENCE, _TAG_REFERENCE),
)

PAGE_TAGS: Final = Table(
    name="page_tags",
    about="A page of a title that a tag is on; most uses of a tag have no pages recorded",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("tag", "The tag"),
        Column("page", "The page of the story, counted from 1"),
        _IS_DERIVED,
    ),
    key=("title", "tag", "page"),
    rights=_TAG_USES,
    get_rows=_get_page_tag_rows,
    references=(Reference(("title", "tag"), "title_tags"),),
)

PLACES: Final = Table(
    name="places",
    about="A tag that is a place",
    columns=(
        Column("tag", "The tag"),
        Column("parent", "The place it is in: another tag, or its region"),
        Column("region", "The continent it is in, or Other or Off the Earth"),
        Column(
            "latitude",
            "Its middle, north positive; a guess for a place Barks made up",
            SqlType.REAL,
            is_optional=True,
        ),
        Column("longitude", "East is positive", SqlType.REAL, is_optional=True),
    ),
    key=("tag",),
    rights=_OUR_TAGS,
    get_rows=_get_place_rows,
    references=(_TAG_REFERENCE,),
)

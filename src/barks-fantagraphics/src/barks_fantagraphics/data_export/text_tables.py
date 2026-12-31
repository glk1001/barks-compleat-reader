"""The tables of words: quotes, sums of money, notes and the fixes to the lettering."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_covers import BARKS_COVERS, get_cover_location, get_cover_title
from barks_fantagraphics.barks_extra_info import BARKS_EXTRA_INFO
from barks_fantagraphics.barks_ledger import BARKS_LEDGER
from barks_fantagraphics.barks_quotes import BARKS_QUOTES, QuoteEntry, QuoteTheme
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.censorship_fixes import (
    CensorshipFixRow,
    read_censorship_fixes,
    resolve_censorship_story,
)
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.speech_speakers import UNKNOWN_SPEAKER

from .schema import Column, Reference, Release, Rights, Row, SqlType, Table
from .title_tables import TITLE_ABOUT, TITLE_REFERENCE
from .values import get_html_from_kivy_markup, get_words

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

_BARKS_WORDS: Final = "Barks's words, in copyright"
_WAITS_FOR_ADVICE: Final = "Barks's words: to be released once there is advice on it"
_NOT_LASTING: Final = "from 1; it can change when one is added"
_PAGE_ABOUT: Final = "The page of the story; empty for a one-pager"
_SPEAKER_ABOUT: Final = (
    "Who says it: narrator is a caption, none a sign, and other: goes before a description"
)


def _number_within_title[T](items: Iterable[tuple[str, T]]) -> Iterator[tuple[str, int, T]]:
    """Yield each title and item with the item's place among those of its title, from 1."""
    counts: defaultdict[str, int] = defaultdict(int)
    for title, item in items:
        counts[title] += 1
        yield title, counts[title], item


def _get_speaker(speaker: str) -> str | None:
    return None if speaker == UNKNOWN_SPEAKER else speaker


def _iter_quotes() -> Iterator[tuple[str, int, tuple[QuoteTheme, QuoteEntry]]]:
    return _number_within_title(
        (ENUM_TO_STR_TITLE[entry.title], (theme, entry))
        for theme, entries in BARKS_QUOTES.items()
        for entry in entries
    )


def _get_quote_rows() -> list[Row]:
    return [
        {
            "title": title,
            "quote_number": number,
            "chapter": theme.value,
            "page": entry.page,
            "setting": entry.setting,
        }
        for title, number, (theme, entry) in _iter_quotes()
    ]


def _get_quote_balloon_rows() -> list[Row]:
    return [
        {
            "title": title,
            "quote_number": number,
            "balloon_number": balloon_number,
            "speaker": _get_speaker(balloon.speaker),
            "type": balloon.type,
            "text": balloon.text,
            "page": balloon.page or entry.page,
        }
        for title, number, (_theme, entry) in _iter_quotes()
        for balloon_number, balloon in enumerate(entry.balloons, start=1)
    ]


def _get_ledger_rows() -> list[Row]:
    return [
        {
            "title": title,
            "sum_number": number,
            "chapter": chapter.value,
            "page": entry.page,
            "speaker": _get_speaker(entry.speaker),
            "quote": entry.quote,
            "thing": entry.thing,
            "kind": get_words(entry.kind),
            "amount": float(entry.amount) if entry.amount is not None else None,
            "per": entry.per or None,
        }
        for title, number, (chapter, entry) in _number_within_title(
            (ENUM_TO_STR_TITLE[entry.title], (chapter, entry))
            for chapter, entries in BARKS_LEDGER.items()
            for entry in entries
        )
    ]


def _get_extra_info_rows() -> list[Row]:
    return [
        {"title": ENUM_TO_STR_TITLE[title], "note": get_html_from_kivy_markup(note)}
        for title, note in BARKS_EXTRA_INFO.items()
    ]


def _get_cover_at_each_image() -> dict[tuple[int, int], str]:
    covers: dict[tuple[int, int], str] = {}
    for cover in BARKS_COVERS:
        location = get_cover_location(cover)
        if location is not None:
            covers[location] = ENUM_TO_STR_TITLE[get_cover_title(cover)]
    return covers


def _iter_titled_fixes() -> Iterator[tuple[str, CensorshipFixRow]]:
    """Yield each fix and its title.

    A fix to a cover names the issue, as one to the issue's story does, so the covers are
    told by the scan they are on.
    """
    comics_database = ComicsDatabase(for_building_comics=False)
    covers = _get_cover_at_each_image()
    for fix in read_censorship_fixes():
        cover = covers.get((fix.volume, int(fix.image))) if fix.image.isdigit() else None
        yield cover or resolve_censorship_story(comics_database, fix.story), fix


def _get_censorship_fix_rows() -> list[Row]:
    return [
        {
            "title": title,
            "fix_number": number,
            "volume": fix.volume,
            "image": fix.image or None,
            "printed_page": fix.fanta_page or None,
            "story_page": fix.comic_page or None,
            "panel": fix.panel or None,
            "error_type": fix.error_type,
            "change_from": fix.change_from or None,
            "change_to": fix.change_to or None,
        }
        for title, number, fix in _number_within_title(_iter_titled_fixes())
    ]


_QUOTE_RIGHTS: Final = Rights(
    source="barks_quotes.py, from the speech of the stories",
    credit="Carl Barks",
    rights=_BARKS_WORDS,
    release=Release.PRIVATE,
    why=_WAITS_FOR_ADVICE,
)

QUOTES: Final = Table(
    name="quotes",
    about="A quotation from a story: a balloon, or a few in a row",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("quote_number", f"Its place among the title's, {_NOT_LASTING}", SqlType.INTEGER),
        Column("chapter", "The chapter of the Reader's quotes it is in"),
        Column("page", _PAGE_ABOUT, is_optional=True),
        Column("setting", 'What is going on; "he" is the first to speak'),
    ),
    key=("title", "quote_number"),
    rights=_QUOTE_RIGHTS,
    get_rows=_get_quote_rows,
    references=(TITLE_REFERENCE,),
)

QUOTE_BALLOONS: Final = Table(
    name="quote_balloons",
    about="A balloon or caption of a quotation",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("quote_number", "The quotation", SqlType.INTEGER),
        Column("balloon_number", "Its place in the quotation, from 1", SqlType.INTEGER),
        Column("speaker", _SPEAKER_ABOUT, is_optional=True),
        Column("type", "dialogue, thought or narration"),
        Column("text", "The words, as lettered; sometimes cut"),
        Column("page", _PAGE_ABOUT, is_optional=True),
    ),
    key=("title", "quote_number", "balloon_number"),
    rights=_QUOTE_RIGHTS,
    get_rows=_get_quote_balloon_rows,
    references=(Reference(("title", "quote_number"), "quotes"),),
)

LEDGER: Final = Table(
    name="ledger",
    about="A sum of money spoken of in a story; not what Barks himself was paid",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("sum_number", f"Its place among the title's, {_NOT_LASTING}", SqlType.INTEGER),
        Column("chapter", "The chapter of the Reader's Ledger it is in"),
        Column("page", _PAGE_ABOUT, is_optional=True),
        Column("speaker", _SPEAKER_ABOUT, is_optional=True),
        Column("quote", "The words, cut to the sentences with the sum"),
        Column("thing", "What the sum is for"),
        Column(
            "kind",
            "convert for US dollars of the story's own time; past for older ones; "
            "share for so much of each dollar; not dollars; no number",
        ),
        Column("amount", "US dollars", SqlType.REAL, is_optional=True),
        Column("per", "What the amount is for one of: an hour, each", is_optional=True),
    ),
    key=("title", "sum_number"),
    rights=Rights(
        source="barks_ledger.py, from the speech of the stories",
        credit="Carl Barks",
        rights=_BARKS_WORDS,
        release=Release.PRIVATE,
        why=_WAITS_FOR_ADVICE,
    ),
    get_rows=_get_ledger_rows,
    references=(TITLE_REFERENCE,),
)

EXTRA_INFO: Final = Table(
    name="extra_info",
    about="The Reader's note on a title",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("note", "The note, with <b> and <i>; italics are mostly quotations"),
    ),
    key=("title",),
    rights=Rights(
        source="barks_extra_info.py, by GLK, with quotations from letters and interviews",
        credit="GLK; Carl Barks; the authors and interviewers each note names",
        rights="Our own work and others' prose, mixed",
        release=Release.PRIVATE,
        why="Quotes others' prose at length",
    ),
    get_rows=_get_extra_info_rows,
    references=(TITLE_REFERENCE,),
)

_LETTERING_RIGHTS: Final = Rights(
    source="data/censorship-fixes.csv, by GLK",
    credit="Carl Barks",
    rights="Our own work, but many rows quote the lettering",
    release=Release.PRIVATE,
    why="Barks's words, if only a few at a time",
)

CENSORSHIP_FIXES: Final = Table(
    name="censorship_fixes",
    about="A correction the Reader makes to a page of the Fantagraphics volumes",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("fix_number", f"Its place among the title's, {_NOT_LASTING}", SqlType.INTEGER),
        Column("volume", "The Fantagraphics volume", SqlType.INTEGER),
        Column("image", "The scan's number; empty for a whole story", is_optional=True),
        Column("printed_page", "The page printed in the book, if it has one", is_optional=True),
        Column("story_page", "The page of the story", is_optional=True),
        Column("panel", "The panel on the page, or several: 7,8", is_optional=True),
        Column("error_type", "censorship, or error for a printing fault"),
        Column(
            "change_from",
            "What Fantagraphics printed",
            is_optional=True,
            rights=_LETTERING_RIGHTS,
        ),
        Column("change_to", "What the Reader shows", is_optional=True, rights=_LETTERING_RIGHTS),
    ),
    key=("title", "fix_number"),
    rights=Rights(
        source="data/censorship-fixes.csv, by GLK",
        credit="",
        rights="Our own work",
        release=Release.PUBLIC,
    ),
    get_rows=_get_censorship_fix_rows,
    references=(TITLE_REFERENCE, Reference(("volume",), "volumes")),
)

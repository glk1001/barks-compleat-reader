"""The tables of titles, issues and what is known of each: dates, payments, volumes."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_bibliography import (
    BibEntry,
    Disposition,
    get_barks_role,
)
from barks_fantagraphics.barks_covers import (
    BARKS_COVER_BY_KEY,
    BARKS_COVERS,
    COVER_BY_TITLE,
    get_cover_title,
)
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import (
    BARKS_TITLE_INFO,
    COVERS_SET,
    GUESSED_SUBMITTED_DATES,
    NON_COMIC_TITLES,
    ONE_PAGERS,
    SYNTHETIC_TITLES,
)
from barks_fantagraphics.fanta_comics_info import (
    ALL_FANTA_COMIC_BOOK_INFO,
    FANTA_SOURCE_COMICS,
    FantaBook,
    get_fanta_volume_from_str,
)

from .issue_keys import (
    IssueKey,
    get_issue_of_each_title,
    get_unlisted_issue,
    iter_bibliography_issues,
)
from .schema import Cell, Column, Reference, Release, Rights, Row, SqlType, Table
from .values import get_partial_date, get_words, strip_html_tags

if TYPE_CHECKING:
    from collections.abc import Iterator

TITLE_ABOUT: Final = "The plain canonical title, which is the key of a title in every table"
TITLE_REFERENCE: Final = Reference(("title",), "titles")

_BARRIER: Final = "Michael Barrier, Carl Barks and the Art of the Comic Book"
_CBARKS_DK: Final = "cbarks.dk"
_INDUCKS: Final = "INDUCKS"
_FACTS: Final = "Facts from others' research"

_BARRIERS_PROSE: Final = Rights(
    source="barks_bibliography.py, word for word from Barrier's bibliography",
    credit=_BARRIER,
    rights="Barrier's prose",
    release=Release.PRIVATE,
    why="His own sentences, in copyright",
)

# Written, but shelved with its pencils unfinished and never sent in. Its `ComicBookInfo` says
# January 1, 1959, which puts it in order.
NEVER_SUBMITTED: Final = frozenset(
    {Titles.PIED_PIPER_OF_DUCKBURG_THE, Titles.PIED_PIPER_OF_DUCKBURG}
)

_WHOLLY_BARKS: Final = "all"

_VOLUME_TITLE: Final = re.compile(
    r"Carl Barks Vol\. \d+ - (?P<series>Donald Duck|Uncle Scrooge) - "
    # After the name, some have who made the scan, which is not the book's.
    r"(?P<name>.+?)(?: \([^()]*\))?"
)


def iter_exported_titles() -> Iterator[Titles]:
    """Yield every title but the two collections, which the Reader makes and nobody printed."""
    return (title for title in Titles if title not in SYNTHETIC_TITLES)


def _get_kind(title: Titles) -> str:
    if title in COVERS_SET:
        return "cover"
    if title in ONE_PAGERS:
        return "one-pager"
    if title in NON_COMIC_TITLES:
        return "article"
    return "story"


def _get_role(title: Titles) -> str | None:
    if title in NON_COMIC_TITLES:
        return None
    # A cover has marks of its own, such as "part", which the bibliography's three lack.
    qualifier = COVER_BY_TITLE[title].qualifier if title in COVERS_SET else get_barks_role(title)
    return get_words(qualifier) if qualifier else _WHOLLY_BARKS


def _get_submitted(title: Titles) -> str | None:
    if title in NON_COMIC_TITLES or title in NEVER_SUBMITTED:
        return None
    info = BARKS_TITLE_INFO[title]
    return get_partial_date(info.submitted_year, info.submitted_month, info.submitted_day)


def _get_title_rows() -> list[Row]:
    issues = get_issue_of_each_title()
    return [
        {
            "title": ENUM_TO_STR_TITLE[title],
            "kind": _get_kind(title),
            "is_barks_title": int(BARKS_TITLE_INFO[title].is_barks_title),
            "issue": issues.get(title),
            "submitted": _get_submitted(title),
            "submitted_is_guess": int(title in GUESSED_SUBMITTED_DATES),
            "barks_role": _get_role(title),
        }
        for title in iter_exported_titles()
    ]


def _get_issue_dates() -> dict[str, str | None]:
    """Return the date our own data has for each issue with a title in it.

    A cover's date goes before a story's: in FC 1095 and 1184 the two differ by a month, and
    the cover's is Barrier's.
    """
    dates: dict[str, str | None] = {}
    issues = get_issue_of_each_title()
    for title in sorted(issues, key=lambda title: title in COVERS_SET):
        info = BARKS_TITLE_INFO[title]
        dates[issues[title]] = get_partial_date(info.issue_year, info.issue_month)
    return dates


def _get_issue_rows() -> list[Row]:
    our_dates = _get_issue_dates()

    def get_row(key: IssueKey, date: str | None, **others: Cell) -> Row:
        return {
            "issue": key.key,
            "series": key.series,
            "number": key.number,
            "date": our_dates.get(key.key, date),
            "date_as_printed": None,
            "pages": None,
            "official_title": None,
            "notes": None,
        } | others

    rows = [
        get_row(
            key,
            get_partial_date(issue.issue_year, issue.issue_month),
            date_as_printed=issue.raw_date,
            pages=issue.page_count,
            official_title=issue.official_title,
            notes="\n\n".join(issue.notes) or None,
        )
        for key, issue in iter_bibliography_issues()
    ]
    unlisted = filter(None, map(get_unlisted_issue, Titles))
    return rows + [get_row(key, None) for key in unlisted]


def _get_cover_rows() -> list[Row]:
    return [
        {
            "title": ENUM_TO_STR_TITLE[get_cover_title(cover)],
            "place": get_words(cover.kind),
            "barks_part": get_words(cover.qualifier) if cover.qualifier else _WHOLLY_BARKS,
            "illustrates": (
                ENUM_TO_STR_TITLE[cover.illustrates] if cover.illustrates is not None else None
            ),
            "description": cover.description,
        }
        for cover in BARKS_COVERS
    ]


def _get_printed_role(entry: BibEntry) -> str | None:
    qualifier = entry.qualifier
    if qualifier is None and entry.cover_key is not None:
        qualifier = BARKS_COVER_BY_KEY[entry.cover_key].qualifier
    return get_words(qualifier) if qualifier else None


def _get_corrected_role(entry: BibEntry) -> str | None:
    if entry.correction_note is None:
        return None
    return get_words(entry.corrected_qualifier) if entry.corrected_qualifier else _WHOLLY_BARKS


def _get_why_no_title(entry: BibEntry) -> str | None:
    if entry.title is not None:
        return None
    if entry.disposition == Disposition.REPRINT:
        return "a reprint: the entry of the first printing has the title"
    return entry.disposition_reason


def _get_bibliography_rows() -> list[Row]:
    return [
        {
            "issue": key.key,
            "entry_number": number,
            "title": ENUM_TO_STR_TITLE[entry.title] if entry.title is not None else None,
            "pages": entry.page_count or None,
            "role": _get_printed_role(entry),
            "corrected_role": _get_corrected_role(entry),
            "correction_note": entry.correction_note,
            "submitted": get_partial_date(
                entry.submitted_year, entry.submitted_month, entry.submitted_day
            ),
            "date_as_printed": entry.raw_date or None,
            "why_no_title": _get_why_no_title(entry),
            "heading": strip_html_tags(entry.raw_title),
            "description": entry.description or None,
            "notes": "\n\n".join(entry.notes) or None,
        }
        for key, issue in iter_bibliography_issues()
        for number, entry in enumerate(issue.entries, start=1)
    ]


def _get_payment_rows() -> list[Row]:
    rows: list[Row] = []
    for title, info in BARKS_PAYMENTS.items():
        is_known = info.payment >= 0
        rows.append(
            {
                "title": ENUM_TO_STR_TITLE[title],
                "pages": info.num_pages,
                # Where nobody has the amount, the module's date is the submission date again.
                "accepted": (
                    get_partial_date(info.accepted_year, info.accepted_month, info.accepted_day)
                    if is_known
                    else None
                ),
                "amount": float(info.payment) if is_known else None,
            }
        )
    return rows


def _get_volume_row(book: FantaBook) -> Row:
    match = _VOLUME_TITLE.fullmatch(book.title)
    assert match, f'Volume {book.volume} has a title of another shape: "{book.title}".'
    return {
        "volume": book.volume,
        "series": match["series"],
        "name": match["name"],
        "year": book.year,
    }


def _get_volume_rows() -> list[Row]:
    return [_get_volume_row(book) for book in FANTA_SOURCE_COMICS.values()]


def _get_volume_title_rows() -> list[Row]:
    return [
        {
            "title": ENUM_TO_STR_TITLE[title],
            "volume": get_fanta_volume_from_str(info.fantagraphics_volume),
            "series": info.series_name,
            "colorist": info.colorist or None,
        }
        for title, info in ALL_FANTA_COMIC_BOOK_INFO.items()
        if title not in SYNTHETIC_TITLES
    ]


ISSUES: Final = Table(
    name="issues",
    about="A comic book issue with work of Barks's in it",
    columns=(
        Column("issue", 'Its key: a code and its number, as "WDCS 31", or a name without a code'),
        Column("series", "The comic's full name"),
        Column("number", "Empty where none was printed on it", SqlType.INTEGER, is_optional=True),
        Column("date", "Its cover date; the first month, where it has several", is_optional=True),
        Column("date_as_printed", "The date in Barrier's words", is_optional=True),
        Column("pages", "How many pages the comic has", SqlType.INTEGER, is_optional=True),
        Column("official_title", "The issue's own title, where it has one", is_optional=True),
        Column("notes", "Barrier's notes on the issue", is_optional=True, rights=_BARRIERS_PROSE),
    ),
    key=("issue",),
    rights=Rights(
        source="barks_bibliography.py and comic_book_info.py",
        credit=_BARRIER,
        rights=_FACTS,
        release=Release.PUBLIC,
    ),
    get_rows=_get_issue_rows,
)

TITLES: Final = Table(
    name="titles",
    about="A story, one-page gag, cover or article",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("kind", "story, one-pager, cover or article"),
        Column(
            "is_barks_title",
            "1 if the title was printed or used by Barks; 0 if others gave it, and may differ",
            SqlType.INTEGER,
        ),
        Column("issue", "The issue it was first printed in", is_optional=True),
        Column("submitted", "When Barks sent it in, as far as is known", is_optional=True),
        Column("submitted_is_guess", "1 if nobody recorded that date", SqlType.INTEGER),
        Column("barks_role", "What of it is his: all, art only, script only...", is_optional=True),
    ),
    key=("title",),
    rights=Rights(
        source="barks_titles.py, comic_book_info.py and barks_bibliography.py",
        credit=f"{_BARRIER}; {_CBARKS_DK}; {_INDUCKS}",
        rights=_FACTS,
        release=Release.PUBLIC,
    ),
    get_rows=_get_title_rows,
    references=(Reference(("issue",), "issues"),),
)

COVERS: Final = Table(
    name="covers",
    about="A cover Barks drew, or had a part in",
    columns=(
        Column("title", "The title made up for it from its issue"),
        Column("place", "front, inside front or back"),
        Column("barks_part", "What of it is his: all, art only, part..."),
        Column("illustrates", "The title of the story it is about", is_optional=True),
        Column("description", "What is on it, in Barrier's words", rights=_BARRIERS_PROSE),
    ),
    key=("title",),
    rights=Rights(
        source="barks_covers.py",
        credit=_BARRIER,
        rights=_FACTS,
        release=Release.PUBLIC,
    ),
    get_rows=_get_cover_rows,
    references=(TITLE_REFERENCE, Reference(("illustrates",), "titles")),
)

BIBLIOGRAPHY_TABLE: Final = Table(
    name="bibliography",
    about="An entry of Barrier's bibliography, of a piece of work in an issue",
    columns=(
        Column("issue", "The issue it is listed under"),
        Column("entry_number", "Its place under the issue, from 1", SqlType.INTEGER),
        Column("title", "Its title here", is_optional=True),
        Column("pages", "How many pages, as printed: 10, 7/8 (back cover)", is_optional=True),
        Column("role", "Barks's part as Barrier marks it; empty for no mark", is_optional=True),
        Column("corrected_role", "His part, where that mark is wrong", is_optional=True),
        Column(
            "correction_note",
            "The evidence for the correction",
            is_optional=True,
            rights=Rights(
                source="barks_bibliography.py",
                credit=_INDUCKS,
                rights="Our own words, on what INDUCKS and Barrier say",
                release=Release.PRIVATE,
                why="Cites INDUCKS, whose license is to be read",
            ),
        ),
        Column("submitted", "When Barks sent it in, by Barrier", is_optional=True),
        Column("date_as_printed", "That date in Barrier's words", is_optional=True),
        Column("why_no_title", "Why it has no title here", is_optional=True),
        Column(
            "heading",
            "Its heading as printed",
            rights=Rights(
                source="barks_bibliography.py, as printed in Barrier's bibliography",
                credit=_BARRIER,
                rights="Barrier's words",
                release=Release.PRIVATE,
                why="Not settled whether the headings are his prose or only facts",
            ),
        ),
        Column(
            "description",
            "What happens in it, in Barrier's words",
            is_optional=True,
            rights=_BARRIERS_PROSE,
        ),
        Column("notes", "Barrier's notes on it", is_optional=True, rights=_BARRIERS_PROSE),
    ),
    key=("issue", "entry_number"),
    rights=Rights(
        source="barks_bibliography.py, made from the text of Barrier's bibliography",
        credit=f"{_BARRIER}; {_INDUCKS}",
        rights=_FACTS,
        release=Release.PUBLIC,
    ),
    get_rows=_get_bibliography_rows,
    references=(Reference(("issue",), "issues"), TITLE_REFERENCE),
)

PAYMENTS: Final = Table(
    name="payments",
    about="What Barks was paid for a title",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("pages", "How many pages it was counted as", SqlType.INTEGER),
        Column("accepted", "When it was accepted; empty if the amount is", is_optional=True),
        Column("amount", "US dollars; empty if nobody knows", SqlType.REAL, is_optional=True),
    ),
    key=("title",),
    rights=Rights(
        source="barks_payments.py, from the payment tables of cbarks.dk",
        credit=_CBARKS_DK,
        rights=_FACTS,
        release=Release.PRIVATE,
        why="The owner of cbarks.dk is to be asked first",
    ),
    get_rows=_get_payment_rows,
    references=(TITLE_REFERENCE,),
)

VOLUMES: Final = Table(
    name="volumes",
    about="A volume of Fantagraphics' Complete Carl Barks Disney Library",
    columns=(
        Column("volume", "Its number", SqlType.INTEGER),
        Column("series", "Donald Duck or Uncle Scrooge"),
        Column("name", "Its name"),
        Column("year", "The year it came out", SqlType.INTEGER),
    ),
    key=("volume",),
    rights=Rights(
        source="fanta_comics_info.py",
        credit="Fantagraphics Books",
        rights=_FACTS,
        release=Release.PUBLIC,
    ),
    get_rows=_get_volume_rows,
)

VOLUME_TITLES: Final = Table(
    name="volume_titles",
    about="A title that is in a volume",
    columns=(
        Column("title", TITLE_ABOUT),
        Column("volume", "The volume it is in", SqlType.INTEGER),
        Column("series", "The series the Reader lists it in"),
        Column("colorist", "Who colored it for the volume, if known", is_optional=True),
    ),
    key=("title",),
    rights=Rights(
        source="fanta_series_data.py and fanta_comics_info.py",
        credit=f"Fantagraphics Books; {_INDUCKS}",
        rights=_FACTS,
        release=Release.PUBLIC,
    ),
    get_rows=_get_volume_title_rows,
    references=(TITLE_REFERENCE, Reference(("volume",), "volumes")),
)

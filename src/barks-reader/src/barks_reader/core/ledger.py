# cspell:ignore bombastium
"""What the Ledger shows: its chapters, how each one opens, and its rows. Kivy-free.

The sums are ``BARKS_LEDGER``'s, in its order. What each comes to in today's dollars is
worked out here, when it is asked for, from the year its story was submitted: it is stored
nowhere, so the figures move with the price table.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from barks_fantagraphics.barks_ledger import BARKS_LEDGER, LedgerChapter, SumKind
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_fantagraphics.speech_speakers import NO_SPEAKER, speaker_display_name
from comic_utils.cpi_calculator import get_adjusted_usd

from .reader_formatter import get_display_title_str

if TYPE_CHECKING:
    from barks_fantagraphics.barks_ledger import LedgerEntry
    from barks_fantagraphics.barks_titles import Titles

# The index has nobody speaking a sign, and every such bubble in the Ledger is one.
SIGN = "A Sign"

# Scrooge's going rate, in dollars an hour, and the years of the first and last story to
# name it. The Wages chapter opens with what it came to.
THIRTY_CENTS = 0.30
THIRTY_CENTS_YEARS = (1951, 1958)

_OPENINGS = {
    LedgerChapter.FORTUNE: (
        "How rich is Scrooge? The figure is different nearly every time, and is seldom a"
        " number at all. The pile never changes: it is three cubic acres, in thirteen stories"
        " from 1950 to 1956. And however many fantasticatillions there are, there are apt to"
        " be sixteen cents left over."
    ),
    LedgerChapter.WAGES: (
        "Scrooge's going rate is thirty cents an hour, in eight stories from {first_year} to"
        " {last_year}. It is no higher in the last of them than in the first, and prices had"
        " gone up: in today's money it went from {first_wage} an hour down to {last_wage}."
    ),
    LedgerChapter.PRICES: (
        "From a nickel for a sigh to a billion dollars for a ham. Most of these are the prices"
        " of the day. The rest are what somebody thought he could get."
    ),
    LedgerChapter.REWARDS: (
        "For catching a bank bandit, for saving a unicorn, for having the only"
        " ukulele-playing squirrel in captivity, and for being the laziest character in"
        " Duckburg. The reward hoped for is not always the reward paid."
    ),
    LedgerChapter.DEBTS: (
        "Scrooge never forgets a debt, and he charges compound interest. A shilling comes to"
        " $8,326, fifty cents to $500, and a thousand dollars to a billion."
    ),
    LedgerChapter.DEALS: (
        "Millions, billions, and now and then a trillion. Even a trillion may not be enough:"
        " the world's whole supply of bombastium went to Scrooge because Brutopia could add"
        " only five kitchen sinks, and he added six."
    ),
    LedgerChapter.ECONOMIES: (
        "How the richest duck in the world got that way. Coffee is ten cents a cup, so he asks"
        " for half a cup for a nickel. Then he fetches a cup of his own, and has it for three"
        " cents."
    ),
}

_MILLION = 1_000_000
# The words for large sums, largest first. No sum of the table is a quadrillion.
_LARGE_UNITS = ((1_000_000_000_000, "trillion"), (1_000_000_000, "billion"), (_MILLION, "million"))
_TEN_DOLLARS = 10
_ONE_DOLLAR = 1


@dataclass(frozen=True, slots=True)
class LedgerRow:
    """One sum of a chapter, as its row shows it.

    ``then`` and ``today`` are apart, for the screen to draw what goes between them: the
    app's font has no arrow.

    Attributes:
        title: The story.
        page: The page of the story the sum is on, to offer when it is opened; None for a
            one-pager.
        story: The story's title as the app shows a title.
        year: The year Barks sent the story in.
        speaker: Who says it, by the name to show; ``SIGN`` when nobody does.
        quote: The words, as lettered.
        thing: What the sum is for.
        then: The sum as it was named: "30¢ an hour"; "" when it is not a number of dollars.
        today: What that comes to today: "$3.83"; "" when it is not to be converted.

    """

    title: Titles
    page: str | None
    story: str
    year: int
    speaker: str
    quote: str
    thing: str
    then: str
    today: str


@dataclass(frozen=True, slots=True)
class ChapterShown:
    """A chapter of the Ledger, as the screen shows it.

    Attributes:
        name: The chapter's name.
        opening: The sentences it opens with.
        rows: Its sums, in the order Barks sent the stories in.

    """

    name: str
    opening: str
    rows: tuple[LedgerRow, ...]


def ledger_chapters(to_year: int | None = None) -> tuple[ChapterShown, ...]:
    """Return the chapters of the Ledger, in the order they are shown.

    Args:
        to_year: The year "today" is for the sums; the price table's latest when None.

    """
    return tuple(
        ChapterShown(
            name=chapter.value,
            opening=chapter_opening(chapter, to_year),
            rows=tuple(_row(entry, to_year) for entry in entries),
        )
        for chapter, entries in BARKS_LEDGER.items()
    )


def chapter_opening(chapter: LedgerChapter, to_year: int | None = None) -> str:
    """Return the sentences a chapter opens with.

    Args:
        chapter: The chapter.
        to_year: The year "today" is for the sums; the price table's latest when None.

    """
    first_year, last_year = THIRTY_CENTS_YEARS
    return _OPENINGS[chapter].format(
        first_year=first_year,
        last_year=last_year,
        first_wage=today_text(get_adjusted_usd(THIRTY_CENTS, first_year, to_year)),
        last_wage=today_text(get_adjusted_usd(THIRTY_CENTS, last_year, to_year)),
    )


def then_text(amount: float) -> str:
    """Return a sum as it was named, to the cent: "25¢", "$1,200", "$1 million", "$3,208,306".

    Only a round sum is put in words, so that no figure a character gives is lost.

    Args:
        amount: The sum, in dollars.

    """
    if amount < _ONE_DOLLAR:
        return f"{round(amount * 100)}¢"
    for unit, word in _LARGE_UNITS:
        if amount >= unit and round(amount / unit, 1) * unit == amount:
            return f"${amount / unit:,.1f}".removesuffix(".0") + f" {word}"
    return f"${amount:,.2f}".removesuffix(".00")


def today_text(amount: float) -> str:
    """Return a converted sum, rounded: "85¢", "$3.83", "$59", "$12,400", "$12.4 million".

    A price table's answer is not good to the dollar, so no more than three figures are
    given, or one place of decimals to a sum in words.

    Args:
        amount: The sum, in dollars.

    """
    # To the cent first, so that 99.6 cents is a dollar and not "100¢".
    amount = round(amount, 2)
    if amount < _ONE_DOLLAR:
        return f"{round(amount * 100)}¢"
    if amount < _TEN_DOLLARS:
        return f"${amount:.2f}"
    if amount < _MILLION:
        amount = float(f"{amount:.3g}")
    if amount < _MILLION:
        return f"${amount:,.0f}"
    # A tenth of a million is 0.0001 of a billion: a sum that rounds to a thousand of one
    # unit is one of the next.
    unit, word = next((unit, word) for unit, word in _LARGE_UNITS if round(amount / unit, 4) >= 1)
    return f"${amount / unit:,.1f}".removesuffix(".0") + f" {word}"


def _row(entry: LedgerEntry, to_year: int | None) -> LedgerRow:
    year = BARKS_TITLE_INFO[entry.title].submitted_year
    then = "" if entry.amount is None else f"{then_text(entry.amount)} {entry.per}".rstrip()
    today = ""
    if entry.amount is not None and entry.kind is SumKind.CONVERT:
        today = today_text(get_adjusted_usd(entry.amount, year, to_year))
    return LedgerRow(
        title=entry.title,
        page=entry.page,
        story=get_display_title_str(entry.title),
        year=year,
        speaker=_speaker_text(entry.speaker),
        quote=entry.quote,
        thing=entry.thing,
        then=then,
        today=today,
    )


def _speaker_text(speaker: str) -> str:
    if speaker == NO_SPEAKER:
        return SIGN
    return speaker_display_name(speaker) or speaker

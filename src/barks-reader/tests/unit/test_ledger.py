# cspell:ignore bombastium
"""Tests for the chapters of the Ledger: the sums as text, the rows and the opening lines."""

from __future__ import annotations

from itertools import chain

import pytest
from barks_fantagraphics.barks_ledger import (
    BARKS_LEDGER,
    LedgerChapter,
    LedgerEntry,
    SumKind,
)
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_reader.core import ledger
from barks_reader.core.ledger import (
    SIGN,
    THIRTY_CENTS,
    THIRTY_CENTS_YEARS,
    LedgerRow,
    chapter_opening,
    ledger_chapters,
    then_text,
    today_text,
)
from comic_utils.cpi_calculator import get_adjusted_usd, get_latest_year

_CHAPTERS = dict(zip(LedgerChapter, ledger_chapters(), strict=True))
_PAIRS: list[tuple[LedgerEntry, LedgerRow]] = [
    pair
    for chapter in LedgerChapter
    for pair in zip(BARKS_LEDGER[chapter], _CHAPTERS[chapter].rows, strict=True)
]


def _row(title: Titles, thing: str) -> LedgerRow:
    return next(row for entry, row in _PAIRS if entry.title is title and entry.thing == thing)


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (0.05, "5¢"),
        (0.29, "29¢"),  # 28.999... cents as a float
        (1, "$1"),
        (4.75, "$4.75"),
        (2.5, "$2.50"),
        (8_326, "$8,326"),
        (999_999, "$999,999"),
        (1_000_000, "$1 million"),
        (2_500_000, "$2.5 million"),
        (3_208_306, "$3,208,306"),
        (3_876_943.85, "$3,876,943.85"),
        (999_880_000, "$999,880,000"),
        (500_000_000, "$500 million"),
        (1_000_000_000, "$1 billion"),
        (788_423_000_017.16, "$788,423,000,017.16"),
        (10_000_000_000_000, "$10 trillion"),
    ],
)
def test_a_sum_as_it_was_named_keeps_every_figure(amount: float, text: str) -> None:
    assert then_text(amount) == text


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (0.1234, "12¢"),
        (0.994, "99¢"),
        (0.996, "$1.00"),
        (3.834, "$3.83"),
        (9.994, "$9.99"),
        (9.996, "$10"),
        (59.41, "$59"),
        (999.6, "$1,000"),
        (12_392.99, "$12,400"),
        (999_400, "$999,000"),
        (999_600, "$1 million"),
        (1_249_353, "$1.2 million"),
        (12_392_986, "$12.4 million"),
        (999_940_000, "$999.9 million"),
        (999_960_000, "$1 billion"),
        (12_493_537_742, "$12.5 billion"),
        (10_900_000_000_000, "$10.9 trillion"),
    ],
)
def test_a_sum_today_is_rounded(amount: float, text: str) -> None:
    assert today_text(amount) == text


def test_the_chapters_are_the_tables_in_its_order() -> None:
    assert [chapter.name for chapter in ledger_chapters()] == [c.value for c in LedgerChapter]
    assert [row.quote for _entry, row in _PAIRS] == [
        entry.quote for entry in chain.from_iterable(BARKS_LEDGER.values())
    ]


def test_a_row_says_who_where_when_and_what_it_comes_to() -> None:
    row = _row(Titles.TERROR_OF_THE_BEAGLE_BOYS, "worrying")
    year = BARKS_TITLE_INFO[Titles.TERROR_OF_THE_BEAGLE_BOYS].submitted_year
    assert row == LedgerRow(
        title=Titles.TERROR_OF_THE_BEAGLE_BOYS,
        page="1",
        story="(Terror of the Beagle Boys)",
        year=year,
        speaker="Scrooge",
        quote="NOT WHILE I'M PAYING YOU THIRTY CENTS AN HOUR, YOU WON'T!",
        thing="worrying",
        then="30¢ an hour",
        today=today_text(get_adjusted_usd(0.30, year)),
    )


def test_a_sum_from_long_before_the_story_is_not_converted() -> None:
    row = _row(Titles.BACK_TO_THE_KLONDIKE, "Goldie's month of digging")
    assert (row.then, row.today) == ("50¢ a day", "")


def test_a_share_is_not_converted() -> None:
    """Ten cents of each dollar is ten cents of each dollar in any year."""
    row = _row(Titles.BILL_COLLECTORS_THE, "bill collecting")
    assert (row.then, row.today) == ("10¢ of each dollar collected", "")


def test_a_speaker_is_shown_by_name_and_a_sign_as_a_sign() -> None:
    chief = _row(Titles.LUCK_OF_THE_NORTH, "a kayak, at the price of a whale")
    assert chief.speaker == "The Eskimo Chief"
    assert _row(Titles.TEN_CENTS_WORTH_OF_TROUBLE, "an X-ray").speaker == SIGN


def test_every_row_has_the_sums_its_kind_allows() -> None:
    for entry, row in _PAIRS:
        assert bool(row.then) is (entry.amount is not None), row
        assert bool(row.today) is (entry.kind is SumKind.CONVERT), row
        assert row.speaker, row


def test_today_is_the_price_tables_latest_year_unless_another_is_given() -> None:
    assert ledger_chapters() == ledger_chapters(get_latest_year())
    row = ledger_chapters(1951)[1].rows[_wages_index(Titles.TERROR_OF_THE_BEAGLE_BOYS)]
    assert row.today == row.then.removesuffix(" an hour") == "30¢"


def _wages_index(title: Titles) -> int:
    return next(
        i for i, entry in enumerate(BARKS_LEDGER[LedgerChapter.WAGES]) if entry.title is title
    )


class TestTheOpenings:
    @pytest.mark.parametrize("chapter", list(LedgerChapter))
    def test_every_chapter_opens_with_whole_sentences(self, chapter: LedgerChapter) -> None:
        opening = _CHAPTERS[chapter].opening
        assert opening == chapter_opening(chapter)
        assert opening.endswith(".")
        assert "{" not in opening
        assert opening == " ".join(opening.split())

    def test_the_wage_is_what_the_table_has_it(self) -> None:
        """Eight stories name thirty cents an hour, and these are the first year and the last."""
        stories = {
            entry.title
            for entry in BARKS_LEDGER[LedgerChapter.WAGES]
            if entry.amount == THIRTY_CENTS and entry.per == "an hour"
        }
        years = [BARKS_TITLE_INFO[title].submitted_year for title in stories]
        assert (min(years), max(years)) == THIRTY_CENTS_YEARS
        number = {7: "seven", 8: "eight", 9: "nine"}[len(stories)]
        assert f"in {number} stories" in chapter_opening(LedgerChapter.WAGES)

    def test_the_wage_moves_with_the_price_table(self) -> None:
        first, last = THIRTY_CENTS_YEARS
        assert "from 30¢ an hour" in chapter_opening(LedgerChapter.WAGES, first)
        assert chapter_opening(LedgerChapter.WAGES, last).endswith("down to 30¢.")

    @pytest.mark.parametrize(
        ("title", "thing", "then"),
        [
            (Titles.GOLDEN_HELMET_THE, "breathing", "5¢ a sigh"),
            (Titles.FINANCIAL_FABLE_A, "hams", "$1 billion"),
            (Titles.CHRISTMAS_FOR_SHACKTOWN_A, "Uncle Jake's shilling, with interest", "$8,326"),
            (Titles.LAND_BENEATH_THE_GROUND, "fifty cents, borrowed in 1950", "$500"),
            (Titles.BACK_TO_THE_KLONDIKE, "Goldie's thousand, after fifty years", "$1 billion"),
            (Titles.COLD_BARGAIN_A, "bombastium, and six kitchen sinks", "$1 trillion"),
        ],
    )
    def test_a_sum_an_opening_names_is_in_the_table(
        self, title: Titles, thing: str, then: str
    ) -> None:
        assert _row(title, thing).then == then


def test_every_opening_is_written() -> None:
    assert set(ledger._OPENINGS) == set(LedgerChapter)  # noqa: SLF001

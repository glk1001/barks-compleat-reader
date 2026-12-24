"""The shape of ``BARKS_LEDGER``: the sums of money the Ledger lists.

Whether each quote is said where the table has it is for the corpus validator, which reads
the search index; these hold what the table can be asked by itself.
"""

from __future__ import annotations

from itertools import chain, pairwise

import pytest
from barks_fantagraphics.barks_ledger import (
    BARKS_LEDGER,
    LedgerChapter,
    LedgerEntry,
    SumKind,
)
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO, ONE_PAGERS
from barks_fantagraphics.speech_speakers import OTHER_PREFIX, SPEAKER_OPTIONS, UNKNOWN_SPEAKER
from comic_utils.cpi_calculator import get_adjusted_usd

_ENTRIES = list(chain.from_iterable(BARKS_LEDGER.values()))
_INFO = {info.title: info for info in BARKS_TITLE_INFO}
_ROMAN = {"i", "ii", "iii", "iv", "v", "vi"}

every_entry = pytest.mark.parametrize(
    "entry", _ENTRIES, ids=lambda entry: f"{entry.title.name}-{entry.thing}"
)


def test_every_chapter_has_entries_and_they_are_in_the_order_shown() -> None:
    # Guards the parametrize source above against collecting nothing.
    assert list(BARKS_LEDGER) == list(LedgerChapter)
    assert all(BARKS_LEDGER.values())


@pytest.mark.parametrize("chapter", list(LedgerChapter))
def test_a_chapter_is_in_the_order_the_stories_were_sent_in(chapter: LedgerChapter) -> None:
    numbers = [_INFO[entry.title].chronological_number for entry in BARKS_LEDGER[chapter]]
    assert numbers == sorted(numbers)


@pytest.mark.parametrize("chapter", list(LedgerChapter))
def test_the_pages_of_a_story_are_in_order_within_a_chapter(chapter: LedgerChapter) -> None:
    """Only the numbered pages: one inside a cover ("iv") may come before or after them."""
    numbered = [e for e in BARKS_LEDGER[chapter] if e.page is not None and e.page.isdecimal()]
    for before, after in pairwise(numbered):
        if before.title == after.title:
            assert int(before.page or 0) <= int(after.page or 0), after.quote


def test_no_bubble_is_quoted_twice_in_the_same_words() -> None:
    keys = [(entry.title, entry.page, entry.quote) for entry in _ENTRIES]
    assert len(set(keys)) == len(keys)


@every_entry
def test_the_words_of_an_entry_have_no_stray_space(entry: LedgerEntry) -> None:
    for words in (entry.quote, entry.thing):
        assert words
        assert words == " ".join(words.split())
    assert entry.per == entry.per.strip()


@every_entry
def test_only_a_one_pager_has_no_page(entry: LedgerEntry) -> None:
    assert (entry.page is None) == (entry.title in ONE_PAGERS)
    if entry.page is not None:
        assert entry.page.isdecimal() or entry.page in _ROMAN


@every_entry
def test_a_speaker_is_written_as_the_index_stores_one(entry: LedgerEntry) -> None:
    """Never the name as shown: "nephews" and not "the nephews", and never unplaced."""
    assert entry.speaker != UNKNOWN_SPEAKER
    is_free_text = entry.speaker.startswith(OTHER_PREFIX)
    is_a_name = entry.speaker in SPEAKER_OPTIONS or entry.speaker[:1].isupper()
    assert is_free_text or is_a_name


@every_entry
def test_an_amount_is_given_just_when_the_sum_is_in_dollars(entry: LedgerEntry) -> None:
    if entry.kind in {SumKind.CONVERT, SumKind.PAST, SumKind.SHARE}:
        assert entry.amount is not None
        assert entry.amount > 0
    else:
        assert entry.amount is None
        assert not entry.per


@every_entry
def test_a_share_is_of_something_and_nothing_else_is(entry: LedgerEntry) -> None:
    assert (entry.kind is SumKind.SHARE) is entry.per.startswith("of ")


@every_entry
def test_a_sum_to_convert_has_a_price_for_its_year(entry: LedgerEntry) -> None:
    if entry.kind is SumKind.CONVERT and entry.amount is not None:
        assert get_adjusted_usd(entry.amount, _INFO[entry.title].submitted_year) > entry.amount

"""Tests for where the reader is in the Ledger, and what each key does from there."""

from __future__ import annotations

import pytest
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_UP,
)
from barks_reader.core.ledger import ledger_chapters
from barks_reader.core.ledger_cursor import LedgerCursor, Outcome

CHAPTERS = ledger_chapters()


@pytest.fixture
def cursor() -> LedgerCursor:
    return LedgerCursor(CHAPTERS)


def _press(cursor: LedgerCursor, *keys: int) -> list[Outcome]:
    return [cursor.press(key) for key in keys]


def _place(cursor: LedgerCursor) -> tuple[int, int | None]:
    return cursor.chapter_index, cursor.sum_index


class TestTheChapters:
    def test_it_starts_on_the_first_and_not_in_its_sums(self, cursor: LedgerCursor) -> None:
        assert _place(cursor) == (0, None)
        assert cursor.chapter is CHAPTERS[0]
        assert cursor.row is None

    def test_up_and_down_go_from_one_to_the_next(self, cursor: LedgerCursor) -> None:
        assert _press(cursor, KEY_DOWN, KEY_DOWN, KEY_UP) == [Outcome.CHAPTER] * 3
        assert _place(cursor) == (1, None)

    def test_they_stop_at_the_ends(self, cursor: LedgerCursor) -> None:
        assert cursor.press(KEY_UP) is Outcome.NOTHING
        last = len(CHAPTERS) - 1
        assert _press(cursor, *[KEY_DOWN] * last) == [Outcome.CHAPTER] * last
        assert cursor.press(KEY_DOWN) is Outcome.NOTHING
        assert _place(cursor) == (last, None)

    def test_escape_goes_to_the_bar_and_changes_nothing(self, cursor: LedgerCursor) -> None:
        cursor.press(KEY_DOWN)
        assert cursor.press(KEY_ESCAPE) is Outcome.TO_THE_BAR
        assert _place(cursor) == (1, None)

    @pytest.mark.parametrize("enter", [KEY_ENTER, KEY_NUMPAD_ENTER])
    def test_return_goes_to_the_chapters_first_sum(self, cursor: LedgerCursor, enter: int) -> None:
        cursor.press(KEY_DOWN)
        assert cursor.press(enter) is Outcome.INTO_SUMS
        assert _place(cursor) == (1, 0)
        assert cursor.row is CHAPTERS[1].rows[0]


class TestTheSums:
    def test_up_and_down_go_through_them_and_stop_at_the_ends(self, cursor: LedgerCursor) -> None:
        cursor.press(KEY_ENTER)
        assert cursor.press(KEY_UP) is Outcome.NOTHING
        last = len(CHAPTERS[0].rows) - 1
        assert _press(cursor, *[KEY_DOWN] * last) == [Outcome.SUM] * last
        assert cursor.press(KEY_DOWN) is Outcome.NOTHING
        assert cursor.row is CHAPTERS[0].rows[-1]
        assert cursor.press(KEY_UP) is Outcome.SUM
        assert _place(cursor) == (0, last - 1)

    def test_return_chooses_the_one_in_focus(self, cursor: LedgerCursor) -> None:
        _press(cursor, KEY_ENTER, KEY_DOWN)
        assert cursor.press(KEY_ENTER) is Outcome.OPEN_STORY
        assert _place(cursor) == (0, 1)

    def test_escape_goes_back_to_their_chapter(self, cursor: LedgerCursor) -> None:
        _press(cursor, KEY_DOWN, KEY_ENTER, KEY_DOWN)
        assert cursor.press(KEY_ESCAPE) is Outcome.OUT_OF_SUMS
        assert _place(cursor) == (1, None)


@pytest.mark.parametrize("in_the_sums", [True, False])
@pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT])
def test_left_and_right_do_nothing(cursor: LedgerCursor, key: int, in_the_sums: bool) -> None:
    if in_the_sums:
        _press(cursor, KEY_ENTER, KEY_DOWN)
    before = _place(cursor)
    assert cursor.press(key) is Outcome.NOTHING
    assert _place(cursor) == before


class TestTaps:
    def test_one_on_a_chapter_shows_it_out_of_any_sums(self, cursor: LedgerCursor) -> None:
        _press(cursor, KEY_ENTER, KEY_DOWN)
        assert cursor.choose_chapter(3) is Outcome.CHAPTER
        assert _place(cursor) == (3, None)

    def test_one_on_a_sum_chooses_it(self, cursor: LedgerCursor) -> None:
        assert cursor.choose_sum(5) is Outcome.OPEN_STORY
        assert cursor.row is CHAPTERS[0].rows[5]

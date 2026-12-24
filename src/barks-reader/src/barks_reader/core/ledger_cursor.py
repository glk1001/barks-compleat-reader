"""Where the reader is in the Ledger, and what each key does from there. Kivy-free.

The reader is on the list of chapters, with one chapter's sums shown, or in among those
sums with the focus on one of them.

| Where | Arrows | Return | Escape |
|---|---|---|---|
| The chapters | Up and Down between them | into the chapter's sums | to the bar |
| A chapter's sums | Up and Down through them | open the sum's story | back to the chapters |

A tap does what the keys would have had to: on a chapter it shows the chapter, on a sum it
opens the sum's story. Left and Right do nothing.

The cursor only says what happened (`Outcome`); the screen draws it.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import TYPE_CHECKING

from .keys import KEY_DOWN, KEY_ENTER, KEY_NUMPAD_ENTER, KEY_UP, is_escape_key

if TYPE_CHECKING:
    from .ledger import ChapterShown, LedgerRow

_STEPS = {KEY_UP: -1, KEY_DOWN: 1}


class Outcome(Enum):
    """What a key or a tap did.

    `NOTHING`: nothing; the key has no use where the reader is.
    `CHAPTER`: another chapter is shown, or the reader is back on the one that is.
    `INTO_SUMS`: the focus went from the chapter into its sums.
    `OUT_OF_SUMS`: back from the sums to their chapter.
    `SUM`: the focus moved to another sum.
    `OPEN_STORY`: the reader chose the sum that has the focus.
    `TO_THE_BAR`: Escape with nothing left to leave: the keys go to the bar.
    """

    NOTHING = auto()
    CHAPTER = auto()
    INTO_SUMS = auto()
    OUT_OF_SUMS = auto()
    SUM = auto()
    OPEN_STORY = auto()
    TO_THE_BAR = auto()


class LedgerCursor:
    """The chapter shown, the sum that has the focus, and what a key does.

    A new cursor is on the first chapter, and not in its sums.

    Args:
        chapters: The chapters of the Ledger, each with at least one sum.

    """

    def __init__(self, chapters: tuple[ChapterShown, ...]) -> None:
        self._chapters = chapters
        self._chapter = 0
        self._sum: int | None = None

    @property
    def chapter_index(self) -> int:
        """Which chapter is shown."""
        return self._chapter

    @property
    def chapter(self) -> ChapterShown:
        """The chapter that is shown."""
        return self._chapters[self._chapter]

    @property
    def sum_index(self) -> int | None:
        """Which of the chapter's sums has the focus; None while the chapter has it."""
        return self._sum

    @property
    def row(self) -> LedgerRow | None:
        """The sum that has the focus; None while the chapter has it."""
        return None if self._sum is None else self.chapter.rows[self._sum]

    def press(self, key: int) -> Outcome:
        """Do what a key does where the reader is.

        Args:
            key: The key's code.

        Returns:
            What it did.

        """
        if is_escape_key(key):
            return self.back()
        if key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            return self._go_in()
        return self._step(_STEPS.get(key, 0))

    def back(self) -> Outcome:
        """Leave the sums for their chapter.

        Returns:
            `OUT_OF_SUMS`; on the chapters, `TO_THE_BAR` and nothing changes.

        """
        if self._sum is None:
            return Outcome.TO_THE_BAR
        self._sum = None
        return Outcome.OUT_OF_SUMS

    def choose_chapter(self, index: int) -> Outcome:
        """Do what a tap on a chapter does: show it, out of any sums.

        Args:
            index: Which chapter.

        """
        self._chapter = index
        self._sum = None
        return Outcome.CHAPTER

    def choose_sum(self, index: int) -> Outcome:
        """Do what a tap on a sum of the chapter shown does: choose it.

        Args:
            index: Which of the chapter's sums.

        """
        self._sum = index
        return Outcome.OPEN_STORY

    def _go_in(self) -> Outcome:
        if self._sum is not None:
            return Outcome.OPEN_STORY
        self._sum = 0
        return Outcome.INTO_SUMS

    def _step(self, step: int) -> Outcome:
        """Move up or down the list the reader is on, stopping at its ends."""
        if self._sum is None:
            here, last = self._chapter, len(self._chapters) - 1
        else:
            here, last = self._sum, len(self.chapter.rows) - 1
        there = min(max(here + step, 0), last)
        if there == here:
            return Outcome.NOTHING
        if self._sum is None:
            self._chapter = there
            return Outcome.CHAPTER
        self._sum = there
        return Outcome.SUM

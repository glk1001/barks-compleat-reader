"""What a quote book is: chapters of quotes, each of which opens its story. Kivy-free.

A quote book is a full-window screen of chapters, each a list of rows. The books look and
work alike, so all of that is shared: where the reader is and what each key does
(``quote_book_cursor.py``), the screen (``ui/quote_book_screen.py``), and its chapters,
lists and balloons (``ui/quote_book_panels.py``). A `QuoteBook` is what is left: what one
book has that another has not. How its rows are drawn is the screen's to be told, since a
row is a widget: the Ledger's, *Dollars and Cents*, are in ``ui/ledger_rows.py``, and
Quotable Barks' in ``ui/quotable_rows.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from barks_fantagraphics.barks_tags import BARKS_ROLE_NAMES
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.speech_speakers import speaker_display_name

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_titles import Titles

# The names of `BARKS_ROLE_NAMES`, by the character's as the index has it, and the story.
_ROLE_NAMES = {(tag.value, title): role for (tag, title), role in BARKS_ROLE_NAMES.items()}


class QuoteRow(Protocol):
    """A row of any quote book."""

    @property
    def title(self) -> Titles:
        """The story."""

    @property
    def page(self) -> str | None:
        """The page of the story to offer when it is opened; None for a one-pager."""

    @property
    def story(self) -> str:
        """The story's title as the app shows a title."""


@dataclass(frozen=True, slots=True)
class QuoteChapter[Row: QuoteRow]:
    """A chapter of a quote book, as the screen shows it.

    Attributes:
        name: The chapter's name.
        opening: The sentences it opens with.
        rows: Its rows, at least one, in the order they are listed.

    """

    name: str
    opening: str
    rows: tuple[Row, ...]


@dataclass(frozen=True, slots=True)
class QuoteBook[Row: QuoteRow]:
    """One quote book.

    Attributes:
        title: The title in its screen's bar, which is its row in the tree.
        log_name: What its log lines begin with: "Ledger".
        chapters: Returns its chapters, at least one, in the order they are shown. Called at
            each open.

    """

    title: str
    log_name: str
    chapters: Callable[[], tuple[QuoteChapter[Row], ...]]


def speaker_in_story(speaker: str, title: Titles) -> str:
    """Return the name a quote's speaker goes by in its story.

    The index has a character under one name wherever it is met. A reader of the quote knows
    it by its role there: Black Pete is Foxy Pete in "Frozen Gold". And a name with the story
    after it, to tell two characters apart, as "Butch (Swimming Swindlers)", is cut to the
    name, since a row says which story it is from.

    Args:
        speaker: Who says it, as the index stores a speaker.
        title: The story.

    Returns:
        The name to show.

    """
    if role := _ROLE_NAMES.get((speaker, title)):
        return role
    name = speaker.removesuffix(f" ({ENUM_TO_STR_TITLE[title]})")
    return speaker_display_name(name) or name

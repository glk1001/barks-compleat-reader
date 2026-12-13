"""Which of the atlas's places the reader has read. Kivy-free.

A story's state is the reading history's (``core.read_state``): unread, part read or
finished, and part read for as long as it is being read again. A place is all read
when every one of its stories is finished, unread when none has been begun, and part
read between the two: one of several finished, or its one story left mid-way.

With no reading history every place is unread, and the atlas looks as it did before
it marked any of this.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO

from .read_state import ReadState, ReadStates

if TYPE_CHECKING:
    from collections.abc import Iterable

    from barks_fantagraphics.barks_titles import Titles

    from .atlas import Pin

NOTHING_READ = ReadStates()


@dataclass(frozen=True, slots=True)
class ReadMarks:
    """How many of some places, or of some stories, carry each read mark.

    Attributes:
        finished: How many are read: a story finished, a place with all of its read.
        part_read: How many are begun and not finished.
        unread: How many are not begun.

    """

    finished: int
    part_read: int
    unread: int


def story_read_state(title: Titles, read_states: ReadStates) -> ReadState:
    """Return how far the reader has got with a story.

    Args:
        title: The story.
        read_states: What the reading history says of every story.

    """
    return read_states.state_of(BARKS_TITLE_INFO[title].get_title_str())


def pin_read_state(pin: Pin, read_states: ReadStates) -> ReadState:
    """Return how far the reader has got with a place's stories.

    Args:
        pin: The place.
        read_states: What the reading history says of every story.

    Returns:
        Finished when every story of the place is, unread when none is begun, and
        part read otherwise.

    """
    states = {story_read_state(story.title, read_states) for story in pin.stories}
    if states == {ReadState.FINISHED}:
        return ReadState.FINISHED
    if states <= {ReadState.UNREAD}:
        return ReadState.UNREAD
    return ReadState.PART_READ


def count_marks(states: Iterable[ReadState]) -> ReadMarks:
    """Return how many of some read states are each kind."""
    counts = Counter(states)
    return ReadMarks(
        finished=counts[ReadState.FINISHED],
        part_read=counts[ReadState.PART_READ],
        unread=counts[ReadState.UNREAD],
    )

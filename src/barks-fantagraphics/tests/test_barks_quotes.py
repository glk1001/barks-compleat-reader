"""The shape of ``BARKS_QUOTES``: the quotable lines of the stories.

Whether each balloon is said where the table has it is for the corpus validator, which reads
the search index; these hold what the table can be asked by itself.
"""

from __future__ import annotations

from itertools import chain

import pytest
from barks_fantagraphics.barks_quotes import BARKS_QUOTES, QuoteBalloon, QuoteEntry, QuoteTheme
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO, ONE_PAGERS
from barks_fantagraphics.speech_speakers import (
    NARRATOR,
    NO_SPEAKER,
    OTHER_PREFIX,
    SPEAKER_OPTIONS,
    UNKNOWN_SPEAKER,
)
from barks_fantagraphics.speech_types import NARRATION, SPOKEN_TYPES

_ENTRIES = list(chain.from_iterable(BARKS_QUOTES.values()))
_BALLOONS = [(entry, balloon) for entry in _ENTRIES for balloon in entry.balloons]
_INFO = {info.title: info for info in BARKS_TITLE_INFO}


def _place(entry: QuoteEntry) -> tuple[int, int]:
    return _INFO[entry.title].chronological_number, int(entry.page or 0)


def test_every_chapter_has_entries_and_they_are_in_the_order_shown() -> None:
    # Guards the loops below against running over nothing.
    assert list(BARKS_QUOTES) == list(QuoteTheme)
    assert all(BARKS_QUOTES.values())


@pytest.mark.parametrize("theme", list(QuoteTheme))
def test_a_chapter_is_in_the_order_of_the_stories_and_their_pages(theme: QuoteTheme) -> None:
    places = [_place(entry) for entry in BARKS_QUOTES[theme]]
    assert places == sorted(places)


def test_no_balloon_is_quoted_twice() -> None:
    keys = [(entry.title, b.page or entry.page, b.text) for entry, b in _BALLOONS]
    assert len(set(keys)) == len(keys)


def test_every_entry_has_a_balloon_and_a_setting_in_the_form_of_the_rest() -> None:
    """A few words that follow the title: no full stop, and no stray space."""
    for entry in _ENTRIES:
        assert entry.balloons, entry
        assert entry.setting, entry
        assert entry.setting == " ".join(entry.setting.split()), entry
        assert not entry.setting.endswith("."), entry


def test_only_a_one_pager_has_no_page() -> None:
    for entry in _ENTRIES:
        assert (entry.page is None) == (entry.title in ONE_PAGERS), entry
        assert entry.page is None or entry.page.isdecimal(), entry


def test_a_balloon_gives_a_page_only_when_it_is_over_the_page() -> None:
    over = [(entry, balloon) for entry, balloon in _BALLOONS if balloon.page is not None]
    assert over
    for entry, balloon in over:
        assert int(balloon.page or 0) == int(entry.page or 0) + 1, entry
        assert entry.balloons[0].page is None, entry


def test_a_balloons_words_have_no_stray_space() -> None:
    for _entry, balloon in _BALLOONS:
        assert balloon.text, balloon
        assert balloon.text == " ".join(balloon.text.split()), balloon


def test_a_speaker_is_written_as_the_index_stores_one() -> None:
    """Never the name as shown: "nephews" and not "a nephew", and never nobody."""

    def is_one(speaker: str) -> bool:
        is_free_text = speaker.startswith(OTHER_PREFIX)
        return is_free_text or speaker in SPEAKER_OPTIONS or speaker[:1].isupper()

    assert [b for _, b in _BALLOONS if not is_one(b.speaker)] == []
    assert [b for _, b in _BALLOONS if b.speaker in {NO_SPEAKER, UNKNOWN_SPEAKER}] == []


def test_a_balloon_has_words_in_it_and_a_caption_is_the_narrators() -> None:
    def is_right(balloon: QuoteBalloon) -> bool:
        is_a_caption = balloon.type == NARRATION
        return balloon.type in SPOKEN_TYPES and is_a_caption == (balloon.speaker == NARRATOR)

    assert [b for _, b in _BALLOONS if not is_right(b)] == []

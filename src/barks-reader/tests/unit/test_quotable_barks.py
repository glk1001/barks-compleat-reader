"""Tests for what Quotable Barks shows: its chapters, their openings and its rows."""

from __future__ import annotations

from collections import Counter

import pytest
from barks_fantagraphics.barks_quotes import BARKS_QUOTES, QuoteTheme
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.speech_types import DIALOGUE, NARRATION, THOUGHT
from barks_reader.core.quotable_barks import (
    QUOTABLE_BARKS_BOOK,
    QuotableBalloon,
    QuotableRow,
    quotable_chapters,
)

CHAPTERS = {QuoteTheme(chapter.name): chapter for chapter in quotable_chapters()}


def _row(theme: QuoteTheme, words: str) -> QuotableRow:
    return next(row for row in CHAPTERS[theme].rows if row.text.startswith(words))


def _rows_each_speaks_in(theme: QuoteTheme) -> Counter[str]:
    return Counter(
        speaker
        for entry in BARKS_QUOTES[theme]
        for speaker in {balloon.speaker for balloon in entry.balloons}
    )


def test_the_chapters_are_the_tables_in_its_order() -> None:
    assert QUOTABLE_BARKS_BOOK.title == "Quotable Barks"
    assert QUOTABLE_BARKS_BOOK.chapters() == quotable_chapters()
    assert [(c.name, len(c.rows)) for c in quotable_chapters()] == [
        (theme.value, len(entries)) for theme, entries in BARKS_QUOTES.items()
    ]


def test_a_row_says_what_is_going_on_who_speaks_and_where() -> None:
    assert _row(QuoteTheme.DONALD, "WHY, NOBODY BUT A FOOL") == QuotableRow(
        title=Titles.FROZEN_GOLD,
        page="1",
        story="Frozen Gold",
        year=1944,
        setting="The nephews want him to swap the house for an airplane",
        balloons=(
            QuotableBalloon(
                "Donald", "WHY, NOBODY BUT A FOOL WOULD MAKE A TRADE LIKE THAT!", DIALOGUE
            ),
            QuotableBalloon("Donald", "WONDER HOW FAST THAT PLANE CAN FLY?", THOUGHT),
        ),
    )


def test_a_caption_has_no_speaker_and_every_other_balloon_has_one() -> None:
    for chapter in quotable_chapters():
        for row in chapter.rows:
            for balloon in row.balloons:
                assert bool(balloon.speaker) == (balloon.kind != NARRATION), row


@pytest.mark.parametrize(
    ("theme", "words", "speaker"),
    [
        (QuoteTheme.NEPHEWS, "YOU'RE ALWAYS WORKING ON THAT OLD COLLECTION", "A Nephew"),
        (QuoteTheme.ROGUES, "THERE WON'T BE ANY COPS", "A Beagle Boy"),
        (QuoteTheme.WORDS, "I GUESS I HAD ONE PRUNE", "The Mynah Bird"),
    ],
)
def test_one_of_a_crowd_is_shown_as_one_and_a_stranger_by_what_he_is(
    theme: QuoteTheme, words: str, speaker: str
) -> None:
    assert _row(theme, words).balloons[0].speaker == speaker


def test_every_setting_begins_as_a_sentence_does() -> None:
    settings = [row.setting for chapter in quotable_chapters() for row in chapter.rows]
    assert not [each for each in settings if each[:1].islower() or not each]


def test_the_log_can_tell_the_rows_of_a_chapter_apart() -> None:
    for chapter in quotable_chapters():
        assert len({row.text for row in chapter.rows}) == len(chapter.rows)


class TestTheOpenings:
    """What the openings say of the quotes is held to the quotes."""

    @pytest.mark.parametrize("theme", QuoteTheme)
    def test_every_chapter_opens_with_whole_sentences(self, theme: QuoteTheme) -> None:
        opening = CHAPTERS[theme].opening
        assert opening[0].isupper()
        assert opening.endswith((".", '."'))
        assert "  " not in opening

    def test_scrooge_speaks_in_seven_out_of_ten_on_money(self) -> None:
        share = _rows_each_speaks_in(QuoteTheme.MONEY)["Scrooge"] / len(
            BARKS_QUOTES[QuoteTheme.MONEY]
        )
        assert round(share, 1) == 0.7  # noqa: PLR2004

    def test_the_beagle_boys_have_a_third_of_the_rogues_and_scrooge_is_next(self) -> None:
        (first, theirs), (second, _), *_ = _rows_each_speaks_in(QuoteTheme.ROGUES).most_common()
        assert (first, second) == ("The Beagle Boys", "Scrooge")
        assert theirs / len(BARKS_QUOTES[QuoteTheme.ROGUES]) == pytest.approx(1 / 3, abs=0.03)

    def test_donald_has_the_last_word_most_often(self) -> None:
        last = Counter(each.balloons[-1].speaker for each in BARKS_QUOTES[QuoteTheme.LAST_WORDS])
        assert last.most_common(1)[0][0] == "Donald"

    def test_the_first_insult_is_the_one_the_opening_quotes(self) -> None:
        insult, answer = CHAPTERS[QuoteTheme.INSULTS].rows[0].balloons
        assert insult.words.index("MISERABLE MALLARD") < insult.words.index("SCORPION")
        assert answer == QuotableBalloon("Donald", "BEAUTIFUL, ISN'T IT?", DIALOGUE)

    @pytest.mark.parametrize(
        ("theme", "words"),
        [
            (QuoteTheme.WORK, "THINKING IS A FORM OF WORK"),
            (QuoteTheme.WORK, "CHEATING IS A FORM OF WORK"),
            (QuoteTheme.WORK, "ANSWERING QUESTIONS IS A FORM OF WORK"),
            (QuoteTheme.DONALD, "NOT SCARED OF ANYTHING"),
            (QuoteTheme.WORLD, "GETTING EVEN WITH A RAT"),
            (QuoteTheme.ROGUES, "DIAMOND DOORKNOBS"),
            (QuoteTheme.BLUE, "WEARING A NECKTIE"),
            (QuoteTheme.BLUE, "SCHOOL REPORT CARD"),
            (QuoteTheme.BLUE, "SHAVE THE WOMEN AND CHILDREN"),
        ],
    )
    def test_words_an_opening_leans_on_are_in_its_chapter_once(
        self, theme: QuoteTheme, words: str
    ) -> None:
        said = [balloon.words for row in CHAPTERS[theme].rows for balloon in row.balloons]
        assert sum(words in each for each in said) == 1

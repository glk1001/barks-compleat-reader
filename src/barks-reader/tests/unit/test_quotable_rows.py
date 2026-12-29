"""Tests for the rows of Quotable Barks and the shapes of their balloons.

The widgets are real ones, laid out by hand in no window.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from itertools import pairwise

import pytest
from barks_fantagraphics.barks_quotes import QuoteTheme
from barks_fantagraphics.speech_types import DIALOGUE, NARRATION, THOUGHT
from barks_reader.core.quotable_barks import QuotableBalloon, QuotableRow, quotable_chapters
from barks_reader.ui.quotable_rows import QuotableBarksRow, SpokenBalloon
from barks_reader.ui.quote_book_panels import QuoteBalloon
from barks_reader.ui.quote_shapes import CaptionBox, ThoughtBalloon, puff_centers
from kivy.uix.label import Label

CHAPTERS = {chapter.name: chapter for chapter in quotable_chapters()}


def _row(theme: QuoteTheme, words: str) -> QuotableRow:
    return next(row for row in CHAPTERS[theme].rows if row.text.startswith(words))


def _said(row: QuotableBarksRow) -> list[str]:
    """Return a row's texts, from the top."""
    return [each.text for each in reversed(list(row.walk())) if isinstance(each, Label)]


def _balloons(row: QuotableBarksRow) -> list[QuoteBalloon]:
    return [each for each in row.walk() if isinstance(each, QuoteBalloon)]


def _lay_out(row: QuotableBarksRow, width: float) -> None:
    """Give a row a width: down to the labels, and their heights back up.

    Not by a tick of Kivy's clock, which runs what other tests left on it.
    """
    row.width = width
    column = row.children[0]
    for _ in range(3):
        row.do_layout()
        column.do_layout()
        for line in column.children:
            if isinstance(line, SpokenBalloon):
                line.do_layout()
        for label in row.walk():
            if isinstance(label, Label):
                label.texture_update()


class TestAQuote:
    def test_it_says_what_is_going_on_then_who_says_what_then_where(self) -> None:
        row = QuotableBarksRow(_row(QuoteTheme.DONALD, "WHY, NOBODY BUT A FOOL"), 0)
        assert set(_said(row)) == {
            "The nephews want him to swap the house for an airplane",
            "Donald",
            "WHY, NOBODY BUT A FOOL WOULD MAKE A TRADE LIKE THAT!",
            "WONDER HOW FAST THAT PLANE CAN FLY?",
            "Frozen Gold, 1944",
        }
        first, second = [each for each in row.walk() if isinstance(each, SpokenBalloon)]
        _lay_out(row, 700)
        assert first.y > second.y  # in the order they are read
        assert row.text == "WHY, NOBODY BUT A FOOL WOULD MAKE A TRADE LIKE THAT!"

    def test_a_caption_has_no_name_and_all_the_width(self) -> None:
        row = QuotableBarksRow(CHAPTERS[QuoteTheme.NARRATOR].rows[0], 1)
        assert "Narrator" not in _said(row)
        _lay_out(row, 300)
        (caption,) = _balloons(row)
        assert caption.width == row.children[0].width

    @pytest.mark.parametrize("width", [300, 450, 700])
    def test_no_balloon_reaches_past_the_row_and_the_row_holds_them_all(self, width: float) -> None:
        longest = max(
            (row for chapter in CHAPTERS.values() for row in chapter.rows),
            key=lambda row: sum(len(balloon.words) for balloon in row.balloons),
        )
        row = QuotableBarksRow(longest, 0)
        _lay_out(row, width)
        assert all(balloon.right <= row.right for balloon in _balloons(row))
        assert row.height > sum(balloon.height for balloon in _balloons(row))

    def test_it_grows_to_hold_words_that_wrap(self) -> None:
        row = QuotableBarksRow(_row(QuoteTheme.MONEY, "GRACIOUS SAKES!"), 0)
        _lay_out(row, 1200)
        wide = row.height
        _lay_out(row, 300)
        assert row.height > wide

    def test_a_long_name_beside_a_short_balloon_is_not_cut_off(self) -> None:
        line = SpokenBalloon(
            QuotableBalloon("The Neighbor in the Long Yellow Coat", "HELP!", DIALOGUE)
        )
        assert line._speaker is not None
        line._speaker.texture_update()
        assert line.height == line._speaker.height > line._words.height


@pytest.mark.parametrize(
    ("kind", "shape"),
    [(DIALOGUE, QuoteBalloon), (THOUGHT, ThoughtBalloon), (NARRATION, CaptionBox)],
)
def test_each_kind_of_lettering_has_its_shape(kind: str, shape: type[QuoteBalloon]) -> None:
    assert type(SpokenBalloon(QuotableBalloon("Donald", "WHAT?", kind))._words) is shape


class TestACloud:
    def test_it_is_drawn_again_for_a_new_size_and_only_moved_for_a_new_place(self) -> None:
        cloud = ThoughtBalloon("WONDER HOW FAST THAT PLANE CAN FLY?")
        cloud.size = (200, 30)
        drawn = list(cloud._cloud.children)
        cloud.pos = (40, 50)
        assert list(cloud._cloud.children) == drawn
        assert tuple(cloud._place.xy) == (40, 50)
        cloud.size = (400, 30)
        assert len(cloud._cloud.children) > len(drawn)

    @pytest.mark.parametrize(("width", "height"), [(40, 30), (200, 47), (613, 64), (5, 5)])
    def test_its_puffs_are_on_the_edge_and_no_farther_apart_than_the_gap(
        self, width: float, height: float
    ) -> None:
        radius, gap = 9, 16
        centers = puff_centers(width, height, radius, gap)
        right, top = max(width - radius, radius), max(height - radius, radius)
        assert {(radius, radius), (right, radius), (radius, top), (right, top)} <= set(centers)
        assert all(x in (radius, right) or y in (radius, top) for x, y in centers)
        for along in (
            sorted(x for x, y in centers if y == top),
            sorted(y for x, y in centers if x == right),
        ):
            steps = [b - a for a, b in pairwise(along)]
            assert max(steps) <= gap

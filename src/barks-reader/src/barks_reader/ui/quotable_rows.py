"""The rows of Quotable Barks: what is going on, and the balloons of the quote.

Each balloon has its speaker beside it, as a play has. The story and its year are at the
foot. The rest of the screen is every quote book's: ``ui/quote_book_screen.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_fantagraphics.speech_types import NARRATION, THOUGHT
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from barks_reader.core.reader_palette import theme

from .quote_book_panels import ROW_PADDING, QuoteBalloon, QuoteBookRow, text_column, wrapped_text
from .quote_shapes import CaptionBox, ThoughtBalloon

if TYPE_CHECKING:
    from barks_reader.core.quotable_barks import QuotableBalloon, QuotableRow

_SETTING_FONT_SIZE = 16  # dp
_SPEAKER_FONT_SIZE = 13  # dp
_SOURCE_FONT_SIZE = 13  # dp
_SPEAKER_WIDTH = 84  # dp
# Between a speaker and the balloon, with room for a thought's bubbles.
_SPEAKER_GAP = 14  # dp
# What puts a speaker's name level with the first line of the balloon.
_SPEAKER_DROP = 5  # dp

_SHAPES = {THOUGHT: ThoughtBalloon, NARRATION: CaptionBox}


class SpokenBalloon(BoxLayout):
    """A speaker's name and, at its right, what they say or think; a caption has no name.

    Args:
        balloon: The balloon.

    """

    def __init__(self, balloon: QuotableBalloon) -> None:
        super().__init__(orientation="horizontal", size_hint_y=None, spacing=dp(_SPEAKER_GAP))
        self._speaker = None
        if balloon.speaker:
            self._speaker = wrapped_text(
                balloon.speaker, _SPEAKER_FONT_SIZE, theme().text_secondary
            )
            self._speaker.size_hint_x = None
            self._speaker.width = dp(_SPEAKER_WIDTH)
            self._speaker.padding = (0, dp(_SPEAKER_DROP), 0, 0)
            self._speaker.pos_hint = {"top": 1}
            self._speaker.bind(height=self._grow)
            self.add_widget(self._speaker)
        self._words = _SHAPES.get(balloon.kind, QuoteBalloon)(balloon.words)
        self._words.pos_hint = {"top": 1}
        self._words.bind(height=self._grow)
        self.add_widget(self._words)
        self.bind(width=self._fit)
        self._grow()

    def _fit(self, _line: object, width: float) -> None:
        beside = dp(_SPEAKER_WIDTH + _SPEAKER_GAP) if self._speaker else 0
        self._words.fit(self, max(width - beside, 0))

    def _grow(self, *_args: object) -> None:
        self.height = max(self._words.height, self._speaker.height if self._speaker else 0)


class QuotableBarksRow(QuoteBookRow):
    """One quote: the whole row is the button.

    Args:
        row: The quote as the row shows it.
        row_index: Its place in the chapter, for the stripe behind it.

    """

    def __init__(self, row: QuotableRow, row_index: int) -> None:
        palette = theme()
        super().__init__(
            row.text,
            palette.row_stripe_even if row_index % 2 == 0 else palette.row_stripe_odd,
            padding=(dp(ROW_PADDING[0]), dp(ROW_PADDING[1])),
        )
        self._words = text_column(
            wrapped_text(row.setting, _SETTING_FONT_SIZE, palette.text_title, bold=True),
            *(SpokenBalloon(balloon) for balloon in row.balloons),
            wrapped_text(f"{row.story}, {row.year}", _SOURCE_FONT_SIZE, palette.search_heading),
        )
        self._words.bind(minimum_height=self._grow)
        self.add_widget(self._words)

    def _grow(self, *_args: object) -> None:
        self.height = self._words.minimum_height + 2 * dp(ROW_PADDING[1])

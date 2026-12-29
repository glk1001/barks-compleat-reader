"""The rows of the Ledger, *Dollars and Cents*: a sum of money, and the words it is in.

What the money is for, the words as lettered in a balloon, who says them and where; and at
the right the sum as it was named, over what it comes to today. The rest of the screen is
every quote book's: ``ui/quote_book_screen.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from kivy.metrics import dp

from barks_reader.core.reader_palette import theme

from .quote_book_panels import ROW_PADDING, QuoteBalloon, QuoteBookRow, text_column, wrapped_text

if TYPE_CHECKING:
    from barks_reader.core.ledger import LedgerRow

_THING_FONT_SIZE = 16  # dp
_SOURCE_FONT_SIZE = 13  # dp
_SUM_FONT_SIZE = 18  # dp
_TODAY_FONT_SIZE = 15  # dp
_SUMS_COLUMN_WIDTH = 170  # dp


class LedgerSumRow(QuoteBookRow):
    """One sum: the whole row is the button.

    Args:
        row: The sum as the row shows it.
        row_index: Its place in the chapter, for the stripe behind it.

    """

    def __init__(self, row: LedgerRow, row_index: int) -> None:
        palette = theme()
        super().__init__(
            row.thing,
            palette.row_stripe_even if row_index % 2 == 0 else palette.row_stripe_odd,
            padding=(dp(ROW_PADDING[0]), dp(ROW_PADDING[1])),
            spacing=dp(ROW_PADDING[0]),
        )
        self._words = text_column(
            wrapped_text(
                row.thing[:1].upper() + row.thing[1:],
                _THING_FONT_SIZE,
                palette.text_title,
                bold=True,
            ),
            QuoteBalloon(row.quote),
            wrapped_text(
                f"{row.speaker}  ·  {row.story}, {row.year}",
                _SOURCE_FONT_SIZE,
                palette.search_heading,
            ),
        )
        self.add_widget(self._words)
        self._columns = [self._words]
        if row.then:
            sums = [wrapped_text(row.then, _SUM_FONT_SIZE, palette.text_display, bold=True)]
            if row.today:
                sums.append(
                    wrapped_text(f"{row.today} today", _TODAY_FONT_SIZE, palette.text_title)
                )
            for each in sums:
                each.halign = "right"
            column = text_column(*sums)
            column.size_hint_x = None
            column.width = dp(_SUMS_COLUMN_WIDTH)
            self.add_widget(column)
            self._columns.append(column)
        for column in self._columns:
            column.bind(minimum_height=self._grow)

    def _grow(self, *_args: object) -> None:
        self.height = max(c.minimum_height for c in self._columns) + 2 * dp(ROW_PADDING[1])

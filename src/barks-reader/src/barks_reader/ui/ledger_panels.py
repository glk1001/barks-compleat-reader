"""The two parts of the Ledger's page: its chapters, and the sums of the one shown.

A chapter is a row with its name and how many sums it has; the one shown stays lit while
the reader is in among its sums. The sums are under the chapter's opening lines, each a
row: what the money is for, the words as lettered in a balloon, who says them and where; and at the
right the sum as it was named, over what it comes to today. Every row is a button, and the
keyboard's focus is shown on it by the app's ring. What to show is ``core.ledger``'s.

Built here and not in a kv rule, as the atlas's rows are: the sums are made as a chapter is
first shown. They are kept until the Ledger closes, since the focus goes up and down past
the same seven chapters.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_kivy_ui.scrolling import ReaderScrollView
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label

from barks_reader.core.reader_palette import theme

from .font_manager import SPEECH_FONT
from .reader_keyboard_nav import clear_focus_in_list, update_focus_in_list

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_reader.core.ledger import ChapterShown, LedgerRow

_CHAPTER_FONT_SIZE = 18  # dp
_COUNT_FONT_SIZE = 14  # dp
_CHAPTER_HEIGHT = 32  # dp
_OPENING_FONT_SIZE = 15  # dp
_OPENING_LINE_HEIGHT = 1.2
_THING_FONT_SIZE = 16  # dp
_QUOTE_FONT_SIZE = 14  # dp
_SOURCE_FONT_SIZE = 13  # dp
_SUM_FONT_SIZE = 18  # dp
_TODAY_FONT_SIZE = 15  # dp
_SUMS_COLUMN_WIDTH = 170  # dp
_ROW_PADDING = (10, 7)  # dp
_LINE_GAP = 3  # dp
# Between the rows and the scroll bar, which is drawn over the list's right edge.
_BAR_GAP = 4  # dp

_CHAPTER_FOCUS_GROUP = "ledger_chapter_focus"
_SUM_FOCUS_GROUP = "ledger_sum_focus"

_NO_COLOR = (0, 0, 0, 0)
# The balloon a quote is in: old newsprint and not the page's white, so that a screenful of
# them does not outshine the sums. The same under every theme, as a comic's is.
_BALLOON_COLOR = (0.76, 0.70, 0.58, 1.0)
_BALLOON_INK = (0.07, 0.05, 0.03, 1.0)
_BALLOON_PADDING = (9, 4)  # dp
_BALLOON_RADIUS = 9  # dp
# A space a line does not break at.
_NO_BREAK = "\u00a0"


class _Row(ButtonBehavior, BoxLayout):
    """A row that is a button, with a colored ground behind it."""

    # What the log's focus line and a GUI test's tap name the row by.
    text = StringProperty()

    def __init__(self, text: str, ground: tuple[float, ...], **kwargs: object) -> None:
        super().__init__(orientation="horizontal", size_hint_y=None, **kwargs)
        self.text = text
        # pyrefly: ignore[missing-attribute]  # Kivy sets `canvas` in Widget.__init__.
        with self.canvas.before:  # ty: ignore[missing-union-attribute]
            self._ground_color = Color(*ground)
            self._ground = Rectangle()
        self.bind(pos=self._lay_the_ground, size=self._lay_the_ground)

    def _lay_the_ground(self, *_args: object) -> None:
        self._ground.pos = self.pos
        self._ground.size = self.size


class LedgerBalloon(Label):
    """The words of a sum in a speech balloon, no wider than they need.

    In the font the speech index sets speech in.

    Args:
        quote: The words, as lettered.

    """

    def __init__(self, quote: str) -> None:
        super().__init__(
            # No dash is left alone at the start of a line.
            text=quote.replace(" —", f"{_NO_BREAK}—"),
            font_name=SPEECH_FONT,
            font_size=dp(_QUOTE_FONT_SIZE),
            color=_BALLOON_INK,
            halign="left",
            padding=(dp(_BALLOON_PADDING[0]), dp(_BALLOON_PADDING[1])),
            size_hint=(None, None),
        )
        # How wide the words are on one line, with the padding.
        self.texture_update()
        self._on_one_line = self.texture_size[0]
        # pyrefly: ignore[missing-attribute]  # Kivy sets `canvas` in Widget.__init__.
        with self.canvas.before:  # ty: ignore[missing-union-attribute]
            Color(*_BALLOON_COLOR)
            self._balloon = RoundedRectangle(radius=[dp(_BALLOON_RADIUS)])
        self.bind(pos=self._blow_up, size=self._blow_up, texture_size=self._grow)
        # Its texture is made already: words that fit on a line may never change its size.
        self._grow()

    def fit(self, _column: object, width: float) -> None:
        """Take the width the words need, or wrap them to all there is."""
        self.width = min(self._on_one_line, width)
        self.text_size = (self.width, None)

    def _grow(self, *_args: object) -> None:
        self.height = self.texture_size[1]

    def _blow_up(self, *_args: object) -> None:
        self._balloon.pos = self.pos
        self._balloon.size = self.size


class LedgerChapterRow(_Row):
    """One chapter: its name, and how many sums it has.

    Args:
        chapter: The chapter.

    """

    def __init__(self, chapter: ChapterShown) -> None:
        super().__init__(
            chapter.name, _NO_COLOR, height=dp(_CHAPTER_HEIGHT), padding=(dp(_ROW_PADDING[0]), 0)
        )
        palette = theme()
        name = _line(chapter.name, _CHAPTER_FONT_SIZE, palette.text_title, bold=True)
        count = _line(str(len(chapter.rows)), _COUNT_FONT_SIZE, palette.text_secondary)
        count.halign = "right"
        count.size_hint_x = 0.2
        self.add_widget(name)
        self.add_widget(count)

    def light(self, *, is_shown: bool) -> None:
        """Light the row while its chapter is the one shown."""
        self._ground_color.rgba = theme().accent_selection if is_shown else _NO_COLOR


class LedgerSumRow(_Row):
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
            padding=(dp(_ROW_PADDING[0]), dp(_ROW_PADDING[1])),
            spacing=dp(_ROW_PADDING[0]),
        )
        self._words = _column(
            _wrapped(
                row.thing[:1].upper() + row.thing[1:],
                _THING_FONT_SIZE,
                palette.text_title,
                bold=True,
            ),
            LedgerBalloon(row.quote),
            _wrapped(
                f"{row.speaker}  ·  {row.story}, {row.year}",
                _SOURCE_FONT_SIZE,
                palette.search_heading,
            ),
        )
        self.add_widget(self._words)
        self._columns = [self._words]
        if row.then:
            sums = [_wrapped(row.then, _SUM_FONT_SIZE, palette.text_display, bold=True)]
            if row.today:
                sums.append(_wrapped(f"{row.today} today", _TODAY_FONT_SIZE, palette.text_title))
            for each in sums:
                each.halign = "right"
            column = _column(*sums)
            column.size_hint_x = None
            column.width = dp(_SUMS_COLUMN_WIDTH)
            self.add_widget(column)
            self._columns.append(column)
        for column in self._columns:
            column.bind(minimum_height=self._grow)

    def _grow(self, *_args: object) -> None:
        self.height = max(c.minimum_height for c in self._columns) + 2 * dp(_ROW_PADDING[1])


def _column(*lines: Label) -> BoxLayout:
    """Return some wrapped texts one under another, at the top of the row."""
    column = BoxLayout(
        orientation="vertical", size_hint_y=None, spacing=dp(_LINE_GAP), pos_hint={"top": 1}
    )
    column.bind(minimum_height=column.setter("height"))
    for line in lines:
        if isinstance(line, LedgerBalloon):
            column.bind(width=line.fit)
        column.add_widget(line)
    return column


def _line(text: str, font_size: float, color: tuple[float, ...], *, bold: bool = False) -> Label:
    """Return a line of text, cut short where its cell is too narrow."""
    label = Label(
        text=text,
        font_size=dp(font_size),
        color=color,
        bold=bold,
        halign="left",
        valign="middle",
        shorten=True,
        shorten_from="right",
    )
    label.bind(size=label.setter("text_size"))
    return label


def _wrapped(text: str, font_size: float, color: tuple[float, ...], *, bold: bool = False) -> Label:
    """Return a text that wraps to the width it is given, and is as tall as it needs."""
    label = Label(
        text=text,
        font_size=dp(font_size),
        color=color,
        bold=bold,
        halign="left",
        size_hint_y=None,
        # Not Kivy's own 100 pixels: given just that width, it would never be told to wrap.
        width=0,
    )

    def wrap(*_args: object) -> None:
        label.text_size = (label.width, None)

    def grow(*_args: object) -> None:
        label.height = label.texture_size[1]

    label.bind(width=wrap, texture_size=grow)
    return label


class LedgerChaptersPanel(BoxLayout):
    """The chapters of the Ledger, one of them lit."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(
            orientation="vertical", padding=(dp(14), dp(8)), spacing=dp(2), size_hint_y=None
        )
        self.bind(minimum_height=self.setter("height"))
        for name, value in kwargs.items():
            setattr(self, name, value)
        self._rows: list[LedgerChapterRow] = []

    @property
    def rows(self) -> list[LedgerChapterRow]:
        """The chapters' rows, first to last."""
        return self._rows

    def show(self, chapters: tuple[ChapterShown, ...], on_chapter: Callable[[int], None]) -> None:
        """List the chapters.

        Args:
            chapters: The chapters.
            on_chapter: Called with a chapter's place in the list when its row is pressed.

        """
        self.clear_widgets()
        self._rows = []
        for index, chapter in enumerate(chapters):
            row = LedgerChapterRow(chapter)
            row.bind(on_release=lambda _row, index=index: on_chapter(index))
            self._rows.append(row)
            self.add_widget(row)

    def light(self, shown: int, *, has_the_keys: bool) -> None:
        """Light the chapter that is shown, with the keyboard's ring if the keys are here.

        Args:
            shown: The chapter's place in the list.
            has_the_keys: Whether the keys are on the chapters, and not in the sums or
                the bar.

        """
        for index, row in enumerate(self._rows):
            row.light(is_shown=index == shown)
        if has_the_keys:
            update_focus_in_list(self._rows, shown, _CHAPTER_FOCUS_GROUP)
        else:
            clear_focus_in_list(self._rows, _CHAPTER_FOCUS_GROUP)


class LedgerSumsPanel(BoxLayout):
    """The chapter that is shown: its opening lines, and its sums."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(orientation="vertical", padding=(dp(14), 0, dp(14), dp(8)), **kwargs)
        self._scroll = ReaderScrollView(do_scroll_x=False)
        self.add_widget(self._scroll)
        # Every chapter laid out so far, by its name.
        self._lists: dict[str, tuple[GridLayout, list[LedgerSumRow]]] = {}
        self._rows: list[LedgerSumRow] = []

    @property
    def rows(self) -> list[LedgerSumRow]:
        """The rows of the chapter shown, first to last."""
        return self._rows

    def show(self, chapter: ChapterShown, on_sum: Callable[[int], None]) -> None:
        """Show a chapter from its top, laying it out if it has not been shown yet.

        Args:
            chapter: The chapter.
            on_sum: Called with a sum's place in the chapter when its row is pressed.

        """
        self.focus_sum(None)
        if chapter.name not in self._lists:
            self._lists[chapter.name] = self._lay_out(chapter, on_sum)
        listed, self._rows = self._lists[chapter.name]
        self._scroll.clear_widgets()
        self._scroll.add_widget(listed)
        self._scroll.scroll_y = 1.0

    def clear(self) -> None:
        """Show nothing, and let every chapter's rows go."""
        self.focus_sum(None)
        self._scroll.clear_widgets()
        self._lists = {}
        self._rows = []

    def focus_sum(self, index: int | None) -> None:
        """Put the keyboard's ring on a sum's row and bring the row into view.

        Args:
            index: The sum's place in the chapter; None to take the ring off the list.

        """
        if index is None:
            clear_focus_in_list(self._rows, _SUM_FOCUS_GROUP)
            return
        update_focus_in_list(self._rows, index, _SUM_FOCUS_GROUP)
        if index == 0:
            # The opening lines come back into view with the first sum.
            self._scroll.scroll_y = 1.0
            return
        self._scroll.scroll_into_view(self._rows[index])

    def bring_into_view(self, index: int) -> None:
        """Scroll to a sum, with no ring put on it.

        Args:
            index: The sum's place in the chapter.

        """
        self._scroll.scroll_into_view(self._rows[index])

    def _lay_out(
        self, chapter: ChapterShown, on_sum: Callable[[int], None]
    ) -> tuple[GridLayout, list[LedgerSumRow]]:
        clear_of_the_bar = self._scroll.bar_width + dp(_BAR_GAP)
        listed = GridLayout(
            cols=1, size_hint_y=None, spacing=dp(3), padding=(0, dp(4), clear_of_the_bar, dp(4))
        )
        listed.bind(minimum_height=listed.setter("height"))
        opening = _wrapped(chapter.opening, _OPENING_FONT_SIZE, theme().text_secondary)
        opening.line_height = _OPENING_LINE_HEIGHT
        opening.italic = True
        opening.padding = (dp(_ROW_PADDING[0]), dp(_ROW_PADDING[1]))
        listed.add_widget(opening)
        rows: list[LedgerSumRow] = []
        for index, line in enumerate(chapter.rows):
            row = LedgerSumRow(line, index)
            row.bind(on_release=lambda _row, index=index: on_sum(index))
            rows.append(row)
            listed.add_widget(row)
        return listed, rows

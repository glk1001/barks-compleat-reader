"""The two parts of a quote book's page: its chapters, and the rows of the one shown.

A chapter is a row with its name and how many rows it has; the one shown stays lit while
the reader is in among them. They are under the chapter's opening lines. Every row is a
button, and the keyboard's focus is shown on it by the app's ring. What to show is
``core.quote_book``'s.

What a row says is its book's own, so a book makes its rows, from the parts here: the row
that is a button (`QuoteBookRow`), the words as lettered in a balloon (`QuoteBalloon`), and
texts that wrap (`wrapped_text`) one under another (`text_column`). The Ledger's are in
``ui/ledger_rows.py`` and Quotable Barks' in ``ui/quotable_rows.py``.

Built here and not in a kv rule, as the atlas's rows are: a chapter's are made as it is
first shown. They are kept until the book closes, since the focus goes up and down past
the same few chapters.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, override

from barks_kivy_ui.scrolling import ReaderScrollView
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label

from barks_reader.core.reader_palette import theme
from barks_reader.core.scroll_reveal import scroll_y_keeping_row

from .font_manager import SPEECH_FONT
from .reader_keyboard_nav import clear_focus_in_list, update_focus_in_list

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.uix.widget import Widget

    from barks_reader.core.quote_book import QuoteChapter

# Makes the widget of a book's row, given its place in the chapter, for the stripe behind it.
type MakeRow = Callable[[Any, int], QuoteBookRow]

_CHAPTER_FONT_SIZE = 18  # dp
_COUNT_FONT_SIZE = 14  # dp
_CHAPTER_HEIGHT = 32  # dp
_OPENING_FONT_SIZE = 15  # dp
_OPENING_LINE_HEIGHT = 1.2
_QUOTE_FONT_SIZE = 14  # dp
ROW_PADDING = (10, 7)  # dp
_LINE_GAP = 3  # dp
# Between the rows and the scroll bar, which is drawn over the list's right edge.
_BAR_GAP = 4  # dp

_CHAPTER_FOCUS_GROUP = "quote_chapter_focus"
_ROW_FOCUS_GROUP = "quote_row_focus"

_NO_COLOR = (0, 0, 0, 0)
_BALLOON_INK = (0.07, 0.05, 0.03, 1.0)
_BALLOON_RADIUS = 9  # dp
# A space a line does not break at.
_NO_BREAK = "\u00a0"


class QuoteBookRow(ButtonBehavior, BoxLayout):
    """A row that is a button, with a colored ground behind it.

    Args:
        text: What the log and a GUI test name the row by.
        ground: The color behind it.

    """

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


class QuoteBalloon(Label):
    """The words of a quote in a speech balloon, no wider than they need.

    In the font the speech index sets speech in.

    Args:
        quote: The words, as lettered.

    """

    # Old newsprint and not the page's white, so that a screenful of balloons does not
    # outshine the rest of the row. The same under every theme, as a comic's is.
    COLOR: ClassVar[tuple[float, float, float, float]] = (0.76, 0.70, 0.58, 1.0)
    PADDING: ClassVar[tuple[float, float]] = (9, 4)  # dp

    def __init__(self, quote: str) -> None:
        super().__init__(
            # No dash is left alone at the start of a line.
            text=quote.replace(" —", f"{_NO_BREAK}—"),
            font_name=SPEECH_FONT,
            font_size=dp(_QUOTE_FONT_SIZE),
            color=_BALLOON_INK,
            halign="left",
            padding=(dp(self.PADDING[0]), dp(self.PADDING[1])),
            size_hint=(None, None),
        )
        # How wide the words are on one line, with the padding.
        self.texture_update()
        self._on_one_line = self.texture_size[0]
        # pyrefly: ignore[missing-attribute]  # Kivy sets `canvas` in Widget.__init__.
        with self.canvas.before:  # ty: ignore[missing-union-attribute]
            Color(*self.COLOR)
            self._draw_the_ground()
        self.bind(pos=self._blow_up, size=self._blow_up, texture_size=self._grow)
        # Its texture is made already: words that fit on a line may never change its size.
        self._grow()

    def fit(self, _column: object, width: float) -> None:
        """Take the width the words need, or wrap them to all there is."""
        self.width = min(self._on_one_line, width)
        self.text_size = (self.width, None)

    def _grow(self, *_args: object) -> None:
        self.height = self.texture_size[1]

    def _draw_the_ground(self) -> None:
        """Draw what is behind the words, in its color; `_blow_up` gives it its size."""
        self._balloon: Rectangle = RoundedRectangle(radius=[dp(_BALLOON_RADIUS)])

    def _blow_up(self, *_args: object) -> None:
        self._balloon.pos = self.pos
        self._balloon.size = self.size


class QuoteChapterRow(QuoteBookRow):
    """One chapter: its name, and how many rows it has.

    Args:
        chapter: The chapter.

    """

    def __init__(self, chapter: QuoteChapter[Any]) -> None:
        super().__init__(
            chapter.name, _NO_COLOR, height=dp(_CHAPTER_HEIGHT), padding=(dp(ROW_PADDING[0]), 0)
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


def text_column(*lines: Widget) -> BoxLayout:
    """Return some wrapped texts and balloons one under another, at the top of the row.

    Args:
        lines: The texts, from `wrapped_text`, and the balloons, or whatever else takes the
            width it is given and is as tall as it needs.

    """
    column = BoxLayout(
        orientation="vertical", size_hint_y=None, spacing=dp(_LINE_GAP), pos_hint={"top": 1}
    )
    column.bind(minimum_height=column.setter("height"))
    for line in lines:
        if isinstance(line, QuoteBalloon):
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


def wrapped_text(
    text: str, font_size: float, color: tuple[float, ...], *, bold: bool = False
) -> Label:
    """Return a text that wraps to the width it is given, and is as tall as it needs.

    Args:
        text: The text.
        font_size: Its size, in dp.
        color: Its color.
        bold: Whether it is bold.

    """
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


class QuoteChaptersPanel(BoxLayout):
    """The chapters of a quote book, one of them lit."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(
            orientation="vertical", padding=(dp(14), dp(8)), spacing=dp(2), size_hint_y=None
        )
        self.bind(minimum_height=self.setter("height"))
        for name, value in kwargs.items():
            setattr(self, name, value)
        self._rows: list[QuoteChapterRow] = []

    @property
    def rows(self) -> list[QuoteChapterRow]:
        """The chapters' rows, first to last."""
        return self._rows

    def show(
        self, chapters: tuple[QuoteChapter[Any], ...], on_chapter: Callable[[int], None]
    ) -> None:
        """List the chapters.

        Args:
            chapters: The chapters.
            on_chapter: Called with a chapter's place in the list when its row is pressed.

        """
        self.clear_widgets()
        self._rows = []
        for index, chapter in enumerate(chapters):
            row = QuoteChapterRow(chapter)
            row.bind(on_release=lambda _row, index=index: on_chapter(index))
            self._rows.append(row)
            self.add_widget(row)

    def light(self, shown: int, *, has_the_keys: bool) -> None:
        """Light the chapter that is shown, with the keyboard's ring if the keys are here.

        Args:
            shown: The chapter's place in the list.
            has_the_keys: Whether the keys are on the chapters, and not in the rows or
                the bar.

        """
        for index, row in enumerate(self._rows):
            row.light(is_shown=index == shown)
        if has_the_keys:
            update_focus_in_list(self._rows, shown, _CHAPTER_FOCUS_GROUP)
        else:
            clear_focus_in_list(self._rows, _CHAPTER_FOCUS_GROUP)


class QuoteRowsPanel(BoxLayout):
    """The chapter that is shown: its opening lines, and under them its rows, which scroll."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(orientation="vertical", padding=(dp(14), 0, dp(14), dp(8)), **kwargs)
        self._scroll = ReaderScrollView(do_scroll_x=False)
        self._clear_of_the_bar = self._scroll.bar_width + dp(_BAR_GAP)
        self._opening = wrapped_text("", _OPENING_FONT_SIZE, theme().text_secondary)
        self._opening.line_height = _OPENING_LINE_HEIGHT
        self._opening.italic = True
        side, end = dp(ROW_PADDING[0]), dp(ROW_PADDING[1])
        self._opening.padding = (side, end, side + self._clear_of_the_bar, end)
        self.add_widget(self._opening)
        self.add_widget(self._scroll)
        # Every chapter laid out so far, by its name.
        self._lists: dict[str, tuple[GridLayout, list[QuoteBookRow]]] = {}
        self._rows: list[QuoteBookRow] = []
        # The row kept where it is in the view while the list is laid out, and how far its
        # top is below the view's; None once the reader has moved, or when none is kept.
        self._kept: tuple[QuoteBookRow, float] | None = None
        # After a layout, and before the frame is drawn.
        self._keep_soon = Clock.create_trigger(self._keep_the_row, -1)
        self._scroll.bind(size=self._keep_soon)

    @property
    def rows(self) -> list[QuoteBookRow]:
        """The rows of the chapter shown, first to last."""
        return self._rows

    def show(
        self, chapter: QuoteChapter[Any], make_row: MakeRow, on_row: Callable[[int], None]
    ) -> None:
        """Show a chapter from its top, laying it out if it has not been shown yet.

        Args:
            chapter: The chapter.
            make_row: Makes the widget of one of its rows.
            on_row: Called with a row's place in the chapter when it is pressed.

        """
        self.focus_row(None)
        if chapter.name not in self._lists:
            self._lists[chapter.name] = self._lay_out(chapter, make_row, on_row)
        listed, self._rows = self._lists[chapter.name]
        self._opening.text = chapter.opening
        self._scroll.clear_widgets()
        self._scroll.add_widget(listed)
        self._scroll.scroll_y = 1.0

    def clear(self) -> None:
        """Show nothing, and let every chapter's rows go."""
        self.focus_row(None)
        self._opening.text = ""
        self._scroll.clear_widgets()
        self._lists = {}
        self._rows = []

    def place_in_view(self, index: int) -> float:
        """Return how far a row's top is below the top of the view, in pixels.

        Args:
            index: The row's place in the chapter.

        """
        (listed,) = self._scroll.children
        scrolled = (1.0 - self._scroll.scroll_y) * max(0.0, listed.height - self._scroll.height)
        return listed.top - self._rows[index].top - scrolled

    def focus_row(self, index: int | None, place: float | None = None) -> None:
        """Put the keyboard's ring on a row and bring it into view.

        Args:
            index: The row's place in the chapter; None to take the ring off the list.
            place: Where in the view to show it, from `place_in_view`; None to scroll no
                further than brings it into view.

        """
        self._kept = None
        if index is None:
            clear_focus_in_list(self._rows, _ROW_FOCUS_GROUP)
            return
        update_focus_in_list(self._rows, index, _ROW_FOCUS_GROUP)
        if place is not None:
            Animation.stop_all(self._scroll, "scroll_y")
            self._kept = (self._rows[index], place)
            self._keep_soon()
            return
        if index == 0:
            # All the way up, and not only until the row is in view.
            self._scroll.scroll_y = 1.0
            return
        self._scroll.scroll_into_view(self._rows[index])

    @override
    def on_touch_down(self, touch: object) -> bool:
        """Let go of a row that is kept in its place: the reader may be about to scroll."""
        self._kept = None
        return bool(super().on_touch_down(touch))

    def _keep_the_row(self, *_args: object) -> None:
        """Scroll the list so that the row kept is at its place in the view.

        Run after each layout, and not once: a list just made gets its height, and its
        rows their places, over several. A row that was partly out of view is shown whole.
        """
        if self._kept is None:
            return
        row, place = self._kept
        (listed,) = self._scroll.children
        lowest = max(0.0, self._scroll.height - row.height)
        scroll_y = scroll_y_keeping_row(
            row_from_content_top=listed.top - row.top,
            row_from_view_top=min(max(place, 0.0), lowest),
            content_height=listed.height,
            view_height=self._scroll.height,
        )
        self._scroll.scroll_y = 1.0 if scroll_y is None else scroll_y

    def _lay_out(
        self, chapter: QuoteChapter[Any], make_row: MakeRow, on_row: Callable[[int], None]
    ) -> tuple[GridLayout, list[QuoteBookRow]]:
        listed = GridLayout(
            cols=1,
            size_hint_y=None,
            spacing=dp(3),
            padding=(0, dp(4), self._clear_of_the_bar, dp(4)),
        )
        listed.bind(minimum_height=listed.setter("height"), size=self._keep_soon)
        rows: list[QuoteBookRow] = []
        for index, line in enumerate(chapter.rows):
            row = make_row(line, index)
            row.bind(on_release=lambda _row, index=index: on_row(index))
            row.bind(pos=self._keep_soon, size=self._keep_soon)
            rows.append(row)
            listed.add_widget(row)
        return listed, rows

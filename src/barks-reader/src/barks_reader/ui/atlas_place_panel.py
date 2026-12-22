"""The part of the atlas's page under its map: the place that has the focus.

A heading (the place's name, or the region's), a line of counts, and under them a
pin's stories as rows, or a region's places as a run of names. A row is a button: a
press on it chooses its story, and the keyboard's focus is shown on it by the app's
ring. At its right end is the tree's own read mark: a disc for a story finished, half
a disc for one part read. The story's own name for the place is on the title's line, or
under it where the panel is narrow (`captions_below`). What to show is
worked out by ``core.atlas_place``; this only lays it out.

Built here and not in a kv rule, as the history screen's rows are: the rows are made
and thrown away as the focus moves from pin to pin.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_kivy_ui.scrolling import ReaderScrollView
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label

from barks_reader.core.reader_palette import theme

from .reader_keyboard_nav import clear_focus_in_list, update_focus_in_list
from .tree_view_nodes import ReadStateDot

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_reader.core.atlas_place import PlaceShown, StoryLine

_NAME_FONT_SIZE = 24  # dp
_COUNTS_FONT_SIZE = 14  # dp
_ROW_FONT_SIZE = 16  # dp
_ROW_DETAIL_FONT_SIZE = 14  # dp
_PLACES_FONT_SIZE = 15  # dp
_NAME_HEIGHT = 34  # dp
_COUNTS_HEIGHT = 22  # dp
_ROW_HEIGHT = 34  # dp
_TALL_ROW_HEIGHT = 52  # dp: a row with its caption under its title
_TALL_ROW_PADDING = 4  # dp
_YEAR_WIDTH = 56  # dp
_READ_MARK_WIDTH = 20  # dp
_CELL_PADDING = 10  # dp
_PLACES_LINE_HEIGHT = 1.35
# How much of a row's width the story's own name for the place may take.
_CAPTION_SHARE = 0.6

_STORY_FOCUS_GROUP = "atlas_story_focus"

# Between the names of a region's places.
# A space a line does not break at. A name keeps its words together, and the spaces
# before the dot between two names are these too: a line never starts with the dot.
_NO_BREAK = "\u00a0"
_PLACES_SEPARATOR = f"{_NO_BREAK}{_NO_BREAK}·  "
# Between the rows and the scroll bar, which is drawn over the list's right edge.
_BAR_GAP = 4


class AtlasStoryRow(ButtonBehavior, BoxLayout):
    """One story of the place that has the focus: the whole row is the button.

    Args:
        line: The story as the row shows it.
        row_index: Its place in the list, for the stripe behind it.
        caption_below: Whether the story's own name for the place goes under its title,
            and not beside it. A row with none is the same either way.

    """

    # The story's title: what the log's focus line and a GUI test's tap name the row by.
    text = StringProperty()

    def __init__(self, line: StoryLine, row_index: int, *, caption_below: bool = False) -> None:
        is_tall = caption_below and line.caption is not None
        height = dp(_TALL_ROW_HEIGHT if is_tall else _ROW_HEIGHT)
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=height,
            padding=(dp(_CELL_PADDING), 0),
            spacing=dp(_CELL_PADDING),
        )
        self.text = line.text
        palette = theme()
        # pyrefly: ignore[missing-attribute]  # Kivy sets `canvas` in Widget.__init__.
        with self.canvas.before:  # ty: ignore[missing-union-attribute]
            Color(*(palette.row_stripe_even if row_index % 2 == 0 else palette.row_stripe_odd))
            self._stripe = Rectangle()
        self.bind(pos=self._lay_the_stripe, size=self._lay_the_stripe)

        title = _cell(line.text, _ROW_FONT_SIZE, palette.text_title, bold=True)
        if line.caption:
            caption = _cell(f"“{line.caption}”", _ROW_DETAIL_FONT_SIZE, palette.text_secondary)
            caption.italic = True
            if is_tall:
                both = BoxLayout(orientation="vertical", padding=(0, dp(_TALL_ROW_PADDING)))
                both.add_widget(title)
                both.add_widget(caption)
                self.add_widget(both)
            else:
                caption.size_hint_x = _CAPTION_SHARE
                self.add_widget(title)
                self.add_widget(caption)
        else:
            self.add_widget(title)
        year = _cell(str(line.year), _ROW_DETAIL_FONT_SIZE, palette.text_secondary)
        year.halign = "right"
        year.size_hint_x = None
        year.width = dp(_YEAR_WIDTH)
        self.add_widget(year)
        # Drawn by the rule the tree's kv file gives the mark, which the app loads at
        # its start; nothing is drawn for an unread story.
        self.read_mark = ReadStateDot(
            state=line.read.value,
            size_hint=(None, None),
            width=dp(_READ_MARK_WIDTH),
            height=height,
        )
        self.add_widget(self.read_mark)

    def _lay_the_stripe(self, *_args: object) -> None:
        self._stripe.pos = self.pos
        self._stripe.size = self.size


def _cell(text: str, font_size: float, color: tuple[float, ...], *, bold: bool = False) -> Label:
    """Return one cell of a row: a line of text, cut short where the cell is too narrow."""
    cell = Label(
        text=text,
        font_size=dp(font_size),
        color=color,
        bold=bold,
        halign="left",
        valign="middle",
        shorten=True,
        shorten_from="right",
    )
    cell.bind(size=_fit_text_to_cell)
    return cell


def _fit_text_to_cell(cell: Label, _size: tuple[float, float]) -> None:
    cell.text_size = cell.size


class AtlasPlacePanel(BoxLayout):
    """The place that has the focus: its name, its counts, and its stories or places."""

    # Whether a story's own name for the place goes under its title and not beside it:
    # for a panel too narrow for both on a line.
    captions_below = BooleanProperty(defaultvalue=False)

    def __init__(self, **kwargs: object) -> None:
        super().__init__(orientation="vertical", padding=(dp(14), dp(8)), spacing=dp(2), **kwargs)
        palette = theme()
        self._shown: PlaceShown | None = None
        self._rows: list[AtlasStoryRow] = []
        self._on_story: Callable[[int], None] | None = None
        # The row the keyboard's ring is on, to put it back when the rows are made again.
        self._ringed: int | None = None

        self._name = _cell("", _NAME_FONT_SIZE, palette.text_display, bold=True)
        self._name.size_hint_y = None
        self._name.height = dp(_NAME_HEIGHT)
        self._counts = _cell("", _COUNTS_FONT_SIZE, palette.text_secondary)
        self._counts.size_hint_y = None
        self._counts.height = dp(_COUNTS_HEIGHT)
        self._scroll = ReaderScrollView(do_scroll_x=False)
        clear_of_the_bar = self._scroll.bar_width + dp(_BAR_GAP)
        self._list = GridLayout(
            cols=1, size_hint_y=None, spacing=dp(3), padding=(0, dp(4), clear_of_the_bar, dp(4))
        )
        self._list.bind(minimum_height=self._list.setter("height"))
        self._scroll.add_widget(self._list)
        for part in (self._name, self._counts, self._scroll):
            self.add_widget(part)
        self.bind(captions_below=self._make_the_rows_again)

    @property
    def rows(self) -> list[AtlasStoryRow]:
        """The rows of the stories shown, first to last; none for a region."""
        return self._rows

    def show(self, shown: PlaceShown, on_story: Callable[[int], None]) -> None:
        """Show a place: a pin's stories, or a region's places.

        The same place shown again is left as it is, with its rows and any ring on
        them.

        Args:
            shown: What to show.
            on_story: Called with a story's place in the list when its row is pressed.

        """
        if shown == self._shown:
            return
        self._shown = shown
        self._on_story = on_story
        self._name.text = shown.name
        self._counts.text = shown.counts
        self._clear_the_rows()
        for index, line in enumerate(shown.stories):
            row = AtlasStoryRow(line, index, caption_below=self.captions_below)
            row.bind(on_release=lambda _row, index=index: on_story(index))
            self._rows.append(row)
            self._list.add_widget(row)
        if shown.places:
            self._list.add_widget(_places(shown.places))
        self._scroll.scroll_y = 1.0

    def clear(self) -> None:
        """Show nothing."""
        self._shown = None
        self._on_story = None
        self._name.text = ""
        self._counts.text = ""
        self._clear_the_rows()

    def _clear_the_rows(self) -> None:
        clear_focus_in_list(self._rows, _STORY_FOCUS_GROUP)
        self._ringed = None
        self._list.clear_widgets()
        self._rows = []

    def _make_the_rows_again(self, *_args: object) -> None:
        """Lay the place shown out again, with the ring where it was."""
        shown, on_story, ringed = self._shown, self._on_story, self._ringed
        if shown is None or on_story is None:
            return
        self._shown = None
        self.show(shown, on_story)
        self.focus_story(ringed)

    def focus_story(self, index: int | None) -> None:
        """Put the keyboard's ring on a story's row and bring the row into view.

        Args:
            index: The story's place in the list; None to take the ring off the list.

        """
        if index is None or not 0 <= index < len(self._rows):
            clear_focus_in_list(self._rows, _STORY_FOCUS_GROUP)
            self._ringed = None
            return
        self._ringed = index
        update_focus_in_list(self._rows, index, _STORY_FOCUS_GROUP)
        self._scroll.scroll_into_view(self._rows[index])


def _places(names: tuple[str, ...]) -> Label:
    """Return a region's places as one run of names that wraps to the panel's width."""
    label = Label(
        text=_PLACES_SEPARATOR.join(name.replace(" ", _NO_BREAK) for name in names),
        font_size=dp(_PLACES_FONT_SIZE),
        color=theme().text_secondary,
        halign="left",
        valign="top",
        line_height=_PLACES_LINE_HEIGHT,
        size_hint_y=None,
    )

    def wrap(*_args: object) -> None:
        label.text_size = (label.width, None)

    def grow(*_args: object) -> None:
        label.height = label.texture_size[1]

    label.bind(width=wrap, texture_size=grow)
    return label

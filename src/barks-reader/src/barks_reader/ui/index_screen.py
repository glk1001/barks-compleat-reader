from __future__ import annotations

import string
from abc import abstractmethod
from enum import Enum, auto
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, Self, cast

from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.speech_markup import escape_markup
from barks_fantagraphics.speech_speakers import speaker_display_name
from barks_kivy_ui.scrolling import ReaderScrollView
from comic_utils.timing import Timing
from kivy.app import App
from kivy.clock import Clock, ClockEvent
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    ColorProperty,
    NumericProperty,
    ObjectProperty,
    StringProperty,
)
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.focus_cursors import GridCursor, deal_into_columns, wrapped
from barks_reader.core.image_selector import ImageInfo, caption_title
from barks_reader.core.index_text import shortened_keeping_pages
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_PAGE_DOWN,
    KEY_PAGE_UP,
    KEY_RIGHT,
    KEY_UP,
    is_escape_key,
)
from barks_reader.core.popup_frame import PopupSize
from barks_reader.core.reader_formatter import get_display_title_str
from barks_reader.core.reader_palette import theme
from barks_reader.core.speech_bubble_markup import (
    SPEAKER_LABEL_SCALE,
    format_page_speech_bubbles,
)
from barks_reader.core.speech_hits import speech_pages
from barks_reader.core.user_error_types import (
    ErrorTypes,
    TitleNotInFantaInfoError,
    get_volume_not_available_error_info,
)

from .popup_frame import PopupFrame
from .reader_keyboard_nav import (
    NavExitMixin,
    clear_focus_highlight,
    clear_focus_in_list,
    draw_focus_highlight,
)
from .tree_scroll_pinner import REVEAL_ROWS, RowScrollPinner

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from barks_fantagraphics.whoosh_search_engine import TitleInfo
    from kivy.core.image import Texture
    from kivy.graphics import Canvas

    from barks_reader.core.index_items import IndexItem

    from .panel_texture_loader import PanelTextureLoader
    from .tree_view_nodes import MainTreeViewNode
    from .user_error_handler import UserErrorHandler


INDEX_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

SAVED_NODE_STATE_FIRST_LETTER_KEY = "first_letter"

INDEX_NAV_FOCUS_GROUP = "index_nav_focus"

# The share of its range Page Up or Page Down scrolls the index, or the bubbles popup.
_PAGE_SCROLL_STEP = 0.2


def move_selection(selected: Button | None, button: Button) -> None:
    """Mark `button` selected in place of `selected`, the one that was (or none).

    The .kv file colors a letter or prefix button by its ``is_selected``.
    """
    if selected and selected != button:
        selected.is_selected = False
    button.is_selected = True


def _scroll_a_page_step(scroll_view: ScrollView, direction: int) -> None:
    """Scroll `scroll_view` a page step down (`direction` 1) or up (-1), no further than its end."""
    scroll_view.scroll_y = max(0.0, min(1.0, scroll_view.scroll_y - direction * _PAGE_SCROLL_STEP))


_THREE_COLUMNS = 3


class _IndexNavPanel(Enum):
    ALPHABET = auto()
    PREFIX = auto()
    ITEMS = auto()


class IndexMenuButton(Button):
    """A custom button for the A-Z menu, styled in the .kv file."""

    is_selected = BooleanProperty(defaultvalue=False)


class IndexPrefixButton(IndexMenuButton):
    """A prefix-bar button, styled in the .kv file.

    Separate from ``IndexMenuButton`` because it carries a range label ("sho-shy")
    rather than a single character, so it needs its own font size and stacks the
    range over two lines.

    ``text`` is therefore presentation only -- the range broken across two lines;
    ``prefix`` is the bucket key the saved node state and the term lookup use, and
    ``letter`` the alphabet button the bucket is under ("A", "0", "'"). The letter is
    carried, not read back off the prefix: a digit bucket such as "90-99" is under "0".
    """

    prefix = StringProperty("")
    letter = StringProperty("")


class IndexItemButton(Button):
    """A custom button for the index items, styled in the .kv file."""


class IndexNoItemsButton(IndexItemButton):
    """The row that says a letter has no items: an item's look, but no item.

    The keys pass it over (`IndexScreen._collect_buttons`): it was focused as the
    letter's first item, where Enter did nothing.
    """


# Where a title row's fill starts, as a share of its indent: a little ahead of its text.
_TITLE_FILL_INDENT_SHARE = 0.8


class IndexTitleItemButton(Button):
    """A row under an opened item: a title with its pages, or a tag under a tag group.

    The row draws its own fill, from a little ahead of its text to its end. A text too
    long for the row is cut short with an ellipsis, a title's page numbers kept; a
    row of markup (a tag's heading) is left for Kivy to cut, which knows its tags.
    """

    background_color_normal = ColorProperty((0, 0, 0, 0))
    background_color_down = ColorProperty((0, 0, 0, 0))
    # How far the fill runs on past the button's right edge: under a speech button there.
    fill_past_right = NumericProperty(0)
    # The row's whole text, "Title, pages": what shows is this, or its title cut short.
    full_text = StringProperty("")

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("size_hint", (1, None))
        super().__init__(**kwargs)

        self.background_normal = ""
        self.background_down = ""
        self.border = (0, 0, 0, 0)
        self.background_color = (0, 0, 0, 0)
        self.halign = "left"
        self.valign = "middle"
        self.shorten = bool(self.markup)
        self.shorten_from = "right"
        self.bind(size=self.setter("text_size"))
        self.bind(width=self._fit_text, full_text=self._fit_text)
        self._fit_text()

        # `state` matters as much as pos/size: update_canvas picks the fill from it,
        # so without this binding the pressed band never repaints.
        self.bind(pos=self.update_canvas, size=self.update_canvas, state=self.update_canvas)

    def _fit_text(self, *_args: object) -> None:
        """Show the whole text, or the title cut short with its page numbers kept."""
        full = self.full_text
        if self.markup:
            self.text = full
            return
        room = self.width - self.padding[0] - dp(4)
        # Kivy picks its text provider at import: a checker sees a name that may be None.
        assert CoreLabel is not None
        measure = CoreLabel(
            font_name=self.font_name, font_size=self.font_size, italic=self.italic, bold=self.bold
        )

        def fits(text: str) -> bool:
            return measure.get_extents(text)[0] <= room

        # A row not yet laid out has no room to fit to: its whole text, until it has.
        self.text = full if room <= 0 else shortened_keeping_pages(full, fits)

    def update_canvas(self, *_args: object) -> None:
        """Redraw the row's fill, from just ahead of the text to the row's end, for its state."""
        canvas = cast("Canvas", self.canvas)
        canvas.before.clear()
        indent = _TITLE_FILL_INDENT_SHARE * self.padding[0]
        with canvas.before:
            Color(
                *self.background_color_down
                if self.state == "down"
                else self.background_color_normal
            )
            Rectangle(
                # The row's own height and no more: the fills are translucent, so
                # where one ran into the next row's a darker line showed.
                pos=(self.x + indent, self.y),
                size=(self.width - indent + self.fill_past_right, self.height),
            )


class TitleShowSpeechButton(Button):
    """A custom button for showing speech bubbles for titles, styled in the .kv file."""


class SpeechBubblesPopup(PopupFrame):
    """The speech bubbles of a title's matching pages, on the shared frame (``ui.popup_frame``).

    One is made per screen and shown again with each title's bubbles in its body.
    """


class TextBoxWithTitleAndBorder(BoxLayout):
    """Text box with title and rectangle border."""

    def __init__(self, title: str, content: str, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.title = title
        self.content = content


def show_speech_bubbles_popup(
    popup: SpeechBubblesPopup,
    title_str: str,
    search_terms: str,
    title_speech_info: TitleInfo,
    on_page_press: Callable[[str, str], None],
    speaker: str | None = None,
    text_font_size: float | None = None,
    highlight_terms: Sequence[str] | None = None,
) -> None:
    """Build and show a speech bubbles popup for a title's matching pages.

    Args:
        popup: The popup to fill and open.
        title_str: The comic title the bubbles are from.
        search_terms: What was searched for; highlighted in the bubbles.
        title_speech_info: The title's matching pages and groups.
        on_page_press: Called with ``(title_str, comic_page)`` when a bubble is pressed;
            the page is "" for a one-pager, which has none to open at.
        speaker: The stored speaker value the results were filtered to, if
            any; named in the popup title so a thinner result set explains
            itself.
        text_font_size: The bubble lettering's font size; the speaker line is
            set a step smaller than it. None leaves the line at the same size.
        highlight_terms: The words and phrases to highlight, when a query's
            differ from ``search_terms`` (which the title still shows); None
            highlights ``search_terms``.

    """
    text_boxes = GridLayout(cols=1, size_hint_y=None, spacing=dp(30), padding=dp(30))
    text_boxes.bind(minimum_height=text_boxes.setter("height"))

    speaker_font_size = round(text_font_size * SPEAKER_LABEL_SCALE) if text_font_size else None
    for page in speech_pages(title_str, title_speech_info):
        text = format_page_speech_bubbles(
            page.info, search_terms, speaker_font_size, highlight_terms
        )
        text_box = TextBoxWithTitleAndBorder(title=page.heading, content=text)
        text_box.ids.the_text_id.bind(
            on_release=lambda _btn, bt=title_str, bp=page.page_to_goto: on_page_press(bt, bp),
        )
        text_boxes.add_widget(text_box)

    scroll_view = ReaderScrollView()
    scroll_view.add_widget(text_boxes)

    # Text, not markup: a search for "[i]" is shown, not read as a tag.
    title = f'[b][i]{escape_markup(title_str)}  \u2014  [/i]"{escape_markup(search_terms)}"[/b]'
    speaker_label = speaker_display_name(speaker) if speaker else None
    if speaker_label:
        title += f"[b]  \u2014  [/b]{escape_markup(speaker_label)}"
    popup.title = title
    popup.set_body(scroll_view)
    popup.open()


POPUP_NAV_FOCUS_GROUP = "popup_nav_focus"


class BubbleTitleShown(Protocol):
    """What a screen calls once a pressed bubble's story is on the title view."""

    def __call__(self, *, keyboard_initiated: bool) -> None:
        """Open the story's comic at the bubble's page.

        Args:
            keyboard_initiated: Whether Enter pressed the bubble, not the mouse or a touch.

        """


class PopupKeyboardNav:
    """Keyboard navigation helper for SpeechBubblesPopup.

    Handles up/down/enter/escape/page-up/page-down to navigate
    TextBoxWithTitleAndBorder entries inside the popup's ScrollView.

    The popup is the shared frame (``ui.popup_frame``), a ``ModalView``, so the main
    screen's key handler yields to it (see ``_modal_popup_is_open`` in
    ``main_screen``), and the frame takes every key while it is open. This helper is
    the frame's key handler, asked first about each: Escape closes the popup at once,
    the keys being on its list of pages rather than on its X.
    """

    def __init__(self, popup: SpeechBubblesPopup) -> None:
        self._popup = popup
        self._focused_idx: int = 0
        self._pressing_focused = False
        popup.key_handler = self.handle_key
        popup.bind(on_open=self._on_opened)
        popup.bind(on_dismiss=self._on_dismissed)

    @property
    def is_open(self) -> bool:
        """Whether the popup has the keys: on the window, and not fading out of it.

        One fading out let them go when it was dismissed. An Enter pressed in that tenth
        of a second is for the row behind, and not for the bubble the ring was on.
        """
        return self._popup.parent is not None and not self._popup.is_closing

    @property
    def is_pressing_bubble(self) -> bool:
        """Whether the bubble being pressed is pressed by Enter, not by mouse or touch.

        A bubble's press looks the same to its handler either way, and only one by the
        keys leaves a focus ring where it goes.
        """
        return self._pressing_focused

    def handle_key(self, key: int) -> bool:
        """Act on a key pressed while the popup is open.

        Args:
            key: The key's code.

        Returns:
            Whether the key was one of the popup's own (Escape, Up, Down, Enter and
            the page keys); the popup's frame deals with any other.

        """
        if is_escape_key(key):
            self._popup.dismiss()
        elif key == KEY_UP:
            self._move_focus(-1)
        elif key == KEY_DOWN:
            self._move_focus(1)
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._activate_focused()
        elif key == KEY_PAGE_UP:
            self._scroll(-1)
        elif key == KEY_PAGE_DOWN:
            self._scroll(1)
        else:
            return False
        return True

    def _on_opened(self, *_args: object) -> None:
        self._focused_idx = 0
        logger.debug(log_markers.BUBBLES_POPUP_OPENED)
        Clock.schedule_once(lambda _dt: self._draw_focus(), 0)

    def _on_dismissed(self, *_args: object) -> None:
        self._clear_focus()
        logger.debug(log_markers.BUBBLES_POPUP_DISMISSED)

    def _move_focus(self, delta: int) -> None:
        entries = self._get_entries()
        if not entries:
            return
        new_idx = max(0, min(len(entries) - 1, self._focused_idx + delta))
        if new_idx == self._focused_idx:
            return
        self._clear_focus()
        self._focused_idx = new_idx
        self._draw_focus()

    def _activate_focused(self) -> None:
        entries = self._get_entries()
        if entries and self._focused_idx < len(entries):
            self._pressing_focused = True
            try:
                # With no duration the press is over, its handler run, on return.
                entries[self._focused_idx].ids.the_text_id.trigger_action(duration=0)
            finally:
                self._pressing_focused = False

    def _draw_focus(self) -> None:
        entries = self._get_entries()
        if not entries:
            return
        self._focused_idx = min(self._focused_idx, len(entries) - 1)
        entry = entries[self._focused_idx]
        # The shared ring follows the entry's pos and size: the popup follows the
        # window, and its entries are laid out again under a ring drawn once. It goes
        # under the entry's children, so the page-number chip on its edge stays on top.
        draw_focus_highlight(entry, POPUP_NAV_FOCUS_GROUP, line_width=3, under_children=True)
        sv = self._popup.body
        if isinstance(sv, ScrollView):
            sv.scroll_to(entry)

    def _clear_focus(self) -> None:
        for entry in self._get_entries():
            clear_focus_highlight(entry, POPUP_NAV_FOCUS_GROUP)

    def _get_entries(self) -> list[TextBoxWithTitleAndBorder]:
        sv = self._popup.body
        if not sv.children:
            return []
        grid = sv.children[0]
        return list(reversed(grid.children))

    def _scroll(self, direction: int) -> None:
        sv = self._popup.body
        if isinstance(sv, ScrollView):
            _scroll_a_page_step(sv, direction)


def create_speech_bubble_popup(
    font_name: str,
) -> tuple[SpeechBubblesPopup, PopupKeyboardNav]:
    """Create a speech bubbles popup and its keyboard nav helper."""
    popup = SpeechBubblesPopup(
        title="",
        body=Widget(),  # each title's bubbles take its place
        size=PopupSize.MEDIUM,
        title_markup=True,
        title_font_name=font_name,
        close_on_outside_tap=True,  # the screen it came from is beside it
    )
    nav = PopupKeyboardNav(popup)
    return popup, nav


class Theme:
    """A central place for index-screen constants.

    The three ``*_SELECTED`` selection bands are pulled from the active palette's
    ``accent_selection`` at construction time. ``Theme()`` is built in
    ``IndexScreen.__init__`` (after ``set_active_theme``), so reading ``theme()``
    here is lazy enough; binding it at import time would freeze the default
    palette. The menu/item bands stay translucent so the black index text over
    the light "paper" surface remains legible.
    """

    ROW_HEIGHT = dp(25)
    INDEX_ITEM_LEFT_PAD = dp(20)
    SUB_ITEM_INDENT_STEP = dp(20)

    MENU_TEXT = (0, 0, 0, 1)
    MENU_BG = (0, 0, 0, 0)

    ITEM_TEXT = (0, 0, 0, 1)
    ITEM_BG = (0, 0, 0, 0)

    TITLE_TEXT = (0, 0, 0, 1)

    def __init__(self) -> None:
        r, g, b, _a = theme().accent_selection
        # Faint accent tint behind unselected title rows on the light "paper"
        # index (was a fixed programmer-blue).
        self.TITLE_BG = (r, g, b, 0.1)
        self.MENU_BG_SELECTED = (r, g, b, 0.5)
        self.ITEM_BG_SELECTED = (r, g, b, 0.5)
        # The keyboard-focused item wears this fill *plus* the gold ring. Kept
        # light (low alpha) so plenty of the paper shows through and the black
        # index text stays crisp; the ring supplies the strong edge.
        self.ITEM_BG_FOCUS = (r, g, b, 0.45)
        self.TITLE_BG_SELECTED = theme().accent_selection


# noinspection PyAbstractClass
class IndexScreen(NavExitMixin, FloatLayout):
    # A press made by the keys, from `_activate_focused_item`: a press made otherwise (the
    # mouse) moves the keyboard focus to the item pressed first. A class default: a screen
    # built bare, without __init__, presses items too.
    _pressing_focused_item: bool = False
    _nav_active: bool = False  # the keyboard focus state a bare screen starts from
    _sub_items_event: ClockEvent | None = None  # the expansion awaiting the next frame

    index_theme = ObjectProperty()
    _selected_letter_button = ObjectProperty(None, allownone=True)
    num_columns = NumericProperty(2)
    # The <IndexScreen> kv rule binds all three, so they belong to the base class
    # even though only subclasses set them.
    is_visible = BooleanProperty(defaultvalue=False)
    image_texture = ObjectProperty(allownone=True)
    current_title_str = StringProperty()
    # Opt-in prefix bar above the items grid (the word index only).
    has_prefix_bar = BooleanProperty(defaultvalue=False)
    # The vertical extent the items grid may occupy, bound in the .kv rule. Named
    # edges rather than one expression inside the ScrollView, because where the top
    # sits depends on whether the prefix bar is there.
    items_area_top = NumericProperty()
    items_area_bottom = NumericProperty()

    # How often the background image rotates. Subclasses override.
    index_image_change_seconds: float = 5

    # Supplied by each subclass's __init__; declared here for the shared background
    # image machinery. Not assigned in this constructor -- the screen test fixtures
    # patch IndexScreen.__init__ out entirely and inject collaborators afterwards.
    _texture_loader: PanelTextureLoader

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)

        self.index_theme = Theme()
        App.get_running_app().index_theme = self.index_theme  # Make theme accessible globally in kv

        self._current_image_info: ImageInfo | None = None
        self._index_image_change_event = None
        self._user_error_handler: UserErrorHandler | None = None
        self.on_goto_background_title_func: Callable[[ImageInfo], object] | None = None
        # Returns whether the title view now shows the title.
        self.on_goto_title: Callable[[ImageInfo, str, tuple[str, ...]], bool] | None = None
        # Called once the story of a pressed speech bubble is on the title view, with the
        # bubble's page offered: the main screen opens its comic there.
        self.on_bubble_title_shown: BubbleTitleShown | None = None

        self.treeview_index_node: MainTreeViewNode | None = None

        self._alphabet_buttons: dict[str, Button] = {}
        self._open_tag_button: Button | None = None
        self._open_tag_item: IndexItem | None = None  # the item `_open_tag_button` shows
        self._open_tag_widgets: list[Widget] = []
        self._row_pinner: RowScrollPinner | None = None  # made on the first press

        # Keyboard navigation state
        self._nav_active: bool = False
        self._nav_panel: _IndexNavPanel = _IndexNavPanel.ALPHABET
        self._nav_focused_letter_idx: int = 0
        self._nav_focused_col: int = 0
        self._nav_focused_item_idx: int = 0
        self._nav_on_exit_request: Callable[[], None] | None = None
        self._grid_version: int = 0  # Incremented on every items grid repopulation.
        self._nav_saved_grid_version: int = -1  # Version when ITEMS nav state was last saved.
        self._nav_focused_btn: Button | None = None  # Button ref for robust position restore.
        self._nav_filled_item_btn: Button | None = None  # Item currently wearing the focus fill.
        self._sub_items_pending: bool = False  # An expansion's sub-items await the next frame.
        # The focus to resync once they are in: the item pressed, and the column's count.
        self._pending_focus_resync: tuple[Button, int] | None = None
        # The item an action hands the keyboard focus to, in place of the one pressed:
        # a cross-reference's target, on the letter page it switched to.
        self._focus_handoff: Button | None = None

    def on_goto_background_title(self) -> None:
        """Go to the title the background image is from, if an image is on show."""
        assert self.on_goto_background_title_func is not None
        if not self._current_image_info:
            return
        self.on_goto_background_title_func(self._current_image_info)

    def _handle_title(self, button: Button, item: IndexItem) -> None:
        assert isinstance(item.id, Titles)
        logger.info(f'Handling title: "{item.id.name}".')
        image_info = ImageInfo(from_title=item.id, filename=None)

        def set_background_color_to_selected() -> None:
            button.background_color = self.index_theme.ITEM_BG_SELECTED

        def goto_title() -> None:
            self._goto_title_or_notice(image_info, item.page_to_goto, item.tagged_pages)

        def reset_background_color() -> None:
            # A row the keys are still on (the title did not open) keeps its focus fill.
            is_focused = button is self._nav_filled_item_btn
            theme = self.index_theme
            button.background_color = theme.ITEM_BG_FOCUS if is_focused else theme.ITEM_BG

        Clock.schedule_once(lambda _dt: set_background_color_to_selected(), 0)
        Clock.schedule_once(lambda _dt: goto_title(), 0.01)
        Clock.schedule_once(lambda _dt: reset_background_color(), 0.1)

    # --- Keyboard navigation public API ---

    def enter_nav_focus(self, on_exit_request: Callable) -> None:
        """Enter keyboard navigation mode. on_exit_request is called when the user exits.

        Logs once the focus is drawn, which is when the screen takes its first key.
        """
        self._nav_on_exit_request = on_exit_request
        self._nav_active = True
        if not self._restore_item_focus():
            self._nav_panel = _IndexNavPanel.ALPHABET
            # Start focus on the currently selected letter.
            if self._selected_letter_button:
                letter = self._selected_letter_button.text
                if letter in self._letter_order:
                    self._nav_focused_letter_idx = self._letter_order.index(letter)
            self._draw_letter_focus()
        logger.debug(log_markers.INDEX_ENTERED_NAV)

    def _restore_item_focus(self) -> bool:
        """Put focus back on the item it left, if the grid is unchanged since; else False."""
        if not (
            self._nav_panel == _IndexNavPanel.ITEMS
            and self._nav_saved_grid_version == self._grid_version
            and self._nav_focused_btn is not None
        ):
            return False
        # Search all columns for the saved button to guard against a stale _nav_focused_col.
        found = self._find_item(self._nav_focused_btn)
        if found is None:
            return False
        self._nav_focused_col, self._nav_focused_item_idx = found
        self._draw_item_focus()
        return True

    def _find_item(self, btn: Button | None) -> tuple[int, int] | None:
        """Return the column `btn` is in and its place there, or None when in none."""
        if btn is None:
            return None
        for col_idx in range(self.num_columns):
            col_buttons = self._get_col_buttons(col_idx)
            if btn in col_buttons:
                return col_idx, col_buttons.index(btn)
        return None

    def exit_nav_focus(self) -> None:
        """Exit keyboard navigation mode and clear all highlights."""
        if not self._nav_active:
            return
        self._nav_active = False
        self._nav_on_exit_request = None
        self._clear_letter_focus()
        self._clear_all_item_focus()

    def handle_key(self, key: int) -> bool:
        """Handle a key press. Returns True if consumed, False to propagate."""
        if not self._nav_active:
            return False
        return self._handle_panel_key(self._nav_panel, key)

    def _handle_panel_key(self, panel: _IndexNavPanel, key: int) -> bool:
        """Dispatch a key to the focused panel's handler.

        Subclasses with an extra panel (the word index's prefix bar) extend this
        rather than intercepting ``handle_key``.
        """
        if panel is _IndexNavPanel.ALPHABET:
            return self._handle_alphabet_key(key)
        return self._handle_items_key(key)

    # --- Alphabet panel navigation ---

    def _handle_alphabet_key(self, key: int) -> bool:
        if key == KEY_UP:
            self._move_letter_focus(-1)
        elif key == KEY_DOWN:
            self._move_letter_focus(1)
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._select_focused_letter()
        elif key == KEY_RIGHT:
            self._on_right_from_alphabet()
        elif is_escape_key(key):
            self._request_nav_exit()
        else:
            return False
        return True

    def _move_letter_focus(self, delta: int) -> None:
        self._clear_letter_focus()
        self._nav_focused_letter_idx = wrapped(
            self._nav_focused_letter_idx, delta, len(self._letter_order)
        )
        if not self._select_focused_letter():
            self._draw_letter_focus()

    def _select_focused_letter(self) -> bool:
        """Press the focused letter; True when the press drew the focus on it.

        `on_letter_press` moves the focus to the letter pressed while the keys own the
        screen: drawn again here, each key logged its focus line twice.
        """
        letter = self._letter_order[self._nav_focused_letter_idx]
        button = self._alphabet_buttons.get(letter)
        if button is None:
            return False
        self.on_letter_press(button)
        return self._nav_active and not self._pressing_focused_item

    def _enter_items_panel(self) -> None:
        col_buttons = self._get_col_buttons(0)
        if not col_buttons:
            return
        self._clear_letter_focus()
        self._nav_panel = _IndexNavPanel.ITEMS
        self._nav_focused_col = 0
        self._nav_focused_item_idx = 0
        self._draw_item_focus()

    def _on_right_from_alphabet(self) -> None:
        self._enter_items_panel()

    def _on_back_from_items(self) -> None:
        self._enter_alphabet_panel()

    def _on_up_from_first_item(self) -> None:
        """Up from the top row goes to what sits above the items: the A-Z menu.

        The Words index puts its prefix bar in between and lands there instead.
        """
        self._clear_all_item_focus()
        self._enter_alphabet_panel()

    # --- Items panel navigation ---

    def _handle_items_key(self, key: int) -> bool:
        if key == KEY_UP:
            self._handle_items_up()
        elif key == KEY_DOWN:
            self._handle_items_down()
        elif key == KEY_RIGHT:
            self._move_col_focus(1)
        elif key == KEY_LEFT:
            if self._nav_focused_col == 0:
                self._on_back_from_items()
            else:
                self._move_col_focus(-1)
        elif is_escape_key(key):
            self._on_back_from_items()
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._activate_focused_item()
        elif key == KEY_PAGE_UP:
            self._scroll_page(-1)
        elif key == KEY_PAGE_DOWN:
            self._scroll_page(1)
        else:
            return False
        return True

    def _handle_items_up(self) -> None:
        cursor = self._grid_cursor().up(self._col_len)
        if cursor is None:
            self._on_up_from_first_item()
            return
        self._focus_cursor(cursor)

    def _handle_items_down(self) -> None:
        cursor = self._grid_cursor().down(self.num_columns, self._col_len)
        if cursor is not None:
            self._focus_cursor(cursor)

    def _move_col_focus(self, delta: int) -> None:
        cursor = self._grid_cursor().sideways(delta, self.num_columns, self._col_len)
        if cursor is not None:
            self._focus_cursor(cursor)

    def _grid_cursor(self) -> GridCursor:
        return GridCursor(self._nav_focused_col, self._nav_focused_item_idx)

    def _col_len(self, col_idx: int) -> int:
        return len(self._get_col_buttons(col_idx))

    def _focus_cursor(self, cursor: GridCursor) -> None:
        """Move the focus ring to `cursor`; nothing to do when it is there already."""
        if cursor == self._grid_cursor():
            return
        self._clear_all_item_focus()
        self._nav_focused_col, self._nav_focused_item_idx = cursor.col, cursor.idx
        self._draw_item_focus()

    def _activate_focused_item(self) -> None:
        col_buttons = self._get_col_buttons(self._nav_focused_col)
        if not col_buttons or self._nav_focused_item_idx >= len(col_buttons):
            return
        btn = col_buttons[self._nav_focused_item_idx]
        self._pending_focus_resync = None
        self._focus_handoff = None
        self._pressing_focused_item = True
        try:
            btn.trigger_action(duration=0)
        finally:
            self._pressing_focused_item = False
        if self._focus_handoff is not None:
            btn, self._focus_handoff = self._focus_handoff, None
        # Re-sync focus after items may have been added/removed by the action.
        # duration=0 fires on_release synchronously: a collapse is done by now, and an
        # expansion has scheduled its sub-items (_schedule_sub_items) for the next frame.
        # Capture count AFTER trigger_action, which synchronously removes old sub-items
        # but before async addition of new ones, so the comparison detects the expansion.
        post_action_count = len(self._get_col_buttons(self._nav_focused_col))
        if self._sub_items_pending:
            # Moved as they go in. A fixed delay raced that frame: on a slow one it
            # ran first, and left the focus on the parent instead of its first item.
            self._pending_focus_resync = (btn, post_action_count)
        else:
            self._resync_item_focus(btn, post_action_count)

    def _place_focus_on(self, btn: Button) -> bool:
        """Put the keyboard focus on `btn`, an item in one of the columns; False if in none."""
        found = self._find_item(btn)
        if found is None:
            return False
        self._clear_letter_focus()
        self._clear_all_item_focus()
        self._nav_panel = _IndexNavPanel.ITEMS
        self._nav_focused_col, self._nav_focused_item_idx = found
        return True

    def _hand_focus_to(self, btn: Button) -> None:
        """Have the keyboard focus follow the action being taken to `btn`, in any column."""
        if not self._nav_active:
            return
        found = self._find_item(btn)
        if found is not None:
            self._nav_focused_col = found[0]
            self._focus_handoff = btn

    def _schedule_sub_items(self, add_sub_items: Callable[[float], None]) -> None:
        """Add an expansion's sub-items on the next frame, then resync any focus waiting on them.

        Args:
            add_sub_items: Inserts the sub-item widgets; a Clock callback.

        """
        # One expansion at a time: a second press before the frame replaces the first's.
        if self._sub_items_event is not None:
            self._sub_items_event.cancel()
        self._sub_items_pending = True
        button = self._open_tag_button

        def add(dt: float) -> None:
            self._sub_items_pending = False
            self._sub_items_event = None
            if button is None or self._open_tag_button is not button or button.parent is None:
                # The grid moved on in the frame between (a letter press): nothing to open.
                self._pending_focus_resync = None
                return
            add_sub_items(dt)
            if self._pending_focus_resync is not None:
                btn, old_count = self._pending_focus_resync
                self._pending_focus_resync = None
                self._resync_item_focus(btn, old_count)

        self._sub_items_event = Clock.schedule_once(add, 0)

    def _resync_item_focus(self, btn: Button, old_count: int) -> None:
        if not self._nav_active or self._nav_panel != _IndexNavPanel.ITEMS:
            return
        col_buttons = self._get_col_buttons(self._nav_focused_col)
        # Where btn is now (it may have shifted with the synchronous removal of earlier
        # sub-items), or None once it is gone.
        btn_idx = col_buttons.index(btn) if btn in col_buttons else None
        cursor = self._grid_cursor().resync(btn_idx, old_count, len(col_buttons))
        self._nav_focused_item_idx = cursor.idx
        self._clear_all_item_focus()
        # No scroll of its own: the pin holds the pressed row, and glides the first rows
        # opened under it into view; a scroll's animation would write over both.
        self._draw_item_focus(scroll=False)

    def _scroll_page(self, direction: int) -> None:
        _scroll_a_page_step(self.ids.index_scroll_view, direction)

    def _enter_alphabet_panel(self) -> None:
        self._clear_all_item_focus()
        self._nav_panel = _IndexNavPanel.ALPHABET
        self._draw_letter_focus()

    # --- Focus drawing helpers ---

    def _draw_letter_focus(self) -> None:
        letter = self._letter_order[self._nav_focused_letter_idx]
        btn = self._alphabet_buttons.get(letter)
        if btn:
            draw_focus_highlight(btn, INDEX_NAV_FOCUS_GROUP)

    def _clear_letter_focus(self) -> None:
        clear_focus_in_list(self._alphabet_buttons.values(), INDEX_NAV_FOCUS_GROUP)

    def _draw_item_focus(self, *, scroll: bool = True) -> None:
        col_buttons = self._get_col_buttons(self._nav_focused_col)
        if not col_buttons:
            return
        self._nav_focused_item_idx = min(self._nav_focused_item_idx, len(col_buttons) - 1)
        btn = col_buttons[self._nav_focused_item_idx]
        self._nav_focused_btn = btn
        draw_focus_highlight(btn, INDEX_NAV_FOCUS_GROUP)
        self._set_item_fill(btn)
        if scroll:
            self.ids.index_scroll_view.scroll_into_view(btn)
        self._nav_saved_grid_version = self._grid_version

    def _set_item_fill(self, btn: Button) -> None:
        """Fill the keyboard-focused item with the selection band (clearing any prior)."""
        self._clear_item_fill()
        btn.background_color = self.index_theme.ITEM_BG_FOCUS
        self._nav_filled_item_btn = btn

    def _clear_item_fill(self) -> None:
        """Restore the previously filled item's transparent background, if any."""
        if self._nav_filled_item_btn is not None:
            self._nav_filled_item_btn.background_color = self.index_theme.ITEM_BG
            self._nav_filled_item_btn = None

    def _clear_all_item_focus(self) -> None:
        self._clear_item_fill()
        for layout in self._get_col_layouts():
            self._clear_layout_focus(layout)

    def _clear_layout_focus(self, widget: Widget) -> None:
        clear_focus_highlight(widget, INDEX_NAV_FOCUS_GROUP)
        for child in widget.children:
            self._clear_layout_focus(child)

    # --- Column button helpers ---

    def _get_col_buttons(self, col_idx: int) -> list[Button]:
        layout = self._get_col_layout(col_idx)
        result: list[Button] = []
        self._collect_buttons(layout, result)
        return result

    def _split_items(self, items: list[IndexItem]) -> list[list[IndexItem]]:
        """Deal items into this screen's columns (`deal_into_columns`)."""
        return deal_into_columns(items, self.num_columns)

    def _get_col_layouts(self) -> list[Widget]:
        """Return the item columns, left to right.

        The kv rule always defines three; the middle one is collapsed to zero width
        and disabled in 2-column mode, so it is simply left out here.
        """
        if self.num_columns == _THREE_COLUMNS:
            return [
                self.ids.left_column_layout,
                self.ids.middle_column_layout,
                self.ids.right_column_layout,
            ]
        return [self.ids.left_column_layout, self.ids.right_column_layout]

    def _get_col_layout(self, col_idx: int) -> Widget:
        return self._get_col_layouts()[col_idx]

    def _collect_buttons(self, widget: Widget, result: list[Button]) -> None:
        for child in reversed(widget.children):
            if isinstance(child, IndexNoItemsButton):
                continue
            if isinstance(child, Button):
                result.append(child)
            else:
                self._collect_buttons(child, result)

    def _populate_alphabet_menu(self) -> None:
        """Create the A-Z buttons and add them to the GridLayout."""
        timing = Timing()

        alphabet_side_layout: GridLayout = self.ids.alphabet_side_layout
        for letter in self._get_alphabet_letters():
            button = IndexMenuButton(text=letter)
            button.bind(on_release=self.on_letter_press)
            self._alphabet_buttons[letter] = button
            alphabet_side_layout.add_widget(button)

        logger.debug(f"Created A-Z index buttons in {timing.get_elapsed_time_with_unit()}.")

    def _get_alphabet_letters(self) -> str:
        """Return the characters to display in the side alphabet menu.

        Subclasses can override this to restrict the menu (e.g. A-Z only).
        """
        return "0" + "'" + string.ascii_uppercase

    @property
    def _letter_order(self) -> str:
        """The keyboard-navigation order of the side alphabet menu.

        Derived from ``_get_alphabet_letters`` so it always matches the buttons that
        actually exist. A fixed module-level order would wrap onto letters a subclass
        never created (e.g. the entity indexes are A-Z only).
        """
        return self._get_alphabet_letters()

    def update_background_image(self) -> None:
        """Show a fresh background image now, for the action bar's Change Pics button.

        An index that has not yet shown a letter has no background to change.
        """
        if self._selected_letter_button is not None:
            logger.debug(log_markers.INDEX_BACKGROUND_CHANGE_ASKED)
            self._new_index_image()

    def _new_index_image(self) -> None:
        """Show a fresh background image and restart the rotation timer."""
        self._reset_background_image_caches()
        self._cancel_index_image_change_events()

        self._next_background_image()

        self._index_image_change_event = Clock.schedule_interval(
            lambda _dt: self._next_background_image(), self.index_image_change_seconds
        )

    def _goto_title_or_notice(
        self, image_info: ImageInfo, page_to_goto: str, pages: tuple[str, ...]
    ) -> bool:
        """Go to the title, or say its volume is not available; return whether it shows.

        The indexes list every Barks title, some in no Fantagraphics volume. Every goto
        from an index comes through here: uncaught on the Kivy clock, the error ends
        the app.
        """
        assert self.on_goto_title is not None
        try:
            return self.on_goto_title(image_info, page_to_goto, pages)
        except TitleNotInFantaInfoError as e:
            logger.warning(e)  # no volume holds it: a fact of the data, not a fault
            assert self._user_error_handler is not None
            self._user_error_handler.handle_error(
                ErrorTypes.ArchiveVolumeNotAvailable,
                get_volume_not_available_error_info(image_info),
            )
            return False

    def _reset_background_image_caches(self) -> None:
        """Drop any per-letter caches feeding the background image. Optional hook."""

    @abstractmethod
    def _next_background_image(self) -> None:
        """Pick the next background image and hand it to ``_set_background_image``."""

    def _set_background_image(self, image_info: ImageInfo) -> None:
        """Load ``image_info`` as the background and label it with its title."""
        if image_info.filename is None:
            self._show_background_image(image_info, None)
            return

        timing = Timing()

        def on_ready(tex: Texture | None, err: Exception | None) -> None:
            if err:
                # Raised here, on the Kivy clock, one bad panel file would end the app.
                # The index keeps the background it has.
                logger.error(
                    log_markers.IMAGE_LOAD_FAILED.format(filename=image_info.filename, error=err)
                )
                return

            self._show_background_image(image_info, tex)
            logger.debug(f"Time taken to set index image: {timing.get_elapsed_time_with_unit()}.")

        self._texture_loader.load_texture(image_info.filename, on_ready)

    def _show_background_image(self, image_info: ImageInfo, texture: Texture | None) -> None:
        """Show the image with its caption and goto target, all three at once.

        Set as the load starts, the caption and the goto button named the new story
        over the old picture for as long as the decode took.
        """
        # The selector's stand-in is of a story the index did not ask for: shown, but
        # not captioned or offered as somewhere to go.
        title = caption_title(image_info)
        if title is None:
            self._current_image_info = None
            self.current_title_str = ""
        else:
            self._current_image_info = image_info
            self.current_title_str = self._get_background_title_str(title)
        self.image_texture = texture
        filename = "none" if image_info.filename is None else image_info.filename.name
        logger.debug(log_markers.INDEX_BACKGROUND_SHOWN.format(filename=filename))

    def _get_background_title_str(self, title: Titles) -> str:
        """Return the caption for the current background image."""
        return get_display_title_str(title)

    @abstractmethod
    def _create_index_button(self, item: Any) -> IndexItemButton:  # noqa: ANN401
        """Return the button that shows ``item`` in the grid."""

    @abstractmethod
    def _index_item_font(self) -> tuple[str, float]:
        """Return the font name and size of this index's item rows."""

    def _get_no_items_button(self, letter: str) -> IndexNoItemsButton:
        """Return the placeholder button shown when a letter has no items."""
        font_name, font_size = self._index_item_font()
        return IndexNoItemsButton(
            text=f"*** No index items for '{letter}' ***",
            color=self.index_theme.MENU_TEXT,
            font_name=font_name,
            font_size=font_size,
        )

    def _cancel_index_image_change_events(self) -> None:
        if self._index_image_change_event:
            self._index_image_change_event.cancel()
            self._index_image_change_event = None

    @abstractmethod
    def _get_items_for_letter(self, first_letter: str) -> list[IndexItem]:
        """Return the items listed under ``first_letter``."""

    @abstractmethod
    def _populate_index_for_letter(self, first_letter: str) -> None:
        """Fill the grid (and any prefix bar) for ``first_letter``."""

    def on_letter_press(self, button: Button) -> None:
        """Handle a letter button press and display the corresponding index items."""
        first_letter = button.text
        logger.debug(f"Letter '{first_letter}' pressed.")
        assert self.treeview_index_node is not None
        self.treeview_index_node.saved_state[SAVED_NODE_STATE_FIRST_LETTER_KEY] = first_letter

        move_selection(self._selected_letter_button, button)
        self._selected_letter_button = button

        self._populate_index_for_letter(first_letter)
        if first_letter not in self._letter_order:
            return
        # Whoever pressed it, the letters' focus is on the letter shown: an item pressed
        # by the keys that shows another page (a cross-reference) left it on the old
        # letter, where Left from the items then drew the ring.
        self._nav_focused_letter_idx = self._letter_order.index(first_letter)
        if self._nav_active and not self._pressing_focused_item:
            # The focus follows a mouse press on a letter: the next key goes on from it.
            self._clear_all_item_focus()
            self._clear_letter_focus()
            self._nav_panel = _IndexNavPanel.ALPHABET
            self._draw_letter_focus()

    def _populate_index_grid(self, letter: str) -> None:
        """Fill the columns with ``letter``'s items, in place of whatever they showed.

        Nothing is open in a grid just filled: the open entries' rows went with the
        old one, and an expansion still waiting on its frame finds its row gone.
        """
        self._grid_version += 1
        self._open_tag_widgets.clear()
        self._open_tag_button = None
        self._open_tag_item = None
        timing = Timing()

        self._new_index_image()

        left_index_column: BoxLayout = self.ids.left_column_layout
        middle_index_column: BoxLayout = self.ids.middle_column_layout
        right_index_column: BoxLayout = self.ids.right_column_layout
        left_index_column.clear_widgets()
        middle_index_column.clear_widgets()
        right_index_column.clear_widgets()

        items_for_letter = self._get_items_for_letter(letter)
        if not items_for_letter:
            left_index_column.add_widget(self._get_no_items_button(letter))
            logger.debug(log_markers.INDEX_LETTER_EMPTY.format(letter=letter))
            return

        for column, column_items in zip(
            self._get_col_layouts(), self._split_items(items_for_letter), strict=True
        ):
            for item in column_items:
                column.add_widget(self._create_index_button(item))

        self.ids.index_scroll_view.scroll_y = 1

        logger.debug(
            log_markers.INDEX_LETTER_POPULATED.format(
                letter=letter, elapsed=timing.get_elapsed_time_with_unit()
            )
        )

    def on_is_visible(self, _instance: Self, value: bool) -> None:
        """Show the index as it becomes visible; stop its backgrounds as it is hidden.

        First shown, the letter it was left on is pressed (the tree node's saved
        state), or 'A'; shown again, only the background image is changed.
        """
        if not value:
            self._cancel_index_image_change_events()
            return

        if self._selected_letter_button:
            # The index has already been shown, just change the index image.
            self._new_index_image()
        else:
            # Which 'first_letter' to show first.
            assert self.treeview_index_node is not None
            if SAVED_NODE_STATE_FIRST_LETTER_KEY not in self.treeview_index_node.saved_state:
                first_letter = "A"
            else:
                first_letter = self.treeview_index_node.saved_state[
                    SAVED_NODE_STATE_FIRST_LETTER_KEY
                ]

            if first_letter not in self._alphabet_buttons:
                # A saved state from another index, or a hand-edited one.
                logger.warning(
                    f"No '{first_letter}' in this index's alphabet: showing 'A' instead."
                )
                first_letter = "A"

            self.on_letter_press(self._alphabet_buttons[first_letter])

    def _handle_collapse(self, level_of_click: int) -> None:
        # When collapsing a parent, close it and all its children.
        self._close_open_widgets_from(level_of_click)

    def _close_open_widgets_from(self, level: int) -> None:
        """Take the open containers at `level` and deeper out of the grid."""
        for widget in self._open_tag_widgets[level:]:
            if widget.parent:
                widget.parent.remove_widget(widget)
        del self._open_tag_widgets[level:]

    def _handle_expand_or_switch(self, button: Button) -> None:
        level_of_click = self._get_level_of_click_for_expand_or_switch(button)

        # Determine slice index for cleanup based on click type
        slice_index = (
            0  # Top-level switch (e.g., Africa -> Asia). Close everything.
            if level_of_click == -1
            else (
                level_of_click + 1
            )  # Drill-down or lateral move. Close lists at the same or deeper level.
        )

        self._close_open_widgets_from(slice_index)

    def _on_index_item_press(self, button: Button, item: IndexItem) -> None:
        """Handle a press on an individual index item."""
        if self._nav_active and not self._pressing_focused_item and self._place_focus_on(button):
            # The focus follows a mouse press: pressed again as the keys press, the
            # focus is brought back in step after the item opens or closes, and the next key
            # goes on from the item pressed, not from where the ring was left.
            self._activate_focused_item()
            return
        logger.info(log_markers.INDEX_ITEM_PRESSED.format(item=item))

        if self._handle_terminal_item(button, item):
            return

        # --- State Machine for Cleanup and Expansion ---
        is_collapse, level_of_click = self._get_level_of_click_for_collapse(button)
        if is_collapse:
            logger.debug("Action: Collapse")
            self._pin_row(
                button,
                item,
                expanding=False,
                action=lambda: self._handle_collapse(level_of_click),
            )
            return

        # --- This is an Expand action (top-level, drill-down, or lateral) ---
        logger.debug("Action: Expand/Switch")

        def expand() -> None:
            self._handle_expand_or_switch(button)
            self._handle_item_expansion(button, item)

        self._pin_row(button, item, expanding=True, action=expand)

    def _pin_row(
        self, button: Button, item: IndexItem, *, expanding: bool, action: Callable[[], None]
    ) -> None:
        """Run `action`, which opens or closes the rows under `button`, with its row held still.

        The rows open or close under the row on the frames after the press (the
        sub-items go in on the next frame, the speech indexes' spacers after), and Kivy
        keeps the scroll position as a share of the content's height: without the hold,
        every row moved, the pressed one too. Opened near the bottom of the view, the
        first rows then glide into it, the pressed row kept in view, as the tree view's do.
        """
        if self._row_pinner is None:
            self._row_pinner = RowScrollPinner(
                get_scroll_view=lambda: self.ids.index_scroll_view, on_settled=lambda: None
            )
        self._row_pinner.pin_row(
            button,
            populate=action,
            expanding=expanding,
            is_open=lambda: self._sub_items_pending or self._is_open_owner(button),
            first_rows=lambda: self._first_sub_item_rows(button, REVEAL_ROWS),
            name=item.display_text,
            revealed_marker=log_markers.INDEX_SUB_ITEMS_REVEALED,
        )

    def _open_level_of(self, button: Button) -> int | None:
        """Return the level of the open container of `button`'s sub-items; None when it has none.

        The containers are kept outermost first, each tagged with the button it opened under.
        """
        for level, container in enumerate(self._open_tag_widgets):
            if getattr(container, "owner_button", None) is button:
                return level
        return None

    def _is_open_owner(self, button: Button) -> bool:
        """Return whether `button` has sub-items open under it."""
        return self._open_level_of(button) is not None

    def _first_sub_item_rows(self, button: Button, count: int) -> list[Widget]:
        """Return the first `count` rows open under `button`, as the index shows them.

        The sub-items sit in a layout tagged with its owner, a row to a child (a title's
        button, or in the speech indexes a row holding it and its speech button); its
        children are kept last-added-first.
        """
        level = self._open_level_of(button)
        if level is None:
            return []
        return list(reversed(self._open_tag_widgets[level].children))[:count]

    def _handle_terminal_item(self, button: Button, item: IndexItem) -> bool:
        """Handle an item that has no sub-items. Return True if it was handled."""
        del button, item
        return False

    @abstractmethod
    def _handle_item_expansion(self, button: Button, item: IndexItem) -> None:
        """Expand an item into its sub-items below ``button`` (see `_open_sub_items`)."""

    def _open_sub_items(self, button: Button, item: IndexItem) -> None:
        """Open `item`'s sub-items under `button`, its row: built and put in on the next frame."""
        self._open_tag_button = button
        self._open_tag_item = item
        self._schedule_sub_items(self._add_sub_items)

    def _add_sub_items(self, _dt: float) -> None:
        """Build the open item's sub-items and put them in under its row."""
        item = self._open_tag_item
        assert item is not None
        sub_items_layout = self._get_sub_items_layout(item)
        self._insert_sub_items_layout(sub_items_layout)
        self._sub_items_added(item, sub_items_layout)

    @abstractmethod
    def _get_sub_items_layout(self, item: IndexItem) -> BoxLayout:
        """Return a layout (`_new_sub_items_layout`) holding the rows under ``item``."""

    @staticmethod
    def _new_sub_items_layout() -> BoxLayout:
        """Return an empty column for an item's sub-items, as tall as the rows put in it."""
        sub_items_layout = BoxLayout(orientation="vertical", size_hint_y=None)
        sub_items_layout.bind(minimum_height=sub_items_layout.setter("height"))
        return sub_items_layout

    def _insert_sub_items_layout(self, sub_items_layout: BoxLayout) -> None:
        """Put `sub_items_layout` in under the open item's row, tagged with that row."""
        button = self._open_tag_button
        assert button is not None
        target_layout = button.parent
        insertion_index = target_layout.children.index(button)
        target_layout.add_widget(sub_items_layout, index=insertion_index)
        sub_items_layout.owner_button = button  # Tag the layout with its owner
        self._open_tag_widgets.append(sub_items_layout)

    def _sub_items_added(self, item: IndexItem, sub_items_layout: BoxLayout) -> None:
        """Take note that ``item``'s sub-items are in: for a screen with a line to log."""

    def _get_level_of_click_for_collapse(self, button: Button) -> tuple[bool, int]:
        level = self._open_level_of(button)
        return (False, -1) if level is None else (True, level)

    def _get_level_of_click_for_expand_or_switch(self, button: Button) -> int:
        """Return the level of the innermost open container holding ``button``, or -1.

        A container opened under an item of another lies inside it, so a button in the
        inner one is under both: the first found, the outermost, would close the
        container the button is in.
        """
        # Walk up a maximum of 20 parents as a safety measure against infinite loops.
        ancestors = []
        current = button
        for _ in range(20):
            if not current:
                break
            ancestors.append(current)
            current = current.parent
        for i in reversed(range(len(self._open_tag_widgets))):
            if any(ancestor == self._open_tag_widgets[i] for ancestor in ancestors):
                return i
        return -1

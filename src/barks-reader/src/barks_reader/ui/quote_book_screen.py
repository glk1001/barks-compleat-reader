"""The screen of a quote book: chapters of quotes, each of which opens its story.

A full-window screen opened from the book's row under The Stories > Explorations, as the
atlas is from its own: a bar with a Close button over a box shaped like a comic page. The
box has the chapters at the top and the rows of the one shown under them. On the two-page
spread the box is two pages, over a picture from the story in focus: the chapters on the
left one, and the rows on the right, where only a little of the picture comes through.

The reader moves about it with the remote's six keys, or by taps: from chapter to chapter,
into a chapter's rows, and out again by Escape or the bar's Back. Where the reader is and
what a key does there are ``core.quote_book_cursor``'s; ``ui/quote_book_panels.py`` draws
the chapters and the list. What the book is, its title and its chapters, is its
``core.quote_book.QuoteBook``, and the screen is given with it the widget its rows are. The
Ledger, *Dollars and Cents*, is one: ``core.ledger`` and ``ui/ledger_rows.py``.

Opening a row's story closes the book and hands the story to the main screen, with the
row's page offered. The book opened next, by Go Back or from its row in the tree, is where
it was left. Closed by its Close button, it starts on the first chapter again. The plan is
``docs/plans/ledger.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, override

from comic_utils.timing import Timing
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    NumericProperty,
    ObjectProperty,
    StringProperty,
)
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_UP,
    is_escape_key,
)
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES, MainLayoutMode
from barks_reader.core.quote_book_cursor import Outcome, QuoteBookCursor
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_palette import SCRIM_TOP_VIEW
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO
from barks_reader.core.story_wallpaper import pick_from_stories

from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .panel_texture_loader import PanelTextureLoader

# The kv file places the panels by their class names, which this import registers with Kivy.
from .quote_book_panels import QuoteChaptersPanel, QuoteRowsPanel  # noqa: TC001
from .reader_keyboard_nav import ActionBarNavMixin
from .reader_screens import ReaderScreen
from .wallpaper_loader import load_wallpaper

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_titles import Titles
    from kivy.core.image import Texture
    from kivy.uix.widget import Widget

    from barks_reader.core.image_selector import ImageSelector
    from barks_reader.core.quote_book import QuoteBook

    from .atlas_screen import OpenStory
    from .font_manager import FontManager
    from .quote_book_panels import MakeRow

QUOTE_BOOK_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

_PAGE_KEYS = (KEY_ENTER, KEY_NUMPAD_ENTER, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT)


class QuoteBookScreen(ReaderScreen, ActionBarNavMixin):
    """Full-window screen for a quote book: a bar over the page its chapters are listed on.

    Args:
        book: The book.
        make_row: Makes the widget of one of its rows.
        font_manager: Supplies the action bar's title size.
        image_selector: The app's image selector, which picks the wallpaper.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the book has closed, to select the story of a row
            chosen from it.

    """

    ACTION_BAR_HEIGHT = ACTION_BAR_SIZE_Y
    # A bar button with nothing to do is greyed, not disabled: Kivy's disabled state
    # drops an icon button's icon.
    GREYED_BUTTON_OPACITY = 0.4
    ASPECT_RATIO = COMIC_PAGE_ASPECT_RATIO
    # The spread's width in pages.
    SPREAD_WIDTH_IN_PAGES = SPREAD_WIDTH_IN_PAGES
    # The picture behind the spread is dimmed as the atlas's and the tree's are; and behind
    # the rows there is a veil over it, this solid, since they are small type to read.
    WALLPAPER_COLOR = SCRIM_TOP_VIEW
    WALLPAPER_OPACITY = 0.5
    ROWS_VEIL_OPACITY = 0.55
    # None until the first is loaded, while shut, and always on one page.
    wallpaper_texture = ObjectProperty(None, allownone=True)
    action_bar_title = StringProperty()
    app_icon_filepath = StringProperty()
    # The main screen's layout ("single" or "spread"); the app sets it. On the spread the
    # kv file gives the chapters the left page of a pair and the rows the right.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)
    # How many pages wide the box is, and how wide a page: worked out by the kv file.
    pages_across = NumericProperty(1)
    page_width = NumericProperty(0)
    # Whether the reader is in a chapter's rows. The bar's Back button is greyed if not.
    can_go_back = BooleanProperty(defaultvalue=False)

    def __init__(
        self,
        book: QuoteBook[Any],
        make_row: MakeRow,
        font_manager: FontManager,
        image_selector: ImageSelector,
        on_close_screen: Callable[[], None],
        on_open_story: OpenStory,
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._book = book
        self._make_row = make_row
        self._font_manager = font_manager
        self._image_selector = image_selector
        self._wallpaper_loader = PanelTextureLoader()
        # The chapter the wallpaper now up, or on its way, was picked for, and the story,
        # if the keys were on a row.
        self._wallpaper_for: tuple[int, Titles | None] | None = None
        self._on_close_screen = on_close_screen
        self._on_open_story = on_open_story
        # Where the reader is. Kept when the book closes for a story, so that it opens
        # there again; a new one, on the first chapter, after any other close.
        self._cursor: QuoteBookCursor[Any] | None = None
        # The row whose story the book was left for, and its place in the view; None when
        # it was closed.
        self._left_at: tuple[int, float] | None = None
        self._is_open = False

        self._setup_action_bar_nav([self.ids.close_button])
        # The spread has a wallpaper and one page has none.
        self.bind(pages_across=self._hang_the_wallpaper)

    # --- Lifecycle -------------------------------------------------------

    @property
    @override
    def drag_region(self) -> Widget | None:
        # The bar is as wide as the page or the pair, centred: it takes the window-drag
        # hit test over.
        return self.ids.quote_book_action_bar.drag_region

    @property
    def _chapters_panel(self) -> QuoteChaptersPanel:
        return self.ids.quote_book_chapters

    @property
    def _rows_panel(self) -> QuoteRowsPanel:
        return self.ids.quote_book_rows

    def open(self) -> None:
        """Show the book and take the keys.

        On its first chapter; or, when it was last closed to open a story, on the row it
        was opened from, as far down the view as it was then.
        """
        self.action_bar_title = get_action_bar_title(self._font_manager, self._book.title)
        chapters = self._book.chapters()
        left_at, self._left_at = self._left_at, None
        if self._cursor is None or left_at is None:
            self._cursor = QuoteBookCursor(chapters)
        self._is_open = True
        self._wallpaper_for = None
        self._chapters_panel.show(chapters, self._on_chapter_pressed)
        if left_at is None:
            self._show_the_chapter()
        else:
            index, place = left_at
            self._show_the_chapter(place)
            name = self._cursor.chapter.name
            self._log(log_markers.QUOTE_BOOK_RESUMED, row=index + 1, name=name)

        # Unbind first: re-opening without a close in between would double-bind.
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)
        self._log(log_markers.QUOTE_BOOK_OPENED)

    def close(self) -> None:
        """Hand the window back to the main screen."""
        self._log(log_markers.QUOTE_BOOK_CLOSING)
        if self._menu_mode:
            self._exit_menu_mode()
        Window.unbind(on_key_down=self._on_key_down)
        self._is_open = False
        self._wallpaper_loader.cancel()
        self._on_close_screen()

    @override
    def on_leave(self, *args: object) -> None:
        """Let the rows go once the screen is off the window.

        Not in `close`: the screen is still drawn while the switch back to the main
        screen runs.
        """
        super().on_leave(*args)
        if not self._is_open:
            self._rows_panel.clear()
            self.wallpaper_texture = None

    def _log(self, marker: str, **fields: object) -> None:
        """Log one of the quote books' lines, as this book's."""
        logger.info(marker.format(book=self._book.log_name, **fields))

    # --- The page --------------------------------------------------------

    def _show_the_chapter(self, place: float | None = None) -> None:
        """Show the chapter the reader is on, and what has the focus.

        Args:
            place: Where in the view to show the row in focus; None for just in view.

        """
        cursor = self._cursor
        assert cursor is not None  # Made at the open, before anything is shown.
        timing = Timing()
        self._rows_panel.show(cursor.chapter, self._make_row, self._on_row_pressed)
        self._log(
            log_markers.QUOTE_BOOK_CHAPTER_SHOWN,
            name=cursor.chapter.name,
            rows=len(cursor.chapter.rows),
            elapsed=timing.get_elapsed_time_with_unit(),
        )
        self._show_the_focus(place)

    def _show_the_focus(self, place: float | None = None) -> None:
        """Put the keyboard's ring where the keys are: on a chapter, a row, or the bar's own.

        Args:
            place: Where in the view to show a row; None for just in view.

        """
        cursor = self._cursor
        if cursor is None:
            return
        self.can_go_back = cursor.row_index is not None
        self._chapters_panel.light(
            cursor.chapter_index, has_the_keys=cursor.row_index is None and not self._menu_mode
        )
        self._rows_panel.focus_row(cursor.row_index, place)
        self._hang_the_wallpaper()

    def _hang_the_wallpaper(self, *_args: object) -> None:
        """On the spread, pick a picture for what is in focus and put it up once loaded.

        On a row, one from the row's story; on a chapter, one from any story of its own.
        The one up stays until then, and for as long as the story does. It stays too when
        the reader comes out of the rows: it is from one of the chapter's stories.
        """
        cursor = self._cursor
        if not self._is_open or cursor is None:
            return
        if self.pages_across == 1:
            self._wallpaper_loader.cancel()
            self._wallpaper_for = None
            self.wallpaper_texture = None
            return
        row = cursor.row
        wanted = (cursor.chapter_index, None if row is None else row.title)
        if self._wallpaper_for is not None:
            chapter_index, _story = self._wallpaper_for
            out_of_its_rows = row is None and chapter_index == cursor.chapter_index
            if out_of_its_rows or wanted == self._wallpaper_for:
                return
        self._wallpaper_for = wanted
        if row is None:
            name = cursor.chapter.name
            titles = tuple(dict.fromkeys(each.title for each in cursor.chapter.rows))
        else:
            name, titles = row.story, (row.title,)
        load_wallpaper(
            pick_from_stories(titles, self._image_selector),
            name,
            self._wallpaper_loader,
            (
                log_markers.for_book(log_markers.QUOTE_BOOK_WALLPAPER_PICKED, self._book.log_name),
                log_markers.for_book(log_markers.QUOTE_BOOK_WALLPAPER_UP, self._book.log_name),
            ),
            self._put_up_the_wallpaper,
        )

    def _put_up_the_wallpaper(self, texture: Texture | None) -> None:
        self.wallpaper_texture = texture

    @override
    def _enter_menu_mode(self) -> None:
        """Give the keys to the bar, and take the ring off the page."""
        super()._enter_menu_mode()
        self._show_the_focus()

    @override
    def _exit_menu_mode(self) -> None:
        """Give the keys back to the page, with its ring."""
        super()._exit_menu_mode()
        self._show_the_focus()

    def _act_on(self, outcome: Outcome, *, by_keyboard: bool) -> None:
        """Draw what a key or a tap did, and log it."""
        cursor = self._cursor
        assert cursor is not None  # A key or a tap reaches an open book only.
        if outcome is Outcome.TO_THE_BAR:
            self._enter_menu_mode()
        elif outcome is Outcome.OPEN_STORY:
            self._open_the_story(by_keyboard=by_keyboard)
        elif outcome is Outcome.CHAPTER:
            self._show_the_chapter()
        elif outcome is not Outcome.NOTHING:
            if outcome is not Outcome.ROW:
                entered = outcome is Outcome.INTO_ROWS
                self._log(
                    log_markers.QUOTE_BOOK_ROWS_ENTERED
                    if entered
                    else log_markers.QUOTE_BOOK_ROWS_LEFT,
                    name=cursor.chapter.name,
                )
            self._show_the_focus()

    def _open_the_story(self, *, by_keyboard: bool) -> None:
        """Close the book and hand the story of the row in focus to the main screen.

        The book opens next where it is now, with its ring on the row: a tap's as well as
        the keys', so that the reader can see which one it was. The list is scrolled as it
        is now, too.
        """
        cursor = self._cursor
        assert cursor is not None
        row = cursor.row
        assert row is not None  # A key or a tap has just put the focus on it.
        self._log(
            log_markers.QUOTE_BOOK_STORY_OPENING,
            title=row.title.name,
            page=row.page or "",
            name=cursor.chapter.name,
        )
        index = cursor.row_index
        assert index is not None  # As the row is.
        self._left_at = (index, self._rows_panel.place_in_view(index))
        self.close()
        pages = () if row.page is None else (row.page,)
        self._on_open_story(row.title, pages, keyboard_initiated=by_keyboard)

    # --- Taps ------------------------------------------------------------

    def _on_chapter_pressed(self, index: int) -> None:
        """Take a tap on a chapter."""
        if self._cursor is not None:
            self._act_on(self._cursor.choose_chapter(index), by_keyboard=False)

    def _on_row_pressed(self, index: int) -> None:
        """Take a tap on a row."""
        if self._cursor is not None:
            self._act_on(self._cursor.choose_row(index), by_keyboard=False)

    def go_back(self) -> None:
        """Do what the bar's Back button does: leave the rows for their chapter."""
        # On the chapters there is nothing to go back out of: the button is greyed.
        if self._cursor is not None and self._cursor.row_index is not None:
            self._act_on(self._cursor.back(), by_keyboard=False)

    # --- Keyboard --------------------------------------------------------

    def _on_key_down(
        self, _window: object, key: int, _scancode: int, _codepoint: str, _modifier: list[str]
    ) -> bool:
        return self._handle_reader_key(key)

    @override
    def _handle_reading_key(self, key: int) -> bool:
        """Handle a key while not in the action bar.

        The arrows, Return and Escape are the cursor's (``core.quote_book_cursor``). Escape
        on the chapters lands the keys on the bar's Close button, and Return there
        closes: one rule for every screen with an X. Unlike By the Numbers, no arrow
        closes or reaches the bar.
        """
        if self._cursor is None or not (is_escape_key(key) or key in _PAGE_KEYS):
            return False
        self._act_on(self._cursor.press(key), by_keyboard=True)
        return True

    def on_touch_down(self, touch: object) -> bool:
        """Clear the action bar's menu on a touch, then handle the touch as usual."""
        self._clear_menu_on_touch()
        return bool(super().on_touch_down(touch))


def get_quote_book_screen(
    screen_name: str,
    book: QuoteBook[Any],
    make_row: MakeRow,
    font_manager: FontManager,
    image_selector: ImageSelector,
    on_close_screen: Callable[[], None],
    on_open_story: OpenStory,
) -> QuoteBookScreen:
    """Load the quote books' kv, the first time, and build a book's screen.

    Args:
        screen_name: The name the screen manager knows the screen by.
        book: The book.
        make_row: Makes the widget of one of its rows.
        font_manager: Supplies the action bar's title size.
        image_selector: The app's image selector, which picks the wallpaper.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the book has closed, to select the story of a row
            chosen from it.

    Returns:
        The screen, not yet opened.

    """
    kv_file = str(QUOTE_BOOK_SCREEN_KV_FILE)
    if kv_file not in Builder.files:  # loaded twice, its widgets would be there twice
        Builder.load_file(kv_file)

    return QuoteBookScreen(
        book,
        make_row,
        font_manager,
        image_selector,
        on_close_screen,
        on_open_story,
        name=screen_name,
    )

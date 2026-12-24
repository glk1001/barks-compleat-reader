"""The wall of sound effects: the noises Barks lettered, one tile for each word.

A full-window screen opened from The Stories > Sound Effects, as the Ledger is from its own
row: a bar with a Close button over a box shaped like a comic page. The box is where the
wall is, with a line under it that says what the tile in focus is.

The reader moves about the wall with the remote's six keys, or by taps. Where each key goes
is ``core.sound_effects_wall``'s, the tiles are ``core.sound_effects``'s, and
``ui/sound_effects_wall_view.py`` draws them.

Opening a tile's story closes the wall and hands the story to the main screen, with the
tile's page offered. The wall opened next, by Go Back or from its row, is where it was left.
Closed by its Close button, it starts on the first tile again. The plan is
``docs/plans/sound-effects-wall.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, override

from comic_utils.timing import Timing
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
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
from barks_reader.core.reader_consts_and_types import SOUND_EFFECTS_NODE_TEXT
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO
from barks_reader.core.sound_effects import SoundEffectsWallError, read_wall, tile_caption
from barks_reader.core.sound_effects_wall import Outcome, WallCursor, lay_the_wall

from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .reader_keyboard_nav import ActionBarNavMixin
from .reader_screens import ReaderScreen

# The kv file places the view by its class name, which this import registers with Kivy.
from .sound_effects_wall_view import SoundEffectsWallView  # noqa: TC001

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.uix.widget import Widget

    from barks_reader.core.sound_effects import SoundEffectTile

    from .atlas_screen import OpenStory
    from .font_manager import FontManager

SOUND_EFFECTS_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

_WALL_KEYS = (KEY_ENTER, KEY_NUMPAD_ENTER, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT)
_TILE_GAP = 3  # dp
_NO_WALL_TEXT = "The sound effects could not be read."


class SoundEffectsScreen(ReaderScreen, ActionBarNavMixin):
    """Full-window screen for the sound effects: a bar over the page their wall is on.

    Args:
        font_manager: Supplies the action bar's title size.
        get_wall_file: Returns where the wall's file is.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the wall has closed, to select the story of a tile
            chosen from it.

    """

    ACTION_BAR_HEIGHT = ACTION_BAR_SIZE_Y
    ASPECT_RATIO = COMIC_PAGE_ASPECT_RATIO
    # The spread's width in pages: the bar there is the window's width.
    SPREAD_WIDTH_IN_PAGES = SPREAD_WIDTH_IN_PAGES
    action_bar_title = StringProperty()
    app_icon_filepath = StringProperty()
    # The main screen's layout ("single" or "spread"); the app sets it, the kv file
    # widens the bar to the pair on the spread. The page itself stays a page.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)
    # The line under the wall: the word in focus, how often it is lettered, and its story.
    word_text = StringProperty()
    count_text = StringProperty()
    story_text = StringProperty()

    def __init__(
        self,
        font_manager: FontManager,
        get_wall_file: Callable[[], Path],
        on_close_screen: Callable[[], None],
        on_open_story: OpenStory,
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._font_manager = font_manager
        self._get_wall_file = get_wall_file
        self._on_close_screen = on_close_screen
        self._on_open_story = on_open_story
        # Read at the first open, and kept.
        self._tiles: tuple[SoundEffectTile, ...] = ()
        # The tile in focus. Kept when the wall closes for a story, so that it opens there
        # again; back to the first after any other close.
        self._index = 0
        self._was_left_for_a_story = False
        # Where the keys go from there; None until the wall is laid, and while shut.
        self._cursor: WallCursor | None = None
        self._is_open = False
        self._since_open = Timing()

        self._setup_action_bar_nav([self.ids.close_button])
        # A new width lays the wall anew, once however many times it changes in a frame.
        self._lay_soon = Clock.create_trigger(self._lay_the_wall)
        self._wall.bind(width=self._lay_soon)

    # --- Lifecycle -------------------------------------------------------

    @property
    @override
    def drag_region(self) -> Widget | None:
        # The bar is the page's width, centred: it takes the window-drag hit test over.
        return self.ids.sound_effects_action_bar.drag_region

    @property
    def _wall(self) -> SoundEffectsWallView:
        return self.ids.sound_effects_wall

    def open(self) -> None:
        """Show the wall and take the keys.

        On its first tile; or, when it was last closed to open a story, on that story's.
        """
        self._since_open = Timing()
        self.action_bar_title = get_action_bar_title(self._font_manager, SOUND_EFFECTS_NODE_TEXT)

        self._read_the_tiles()
        resumed, self._was_left_for_a_story = self._was_left_for_a_story, False
        if not resumed:
            self._index = 0
        self._cursor = None
        self._is_open = True
        # Not now: the screen gets its size only once it is the one shown.
        self._lay_soon()
        if resumed:
            logger.info(
                log_markers.SOUND_EFFECTS_RESUMED.format(word=self._tiles[self._index].word)
            )

        # Unbind first: re-opening without a close in between would double-bind.
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)
        logger.info(log_markers.SOUND_EFFECTS_OPENED)

    def close(self) -> None:
        """Hand the window back to the main screen."""
        logger.info(log_markers.SOUND_EFFECTS_CLOSING)
        if self._menu_mode:
            self._exit_menu_mode()
        Window.unbind(on_key_down=self._on_key_down)
        self._is_open = False
        self._on_close_screen()

    @override
    def on_leave(self, *args: object) -> None:
        """Take the wall down once the screen is off the window.

        Not in `close`: the screen is still drawn while the switch back to the main
        screen runs.
        """
        super().on_leave(*args)
        if not self._is_open:
            self._cursor = None
            self._wall.clear()

    # --- The wall --------------------------------------------------------

    def _read_the_tiles(self) -> None:
        """Read the wall's table, the first time; say so on the page when it cannot be."""
        if self._tiles:
            return
        try:
            self._tiles = read_wall(self._get_wall_file())
        except SoundEffectsWallError as exc:
            logger.error(log_markers.SOUND_EFFECTS_NO_WALL.format(reason=exc))
            self.word_text, self.count_text, self.story_text = "", _NO_WALL_TEXT, ""

    def _lay_the_wall(self, *_args: object) -> None:
        """Lay the wall at the width there is, with the tile in focus in the middle of it."""
        room = self._wall.room
        if not self._is_open or not self._tiles or room == 0:
            return
        layout = lay_the_wall([tile.aspect for tile in self._tiles], room, round(dp(_TILE_GAP)))
        self._cursor = WallCursor(layout, self._index)

        def say_it_is_up() -> None:
            logger.info(
                log_markers.SOUND_EFFECTS_WALL_UP.format(
                    tiles=len(layout.boxes),
                    rows=len(layout.rows),
                    width=layout.width,
                    elapsed=self._since_open.get_elapsed_time_with_unit(),
                )
            )

        self._wall.hang(
            self._get_wall_file(), self._tiles, layout, self._on_tile_pressed, say_it_is_up
        )
        self._wall.bring_into_view(self._index, at_once=True)
        self._show_the_focus()

    def _show_the_focus(self) -> None:
        """Frame the tile in focus, unless the keys are on the bar, and say what it is."""
        if self._cursor is None:
            return
        self._wall.focus_tile(None if self._menu_mode else self._index)
        caption = tile_caption(self._tiles[self._index])
        self.word_text = caption.word
        self.count_text = caption.count
        self.story_text = caption.story

    @override
    def _enter_menu_mode(self) -> None:
        """Give the keys to the bar, and take the frame off the wall."""
        super()._enter_menu_mode()
        self._show_the_focus()

    @override
    def _exit_menu_mode(self) -> None:
        """Give the keys back to the wall, with its frame."""
        super()._exit_menu_mode()
        self._show_the_focus()

    def _act_on(self, outcome: Outcome, *, by_keyboard: bool) -> None:
        """Draw what a key or a tap did."""
        cursor = self._cursor
        assert cursor is not None  # A key or a tap has just moved it.
        if outcome is Outcome.TO_THE_BAR:
            self._enter_menu_mode()
        elif outcome is Outcome.OPEN_STORY:
            self._open_the_story(by_keyboard=by_keyboard)
        elif outcome is Outcome.TILE:
            self._index = cursor.index
            self._wall.bring_into_view(self._index)
            self._show_the_focus()

    def _open_the_story(self, *, by_keyboard: bool) -> None:
        """Close the wall and hand the story of the tile in focus to the main screen."""
        tile = self._tiles[self._index]
        logger.info(
            log_markers.SOUND_EFFECTS_STORY_OPENING.format(
                title=tile.title.name, page=tile.page or "", word=tile.word
            )
        )
        self._was_left_for_a_story = True
        self.close()
        pages = () if tile.page is None else (tile.page,)
        self._on_open_story(tile.title, pages, keyboard_initiated=by_keyboard)

    def _on_tile_pressed(self, index: int) -> None:
        """Take a tap on a tile: the focus the first time, and its story the next."""
        if self._is_open and self._cursor is not None:
            self._act_on(self._cursor.choose(index), by_keyboard=False)

    # --- Keyboard --------------------------------------------------------

    def _on_key_down(
        self, _window: object, key: int, _scancode: int, _codepoint: str, _modifier: list[str]
    ) -> bool:
        return self._handle_reader_key(key)

    @override
    def _handle_reading_key(self, key: int) -> bool:
        """Handle a key while not in the action bar.

        Escape lands the keys on the bar's Close button, and Return there closes: one
        rule for every screen with an X. The rest are the wall's own
        (``core.sound_effects_wall``), so unlike By the Numbers no arrow closes or
        reaches the bar.
        """
        if is_escape_key(key):
            self._enter_menu_mode()
            return True
        if key not in _WALL_KEYS:
            return False
        if self._cursor is not None:  # else not laid yet, or there is no wall
            self._act_on(self._cursor.press(key), by_keyboard=True)
        return True

    def on_touch_down(self, touch: object) -> bool:
        """Clear the action bar's menu on a touch, then handle the touch as usual."""
        self._clear_menu_on_touch()
        return bool(super().on_touch_down(touch))


def get_sound_effects_screen(
    screen_name: str,
    font_manager: FontManager,
    get_wall_file: Callable[[], Path],
    on_close_screen: Callable[[], None],
    on_open_story: OpenStory,
) -> SoundEffectsScreen:
    """Load the wall's kv and build the screen.

    Args:
        screen_name: The name the screen manager knows the screen by.
        font_manager: Supplies the action bar's title size.
        get_wall_file: Returns where the wall's file is.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the wall has closed, to select the story of a tile
            chosen from it.

    Returns:
        The screen, not yet opened.

    """
    Builder.load_file(str(SOUND_EFFECTS_SCREEN_KV_FILE))

    return SoundEffectsScreen(
        font_manager, get_wall_file, on_close_screen, on_open_story, name=screen_name
    )

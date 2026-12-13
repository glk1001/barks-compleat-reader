"""The atlas screen: the stories by where they go, on a map.

A full-window screen opened from The Stories > Atlas, as By the Numbers is from the
Introduction: a bar with a Close button over a box shaped like a comic page. The
box is where the map and the focused place's stories are drawn.

So far it is the frame alone: it opens, shows its bar over an empty page, and
closes. The pins and the regions to draw are in ``core.atlas``, the outlines in
``core.atlas_outlines`` and where a place falls on the screen in
``core.atlas_projection``; the plan is ``docs/plans/atlas.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, override

from kivy.core.window import Window
from kivy.lang import Builder
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.keys import is_escape_key
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES, MainLayoutMode
from barks_reader.core.reader_consts_and_types import ATLAS_NODE_TEXT
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO

from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .reader_keyboard_nav import ActionBarNavMixin
from .reader_screens import ReaderScreen

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.uix.widget import Widget

    from .font_manager import FontManager

ATLAS_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")


class AtlasScreen(ReaderScreen, ActionBarNavMixin):
    """Full-window screen for the atlas: a bar over the page the map is drawn in.

    Args:
        font_manager: Supplies the action bar's title size.
        on_close_screen: Called to hand the window back to the main screen.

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

    def __init__(
        self,
        font_manager: FontManager,
        on_close_screen: Callable[[], None],
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._font_manager = font_manager
        self._on_close_screen = on_close_screen

        self._setup_action_bar_nav([self.ids.close_button])

    # --- Lifecycle -------------------------------------------------------

    @property
    @override
    def drag_region(self) -> Widget | None:
        # The bar is the page's width, centred: it takes the window-drag hit test over.
        return self.ids.atlas_action_bar.drag_region

    def open(self) -> None:
        """Show the atlas and take the keys."""
        self.action_bar_title = get_action_bar_title(self._font_manager, ATLAS_NODE_TEXT)

        # Unbind first: re-opening without a close in between would double-bind.
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)
        logger.info(log_markers.ATLAS_OPENED)

    def close(self) -> None:
        """Hand the window back to the main screen."""
        logger.info(log_markers.ATLAS_CLOSING)
        if self._menu_mode:
            self._exit_menu_mode()
        Window.unbind(on_key_down=self._on_key_down)
        self._on_close_screen()

    # --- Keyboard --------------------------------------------------------

    def _on_key_down(
        self, _window: object, key: int, _scancode: int, _codepoint: str, _modifier: list[str]
    ) -> bool:
        return self._handle_reader_key(key)

    @override
    def _handle_reading_key(self, key: int) -> bool:
        """Handle a key while not in the action bar.

        Escape lands the keys on the bar's Close button, and Return there closes: one
        rule for every screen with an X. The arrows are the map's, so unlike By the
        Numbers none of them closes or reaches the bar.
        """
        if is_escape_key(key):
            self._enter_menu_mode()
            return True
        return False

    def on_touch_down(self, touch: object) -> bool:
        """Clear the action bar's menu on a touch, then handle the touch as usual."""
        self._clear_menu_on_touch()
        return bool(super().on_touch_down(touch))


def get_atlas_screen(
    screen_name: str,
    font_manager: FontManager,
    on_close_screen: Callable[[], None],
) -> AtlasScreen:
    """Load the atlas's kv and build the screen.

    Args:
        screen_name: The name the screen manager knows the screen by.
        font_manager: Supplies the action bar's title size.
        on_close_screen: Called to hand the window back to the main screen.

    Returns:
        The atlas screen, not yet opened.

    """
    Builder.load_file(str(ATLAS_SCREEN_KV_FILE))

    return AtlasScreen(font_manager, on_close_screen, name=screen_name)

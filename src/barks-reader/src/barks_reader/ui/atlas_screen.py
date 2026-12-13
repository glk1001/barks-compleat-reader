"""The atlas screen: the stories by where they go, on a map.

A full-window screen opened from The Stories > Atlas, as By the Numbers is from the
Introduction: a bar with a Close button over a box shaped like a comic page. The
box is where the map and the focused place's stories are drawn.

So far it shows the maps and no more: the world when it opens, and each region in
turn as Left and Right step through them. Those two keys are a stand-in, to see every
map by, until the reader can move onto a region and into it. The map is drawn by
``ui/atlas_map_widget.py`` from the outlines (``core.atlas_outlines``) and the pins
(``core.atlas``); the plan is ``docs/plans/atlas.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, override

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.atlas import build_pins
from barks_reader.core.atlas_map import ATLAS_MAPS
from barks_reader.core.atlas_outlines import load_outlines
from barks_reader.core.keys import KEY_LEFT, KEY_RIGHT, is_escape_key
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES, MainLayoutMode
from barks_reader.core.reader_consts_and_types import ATLAS_NODE_TEXT
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO

from .action_bar_helpers import ACTION_BAR_SIZE_Y

# The kv file places the map by its class name, which this import registers with Kivy.
from .atlas_map_widget import AtlasMapWidget  # noqa: TC001
from .reader_keyboard_nav import ActionBarNavMixin
from .reader_screens import ReaderScreen

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.uix.widget import Widget

    from barks_reader.core.atlas import Pin
    from barks_reader.core.atlas_outlines import AtlasOutlines

    from .font_manager import FontManager

ATLAS_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

# How long a resize drag has to pause for before the map is drawn at its new size.
_REDRAW_AFTER_RESIZE_SECS = 0.1


class AtlasScreen(ReaderScreen, ActionBarNavMixin):
    """Full-window screen for the atlas: a bar over the page the map is drawn in.

    Args:
        font_manager: Supplies the action bar's title size.
        on_close_screen: Called to hand the window back to the main screen.

    """

    ACTION_BAR_HEIGHT = ACTION_BAR_SIZE_Y
    ASPECT_RATIO = COMIC_PAGE_ASPECT_RATIO
    # How much of the page under the bar is the map's to fill: a region's map is near
    # square and takes it all; the world's is twice as wide as tall and takes less.
    MAP_SHARE = 0.5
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
        # Read and built at the first open: neither is needed until the atlas is.
        self._outlines: AtlasOutlines | None = None
        self._pins: tuple[Pin, ...] = ()
        # Which of `ATLAS_MAPS` is shown; the world is the first.
        self._map_index = 0
        self._is_open = False

        self._setup_action_bar_nav([self.ids.close_button])

        # A resize drag would otherwise draw the map on every frame: this waits for a
        # gap in it (`_redraw_after_a_pause`).
        self._redraw_trigger = Clock.create_trigger(
            lambda _dt: self._draw_the_map(), _REDRAW_AFTER_RESIZE_SECS
        )
        self._map_widget.bind(size=self._redraw_after_a_pause)

    @property
    def _map_widget(self) -> AtlasMapWidget:
        return self.ids.atlas_map

    def _redraw_after_a_pause(self, *_args: object) -> None:
        """Draw the map again once its box has stopped changing size.

        Cancelled first: a trigger already waiting ignores a call, and does not start
        its wait again, so the map would be drawn every tenth of a second through a drag.
        """
        if not self._is_open:
            return
        self._redraw_trigger.cancel()
        self._redraw_trigger()

    # --- Lifecycle -------------------------------------------------------

    @property
    @override
    def drag_region(self) -> Widget | None:
        # The bar is the page's width, centred: it takes the window-drag hit test over.
        return self.ids.atlas_action_bar.drag_region

    def open(self) -> None:
        """Show the atlas, on the map of the world, and take the keys."""
        self.action_bar_title = get_action_bar_title(self._font_manager, ATLAS_NODE_TEXT)
        if self._outlines is None:
            self._outlines = load_outlines()
            self._pins = build_pins()
        self._is_open = True
        self._map_index = 0
        self._take_the_managers_size()
        self._draw_the_map()
        self._redraw_trigger.cancel()  # drawn for the size just taken: no second drawing

        # Unbind first: re-opening without a close in between would double-bind.
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)
        logger.info(log_markers.ATLAS_OPENED)

    def _take_the_managers_size(self) -> None:
        """Be the size the screen will be shown at, before the map is drawn for it.

        Kivy sizes a screen when it shows it, a frame after `open`: one never shown is
        100 pixels square, and one shown before is the size the window was then.
        """
        if self.manager is not None:
            self.size = self.manager.size

    def close(self) -> None:
        """Hand the window back to the main screen."""
        logger.info(log_markers.ATLAS_CLOSING)
        if self._menu_mode:
            self._exit_menu_mode()
        Window.unbind(on_key_down=self._on_key_down)
        self._is_open = False
        self._redraw_trigger.cancel()
        self._on_close_screen()

    @override
    def on_leave(self, *args: object) -> None:
        """Let the map's picture go once the screen is off the window.

        Not in `close`: the screen is still drawn while the switch back to the main
        screen runs.
        """
        super().on_leave(*args)
        if not self._is_open:
            self._map_widget.clear()

    # --- The map ---------------------------------------------------------

    def _draw_the_map(self) -> None:
        """Draw the map now shown, at the size its box now is, and log what it shows."""
        if self._outlines is None:
            return
        atlas_map = ATLAS_MAPS[self._map_index]
        outlines = self._outlines.world if atlas_map.region is None else self._outlines.regions
        shown = self._map_widget.show(atlas_map, outlines, self._pins)
        logger.info(
            log_markers.ATLAS_MAP_SHOWN.format(
                name=atlas_map.name,
                width=shown.width,
                height=shown.height,
                pins=shown.pins,
                labels=shown.labels,
                dots=shown.dots,
                elapsed=shown.elapsed,
            )
        )

    def _step_to_the_map(self, step: int) -> None:
        """Show the map a step along from this one, going round at either end."""
        self._map_index = (self._map_index + step) % len(ATLAS_MAPS)
        self._draw_the_map()
        self._redraw_trigger.cancel()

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
        Numbers none of them closes or reaches the bar. For now Left and Right step
        through the maps.
        """
        if is_escape_key(key):
            self._enter_menu_mode()
        elif key == KEY_RIGHT:
            self._step_to_the_map(1)
        elif key == KEY_LEFT:
            self._step_to_the_map(-1)
        else:
            return False
        return True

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

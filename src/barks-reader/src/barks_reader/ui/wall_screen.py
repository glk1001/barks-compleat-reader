"""The screen a wall of pictures is on: sound effects, characters, signs and so on.

A full-window screen opened from its row under The Stories > Explorations, as the Ledger is
from its own: a bar with a Close button over a box shaped like a comic page. The wall
has the top two thirds of it. The foot has the whole panel that the tile in focus is from
(``core/wall_panels.py``), with what is said of it beside it, over a dimmed picture from the
same story. On the two-page spread the wall is the left page, and those are the right one.

The reader moves about the wall with the remote's six keys, or by taps. Where each key goes
is ``core.wall_layout``'s, and ``ui/wall_view.py`` draws the tiles. What one wall has that
another has not, its tiles above all, is its ``core.wall.Wall``.

Opening a tile's story closes the wall and hands the story to the main screen, with the
tile's page offered. The wall opened next, by Go Back or from its row, is where it was left.
Closed by its Close button, it starts on the first tile again. A button under
what is said of a tile opens the comic itself at the tile's page, and the comic's close comes
back to the tile. Another opens the list of the stories the tile stands for, where the wall has
such lists.

A wall opens in the order of its file. The bar's other button puts the tiles in the wall's
second order, and back; closed by Close, it opens in the first again. A wall whose tiles have
shapes has one more, which shows what the neighbors of each panel have round it, and beside such a
wall is the whole page with the panel lit. The plans are
``docs/plans/sound-effects-wall.md``, ``docs/plans/character-wall.md``,
``docs/plans/sign-wall.md``, ``docs/plans/splash-kinds.md``, ``docs/plans/silhouette-wall.md`` and
``docs/plans/irregular-panels-wall.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, override

from comic_utils.timing import Timing
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    ColorProperty,
    NumericProperty,
    ObjectProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.widget import Widget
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
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_palette import SCRIM_TOP_VIEW
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO
from barks_reader.core.story_wallpaper import pick_from_stories
from barks_reader.core.wall_file import WallFileError
from barks_reader.core.wall_layout import Outcome, WallCursor, lay_the_wall
from barks_reader.core.wall_panels import PageView, WallPanelLoader

from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .adapters import KivyClockScheduler
from .panel_texture_loader import PanelTextureLoader, pil_to_texture
from .reader_keyboard_nav import ActionBarNavMixin
from .reader_screens import ReaderScreen

# The kv file places the view by its class name, which this import registers with Kivy.
from .wall_view import WallView  # noqa: TC001
from .wallpaper_loader import load_wallpaper

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_tags import Tags
    from barks_fantagraphics.barks_titles import Titles
    from kivy.core.image import Texture

    from barks_reader.core.image_selector import ImageSelector
    from barks_reader.core.wall import Wall, WallOrder, WallTile
    from barks_reader.core.wall_panels import LoadedPanel, WallPanels

    from .atlas_screen import OpenStory
    from .font_manager import FontManager

WALL_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

_WALL_KEYS = (KEY_ENTER, KEY_NUMPAD_ENTER, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT)
_TILE_GAP = 3  # dp
# How long the focus is on a tile before its panel is loaded: longer than a held key's step.
_REST_SECS = 0.15
_SHOW_NEIGHBORS = "Show neighbors"
_HIDE_NEIGHBORS = "Hide neighbors"


class _HidingButton(ButtonBehavior, Widget):
    """Something to press that comes and goes. Hidden, it leaves a tap to what it lies over."""

    def collide_point(self, x: float, y: float) -> bool:
        return self.opacity > 0 and super().collide_point(x, y)


class WallWordsButton(_HidingButton, BoxLayout):
    """A tile's name, count and story, which open the story."""


class WallPanelButton(_HidingButton, Image):
    """The panel a tile is from, which opens the story."""


class WallChipButton(_HidingButton, Button):
    """A button under a tile's words: to read its page, or for the list of its stories."""


class WallScreen(ReaderScreen, ActionBarNavMixin):
    """Full-window screen for a wall: a bar over the page the wall is on.

    Args:
        wall: The wall.
        font_manager: Supplies the action bar's title size.
        image_selector: The app's image selector, which picks the wallpaper.
        get_wall_file: Returns where the wall's file is.
        panels: Finds the panels the tiles are from.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the wall has closed, to select the story of a tile
            chosen from it.
        on_open_tag: Called, once the wall has closed, to go to the list of a tag's stories.
        on_read_page: Called, once the wall has closed, to open the comic at a tile's page,
            which is None for a one-pager, and to come back to the wall when that closes.

    """

    ACTION_BAR_HEIGHT = ACTION_BAR_SIZE_Y
    ASPECT_RATIO = COMIC_PAGE_ASPECT_RATIO
    # The spread's width in pages: the wall is one, and the panel the other.
    SPREAD_WIDTH_IN_PAGES = SPREAD_WIDTH_IN_PAGES
    # How much of one page, from its foot, the panel and its words have. The wall has the rest.
    ASIDE_SHARE = 1 / 3
    # The picture behind the panel and its words is dimmed as the Ledger's is, and as faint
    # as that is behind its sums, since there are words over it.
    WALLPAPER_COLOR = SCRIM_TOP_VIEW
    WALLPAPER_OPACITY = 0.25
    # None until the first is loaded, and while shut.
    wallpaper_texture = ObjectProperty(None, allownone=True)
    action_bar_title = StringProperty()
    # The bar's button is named by the order it puts the tiles in, which is not the one they
    # are in.
    order_button_text = StringProperty()
    # Named by what it does next, too. Only a wall whose tiles have shapes has it.
    neighbors_button_text = StringProperty()
    # What the wall is on, seen between its tiles.
    ground = ColorProperty()
    app_icon_filepath = StringProperty()
    # The main screen's layout ("single" or "spread"); the app sets it, the kv file
    # makes the page a pair on the spread.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)
    pages_across = NumericProperty(1)
    page_width = NumericProperty(0)
    # Of the name, and of the rest of the words with it.
    name_font_size = NumericProperty(0)
    words_font_size = NumericProperty(0)
    # The panel, already the size it is drawn.
    panel_texture = ObjectProperty(None, allownone=True)
    # Beside the panel, or under it on the spread: what the tile is of, how often that is met,
    # and its story.
    name_text = StringProperty()
    count_text = StringProperty()
    story_text = StringProperty()
    # Whether that tile stands for a list of stories, and so has the button that opens it.
    has_stories = BooleanProperty(defaultvalue=False)

    def __init__(
        self,
        wall: Wall[Any],
        font_manager: FontManager,
        image_selector: ImageSelector,
        get_wall_file: Callable[[], Path],
        panels: WallPanels,
        on_close_screen: Callable[[], None],
        on_open_story: OpenStory,
        on_open_tag: Callable[[Tags], None],
        on_read_page: Callable[[Titles, str | None], None],
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._font_manager = font_manager
        self._image_selector = image_selector
        self._wallpaper_loader = PanelTextureLoader()
        # The story the wallpaper now up, or on its way, was picked for.
        self._wallpaper_for: Titles | None = None
        self._get_wall_file = get_wall_file
        self._on_close_screen = on_close_screen
        self._on_open_story = on_open_story
        self._on_open_tag = on_open_tag
        self._on_read_page = on_read_page
        self._of = wall
        # Read at the first open, and kept.
        self._tiles_as_read: tuple[WallTile, ...] = ()
        # The same, in the order they are hung in.
        self._tiles: tuple[WallTile, ...] = ()
        self._order: WallOrder[Any] = wall.orders[0]
        self.order_button_text = wall.order_after(self._order).text
        self.ground = wall.ground
        self._has_neighbors = False
        self.neighbors_button_text = _SHOW_NEIGHBORS
        # The tile in focus. Kept when the wall closes for a story, or a list of them, so that
        # it opens there again; back to the first after any other close.
        self._index = 0
        # The tile the words are of: they follow the focus once it rests.
        self._index_said = 0
        self._was_left_for_a_story = False
        # Where the keys go from there; None until the wall is laid, and while shut.
        self._cursor: WallCursor | None = None
        self._is_open = False
        # Since the wall was asked for: at an open, or at a change of its order.
        self._since_asked = Timing()

        self._panel_loader = WallPanelLoader(KivyClockScheduler(), panels)
        # The tile whose panel is up or on its way, and the room it was made for.
        self._panel_wanted: tuple[int, tuple[int, int]] | None = None
        self._load_the_panel_soon = Clock.create_trigger(self._load_the_panel, _REST_SECS)

        # Escape lands on Close, as on every screen with an X.
        self._bar_buttons = [self.ids.order_button, self.ids.close_button]
        neighbors_button = self.ids.neighbors_button
        if wall.shapes is None:
            neighbors_button.parent.remove_widget(neighbors_button)
            # Its name goes with it: Kivy keeps a weak reference there, soon to nothing.
            del self.ids["neighbors_button"]
        else:
            self._bar_buttons.insert(0, neighbors_button)
        self._setup_action_bar_nav(
            list(self._bar_buttons), default_focus_idx=len(self._bar_buttons) - 1
        )
        # A new width lays the wall anew, once however many times it changes in a frame.
        self._lay_soon = Clock.create_trigger(self._lay_the_wall)
        self._wall.bind(width=self._lay_soon)
        # So with the panel and the room there is for it.
        self._fit_the_panel_soon = Clock.create_trigger(self._fit_the_panel)
        self.ids.wall_panel_room.bind(size=self._fit_the_panel_soon)

    def _log(self, marker: str, **fields: object) -> None:
        logger.info(marker.format(wall=self._of.log_name, **fields))

    # --- Lifecycle -------------------------------------------------------

    @property
    @override
    def drag_region(self) -> Widget | None:
        # The bar is the page's width, centred: it takes the window-drag hit test over.
        return self.ids.wall_action_bar.drag_region

    @property
    def _wall(self) -> WallView:
        return self.ids.wall

    def open(self) -> None:
        """Show the wall and take the keys.

        On its first tile; or, when it was last closed to open a story, on that story's.
        """
        self._since_asked = Timing()
        self.action_bar_title = get_action_bar_title(self._font_manager, self._of.title)

        # Close is the bar's default at every open, whichever button the wall was left by.
        self._last_used_btn_idx = self._default_btn_idx

        self._read_the_tiles()
        resumed, self._was_left_for_a_story = self._was_left_for_a_story, False
        if not resumed:
            self._index = 0
            self._put_in_order(self._of.orders[0])
            self._show_neighbors(is_on=False, at_once=True)
        self._index_said = self._index  # no words are up: the last ones went with the wall
        self._cursor = None
        self._is_open = True
        # Not now: the screen gets its size only once it is the one shown.
        self._lay_soon()
        if resumed:
            self._log(log_markers.WALL_RESUMED, name=self._tiles[self._index].name)

        # Unbind first: re-opening without a close in between would double-bind.
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)
        self._log(log_markers.WALL_OPENED)

    def close(self) -> None:
        """Hand the window back to the main screen."""
        self._log(log_markers.WALL_CLOSING)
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
            self._take_the_panel_down()
            self.name_text = self.count_text = self.story_text = ""
            self._offer_the_buttons(stories=False)

    # --- The wall --------------------------------------------------------

    def _read_the_tiles(self) -> None:
        """Read the wall's table, the first time; say so on the page when it cannot be."""
        if self._tiles_as_read:
            return
        try:
            self._tiles_as_read = self._of.read(self._get_wall_file())
        except WallFileError as exc:
            logger.error(log_markers.NO_WALL.format(wall=self._of.log_name, reason=exc))
            self.name_text = self.story_text = ""
            self.count_text = f"{self._of.title} could not be read."
        self._tiles = self._order.arrange(self._tiles_as_read)

    def _put_in_order(self, order: WallOrder[Any]) -> None:
        if order is self._order:
            return
        self._order = order
        self._tiles = order.arrange(self._tiles_as_read)
        self.order_button_text = self._of.order_after(order).text

    def on_order_pressed(self) -> None:
        """Hang the tiles in the next order, with the focus on its first."""
        if not self._is_open or self._cursor is None:
            return
        self._since_asked = Timing()
        said = self._tiles[self._index_said]
        self._put_in_order(self._of.order_after(self._order))
        self._log(log_markers.WALL_ORDER_CHANGED, order=self._order.text)
        self._index = 0
        # Tiles go by their place on the wall, which is now another's. The words stay on the
        # page until the first tile's panel comes: a tap on them is still theirs.
        self._index_said = self._tiles.index(said)
        self._load_the_panel_soon.cancel()
        self._panel_loader.cancel()
        self._panel_wanted = None
        self._lay_the_wall()

    def _show_neighbors(self, *, is_on: bool, at_once: bool = False) -> None:
        if is_on == self._has_neighbors:
            return
        self._has_neighbors = is_on
        self.neighbors_button_text = _HIDE_NEIGHBORS if is_on else _SHOW_NEIGHBORS
        self._wall.show_neighbors(is_on=is_on, at_once=at_once)

    def on_neighbors_pressed(self) -> None:
        """Show what the neighbors of each panel have round it, or hide it. No tile moves."""
        if not self._is_open or self._cursor is None:
            return
        self._show_neighbors(is_on=not self._has_neighbors)
        self._log(
            log_markers.WALL_NEIGHBORS_CHANGED,
            state=log_markers.NEIGHBORS_SHOWN
            if self._has_neighbors
            else log_markers.NEIGHBORS_HIDDEN,
        )

    def _lay_the_wall(self, *_args: object) -> None:
        """Lay the wall at the width there is, with the tile in focus in the middle of it."""
        room = self._wall.room
        if not self._is_open or not self._tiles or room == 0:
            return
        layout = lay_the_wall(
            [tile.aspect for tile in self._tiles],
            room,
            round(dp(_TILE_GAP)),
            self._of.rows_across,
        )
        self._cursor = WallCursor(layout, self._index)

        def say_it_is_up() -> None:
            self._log(
                log_markers.WALL_UP,
                tiles=len(layout.boxes),
                rows=len(layout.rows),
                width=layout.width,
                elapsed=self._since_asked.get_elapsed_time_with_unit(),
            )

        self._wall.hang(
            self._get_wall_file(),
            self._tiles,
            layout,
            self._on_tile_pressed,
            say_it_is_up,
            self._of.shapes,
        )
        self._wall.bring_into_view(self._index, at_once=True)
        self._show_the_focus()

    def _show_the_focus(self) -> None:
        """Frame the tile in focus, unless the keys are on the bar, and show its panel."""
        if self._cursor is None:
            return
        self._wall.focus_tile(None if self._menu_mode else self._index)
        self._want_the_panel()  # and its words with it

    def _say_what_it_is(self, index: int) -> None:
        self._index_said = index
        caption = self._of.caption(self._tiles[index])
        self.name_text = caption.name
        self.count_text = caption.count
        self.story_text = caption.story
        self._offer_the_buttons(stories=self._of.tag_of(self._tiles[index]) is not None)

    # --- The panel -------------------------------------------------------

    def on_layout_mode(self, _instance: Widget, _mode: str) -> None:
        """Take down the panel, which is the size for the other layout, and load it anew."""
        self._take_the_panel_down()
        self._show_the_focus()

    def _fit_the_panel(self, *_args: object) -> None:
        if self._cursor is not None:
            self._want_the_panel()

    def _want_the_panel(self) -> None:
        """Load the panel of the tile in focus, once the focus has rested on it.

        The page keeps the last panel and its words until then: they change together.
        """
        room = self.ids.wall_panel_room
        wanted = (self._index, (round(room.width), round(room.height)))
        if wanted == self._panel_wanted:
            return
        self._panel_wanted = wanted
        self._panel_loader.cancel()
        self._load_the_panel_soon.cancel()  # else it would not count from now
        self._load_the_panel_soon()

    def _load_the_panel(self, *_args: object) -> None:
        if self._panel_wanted is None:
            return
        index, room = self._panel_wanted
        if min(room) <= 0:
            return
        tile = self._tiles[index]
        timing = Timing()
        on_page = self._page_view(tile)
        whole = "the whole panel" if on_page is None else "the whole page"

        def show(panel: LoadedPanel) -> None:
            picture = panel.picture
            self.panel_texture = None if picture is None else pil_to_texture(picture)
            self._say_what_it_is(index)
            self._hang_the_wallpaper(tile)
            if picture is not None:
                self._log(
                    log_markers.WALL_PANEL_UP,
                    name=tile.name,
                    source=whole if panel.is_whole else "its tile",
                    width=picture.width,
                    height=picture.height,
                    elapsed=timing.get_elapsed_time_with_unit(),
                )

        self._panel_loader.load(self._get_wall_file(), tile, room, show, on_page)

    def _page_view(self, tile: WallTile) -> PageView | None:
        """Return how a tile's panel is shown on its page, if it has a shape: else it is alone.

        On one page there is little room, and the panel is beside its page as well.
        """
        shapes = self._of.shapes
        if shapes is None:
            return None
        is_small = self.layout_mode != MainLayoutMode.SPREAD.value
        return PageView(shapes.shape_of(tile), self._of.ground, with_panel=is_small)

    def _hang_the_wallpaper(self, tile: WallTile) -> None:
        """Pick a picture from the tile's story, and put it behind the panel once loaded.

        The one up stays until then, and for as long as the story does.
        """
        if tile.title == self._wallpaper_for:
            return
        self._wallpaper_for = tile.title
        load_wallpaper(
            pick_from_stories((tile.title,), self._image_selector),
            tile.name,
            self._wallpaper_loader,
            (
                log_markers.for_wall(log_markers.WALL_WALLPAPER_PICKED, self._of.log_name),
                log_markers.for_wall(log_markers.WALL_WALLPAPER_UP, self._of.log_name),
            ),
            self._put_up_the_wallpaper,
        )

    def _put_up_the_wallpaper(self, texture: Texture | None) -> None:
        self.wallpaper_texture = texture

    def _take_the_panel_down(self) -> None:
        """Take down the panel and the picture behind it, and leave the words."""
        self._load_the_panel_soon.cancel()
        self._panel_loader.cancel()
        self._panel_wanted = None
        self.panel_texture = None
        self._wallpaper_loader.cancel()
        self._wallpaper_for = None
        self.wallpaper_texture = None

    # --- The bar, and what a key or a tap does ---------------------------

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

    def _offer_the_buttons(self, *, stories: bool) -> None:
        """Give the keys the buttons that are under the words now, as the kv file shows them.

        The keys reach them from the bar, before its own: every arrow is the wall's own.

        Args:
            stories: Whether the tile stands for a list of stories. Any tile has a page to
                read, so that button goes with the words.

        """
        self.has_stories = stories
        buttons = list(self._bar_buttons)
        if self.name_text:
            buttons.insert(0, self.ids.read_button)
        if stories:
            buttons.insert(0, self.ids.stories_button)
        if buttons != self._menu_buttons:
            self._set_menu_buttons(buttons)

    def _leave_from_the_words(self) -> None:
        """Close the wall for the tile the words are of, to open on it again."""
        self._index = self._index_said
        self._was_left_for_a_story = True
        self.close()

    def on_read_pressed(self) -> None:
        """Close the wall and open the comic at the page of the tile the words are of."""
        if not self._is_open or self._cursor is None:
            return
        tile = self._tiles[self._index_said]
        self._log(
            log_markers.WALL_PAGE_READING,
            title=tile.title.name,
            page=tile.page or "",
            name=tile.name,
        )
        self._leave_from_the_words()
        self._on_read_page(tile.title, tile.page)

    def on_stories_pressed(self) -> None:
        """Close the wall and go to the list of the stories of the tile the words are of."""
        if not self._is_open or self._cursor is None:
            return
        tile = self._tiles[self._index_said]
        tag = self._of.tag_of(tile)
        if tag is None:
            return
        self._log(log_markers.WALL_STORIES_OPENING, name=tile.name)
        self._leave_from_the_words()
        self._on_open_tag(tag)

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
        self._log(
            log_markers.WALL_STORY_OPENING,
            title=tile.title.name,
            page=tile.page or "",
            name=tile.name,
        )
        self._was_left_for_a_story = True
        self.close()
        pages = () if tile.page is None else (tile.page,)
        self._on_open_story(tile.title, pages, keyboard_initiated=by_keyboard)

    def _on_tile_pressed(self, index: int) -> None:
        """Take a tap on a tile: the focus the first time, and its story the next."""
        if self._is_open and self._cursor is not None:
            self._act_on(self._cursor.choose(index), by_keyboard=False)

    def on_story_pressed(self) -> None:
        """Take a tap on the words or the panel: the story they are of."""
        if self._is_open and self._cursor is not None:
            self._index = self._index_said
            self._open_the_story(by_keyboard=False)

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
        (``core.wall_layout``), so unlike By the Numbers no arrow closes or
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


def get_wall_screen(
    screen_name: str,
    wall: Wall[Any],
    font_manager: FontManager,
    image_selector: ImageSelector,
    get_wall_file: Callable[[], Path],
    panels: WallPanels,
    on_close_screen: Callable[[], None],
    on_open_story: OpenStory,
    on_open_tag: Callable[[Tags], None],
    on_read_page: Callable[[Titles, str | None], None],
) -> WallScreen:
    """Load the walls' kv, the first time, and build a wall's screen.

    Args:
        screen_name: The name the screen manager knows the screen by.
        wall: The wall.
        font_manager: Supplies the action bar's title size.
        image_selector: The app's image selector, which picks the wallpaper.
        get_wall_file: Returns where the wall's file is.
        panels: Finds the panels the tiles are from.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the wall has closed, to select the story of a tile
            chosen from it.
        on_open_tag: Called, once the wall has closed, to go to the list of a tag's stories.
        on_read_page: Called, once the wall has closed, to open the comic at a tile's page,
            which is None for a one-pager, and to come back to the wall when that closes.

    Returns:
        The screen, not yet opened.

    """
    kv_file = str(WALL_SCREEN_KV_FILE)
    if kv_file not in Builder.files:  # loaded twice, its widgets would be there twice
        Builder.load_file(kv_file)

    return WallScreen(
        wall,
        font_manager,
        image_selector,
        get_wall_file,
        panels,
        on_close_screen,
        on_open_story,
        on_open_tag,
        on_read_page,
        name=screen_name,
    )

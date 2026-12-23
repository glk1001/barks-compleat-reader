"""The atlas screen: the stories by where they go, on a map.

A full-window screen opened from The Stories > Atlas, as By the Numbers is from the
Introduction: a bar with a Close button over a box shaped like a comic page. The
box is where the map and the focused place's stories are drawn: the map in the top
half, in the middle of it, and the stories in the bottom half. On the two-page
spread the box is two pages: a region's map in the middle of the left one and the
stories down the whole of the right; the map of the world across the top of both, and
the region in focus under it (the kv file lays all of it out).

The reader moves about it with the remote's six keys, or by taps: over the map of
the world to a region and into it, from pin to pin there, into a pin's stories, and
out again by Escape or the bar's Back. Where the reader is and what a key does there
are ``core.atlas_cursor``'s; this screen draws what the cursor says happened. The
map is ``ui/atlas_map_widget.py`` and the place under it ``ui/atlas_place_panel.py``.

Opening a story closes the atlas and hands the story to the main screen, which
selects it in the tree. The atlas opened next, by Go Back or from its row, is where
it was left: on the same map, pin and story. Closed by its Close button, it starts
on the map of the world again.

Behind it all is a wallpaper, as behind the tree: a picture from one of the stories
listed, or for a region from any of its stories, picked afresh each time the focus
comes to the place (``core.atlas_wallpaper``). On one page there are two, one behind
the place's half and another behind the map's; on the spread one is behind both pages.

What the reader has read is asked of the reading history at each open, and marked on
the pins, in the counts and on the stories' rows: a story read from the atlas is
marked when the atlas is come back to. The plan is ``docs/plans/atlas.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple, Protocol, override

from comic_utils.timing import Timing
from kivy.clock import Clock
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
from barks_reader.core.atlas import ARROW_KEYS, Pin, build_pins
from barks_reader.core.atlas_cursor import AtlasCursor, Outcome
from barks_reader.core.atlas_map import is_wide
from barks_reader.core.atlas_outlines import load_outlines
from barks_reader.core.atlas_place import place_shown
from barks_reader.core.atlas_read import NOTHING_READ, count_marks
from barks_reader.core.atlas_wallpaper import pick_another_wallpaper, pick_wallpaper
from barks_reader.core.keys import KEY_ENTER, KEY_NUMPAD_ENTER, is_escape_key
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES, MainLayoutMode
from barks_reader.core.reader_consts_and_types import ATLAS_NODE_TEXT
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_palette import SCRIM_TOP_VIEW
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO

from .action_bar_helpers import ACTION_BAR_SIZE_Y

# The kv file places the map and the panel by their class names, which these imports
# register with Kivy.
from .atlas_map_widget import AtlasMapWidget  # noqa: TC001
from .atlas_place_panel import AtlasPlacePanel  # noqa: TC001
from .panel_texture_loader import PanelTextureLoader
from .reader_keyboard_nav import ActionBarNavMixin
from .reader_screens import ReaderScreen

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_titles import Titles
    from kivy.core.image import Texture
    from kivy.uix.widget import Widget

    from barks_reader.core.atlas import Region
    from barks_reader.core.atlas_outlines import AtlasOutlines
    from barks_reader.core.image_selector import ImageInfo, ImageSelector
    from barks_reader.core.read_state import ReadStates

    from .font_manager import FontManager

ATLAS_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

# How long a resize drag has to pause for before the map is drawn at its new size.
_REDRAW_AFTER_RESIZE_SECS = 0.1


class OpenStory(Protocol):
    """Select a story with its marked pages offered (``MainScreen.goto_title_from_atlas``)."""

    def __call__(self, title: Titles, pages: tuple[str, ...], *, keyboard_initiated: bool) -> None:
        """Select ``title`` on the main screen, offering the first of ``pages``."""


class _Hung(NamedTuple):
    """Where a wallpaper hangs: the property its picture goes to, and its log lines."""

    texture: str
    picked: str
    up: str


_BEHIND_THE_PLACE = _Hung(
    "wallpaper_texture", log_markers.ATLAS_WALLPAPER_PICKED, log_markers.ATLAS_WALLPAPER_UP
)
_BEHIND_THE_MAP = _Hung(
    "map_wallpaper_texture",
    log_markers.ATLAS_MAP_WALLPAPER_PICKED,
    log_markers.ATLAS_MAP_WALLPAPER_UP,
)


class AtlasScreen(ReaderScreen, ActionBarNavMixin):
    """Full-window screen for the atlas: a bar over the page the map is drawn in.

    Args:
        font_manager: Supplies the action bar's title size.
        image_selector: The app's image selector, which picks the wallpaper.
        read_states: Returns which stories are finished and which left mid-way,
            asked at every open.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the atlas has closed, to select a story chosen
            from it.

    """

    ACTION_BAR_HEIGHT = ACTION_BAR_SIZE_Y
    # A bar button with nothing to do is greyed, not disabled: Kivy's disabled state
    # drops an icon button's icon.
    GREYED_BUTTON_OPACITY = 0.4
    ASPECT_RATIO = COMIC_PAGE_ASPECT_RATIO
    # How much of one page under the bar is the map's: the top half, as the tree's is
    # on the main screen. A region's map is stretched a little to fill it; the
    # world's is twice as wide as tall and has its wallpaper above and below.
    MAP_SHARE = 0.5
    # On the spread a wide map, the world's or a wide region's, lies across both pages
    # and may take this much of their height: at the pair's width the world's wants two
    # thirds of it, and the place under it is left the rest.
    WORLD_SHARE_OF_THE_SPREAD = 0.7
    # On the spread a map with the stories beside it has this much of the pair's width,
    # and the stories the rest.
    MAP_SHARE_BESIDE_THE_STORIES = 0.65
    # The spread's width in pages.
    SPREAD_WIDTH_IN_PAGES = SPREAD_WIDTH_IN_PAGES
    # The wallpaper behind the place is dimmed as the tree's is: the same grey over
    # it, at the same strength.
    WALLPAPER_COLOR = SCRIM_TOP_VIEW
    WALLPAPER_OPACITY = 0.5
    # The wallpaper's picture; None until the first is loaded, and while shut.
    wallpaper_texture = ObjectProperty(None, allownone=True)
    # The picture behind the map's half of one page; None on the spread too, where
    # the wallpaper is behind both pages.
    map_wallpaper_texture = ObjectProperty(None, allownone=True)
    action_bar_title = StringProperty()
    app_icon_filepath = StringProperty()
    # The main screen's layout ("single" or "spread"); the app sets it. On the spread
    # the kv file gives a region's map the left of the pair and the stories the right,
    # and a wide map the top of both pages.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)
    # Whether the map shown is a wide one, the world's or a wide region's: on the spread
    # the kv file lays it across both pages. Not named "on_...": Kivy takes such a name
    # for an event, and a kv rule that reads it is then never worked out again when it
    # changes.
    map_lies_across = BooleanProperty(defaultvalue=True)
    # How many pages the atlas is laid out across, and a page's width in pixels: the
    # kv file works both out, from the layout and the window. And whether the stories
    # are beside the map, on a page of their own, and not under it.
    pages_across = NumericProperty(1)
    page_width = NumericProperty(0.0)
    stories_beside = BooleanProperty(defaultvalue=False)
    # Whether there is anything to go back out of: a region, or a pin's stories. The
    # bar's Back button is greyed while there is not.
    can_go_back = BooleanProperty(defaultvalue=False)

    def __init__(
        self,
        font_manager: FontManager,
        image_selector: ImageSelector,
        read_states: Callable[[], ReadStates],
        on_close_screen: Callable[[], None],
        on_open_story: OpenStory,
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._font_manager = font_manager
        self._image_selector = image_selector
        self._wallpaper_loader = PanelTextureLoader()
        self._map_wallpaper_loader = PanelTextureLoader()
        # The place the wallpaper now up, or on its way, was picked for.
        self._wallpaper_for: Region | Pin | None = None
        self._read_states = read_states
        # As the history stood at the last open: nothing is read while the atlas is.
        self._read = NOTHING_READ
        self._on_close_screen = on_close_screen
        self._on_open_story = on_open_story
        # Read and built at the first open: neither is needed until the atlas is.
        self._outlines: AtlasOutlines | None = None
        self._pins: tuple[Pin, ...] = ()
        # Where the reader is. Kept when the atlas closes for a story, so that it opens
        # there again; a new one, on the world, after any other close.
        self._cursor: AtlasCursor | None = None
        self._left_for_a_story = False
        self._is_open = False

        self._setup_action_bar_nav([self.ids.close_button])

        # A resize drag would otherwise draw the map on every frame: this waits for a
        # gap in it (`_redraw_after_a_pause`).
        self._redraw_trigger = Clock.create_trigger(
            lambda _dt: self._draw_the_map(), _REDRAW_AFTER_RESIZE_SECS
        )
        # Its box changes size with the window, and its place in the box with the layout.
        self._map_widget.bind(
            size=self._redraw_after_a_pause, fills_its_box=self._redraw_after_a_pause
        )
        self._map_widget.on_mark_pressed = self._on_mark_pressed
        # One page has a wallpaper more than the spread has.
        self.bind(pages_across=self._hang_the_wallpaper_again)

    @property
    def _map_widget(self) -> AtlasMapWidget:
        return self.ids.atlas_map

    @property
    def _place_panel(self) -> AtlasPlacePanel:
        return self.ids.atlas_place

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
        """Show the atlas and take the keys.

        On the map of the world; or, when the atlas was last closed to open a story,
        where it was then.
        """
        if self._outlines is None:
            self._outlines = load_outlines()
            self._pins = build_pins()
        if self._cursor is None or not self._left_for_a_story:
            self._cursor = AtlasCursor(self._pins)
        else:
            logger.info(
                log_markers.ATLAS_RESUMED.format(
                    name=self._cursor.atlas_map.name, place=_name_of(self._cursor.focus)
                )
            )
        self._left_for_a_story = False
        self._is_open = True
        self._read = self._read_states()
        self._wallpaper_for = None
        self._take_the_managers_size()
        self._show_the_map()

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

    def close(self, *, for_a_story: bool = False) -> None:
        """Hand the window back to the main screen.

        Args:
            for_a_story: Whether the atlas is closing to open a story chosen from it,
                and so is to open next where it is now.

        """
        logger.info(log_markers.ATLAS_CLOSING)
        self._left_for_a_story = for_a_story
        if self._menu_mode:
            self._exit_menu_mode()
        Window.unbind(on_key_down=self._on_key_down)
        self._is_open = False
        self._redraw_trigger.cancel()
        self._wallpaper_loader.cancel()
        self._map_wallpaper_loader.cancel()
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
            self._place_panel.clear()
            self.wallpaper_texture = None
            self.map_wallpaper_texture = None

    # --- The map and the place under it ----------------------------------

    def _show_the_map(self) -> None:
        """Draw the map the reader is on, and the place that has the focus, as they are."""
        cursor = self._cursor
        assert cursor is not None  # Made at the open, before anything is shown.
        # The bar names the region the reader is in, under the atlas's own name.
        region = cursor.atlas_map.region
        self.action_bar_title = get_action_bar_title(
            self._font_manager, ATLAS_NODE_TEXT, "" if region is None else region.name
        )
        # Before the map is drawn: on the spread its box is another shape for a wide map.
        self.map_lies_across = is_wide(cursor.atlas_map)
        self._draw_the_map()
        self._redraw_trigger.cancel()  # drawn for the size as it is: no second drawing
        self._show_the_focus()
        self._place_panel.focus_story(cursor.story_index)

    def _draw_the_map(self) -> None:
        """Draw the map now shown, at the size its box now is, and log what it shows."""
        if self._outlines is None or self._cursor is None:
            return
        atlas_map = self._cursor.atlas_map
        # The Earth is small on the chart of the sky too: the coarse set suits it.
        region = atlas_map.region
        coarse = region is None or region.off_earth
        outlines = self._outlines.world if coarse else self._outlines.regions
        shown = self._map_widget.show(
            atlas_map, outlines, self._pins, self._cursor.focus, self._read
        )
        logger.info(
            log_markers.ATLAS_MAP_SHOWN.format(
                name=atlas_map.name,
                width=shown.width,
                height=shown.height,
                pins=shown.pins,
                labels=shown.labels,
                dots=shown.dots,
                all_read=shown.all_read,
                part_read=shown.part_read,
                elapsed=shown.elapsed,
            )
        )

    def _show_the_focus(self) -> None:
        """Show what has the focus: on the map, and as the place under it."""
        cursor = self._cursor
        if cursor is None:
            return
        focus = cursor.focus
        self._light_the_back_button()
        self._map_widget.set_focus(focus)
        if focus is None:
            self._place_panel.clear()
            return
        shown = place_shown(focus, self._pins, self._read)
        self._place_panel.show(shown, self._on_story_pressed)
        self._hang_the_wallpaper(focus, shown.name)
        logger.debug(
            log_markers.ATLAS_FOCUS_ON.format(
                kind="pin" if isinstance(focus, Pin) else "region",
                name=shown.name,
                counts=shown.counts,
            )
        )
        if isinstance(focus, Pin):
            marks = count_marks(line.read for line in shown.stories)
            logger.debug(
                log_markers.ATLAS_STORY_MARKS.format(
                    name=shown.name,
                    finished=marks.finished,
                    part_read=marks.part_read,
                    unread=marks.unread,
                )
            )

    def _hang_the_wallpaper(self, focus: Region | Pin, name: str) -> None:
        """Pick the pictures for the place the focus has come to; put each up once loaded.

        Those already up stay until then, and stay for as long as the focus does:
        going into the place's stories and out again changes nothing.
        """
        if focus == self._wallpaper_for:
            return
        self._wallpaper_for = focus
        picked = pick_wallpaper(focus, self._pins, self._image_selector)
        self._load_wallpaper(picked, name, self._wallpaper_loader, _BEHIND_THE_PLACE)
        if self.pages_across > 1:
            # The one picture is behind both pages.
            self._map_wallpaper_loader.cancel()
            self.map_wallpaper_texture = None
            return
        another = pick_another_wallpaper(focus, self._pins, self._image_selector, picked)
        self._load_wallpaper(another, name, self._map_wallpaper_loader, _BEHIND_THE_MAP)

    def _hang_the_wallpaper_again(self, *_args: object) -> None:
        """Pick again when the layout changes with the atlas open."""
        cursor = self._cursor
        if not self._is_open or cursor is None or cursor.focus is None:
            return
        self._wallpaper_for = None
        self._hang_the_wallpaper(cursor.focus, _name_of(cursor.focus))

    def _load_wallpaper(
        self, picked: ImageInfo, name: str, loader: PanelTextureLoader, hung: _Hung
    ) -> None:
        """Load a picture off the UI thread and put it up where it is to hang."""
        filename = picked.filename
        if filename is None:
            return
        logger.debug(
            hung.picked.format(
                name=name,
                image=filename.name,
                title="" if picked.from_title is None else picked.from_title.name,
            )
        )
        timing = Timing()

        def put_up(texture: Texture | None, error: Exception | None) -> None:
            if error is not None:
                # Raised here, on the Kivy clock, one bad picture would end the app:
                # the wallpaper already up stays.
                logger.error(log_markers.IMAGE_LOAD_FAILED.format(filename=filename, error=error))
                return
            setattr(self, hung.texture, texture)
            logger.debug(
                hung.up.format(
                    name=name, image=filename.name, elapsed=timing.get_elapsed_time_with_unit()
                )
            )

        # A load already on its way is overtaken by this one, and never delivered.
        loader.load_texture(filename, put_up)

    def _act_on(self, outcome: Outcome, *, by_keyboard: bool) -> None:
        """Draw what a key or a tap did, and log it."""
        cursor = self._cursor
        assert cursor is not None  # A key or a tap reaches an open atlas only.
        if outcome is Outcome.TO_THE_BAR:
            self._enter_menu_mode()
        elif outcome is Outcome.OPEN_STORY:
            self._open_the_story(by_keyboard=by_keyboard)
        elif outcome in (Outcome.INTO_REGION, Outcome.OUT_OF_REGION):
            entered = outcome is Outcome.INTO_REGION
            marker = log_markers.ATLAS_REGION_ENTERED if entered else log_markers.ATLAS_REGION_LEFT
            # The region gone into is the map now shown; the one left has the focus.
            logger.info(
                marker.format(name=cursor.atlas_map.name if entered else _name_of(cursor.focus))
            )
            self._show_the_map()
        elif outcome is Outcome.FOCUS:
            self._show_the_focus()
            self._place_panel.focus_story(None)
        elif outcome in (Outcome.INTO_STORIES, Outcome.OUT_OF_STORIES, Outcome.STORY):
            if outcome is not Outcome.STORY:
                entered = outcome is Outcome.INTO_STORIES
                marker = (
                    log_markers.ATLAS_STORIES_ENTERED if entered else log_markers.ATLAS_STORIES_LEFT
                )
                logger.info(marker.format(name=_name_of(cursor.focus)))
            self._light_the_back_button()
            self._place_panel.focus_story(cursor.story_index)

    def _light_the_back_button(self) -> None:
        """Light the bar's Back button while there is a list or a region to go back out of."""
        cursor = self._cursor
        assert cursor is not None
        self.can_go_back = cursor.atlas_map.region is not None or cursor.story_index is not None

    def _open_the_story(self, *, by_keyboard: bool) -> None:
        """Close the atlas and hand the story that has the focus to the main screen.

        The atlas opens next where it is now. On the story, with its ring, when the
        keys opened it; on its pin, with no ring on any row, when a tap did: a ring
        says where the keys are, and the keys were never on that row.
        """
        cursor = self._cursor
        assert cursor is not None
        pin, index = cursor.pin, cursor.story_index
        assert pin is not None  # A story has the focus only within a pin's list.
        assert index is not None
        line = place_shown(pin, self._pins, self._read).stories[index]
        logger.info(log_markers.ATLAS_STORY_OPENING.format(title=line.title.name, place=pin.label))
        if not by_keyboard:
            cursor.back()  # out of the pin's stories, onto the pin
        self.close(for_a_story=True)
        self._on_open_story(line.title, line.pages, keyboard_initiated=by_keyboard)

    # --- Taps ------------------------------------------------------------

    def _on_mark_pressed(self, thing: Region | Pin) -> None:
        """Take a tap on a region's name or on a pin."""
        if self._cursor is not None:
            self._act_on(self._cursor.choose(thing), by_keyboard=False)

    def _on_story_pressed(self, index: int) -> None:
        """Take a tap on a story's row."""
        if self._cursor is not None:
            self._act_on(self._cursor.choose_story(index), by_keyboard=False)

    def go_back(self) -> None:
        """Do what the bar's Back button does: leave the stories, or the region."""
        if self._cursor is None:
            return
        outcome = self._cursor.back()
        # On the world there is nothing to go back out of: the button is greyed.
        if outcome is not Outcome.TO_THE_BAR:
            self._act_on(outcome, by_keyboard=False)

    # --- Keyboard --------------------------------------------------------

    def _on_key_down(
        self, _window: object, key: int, _scancode: int, _codepoint: str, _modifier: list[str]
    ) -> bool:
        return self._handle_reader_key(key)

    @override
    def _handle_reading_key(self, key: int) -> bool:
        """Handle a key while not in the action bar.

        The arrows, Return and Escape are the cursor's (``core.atlas_cursor``). Escape
        with nothing left to leave lands the keys on the bar's Close button, and
        Return there closes: one rule for every screen with an X. Unlike By the
        Numbers, no arrow closes or reaches the bar.
        """
        if self._cursor is None:
            return False
        if not (is_escape_key(key) or key in (KEY_ENTER, KEY_NUMPAD_ENTER, *ARROW_KEYS)):
            return False
        self._act_on(self._cursor.press(key), by_keyboard=True)
        return True

    def on_touch_down(self, touch: object) -> bool:
        """Clear the action bar's menu on a touch, then handle the touch as usual."""
        self._clear_menu_on_touch()
        return bool(super().on_touch_down(touch))


def _name_of(thing: Region | Pin | None) -> str:
    """Return the name the log gives a region or a pin; nothing for nothing."""
    if thing is None:
        return ""
    return thing.label if isinstance(thing, Pin) else thing.name


def get_atlas_screen(
    screen_name: str,
    font_manager: FontManager,
    image_selector: ImageSelector,
    read_states: Callable[[], ReadStates],
    on_close_screen: Callable[[], None],
    on_open_story: OpenStory,
) -> AtlasScreen:
    """Load the atlas's kv and build the screen.

    Args:
        screen_name: The name the screen manager knows the screen by.
        font_manager: Supplies the action bar's title size.
        image_selector: The app's image selector, which picks the wallpaper.
        read_states: Returns which stories are finished and which left mid-way,
            asked at every open.
        on_close_screen: Called to hand the window back to the main screen.
        on_open_story: Called, once the atlas has closed, to select a story chosen
            from it.

    Returns:
        The atlas screen, not yet opened.

    """
    Builder.load_file(str(ATLAS_SCREEN_KV_FILE))

    return AtlasScreen(
        font_manager,
        image_selector,
        read_states,
        on_close_screen,
        on_open_story,
        name=screen_name,
    )

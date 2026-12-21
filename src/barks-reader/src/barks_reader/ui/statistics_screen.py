from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.uix.widget import Widget


from barks_kivy_ui.scrolling import ReaderDropDown
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    ListProperty,
    StringProperty,
)
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.togglebutton import ToggleButton
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.focus_cursors import wrapped
from barks_reader.core.keys import KEY_ENTER, KEY_LEFT, KEY_NUMPAD_ENTER, KEY_RIGHT, is_escape_key
from barks_reader.core.main_layout import MainLayoutMode
from barks_reader.core.statistics_series import (
    CHART_FILES,
    CHART_GROUND,
    CHART_ITEMS,
    MOST_FREQUENT_ITEM,
    page_chart_file,
    wordcloud_items,
)

from .reader_keyboard_nav import (
    DROPDOWN_DISMISSED_LOG,
    MENU_FOCUS_HIGHLIGHT_GROUP,
    DropdownNavMixin,
    clear_focus_in_list,
    open_dropdown,
    update_focus_in_list,
)

STATISTICS_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

# The word table and the word clouds are drawn on white.
WORD_IMAGE_GROUND = (1.0, 1.0, 1.0, 1.0)


class StatMenuButton(ToggleButton):
    """A tab button for the Statistics action bar: a press on the active tab leaves it down."""

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("allow_no_selection", False)
        super().__init__(**kwargs)


class StatisticsScreen(FloatLayout, DropdownNavMixin):
    """Screen that shows pre-rendered statistics PNG charts.

    A top action bar of StatMenuButton tabs lets the user choose which chart to
    display. The selected chart is shown as a Kivy Image below the bar.
    The first item is auto-selected whenever the screen becomes visible.
    The last button opens a dropdown for word-statistics sub-items.
    """

    is_visible = BooleanProperty(defaultvalue=False)
    # The colour painted round the image on show, which is the image's own ground: an
    # image keeps its shape in a window of another, and the bands beside it must not show.
    image_ground = ListProperty(CHART_GROUND)
    # The main screen's layout ("single" or "spread"), which the main screen sets. On
    # the spread this screen is the right-hand page, and a chart is shown in its
    # page-shaped drawing: a wide one filled two fifths of the page.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)

    def __init__(self, statistics_dir: Path, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._statistics_dir = statistics_dir
        self._stat_buttons: list[StatMenuButton] = []
        self._word_stat_button: StatMenuButton | None = None
        # The tab whose chart is on show: the one tab marked down, whatever was pressed.
        self._shown_tab: StatMenuButton | None = None
        # The image asked for, and the file shown for it: on the spread a chart's
        # page-shaped drawing, not the wide one asked for.
        self._shown_stat: Path | None = None
        self._loaded_stat: Path | None = None
        self._word_stat_dropdown = None
        self._word_stat_opened = False
        self._nav_active: bool = False
        self._nav_on_exit_request: Callable | None = None
        self._nav_focused_idx: int = 0
        self._setup_dropdown_nav()
        self._build_menu()

    def _build_menu(self) -> None:
        menu_layout = self.ids.stat_menu_layout
        for label, filename in CHART_ITEMS:
            btn = StatMenuButton(text=label, group="stats")
            btn.bind(on_press=lambda b, f=filename: self._show_tab_stat(b, f))
            menu_layout.add_widget(btn)
            self._stat_buttons.append(btn)

        word_stat_btn = StatMenuButton(text="Word Statistics", group="stats")
        word_stat_btn.bind(on_press=self._on_word_stat_button_pressed)
        menu_layout.add_widget(word_stat_btn)
        self._stat_buttons.append(word_stat_btn)
        self._word_stat_button = word_stat_btn

        self._word_stat_dropdown = ReaderDropDown(auto_width=False, width=dp(160))
        items = [MOST_FREQUENT_ITEM, *wordcloud_items(self._statistics_dir)]
        for label, filename in items:
            btn = Button(
                text=label,
                size_hint_y=None,
                height=dp(40),
                background_color=(0.12, 0.12, 0.12, 1),
                color=(1, 1, 1, 1),
            )
            btn.bind(on_release=lambda _b, f=filename: self._word_stat_dropdown.select(f))
            self._word_stat_dropdown.add_widget(btn)
        self._word_stat_dropdown.bind(on_select=self._on_word_stat_selected)
        self._word_stat_dropdown.bind(on_dismiss=self._on_dropdown_dismissed)

    def _mark_shown_tab(self, tab: StatMenuButton | None) -> None:
        """Mark `tab` as the one whose chart is on show, and every other tab as not.

        Each tab is set here, not left to the toggle group: setting one tab's state
        releases no other, so a tab set down beside a pressed one left two marked.
        """
        self._shown_tab = tab
        for button in self._stat_buttons:
            button.state = "down" if button is tab else "normal"

    def _show_tab_stat(self, tab: StatMenuButton, filename: str) -> None:
        self._mark_shown_tab(tab)
        self.show_stat(self._statistics_dir / filename)

    def _on_word_stat_button_pressed(self, button: StatMenuButton) -> None:
        # The press marked this tab and released the one on show, with nothing yet
        # chosen from the list: the mark goes back until a word statistic is picked.
        self._mark_shown_tab(self._shown_tab)
        self._word_stat_opened = open_dropdown(self._word_stat_dropdown, button)

    def _on_word_stat_selected(self, _dropdown: object, filename: str) -> None:
        self._mark_shown_tab(self._word_stat_button)
        self.show_stat(self._statistics_dir / filename)

    def on_is_visible(self, _instance: Self, value: bool) -> None:
        """Auto-select the first stat item when the screen becomes visible."""
        if value:
            self._on_screen_activated()

    def _on_screen_activated(self) -> None:
        if not self._stat_buttons:
            return
        _, filename = CHART_ITEMS[0]
        self._show_tab_stat(self._stat_buttons[0], filename)

    def show_stat(self, png_path: Path) -> None:
        """Load and display the given PNG in the image widget below the bar.

        On the two-page spread a chart is shown in its page-shaped drawing.

        Args:
            png_path: Absolute path to the statistics PNG image to display: for a
                chart, its wide drawing.

        """
        stat_image = self.ids.stat_image
        is_chart = png_path.name in CHART_FILES.values()
        self.image_ground = CHART_GROUND if is_chart else WORD_IMAGE_GROUND
        self._shown_stat = png_path
        png_path = self._in_the_layouts_shape(png_path)
        self._loaded_stat = png_path
        if png_path.is_file():
            logger.debug(log_markers.STATISTICS_LOADING_IMAGE.format(path=png_path))
            # The charts are made once, before the app runs: a reload on top of
            # setting the source decoded each one twice.
            stat_image.source = str(png_path)
        else:
            logger.warning(f'Statistics: image not found: "{png_path}".')
            stat_image.source = ""

    def _in_the_layouts_shape(self, png_path: Path) -> Path:
        """Return a chart's page-shaped drawing on the spread, and any other image as it is.

        A data pack made before the charts were drawn twice has only the wide ones:
        there the wide one is shown on the spread too.
        """
        on_the_spread = self.layout_mode == MainLayoutMode.SPREAD.value
        if on_the_spread and png_path.name in CHART_FILES.values():
            page_shaped = png_path.with_name(page_chart_file(png_path.name))
            if page_shaped.is_file():
                return page_shaped
        return png_path

    def on_layout_mode(self, _instance: Self, _mode: str) -> None:
        """Show the image on show in the new layout's shape, if that is another file."""
        shown = self._shown_stat
        if not self.is_visible or shown is None:
            return  # a hidden screen shows its first chart afresh when it is next seen
        if self._in_the_layouts_shape(shown) != self._loaded_stat:
            self.show_stat(shown)

    # --- DropdownNavMixin hooks ---

    _dropdown_wraps: bool = False  # a list: it stops at its ends

    def _get_dropdown_buttons(self) -> list[Button]:
        """Return dropdown buttons in visual top-to-bottom order."""
        # Kivy stores children in reverse order; reverse to get visual top-to-bottom.
        buttons = list(reversed(self._word_stat_dropdown.container.children))
        return [b for b in buttons if hasattr(b, "trigger_action")]

    def _dismiss_dropdown(self) -> None:
        self._word_stat_dropdown.dismiss()

    def _enter_dropdown_nav(self, initial_idx: int = 0) -> None:
        super()._enter_dropdown_nav(initial_idx)
        logger.debug(log_markers.STATISTICS_ENTERED_DROPDOWN)

    def _on_dropdown_dismissed(self, _dropdown: Widget | None) -> None:
        """Override to match Kivy's on_dismiss callback signature (no ActionBarNavMixin)."""
        logger.debug(DROPDOWN_DISMISSED_LOG)
        if self._dropdown_nav_mode:
            self._exit_dropdown_nav()
            logger.debug(log_markers.STATISTICS_EXITED_DROPDOWN)

    # --- Keyboard navigation ---

    def enter_nav_focus(self, on_exit_request: Callable) -> None:
        """Enter keyboard navigation mode, focusing the first tab button."""
        self._take_keys_at_tab(0, on_exit_request)

    def exit_nav_focus(self) -> None:
        """Exit keyboard navigation mode and clean up all highlights."""
        clear_focus_in_list(self._stat_buttons, MENU_FOCUS_HIGHLIGHT_GROUP)
        if self._dropdown_nav_mode:
            self._exit_dropdown_nav()
        # Only a list on screen: Kivy's dismiss dispatches on_dismiss for one that is
        # not, and "Dropdown dismissed." was logged for a list never opened.
        if self._word_stat_dropdown and self._word_stat_dropdown.parent is not None:
            self._word_stat_dropdown.dismiss()
        self._nav_active = False
        logger.debug(log_markers.STATISTICS_EXITED_NAV)

    def handle_key(self, key: int) -> bool:
        """Handle a keyboard key. Return True if consumed."""
        if not self._nav_active:
            return False
        if self._dropdown_nav_mode:
            return self._handle_dropdown_key(key)
        return self._handle_tab_key(key)

    def has_list_open_without_the_keys(self) -> bool:
        """Return whether the word statistics list is open on screen and not the keys'."""
        dropdown = self._word_stat_dropdown
        return dropdown is not None and dropdown.parent is not None and not self._dropdown_nav_mode

    def close_open_list(self) -> None:
        """Close the word statistics list."""
        assert self._word_stat_dropdown is not None
        self._word_stat_dropdown.dismiss()

    def take_keys_onto_open_list(self, on_exit_request: Callable) -> None:
        """Take the keys onto the open word statistics list, the ring on its first row.

        The tab row's ring sits on the list's own tab under it, where the keys land
        when the list closes.

        Args:
            on_exit_request: Called when the keys ask to leave the screen.

        """
        assert self._word_stat_button is not None
        self._take_keys_at_tab(self._stat_buttons.index(self._word_stat_button), on_exit_request)
        self._enter_dropdown_nav()

    def _take_keys_at_tab(self, tab_idx: int, on_exit_request: Callable) -> None:
        self._nav_on_exit_request = on_exit_request
        self._nav_active = True
        self._nav_focused_idx = tab_idx
        update_focus_in_list(self._stat_buttons, self._nav_focused_idx, MENU_FOCUS_HIGHLIGHT_GROUP)
        logger.debug(log_markers.STATISTICS_ENTERED_NAV)

    def _handle_tab_key(self, key: int) -> bool:
        if key == KEY_RIGHT:
            self._move_tab_focus(1)
        elif key == KEY_LEFT:
            self._move_tab_focus(-1)
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._activate_focused_tab()
        elif is_escape_key(key):
            if self._nav_on_exit_request:
                self._nav_on_exit_request()
        else:
            return False
        return True

    def _move_tab_focus(self, delta: int) -> None:
        self._nav_focused_idx = wrapped(self._nav_focused_idx, delta, len(self._stat_buttons))
        update_focus_in_list(self._stat_buttons, self._nav_focused_idx, MENU_FOCUS_HIGHLIGHT_GROUP)

    def _activate_focused_tab(self) -> None:
        btn = self._stat_buttons[self._nav_focused_idx]
        self._word_stat_opened = False
        btn.trigger_action()
        if btn is self._word_stat_button and self._word_stat_opened:
            Clock.schedule_once(lambda _dt: self._enter_dropdown_nav(), 0)

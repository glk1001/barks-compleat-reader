from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Self, cast, override

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from kivy.input import MotionEvent
    from kivy.uix.widget import Widget


from barks_kivy_ui.scrolling import ReaderDropDown
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    StringProperty,
)
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.togglebutton import ToggleButton
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.circulation_statistics import CIRCULATION_ITEMS
from barks_reader.core.focus_cursors import wrapped
from barks_reader.core.keys import KEY_ENTER, KEY_LEFT, KEY_NUMPAD_ENTER, KEY_RIGHT, is_escape_key
from barks_reader.core.main_layout import MainLayoutMode
from barks_reader.core.speech_statistics import CLOUD_ITEMS, SPEECH_ITEMS
from barks_reader.core.statistics_series import (
    CHARACTER_ITEMS,
    CHART_ITEMS,
    PAY_ITEMS,
    items_in,
    page_chart_file,
)

from .reader_keyboard_nav import (
    DROPDOWN_DISMISSED_LOG,
    MENU_FOCUS_HIGHLIGHT_GROUP,
    DropdownNavMixin,
    clear_focus_in_list,
    open_dropdown,
    update_focus_in_list,
)
from .tap_targets import Rect, window_rect
from .ui_helpers import is_tap

STATISTICS_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

# The tabs that open a list of images in place of showing one: the charts of what
# Barks was paid, those of the characters, those of how many copies were printed and
# sold, those of who says what, and the word clouds.
PAY_MENU = "Pay"
CHARACTERS_MENU = "Characters"
CIRCULATION_MENU = "Circulation"
SPEECH_MENU = "Speech"
WORD_CLOUDS_MENU = "Word Clouds"
# A list's width in dp: room for its longest row, "Who Does the Thinking".
LIST_WIDTH_DP = 200


# The halves of the image a tap steps from, as a GUI test names them.
PREVIOUS_IMAGE_REGION = "previous image"
NEXT_IMAGE_REGION = "next image"

# What a tab's share of the row allows on each side of its longest word, in letters.
_TAB_MARGIN_LETTERS = 2


def tab_weight(label: str) -> int:
    """Return a tab's share of the tab row's width: room for its longest word.

    A label breaks at its spaces, so the widest thing a tab must hold is one word.
    With the tabs all one width, a tenth tab left "Characters" and "Circulation" a
    letter too wide on the spread's page, and each was cut in two.

    Args:
        label: The tab's label.

    Returns:
        The letters of the label's longest word, and a margin; the margin alone for
        a tab with no label.

    """
    return max((len(word) for word in label.split()), default=0) + _TAB_MARGIN_LETTERS


class StatMenuButton(ToggleButton):
    """A tab button for the Statistics action bar: a press on the active tab leaves it down.

    A tab is as wide as its longest word asks, as a share of the row (``tab_weight``).
    """

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("allow_no_selection", False)
        super().__init__(**kwargs)
        self.size_hint_x = tab_weight(self.text)


@dataclass(frozen=True, slots=True)
class ListTab:
    """A tab that opens a list of images, the list it opens, and its rows' files in order."""

    button: StatMenuButton
    dropdown: ReaderDropDown
    files: tuple[str, ...]


class StatisticsScreen(FloatLayout, DropdownNavMixin):
    """Screen that shows pre-rendered statistics PNG charts and word clouds.

    A top action bar of StatMenuButton tabs lets the user choose which chart to
    display. The selected chart is shown as a Kivy Image below the bar.
    The first item is auto-selected whenever the screen becomes visible.
    The last five tabs each open a list in place of showing an image: the charts of
    the pay, of the characters, of the circulation and of the speech, and the word
    clouds. A list has a row for each of its images that is in the statistics folder,
    so a data pack made before an image was has no row for it, and no tab for a list
    of no rows.

    Left and Right, and a tap on the right or the left half of the image, show the
    next image or the one before, through every tab's chart and every list's rows in
    the order of the menu, and round at the ends (``step_stat``): the 30-odd images
    behind the lists were three keys apart. The ring follows, on the tab of the
    image on show. Return on a list's tab still opens the list, to go straight to a
    row.
    """

    is_visible = BooleanProperty(defaultvalue=False)
    # The main screen's layout ("single" or "spread"), which the main screen sets. On
    # the spread this screen is the right-hand page, and an image is shown in its
    # page-shaped drawing: a wide one filled two fifths of the page.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)

    def __init__(self, statistics_dir: Path, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._statistics_dir = statistics_dir
        self._stat_buttons: list[StatMenuButton] = []
        self._list_tabs: list[ListTab] = []
        # Every image the menu can show, in its order, each with the tab marked for it.
        self._sequence: list[tuple[StatMenuButton, str]] = []
        # The list tab last pressed: the list the keys' dropdown navigation is of.
        self._pressed_list_tab: ListTab | None = None
        self._list_opened = False
        # The tab whose chart is on show: the one tab marked down, whatever was pressed.
        self._shown_tab: StatMenuButton | None = None
        # The image asked for, and the file shown for it: on the spread its
        # page-shaped drawing, not the wide one asked for.
        self._shown_stat: Path | None = None
        self._loaded_stat: Path | None = None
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
            self._sequence.append((btn, filename))

        for title, items in (
            (PAY_MENU, PAY_ITEMS),
            (CHARACTERS_MENU, CHARACTER_ITEMS),
            (CIRCULATION_MENU, CIRCULATION_ITEMS),
            (SPEECH_MENU, SPEECH_ITEMS),
            (WORD_CLOUDS_MENU, CLOUD_ITEMS),
        ):
            rows = items_in(self._statistics_dir, items)
            if rows:  # a data pack from before these images has no tab for them
                self._add_list_tab(title, rows)

    def _add_list_tab(self, title: str, items: Sequence[tuple[str, str]]) -> None:
        """Add a tab that opens a list of images, a row for each of `items`."""
        button = StatMenuButton(text=title, group="stats")
        dropdown = ReaderDropDown(auto_width=False, width=dp(LIST_WIDTH_DP))
        tab = ListTab(button, dropdown, tuple(filename for _label, filename in items))
        self._sequence.extend((button, filename) for filename in tab.files)
        button.bind(on_press=lambda _b, t=tab: self._on_list_tab_pressed(t))
        self.ids.stat_menu_layout.add_widget(button)
        self._stat_buttons.append(button)
        self._list_tabs.append(tab)

        for label, filename in items:
            row = Button(
                text=label,
                size_hint_y=None,
                height=dp(40),
                background_color=(0.12, 0.12, 0.12, 1),
                color=(1, 1, 1, 1),
            )
            row.bind(on_release=lambda _b, f=filename: dropdown.select(f))
            dropdown.add_widget(row)
        dropdown.bind(on_select=lambda _d, f, t=tab: self._on_list_item_selected(t, f))
        dropdown.bind(on_dismiss=self._on_dropdown_dismissed)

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

    def _on_list_tab_pressed(self, tab: ListTab) -> None:
        # The press marked this tab and released the one on show, with nothing yet
        # chosen from the list: the mark goes back until a row of the list is picked.
        self._mark_shown_tab(self._shown_tab)
        self._pressed_list_tab = tab
        self._list_opened = open_dropdown(tab.dropdown, tab.button)

    def _on_list_item_selected(self, tab: ListTab, filename: str) -> None:
        self._mark_shown_tab(tab.button)
        self.show_stat(self._statistics_dir / filename)

    def step_stat(self, delta: int) -> None:
        """Show the image after the one on show, or the one before it, in the menu's order.

        The order is every tab's chart and every list's rows, as the menu has them,
        and it goes round at its ends. The tab of the new image is marked, and has
        the ring if the keys are on the tabs. An open list is closed.

        Args:
            delta: 1 for the next image, -1 for the one before.

        """
        if not self._sequence:
            return
        shown = self._shown_stat.name if self._shown_stat is not None else None
        files = [filename for _tab, filename in self._sequence]
        index = wrapped(files.index(shown), delta, len(files)) if shown in files else 0
        tab, filename = self._sequence[index]
        self.close_open_list()
        way = log_markers.STATISTICS_STEP_ON if delta > 0 else log_markers.STATISTICS_STEP_BACK
        logger.debug(log_markers.STATISTICS_STEPPED.format(way=way, name=filename))
        self._show_tab_stat(tab, filename)
        if self._nav_active:
            self._nav_focused_idx = self._stat_buttons.index(tab)
            update_focus_in_list(
                self._stat_buttons, self._nav_focused_idx, MENU_FOCUS_HIGHLIGHT_GROUP
            )

    @override
    def on_touch_down(self, touch: MotionEvent) -> bool:
        """Step the images for a tap on the one on show: its right half on, its left back.

        A wheel tick's position says nothing of which way to step, and a hidden
        screen takes no tap. A tap on the tab row is the tabs' own.
        """
        image = self.ids.stat_image
        if self.is_visible and is_tap(touch) and image.collide_point(touch.x, touch.y):
            self.step_stat(1 if touch.x >= self._middle_of_the_image() else -1)
            return True
        return bool(super().on_touch_down(touch))

    def _middle_of_the_image(self) -> float:
        """Return the x a tap steps on from, and back short of: the one figure for both.

        The image's own box, which is the screen's width: the bands beside a page
        shaped drawing in a wide window step too.
        """
        image = self.ids.stat_image
        return image.x + image.width / 2

    def tap_target_regions(self) -> dict[str, Rect]:
        """Return the halves of the image a tap steps from, for a GUI test to tap."""
        if not self.is_visible:
            return {}
        image = self.ids.stat_image
        middle = self._middle_of_the_image()
        halves = {
            PREVIOUS_IMAGE_REGION: (image.x, middle - image.x),
            NEXT_IMAGE_REGION: (middle, image.x + image.width - middle),
        }
        return {
            name: window_rect(self, x, image.y, width, image.height)
            for name, (x, width) in halves.items()
        }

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

        On the two-page spread an image is shown in its page-shaped drawing.

        Args:
            png_path: Absolute path to the statistics PNG image to display: its wide
                drawing.

        """
        stat_image = self.ids.stat_image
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
        """Return an image's page-shaped drawing on the spread, and its wide one off it.

        A data pack made before the charts were drawn twice has only the wide ones:
        there the wide one is shown on the spread too.
        """
        if self.layout_mode == MainLayoutMode.SPREAD.value:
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
        """Return the pressed list's buttons in visual top-to-bottom order."""
        if self._pressed_list_tab is None:
            return []
        # Kivy stores children in reverse order; reverse to get visual top-to-bottom.
        buttons = list(reversed(self._pressed_list_tab.dropdown.container.children))
        return [b for b in buttons if hasattr(b, "trigger_action")]

    def _dismiss_dropdown(self) -> None:
        self.close_open_list()

    def _scroll_to_dropdown_button(self, btn: object) -> None:
        # A window too short for the whole list cuts it short, and it scrolls: the
        # ring must not walk out of sight.
        if self._pressed_list_tab is not None:
            self._pressed_list_tab.dropdown.scroll_into_view(cast("Widget", btn))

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
        """Enter keyboard navigation mode, the ring on the tab of the image on show.

        Left and Right step from that image, so the ring starts where they do: on
        the first tab it sat away from a cloud a tap had chosen.
        """
        shown = self._shown_tab
        tab_idx = self._stat_buttons.index(shown) if shown in self._stat_buttons else 0
        self._take_keys_at_tab(tab_idx, on_exit_request)

    def exit_nav_focus(self) -> None:
        """Exit keyboard navigation mode and clean up all highlights."""
        clear_focus_in_list(self._stat_buttons, MENU_FOCUS_HIGHLIGHT_GROUP)
        if self._dropdown_nav_mode:
            self._exit_dropdown_nav()
        self.close_open_list()
        self._nav_active = False
        logger.debug(log_markers.STATISTICS_EXITED_NAV)

    def handle_key(self, key: int) -> bool:
        """Handle a keyboard key. Return True if consumed."""
        if not self._nav_active:
            return False
        if self._dropdown_nav_mode:
            return self._handle_dropdown_key(key)
        return self._handle_tab_key(key)

    def _open_list_tab(self) -> ListTab | None:
        """Return the list tab whose list is on screen, if one is."""
        return next((tab for tab in self._list_tabs if tab.dropdown.parent is not None), None)

    def has_list_open_without_the_keys(self) -> bool:
        """Return whether a list of the tab row is open on screen and not the keys'."""
        return self._open_list_tab() is not None and not self._dropdown_nav_mode

    def close_open_list(self) -> None:
        """Close the list that is open, if one is.

        Only a list on screen: Kivy's dismiss dispatches on_dismiss for one that is
        not, and "Dropdown dismissed." was logged for a list never opened.
        """
        tab = self._open_list_tab()
        if tab is not None:
            tab.dropdown.dismiss()

    def take_keys_onto_open_list(self, on_exit_request: Callable) -> None:
        """Take the keys onto the open list, the ring on its first row.

        The tab row's ring sits on the list's own tab under it, where the keys land
        when the list closes.

        Args:
            on_exit_request: Called when the keys ask to leave the screen.

        """
        tab = self._open_list_tab()
        assert tab is not None
        self._pressed_list_tab = tab
        self._take_keys_at_tab(self._stat_buttons.index(tab.button), on_exit_request)
        self._enter_dropdown_nav()

    def _take_keys_at_tab(self, tab_idx: int, on_exit_request: Callable) -> None:
        self._nav_on_exit_request = on_exit_request
        self._nav_active = True
        self._nav_focused_idx = tab_idx
        update_focus_in_list(self._stat_buttons, self._nav_focused_idx, MENU_FOCUS_HIGHLIGHT_GROUP)
        logger.debug(log_markers.STATISTICS_ENTERED_NAV)

    def _handle_tab_key(self, key: int) -> bool:
        if key == KEY_RIGHT:
            self.step_stat(1)
        elif key == KEY_LEFT:
            self.step_stat(-1)
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._activate_focused_tab()
        elif is_escape_key(key):
            if self._nav_on_exit_request:
                self._nav_on_exit_request()
        else:
            return False
        return True

    def _activate_focused_tab(self) -> None:
        btn = self._stat_buttons[self._nav_focused_idx]
        self._list_opened = False
        btn.trigger_action()  # a list tab's press opens its list, and says so
        if self._list_opened:
            row = self._row_on_show(self._pressed_list_tab)
            Clock.schedule_once(lambda _dt: self._enter_dropdown_nav(row), 0)

    def _row_on_show(self, tab: ListTab | None) -> int:
        """Return the row of a list whose image is on show; its first if none is.

        The keys open a list with the ring there, so Up and Down go on from the
        image they stepped to.
        """
        shown = self._shown_stat.name if self._shown_stat is not None else None
        if tab is None or shown not in tab.files:
            return 0
        return tab.files.index(shown)

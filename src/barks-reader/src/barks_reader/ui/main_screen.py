from __future__ import annotations

import os
import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, override

from barks_fantagraphics.barks_titles import STR_TITLE_TO_ENUM
from barks_fantagraphics.fanta_comics_info import get_fanta_info
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.factory import Factory
from kivy.metrics import dp
from kivy.properties import BooleanProperty, StringProperty  # ty: ignore[import-not-found]
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import Screen
from kivy.uix.textinput import TextInput
from loguru import logger

from barks_reader.core import data_pack, log_markers
from barks_reader.core.config_info import IS_COMPILED, get_app_exe_dir
from barks_reader.core.data_pack import (
    INSTALL_DATA_PACK_ARG,
    UPDATE_DATA_PACK_TITLE,
    UpdateCheck,
    UpdateStatus,
)
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    is_escape_key,
    is_escape_key_for_text_input,
)
from barks_reader.core.main_layout import MainLayoutMode, content_aspect_ratio, page_width
from barks_reader.core.navigation.view_states import ViewStates
from barks_reader.core.read_cue import count_comic_opened, is_read_cue_shown
from barks_reader.core.reader_consts_and_types import (
    APP_TITLE,
    COMIC_BEGIN_PAGE,
    INTRO_HOW_TO_TEXT,
)
from barks_reader.core.reader_formatter import get_action_bar_title
from barks_reader.core.reader_settings import BARKS_READER_SECTION, READ_CUE
from barks_reader.core.reader_utils import (
    get_title_str_from_reader_icon_file,
)
from barks_reader.core.settings_notifier import settings_notifier
from barks_reader.core.user_error_types import (
    ErrorTypes,
    TitleNotInFantaInfoError,
    get_volume_not_available_error_info,
)
from barks_reader.core.view_request import ImageThemesChange, ImageThemesToUse
from barks_reader.core.window_minimum import (
    is_screen_too_small,
    is_screen_warning_suppressed,
    screen_size_key,
    screen_warning_text,
)

from .about_box import show_about_box
from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .main_screen_components import build_main_screen_components
from .platform_window_utils import WindowManager, set_titlebar_drag_region
from .popup_frame import PopupFrame
from .popup_widgets import open_confirm_popup, open_message_popup
from .reader_keyboard_nav import (
    MENU_FOCUS_HIGHLIGHT_GROUP,
    ActionBarNavMixin,
    DropdownNavMixin,
    clear_focus_highlight,
    draw_focus_highlight,
    open_dropdown,
)
from .reader_screens import ReaderScreen
from .reader_tree_builder import ReaderTreeBuilder
from .settings_keyboard_nav import SettingsKeyboardNav
from .system_info_box import gather_system_info, show_system_info_box

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_tags import Tags
    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.comics_database import ComicsDatabase
    from kivy.clock import ClockEvent
    from kivy.uix.button import Button
    from kivy.uix.widget import Widget

    from barks_reader.core.filtered_title_lists import FilteredTitleLists
    from barks_reader.core.image_selector import ImageSelector
    from barks_reader.core.read_state import ReadStates
    from barks_reader.core.reader_settings import ReaderSettings

    from .comic_book_reader import ComicBookReaderScreen
    from .font_manager import FontManager
    from .index_screen import IndexScreen
    from .reader_screens import ScreenSwitchers
    from .screen_bundle import ScreenBundle
    from .search_screen import SearchScreen
    from .tree_view_nodes import ReaderTreeBuilderEventDispatcher
    from .user_error_handler import UserErrorHandler

MAIN_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")


def _text_input_has_focus() -> bool:
    """Report whether a TextInput currently holds a keyboard (a search box, a settings path)."""
    return _focused_text_input() is not None


def _key_leaves_single_line_box(key: int) -> bool:
    """Report whether `key` is the remote's way out of the focused one-line box.

    Down, or Right with the cursor at the text's end: a one-line box has no use
    for either there, and the screen behind it (the search screen) takes them to
    move on to its results. Every other key, Up included, stays with the box.
    """
    box = _focused_text_input()
    if box is None or box.multiline:
        return False
    if key == KEY_DOWN:
        return True
    return key == KEY_RIGHT and box.cursor_index() >= len(box.text)


def _focused_text_input() -> TextInput | None:
    """Return the TextInput that currently holds a keyboard, or None.

    Kivy attaches the requesting widget to the ``target`` of the keyboard it hands
    out and clears the widget's ``focus`` when it releases it, so this reflects the
    live focus state regardless of how the box was focused (mouse or keyboard).
    Which keyboard depends on the mode: the system keyboard alone by default, and
    with the virtual keyboard on, the docked on-screen one in ``Window._keyboards``
    - the system keyboard's target stays None then, and reading only it let the
    tree act on every key typed into a search box.
    """
    registry = getattr(Window, "_keyboards", None)
    keyboards = list(registry.values()) if isinstance(registry, dict) else []
    if not keyboards:
        keyboards = [getattr(Window, "_system_keyboard", None)]
    for keyboard in keyboards:
        target = getattr(keyboard, "target", None)
        if isinstance(target, TextInput) and bool(getattr(target, "focus", False)):
            return target
    return None


_KEYBOARD_REQUEST_AFTER = "_barks_after_keyboard_request"


def _install_keyboard_request_hook(window: Any, after: Callable[[], None]) -> None:  # noqa: ANN401
    """Run `after` each time Kivy hands a widget a keyboard through `window.request_keyboard`.

    Wraps the window's method in place, like the key-press log wraps its dispatch,
    once per window: a second call only replaces `after`.
    """
    if getattr(window, _KEYBOARD_REQUEST_AFTER, None) is not None:
        setattr(window, _KEYBOARD_REQUEST_AFTER, after)
        return
    setattr(window, _KEYBOARD_REQUEST_AFTER, after)
    original = window.request_keyboard

    def request_keyboard(*args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
        keyboard = original(*args, **kwargs)
        getattr(window, _KEYBOARD_REQUEST_AFTER)()
        return keyboard

    window.request_keyboard = request_keyboard


def _modal_popup_is_open() -> bool:
    """Report whether a modal popup (`ModalView`) on the window still has the keys.

    Not a frame fading out: it let them go when its dismissal began, so a key pressed
    during the fade would otherwise reach no one.
    """
    return any(
        isinstance(widget, ModalView) and not (isinstance(widget, PopupFrame) and widget.is_closing)
        for widget in Window.children
    )


# The main screen's popups, one function each, so the popup gallery
# (`ui.popup_gallery`) opens the very popup the screen does.


def open_about_popup(
    font_manager: FontManager,
    reader_settings: ReaderSettings,
    on_dismiss: Callable[[], None] | None = None,
) -> None:
    """Show the About box, naming the data pack installed.

    Args:
        font_manager: The app's fonts.
        reader_settings: Where the app's art and its Reader Files folder are.
        on_dismiss: Called when the box closes, if anything is to follow it.

    """
    installed = data_pack.read_installed(reader_settings.reader_files_dir)
    show_about_box(
        font_manager,
        reader_settings.sys_file_paths.get_app_identity_image_file(),
        on_dismiss=on_dismiss,
        data_pack_text=data_pack.installed_version_text(installed),
    )


def open_system_info_popup(
    reader_settings: ReaderSettings,
    on_dismiss: Callable[[], None] | None = None,
) -> None:
    """Show the System Info box: the machine's properties, read as it opens.

    Args:
        reader_settings: Where the app's art and its folders are.
        on_dismiss: Called when the box closes, if anything is to follow it.

    """
    show_system_info_box(
        gather_system_info(reader_settings),
        reader_settings.sys_file_paths.get_app_identity_image_file(),
        on_dismiss=on_dismiss,
    )


def open_quit_popup(bg_image: str, on_quit: Callable[[], None]) -> None:
    """Ask before quitting the app.

    Args:
        bg_image: The art behind the question.
        on_quit: Called when the user confirms.

    """
    open_confirm_popup(
        title="Quit",
        text="Quit the Barks Reader?",
        ok_text="Quit",
        cancel_text="Stay",
        on_ok=on_quit,
        bg_image=bg_image,
    )


def open_small_screen_popup(screen_width: int, screen_height: int) -> None:
    """Say this screen is smaller than the reader's layout.

    Args:
        screen_width: The width of the screen the window is on.
        screen_height: Its height.

    """
    open_message_popup(
        title="Small screen",
        text=screen_warning_text(screen_width, screen_height),
        ok_text="",
        on_ok=None,
        cancel_text="OK",
        on_cancel=None,
        centred=True,
    )


def open_data_pack_offer_popup(
    check: UpdateCheck,
    on_install: Callable[[], None],
    bg_image: str,
    on_cancel: Callable[[], None] | None,
) -> None:
    """Offer to install the newer data packs `check` found.

    Args:
        check: The look for packs, its status `UpdateStatus.UPDATE_AVAILABLE`.
        on_install: Called when the user accepts.
        bg_image: The art behind the question.
        on_cancel: Called when the user declines, or None.

    """
    open_confirm_popup(
        title=UPDATE_DATA_PACK_TITLE,
        text=check.offer_message(),
        ok_text="Install",
        cancel_text="Not Now",
        on_ok=on_install,
        bg_image=bg_image,
        on_cancel=on_cancel,
    )


def open_no_data_pack_update_popup(check: UpdateCheck, on_close: Callable[[], None] | None) -> None:
    """Say why there is no data pack to install.

    Args:
        check: The look for packs, its status anything but an update available.
        on_close: Called once the popup is closed, or None.

    """
    open_message_popup(
        title=UPDATE_DATA_PACK_TITLE,
        text=check.no_update_message(),
        ok_text="",
        on_ok=None,
        cancel_text="OK",
        on_cancel=on_close,
        centred=True,
    )


class MainScreen(ReaderScreen, DropdownNavMixin, ActionBarNavMixin):
    """The app's home screen: the tree of titles, the view it drives and the action bar."""

    ACTION_BAR_HEIGHT = ACTION_BAR_SIZE_Y
    app_icon_filepath = StringProperty()
    app_title = StringProperty()
    # The book's layout (core.main_layout): the tree above the view ("single") or beside
    # it ("spread"). The window helper decides it; `set_layout_mode` takes it.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)

    is_first_use_of_reader = BooleanProperty(defaultvalue=False)

    def __init__(
        self,
        comics_database: ComicsDatabase,
        reader_settings: ReaderSettings,
        reader_tree_events: ReaderTreeBuilderEventDispatcher,
        filtered_title_lists: FilteredTitleLists,
        screen_switchers: ScreenSwitchers,
        screens: ScreenBundle,
        font_manager: FontManager,
        user_error_handler: UserErrorHandler,
        window_manager: WindowManager,
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._comics_database = comics_database
        self._reader_settings = reader_settings
        self._screen_switchers = screen_switchers
        self._font_manager = font_manager
        self._user_error_handler = user_error_handler
        self._screens = screens

        self._wire_screens(screens)

        self._title_lists = filtered_title_lists.get_title_lists()
        self._include_one_pagers_in_chrono = filtered_title_lists.include_one_pagers_in_chrono
        self.is_first_use_of_reader = self._reader_settings.is_first_use_of_reader

        self._action_bar = self.ids.action_bar
        self._fullscreen_button = self.ids.fullscreen_button
        self._reader_tree_events = reader_tree_events

        # Assemble the collaborator graph (see main_screen_components).
        components = build_main_screen_components(self, window_manager)
        self._random_title_images = components.random_title_images
        self._json_settings_manager = components.json_settings_manager
        self._reading_history_store = components.reading_history_store
        self._read_state_source = components.read_state_source
        self._special_fanta_overrides = components.special_fanta_overrides
        self._comic_reader_manager = components.comic_reader_manager
        self._window_helper = components.window_helper
        self._renderer = components.renderer
        self._nav_coord = components.nav_coord
        self._tree_view_manager = components.tree_view_manager
        self._app_initializer = components.app_initializer
        self._nav = components.nav

        self._update_read_cue()
        settings_notifier.register_callback(BARKS_READER_SECTION, READ_CUE, self._update_read_cue)

        self.app_icon_filepath = str(self._random_title_images.get_random_reader_app_icon_file())

        # Search is on the bar on the spread only, so it comes and goes with the
        # layout: held here, as ids keeps only a weak reference to it.
        search_proxy = self.ids.search_button
        self._search_button: Button = getattr(search_proxy, "__self__", search_proxy)
        # Default focus is go-back, not the X, so Escape+Enter can never quit the
        # app.
        self._setup_action_bar_nav(self._bar_buttons(), default_focus_idx=2)
        self._place_search_button()
        Window.bind(on_key_down=self._on_key_down)
        _install_keyboard_request_hook(Window, self._put_key_handler_first)

        self._settings_nav: SettingsKeyboardNav | None = None
        self._settings_x_focused: bool = False  # Escape put the keys on the settings' X
        self._settings_close_button: Widget | None = None
        self._settings_panel: Widget | None = None
        self._place_settings_close_button: Callable[..., None] | None = None
        self._action_bar_hide_event: ClockEvent | None = None
        self._active = True
        # The comic that is open was opened from a wall of pictures, and its close goes back there.
        self._is_read_from_a_wall = False

        self._set_initial_state()

    def _wire_screens(self, screens: ScreenBundle) -> None:
        self._tree_view_screen = screens.tree_view
        self._bottom_title_view_screen = screens.bottom_title_view
        self._fun_image_view_screen = screens.fun_image_view
        self._main_index_screen = screens.main_index
        self._speech_index_screen = screens.speech_index
        self._names_index_screen = screens.names_index
        self._locations_index_screen = screens.locations_index
        self._statistics_screen = screens.statistics
        self._history_screen = screens.history
        self._search_screen = screens.search

        self.ids.book.add_widget(self._tree_view_screen)
        self._bottom_base_view_screen = Screen(size_hint=(1, 1))
        for screen in screens.bottom_screens:
            self._bottom_base_view_screen.add_widget(screen)
        self.ids.book.add_widget(self._bottom_base_view_screen)

    def set_layout_mode(self, mode: MainLayoutMode) -> None:
        """Lay the book out as a single page or a two-page spread.

        Args:
            mode: The layout the window helper decided for the monitor.

        """
        if self.layout_mode == mode.value:
            return
        logger.debug(f"Main screen layout: {self.layout_mode} -> {mode.value}.")
        self.layout_mode = mode.value
        self._place_search_button()
        self._tree_view_screen.layout_mode = mode.value
        self._bottom_title_view_screen.layout_mode = mode.value
        self._fun_image_view_screen.layout_mode = mode.value
        self._search_screen.layout_mode = mode.value
        self._statistics_screen.layout_mode = mode.value
        # Windowed, the window's own refit resizes the book; fullscreen, the box is ours.
        self._window_helper.refit_fullscreen()

    def _search_button_wanted(self) -> bool:
        return self.layout_mode == MainLayoutMode.SPREAD.value

    def _bar_buttons(self) -> list[Button]:
        """Return the bar's buttons in visual left-to-right order, as the keys go through them.

        The app icon leads and the X trails (just after the three-dots menu), matching
        the on-screen layout. Search, after Collapse, is there on the spread only.
        """
        search = [self._search_button] if self._search_button_wanted() else []
        return [
            self.ids.action_bar.icon_hitbox,
            self.ids.fullscreen_button,
            self.ids.go_back_button,
            self.ids.collapse_button,
            *search,
            self.ids.change_pics_button,
            self.ids.menu_button,
            self.ids.quit_button,
        ]

    def _place_search_button(self) -> None:
        """Put Search on the bar for the spread, and take it off for a single page.

        Taken off, not hidden: a hidden button would still take its width on the bar,
        and its place in the keys' way along it.
        """
        wanted = self._search_button_wanted()
        button = self._search_button
        if wanted == (button.parent is not None):
            return
        if wanted:
            buttons_box = self.ids.action_bar.button_container
            # Kivy keeps children last-first: Collapse's index puts Search just after it.
            buttons_box.add_widget(
                button, index=buttons_box.children.index(self.ids.collapse_button)
            )
        else:
            button.parent.remove_widget(button)
        self._set_menu_buttons(self._bar_buttons())
        logger.debug(log_markers.SEARCH_BUTTON_ON_BAR.format(shown=wanted))

    def content_aspect_ratio(self) -> float:
        """Return the shape (height over width) of the screen's content in its layout."""
        return content_aspect_ratio(MainLayoutMode(self.layout_mode))

    def page_width(self) -> float:
        """Return one page's width: the screen's on a single page, a page of the spread's."""
        if self.layout_mode == MainLayoutMode.SPREAD.value:
            return page_width(self.width)
        return self.width

    def open_menu_dots(self, button: Button) -> bool:
        """Open the three-dots menu under its button.

        Args:
            button: The action bar's menu button.

        Returns:
            True if the menu opened.

        """
        return open_dropdown(self.menu_dots_dropdown, button)

    @override
    def _activate_focused_button(self) -> None:
        if self._menu_buttons[self._focused_btn_idx] is self.ids.menu_button:
            self._last_used_btn_idx = self._focused_btn_idx
            # Keyboard intent, as the base records it for the other buttons: what the
            # dots menu opens (the About box) reads it to put the keys back after.
            self._menu_action_by_keyboard = True
            self._open_menu_dots_for_keyboard()
        else:
            super()._activate_focused_button()

    def _get_dropdown_buttons(self) -> list[Button]:
        return list(reversed(self.menu_dots_dropdown.container.children))

    def _dismiss_dropdown(self) -> None:
        self.menu_dots_dropdown.dismiss()

    def _open_menu_dots_for_keyboard(self) -> None:
        self._clear_menu_focus()
        if not self.open_menu_dots(self.ids.menu_button):
            self._update_menu_focus()
            return
        self._enter_dropdown_nav(initial_idx=0)

    def _on_menu_dropdown_dismissed(self, instance: Widget) -> None:
        self._on_dropdown_dismissed(instance)

    def _set_initial_state(self) -> None:
        self._setup_dropdown_nav()
        self.menu_dots_dropdown = Factory.MenuDropDown()
        self.menu_dots_dropdown.bind(on_select=self.on_action_bar_menu_dots_selected)
        self.menu_dots_dropdown.bind(on_dismiss=self._on_menu_dropdown_dismissed)

        self._renderer.render_state(ViewStates.PRE_INIT)

        self._bind_screen_callbacks()

        self._window_helper.resize_binding()
        self._update_action_bar_visibility()

    def _bind_screen_callbacks(self) -> None:
        self._tree_view_screen.on_goto_title = self._on_goto_top_view_title

        for index_screen in self._screens.index_screens:
            index_screen.on_goto_title = self._nav_coord.navigate_to_title_with_page
            index_screen.on_goto_background_title_func = self._nav_coord.navigate_to_chrono_title
            index_screen.on_bubble_title_shown = partial(self._open_comic_from_bubble, index_screen)

        self._history_screen.on_goto_title = self._on_goto_history_title
        self._history_screen.get_background_image = self._get_history_background_image

        self._search_screen.on_goto_title = self._nav_coord.navigate_to_search_result
        self._search_screen.on_hand_off = self._tree_view_manager.open_search_mode
        self._search_screen.on_open_wiki = self.open_wiki_from_search
        self._search_screen.on_goto_title_with_page = self._nav_coord.navigate_to_title_with_page
        self._search_screen.on_bubble_title_shown = partial(
            self._open_comic_from_bubble, self._search_screen
        )
        self._search_screen.on_clicked_away = partial(
            self._nav.drop_focus_after_mouse_goto, self._search_screen
        )
        self._search_screen.on_goto_background_title_func = self._nav_coord.navigate_to_chrono_title
        self._search_screen.on_search_results_title_changed = (
            self._renderer.update_search_background
        )

        self._bottom_title_view_screen.set_special_fanta_overrides(self._special_fanta_overrides)
        self._bottom_title_view_screen.on_title_portal_image_pressed_func = (
            self.on_title_portal_image_pressed
        )
        self._bottom_title_view_screen.on_wiki_page_button_pressed_func = (
            self.on_wiki_page_button_pressed
        )

        # The one binding: All and Custom are a radio pair, so the Custom box alone
        # says which is picked. Bound to both, every pick was reported twice.
        self._fun_image_view_screen.ids.checkbox_custom_image_types.bind(
            active=self.on_checkbox_custom_image_types_changed
        )
        self._fun_image_view_screen.on_goto_title_func = self._on_goto_fun_view_title

        self._reader_tree_events.bind(
            on_finished_building_event=self._app_initializer.on_tree_build_finished
        )

    def _put_key_handler_first(self) -> None:
        """Bind the window key handler again, so it runs before a keyboard Kivy just handed out.

        Window observers run newest first. With the on-screen keyboard docked, Kivy
        binds that keyboard's own window handler afresh on every request, which put
        it ahead of this one: the search box took Return and unfocused itself, and
        this handler then saw no focused box and pressed the result row as well.
        Bound last again, this handler sees the focused box and yields to it, as
        it always has with the system keyboard (bound once, at the window's start).
        """
        if not self._active:
            return
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)

    def _is_active(self, active: bool) -> None:
        if self._active == active:
            return

        logger.debug(f"MainScreen active changed from {self._active} to {active}.")
        self._active = active

        if active:
            Window.bind(on_key_down=self._on_key_down)
        else:
            if self._nav.is_in_bottom_focus:
                self._nav.exit_bottom_focus()
            if self._menu_mode:
                self._exit_menu_mode()
            Window.unbind(on_key_down=self._on_key_down)

        if active:
            # A comic read fullscreen over this screen can leave its size fixed.
            self._window_helper.restore_windowed_size_hints()

        # A minimized window on Windows reports a size of nothing: the screen keeps its own.
        width, height = self._window_helper.box_size(Window.height)
        if width > 0 and height > ACTION_BAR_SIZE_Y:
            self.size = width, height

        logger.debug(
            f"Main screen self._active = {self._active}:"
            f" x,y = {self.x},{self.y},"
            f" Window.size = {Window.size},"
            f" self.size = {self.size}."
            f" Screen mode = {WindowManager.get_screen_mode_now()},"
            f" self._actionbar height = {self._action_bar.height}."
        )

        self._update_action_bar_visibility()

    def on_touch_down(self, touch: object) -> bool:
        """Leave menu mode, and bottom focus when the touch is outside the bottom view.

        Args:
            touch: The touch, as Kivy passes it.

        Returns:
            True if a widget took the touch.

        """
        if self._active:
            self._clear_menu_on_touch()
            if (
                self._nav.is_in_bottom_focus
                and not self._bottom_base_view_screen.collide_point(*touch.pos)  # ty: ignore[missing-attribute]
            ):
                self._nav.exit_bottom_focus()
        return bool(super().on_touch_down(touch))

    def _on_key_down(
        self, _window: object, key: int, _scancode: int, codepoint: str, _modifier: list[str]
    ) -> bool:
        # Ignore keys while another screen is on top (comic/document/wiki reader).
        # Its own handler owns the keyboard; in particular the wiki reader's search
        # field must receive keystrokes rather than have them drive this tree. This
        # handler is unbound while the screen is inactive, but a reader is on top for
        # a moment either side of that, and this guard is what yields then.
        if self.manager is not None and self.manager.current != self.name:
            return False
        # When a text field holds the keyboard (e.g. editing a directory path in a
        # settings popup), let it receive cursor/editing keystrokes. Kivy binds the
        # system keyboard to Window.on_key_down, so returning truthy here would consume
        # the key before the focused TextInput's handler runs. Escape still falls through
        # so the settings/popup close handling below can run.
        # Escape still falls through, but only a press that produced no character: the
        # alternate Escape keycode is an ordinary letter on a keyboard, and typing it
        # into the field must reach the field. See is_escape_key_for_text_input.
        # A one-line box's way out for the remote (Down, or Right at the text's end)
        # goes on to the screen behind it, which moves the focus off the box.
        if (
            _text_input_has_focus()
            and not is_escape_key_for_text_input(key, codepoint)
            and not _key_leaves_single_line_box(key)
        ):
            # Logged because it is otherwise invisible: a key that vanishes here
            # looks, from outside, exactly like one that was never delivered.
            logger.debug(f"Key {key} left to the focused text input.")
            return False
        # A modal popup (e.g. the quit confirmation) owns the keyboard. Window.bind
        # dispatches observers newest-first, so the popup's later-bound handler hears a
        # key before this one; a key it lets through must move nothing behind the popup.
        # Ahead of the settings, whose own popups are modal too: a text box in one,
        # focused again, puts this handler before the popup's (`_put_key_handler_first`),
        # and the panel behind then took the Escape and the Down meant for the popup.
        if _modal_popup_is_open():
            return False
        if self._settings_nav is not None:
            return self._handle_settings_key(key)
        if self._menu_dots_open_without_the_keys():
            return self._adopt_open_menu_dots(key)
        if is_escape_key_for_text_input(key, codepoint):
            self._leave_the_focused_text_box()
        elif _text_input_has_focus():
            # Only a key leaving a one-line box gets here with a box focused.
            self._nav.take_keys_to_a_pressed_search_box()
        return self._nav.handle_key(key)

    @staticmethod
    def _leave_the_focused_text_box() -> None:
        """Take the keyboard from a search box before Escape moves the keys elsewhere.

        A box pressed by mouse or touch is focused with no keyboard navigation on it,
        so nothing unfocused it as Escape went on to the action bar: the ring moved
        along the bar while the box still took every key, Return on a button included.
        """
        box = _focused_text_input()
        if box is not None:
            box.focus = False

    def _menu_dots_open_without_the_keys(self) -> bool:
        """Return whether the dots menu is open on screen with the keys not yet on it."""
        return self.menu_dots_dropdown.parent is not None and not self._dropdown_nav_mode

    def _adopt_open_menu_dots(self, key: int) -> bool:
        """Take the keys onto the dots menu a mouse opened; Escape closes it instead.

        Left to the tree, Escape entered menu mode behind the open menu, and Enter on
        the Menu button there opened it a second time, which Kivy refuses (a crash).
        The first key only lands the ring on the menu's first item.
        """
        if is_escape_key(key):
            self.menu_dots_dropdown.dismiss()
            return True
        self._menu_action_by_keyboard = True
        if not self._menu_mode:
            self._enter_menu_mode()
        self._focused_btn_idx = self._menu_buttons.index(self.ids.menu_button)
        self._last_used_btn_idx = self._focused_btn_idx
        self._clear_menu_focus()
        self._enter_dropdown_nav(initial_idx=0)
        logger.debug(log_markers.MENU_DOTS_ADOPTED)
        return True

    def _handle_settings_key(self, key: int) -> bool:
        """Handle a key press while the settings panel is open (always consumed).

        As in the readers, Escape lands the keys on the close X, Enter there closes,
        and Escape there goes back to the list. Closed by the keys, the settings put
        them back on the Menu button that opened them.
        """
        assert self._settings_nav is not None
        if self._settings_x_focused:
            if key in (KEY_ENTER, KEY_NUMPAD_ENTER):
                self._close_settings()
                self._enter_menu_mode()
            elif is_escape_key(key):
                self._focus_settings_x(focused=False)
            return True
        if not self._settings_nav.handle_key(key) and is_escape_key(key):
            self._focus_settings_x(focused=True)
        return True

    def _focus_settings_x(self, *, focused: bool) -> None:
        assert self._settings_nav is not None
        self._settings_x_focused = focused
        if self._settings_close_button is None:
            return
        if focused:
            self._settings_nav.blur()
            draw_focus_highlight(self._settings_close_button, MENU_FOCUS_HIGHLIGHT_GROUP)
        else:
            clear_focus_highlight(self._settings_close_button, MENU_FOCUS_HIGHLIGHT_GROUP)
            self._settings_nav.refocus()

    def set_comic_book_reader_screen(self, comic_book_reader_screen: ComicBookReaderScreen) -> None:
        """Give the reader manager the screen it opens comics on.

        Args:
            comic_book_reader_screen: The app's comic reader screen.

        """
        self._comic_reader_manager.set_comic_book_reader_screen(comic_book_reader_screen)

    def request_quit(self) -> None:
        """Quit the app, asking first if the confirm-quit setting is on (kv callback)."""
        app = App.get_running_app()
        if not self._reader_settings.confirm_quit:
            logger.info(log_markers.QUIT_NO_CONFIRMATION)
            app.close_app()
            return
        logger.info(log_markers.QUIT_ASKING)
        # Menu mode reopens on the last button used, and the popup starts on Quit: after
        # a "Stay", focus must not wait on the X, or Escape, Enter, Enter would quit.
        self._last_used_btn_idx = self._default_btn_idx
        open_quit_popup(
            str(self._reader_settings.sys_file_paths.get_app_identity_image_file()),
            # pyrefly: ignore[missing-attribute]  # this screen exists only in a running app.
            app.close_app,
        )

    def warn_if_screen_too_small(self, screen_width: int, screen_height: int) -> None:
        """Say, once per screen size, that this screen is smaller than the reader's layout.

        The reader still runs, in the largest window the screen allows; the popup only
        says what to expect. Never when the environment asks for no popup (the GUI probe).

        Args:
            screen_width: The width of the screen the window is on.
            screen_height: Its height.

        """
        if not is_screen_too_small(screen_width, screen_height):
            return
        size_key = screen_size_key(screen_width, screen_height)
        if is_screen_warning_suppressed():
            logger.info(f"Screen {size_key} is too small; no popup, as the environment asks.")
            return
        if self._json_settings_manager.is_screen_size_warned(size_key):
            logger.info(log_markers.SCREEN_TOO_SMALL_ALREADY_WARNED.format(screen=size_key))
            return
        logger.warning(log_markers.SCREEN_TOO_SMALL_WARNED.format(screen=size_key))
        self._json_settings_manager.save_screen_size_warned(size_key)
        open_small_screen_popup(screen_width, screen_height)

    def app_closing(self) -> None:
        """Save an open comic's page and the selected node, and leave fullscreen."""
        logger.debug(log_markers.CLOSING_APP)

        # A comic still open never reaches the reader's own close: save where it got to.
        self._comic_reader_manager.comic_closed()

        self._window_helper.exit_fullscreen()

        if not self._tree_view_screen.get_selected_node():
            self._json_settings_manager.save_last_selected_node_path(None)
            logger.debug("Settings: No selected node to save.")
        else:
            self._json_settings_manager.save_last_selected_node_path(
                self._tree_view_screen.get_selected_node()
            )

        # TODO: Still need a stale check?
        # This is not a bad place to give a warning if there is stale cpi data.
        # It's not easy to do near the start of the app because of cpi module load times.
        #        cpi_inflate.check_for_stale_data()  # noqa: ERA001

    def build_tree_view(self) -> None:
        """Build the tree of titles and start the app's initialization behind it."""
        tree_builder = ReaderTreeBuilder(
            self._reader_settings,
            self._tree_view_screen.ids.reader_tree_view,
            self._reader_tree_events,
            self._tree_view_manager,
            self._title_lists,
            include_one_pagers_in_chrono=self._include_one_pagers_in_chrono,
            read_states=self._read_state_source.states,
        )
        # The rows already made get their marks again whenever the history changes: a
        # comic opened or closed, an entry deleted on the History screen.
        self._reading_history_store.add_listener(self._show_read_states)

        self._nav_coord.set_year_range_nodes(tree_builder.year_range_nodes)
        self._nav_coord.set_series_nodes(tree_builder.series_nodes)
        self._nav_coord.set_tag_node_finder(tree_builder.find_tag_node)
        self._app_initializer.start(tree_builder, self._on_tree_build_finished)

    def _show_read_states(self) -> None:
        self._tree_view_screen.ids.reader_tree_view.show_read_states(
            self._read_state_source.states()
        )

    def _on_tree_build_finished(self) -> None:
        self.check_for_data_pack_update(at_boot=True)

    def display_settings(self, app_window: Widget, settings: Widget) -> bool:
        """Show the settings panel over the app, with its keys and its close button.

        Args:
            app_window: The window the panel is added to.
            settings: The settings panel.

        Returns:
            True if the panel was added; False if it was already showing.

        """
        logger.debug(log_markers.DISPLAY_SETTINGS)

        if settings in app_window.children:
            return False

        app_window.add_widget(settings)

        settings.size_hint = (None, None)
        settings.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        # Sized now, and again whenever the screen is while the panel is open: the
        # layout setting refits the window under it, and a panel left at the height
        # it opened at stood above the window's top, its title bar and X with it.
        self._settings_panel = settings
        self._fit_settings_panel()
        self.bind(size=self._fit_settings_panel, layout_mode=self._fit_settings_panel)

        self._settings_nav = SettingsKeyboardNav(settings)
        self._settings_nav.focus_first()
        settings.bind(on_close=self._on_settings_closed)
        self._add_settings_close_button(app_window, settings)
        # The panel takes the OS window-drag hit test over while it is up, as the
        # full-window screens do: on the spread the main bar's title area runs under
        # the centred panel's X, where a tap was a window drag (2026-10-29). Its
        # region is its title bar short of the X.
        set_titlebar_drag_region(settings.interface.drag_region)

        return True

    def _add_settings_close_button(self, app_window: Widget, settings: Widget) -> None:
        """Overlay a corner close button on the (menu-less) settings panel.

        The no-menu settings widget has no Close button of its own, so mouse
        users get this on-brand corner affordance; keyboard/remote still closes
        with Escape. It is anchored to the settings panel's top-right corner.
        """
        # Match the main action bar's quit "X": a 45dp-tall button (its glyph is
        # inset by the shared <ChromeBarButton> geometry), so the settings X is
        # the same size as the bar X.
        close_button = Factory.SettingsCloseButton(
            size_hint=(None, None),
            size=(ACTION_BAR_SIZE_Y, ACTION_BAR_SIZE_Y),
            icon_source=str(
                self._reader_settings.sys_file_paths.get_barks_reader_close_icon_file()
            ),
        )
        close_button.bind(on_release=lambda *_: self._close_settings())

        # Sit the X on the action bar's mid-line. The settings panel is a page, centred,
        # so its top aligns with the window/action-bar top and the right inset puts the
        # button's right edge next to where the bar's quit button sits — so on close
        # the X barely moves. Nudged a touch further left than the bar's dp(5).
        # From x/width and y/height, not `right`/`top`: Kivy caches those aliases, and
        # a pos callback bound before the alias was first read sees it stale (the X
        # stayed off the window when the layout setting refitted the window under the
        # open panel, 2026-10-29).
        def _place(*_: object) -> None:
            close_button.x = settings.x + settings.width - dp(7) - close_button.width
            close_button.center_y = settings.y + settings.height - ACTION_BAR_SIZE_Y / 2

        settings.bind(pos=_place, size=_place)
        self._place_settings_close_button = _place
        app_window.add_widget(close_button)
        _place()
        self._settings_close_button = close_button

    def _fit_settings_panel(self, *_args: object) -> None:
        """Give the open settings panel a page's size: the screen's, or a page of the spread's."""
        if self._settings_panel is not None:
            self._settings_panel.size = self.page_width(), self.height

    def _unbind_settings_panel(self) -> None:
        """Take this open's bindings off the settings panel, which Kivy keeps for the next.

        Left on, every open added another: the X's placing ran once for each open
        there had been, each on a button long removed, and the close was heard as often.
        """
        self.unbind(size=self._fit_settings_panel, layout_mode=self._fit_settings_panel)
        panel, self._settings_panel = self._settings_panel, None
        place, self._place_settings_close_button = self._place_settings_close_button, None
        if panel is None:
            return
        panel.unbind(on_close=self._on_settings_closed)
        if place is not None:
            panel.unbind(pos=place, size=place)

    def _remove_settings_close_button(self) -> None:
        if self._settings_close_button is not None:
            parent = self._settings_close_button.parent
            if parent is not None:
                parent.remove_widget(self._settings_close_button)
            self._settings_close_button = None

    def _on_settings_closed(self, *_args: object) -> None:
        self._teardown_settings()

    def _close_settings(self) -> None:
        self._teardown_settings()
        App.get_running_app().close_settings()

    def _teardown_settings(self) -> None:
        # Both ways out of the settings panel (its close button, or Escape) funnel
        # here; Kivy's close_settings() itself announces nothing.
        self._remove_settings_close_button()
        self._unbind_settings_panel()
        set_titlebar_drag_region(self.ids.action_bar.drag_region)
        self._settings_x_focused = False
        if self._settings_nav is not None:
            self._settings_nav.reset()
            self._settings_nav = None
        logger.debug(log_markers.SETTINGS_CLOSED)

    def _on_view_state_changed(self, view_state: ViewStates) -> None:
        self.ids.collapse_button.disabled = view_state == ViewStates.INITIAL
        self._tree_view_screen.tree_collapsed = view_state == ViewStates.INITIAL
        self._nav.on_bottom_screen_visibility_changed()

    def on_action_bar_go_back(self) -> None:
        """Go back to the node selected before this one (the action bar's Go Back)."""
        logger.info(log_markers.GO_BACK_SELECTED)
        # Restore keyboard focus on the revealed bottom screen only when Go Back was
        # itself keyboard-driven. This handler runs asynchronously (the menu button's
        # trigger_action fires on_release after a 0.1s press), by which point menu mode
        # has already been exited — so read the flag captured at activation time, not
        # the live _menu_mode. A mouse click clears the flag in on_touch_down first.
        keyboard_initiated = self._menu_action_by_keyboard
        self._tree_view_manager.go_back_to_previous_node()
        Clock.schedule_once(
            lambda _dt: self._nav.enter_bottom_focus_if_index_visible(keyboard_initiated), 0
        )

    def on_action_bar_collapse(self) -> None:
        """Close every open node of the tree (the action bar's Collapse)."""
        self._tree_view_manager.deselect_and_close_open_nodes(from_collapse_all=True)

    def on_action_bar_search(self) -> None:
        """Close the tree, open Search on the search last used, cleared, and give its box the keys.

        The action bar's Search, on the spread only. The keys go to the box whether
        the button was pressed by mouse or by keys: the button is there to start typing,
        so the search it opens on starts empty, as its Clear button leaves it.
        """
        logger.info(log_markers.SEARCH_SELECTED)
        self._search_screen.clear_the_next_search_shown()
        self._tree_view_manager.open_search()
        # The search shows once its node's expansion has settled; then the keys go in.
        Clock.schedule_once(lambda _dt: self._nav.enter_bottom_focus(), 0)

    def on_action_bar_change_view_images(self) -> None:
        """Pick new images for the app icon, the views and any background on show."""
        self.app_icon_filepath = str(self._random_title_images.get_random_reader_app_icon_file())
        self._renderer.refresh()
        if self._history_screen.is_visible:
            self._history_screen.update_background_image()
        # An index picks its own background, so the renderer's refresh does not reach it.
        for index_screen in self._screens.index_screens:
            if index_screen.is_visible:
                index_screen.update_background_image()

    def on_action_bar_menu_dots_selected(self, _instance: Widget, value: str) -> None:
        """Open what was chosen from the three-dots menu.

        Args:
            _instance: The dropdown, unused.
            value: The choice's name, as the kv file gives it.

        Raises:
            ValueError: If the choice is not one the menu has.

        """
        if value == "settings":
            App.get_running_app().open_settings()
        elif value == "how-to":
            self.open_how_to()
        elif value == "about":
            self.open_about()
        elif value == "update-data-pack":
            self.check_for_data_pack_update(at_boot=False)
        elif value == "system-info":
            self.open_system_info()
        else:
            msg = f"Invalid menu option: '{value}'."
            raise ValueError(msg)

    def open_how_to(self) -> None:
        """Open the How To document in the document reader."""
        doc_dir = self._reader_settings.sys_file_paths.get_how_to_doc_dir()
        # A page at a time on the spread too: its first page is made to stand alone.
        self._nav_coord.open_document(doc_dir, INTRO_HOW_TO_TEXT, single_page=True)

    def open_about(self) -> None:
        """Open the About box, putting the keys back on the menu if they opened it."""
        # Opened by the keys, the box closed puts them back on the Menu button that
        # opened it, as the settings do; opened by mouse, it leaves mouse mode alone.
        by_keyboard = self._menu_action_by_keyboard
        open_about_popup(
            self._font_manager,
            self._reader_settings,
            on_dismiss=self._enter_menu_mode if by_keyboard else None,
        )

    def open_system_info(self) -> None:
        """Open the System Info box, putting the keys back on the menu if they opened it."""
        by_keyboard = self._menu_action_by_keyboard  # as the About box does
        open_system_info_popup(
            self._reader_settings,
            on_dismiss=self._enter_menu_mode if by_keyboard else None,
        )

    def check_for_data_pack_update(self, *, at_boot: bool) -> None:
        """Offer to install the newer data packs beside the executable, if any.

        Args:
            at_boot: Whether this is the look every boot takes, which says nothing when
                there is nothing to install; from the dots menu it says why not.

        """
        check = data_pack.look_for_update(
            get_app_exe_dir(),
            self._reader_settings.reader_files_dir,
            is_compiled=IS_COMPILED,
            env=os.environ,
        )
        logger.info(
            log_markers.DATA_PACK_CHECK.format(
                status=check.status.value, dir=check.pack_dir or "nowhere"
            )
        )

        # Opened by the keys, the popup closed puts them back on the Menu button that
        # opened it, as the About box does; at boot there is no menu to go back to.
        by_keyboard = not at_boot and self._menu_action_by_keyboard
        on_close = self._enter_menu_mode if by_keyboard else None
        if check.status is UpdateStatus.UPDATE_AVAILABLE:
            assert check.available is not None
            logger.info(
                log_markers.DATA_PACK_UPDATE_OFFERED.format(version=check.available.display())
            )
            open_data_pack_offer_popup(
                check,
                lambda: self._start_data_pack_installer(check),
                str(self._reader_settings.sys_file_paths.get_app_identity_image_file()),
                on_close,
            )
        elif not at_boot:
            open_no_data_pack_update_popup(check, on_close)

    def _start_data_pack_installer(self, check: UpdateCheck) -> None:
        """Spawn the data pack installer and close the reader for it (its files must close)."""
        assert check.available is not None
        logger.info(
            log_markers.DATA_PACK_INSTALLER_STARTED.format(version=check.available.display())
        )
        command = data_pack.self_command(
            INSTALL_DATA_PACK_ARG,
            is_compiled=IS_COMPILED,
            argv0=sys.argv[0],
            executable=sys.executable,
        )
        data_pack.spawn_detached(command)
        App.get_running_app().close_app()

    def _update_action_bar_visibility(self) -> None:
        # A hide still waiting belongs to a state now gone: left to fire after a quick
        # return (How To, then Escape within the second), it took the bar off this screen.
        if self._action_bar_hide_event is not None:
            self._action_bar_hide_event.cancel()
            self._action_bar_hide_event = None
        if self._active:
            self._window_helper.show_action_bar()
        else:
            # Delay the hide a bit so we can't see it move. After a second it should be
            # covered by another screen.
            self._action_bar_hide_event = Clock.schedule_once(
                lambda _dt: self._window_helper.hide_action_bar(), 1
            )

    def toggle_screen_mode(self) -> None:
        """Switch between fullscreen and windowed."""
        self._window_helper.toggle_screen_mode()

    def force_fullscreen(self) -> None:
        """Go fullscreen whatever the window's mode is now."""
        self._window_helper.force_fullscreen()

    def update_fonts(self, height: int) -> None:
        """Resize the app's fonts for a window height, and redraw the bar's title.

        Args:
            height: The window's height in pixels.

        """
        self._font_manager.update_font_sizes(height)
        self.app_title = get_action_bar_title(self._font_manager, APP_TITLE)

    def _on_goto_top_view_title(self, *, from_keyboard: bool = False) -> None:
        # Deliberate goto: a keyboard activation of the top-view arrow lands focus on the
        # title portal, like the app icon. A mouse click only navigates — it must leave
        # the app in mouse mode rather than dropping the user into keyboard nav.
        self._nav_coord.navigate_to_chrono_title(self._renderer.get_top_view_image_info())
        self._nav.focus_title_portal_after_goto(keyboard_initiated=from_keyboard)

    def _on_goto_fun_view_title(
        self, *, from_keyboard: bool = False, image_info: ImageInfo | None = None
    ) -> None:
        # Same keyboard/mouse split as the top-view button above. The fun view names the
        # image for its lower tier's button; the image on show is the default.
        if image_info is None:
            image_info = self._renderer.get_bottom_view_fun_image_info()
        self._nav_coord.navigate_to_chrono_title(image_info)
        self._nav.focus_title_portal_after_goto(keyboard_initiated=from_keyboard)

    def goto_reader_icon_title(self) -> None:
        """Go to the title the app icon's image is from.

        An icon whose file names no title goes nowhere, and one of a title in no
        Fantagraphics volume gets the volume notice: raised from the icon's press,
        either ended the app.
        """
        logger.debug(f'App reader icon "{self.app_icon_filepath}" pressed.')

        # The icon's on_release fires asynchronously (trigger_action), by which time menu
        # mode has been torn down, so read the recorded intent instead of the live
        # _menu_mode — same pattern as on_action_bar_go_back. A mouse click clears the
        # flag in on_touch_down first, keeping a clicked goto in mouse mode.
        keyboard_initiated = self._menu_action_by_keyboard

        icon_path = Path(self.app_icon_filepath)
        title_str = get_title_str_from_reader_icon_file(icon_path)
        if title_str not in STR_TITLE_TO_ENUM:
            logger.error(
                f'App reader icon "{self.app_icon_filepath}" names no title: "{title_str}".'
            )
            return

        title = STR_TITLE_TO_ENUM[title_str]
        image_info = ImageInfo(icon_path, title)
        try:
            self._nav_coord.navigate_to_chrono_title(image_info)
        except TitleNotInFantaInfoError as e:
            self._give_the_volume_notice(image_info, e)
            return
        self._nav.focus_title_portal_after_goto(keyboard_initiated=keyboard_initiated)

    def _give_the_volume_notice(
        self, image_info: ImageInfo, error: TitleNotInFantaInfoError
    ) -> None:
        """Tell the user that the title asked for is in no Fantagraphics volume."""
        logger.warning(error)
        self._user_error_handler.handle_error(
            ErrorTypes.ArchiveVolumeNotAvailable,
            get_volume_not_available_error_info(image_info),
        )

    @override
    def on_document_reader_closed(self) -> None:
        self._is_active(active=True)
        self._nav_coord.on_document_closed()

    def on_document_chapter_shown(self, doc_dir: Path) -> None:
        """Move the tree's selection to the chapter the document reader turned to.

        Args:
            doc_dir: The folder of the chapter now on show.

        """
        self._tree_view_manager.select_chapter_node(doc_dir)

    def on_checkbox_custom_image_types_changed(
        self, _instance: Widget, use_custom_images: bool
    ) -> None:
        """Use the fun view's custom image themes while its Custom box is ticked, else all."""
        self._renderer.bottom_view_fun_image_themes_changed(
            ImageThemesToUse.CUSTOM if use_custom_images else ImageThemesToUse.ALL,
        )

    def on_checkbox_row_changed(self, checkbox_row: Factory.CheckBoxRow) -> None:
        """Add or drop a fun-image theme as its checkbox row is ticked or cleared.

        Args:
            checkbox_row: The row that changed; it carries its theme.

        """
        self._renderer.bottom_view_alter_fun_image_themes(
            checkbox_row.theme_enum,
            ImageThemesChange.ADD if checkbox_row.active else ImageThemesChange.DISCARD,
        )

    def on_title_portal_image_pressed(self) -> None:
        """Open the selected title's comic, if a title is selected and the volumes are ready."""
        if self._open_selected_comic("Title portal image pressed"):
            self._count_comic_opened_from_portal()

    def _open_comic_from_bubble(
        self, screen: IndexScreen | SearchScreen, *, keyboard_initiated: bool
    ) -> None:
        """Open the comic at a pressed speech bubble's page, which the title view now offers.

        The bubble named one page, so the comic opens without a press of the picture: it
        is not counted against the picture's caption, which is there to teach that press.
        For a bubble pressed by the keys, the title portal takes them first, so the comic's
        close gives them back there; one pressed by the mouse leaves no focus ring.

        Args:
            screen: The search or index screen whose bubble was pressed.
            keyboard_initiated: Whether Enter pressed the bubble, not the mouse or a touch.

        """
        self._nav.focus_title_portal_after_popup_goto(  # by the keys, done a frame from now
            screen, keyboard_initiated=keyboard_initiated
        )
        Clock.schedule_once(lambda _dt: self._open_selected_comic("Speech bubble pressed"), 0)

    def _open_selected_comic(self, asked_by: str) -> bool:
        """Open the selected title's comic, if there is one and the volumes are ready.

        Args:
            asked_by: What asked for it, to start the log line.

        Returns:
            True if the comic opened.

        """
        if self._nav_coord.current_fanta_info is None:
            logger.error(f"{asked_by}. But no title selected.")
            return False

        volumes_state_ok, err_msg = self._app_initializer.is_fanta_volumes_state_ok()
        if not volumes_state_ok:
            logger.error(f"{asked_by}. But {err_msg}.")
            return False

        logger.debug(f"{asked_by}.")

        self._nav.save_focus_before_reader()
        if not self._nav_coord.read_comic():
            self._nav.forget_focus_before_reader()
            return False
        return True

    def on_wiki_page_button_pressed(self) -> None:
        """Open the wiki at the current title's story page (the "Goto wiki page" chip)."""
        fanta_info = self._nav_coord.current_fanta_info
        if fanta_info is None:
            logger.error("Wiki page button pressed. But no title selected.")
            return

        logger.debug(log_markers.WIKI_PAGE_BUTTON_PRESSED)
        self._nav.save_focus_before_reader()
        if not self._nav_coord.open_wiki_page_for_title(fanta_info.comic_book_info.title):
            # No wiki opened, so none will close: the focus saved for its close would
            # be put back by the next reader to close, as the portal's was.
            self._nav.forget_focus_before_reader()

    def open_wiki_from_search(self, page: Path | None, search_text: str | None) -> None:
        """Open the wiki for an All search row: at its page, or searching its text.

        Closed, the wiki gives the keys back to that row, if it was the keys that pressed it.
        """
        self._nav.save_focus_before_reader(back_to_last_result=True)
        if not self._nav_coord.open_wiki_page(page, search_text):
            self._nav.forget_focus_before_reader()

    @override
    def on_comic_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()
        self._nav_coord.on_comic_closed()
        if self._is_read_from_a_wall:
            self._is_read_from_a_wall = False
            # Not now: whoever is closing the comic makes this screen the one shown after this.
            Clock.schedule_once(lambda _dt: self._tree_view_manager.go_back_to_previous_node(), 0)

    @override
    def on_wiki_reader_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_corpus_stats_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_atlas_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_ledger_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_quotes_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_sound_effects_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_characters_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_signs_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_splashes_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_silhouettes_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    @override
    def on_irregular_panels_closed(self) -> None:
        self._is_active(active=True)
        self._nav.restore_focus_after_reader()

    def goto_title_from_wiki(self, title: Titles) -> None:
        """Select ``title`` in the tree and title view, on behalf of the wiki screen.

        The index screens' ``on_goto_title`` behavior — the wiki closes itself
        first, so the user lands here with the title's reading controls up. Unlike a
        plain wiki close (which keeps focus on the "Goto wiki page" button), choosing
        a comic here lands keyboard focus on the title portal (the read action).
        """
        self._nav_coord.navigate_to_chrono_title(ImageInfo(from_title=title, filename=None))
        self._nav.focus_title_view_portal_after_wiki_goto()

    def goto_title_from_document(
        self, title: Titles, page: str, *, keyboard_initiated: bool
    ) -> None:
        """Select ``title`` with ``page`` offered, on behalf of the document reader.

        The document reader's "Go to Story" closes the document first (restoring the view
        it was opened from), so the user lands here with the title's reading controls up
        and the figure's page offered, the page last read a step away, as from a history
        row. Focus goes to the title portal for a keyboard pick; a mouse pick stays in
        mouse mode.
        """
        self._on_goto_history_title(title, page)
        self._nav.focus_title_portal_after_goto(keyboard_initiated=keyboard_initiated)

    def goto_title_with_pages(
        self, title: Titles, pages: tuple[str, ...], *, keyboard_initiated: bool
    ) -> None:
        """Select ``title`` with some of its pages offered, for a screen that names pages.

        The screens are the atlas, the Ledger and the walls of pictures. Each closes
        itself first, so the user lands here with the title's reading controls up, as from
        a tag in the search: the first of the pages offered (those marked for a place, or
        the one a sum or a noise is on), and the goto-page row stepping through the rest.
        A story with none is offered where it was last read. Focus goes to the title
        portal for a keyboard pick; a mouse pick stays in mouse mode.

        The atlas pins every story set in a place, some in no Fantagraphics volume:
        one of those gets the volume notice, as from the search, where it ended the app.
        """
        if self._select_title_with_pages(title, pages):
            self._nav.focus_title_portal_after_goto(keyboard_initiated=keyboard_initiated)

    def _select_title_with_pages(self, title: Titles, pages: tuple[str, ...]) -> bool:
        """Select ``title`` with ``pages`` offered, or say that it is in no volume."""
        image_info = ImageInfo(from_title=title, filename=None)
        try:
            if pages:
                self._nav_coord.navigate_to_title_with_page(image_info, pages[0], pages)
            else:
                self._nav_coord.navigate_to_chrono_title(image_info)
        except TitleNotInFantaInfoError as e:
            self._give_the_volume_notice(image_info, e)
            return False
        return True

    def read_title_at_page(self, title: Titles, page: str | None) -> None:
        """Open a comic at a page, for a wall of pictures, and come back to the wall after it.

        The wall closes itself first. The story is selected on the way, as for a speech
        bubble, so Go Back from there is the wall again, and the comic's close takes it. A
        comic that does not open leaves the reader at the story's title view.

        Args:
            title: The story.
            page: The page, or None for a one-pager, which is read among the others.

        """
        if not self._select_title_with_pages(title, () if page is None else (page,)):
            return
        # The wall takes the keys when it is back, and gives them to the tree when it closes.
        if self._nav.is_in_bottom_focus:
            self._nav.exit_bottom_focus()
        Clock.schedule_once(self._read_page_for_a_wall, 0)

    def _read_page_for_a_wall(self, _dt: float) -> None:
        self._is_read_from_a_wall = self._open_selected_comic("Wall's page button pressed")

    def goto_tag(self, tag: Tags) -> None:
        """Go to the list of a tag's stories in the tree, for the wall of characters.

        The wall closes itself first. The list is the tree's, so the keys go to the tree,
        though they were on the bottom view when the wall was opened.
        """
        self._nav_coord.navigate_to_tag(tag)
        if self._nav.is_in_bottom_focus:
            self._nav.exit_bottom_focus()

    def _on_goto_history_title(self, title: Titles, page: str = "") -> None:
        """Select ``title`` in the tree and title view, from a history row.

        The row's page is offered, the page last read a step away: a journal row
        named a page the title view then did not offer.
        """
        image_info = ImageInfo(from_title=title, filename=None)
        if page and page != COMIC_BEGIN_PAGE:
            self._nav_coord.navigate_to_title_with_page(image_info, page)
        else:
            self._nav_coord.navigate_to_chrono_title(image_info)

    def _get_history_background_image(self, titles: list[Titles]) -> ImageInfo:
        """Pick a random panel image from the history's titles for the backdrop."""
        title_infos = [info for title in titles if (info := get_fanta_info(title)) is not None]
        return self._random_title_images.get_random_image(title_infos)

    @property
    def image_selector(self) -> ImageSelector:
        """The app-wide panel image selector (share it so no-repeat memory pools)."""
        return self._random_title_images

    def read_states(self) -> ReadStates:
        """Return which stories the reading history has finished, and which it left mid-way."""
        return self._read_state_source.states()

    def _count_comic_opened_from_portal(self) -> None:
        """End the first use at the first comic; count down the picture's caption after."""
        first_use = bool(self.is_first_use_of_reader)
        if first_use:
            assert self._reader_settings.is_first_use_of_reader
            self._reader_settings.is_first_use_of_reader = False
            self.is_first_use_of_reader = False
            self._bottom_title_view_screen.is_first_use_of_reader = False
        count_comic_opened(self._json_settings_manager, first_use=first_use)
        self._update_read_cue()

    def _update_read_cue(self) -> None:
        self._bottom_title_view_screen.show_read_cue = is_read_cue_shown(
            self._reader_settings.read_cue, self._json_settings_manager.get_read_cue_opens_left()
        )

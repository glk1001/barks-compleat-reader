from __future__ import annotations

import os
import signal
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, LiteralString, override

from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.entity_types import EntityType
from comic_utils.timing import Timing
from kivy.app import App  # can take ~2s in VM Windows
from kivy.clock import Clock
from kivy.config import Config
from kivy.core.window import Window  # can take ~1s in VM Windows
from kivy.lang import Builder
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.boot_splash import close_boot_splash
from barks_reader.core.character_wall import CHARACTERS_WALL
from barks_reader.core.config_info import APP_NAME
from barks_reader.core.filtered_title_lists import FilteredTitleLists
from barks_reader.core.irregular_wall import IRREGULAR_WALL
from barks_reader.core.keys import (
    get_alt_escape_key,
    keycode_from_setting,
    set_alt_escape_key,
)
from barks_reader.core.ledger import LEDGER_BOOK
from barks_reader.core.linux_desktop_entry import write_linux_desktop_entry
from barks_reader.core.main_layout import MATCH_THE_SCREEN, MainLayoutMode
from barks_reader.core.platform_info import PLATFORM, Platform
from barks_reader.core.popup_gallery import POPUP_GALLERY_ENV_VAR
from barks_reader.core.quotable_barks import QUOTABLE_BARKS_BOOK
from barks_reader.core.reader_consts_and_types import (
    ALT_ESCAPE_KEY_SETTING,
    APP_TITLE,
    LONG_PATH_SETTING,
    NUMERIC_SETTING,
    OPTIONS_SETTING,
)
from barks_reader.core.reader_palette import set_active_theme
from barks_reader.core.reader_settings import (
    ALT_ESCAPE_KEY,
    BARKS_READER_SECTION,
    MAIN_SCREEN_LAYOUT,
    USE_VIRTUAL_KEYBOARD,
)
from barks_reader.core.reader_setup import bootstrap_reader_environment
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO
from barks_reader.core.screen_metrics import SCREEN_METRICS
from barks_reader.core.settings_notifier import settings_notifier
from barks_reader.core.sign_wall import SIGNS_WALL
from barks_reader.core.silhouette_wall import SILHOUETTE_WALL
from barks_reader.core.sound_effects import SOUND_EFFECTS_WALL
from barks_reader.core.splash_wall import SPLASH_WALL
from barks_reader.core.system_info import log_system_info
from barks_reader.core.wall_panels import WallPanels
from barks_reader.core.wiki_integration import migrate_wiki_session
from barks_reader.core.wiki_search import WikiSearch
from barks_reader.core.win32_window import find_app_hwnd, guard_against_native_caption

from .action_bar import ACTION_BAR_KV_FILE
from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .app_window_geometry import AppWindowGeometryHelper, WindowSizeConstraints
from .atlas_screen import AtlasScreen, get_atlas_screen
from .bottom_title_view_screen import (
    BOTTOM_TITLE_VIEW_SCREEN_KV_FILE,
    BottomTitleViewScreen,
)
from .comic_book_reader import ComicBookReaderScreen, get_barks_comic_reader_screen
from .corpus_stats_screen import CorpusStatsScreen, get_corpus_stats_screen
from .document_reader import DocumentReaderScreen, get_document_reader_screen
from .entity_index_screen import EntityIndexScreen
from .error_handling import handle_app_fail_with_traceback
from .font_manager import FontManager
from .frame_capture import install_frame_capture_service
from .fun_image_view_screen import FUN_IMAGE_VIEW_SCREEN_KV_FILE, FunImageViewScreen

# GotoTitleOverlay must be imported (Factory-registered) before the kv files that
# place it are loaded; it has no kv file of its own.
from .goto_title_overlay import GotoTitleOverlay  # noqa: F401
from .history_screen import HISTORY_SCREEN_KV_FILE, HistoryScreen
from .index_screen import INDEX_SCREEN_KV_FILE
from .ledger_rows import LedgerSumRow
from .main_index_screen import MainIndexScreen
from .main_screen import MAIN_SCREEN_KV_FILE, MainScreen  # can take ~4s on VM Window
from .memory_census import install_memory_census_service
from .platform_window_utils import WindowManager, log_screen_metrics, log_window_geometry
from .popup_frame import PopupFrame
from .quotable_rows import QuotableBarksRow
from .quote_book_screen import QuoteBookScreen, get_quote_book_screen
from .reader_screens import (
    ATLAS_SCREEN,
    CHARACTERS_SCREEN,
    COMIC_BOOK_READER_SCREEN,
    CORPUS_STATS_SCREEN,
    DOCUMENT_READER_SCREEN,
    IRREGULAR_PANELS_SCREEN,
    LEDGER_SCREEN,
    MAIN_READER_SCREEN,
    QUOTES_SCREEN,
    SIGNS_SCREEN,
    SILHOUETTES_SCREEN,
    SOUND_EFFECTS_SCREEN,
    SPLASHES_SCREEN,
    WIKI_READER_SCREEN,
    ReaderScreenManager,
    ReaderScreens,
)
from .reader_settings_buildable import BuildableReaderSettings
from .screen_bundle import ScreenBundle
from .search_screen import SEARCH_SCREEN_KV_FILE, SearchScreen
from .search_widgets import SEARCH_WIDGETS_KV_FILE
from .settings_fix import (
    PinnedTitleSettings,
    SettingAltEscapeKey,
    SettingLongPath,
    SettingNumberEntry,
    SettingOptionsWithValue,
    install_settings_theme_kv,
)
from .speech_index_screen import SpeechIndexScreen
from .statistics_screen import STATISTICS_SCREEN_KV_FILE, StatisticsScreen
from .system_info_box import gather_system_info
from .tap_targets import install_tap_targets_service
from .tree_view_nodes import READER_TREE_VIEW_KV_FILE, ReaderTreeBuilderEventDispatcher
from .tree_view_screen import TREE_VIEW_SCREEN_KV_FILE, TreeViewScreen
from .ui_helpers import KEY_NAMES, KIVY_HELPERS_KV_FILE
from .user_error_handler import UserErrorHandler
from .wall_screen import WallScreen, get_wall_screen
from .wiki_reader import WikiReaderScreen, get_wiki_reader_screen
from .x11_wm_class import force_x11_wm_class

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from types import FrameType, TracebackType

    from kivy.config import ConfigParser
    from kivy.uix.screenmanager import ScreenManager
    from kivy.uix.settings import Settings
    from kivy.uix.widget import Widget

    from barks_reader.core.config_info import ConfigInfo
    from barks_reader.core.fantagraphics_volumes import FantagraphicsArchive
    from barks_reader.core.wall import Wall


WINDOW_SHOW_DELAY = 2.0


class BarksReaderApp(App):
    """The main Kivy application class for the Barks Reader."""

    def __init__(self, config_info: ConfigInfo, comics_db: ComicsDatabase, **kwargs: str) -> None:
        super().__init__(**kwargs)

        self.timing = Timing()

        self.title = APP_TITLE
        # No-menu settings: a single panel with no top spinner (it just repeated the
        # window title), its title pinned above it. Closing is via Escape, handled
        # by SettingsKeyboardNav — the same back-out gesture as every other screen.
        self.settings_cls = PinnedTitleSettings

        self._config_info = config_info
        self._comics_database = comics_db
        self.reader_settings = BuildableReaderSettings()
        self.font_manager = FontManager()
        # One wiki index for the session, over whichever bundle the settings name.
        self._wiki_search = WikiSearch(lambda: self.reader_settings.wiki_bundle_dir)

        self._reader_screen_manager = ReaderScreenManager(self.open_settings)
        self._screen_switchers = self._reader_screen_manager.screen_switchers

        self._main_screen: MainScreen | None = None
        self._comic_reader_screen: ComicBookReaderScreen | None = None
        self._document_reader_screen: DocumentReaderScreen | None = None
        self._wiki_reader_screen: WikiReaderScreen | None = None
        self._corpus_stats_screen: CorpusStatsScreen | None = None
        self._atlas_screen: AtlasScreen | None = None
        self._ledger_screen: QuoteBookScreen | None = None
        self._quotes_screen: QuoteBookScreen | None = None
        self._sound_effects_screen: WallScreen | None = None
        self._characters_screen: WallScreen | None = None
        self._signs_screen: WallScreen | None = None
        self._splashes_screen: WallScreen | None = None
        self._silhouettes_screen: WallScreen | None = None
        self._irregular_panels_screen: WallScreen | None = None
        self._window_manager: WindowManager | None = None
        self._on_stop_done = False

        self._window_geometry = AppWindowGeometryHelper(
            WindowSizeConstraints(
                aspect_ratio=COMIC_PAGE_ASPECT_RATIO,
                chrome_height=ACTION_BAR_SIZE_Y,
            ),
            # The setting is read in build(), which then gives the helper the real one.
            layout_setting=MATCH_THE_SCREEN,
        )

    def suppress_aspect_ratio_correction(self, duration: float = 2.0) -> None:
        """Temporarily suppress aspect ratio corrections.

        Args:
            duration: How long to suppress, in seconds.

        Call this before a programmatic window resize (e.g., closing the comic reader) to
        prevent the correction from firing on spurious OS resize events and creating a loop.

        """
        self._window_geometry.suppress_aspect_ratio_correction(duration)

    def close_app(self) -> None:
        """Stop the app and close its window."""
        # All persistence happens in on_stop, which Kivy runs on every exit
        # path — this quit-button path and a window-manager close alike.
        App.get_running_app().stop()
        Window.close()

    @override
    def on_stop(self) -> None:
        """Persist state that otherwise only flushes on screen exit.

        This is the one hook that runs on every exit path (Quit button or
        window-manager close), so the last-selected node, the place in any comic
        still open and the wiki resume point are all saved here — the same
        guarantee the standalone okf-reader app gives via its own `on_stop`.
        """
        if self._on_stop_done:
            return
        self._on_stop_done = True

        self._window_geometry.stop_polling()

        if self._main_screen is not None:
            _save_on_stop("main screen", self._main_screen.app_closing)

        if self._wiki_reader_screen is not None:
            _save_on_stop("wiki", self._wiki_reader_screen.save_session)

    @override
    def display_settings(self, settings: Widget) -> bool:
        win = self._app_window
        if not win:
            msg = "No windows are set on the application, you cannot open settings yet."
            raise RuntimeError(msg)

        assert self._main_screen is not None
        return self._main_screen.display_settings(win, settings)

    @override
    def get_application_config(self, _default_path: str = "") -> LiteralString | str:  # ty: ignore[lost-keyword-for-regular-parameter]
        return str(self._config_info.app_config_path)

    @override
    def build_config(self, config: ConfigParser) -> None:
        """Set default values for the application configuration."""
        logger.debug("Building application config...")
        # Delegate to the settings class to set its own defaults
        self.reader_settings.build_config(config)

    @override
    def build_settings(self, settings: Settings) -> None:
        # Register our custom widget type with the name 'longpath'
        logger.debug("Building application settings...")
        settings.register_type(LONG_PATH_SETTING, SettingLongPath)
        settings.register_type(OPTIONS_SETTING, SettingOptionsWithValue)
        settings.register_type(NUMERIC_SETTING, SettingNumberEntry)
        settings.register_type(ALT_ESCAPE_KEY_SETTING, SettingAltEscapeKey)

        self.reader_settings.build_settings(settings)
        self.config.write()
        # PinnedTitleSettings has no top menu bar to size (the old spinner bar).

        logger.info(f"Time taken up to build settings: {self.timing.get_elapsed_time_with_unit()}.")

    @override
    def on_config_change(
        self,
        _config: ConfigParser,
        section: str,
        key: str,
        value: Any,
    ) -> None:  # ty: ignore[lost-keyword-for-regular-parameter]
        logger.info(log_markers.CONFIG_CHANGE.format(section=section, key=key, value=value))
        if self.reader_settings.on_changed_setting(section, key, value) and (
            section == BARKS_READER_SECTION
        ):
            if key == ALT_ESCAPE_KEY:
                set_alt_escape_key(keycode_from_setting(value))
            elif key == MAIN_SCREEN_LAYOUT:
                self._window_geometry.set_layout_setting(str(value))
            elif key == USE_VIRTUAL_KEYBOARD:
                _apply_virtual_keyboard_setting(
                    Window, on=self.reader_settings.use_virtual_keyboard
                )
            settings_notifier.notify(section, key)

    @override
    def build(self) -> Widget:
        logger.debug("Building app...")

        assert Window is not None

        self._initialize_settings_and_db()
        self._window_geometry.set_layout_setting(self.reader_settings.main_screen_layout)

        logger.debug("Loading kv files...")
        # Pass the font manager to kv lang so it can be accessed
        Builder.load_string("#:set fm app.font_manager")
        Builder.load_string("#:set sys_paths app.reader_settings.sys_file_paths")

        # First: defines BarButton and the ReaderActionBar rule used by the
        # screen kv files below (and by the lazily loaded comic/document kv).
        Builder.load_file(str(ACTION_BAR_KV_FILE))
        Builder.load_file(str(KIVY_HELPERS_KV_FILE))
        Builder.load_file(str(READER_TREE_VIEW_KV_FILE))
        Builder.load_file(str(TREE_VIEW_SCREEN_KV_FILE))
        Builder.load_file(str(BOTTOM_TITLE_VIEW_SCREEN_KV_FILE))
        Builder.load_file(str(FUN_IMAGE_VIEW_SCREEN_KV_FILE))
        Builder.load_file(str(INDEX_SCREEN_KV_FILE))
        Builder.load_file(str(STATISTICS_SCREEN_KV_FILE))
        Builder.load_file(str(HISTORY_SCREEN_KV_FILE))
        # The widgets' rules first: the screen's rule builds them.
        Builder.load_file(str(SEARCH_WIDGETS_KV_FILE))
        Builder.load_file(str(SEARCH_SCREEN_KV_FILE))
        Builder.load_file(str(MAIN_SCREEN_KV_FILE))

        root = self._build_screens()

        assert self._main_screen is not None
        assert self._window_manager is not None
        self._set_layout_mode(self._window_geometry.layout_mode)
        self._window_geometry.set_main_screen_callbacks(
            update_fonts=self._main_screen.update_fonts,
            layout_mode_changed=self._set_layout_mode,
            reshape_saved_window=self._window_manager.reshape_saved_window,
            set_window_size=self._window_manager.set_window_size,
            set_window_minimum_size=self._window_manager.set_window_minimum_size,
            move_window=self._window_manager.move_window,
        )
        self._window_manager.set_on_fullscreen_left(self._window_geometry.on_fullscreen_left)

        logger.debug("Building the main tree view...")
        self._main_screen.build_tree_view()

        self._finalize_window_setup()

        logger.info(f"Time taken up to build kivy: {self.timing.get_elapsed_time_with_unit()}.")

        return root

    def _initialize_settings_and_db(self) -> None:
        """Handle the initial setup of settings and the database."""
        # Kivy's load_config() has set self.config before build() calls this.
        assert self.config is not None
        bootstrap_reader_environment(
            self.reader_settings,
            self._comics_database,
            self.config,
            self._config_info,
        )

        set_alt_escape_key(self.reader_settings.get_alt_escape_key())
        set_active_theme(self.reader_settings.color_theme)
        install_settings_theme_kv()
        _install_key_press_log(Window)
        install_tap_targets_service(Window)
        install_memory_census_service()
        install_frame_capture_service()
        _install_popup_gallery(self)
        Window.bind(on_key_down=_dismiss_top_popup_on_alt_escape)

        if self.reader_settings.use_virtual_keyboard:
            _apply_virtual_keyboard_setting(Window, on=True)

        self.reader_settings.validate_settings()

    def _build_screens(self) -> ScreenManager:
        logger.debug("Instantiating main screen...")
        # TODO: Can probably move some of these into main_screen
        user_error_handler = UserErrorHandler(
            self.reader_settings, self._reader_screen_manager.screen_switchers.switch_to_settings
        )

        filtered_title_lists = FilteredTitleLists()
        reader_tree_events = ReaderTreeBuilderEventDispatcher()
        tree_view_screen = TreeViewScreen(self.reader_settings)
        bottom_title_view_screen = BottomTitleViewScreen(self.reader_settings, self.font_manager)
        fun_image_view_screen = FunImageViewScreen(self.reader_settings)
        main_index_screen = MainIndexScreen(
            self.reader_settings, self.font_manager, user_error_handler
        )
        speech_index_screen = SpeechIndexScreen(
            self.reader_settings, self.font_manager, user_error_handler
        )
        names_index_screen = EntityIndexScreen(
            EntityType.PERSON, self.reader_settings, self.font_manager, user_error_handler
        )
        locations_index_screen = EntityIndexScreen(
            EntityType.LOCATION, self.reader_settings, self.font_manager, user_error_handler
        )
        statistics_screen = StatisticsScreen(
            self.reader_settings.sys_file_paths.get_statistics_dir()
        )
        history_screen = HistoryScreen()
        search_screen = SearchScreen(
            self.reader_settings, self.font_manager, wiki_search=self._wiki_search
        )

        # One shared window-mode engine + geometry store, injected into both the
        # main screen and the comic reader so the saved windowed geometry lives in
        # one place (no cross-screen seeding of restore geometry).
        window_manager = WindowManager()
        # And the layout's: a layout changed in fullscreen reshapes the saved geometry.
        self._window_manager = window_manager

        screens = ScreenBundle(
            tree_view=tree_view_screen,
            bottom_title_view=bottom_title_view_screen,
            fun_image_view=fun_image_view_screen,
            main_index=main_index_screen,
            speech_index=speech_index_screen,
            names_index=names_index_screen,
            locations_index=locations_index_screen,
            statistics=statistics_screen,
            history=history_screen,
            search=search_screen,
        )
        self._main_screen = MainScreen(
            self._comics_database,
            self.reader_settings,
            reader_tree_events,
            filtered_title_lists,
            self._reader_screen_manager.screen_switchers,
            screens,
            self.font_manager,
            user_error_handler,
            window_manager,
            name=MAIN_READER_SCREEN,
        )
        assert self._main_screen is not None
        self._set_custom_title_bar()
        # In pixels, as the sizes take it: Config's height is in points on a Retina Mac.
        self._main_screen.update_fonts(Window.height)

        logger.debug("Instantiating comic reader screen...")
        comic_reader_screen = get_barks_comic_reader_screen(
            COMIC_BOOK_READER_SCREEN,
            self.reader_settings,
            self._main_screen.app_icon_filepath,
            self.font_manager,
            window_manager,
            self._screen_switchers.switch_to_comic_book_reader,
            self._screen_switchers.close_comic_book_reader,
        )
        self._main_screen.set_comic_book_reader_screen(comic_reader_screen)
        self._comic_reader_screen = comic_reader_screen

        logger.debug("Instantiating document reader screen...")
        document_reader_screen = get_document_reader_screen(
            DOCUMENT_READER_SCREEN,
            self.reader_settings,
            self.font_manager,
            window_manager,
            self._screen_switchers.close_document_reader,
            self._main_screen.goto_title_from_document,
            self._main_screen.on_document_chapter_shown,
        )

        logger.debug("Instantiating wiki reader screen...")
        profile_dir = Path(self._config_info.app_config_dir)
        bundle = self.reader_settings.wiki_bundle_dir
        if bundle is not None:
            # The wiki's resume point used to live beside the app data.
            migrated = migrate_wiki_session(
                Path(self._config_info.app_data_dir), profile_dir, bundle
            )
            if migrated is not None:
                logger.info(f'Copied the wiki session into the profile: "{migrated}".')
        wiki_reader_screen = get_wiki_reader_screen(
            WIKI_READER_SCREEN,
            self.reader_settings,
            self.font_manager,
            self._main_screen.image_selector,
            profile_dir,
            self._wiki_search,
            self._main_screen.goto_title_from_wiki,
            self._screen_switchers.close_wiki_reader,
        )
        self._document_reader_screen = document_reader_screen
        self._wiki_reader_screen = wiki_reader_screen

        logger.debug('Instantiating the "By the Numbers" screen...')
        corpus_stats_screen = get_corpus_stats_screen(
            CORPUS_STATS_SCREEN,
            self.reader_settings.sys_file_paths.get_barks_reader_indexes_dir(),
            self.font_manager,
            self.reader_settings.sys_file_paths.get_by_the_numbers_background_path(),
            self._screen_switchers.close_corpus_stats,
        )
        corpus_stats_screen.set_read_states(self._main_screen.read_states)
        self._corpus_stats_screen = corpus_stats_screen

        logger.debug("Instantiating the atlas screen...")
        atlas_screen = get_atlas_screen(
            ATLAS_SCREEN,
            self.font_manager,
            self._main_screen.image_selector,
            self._main_screen.read_states,
            self._screen_switchers.close_atlas,
            self._main_screen.goto_title_with_pages,
        )
        self._atlas_screen = atlas_screen

        self._ledger_screen, self._quotes_screen = self._build_quote_books()

        (
            self._sound_effects_screen,
            self._characters_screen,
            self._signs_screen,
            self._splashes_screen,
            self._silhouettes_screen,
            self._irregular_panels_screen,
        ) = self._build_walls(comic_reader_screen.comic_book_reader.get_volume_archive)

        reader_screens = ReaderScreens(
            self._main_screen,
            comic_reader_screen,
            document_reader_screen,
            wiki_reader_screen,
            corpus_stats_screen,
            atlas_screen,
            self._ledger_screen,
            self._quotes_screen,
            self._sound_effects_screen,
            self._characters_screen,
            self._signs_screen,
            self._splashes_screen,
            self._silhouettes_screen,
            self._irregular_panels_screen,
        )

        return self._reader_screen_manager.add_screens(reader_screens)

    def _build_quote_books(self) -> tuple[QuoteBookScreen, QuoteBookScreen]:
        """Return the screens of the quote books: Dollars and Cents, and Quotable Barks."""
        assert self._main_screen is not None
        logger.debug("Instantiating the ledger screen...")
        ledger_screen = get_quote_book_screen(
            LEDGER_SCREEN,
            LEDGER_BOOK,
            LedgerSumRow,
            self.font_manager,
            self._main_screen.image_selector,
            self._screen_switchers.close_ledger,
            self._main_screen.goto_title_with_pages,
        )
        logger.debug("Instantiating the Quotable Barks screen...")
        quotes_screen = get_quote_book_screen(
            QUOTES_SCREEN,
            QUOTABLE_BARKS_BOOK,
            QuotableBarksRow,
            self.font_manager,
            self._main_screen.image_selector,
            self._screen_switchers.close_quotes,
            self._main_screen.goto_title_with_pages,
        )
        return ledger_screen, quotes_screen

    def _build_walls(
        self, get_volume_archive: Callable[[int], FantagraphicsArchive | None]
    ) -> tuple[WallScreen, WallScreen, WallScreen, WallScreen, WallScreen, WallScreen]:
        """Return the screens of the walls of pictures, in the order of their rows in the tree.

        Args:
            get_volume_archive: Returns what is known of a volume, which the walls cut the
                panels their tiles are from out of.

        """
        assert self._main_screen is not None
        main_screen = self._main_screen
        sys_paths = self.reader_settings.sys_file_paths
        panels = WallPanels(
            get_volume_archive, sys_paths.get_barks_reader_fantagraphics_panel_segments_root_dir
        )

        def build(
            screen_name: str,
            wall: Wall[Any],
            get_wall_file: Callable[[], Path],
            on_close_screen: Callable[[], None],
        ) -> WallScreen:
            logger.debug(f"Instantiating the {wall.title.lower()} screen...")
            return get_wall_screen(
                screen_name,
                wall,
                self.font_manager,
                main_screen.image_selector,
                get_wall_file,
                panels,
                on_close_screen,
                main_screen.goto_title_with_pages,
                main_screen.goto_tag,
                main_screen.read_title_at_page,
            )

        switchers = self._screen_switchers
        return (
            build(
                SOUND_EFFECTS_SCREEN,
                SOUND_EFFECTS_WALL,
                sys_paths.get_sound_effects_file,
                switchers.close_sound_effects,
            ),
            build(
                CHARACTERS_SCREEN,
                CHARACTERS_WALL,
                sys_paths.get_characters_file,
                switchers.close_characters,
            ),
            build(SIGNS_SCREEN, SIGNS_WALL, sys_paths.get_signs_file, switchers.close_signs),
            build(
                SPLASHES_SCREEN,
                SPLASH_WALL,
                sys_paths.get_splashes_file,
                switchers.close_splashes,
            ),
            build(
                SILHOUETTES_SCREEN,
                SILHOUETTE_WALL,
                sys_paths.get_silhouettes_file,
                switchers.close_silhouettes,
            ),
            build(
                IRREGULAR_PANELS_SCREEN,
                IRREGULAR_WALL,
                sys_paths.get_irregular_panels_file,
                switchers.close_irregular_panels,
            ),
        )

    def _set_layout_mode(self, mode: MainLayoutMode) -> None:
        """Lay the main screen and the full-window readers out for the layout.

        The document reader pairs its pages on the spread and the wiki's fullscreen
        strip takes the pair's shape. A change under an open reader lays it out again
        at once, with the window, which the geometry helper refits anyway. The comic
        reader opens its next comic two-up on the spread.
        """
        assert self._main_screen is not None
        assert self._comic_reader_screen is not None
        assert self._document_reader_screen is not None
        assert self._wiki_reader_screen is not None
        assert self._corpus_stats_screen is not None
        assert self._atlas_screen is not None
        assert self._ledger_screen is not None
        assert self._quotes_screen is not None
        assert self._sound_effects_screen is not None
        assert self._characters_screen is not None
        assert self._signs_screen is not None
        assert self._splashes_screen is not None
        assert self._silhouettes_screen is not None
        assert self._irregular_panels_screen is not None
        self._main_screen.set_layout_mode(mode)
        self._comic_reader_screen.layout_mode = mode.value
        self._document_reader_screen.layout_mode = mode.value
        self._wiki_reader_screen.layout_mode = mode.value
        self._corpus_stats_screen.layout_mode = mode.value
        self._atlas_screen.layout_mode = mode.value
        self._ledger_screen.layout_mode = mode.value
        self._quotes_screen.layout_mode = mode.value
        self._sound_effects_screen.layout_mode = mode.value
        self._characters_screen.layout_mode = mode.value
        self._signs_screen.layout_mode = mode.value
        self._splashes_screen.layout_mode = mode.value
        self._silhouettes_screen.layout_mode = mode.value
        self._irregular_panels_screen.layout_mode = mode.value

    def _set_custom_title_bar(self) -> None:
        assert self._main_screen is not None
        Window.custom_titlebar = True
        title_bar = self._main_screen.ids.action_bar.drag_region
        if not Window.set_custom_titlebar(title_bar):
            logger.warning("Window: setting custom titlebar not allowed on this system.")
            return
        logger.info("Window: setting custom titlebar successful")
        if PLATFORM == Platform.WIN:
            # Windows keeps the caption it no longer shows, and paints it over the
            # app's own bar when the window loses or gains the focus.
            hwnd = find_app_hwnd()
            if hwnd:
                guard_against_native_caption(hwnd)
            else:
                logger.warning("Window: none found to guard against the desktop's caption.")

    def _finalize_window_setup(self) -> None:
        """Finalize window state after the main build process.

        This includes forcing an initial resize event to ensure all widgets
        are correctly sized based on the loaded configuration.
        """
        icon_path = self.reader_settings.sys_file_paths.get_barks_reader_app_window_icon_path()
        self.icon = str(icon_path)
        write_linux_desktop_entry(icon_path, APP_TITLE)
        force_x11_wm_class(APP_NAME)

        # Whatever the monitors now: one can be plugged in later.
        Window.bind(on_move=self._window_geometry.on_window_pos_change)
        Window.bind(on_resize=self._window_geometry.on_window_resize)

        # This is a known Kivy workaround. By briefly changing the window position,
        # we force an `on_resize` event to fire, which ensures that all UI elements
        # that depend on window size are correctly initialized.
        config_left = Config.getint("graphics", "left")  # ty: ignore[missing-union-attribute]
        Window.left = config_left + 1
        Window.left = config_left
        config_top = Config.getint("graphics", "top")  # ty: ignore[missing-union-attribute]
        Window.top = config_top + 1
        Window.top = config_top

        assert self._main_screen is not None
        if self.reader_settings.goto_fullscreen_on_app_start:
            self._main_screen.force_fullscreen()

        self._window_geometry.start_rotation_polling()

        # All the behind the scenes sizing and moving is done.
        # Now make the main window visible.
        def show_the_window(*_args: Any) -> None:  # noqa: ANN401
            _show_main_window(Window, self._window_geometry)
            # Now, with a window and its OpenGL to ask.
            log_system_info(gather_system_info(self.reader_settings))
            monitor = self._window_geometry.current_monitor
            assert self._main_screen is not None
            self._main_screen.warn_if_screen_too_small(monitor.width_pixels, monitor.height_pixels)

        Clock.schedule_once(show_the_window, WINDOW_SHOW_DELAY)


def _apply_virtual_keyboard_setting(window: Any, *, on: bool) -> None:  # noqa: ANN401
    """Turn the on-screen keyboard on or off, at start-up or as the setting changes.

    Args:
        window: The Kivy window.
        on: Whether a tap on a text box is to show the on-screen keyboard.

    """
    if not on:
        _configure_system_keyboard(window)
        return
    _configure_virtual_keyboard(window)
    if PLATFORM == Platform.LINUX:
        # MTD providers, so a touchscreen tap can be told from a mouse click.
        from .touch_keyboard import enable_linux_touchscreen_input  # noqa: PLC0415

        enable_linux_touchscreen_input()


def _configure_system_keyboard(window: Any) -> None:  # noqa: ANN401
    """Put the window back in Kivy's "system" keyboard mode: no on-screen keyboard.

    Any keyboard on show is released first, so a docked one does not stay behind.
    """
    window.release_all_keyboards()
    window.allow_vkeyboard = False
    window.docked_vkeyboard = False
    window.single_vkeyboard = True
    window.use_syskeyboard = True


def _configure_virtual_keyboard(window: Any) -> None:  # noqa: ANN401
    """Put the window in Kivy's "systemanddock" keyboard mode.

    One docked on-screen keyboard appears whenever a text box takes focus, and
    a physical keyboard still types into that box: Kivy routes hardware keys
    to the focused box only while ``use_syskeyboard`` is on. With it off (the
    "dock" mode this setting used to select) the on-screen keyboard appeared
    but every key pressed on a real keyboard was dropped - the settings matrix
    found the search boxes dead under this setting.
    """
    window.allow_vkeyboard = True
    window.docked_vkeyboard = True
    window.single_vkeyboard = True
    window.use_syskeyboard = True


def _install_key_press_log(window: Any) -> None:  # noqa: ANN401
    """Log every key press `window` dispatches, before any handler can consume it.

    A bound observer cannot do this: Kivy calls observers newest-first and stops
    at the first that returns True, so a screen's handler bound later always
    shadows a logger bound at startup. Wrapping the window's ``dispatch`` sees
    the key ahead of them all, and changes nothing else (see ``KEY_PRESSED``).

    Args:
        window: The Kivy window (anything with a ``dispatch`` method).

    """
    original = window.dispatch

    def dispatch(event_name: str, *args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
        if event_name == "on_key_down" and args:
            key = args[0]
            logger.debug(log_markers.KEY_PRESSED.format(key=key, name=KEY_NAMES.get(key, "?")))
        return original(event_name, *args, **kwargs)

    window.dispatch = dispatch


def _install_popup_gallery(app: BarksReaderApp) -> None:
    """Run the popup gallery when ``POPUP_GALLERY_ENV_VAR`` asks for it.

    Its module, every popup's sample content, is imported only then: a table of its
    out of step with the popups would otherwise stop every run of the app at boot.
    """
    if not os.environ.get(POPUP_GALLERY_ENV_VAR):
        return
    from .popup_gallery import install_popup_gallery_service  # noqa: PLC0415

    install_popup_gallery_service(app)


def _save_on_stop(state: str, save: Callable[[], None]) -> None:
    """Run one of the saves made on closing: a failure must not cost the ones after it."""
    try:
        save()
    except Exception:  # noqa: BLE001
        logger.exception(f"Could not save the {state} state on closing: ")


def _dismiss_top_popup_on_alt_escape(
    _win: object, key: int, _scancode: int, _codepoint: str, _modifiers: list[str]
) -> bool:
    """Dismiss a plain ModalView on top, such as the wiki's footnote, on the alternate Escape.

    Real Escape is already handled by Kivy's own ModalView dispatch, so only the alt key
    needs manual forwarding. A `PopupFrame` answers the alt key itself: one it passes on
    is a letter typed into its text box. A popup under the top one is never the target.
    """
    alt = get_alt_escape_key()
    if alt == 0 or key != alt:
        return False
    # Import lazily — kivy's ModalView import is cheap but keeps module top short.
    from kivy.uix.modalview import ModalView  # noqa: PLC0415

    top = next((child for child in Window.children if isinstance(child, ModalView)), None)
    if top is None or isinstance(top, PopupFrame) or not top.auto_dismiss:
        return False
    top.dismiss()
    return True


def _show_main_window(window: Any, window_geometry: AppWindowGeometryHelper) -> None:  # noqa: ANN401
    """Show the main window once its sizing is done, and say so in the log.

    Until the window is shown a key sent to it goes nowhere: the GUI probe's
    boot waits on this line, not on the build finishing, which under load came
    seconds earlier and lost the test's first key.

    The window's boot size is logged once it has settled: a window raised to the
    minimum is corrected to its shape after it is shown (`when_settled`). The position
    in that line is not waited for: a raised window's is from before it is moved.
    """
    window_geometry.set_window_ready()
    window.show()
    close_boot_splash()
    logger.info(log_markers.MAIN_WINDOW_SHOWN)
    window_geometry.when_settled(_log_boot_geometry)


def _log_boot_geometry() -> None:
    log_window_geometry("boot")
    _log_screen_settings()


def _log_screen_settings() -> None:
    logger.info(f"Screen info: {SCREEN_METRICS.SCREEN_INFO[0]}.")
    logger.info(f"Window pos = {Window.left},{Window.top}.")

    assert Config is not None
    logger.info(
        f"Config win pos = {Config.getint('graphics', 'left')},{Config.getint('graphics', 'top')}."
    )
    logger.info(f"Window size = {Window.size}, dpi = {Window.dpi}.")
    logger.info(
        f"Config win size"
        f" = {Config.getint('graphics', 'width')},{Config.getint('graphics', 'height')}."
    )


def _handle_app_exception(
    config_info: ConfigInfo,
    exc_type: type[BaseException] | None,
    exc_value: BaseException | None,
    exc_traceback: TracebackType | None,
) -> None:
    handle_app_fail_with_traceback(
        "app",
        "Barks Reader",
        exc_type,
        exc_value,
        exc_traceback,
        log_path=str(config_info.app_log_path),
        log_the_error=False,
        background_image_file=config_info.error_background_path,
    )


@contextmanager
def _an_interrupt_closes(kivy_app: BarksReaderApp) -> Generator[None]:
    """While the app runs, have an interrupt signal close it as a confirmed quit does.

    Left to Python, the signal raises KeyboardInterrupt wherever the main loop happens
    to be, and nothing is saved. The standalone build meets one on every stop: told to
    terminate, its launcher interrupts the app, which cut short the shutdown the
    terminate signal had already begun.

    The handler only schedules the close, and the line is logged from there: a handler
    runs between any two instructions of the main thread, the log's among them. A second
    interrupt is Python's own again, so an app that will not close can still be stopped.
    """

    def close(_dt: float) -> None:
        logger.info(log_markers.INTERRUPT_CLOSING)
        kivy_app.close_app()

    def on_interrupt(_signal_number: int, _frame: FrameType | None) -> None:
        signal.signal(signal.SIGINT, signal.default_int_handler)
        Clock.schedule_once(close, 0)

    previous = signal.signal(signal.SIGINT, on_interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


def reader_main(config_info: ConfigInfo) -> None:
    """Run the app until it quits, showing the error popup if it fails.

    Args:
        config_info: Where the app's configuration and logs live.

    """
    # noinspection PyBroadException
    try:
        log_screen_metrics()

        comics_database = ComicsDatabase(for_building_comics=False)

        logger.debug("Running kivy app...")

        assert Config is not None
        assert Config.getint("kivy", "exit_on_escape") == 0
        assert config_info.app_log_path is not None
        assert config_info.error_background_path is not None

        kivy_app = BarksReaderApp(config_info, comics_database)

        with _an_interrupt_closes(kivy_app):
            kivy_app.run()
    except Exception:  # noqa: BLE001
        logger.exception("There's been a program error - the Barks reader app is terminating: ")
        _handle_app_exception(config_info, *sys.exc_info())

    logger.debug("Terminating...")
    if Window is None:  # no window provider: the failure above is the whole story
        return
    logger.info(
        f"Final window size = {Window.size}, dpi = {Window.dpi}, pos = {Window.left},{Window.top}."
    )

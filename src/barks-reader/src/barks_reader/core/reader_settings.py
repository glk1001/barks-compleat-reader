from __future__ import annotations

import json
from configparser import RawConfigParser
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from loguru import logger

from .main_layout import MAIN_SCREEN_LAYOUT_OPTIONS, MATCH_THE_SCREEN
from .read_cue import READ_CUE_FIRST_FEW, READ_CUE_OPTIONS
from .reader_consts_and_types import (
    ALT_ESCAPE_KEY_SETTING,
    LONG_PATH_SETTING,
    NUMERIC_SETTING,
    OPTIONS_SETTING,
)
from .reader_file_paths import BarksPanelsExtType, ReaderFilePaths
from .reader_palette import DEFAULT_THEME_NAME, THEME_NAMES
from .reader_utils import expand_path_vars
from .system_file_paths import SystemFilePaths

if TYPE_CHECKING:
    from collections.abc import Callable

READER_FILES_DIR = "Reader Files"  # relative to app data directory
JPG_BARKS_PANELS_ZIP = "Barks Panels.zip"
WIKI_BUNDLE_SUBDIR = "Carl Barks Wiki"

BARKS_READER_SECTION = "Barks Reader"

FANTA_DIR = "fanta_dir"
UNSET_FANTA_DIR_MARKER = "<Fantagraphics Volumes Not Set>"
PREBUILT_COMICS_DIR = "prebuilt_dir"
WIKI_BUNDLE_DIR = "wiki_bundle_dir"
UNSET_WIKI_BUNDLE_DIR_MARKER = "<Carl Barks Wiki Not Set>"
USE_LIVE_WIKI_BUNDLE = "use_live_wiki_bundle"
PNG_BARKS_PANELS_DIR = "png_barks_panels_dir"
USE_PNG_IMAGES = "use_png_images"
USE_PREBUILT_COMICS = "use_prebuilt_comics"
GOTO_SAVED_NODE_ON_START = "goto_saved_node_on_start"
RECORD_READING_HISTORY = "record_reading_history"
CONFIRM_QUIT = "confirm_quit"
COLOR_THEME = "color_theme"
GOTO_FULLSCREEN_ON_APP_START = "goto_fullscreen_on_app_start"
GOTO_FULLSCREEN_ON_COMIC_READ = "goto_fullscreen_on_comic_read"
USE_HARPIES_INSTEAD_OF_LARKIES = "use_harpies"
USE_DEAH_INSTEAD_OF_THEAH = "use_deah"
USE_BLANK_EYEBALLS_FOR_BOMBIE = "use_blank_eyeballs"
USE_GLK_FIREBUG_ENDING = "use_glk_firebug_ending"
IS_FIRST_USE_OF_READER = "is_first_use_of_reader"
LOG_LEVEL = "log_level"
USE_VIRTUAL_KEYBOARD = "use_virtual_keyboard"
MAIN_SCREEN_LAYOUT = "main_screen_layout"
READ_CUE = "read_cue"
DECODE_PAGES_WHOLE = "decode_pages_whole"
SHOW_TOP_VIEW_TITLE_INFO = "show_tree_view_title_info"
SHOW_FUN_VIEW_TITLE_INFO = "show_fun_view_title_info"
MAIN_WINDOW_HEIGHT = "main_window_height"
MAIN_WINDOW_LEFT = "main_window_left"
MAIN_WINDOW_TOP = "main_window_top"
ALT_ESCAPE_KEY = "alt_escape_key"
CHOOSE_ONLY_UNREAD = "choose_only_unread"
ALT_ESCAPE_KEY_UNSET = 0

LOG_LEVEL_OPTIONS = ["TRACE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class FieldKind(Enum):
    """Setting types accepted by Kivy's settings panel."""

    BOOL = "bool"
    INT = NUMERIC_SETTING
    OPTIONS = OPTIONS_SETTING
    LONG_PATH = LONG_PATH_SETTING
    ALT_ESCAPE = ALT_ESCAPE_KEY_SETTING


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Declarative description of a single configurable setting.

    A single :class:`FieldSpec` is the source of truth for the Kivy settings
    schema entry, the ``ConfigParser`` default value, and (optionally) the
    unbound validator method on :class:`ReaderSettings`.
    """

    key: str
    title: str
    desc: str
    kind: FieldKind
    section_header: str | None = None
    options: tuple[str, ...] | None = None
    config_default: Any = None
    expand_vars: bool = False
    validator: Callable[..., bool] | None = None
    # False for a setting the app has its own control for, kept out of the panel.
    in_panel: bool = True


def _resolve_default(spec: FieldSpec) -> Any:  # noqa: ANN401
    """Return ``spec.config_default``, calling it first if it is a zero-arg callable."""
    return spec.config_default() if callable(spec.config_default) else spec.config_default


class ConfigReader(Protocol):
    # Positional-only, and no `*args`/`**kwargs`, so both Kivy's ConfigParser and stdlib's
    # ``configparser.ConfigParser`` satisfy the protocol structurally: the stdlib's
    # ``raw``/``vars``/``fallback`` are keyword-only, so it cannot take the extra
    # positionals a `*args` member would promise (ty 1.x enforces that).
    def get(self, section: str, key: str, /) -> str:
        """Return the setting's text."""
        ...

    def getboolean(self, section: str, key: str, /) -> bool:
        """Return the setting as a bool."""
        ...

    def getint(self, section: str, key: str, /) -> int:
        """Return the setting as an int."""
        ...


class WritableConfig(ConfigReader, Protocol):
    """A config the settings can read and change: Kivy's parser, or the stdlib one."""

    def set(self, section: str, option: str, value: Any) -> None:  # noqa: ANN401
        """Change the setting, in memory."""
        ...


class SavableConfig(WritableConfig, Protocol):
    """A config that saves itself: Kivy's parser. The stdlib's ``write`` takes a file."""

    def write(self) -> None:
        """Save the config to its file."""
        ...


def read_setting_from_config(config: ConfigReader, key: str) -> Any:  # noqa: ANN401
    """Return the typed value for setting ``key`` from a raw ``ConfigParser``.

    Used both by :meth:`ReaderSettings._read` and by pre-init callers
    (e.g. ``minimal_config_info``) that read settings before a full
    :class:`ReaderSettings` is constructed.
    """
    spec = _FIELDS_BY_KEY[key]
    match spec.kind:
        case FieldKind.BOOL:
            return config.getboolean(BARKS_READER_SECTION, key)
        case FieldKind.INT:
            return config.getint(BARKS_READER_SECTION, key)
        case FieldKind.ALT_ESCAPE:
            try:
                return config.getint(BARKS_READER_SECTION, key)
            except (ValueError, TypeError):
                return ALT_ESCAPE_KEY_UNSET
        case FieldKind.LONG_PATH:
            return _path_value(spec, config.get(BARKS_READER_SECTION, key))
        case _:
            return config.get(BARKS_READER_SECTION, key)


def setting_value_from_panel(key: str, value: Any) -> Any:  # noqa: ANN401
    """Return a value the settings panel set for ``key``, typed as reading it back types it.

    Kivy's panel hands ``on_config_change`` the text it wrote to the config: ``"0"`` or
    ``"1"`` for a switch, a plain string for a path. Unconverted, a switch turned off
    (``"0"``) is true, and a path has no ``/`` to join with.

    Args:
        key: The setting.
        value: What the panel set: its text, or a value already typed.

    Returns:
        The value, as reading the setting back would give it.

    """
    spec = _FIELDS_BY_KEY[key]
    text = str(value)
    match spec.kind:
        case FieldKind.BOOL:
            return RawConfigParser.BOOLEAN_STATES[text.lower()]
        case FieldKind.INT:
            return int(text)
        case FieldKind.ALT_ESCAPE:
            try:
                return int(text)
            except ValueError:
                return ALT_ESCAPE_KEY_UNSET
        case FieldKind.LONG_PATH:
            return _path_value(spec, text)
        case _:
            return text


def _path_value(spec: FieldSpec, text: str) -> Path:
    return Path(expand_path_vars(text)) if spec.expand_vars else Path(text)


class ReaderSettings:
    def __init__(self) -> None:
        self._config: WritableConfig | None = None
        self._app_settings_path: Path | None = None
        self._app_data_dir: Path | None = None
        self._user_data_path: Path | None = None
        self._user_history_path: Path | None = None
        self._reader_file_paths: ReaderFilePaths = ReaderFilePaths()
        self._reader_sys_file_paths: SystemFilePaths = SystemFilePaths()

    def _save_settings(self) -> None:
        pass

    def set_config(
        self, config: WritableConfig, app_settings_path: Path, app_data_dir: Path
    ) -> None:
        """Give the settings their config and where the app keeps its files.

        Args:
            config: The parsed settings, read and changed in place.
            app_settings_path: The settings file; the user data and history files are beside it.
            app_data_dir: The app's data folder, which holds Reader Files.

        """
        self._config = config
        self._app_settings_path = app_settings_path
        self._app_data_dir = app_data_dir
        self._user_data_path = app_settings_path.parent / "barks-reader.json"
        self._user_history_path = app_settings_path.parent / "barks-reader-history.json"

    def get_app_settings_path(self) -> Path:
        """Return the settings file."""
        assert self._app_settings_path
        return self._app_settings_path

    def get_user_data_path(self) -> Path:
        """Return the user data file, beside the settings file."""
        assert self._user_data_path
        return self._user_data_path

    def get_user_history_path(self) -> Path:
        """Return the reading history file, beside the settings file."""
        assert self._user_history_path
        return self._user_history_path

    @property
    def file_paths(self) -> ReaderFilePaths:
        """The panel image lookups."""
        return self._reader_file_paths

    @property
    def sys_file_paths(self) -> SystemFilePaths:
        """The lookups of the app's own folders and files in Reader Files."""
        return self._reader_sys_file_paths

    def _read(self, key: str) -> Any:  # noqa: ANN401
        """Return the typed value for setting ``key`` (dispatches via :class:`FieldSpec`)."""
        assert self._config
        return read_setting_from_config(self._config, key)

    # -- Panel image sources (derived; not direct config reads) --

    def set_barks_panels_dir(self) -> None:
        """Point the panel lookups at the PNG folders or the JPG zip, as the setting says."""
        self.force_barks_panels_dir(self._read(USE_PNG_IMAGES))

    def force_barks_panels_dir(self, use_png_images: bool) -> None:
        """Point the panel lookups at the PNG folders or the JPG zip, whatever the setting."""
        if use_png_images:
            self._reader_file_paths.set_barks_panels_source(
                self._read(PNG_BARKS_PANELS_DIR), BarksPanelsExtType.MOSTLY_PNG
            )
        else:
            self._reader_file_paths.set_barks_panels_source(
                self._get_jpg_barks_panels_source(), BarksPanelsExtType.JPG
            )

    def _get_jpg_barks_panels_source(self) -> Path:
        return self.reader_files_dir / JPG_BARKS_PANELS_ZIP

    def _get_barks_panels_ext_type(self) -> BarksPanelsExtType:
        return self._get_barks_panels_ext_type_from_bool(self._read(USE_PNG_IMAGES))

    @staticmethod
    def _get_barks_panels_ext_type_from_bool(use_png_images: bool) -> BarksPanelsExtType:
        return BarksPanelsExtType.MOSTLY_PNG if use_png_images else BarksPanelsExtType.JPG

    # -- Typed config properties (all delegate to ``_read``) --

    @property
    def fantagraphics_volumes_dir(self) -> Path:
        """The Fantagraphics comic zips folder."""
        return self._read(FANTA_DIR)

    @property
    def reader_files_dir(self) -> Path:
        """The Reader Files folder, in the app's data folder."""
        assert self._app_data_dir
        return self.get_reader_files_dir(self._app_data_dir)

    @staticmethod
    def get_reader_files_dir(app_data_dir: Path) -> Path:
        """Return the Reader Files folder in ``app_data_dir``."""
        return app_data_dir / READER_FILES_DIR

    @property
    def prebuilt_comics_dir(self) -> Path:
        """The prebuilt comics folder."""
        return self._read(PREBUILT_COMICS_DIR)

    @property
    def use_prebuilt_archives(self) -> bool:
        """Read comics from the prebuilt comics folder."""
        return self._read(USE_PREBUILT_COMICS)

    @property
    def wiki_bundle_dir(self) -> Path | None:
        """The OKF wiki bundle root in use, or None when unset or not a bundle.

        When ``use_live_wiki_bundle`` is on, this is the ``wiki_bundle_dir``
        setting; otherwise it is the fixed ``reader_files_dir / "Carl Barks
        Wiki"`` copy. The wiki is an optional feature: consumers (the Indexes
        tree node, the wiki screen) simply hide it when this is None. A
        directory only counts as a bundle when its reserved root ``index.md``
        exists.
        """
        if self._read(USE_LIVE_WIKI_BUNDLE):
            value = self._read(WIKI_BUNDLE_DIR)
            if str(value) == UNSET_WIKI_BUNDLE_DIR_MARKER:
                return None
            candidate = Path(value)
        else:
            candidate = self._get_bundled_wiki_bundle_dir()
        if not (candidate / "index.md").is_file():
            return None
        return candidate

    def _get_bundled_wiki_bundle_dir(self) -> Path:
        return self.reader_files_dir / WIKI_BUNDLE_SUBDIR

    @property
    def goto_saved_node_on_start(self) -> bool:
        """When the app starts, go to the tree's last selection."""
        return self._read(GOTO_SAVED_NODE_ON_START)

    @property
    def record_reading_history(self) -> bool:
        """Record every comic read in the Reading History view."""
        return self._read(RECORD_READING_HISTORY)

    @property
    def confirm_quit(self) -> bool:
        """Ask before quitting."""
        return self._read(CONFIRM_QUIT)

    @property
    def color_theme(self) -> str:
        """The colour theme's name."""
        return self._read(COLOR_THEME)

    @property
    def goto_fullscreen_on_app_start(self) -> bool:
        """Go straight to fullscreen when the app starts."""
        return self._read(GOTO_FULLSCREEN_ON_APP_START)

    @property
    def goto_fullscreen_on_comic_read(self) -> bool:
        """Go straight to fullscreen when a comic is opened."""
        return self._read(GOTO_FULLSCREEN_ON_COMIC_READ)

    @property
    def decode_pages_whole(self) -> bool:
        """Decode each page image whole before fitting it to the window."""
        return self._read(DECODE_PAGES_WHOLE)

    @property
    def main_screen_layout(self) -> str:
        """One of `MAIN_SCREEN_LAYOUT_OPTIONS` (core.main_layout)."""
        return self._read(MAIN_SCREEN_LAYOUT)

    @property
    def read_cue(self) -> str:
        """One of `READ_CUE_OPTIONS` (core.read_cue)."""
        return self._read(READ_CUE)

    def get_use_harpies_instead_of_larkies(self) -> bool:
        """Return whether 'The Golden Fleecing' says 'Harpies', not 'Larkies'."""
        return self._read(USE_HARPIES_INSTEAD_OF_LARKIES)

    def get_use_deah_instead_of_theah(self) -> bool:
        """Return whether 'Lost in the Andes!' says 'Deah', not 'Theah'."""
        return self._read(USE_DEAH_INSTEAD_OF_THEAH)

    def get_use_blank_eyeballs_for_bombie(self) -> bool:
        """Return whether Bombie the Zombie has blank eyeballs in 'Voodoo Hoodoo'."""
        return self._read(USE_BLANK_EYEBALLS_FOR_BOMBIE)

    def get_use_glk_firebug_ending(self) -> bool:
        """Return whether 'The Firebug' ends without the Fantagraphics ending."""
        return self._read(USE_GLK_FIREBUG_ENDING)

    def get_alt_escape_key(self) -> int:
        """Return the extra key that acts as Escape, or 0 when there is none."""
        return self._read(ALT_ESCAPE_KEY)

    def set_alt_escape_key(self, keycode: int) -> None:
        """Make ``keycode`` the extra key that acts as Escape, and save the settings."""
        logger.info(f"Setting alt_escape_key = {keycode}.")
        assert self._config
        self._config.set(BARKS_READER_SECTION, ALT_ESCAPE_KEY, int(keycode))
        self._save_settings()

    @property
    def choose_only_unread(self) -> bool:
        """Whether 'Choose for me' picks only from the stories not yet started.

        Set by the tick row that heads 'Choose for me', not in the settings panel;
        setting it saves the settings.
        """
        return self._read(CHOOSE_ONLY_UNREAD)

    @choose_only_unread.setter
    def choose_only_unread(self, value: bool) -> None:
        logger.info(f"Setting choose_only_unread = {value}.")
        assert self._config
        self._config.set(BARKS_READER_SECTION, CHOOSE_ONLY_UNREAD, 1 if value else 0)
        self._save_settings()

    @property
    def show_top_view_title_info(self) -> bool:
        """Show the title the top image is from."""
        return self._read(SHOW_TOP_VIEW_TITLE_INFO)

    @property
    def show_fun_view_title_info(self) -> bool:
        """Show the title the bottom image is from."""
        return self._read(SHOW_FUN_VIEW_TITLE_INFO)

    @property
    def is_first_use_of_reader(self) -> bool:
        """Whether the reader is on its first use; setting it saves the settings."""
        return self._read(IS_FIRST_USE_OF_READER)

    @property
    def log_level(self) -> str:
        """The log level's name."""
        return self._read(LOG_LEVEL)

    @property
    def use_virtual_keyboard(self) -> bool:
        """Always show an on-screen keyboard for the search fields."""
        return self._read(USE_VIRTUAL_KEYBOARD)

    @is_first_use_of_reader.setter
    def is_first_use_of_reader(self, value: bool) -> None:
        logger.info(f"Setting is_first_use_of_reader = {value}.")
        assert self._config
        self._config.set(BARKS_READER_SECTION, IS_FIRST_USE_OF_READER, 1 if value else 0)
        self._save_settings()

    # -- Validators (only non-trivial ones; trivial ones are absent and treated as always-valid) --

    def is_valid_fantagraphics_volumes_dir(self, dir_path: Path) -> bool:
        """Return whether ``dir_path`` will do: any path with prebuilt comics, else a folder."""
        if self.use_prebuilt_archives:
            return True
        return self._is_valid_dir(dir_path)

    def _is_valid_prebuilt_comics_dir(self, dir_path: Path) -> bool:
        return (not self.use_prebuilt_archives) or self._is_valid_dir(dir_path)

    def _is_valid_use_prebuilt_archives(self, use_prebuilt_archives: bool) -> bool:
        if not use_prebuilt_archives:
            return True
        return self._is_valid_prebuilt_comics_dir(self.prebuilt_comics_dir)

    def _is_valid_wiki_bundle_dir(self, dir_path: Path) -> bool:
        # The wiki is optional: unset is always valid; a set path must be an
        # actual bundle — the same root index.md gate as the wiki_bundle_dir
        # property — so a typo or a non-bundle directory gets flagged rather
        # than validating green while the wiki node silently never appears.
        if not self._read(USE_LIVE_WIKI_BUNDLE):
            return True
        if str(dir_path) == UNSET_WIKI_BUNDLE_DIR_MARKER:
            return True
        return self._is_valid_dir(dir_path) and (dir_path / "index.md").is_file()

    def _is_valid_use_live_wiki_bundle(self, use_live_wiki_bundle: bool) -> bool:
        # The bundled Reader Files copy is optional (the wiki just hides when
        # it is missing), so turning the live bundle off is always valid.
        if not use_live_wiki_bundle:
            return True
        return self._is_valid_wiki_bundle_dir(self._read(WIKI_BUNDLE_DIR))

    def _is_valid_png_barks_panels_dir(self, dir_path: Path) -> bool:
        return (not self._read(USE_PNG_IMAGES)) or self._is_valid_dir(dir_path)

    def _is_valid_jpg_barks_panels_source(self, source_path: Path) -> bool:
        return self._read(USE_PNG_IMAGES) or source_path.is_file()

    def _is_valid_use_png_images(self, use_png_images: bool) -> bool:
        if use_png_images:
            return self._is_valid_png_barks_panels_dir(self._read(PNG_BARKS_PANELS_DIR))
        return self._is_valid_jpg_barks_panels_source(self._get_jpg_barks_panels_source())

    @staticmethod
    def _is_valid_dir(dir_path: str | Path) -> bool:
        path = Path(dir_path)

        if path.is_dir():
            return True

        logger.error(f'Reader Settings: Required directory not found: "{path}".')
        return False


# ``_FIELDS`` lives below :class:`ReaderSettings` so each ``validator`` can be a real
# unbound-method reference (type-checked, rename-safe) rather than a string lookup.
_FIELDS: tuple[FieldSpec, ...] = (
    # -- Folders --
    FieldSpec(
        key=FANTA_DIR,
        title="Fantagraphics Directory",
        desc="Fantagraphics comic zips directory.",
        kind=FieldKind.LONG_PATH,
        section_header="Folders",
        config_default=UNSET_FANTA_DIR_MARKER,
        validator=ReaderSettings.is_valid_fantagraphics_volumes_dir,
    ),
    # -- Reading --
    # One layout for the main screen and the comic reader: on the spread a comic
    # opens two pages at a time (the bar's Double Page toggles the comic at hand). A
    # separate "Double Page Mode" setting went on 2026-10-30; its ini key is ignored.
    FieldSpec(
        key=MAIN_SCREEN_LAYOUT,
        title="Layout",
        desc="The tree above the current view on one page, or beside it on a two-page"
        " spread, where comics open two pages at a time. Matching the screen gives the"
        " spread when two pages fit side by side.",
        kind=FieldKind.OPTIONS,
        options=MAIN_SCREEN_LAYOUT_OPTIONS,
        section_header="Reading",
        config_default=MATCH_THE_SCREEN,
    ),
    FieldSpec(
        key=GOTO_FULLSCREEN_ON_COMIC_READ,
        title="Go Straight to Fullscreen for Comic Reading",
        desc="When you press the comic read button, go straight to fullscreen"
        " mode to read the comic.",
        kind=FieldKind.BOOL,
        config_default=0,
    ),
    FieldSpec(
        key=READ_CUE,
        title="Say 'Read this story' on the Story Picture",
        desc="The picture beside a story's details opens its comic. Say so on the"
        " picture for the first few comics opened from it, always, or never.",
        kind=FieldKind.OPTIONS,
        options=READ_CUE_OPTIONS,
        config_default=READ_CUE_FIRST_FEW,
    ),
    FieldSpec(
        key=RECORD_READING_HISTORY,
        title="Record Reading History",
        desc="Record every comic you read in the Reading History view.",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    FieldSpec(
        key=DECODE_PAGES_WHOLE,
        title="Decode Pages Whole",
        desc="Decode every page image whole before fitting it to the window, for the"
        " sharpest page. Comics take longer to open. Makes no difference on a 4K"
        " screen, where pages are decoded whole anyway.",
        kind=FieldKind.BOOL,
        config_default=0,
    ),
    # -- Appearance --
    FieldSpec(
        key=COLOR_THEME,
        title="Color Theme",
        desc="Color theme for the app's accents, selection bar, and labels. (Restart required.)",
        kind=FieldKind.OPTIONS,
        options=THEME_NAMES,
        section_header="Appearance",
        config_default=DEFAULT_THEME_NAME,
    ),
    FieldSpec(
        key=SHOW_TOP_VIEW_TITLE_INFO,
        title="Show Title Info in Top View",
        desc="Show the title associated with the top image.",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    FieldSpec(
        key=SHOW_FUN_VIEW_TITLE_INFO,
        title="Show Title Info in Bottom View",
        desc="Show the title associated with the bottom image.",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    # -- Startup --
    FieldSpec(
        key=GOTO_SAVED_NODE_ON_START,
        title="Go to Last Selection on App Start",
        desc="When the app starts, go to the last selection in the tree view.",
        kind=FieldKind.BOOL,
        section_header="Startup",
        config_default=1,
    ),
    FieldSpec(
        key=GOTO_FULLSCREEN_ON_APP_START,
        title="Go Straight to Fullscreen on App Start",
        desc="When the app starts it will go straight to fullscreen mode.",
        kind=FieldKind.BOOL,
        config_default=0,
    ),
    # -- Window --
    FieldSpec(
        key=MAIN_WINDOW_HEIGHT,
        title="Main Window Height",
        desc="Height for the main window; the width is calculated automatically"
        " from this value. Set to 0 for the best fit. (Restart required.)",
        kind=FieldKind.INT,
        section_header="Window",
        config_default=0,
    ),
    FieldSpec(
        key=MAIN_WINDOW_LEFT,
        title="Main Window Left",
        desc="Left position of the main window. Set to -1 for a good default"
        " position. (Restart required.)",
        kind=FieldKind.INT,
        config_default=-1,
    ),
    FieldSpec(
        key=MAIN_WINDOW_TOP,
        title="Main Window Top",
        desc="Top position of the main window. Set to -1 for a good default"
        " position. (Restart required.)",
        kind=FieldKind.INT,
        config_default=-1,
    ),
    # -- Controls --
    FieldSpec(
        key=CONFIRM_QUIT,
        title="Confirm Before Quitting",
        desc="Ask for confirmation when the app close button is pressed.",
        kind=FieldKind.BOOL,
        section_header="Controls",
        config_default=1,
    ),
    FieldSpec(
        key=ALT_ESCAPE_KEY,
        title="Alternate Escape Key",
        desc="Optional extra key that behaves like Escape (for remote controls"
        " without an Escape key). Real Escape always still works.",
        kind=FieldKind.ALT_ESCAPE,
        config_default=ALT_ESCAPE_KEY_UNSET,
    ),
    FieldSpec(
        key=USE_VIRTUAL_KEYBOARD,
        title="Use Virtual Keyboard",
        desc="Always show an on-screen keyboard when tapping search fields, even"
        " if a physical keyboard is connected.",
        kind=FieldKind.BOOL,
        config_default=0,
    ),
    # -- Controversial Censorship Fixes --
    FieldSpec(
        key=USE_HARPIES_INSTEAD_OF_LARKIES,
        title="Use 'Harpies' Instead of 'Larkies'",
        desc="When reading 'The Golden Fleecing', use 'Harpies' instead of 'Larkies'.",
        kind=FieldKind.BOOL,
        section_header="Controversial Censorship Fixes",
        config_default=1,
    ),
    FieldSpec(
        key=USE_DEAH_INSTEAD_OF_THEAH,
        title="Use 'Deah' Instead of 'Theah'",
        desc="When reading 'Lost in the Andes!', use 'Deah' instead of 'Theah'.",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    FieldSpec(
        key=USE_BLANK_EYEBALLS_FOR_BOMBIE,
        title="Use Blank Eyeballs for Bombie",
        desc="When reading 'Voodoo Hoodoo', use blank eyeballs for Bombie the Zombie.",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    FieldSpec(
        key=USE_GLK_FIREBUG_ENDING,
        title="Don't Use Fantagraphics Ending for 'The Firebug'",
        desc="When reading 'The Firebug', don't use the Fantagraphics ending.",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    # -- Advanced -- (logging, first-run, image sources, prebuilt comics, wiki
    # bundle: for power users; kept last so everyday settings come first.)
    FieldSpec(
        key=LOG_LEVEL,
        title="Log Level",
        desc="Level of logging information. (Restart required.)",
        kind=FieldKind.OPTIONS,
        options=tuple(LOG_LEVEL_OPTIONS),
        section_header="Advanced",
        config_default="INFO",
    ),
    FieldSpec(
        key=IS_FIRST_USE_OF_READER,
        title="First Use of Reader",
        desc="Treat the next launch as a first run, re-running first-use setup."
        " (Restart required.)",
        kind=FieldKind.BOOL,
        config_default=1,
    ),
    FieldSpec(
        key=USE_PNG_IMAGES,
        title="Use PNG Images",
        desc="Use PNG images where possible. (Restart required.)",
        kind=FieldKind.BOOL,
        config_default=1,
        validator=ReaderSettings._is_valid_use_png_images,  # noqa: SLF001
    ),
    FieldSpec(
        key=PNG_BARKS_PANELS_DIR,
        title="PNG Barks Panels Directory",
        desc="Directory containing Barks panels PNG images.",
        kind=FieldKind.LONG_PATH,
        config_default=ReaderFilePaths.get_default_png_barks_panels_source,
        expand_vars=True,
        validator=ReaderSettings._is_valid_png_barks_panels_dir,  # noqa: SLF001
    ),
    FieldSpec(
        key=USE_PREBUILT_COMICS,
        title="Use Prebuilt Comics",
        desc="Read comics from the prebuilt comics folder.",
        kind=FieldKind.BOOL,
        config_default=0,
        validator=ReaderSettings._is_valid_use_prebuilt_archives,  # noqa: SLF001
    ),
    FieldSpec(
        key=PREBUILT_COMICS_DIR,
        title="Prebuilt Comics Directory",
        desc="Directory containing specially prebuilt comics.",
        kind=FieldKind.LONG_PATH,
        config_default=ReaderFilePaths.get_default_prebuilt_comic_zips_dir,
        expand_vars=True,
        validator=ReaderSettings._is_valid_prebuilt_comics_dir,  # noqa: SLF001
    ),
    FieldSpec(
        key=USE_LIVE_WIKI_BUNDLE,
        title="Use Live Wiki Bundle",
        desc="Use the 'Carl Barks Wiki Directory' setting instead of the copy in"
        " the Reader Files folder. (Restart required.)",
        kind=FieldKind.BOOL,
        config_default=0,
        validator=ReaderSettings._is_valid_use_live_wiki_bundle,  # noqa: SLF001
    ),
    FieldSpec(
        key=WIKI_BUNDLE_DIR,
        title="Carl Barks Wiki Directory",
        desc="Directory of the Carl Barks Wiki knowledge bundle (its root holds"
        " an index.md). Only used when 'Use Live Wiki Bundle' is on; when not"
        " set, the wiki entry is hidden from the Indexes tree. (Restart required.)",
        kind=FieldKind.LONG_PATH,
        config_default=UNSET_WIKI_BUNDLE_DIR_MARKER,
        expand_vars=True,
        validator=ReaderSettings._is_valid_wiki_bundle_dir,  # noqa: SLF001
    ),
    # -- Not in the panel --
    FieldSpec(
        key=CHOOSE_ONLY_UNREAD,
        title="Choose Only From Stories Not Yet Read",
        desc="Whether 'Choose for me' picks only from the stories not yet started."
        " Set by the tick row that heads 'Choose for me'.",
        kind=FieldKind.BOOL,
        config_default=0,
        in_panel=False,
    ),
)

_FIELDS_BY_KEY: dict[str, FieldSpec] = {f.key: f for f in _FIELDS}


def _get_reader_settings_json() -> str:
    items: list[dict[str, Any]] = []
    for spec in _FIELDS:
        if not spec.in_panel:
            continue
        if spec.section_header:
            items.append({"type": "title", "title": spec.section_header})
        entry: dict[str, Any] = {
            "title": spec.title,
            "desc": spec.desc,
            "type": spec.kind.value,
            "section": BARKS_READER_SECTION,
            "key": spec.key,
        }
        if spec.options is not None:
            entry["options"] = list(spec.options)
        # No `value`: a setting row reads the config. A value here is set on the row
        # as it is built, before it reads the config, and the row's value handler
        # writes it to the config, with nothing told (the panel is not yet bound to
        # the app), so opening the settings reset every options setting to its
        # default (the layout, the theme, the log level; 2026-10-29).
        items.append(entry)
    return json.dumps(items)


class BuildableConfigParser(SavableConfig, Protocol):
    def setdefaults(self, section: str, defaults: dict[str, Any]) -> None:
        """Give the section's unset settings these values."""
        ...


class Settings(Protocol):
    def add_json_panel(self, section: str, config: SavableConfig, data: str) -> None:
        """Add a panel titled ``section`` of the settings ``data`` lists, as JSON, on ``config``."""
        ...

    interface: Any

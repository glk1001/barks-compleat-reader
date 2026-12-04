# Need to sort out Android packages and how to handle installer.
# ruff: noqa: ERA001

import os
import random
import sys
from collections.abc import Callable
from pathlib import Path

from loguru import logger
from loguru_config import LoguruConfig

from .platform_info import IS_MACOS, PLATFORM, Platform

APP_NAME = "barks-reader"

# True when running from a compiled/standalone build. Nuitka defines ``__compiled__``
# in every module it compiles, so this is False in a normal (dev/pytest) interpreter.
IS_COMPILED = "__compiled__" in globals()

BARKS_READER_INSTALLER_FAILED_FLAG_FILE = "barks-reader-installer-failed.flag"
RANDOM_SEED_ENV_VAR = "BARKS_READER_RANDOM_SEED"
IOS_CONFIG_DIR = "~/Documents"

LINUX_FANTA_VOLUMES_SEARCH_PATH = ["~/opt/barks-reader", "~/Documents", "~/Books"]
WINDOWS_FANTA_VOLUMES_SEARCH_PATH = ["~/BarksReader", "~/Documents", "~/Books"]
MACOS_FANTA_VOLUMES_SEARCH_PATH = [
    "~/Applications/BarksReader",
    "~/BarksReader",
    "~/Documents",
    "~/Books",
]

# This app will hook into kivy logging, so there is no kivy console
# logging required.


def _running_under_pytest() -> bool:
    return "pytest" in sys.modules


def _assert_kivy_not_yet_imported() -> None:
    """Raise ImportError if any kivy module has already been imported.

    This module sets environment variables (KIVY_HOME, KIVY_NO_ARGS, KIVY_NO_CONSOLELOG)
    that Kivy reads on first import. If Kivy is already loaded, those env vars have no
    effect and the app will misbehave silently.

    Skipped under pytest, where test isolation means Kivy may already be loaded.
    """
    if _running_under_pytest():
        return

    kivy_modules = [name for name in sys.modules if name == "kivy" or name.startswith("kivy.")]
    if kivy_modules:
        loaded = ", ".join(sorted(kivy_modules)[:5])
        msg = (
            f"Kivy was imported before barks_reader.core.config_info. "
            f"This breaks env-var configuration (KIVY_HOME, KIVY_NO_ARGS, etc.). "
            f"Already-loaded kivy modules: {loaded}. "
            f"Fix: ensure config_info is imported before any kivy import."
        )
        raise ImportError(msg)


_assert_kivy_not_yet_imported()

os.environ["KIVY_NO_ARGS"] = "1"
os.environ["KIVY_NO_CONSOLELOG"] = "1"

# Pin the SDL2 window class so Wayland compositors (and X11 window managers) can
# match the running window against the freedesktop ``barks-reader.desktop`` entry
# and show the correct icon in the taskbar/dock. Must be set before SDL2 init.
# SDL_APP_ID is the modern unified hint (SDL 2.0.18+); the WMCLASS pair is the
# pre-2.0.18 fallback.
os.environ.setdefault("SDL_APP_ID", APP_NAME)
os.environ.setdefault("SDL_VIDEO_WAYLAND_WMCLASS", APP_NAME)
os.environ.setdefault("SDL_VIDEO_X11_WMCLASS", APP_NAME)


def get_app_exe_dir() -> Path:
    """Return the app's anchor directory beside the running executable.

    In a compiled/standalone (Nuitka) build this is the directory of the launched
    binary (``sys.argv[0]``) — the directory beside which the installer data zips are
    shipped and into which config/data are installed. On macOS the binary lives inside
    the ``.app`` bundle (``<name>.app/Contents/MacOS``), so the anchor is the directory
    containing the bundle. In a development checkout there is no bundled executable, so
    this returns the historical layout anchor (the parent of the repository root);
    config/data locations then come from env vars instead.
    """
    if IS_COMPILED:
        exe_path = Path(sys.argv[0]).resolve()
        for parent in exe_path.parents:
            if parent.suffix == ".app":
                # macOS app bundle: anchor beside the bundle, not inside it.
                return parent.parent
        return exe_path.parent

    # The nearest directory up holding main.py, not a fixed depth: mutmut runs a copy
    # of this module from a deeper folder (src/barks-reader/mutants/src/...).
    main_script_dir = next(p for p in Path(__file__).parents if (p / "main.py").is_file())
    return main_script_dir.parent


def app_log_path_under(kivy_config_dir: Path) -> Path:
    """Return the app's log file, given Kivy's config folder (``KIVY_HOME``).

    Args:
        kivy_config_dir: Kivy's folder under the app's config folder.

    """
    return kivy_config_dir / "logs" / (APP_NAME + ".log")


class ConfigInfo:
    """Configure the apps config directory and force Kivy to use it.

    To do this, we make the KIVY_HOME directory to be under the apps config dir.
    For this to work, this module must be imported before any kivy imports.
    """

    def __init__(self) -> None:
        self.is_running_compiled = IS_COMPILED

        self.app_dir = get_app_exe_dir()

        self._app_name = APP_NAME
        self.app_config_dir: Path = None  # ty: ignore[invalid-assignment]
        self.app_config_path: Path = None  # ty: ignore[invalid-assignment]
        self.app_data_dir: Path = None  # ty: ignore[invalid-assignment]
        self.kivy_config_dir: Path = None  # ty: ignore[invalid-assignment]
        self.app_log_path: Path = None  # ty: ignore[invalid-assignment]
        self.error_background_path: Path = None  # ty: ignore[invalid-assignment]

        self._setup_app_config_dir()

        assert self.app_config_dir
        assert self.app_config_path
        assert self.app_data_dir
        assert self.kivy_config_dir
        assert self.app_log_path

    def is_app_installed(self) -> bool:
        """Return True if the app config file exists (first-run install completed)."""
        return self.app_config_path.is_file()

    def _setup_app_config_dir(self) -> None:
        self.app_config_dir = self._get_app_config_dir()
        assert self.app_config_dir

        self.app_config_dir.mkdir(parents=True, exist_ok=True)
        if not self.app_config_dir.is_dir():
            msg = f'Could not create app config directory "{self.app_config_dir}".'
            raise RuntimeError(msg)

        self.app_config_path = self.app_config_dir / (self._app_name + ".ini")

        self.app_data_dir = self._get_app_data_dir()
        assert self.app_data_dir

        self.kivy_config_dir = self.app_config_dir / "kivy"
        _assert_kivy_not_yet_imported()
        os.environ["KIVY_HOME"] = str(self.kivy_config_dir)

        self.app_log_path = app_log_path_under(self.kivy_config_dir)
        self.app_log_path.parent.mkdir(parents=True, exist_ok=True)

    def get_executable_name(self) -> str:
        """Return the standalone build's file name: app name and platform, ".exe" on Windows."""
        executable_name = self._app_name + "-" + PLATFORM.value

        if PLATFORM == Platform.WIN:
            executable_name += ".exe"

        return executable_name

    def _get_dir_from_env(self, kind: str, build_dir: Callable[[], Path]) -> Path:
        # The env var is how a development run finds its config and data, and how a
        # test harness points a build at a scratch profile: set, it wins in a build
        # too. A user's build has it unset, and takes `build_dir`.
        app_env_var = f"{self._app_name.upper().replace('-', '_')}_{kind.upper()}_DIR"
        if app_env_var in os.environ:
            return Path(os.environ[app_env_var])
        if not self.is_running_compiled:
            msg = f'Not a compiled standalone build. Expected {kind} env var "{app_env_var}".'
            raise RuntimeError(msg)

        return build_dir()

    def _get_app_config_dir(self) -> Path:
        return self._get_dir_from_env("config", self._get_user_app_config_dir)

    def _get_user_app_config_dir(self) -> Path:
        # Determine and return the user_data_dir.
        if PLATFORM == Platform.IOS:
            config_dir = Path(IOS_CONFIG_DIR).expanduser() / self._app_name
        elif PLATFORM == Platform.ANDROID:
            # from jnius import autoclass
            #
            # PythonActivity = autoclass("org.kivy.android.PythonActivity")
            # context = cast("android.content.Context", PythonActivity.mActivity)
            # file_p = cast("java.io.File", context.getFilesDir())
            # config_dir = Path(file_p.getAbsolutePath())
            # TODO: This is wrong. Need to fix for Android.
            config_dir = self.app_dir
        else:  # anything else...:
            config_dir = self.app_dir
            config_dir /= "config"

        # Need to sort out Android and installer requirements.
        return config_dir

    def _get_app_data_dir(self) -> Path:
        return self._get_dir_from_env("data", lambda: self.app_dir)


def seed_random_from_env() -> int | None:
    """Pin the global random sequence when BARKS_READER_RANDOM_SEED is set.

    The reader picks its backgrounds, insets and fun images with the global
    ``random`` module, so every launch looks different. That is the point in
    normal use, but it makes a scripted run unrepeatable: the same keystrokes
    produce different pictures every time, so a re-recorded demo clip never
    matches the one it replaces and two runs cannot be compared.

    With the variable unset - the normal case - nothing is seeded and the app
    behaves exactly as before.

    Returns:
        The seed that was applied, or None if the variable was unset or not a
        whole number.

    """
    raw = os.environ.get(RANDOM_SEED_ENV_VAR)
    if raw is None:
        return None
    try:
        seed = int(raw)
    except ValueError:
        logger.warning(f'Ignoring {RANDOM_SEED_ENV_VAR}="{raw}": expected a whole number.')
        return None

    random.seed(seed)
    logger.info(f"Random seed pinned to {seed} by {RANDOM_SEED_ENV_VAR}.")
    return seed


def barks_reader_installer_failed() -> bool:
    """Return whether the last run of the installer left its failed flag beside the executable."""
    return get_barks_reader_installer_failed_flag_file().is_file()


def set_barks_reader_installer_failed_flag() -> None:
    """Leave the installer's failed flag beside the executable, for the next run to find."""
    with get_barks_reader_installer_failed_flag_file().open("w"):
        pass


def remove_barks_reader_installer_failed_flag() -> None:
    """Remove the installer's failed flag, if it is there."""
    get_barks_reader_installer_failed_flag_file().unlink(missing_ok=True)


def get_barks_reader_installer_failed_flag_file() -> Path:
    """Return where the installer's failed flag goes: beside the executable."""
    # Put the flag file in the same directory as the executable.
    return get_app_exe_dir() / BARKS_READER_INSTALLER_FAILED_FLAG_FILE


# Make these log variables global so loguru-config can access them.
APP_LOGGING_NAME = "app"  # For use by 'loguru-config'
KIVY_LOGGING_NAME = "kivy"
log_level = "DEBUG"
log_path = None


def get_log_level() -> str:
    """Return the app's log level, as `setup_loguru` set it (for loguru-config)."""
    return log_level


def get_log_path() -> Path | None:
    """Return the app's log file, as `setup_loguru` set it, or None before that."""
    return log_path


def setup_loguru(cfg_info: ConfigInfo, log_lvl: str) -> None:
    """Configure loguru from the app's ``log-config.yaml``, or fall back to an emergency log.

    Args:
        cfg_info: The app's folders: the config file's, and the log file's.
        log_lvl: The level to log at, which the config reads through `get_log_level`.

    """
    global log_path  # noqa: PLW0603
    log_path = cfg_info.app_log_path

    global log_level  # noqa: PLW0603
    log_level = log_lvl

    _run_loguru_config(cfg_info)


def _run_loguru_config(cfg_info: ConfigInfo) -> None:
    # noinspection PyBroadException
    try:
        LoguruConfig.load(cfg_info.app_config_dir / "log-config.yaml")
    except Exception:  # noqa: BLE001
        # loguru's own stderr handler goes first, or every line is printed twice.
        logger.remove()
        logger.add(sys.stderr, level=log_level, backtrace=True, diagnose=True)
        logger.add(str(cfg_info.app_log_path), level=log_level, backtrace=True, diagnose=True)
    else:
        return  # all is well!

    # Failed but try again. Should fail again but at least the exception will be properly
    # logged with the above emergency config. Should it load, it replaces those handlers
    # (`logger.configure` removes every handler first). A Ctrl-C is not a bad config.
    # noinspection PyBroadException
    try:
        LoguruConfig.load(cfg_info.app_config_dir / "log-config.yaml")
    except Exception:  # noqa: BLE001
        logger.exception("LoguruConfig failed: ")
        sys.exit(1)


def find_fanta_volumes_dirpath(config_info: ConfigInfo, fanta_volumes_dirname: str) -> Path | None:
    """Look for the Fantagraphics library folder: in the app's data folder, then the platform's.

    Args:
        config_info: The app's folders, the data folder first on the search path.
        fanta_volumes_dirname: The library folder's name.

    Returns:
        The folder, or None, with a warning naming the search path, if it is nowhere on it.

    """
    if PLATFORM == Platform.WIN:
        search_path = WINDOWS_FANTA_VOLUMES_SEARCH_PATH
    elif IS_MACOS:
        search_path = MACOS_FANTA_VOLUMES_SEARCH_PATH
    else:
        search_path = LINUX_FANTA_VOLUMES_SEARCH_PATH

    vol_path = _find_fanta_volumes(config_info, fanta_volumes_dirname, search_path)
    if not vol_path:
        logger.warning(
            f"Could not find Fantagraphics Barks Library"
            f' directory "{fanta_volumes_dirname}".'
            f' Looked in search path "{search_path}".'
        )

    return vol_path


def _find_fanta_volumes(
    config_info: ConfigInfo, fanta_volumes_dirname: str, search_path: list[str]
) -> Path | None:
    search_path = [str(config_info.app_data_dir), *search_path]
    return _find_dir_on_search_path(search_path, fanta_volumes_dirname)


def _find_dir_on_search_path(search_path: list[str], target_dirname: str) -> Path | None:
    """Return the first ``<search dir>/<target_dirname>`` folder, or None.

    A search folder the app may not look in (``~/Documents`` without macOS's permission,
    or one behind Windows' controlled folder access) is skipped, not fatal.
    """
    for path in search_path:
        dirpath = Path(path).expanduser()
        candidate = dirpath / target_dirname
        try:
            if not dirpath.is_dir():
                logger.debug(f'Searching: "{dirpath}" is not a directory.')
                continue
            if candidate.is_dir():
                return candidate
        except OSError as exc:
            logger.debug(f'Searching: cannot look in "{dirpath}" ({exc}).')
            continue
        logger.debug(f'Searching: "{target_dirname}" not found under "{dirpath}".')

    return None

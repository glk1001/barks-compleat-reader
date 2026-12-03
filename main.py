#!/usr/bin/env python3
# ruff: noqa: PLC0415, E402
# -------------------------------------------------------------------- #
# --- We need to change the KIVY_HOME directory to be under this   --- #
# --- app's settings directory. The 'barks_reader.core.config_info'--- #
# --- module handles this, and for this to work, we need to import --- #
# --- it before any kivy imports.                                  --- #

import gc
import os
import sys
import threading
from pathlib import Path
from types import TracebackType

import typer
from comic_utils.timing import Timing

_timing = Timing()

# config_info sets KIVY_HOME and other env vars that Kivy reads on first
# import. A runtime guard in config_info.py enforces this ordering.
from barks_reader.core.config_info import (
    KIVY_LOGGING_NAME,
    ConfigInfo,
    barks_reader_installer_failed,
    get_barks_reader_installer_failed_flag_file,
    get_log_level,
    get_log_path,
    log_level,
    seed_random_from_env,
    setup_loguru,
)
from barks_reader.core.data_pack import INSTALL_DATA_PACK_ARG, read_installed
from barks_reader.core.kivy_log_handler import LoguruKivyHandler
from barks_reader.core.log_markers import APP_STARTING, DATA_PACK_INSTALLED
from barks_reader.core.main_layout import choose_main_layout, content_aspect_ratio
from barks_reader.core.minimal_config_info import MinimalConfigOptions, get_minimal_config_options
from barks_reader.core.platform_info import (
    IS_MACOS,
    PLATFORM,
    Platform,
    log_runtime_versions,
)
from barks_reader.core.reader_consts_and_types import RAW_ACTION_BAR_SIZE_Y
from barks_reader.core.reader_settings import ReaderSettings
from barks_reader.core.reader_utils import get_win_dimensions
from barks_reader.core.screen_metrics import (
    SCREEN_METRICS,
    WINDOW_HEIGHT_MARGIN,
    largest_window_size,
)
from dotenv import load_dotenv
from loguru import logger

# ------------------------------------------------------------------ #

_APP_NAME = "BarksReader"
if PLATFORM == Platform.LINUX:
    # This ensures app icon can be set on the taskbar.
    os.environ["SDL_VIDEO_X11_WMCLASS"] = _APP_NAME

# Pass the focus-regain click through to widgets. Without this, SDL2 swallows
# the first mouse-down after the window regains focus, so buttons need a
# second click to fire.
os.environ["SDL_MOUSE_FOCUS_CLICKTHROUGH"] = "1"

if IS_MACOS:
    # Plain fullscreen, not a Space of its own. Into or out of a Space, macOS animates
    # for about a second behind a snapshot of the window, and a reader closed in that
    # second (it goes fullscreen as it opens) stranded the window on its Space, off
    # screen, with the snapshot left frozen in its place. Plain fullscreen is instant.
    os.environ.setdefault("SDL_VIDEO_MAC_FULLSCREEN_SPACES", "0")

load_dotenv(Path(__file__).parent / ".env.runtime")

# === GLOBAL EXCEPTION HANDLERS ==============================================
_APP_TYPE = "app"


def handle_uncaught_exception(
    exc_type: type[BaseException],
    exc_value: BaseException,
    exc_traceback: TracebackType | None,
) -> None:
    """Handle any uncaught exception in the main thread."""
    if issubclass(exc_type, KeyboardInterrupt):
        # Allow Ctrl+C to stop app cleanly.
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    from barks_reader.ui.error_handling import handle_app_fail_with_traceback

    logger.critical("Uncaught exception in main thread.")
    handle_app_fail_with_traceback(
        _APP_TYPE, _APP_NAME, exc_type, exc_value, exc_traceback, log_path=""
    )


sys.excepthook = handle_uncaught_exception


def handle_thread_exception(args: threading.ExceptHookArgs) -> None:
    """Handle exceptions raised in background threads."""
    from barks_reader.ui.error_handling import handle_app_fail_with_traceback

    logger.critical("Uncaught exception in non-main thread.")
    handle_app_fail_with_traceback(
        _APP_TYPE, _APP_NAME, args.exc_type, args.exc_value, args.exc_traceback, log_path=""
    )


threading.excepthook = handle_thread_exception
# ============================================================================


def start_logging(cfg_info: ConfigInfo, min_options: MinimalConfigOptions) -> None:
    # 'kivy.Config' is defined under an 'if'.
    from kivy import Config, kivy_home_dir
    from kivy import __version__ as kivy_version

    setup_loguru(cfg_info, min_options.log_level)

    Config.set("kivy", "log_level", log_level.lower())  # ty: ignore[missing-union-attribute]
    # Disable Kivy's right-click/ctrl-click multitouch emulation (applies on
    # all platforms) and stop ProbeSysfs from attaching MTD readers to
    # /dev/input/event* on Linux laptops — those raw touch events duplicate
    # SDL2's mouse events and cause phantom clicks, highlights, and
    # drag-selects. The remove_option call is a no-op on Windows and macOS
    # (the %(name)s / ProbeSysfs default only applies on Linux).
    Config.set("input", "mouse", "mouse,disable_multitouch")  # ty: ignore[missing-union-attribute]
    Config.remove_option("input", "%(name)s")  # ty: ignore[missing-union-attribute]
    redirect_kivy_logs()

    logger.info(APP_STARTING)
    logger.info(f"running_compiled_standalone = {cfg_info.is_running_compiled}")
    log_runtime_versions(kivy_version)
    installed_pack = read_installed(ReaderSettings.get_reader_files_dir(cfg_info.app_data_dir))
    pack_text = "not versioned" if installed_pack is None else installed_pack.display()
    logger.info(DATA_PACK_INSTALLED.format(version=pack_text))
    logger.info(f'app dir = "{cfg_info.app_dir}".')
    logger.info(f'app config path = "{cfg_info.app_config_path}".')
    logger.info(f'app_data_dir = "{cfg_info.app_data_dir}".')
    logger.info(f'app log path = "{get_log_path()}".')
    logger.info(f'app log level = "{get_log_level()}".')
    logger.info(f'kivy config dir = "{cfg_info.kivy_config_dir}".')
    logger.info(f'KIVY_HOME = "{os.environ["KIVY_HOME"]}".')
    logger.info(f'kivy_home_dir = "{kivy_home_dir}".')

    if kivy_home_dir != str(cfg_info.kivy_config_dir):
        msg = (
            f'Config problem: Kivy home directory: "{kivy_home_dir}"'
            f' != app config directory: "{cfg_info.kivy_config_dir}".'
        )
        raise RuntimeError(msg)


def redirect_kivy_logs() -> None:
    from kivy import Logger as KivyLogger

    # Redirect Kivy's log messages to our main loguru setup.
    KivyLogger.addHandler(LoguruKivyHandler(logger, KIVY_LOGGING_NAME))


def update_window_size(
    cmd_arg_win_height: int,
    cmd_arg_win_left: int,
    cmd_arg_win_top: int,
    min_options: MinimalConfigOptions,
) -> None:
    logger.debug(
        f"Cmd arg main win dimensions:"
        f" {cmd_arg_win_height}, ({cmd_arg_win_left}, {cmd_arg_win_top})."
    )

    ini_win_height, ini_win_left, ini_win_top = (
        min_options.win_height,
        min_options.win_left,
        min_options.win_top,
    )

    aspect_ratio = get_main_win_aspect_ratio(min_options.main_screen_layout)
    best_win_height, best_win_left, best_win_top = get_main_win_from_screen_metrics(aspect_ratio)

    win_height = cmd_arg_win_height
    win_left = cmd_arg_win_left
    win_top = cmd_arg_win_top

    if win_height == 0:
        win_height = ini_win_height if ini_win_height > 0 else best_win_height
    if win_left == -1:
        win_left = ini_win_left if ini_win_left != -1 else best_win_left
    if win_top == -1:
        if win_height == best_win_height:
            win_top = best_win_top
        else:
            win_top = (
                ini_win_top if ini_win_top != -1 else max(0, ((best_win_height - win_height) // 2))
            )

    logger.debug(f"Main win dimensions: {win_height}, ({win_left}, {win_top}).")

    set_window_size(win_height, win_left, win_top, aspect_ratio)


def get_main_win_aspect_ratio(layout_setting: str) -> float:
    """Return the shape (height over width) the main window's content opens at.

    The main screen's layout on the primary screen, from its setting (core.main_layout):
    a page, or a two-page spread. The window helper decides again for the monitor the
    window is on once it shows.
    """
    primary_screen_info = SCREEN_METRICS.get_primary_screen_info()
    mode = choose_main_layout(
        layout_setting,
        primary_screen_info.width_pixels,
        primary_screen_info.height_pixels,
        RAW_ACTION_BAR_SIZE_Y,
    )
    return content_aspect_ratio(mode)


def get_main_win_from_screen_metrics(aspect_ratio: float) -> tuple[int, int, int]:
    """Return the main window's best height and position on the primary screen.

    Args:
        aspect_ratio: The shape (height over width) of the window's content, from
            `get_main_win_aspect_ratio`.

    Returns:
        The window's height, and its left and top.

    """
    primary_screen_info = SCREEN_METRICS.get_primary_screen_info()

    win_centre = primary_screen_info.monitor_x + round(primary_screen_info.width_pixels / 2)

    # The window's minimum size on a 1080p screen (core.window_minimum): the same rule,
    # so the window opens no smaller than it may be made.
    win_width, win_height = largest_window_size(
        primary_screen_info.width_pixels,
        primary_screen_info.height_pixels,
        RAW_ACTION_BAR_SIZE_Y,
        aspect_ratio,
    )
    win_left = win_centre - round(win_width / 2)
    win_top = primary_screen_info.monitor_y + WINDOW_HEIGHT_MARGIN // 2

    logger.debug(f"Best fit main win dimensions: {win_height}, ({win_left}, {win_top}).")

    return win_height, win_left, win_top


def set_window_size(win_height: int, win_left: int, win_top: int, aspect_ratio: float) -> None:
    """Give Kivy's config the main window's position and size, before Kivy makes the window.

    Args:
        win_height: The window's height; the width follows from the content's shape.
        win_left: The window's left.
        win_top: The window's top.
        aspect_ratio: The shape (height over width) of the window's content, from
            `get_main_win_aspect_ratio`.

    """
    from kivy import Config

    if PLATFORM != Platform.WIN:
        # For some reason, kivy on Windows does not like window_state = 'hidden'.
        # It trashes fonts, and crashes with
        #      File "C:\Users\User\source\repos\barks-compleat-reader\.venv\Lib\site-packages\kivy\input\providers\mouse.py", line 312, in create_hover  # noqa: E501
        #      nx /= win._density  # noqa: ERA001
        #      |     |   -> <NumericProperty name=_density>
        #      |     -> <kivy.core.window.window_sdl2.WindowSDL object at 0x000001E400937380>
        #      -> 0.0
        #
        # ZeroDivisionError: float division by zero

        # Don't show anything until the app decides to.
        Config.set("graphics", "window_state", "hidden")  # ty: ignore[missing-union-attribute]

    # Note: Can't use dp(RAW_ACTION_BAR_SIZE_Y) here because importing 'dp'
    #       initializes the Window with wrong dimensions.
    monitor_width = SCREEN_METRICS.get_primary_screen_info().width_pixels
    win_width, content_h = get_win_dimensions(
        win_height - RAW_ACTION_BAR_SIZE_Y, monitor_width, aspect_ratio
    )
    win_height = content_h + RAW_ACTION_BAR_SIZE_Y
    logger.debug(f"Main win width: {win_width}.")

    Config.set("graphics", "left", win_left)  # ty: ignore[missing-union-attribute]
    Config.set("graphics", "top", win_top)  # ty: ignore[missing-union-attribute]
    Config.set("graphics", "width", win_width)  # ty: ignore[missing-union-attribute]
    Config.set("graphics", "height", win_height)  # ty: ignore[missing-union-attribute]
    # With the OS title bar replaced (Window.set_custom_titlebar), Kivy's SDL hit-test
    # turns any press within `custom_titlebar_border` px of ANY window edge into a
    # window-resize drag while `resizable` is on (which it must be: Mutter clamps
    # non-resizable windows to the focused monitor). Those presses never reach Kivy,
    # so the outer pixels of every scrollbar flush with the right edge were dead.
    # The callback reads this key live on each press; 0 disables the band. Edge-drag
    # resizing is given up deliberately (title-bar drag and programmatic resizes stay).
    Config.set("graphics", "custom_titlebar_border", "0")  # ty: ignore[missing-union-attribute]

    logger.info(
        f"Set window position and size: ({win_left}, {win_top}), ({win_width}, {win_height})."
    )


def call_reader_main(cfg_info: ConfigInfo) -> None:
    from barks_reader.ui.barks_reader_app import reader_main

    reader_main(cfg_info)


def ok_to_run() -> bool:
    if not barks_reader_installer_failed():
        return True

    from barks_reader.installer_support import clear_stale_failed_flag

    # A flag left by an install that did complete (an older installer's): removed.
    if clear_stale_failed_flag(ConfigInfo()):
        return True

    logger.critical("Cannot run the Barks Reader. It looks like the Barks Reader installer failed.")
    logger.info(
        f"This is based on finding the Barks Reader FAILED flag"
        f' file at "{get_barks_reader_installer_failed_flag_file()}".'
    )
    return False


# argv sentinel used to re-exec this executable as the isolated first-run installer.
# A separate process keeps the installer's one-shot Kivy success/error popup from
# clashing with the main app's Kivy Window/App singletons (the previous packager ran
# the installer as a distinct pre-run process; this preserves that isolation).
FIRST_RUN_INSTALLER_ARG = "--run-first-run-installer"


def maybe_run_first_run_installer() -> None:
    """On a standalone build's first run, run the installer in an isolated subprocess.

    Skipped in a development checkout (nothing is bundled to install) and when the app
    config already exists (already installed). Blocks until the installer subprocess
    exits; a failed install exits the app here (and also leaves the FAILED flag that
    ``ok_to_run`` detects, in case the failure signal is ever lost).
    """
    from barks_reader.core.config_info import IS_COMPILED, ConfigInfo

    if not IS_COMPILED:
        return

    if ConfigInfo().is_app_installed():
        return

    import subprocess

    from barks_reader.core.boot_splash import close_boot_splash

    # The installer is this executable again, with a splash and then a window of its
    # own: this process's splash would sit behind them for the whole install.
    close_boot_splash()

    logger.info("First run of standalone build - launching isolated installer process.")
    # Re-exec this very executable (sys.argv[0]) with a fixed sentinel arg - not untrusted input.
    result = subprocess.run([sys.argv[0], FIRST_RUN_INSTALLER_ARG], check=False)  # noqa: S603
    if result.returncode != 0:
        logger.critical(
            f"The first-run installer failed (exit code {result.returncode})."
            f" Not starting the Barks Reader."
        )
        sys.exit(1)


# This gc tweak makes a big difference. (Or did until I changed to lazy loading of main Tree.)
# https://mkennedy.codes/posts/python-gc-settings-change-this-and-make-your-app-go-20pc-faster/
def reset_python_gc() -> None:
    allocations, gen1, gen2 = gc.get_threshold()
    allocations = 20_000  # Start the GC sequence every 50K not 700 allocations.
    gen1 *= 2
    gen2 *= 2
    gc.set_threshold(allocations, gen1, gen2)


def skip_the_exit_collection() -> None:
    """Keep Python's shutdown from collecting the whole heap before the process ends.

    The app has closed and saved by now. Left alone, the interpreter's last collection
    walks everything the app still holds (the comics database, every widget) only for
    the operating system to take the memory back a moment later: about a second and a
    half in which the closed app's process lingers, and most of what a GUI test's stop
    waited for. Frozen objects are left out of that collection. Exit handlers still
    run: a coverage run saves its data as before.
    """
    gc.freeze()


app = typer.Typer()


@app.command(help="Compleat Barks Reader")
def main(
    win_height: int = 0,
    win_left: int = -1,
    win_top: int = -1,
) -> None:
    config_info = ConfigInfo()

    minimal_options = get_minimal_config_options(config_info)

    assert minimal_options.error_background_path
    config_info.error_background_path = minimal_options.error_background_path

    start_logging(config_info, minimal_options)

    # Before anything picks an image: opt-in, and a no-op unless the env var is set.
    seed_random_from_env()

    update_window_size(win_height, win_left, win_top, minimal_options)

    logger.info(f"Time before Kivy app starts: {_timing.get_elapsed_time_with_unit()}.")

    call_reader_main(config_info)

    skip_the_exit_collection()


if __name__ == "__main__":
    # When re-exec'd as the isolated installer (see maybe_run_first_run_installer),
    # run only the installer and exit before the Typer app / main window start.
    if sys.argv[1:2] == [FIRST_RUN_INSTALLER_ARG]:
        from barks_reader.first_run_installer import main as installer_main

        installer_main()
        sys.exit(0)

    # Spawned by the reader to install newer data packs once it has closed (the user
    # accepted the offer): the same isolation, and the reader is started again after.
    if sys.argv[1:2] == [INSTALL_DATA_PACK_ARG]:
        from barks_reader.data_pack_installer import main as data_pack_installer_main

        sys.exit(data_pack_installer_main())

    maybe_run_first_run_installer()

    if not ok_to_run():
        sys.exit(1)

    reset_python_gc()

    app()

"""The scratch profile a GUI test boots from, and the artifacts a failure leaves.

A test never runs against the user's real profile. Once per session the live
config directory is copied to a template with a few settings pinned (no
fullscreen on start, quit asks first, no alternate Escape, window sized from the
screen); every test gets a fresh copy of that template, its own canned
``barks-reader.json`` and reading history, and the app is booted with the
config-dir env var pointing at it. Whatever the app writes on exit lands there
and is thrown away with the test's tmp dir.
"""

# cspell:ignore lctrl rctrl capslock numlock
from __future__ import annotations

import configparser
import contextlib
import hashlib
import os
import re
import shutil
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

import gui_driver as gd
from barks_fantagraphics.comics_consts import PageType
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import (
    SINGLE_PAGE,
    TWO_PAGE_SPREAD,
    MainLayoutMode,
    spread_fits,
)
from barks_reader.core.reader_settings import READER_FILES_DIR, WIKI_BUNDLE_SUBDIR
from barks_reader.core.reader_utils import expand_path_vars
from barks_reader.core.wiki_integration import wiki_session_path

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parents[5]
FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"
# Under build/, which is gitignored and where record_demo keeps its beat clips.
ARTIFACTS_ROOT = REPO_ROOT / "build" / "gui-tests"

# Pins the app's random draws, so backgrounds and the title-view fade are the
# same every run. Any fixed number does.
SEED = 1

# Test-speed pacing. The probe's default key gap (0.4s) and settle window (1s)
# are camera pacing inherited from the demo recorder; the driver adds its own
# functional pauses on top, so these can come down. Set by a pacing study on
# 2026-09-16: 0.15s/500ms stayed green across consecutive full runs, headless
# (four workers) and visible; 0.05s/300ms flaked once (a word-search bubble's
# Return raced the title view) and was no faster, the wall time being bound by
# boot and teardown. Raise these if a test starts dropping keys.
# BARKS_GUI_KEY_GAP and BARKS_GUI_SETTLE_MS override them for a pacing run.
KEY_GAP_SECS = float(os.environ.get("BARKS_GUI_KEY_GAP", "0.15"))
SETTLE_QUIET_MS = int(os.environ.get("BARKS_GUI_SETTLE_MS", "500"))
PROBE_KEY_GAP_ENV_VAR = "BARKS_PROBE_KEY_GAP"
# Set by the runner so every parallel worker writes into one artifacts directory.
RUN_STAMP_ENV_VAR = "BARKS_GUI_RUN_STAMP"
# "1" (the runners' --keep-logs) saves a passing test's artifacts too, as a failure's.
KEEP_LOGS_ENV_VAR = "BARKS_GUI_KEEP_LOGS"

INI_SECTION = "Barks Reader"
# What the scratch profile pins, whatever the live ini says. Everything else -
# the data directories above all - is copied from the live ini verbatim.
INI_OVERRIDES: dict[str, str] = {
    "confirm_quit": "1",  # so a quit test can cancel; the fence must never quit
    "goto_fullscreen_on_app_start": "0",
    "goto_fullscreen_on_comic_read": "0",
    "alt_escape_key": "0",  # 0 = unset; the default 114 is "r", which tests may type
    "goto_saved_node_on_start": "1",  # boot_app_at works by saving the node
    "is_first_use_of_reader": "0",
    "record_reading_history": "1",  # hermetic, so a test can assert the append
    "main_window_height": "0",  # 0 = size from the (nested) screen
    "main_window_left": "-1",
    "main_window_top": "-1",
    "log_level": "DEBUG",  # the log is the oracle
}
# What the scratch profile starts from unless the run says otherwise: a setting
# the suite reads rather than depends on (a test that toggles double-page mode
# asks the ini which way it is toggling: `booted_two_up`). The matrix runner
# flips these.
INI_DEFAULTS: dict[str, str] = {
    # Matching the screen would give the suite the two-page spread on a landscape screen
    # (a desktop's monitor, the 1080p stage's nested one); the single page is the layout
    # the suite was written on. One test boots matching the screen.
    "main_screen_layout": "Single page",
}
# Settings for the whole run, on top of the live ini: "key=value;key=value", set
# by run_gui_tests.sh --ini/--prebuilt/--png-images. A key the harness pins
# above is refused, since the suite depends on those values.
INI_ENV_VAR = "BARKS_GUI_INI"
COPIED_FILES = ("barks-reader.ini", "log-config.yaml", "never-crop.txt")
COPIED_KIVY_DIR = "kivy"  # Kivy home: config.ini, icon/, mods/; logs/ is skipped

# Tells gui-probe.sh not to back up and restore the profile around a run: the
# scratch profile is disposable, and a test reads what the app wrote on exit.
PROBE_NO_RESTORE_ENV_VAR = "BARKS_PROBE_NO_RESTORE"


def ini_overrides_from_env(value: str) -> dict[str, str]:
    """Parse the run-wide settings in `value` ("key=value;key=value", blanks ignored).

    Args:
        value: The BARKS_GUI_INI environment variable's text.

    Returns:
        The settings, in order.

    Raises:
        ValueError: If an entry is not key=value, or names a setting the harness pins.

    """
    overrides: dict[str, str] = {}
    for entry in value.split(";"):
        entry = entry.strip()  # noqa: PLW2901
        if not entry:
            continue
        key, sep, val = entry.partition("=")
        key, val = key.strip(), val.strip()
        if not sep or not key:
            msg = f"{INI_ENV_VAR}: expected key=value, got {entry!r}"
            raise ValueError(msg)
        if key in INI_OVERRIDES:
            msg = f"{INI_ENV_VAR}: {key!r} is pinned by the GUI harness and cannot be overridden"
            raise ValueError(msg)
        overrides[key] = val
    return overrides


def build_template(live_dir: Path, template: Path) -> Path:
    """Copy the live config directory into `template` with the harness settings applied.

    INI_DEFAULTS first, INI_OVERRIDES over them, and then the settings in the
    BARKS_GUI_INI environment variable, for a whole run on another comic or
    panel source than the live profile's, or on another of the defaults.

    Args:
        live_dir: The user's config directory.
        template: An empty directory to fill.

    Returns:
        `template`.

    Raises:
        FileNotFoundError: If the live ini is missing.

    """
    # Plain copies, not copy2: a file keeping its source's old times looks days
    # unused, and macOS's daily temp cleaner deletes it mid-run (mac-vm, 2026-10-26).
    for name in COPIED_FILES:
        source = live_dir / name
        if source.is_file():
            shutil.copy(source, template / name)
    kivy_dir = live_dir / COPIED_KIVY_DIR
    if kivy_dir.is_dir():
        shutil.copytree(
            kivy_dir,
            template / COPIED_KIVY_DIR,
            ignore=shutil.ignore_patterns("logs"),
            copy_function=shutil.copy,
        )

    ini = template / "barks-reader.ini"
    if not ini.is_file():
        msg = f"no barks-reader.ini in {live_dir}"
        raise FileNotFoundError(msg)
    apply_ini_overrides(ini, {**INI_DEFAULTS, **INI_OVERRIDES})
    run_overrides = ini_overrides_from_env(os.environ.get(INI_ENV_VAR, ""))
    if run_overrides:
        apply_ini_overrides(ini, run_overrides)
    return template


def make_scratch(template: Path, scratch: Path) -> Path:
    """Copy `template` to `scratch`, with the canned saved node and history, all fresh.

    Every file gets new times (plain copies), for the reason build_template does.

    Args:
        template: The run's template, from build_template.
        scratch: A directory not yet there, for one test's profile.

    Returns:
        `scratch`.

    """
    shutil.copytree(template, scratch, copy_function=shutil.copy)
    for name in ("barks-reader.json", "barks-reader-history.json"):
        shutil.copy(FIXTURES_DIR / name, scratch / name)
    return scratch


def apply_ini_overrides(ini: Path, overrides: Mapping[str, str]) -> None:
    """Set keys in the ini's Barks Reader section, keeping every other key and its case."""
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # ty: ignore[invalid-assignment]  (keep key case, as the app does)
    parser.read(ini)
    if not parser.has_section(INI_SECTION):
        parser.add_section(INI_SECTION)
    for key, value in overrides.items():
        parser.set(INI_SECTION, key, value)
    with ini.open("w", encoding="utf-8") as out:
        parser.write(out)


# The layout the app logs for each explicit value of the "Layout" setting.
LAYOUT_MODE_FOR_SETTING: dict[str, str] = {
    SINGLE_PAGE: MainLayoutMode.SINGLE.value,
    TWO_PAGE_SPREAD: MainLayoutMode.SPREAD.value,
}

# The layout line the app logs at boot, its mode and screen captured.
_MAIN_LAYOUT_RE = re.compile(
    pattern(
        markers.MAIN_LAYOUT_MODE,
        mode=re.compile(r"(?P<mode>\w+)"),
        screen=re.compile(r"(?P<width>\d+)x(?P<height>\d+)"),
    )
)


def layout_matching_the_screen(width: int, height: int) -> str | None:
    """Return the layout "Match the screen" must give on a `width` by `height` screen.

    The app's rule (core.main_layout) takes the action bar's height off the screen's,
    which a test does not know, so this answers only where that cannot matter: the
    spread when two pages fit with no bar at all, the single page on a portrait or
    square screen, where two pages never fit.

    Args:
        width: The screen's width, as the app logged it.
        height: The screen's height, as the app logged it.

    Returns:
        The `MainLayoutMode` value the app must log, or None on a shape in between
        (5:4), where the bar's height decides.

    """
    if spread_fits(width, height, chrome_height=0):
        return MainLayoutMode.SPREAD.value
    if width <= height:
        return MainLayoutMode.SINGLE.value
    return None


def layout_problem(setting: str, log_text: str) -> str | None:
    """Return why a boot did not come up on the layout its ini names, or None if it did.

    The app logs the layout it decided (MAIN_LAYOUT_MODE) and the screen it decided
    on; the last line is the one in force. An explicit setting names its layout;
    "Match the screen" (and any other value, as the app reads it) must give what the
    logged screen's shape does, where `layout_matching_the_screen` can say.

    Args:
        setting: The ini's ``main_screen_layout``.
        log_text: The app log.

    Returns:
        A sentence for the failed assertion, or None.

    """
    found = list(_MAIN_LAYOUT_RE.finditer(log_text))
    if not found:
        return f"the app logged no main screen layout (the ini says {setting!r})"
    last = found[-1]
    width, height = int(last["width"]), int(last["height"])
    expected = LAYOUT_MODE_FOR_SETTING.get(setting) or layout_matching_the_screen(width, height)
    if expected is None or last["mode"] == expected:
        return None
    return (
        f"the app booted on the {last['mode']} layout on a {width}x{height} screen,"
        f" the ini says {setting!r}"
    )


def booted_two_up(scratch: Path) -> bool:
    """Whether the profile opens comics two pages at a time: it boots on the spread.

    The comic reader opens two-up when the layout is the two-page spread (the matrix's
    spread variant forces it); the harness pins the single page otherwise, and the one
    test that boots matching the screen opens no comic.
    """
    ini = scratch / "barks-reader.ini"
    if not ini.is_file():
        return False
    try:
        return read_ini_value(ini, "main_screen_layout") == TWO_PAGE_SPREAD
    except configparser.Error:
        return False


def read_ini_value(ini: Path, key: str) -> str:
    """Return one Barks Reader setting from an ini, as the raw string."""
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # ty: ignore[invalid-assignment]
    parser.read(ini)
    return parser.get(INI_SECTION, key)


def expand_path(value: str) -> Path:
    """Return a path setting as the app reads it: its variables and ``~`` expanded.

    ``${HOME}`` becomes the user's home even where the environment has no HOME, as in
    the app (``expand_path_vars``): Windows sets none outside ssh and Git Bash, and
    ``os.path.expandvars`` left it as it was, so a nightly run on the desktop found no
    ``${HOME}/Books/...`` folder and skipped the prebuilt-comics test (greg-dell,
    2026-10-12).

    Args:
        value: A path as an ini or ``.env.runtime`` holds it.

    Returns:
        The path the app would open.

    """
    return Path(expand_path_vars(value)).expanduser()


def app_data_dir() -> Path | None:
    """Return the app data directory a dev run uses: the env var, else ``.env.runtime``.

    Where Reader Files (documents, indexes, the panels zip) live; what the app's
    own config resolves from the same two places.
    """
    value = os.environ.get("BARKS_READER_DATA_DIR")
    if not value:
        env_file = REPO_ROOT / ".env.runtime"
        if env_file.is_file():
            found = re.search(
                r'^BARKS_READER_DATA_DIR="?([^"\n]+)"?',
                env_file.read_text(encoding="utf-8"),
                re.MULTILINE,
            )
            value = found[1] if found else None
    return expand_path(value) if value else None


def block_legacy_wiki_session(profile: Path) -> list[Path]:
    """Keep a machine's old wiki resume point out of a scratch profile; return what was written.

    The wiki's session file moved from the app data dir into the profile, and the
    app copies one left in the old place into any profile that has none for its
    bundle (``migrate_wiki_session``). A scratch profile never has one, so every
    boot on a machine with such a leftover opened the wiki on the user's last
    page, not its home page, and a test walking the tree from the top walked
    from there. An empty session here is one already present to the app and no
    session to the viewer (``load_session_state``): the home page, as on a
    machine with no leftover, where this writes nothing.

    Args:
        profile: The scratch profile the app is about to boot from.

    """
    data_dir = app_data_dir()
    if data_dir is None:
        return []
    bundles = [data_dir / READER_FILES_DIR / WIKI_BUNDLE_SUBDIR]
    with contextlib.suppress(configparser.Error):
        live = read_ini_value(profile / "barks-reader.ini", "wiki_bundle_dir").strip()
        if live:
            bundles.append(expand_path(live))
    written: list[Path] = []
    for bundle in bundles:
        target = wiki_session_path(profile, bundle)
        if wiki_session_path(data_dir, bundle).is_file() and not target.exists():
            target.write_text("{}\n", encoding="utf-8")
            written.append(target)
    return written


# The app's own log, under its config dir (config_info.setup_loguru).
APP_LOG_IN_CONFIG = Path("kivy") / "logs" / "barks-reader.log"
_LOG_LINE_TIME = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\.\d+ ")


def live_runs_since(app_log: Path, since: datetime) -> list[str]:
    """Return the start time of each run the app logged in `app_log` at or after `since`.

    The GUI tests never boot from the live profile, so a run in its log during a
    session was the reader started by hand: the likely reason the live-profile
    guard found the profile changed.

    Args:
        app_log: The live profile's app log; a missing one holds no runs.
        since: When the session started (local time, as the log writes it).

    Returns:
        Each run's start, ``2026-09-27 16:55:11``, oldest first.

    """
    try:
        text = app_log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    starts = []
    for line in text.splitlines():
        if markers.APP_STARTING not in line:
            continue
        found = _LOG_LINE_TIME.match(line)
        if found and datetime.fromisoformat(found[1]) >= since.replace(microsecond=0):
            starts.append(found[1])
    return starts


def live_profile_changed_message(changed: list[str], live_dir: Path, since: datetime) -> str:
    """Say which live-profile files changed, and name any run of the reader that did it."""
    message = f"the GUI tests changed the live profile: {changed} in {live_dir}"
    runs = live_runs_since(live_dir / APP_LOG_IN_CONFIG, since)
    if runs:
        message += (
            f"\n  - but the reader was started with the live profile, outside the tests,"
            f" at {', '.join(runs)}: most likely the reader, not the tests, wrote it"
        )
    return message


def artifacts_dir() -> Path:
    """Return this run's artifacts directory, created on first use."""
    if _RUN.dir is None:
        stamp = os.environ.get(RUN_STAMP_ENV_VAR) or datetime.now().strftime("%Y%m%d-%H%M%S")  # noqa: DTZ005
        _RUN.dir = ARTIFACTS_ROOT / stamp
        _RUN.dir.mkdir(parents=True, exist_ok=True)
    return _RUN.dir


def display_for_worker(worker_id: str, base_display: str) -> str:
    """Return the X display a pytest worker owns: ``:N`` for the main process, ``:N+k`` for ``gwk``.

    Each parallel worker drives its own X server, and the probe keeps one run
    directory per display, so workers never share a log or an app.
    """
    base = int(base_display.lstrip(":") or "2")
    if worker_id.startswith("gw") and worker_id[2:].isdigit():
        return f":{base + int(worker_id[2:])}"
    return f":{base}"


# The longest stem an artifact's file name keeps. Windows refuses a path over 260
# characters (MAX_PATH), and a checkout's artifacts folder there is about 85 characters
# deep: one test's long parameters made a 267-character path, and its failure files were
# not saved (FileNotFoundError, 2026-11-27).
ARTIFACT_STEM_MAX = 100
_ARTIFACT_HASH_LENGTH = 8


def artifact_name(nodeid: str, suffix: str) -> str:
    """Turn a pytest node id into a file name safe for the artifacts directory.

    A stem longer than `ARTIFACT_STEM_MAX` is cut, and ends in a short hash of the
    whole node id, so that two tests whose names start alike still get files of their own.

    Args:
        nodeid: The test's pytest node id.
        suffix: What follows the stem: an extension, or a dash, a kind and an extension.

    Returns:
        The file name, with no directory.

    """
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", nodeid.split("::", 1)[-1])
    if len(stem) > ARTIFACT_STEM_MAX:
        digest = hashlib.sha256(nodeid.encode()).hexdigest()[:_ARTIFACT_HASH_LENGTH]
        stem = f"{stem[: ARTIFACT_STEM_MAX - _ARTIFACT_HASH_LENGTH - 1]}_{digest}"
    return f"{stem}{suffix}"


# The sizes the app itself saw, from every resize event it logs.
_RESIZE_RE = re.compile(
    pattern(markers.WINDOW_RESIZED, width=re.compile(r"(\d+)"), height=re.compile(r"(\d+)"))
)
# The size the window settled at after each change (boot, fullscreen, windowed).
_GEOMETRY_RE = re.compile(
    pattern(markers.WINDOW_GEOMETRY, width=re.compile(r"(\d+)"), height=re.compile(r"(\d+)"))
)


_KEY_PRESSED_RE = re.compile(
    pattern(markers.KEY_PRESSED, key=re.compile(r"\d+"), name=re.compile(r"([^)]*)"))
)
# Keys xte's `str` presses on the way to a character (Shift for a capital), which
# the app logs and the probe's input log does not list one by one.
MODIFIER_KEY_NAMES = frozenset(
    {
        "shift",
        "rshift",
        "alt",
        "alt-gr",
        "lctrl",
        "rctrl",
        "super",
        "compose",
        "capslock",
        "numlock",
        "pipe",
    }
)
_INPUT_LINE_RE = re.compile(r"^\S+ (key|type|click|tap) ?(.*)$")


def stray_key_presses(app_log: str, input_log: str) -> int:
    """Return how many key presses the app logged beyond what the probe injected.

    The app logs every key press it receives; the probe logs every key and every
    typed string it sends. A surplus is input from somewhere else - the host
    keyboard, while a visible test window has focus - which no test can survive
    and no test can be blamed for.

    Args:
        app_log: The app log's text.
        input_log: The probe's input log text.

    Returns:
        The surplus, never negative.

    """
    received = sum(
        1 for found in _KEY_PRESSED_RE.finditer(app_log) if found[1] not in MODIFIER_KEY_NAMES
    )
    injected = 0
    for line in input_log.splitlines():
        found = _INPUT_LINE_RE.match(line)
        if not found:
            continue
        if found[1] == "key":
            injected += 1
        elif found[1] == "type":
            injected += len(found[2])
    return max(0, received - injected)


_LEVEL_RE = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ \| (ERROR|CRITICAL)\b")
# Text no line of a clean run carries, whatever its level.
_TRACEBACK_TEXT = "Traceback (most recent call last)"
_PROBLEM_TEXTS = (
    _TRACEBACK_TEXT,
    "Unable to load image",
    "Error loading texture",
    "Error reading file",
)
_SCREEN_ENTERED_RE = re.compile(pattern(markers.SCREEN_ENTERED, name=re.compile(r"([^']+)")))
_SCREEN_LEFT_RE = re.compile(pattern(markers.SCREEN_LEFT, name=re.compile(r"([^']+)")))


# How many of a log's problems a failure message lists before "... and N more".
PROBLEMS_SHOWN = 12


def log_problems(
    app_log: str, expected_errors: Sequence[str] = (), expected_tracebacks: int = 0
) -> list[str]:
    """Return what a passing test must not leave in the app log.

    Error-level lines and tracebacks; Kivy's image-load failures, which it logs
    below error level; and screens whose entered and left lines do not pair up
    (each screen may be the one still showing, so a surplus of one is allowed,
    once).

    Args:
        app_log: The app log's text.
        expected_errors: Regexes of error lines a test provoked on purpose
            (`AppBoot.expect_error`); only error-level lines are excused.
        expected_tracebacks: How many tracebacks a test provoked on purpose
            (`AppBoot.expect_tracebacks`); one more is still a problem.

    Returns:
        One short line per problem, in log order.

    """
    excused = [re.compile(expected) for expected in expected_errors]
    problems: list[str] = []
    tracebacks_left = expected_tracebacks
    for line in app_log.splitlines():
        if tracebacks_left > 0 and _TRACEBACK_TEXT in line:
            tracebacks_left -= 1
        elif (_LEVEL_RE.match(line) and not any(e.search(line) for e in excused)) or any(
            text in line for text in _PROBLEM_TEXTS
        ):
            problems.append(line.strip()[:200])
    entered = [found[1] for found in _SCREEN_ENTERED_RE.finditer(app_log)]
    left = [found[1] for found in _SCREEN_LEFT_RE.finditer(app_log)]
    showing = 0
    # Every screen seen either way: one that left without entering is a problem too.
    for screen in sorted(set(entered) | set(left)):
        surplus = entered.count(screen) - left.count(screen)
        if surplus < 0 or surplus > 1:
            times, lefts = entered.count(screen), left.count(screen)
            problems.append(f"screen '{screen}' entered {times} times, left {lefts}")
        showing += max(surplus, 0)
    if showing > 1:
        problems.append(f"{showing} screens entered and never left - only one can be showing")
    return problems


# The app's flag on a folder setting this machine lacks (reader_settings._is_valid_dir).
_MISSING_SETTING_DIR_RE = re.compile(r"Reader Settings: Required directory not found: ")
_CONFIG_CHANGE_RE = re.compile(pattern(markers.CONFIG_CHANGE))


def missing_dirs_from_setting_changes(app_log: str) -> list[str]:
    """Return the missing-folder error lines a setting just changed in the app brought on.

    The random walk presses Return wherever it lands, the Settings panel too: on
    mac-vm on 2026-10-13 it turned on the live wiki, whose folder (set for another
    machine) was not there, and the app flagged it at error level, as it should for a
    user who does that. Only a line that comes straight after the app's own "Config
    change" line counts; the same error anywhere else, such as at boot, is still one.

    Args:
        app_log: The app log's text.

    Returns:
        Each such line, stripped, in log order.

    """
    return [
        line.strip()
        for previous, line in pairwise(app_log.splitlines())
        if _LEVEL_RE.match(line)
        and _MISSING_SETTING_DIR_RE.search(line)
        and _CONFIG_CHANGE_RE.search(previous)
    ]


# The walk's own change of the Fantagraphics folder, and the app's error for a story it
# then cannot open (fantagraphics_volumes.MissingVolumeError).
_FANTA_DIR_CHANGE_RE = re.compile(r"Config change: section = '[^']*', key = 'fanta_dir', ")
_MISSING_VOLUME_RE = re.compile(
    r'Cannot show the title ".*"\. The Fantagraphics volume \d+ is missing\.'
)


def missing_volumes_from_fanta_dir_changes(app_log: str) -> list[str]:
    """Return the missing-volume error lines that follow a change of the Fantagraphics folder.

    The random walk presses Return in the Settings panel's folder chooser too: on
    greg-dell, win-vm and mac-vm on 2026-11-11 it set the Fantagraphics folder to one
    with no volumes in it, and every story opened after that was reported missing its
    volume, as it should be for a user who does that. Only a line after the app's own
    "Config change" line for `fanta_dir` counts; the same error before it, or with the
    folder never changed, is a machine short of a volume.

    Args:
        app_log: The app log's text.

    Returns:
        Each such line, stripped, in log order.

    """
    lines: list[str] = []
    folder_changed = False
    for line in app_log.splitlines():
        if _FANTA_DIR_CHANGE_RE.search(line):
            folder_changed = True
        elif folder_changed and _LEVEL_RE.match(line) and _MISSING_VOLUME_RE.search(line):
            lines.append(line.strip())
    return lines


def resize_events(log_text: str) -> list[tuple[int, int]]:
    """Return every window size the app logged a resize event for, in order."""
    return [(int(w), int(h)) for w, h in _RESIZE_RE.findall(log_text)]


def settled_sizes(log_text: str) -> list[tuple[int, int]]:
    """Return the size the window settled at after each change the app logged, in order.

    Only the size: the position is logged too, but a restore may place the window
    a pixel or two off on some platforms, and without a window manager the nested
    display does not place it at all.
    """
    return [(int(w), int(h)) for w, h in _GEOMETRY_RE.findall(log_text)]


# Where the reader drew its page each time that changed, with the line's time.
_PLACED_RE = re.compile(
    r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) .*"
    + pattern(
        markers.PAGE_PLACED,
        **{
            name: re.compile(r"(-?\d+)")
            for name in ("width", "height", "x", "y", "win_width", "win_height")
        },
    ),
    re.MULTILINE,
)
# A placement the next one replaced within this is a frame on the way, mid-way
# through a resize or a fullscreen change; one that stood longer was on screen.
PLACEMENT_SETTLE_SECS = 1.0
# How far a page's centre may sit from the window's: rounding, an odd pixel.
PLACEMENT_TOLERANCE_PX = 2
# The most off-centre placements a failure lists before counting the rest.
_PLACEMENTS_SHOWN = 5


@dataclass(frozen=True)
class PagePlaced:
    """A page placement the app logged (``PAGE_PLACED``), with when."""

    at: datetime
    x: int
    y: int
    width: int
    height: int
    win_width: int
    win_height: int

    @property
    def off_centre(self) -> float:
        """How far right of the window's centre the page's centre is, in pixels."""
        return self.x + self.width / 2 - self.win_width / 2


def page_placements(log_text: str) -> list[PagePlaced]:
    """Return every page placement the app logged, in order."""
    placements = []
    for stamp, width, height, x, y, win_width, win_height in _PLACED_RE.findall(log_text):
        placements.append(
            PagePlaced(
                at=datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S.%f"),  # noqa: DTZ007 - local, as logged
                x=int(x),
                y=int(y),
                width=int(width),
                height=int(height),
                win_width=int(win_width),
                win_height=int(win_height),
            )
        )
    return placements


# The reader's screen coming to rest on show, and leaving it (ReaderScreen.on_enter,
# on_leave: logged as the transition completes, not as it starts).
_READER_SCREEN = "comic_book_reader"
_STAMP = r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) .*"
_READER_ENTERED_RE = re.compile(
    _STAMP + pattern(markers.SCREEN_ENTERED, name=_READER_SCREEN), re.MULTILINE
)
_READER_LEFT_RE = re.compile(
    _STAMP + pattern(markers.SCREEN_LEFT, name=_READER_SCREEN), re.MULTILINE
)


def _stamp(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S.%f")  # noqa: DTZ007 - local, as logged


def reader_on_screen(log_text: str) -> list[tuple[datetime, datetime | None]]:
    """Return when the reader's screen was on show: (entered, left), left None if it still is.

    Only then is a page placement what the screen shows: one logged as the screen
    slides in or out is measured mid-transition, with the screen itself moving.
    """
    events = sorted(
        [(_stamp(t), True) for t in _READER_ENTERED_RE.findall(log_text)]
        + [(_stamp(t), False) for t in _READER_LEFT_RE.findall(log_text)]
    )
    spans: list[tuple[datetime, datetime | None]] = []
    for at, entered in events:
        if entered:
            spans.append((at, None))
        elif spans and spans[-1][1] is None:
            spans[-1] = (spans[-1][0], at)
    return spans


_PAGE_IMAGE_SHOWN_RE = re.compile(
    pattern(
        markers.PAGE_IMAGE_SHOWN,
        page_type=re.compile(r"(?P<page_type>\w+)"),
        image=re.compile(r"(?P<image>.*)"),
    )
)


def reader_shows_a_blank_page(log_text: str) -> bool:
    """Return whether the log ends with the comic reader on screen, showing a blank page.

    A blank page - the reader's empty page for a volume's title or blank page, or a
    prebuilt comic's blank page - is one plain colour, as a render that failed is. The
    last page shown counts: a reader opened again shows its page before it comes on.
    """
    spans = reader_on_screen(log_text)
    if not spans or spans[-1][1] is not None:
        return False
    shown = list(_PAGE_IMAGE_SHOWN_RE.finditer(log_text))
    if not shown:
        return False
    last = shown[-1]
    return (
        last["page_type"] == PageType.BLANK_PAGE.name or markers.EMPTY_PAGE_IMAGE in last["image"]
    )


def _held_secs(start: datetime, end: datetime, holds: list[tuple[datetime, datetime]]) -> float:
    """Return how much of `start` to `end` the holds cover, in seconds."""
    return sum(
        max(0.0, (min(end, hold_end) - max(start, hold_start)).total_seconds())
        for hold_start, hold_end in holds
    )


def settled_placements(
    placements: list[PagePlaced],
    on_screen: list[tuple[datetime, datetime | None]],
    settle_secs: float = PLACEMENT_SETTLE_SECS,
    holds: list[tuple[datetime, datetime]] | None = None,
) -> list[PagePlaced]:
    """Return the placements that stood on screen for `settle_secs`.

    Only one logged while the reader's screen was on show counts, and it stood
    until the next placement or until the screen left, whichever came first; to the
    end of the log if neither did. Time a census held the app (`holds`) does not
    count: the test, not the app, kept the frame up then.
    """
    settled = []
    for index, placed in enumerate(placements):
        span = next(
            (s for s in on_screen if s[0] <= placed.at and (s[1] is None or placed.at < s[1])),
            None,
        )
        if span is None:
            continue
        ends = [later.at for later in placements[index + 1 : index + 2]]
        if span[1] is not None:
            ends.append(span[1])
        if not ends:
            settled.append(placed)
            continue
        stood = (min(ends) - placed.at).total_seconds()
        if stood - _held_secs(placed.at, min(ends), holds or []) >= settle_secs:
            settled.append(placed)
    return settled


def off_centre_pages(log_text: str, tolerance_px: float = PLACEMENT_TOLERANCE_PX) -> list[str]:
    """Say where each settled page sat off the horizontal centre of its window.

    Time a memory census held the app is left out of how long a page stood: the app
    draws nothing while one runs, and on the macOS guest on 2026-10-05 a 952ms census
    stood a closing reader's fullscreen-sized frame for just over the settle time.
    """
    # Imported here, as in assert_timings_within_budget: timings keeps the budgets
    # out of the harness proper.
    from barks_gui.timings import census_spans  # noqa: PLC0415

    return [
        f"at {placed.at:%H:%M:%S.%f}"[:-3]
        + f" the {placed.width}x{placed.height} page at x={placed.x} sat"
        f" {placed.off_centre:+.0f}px from the centre of the"
        f" {placed.win_width}x{placed.win_height} window"
        for placed in settled_placements(
            page_placements(log_text), reader_on_screen(log_text), holds=census_spans(log_text)
        )
        if abs(placed.off_centre) > tolerance_px
    ]


@dataclass
class _Run:
    dir: Path | None = None


_RUN = _Run()


@dataclass
class AppBoot:
    """Boots the app once for a test, from this test's own scratch profile.

    Call it with a node to boot onto; it returns the Driver. `scratch` is the
    profile directory, for a test that asserts what the app persisted after
    the teardown stopped it.

    Attributes:
        scratch: This test's config directory.
        nodeid: The pytest node id, for artifact names.
        driver: The Driver once booted.

    """

    scratch: Path
    nodeid: str
    driver: gd.Driver | None = None
    boot_geometry: tuple[int, int, int, int] | None = None
    # A test that may legitimately end at another size (the random walk can end
    # fullscreen) sets this False; every other teardown check still applies.
    expect_boot_size: bool = True
    # Error lines this test provokes on purpose (`expect_error`).
    expected_errors: list[str] = field(default_factory=list)
    expected_tracebacks: int = 0
    _shots: list[Path] = field(default_factory=list)
    # Set before the probe is asked to start, not after the Driver exists: a
    # boot that fails part-way (the app never logs its ready line, say) has
    # still left an X server and pid files behind that `stop` must clear, or
    # every later test on this worker dies with "already running".
    _started: bool = False

    def expect_error(self, regex: str) -> None:
        """Excuse error-level app log lines matching `regex` from the clean-log check.

        For a test that provokes an error on purpose (a volume left out of its
        library, say); every other error line still fails it.
        """
        self.expected_errors.append(regex)

    def expect_tracebacks(self, count: int) -> None:
        """Excuse exactly `count` tracebacks from the clean-log check.

        For a test that provokes an error the app logs with its traceback (a corrupt
        comic, say). A count, not a pattern: one traceback more still fails the test.
        """
        self.expected_tracebacks = count

    @property
    def booted(self) -> bool:
        """Whether a boot has been attempted for this test."""
        return self._started

    def __call__(
        self,
        node: Sequence[str],
        *,
        cues: Mapping[str, dict[str, int | str] | None] | None = None,
        ini: Mapping[str, str] | None = None,
        history: bool = True,
    ) -> gd.Driver:
        """Boot the app onto `node` and return its Driver.

        Args:
            node: The tree node to boot onto, leaf-to-root.
            cues: Last-read-page cues to pin, keyed by display title; None
                removes a cue. Pin one for any story the test opens by name.
            ini: Barks Reader settings to override for this test only.
            history: False starts with an empty reading history instead of the
                canned one.

        Raises:
            AssertionError: On a second boot in one test - navigate from where
                you are instead.

        """
        assert not self.booted, "one boot per test - navigate from where you are instead"
        if ini:
            apply_ini_overrides(self.scratch / "barks-reader.ini", ini)
        block_legacy_wiki_session(self.scratch)
        if not history:
            (self.scratch / "barks-reader-history.json").write_text(
                '{"version": 1, "events": []}\n', encoding="utf-8"
            )
        os.environ[PROBE_NO_RESTORE_ENV_VAR] = "1"
        os.environ[PROBE_KEY_GAP_ENV_VAR] = str(KEY_GAP_SECS)
        self._started = True
        gd.boot_app_at(node, config_dir=self.scratch, seed=SEED, cues=cues)
        # Not paced: every move waits on the app's log, none on the camera clock.
        self.driver = gd.Driver(settle_quiet_ms=SETTLE_QUIET_MS, paced=False)
        # The size every test must hand back: a window that shrank after a reader
        # close or a fullscreen round trip is a defect even when every assertion
        # the test made passed (assert_window_size_kept, from the fixture teardown).
        self.boot_geometry = self.driver.window_geometry()
        self._check_layout_as_set()
        return self.driver

    def _check_layout_as_set(self) -> None:
        """Fail a boot that did not come up on the layout the ini names.

        The harness pins a single page, the matrix's spread variant forces the spread,
        and a test matching the screen gets the screen's shape (`layout_problem`), so
        a run meant for the spread is known to have been one.
        """
        assert self.driver is not None
        setting = read_ini_value(self.scratch / "barks-reader.ini", "main_screen_layout")
        log_text = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        problem = layout_problem(setting, log_text)
        assert problem is None, problem

    def assert_window_size_kept(self) -> None:
        """Fail the test if the app window is not the size it booted at.

        Called from the fixture teardown once the test body has passed. Three
        views are compared, since they can disagree: the X window's geometry as
        the probe measures it, the size the app itself last logged a resize
        event for (on the nested display without a window manager, fullscreen
        changes only the latter), and the size the app last logged its window
        settled at (``WINDOW_GEOMETRY``, at boot and after every mode change).
        The failure artifacts are saved first, so the
        app log says what resized the window. A window the probe cannot find is
        not a failure here: a quit test has closed it, and a crash has already
        failed the test.

        Raises:
            AssertionError: If either size differs from what the app booted at.

        """
        if self.driver is None or self.boot_geometry is None or not self.expect_boot_size:
            return
        try:
            self.driver.settle()
            now = self.driver.window_geometry()
        except gd.DriverError:
            return
        problems: list[str] = []
        if now[:2] != self.boot_geometry[:2]:
            problems.append(
                f"the X window is {now[:2]}, not the {self.boot_geometry[:2]} it booted at"
            )
        log_text = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        sizes = resize_events(log_text)
        settled = settled_sizes(log_text)
        # The size the window booted at, as the app saw it: its boot geometry line.
        # Not the first resize event: on the nested X display the app gets one at
        # boot, but on Windows the window is created at its size and the first
        # resize event is whatever the test did first (going fullscreen, say).
        boot_size = settled[0] if settled else (sizes[0] if sizes else None)
        if sizes and sizes[-1] != boot_size:
            problems.append(
                f"the app's last resize event was {sizes[-1]}, but it booted at {boot_size}"
            )
        if settled and settled[-1] != settled[0]:
            problems.append(f"the app's window last settled at {settled[-1]}, at boot {settled[0]}")
        if not problems:
            return
        listing = "\n".join(str(p) for p in self.save_failure_artifacts())
        msg = f"the app window did not keep its size: {'; '.join(problems)}; artifacts:\n{listing}"
        raise AssertionError(msg)

    def checkpoint(self, name: str) -> Path | None:
        """Save a screenshot named `name` when BARKS_GUI_SHOTS=1; otherwise do nothing.

        Returns:
            The PNG's path, or None when checkpoints are off.

        """
        if os.environ.get("BARKS_GUI_SHOTS") != "1" or self.driver is None:
            return None
        path = artifacts_dir() / artifact_name(self.nodeid, f"-{name}.png")
        self.driver.shot(path)
        self._shots.append(path)
        self._assert_drawn(path, f"checkpoint {name!r}")
        return path

    def assert_render_not_blank(self) -> None:
        """Fail the test if the app's final frame is a blank window.

        Called from the fixture teardown once the test body has passed. A render
        that fails leaves the log going on as usual, so this is the one check
        that looks at the pixels - only to ask whether anything was drawn
        (``barks_gui.shots``). A window the probe cannot find is not a failure
        here: a quit test has closed it.

        Raises:
            AssertionError: With the frame's statistics and the saved artifacts.

        """
        if self.driver is None:
            return
        try:
            self.driver.window_geometry()
        except gd.DriverError:
            return
        capture = self.scratch / "final-frame.png"
        log_text = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        blank_page = reader_shows_a_blank_page(log_text)
        # The app's own frame, drawn again off screen: a capture of the screen read
        # black on Windows for a fullscreen reader showing a page (the soak, 2026-10-03
        # and 2026-10-06). The screen, as before, when the app does not answer.
        try:
            self.driver.frame_capture(capture, "final")
        except gd.DriverError:
            try:
                self.driver.shot(capture)
            except gd.DriverError:
                return
            self._assert_drawn(capture, "the final frame", blank_page=blank_page)
            return
        self._assert_drawn(capture, "the final frame", whole_image=True, blank_page=blank_page)

    def assert_page_centred(self) -> None:
        """Fail the test if a page the reader drew stood off the window's centre.

        Called from the fixture teardown once the test body has passed. Every
        placement the reader logged (``PAGE_PLACED``) that stood, as opposed to a
        frame on the way through a resize, must be centred across the window: a
        spread drawn half off the screen after fullscreen switches passed every
        other check, since it logs its pages and is far from blank.

        Raises:
            AssertionError: Naming each placement off centre, and the artifacts.

        """
        if self.driver is None:
            return
        log_text = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        problems = off_centre_pages(log_text)
        if not problems:
            return
        shown = problems[:_PLACEMENTS_SHOWN]
        if len(problems) > len(shown):
            shown.append(f"and {len(problems) - len(shown)} more")
        listing = "\n".join(str(p) for p in self.save_failure_artifacts())
        msg = (
            f"a page stood off the centre of the window: {'; '.join(shown)}; artifacts:\n{listing}"
        )
        raise AssertionError(msg)

    def assert_timings_within_budget(self) -> None:
        """Fail the test if a duration the app logged is over its budget.

        Called from the fixture teardown once the test body has passed
        (``barks_gui.timings``): the tree build, image loads, a comic's pages,
        the volumes and the index each have a loose budget: this machine's,
        once ``run_gui_tests.sh --calibrate`` has written one, else the
        committed one. Skipped, with a warning, when the machine is busy - the
        durations then say nothing about the app - and turned off by
        ``BARKS_GUI_NO_BUDGETS``. With
        ``BARKS_GUI_TIMINGS`` set, the test's slowest durations are appended to
        that file first, budgets or not.

        Raises:
            AssertionError: Naming each duration over budget, and the artifacts.

        """
        if self.driver is None:
            return
        # Imported here: timings imports the markers, as this module does, but keeps
        # the budgets and their calibration note out of the harness proper.
        from barks_gui import timings  # noqa: PLC0415

        try:
            app_log = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        timings_file = os.environ.get(timings.TIMINGS_FILE_ENV_VAR)
        if timings_file:
            timings.record_slowest(
                Path(timings_file), self.nodeid, timings.slowest(timings.durations(app_log))
            )
        if os.environ.get(timings.NO_BUDGETS_ENV_VAR):
            return
        busy = timings.machine_is_busy()
        if busy:
            warnings.warn(f"timing budgets not checked: {busy}", stacklevel=2)
            return
        in_force, source = timings.budgets()
        problems = timings.budget_problems(app_log, in_force)
        if not problems:
            return
        listing = "\n".join(str(p) for p in self.save_failure_artifacts())
        shown = "\n".join(problems)
        msg = f"the app took longer than its budget ({source}):\n{shown}\nartifacts:\n{listing}"
        raise AssertionError(msg)

    def _assert_drawn(
        self, capture: Path, what: str, *, whole_image: bool = False, blank_page: bool = False
    ) -> None:
        """Fail if `capture` looks not drawn: the window's part of it, or all of it.

        With `blank_page` (the reader showing one), it fails only with too few colours and
        the page not there to see.
        """
        # Imported here: shots pulls in Pillow, which nothing else in the harness needs.
        from barks_gui.shots import image_size, looks_blank, render_stats  # noqa: PLC0415

        assert self.driver is not None
        if whole_image:
            window = (*image_size(capture), 0, 0)
        else:
            try:
                window = self.driver.window_geometry()
            except gd.DriverError:
                return
        stats = render_stats(capture, window)
        if not looks_blank(stats, blank_page=blank_page):
            return
        listing = "\n".join(str(p) for p in self.save_failure_artifacts())
        msg = (
            f"{what} looks blank: its most common colour covers"
            f" {stats.dominant_fraction:.0%} of the window and it has only"
            f" {stats.distinct_colours} distinct colours; artifacts:\n{listing}"
        )
        raise AssertionError(msg)

    def keep_artifacts_if_asked(self) -> list[Path]:
        """Save a passing test's artifacts, as a failure's, when BARKS_GUI_KEEP_LOGS=1.

        For reading what a run did when nothing failed (a transition's log lines, a
        machine's timings): the scratch profile and the app log go with the test's
        teardown otherwise.

        Returns:
            The files written, or nothing when the setting is off.

        """
        if os.environ.get(KEEP_LOGS_ENV_VAR) != "1":
            return []
        return self.save_failure_artifacts()

    def save_failure_artifacts(self) -> list[Path]:
        """Save a screenshot, the logs and the scratch profile for a failed test.

        Also for a passing one under BARKS_GUI_KEEP_LOGS=1 (``keep_artifacts_if_asked``).

        Returns:
            The files written, for the report.

        """
        saved: list[Path] = []
        out = artifacts_dir()
        if self.driver is not None:
            with contextlib.suppress(gd.DriverError):
                saved.append(self.driver.shot(out / artifact_name(self.nodeid, ".png")))
            with contextlib.suppress(gd.DriverError):
                tail = out / artifact_name(self.nodeid, "-tail.log")
                tail.write_text(gd.probe("tail", "80"), encoding="utf-8")
                saved.append(tail)
            # Every key and click the probe sent, timestamped: read it against
            # app.log to tell an ignored key from one that never went out.
            input_log = self.driver.log_path.with_name("input.log")
            if input_log.is_file():
                target = out / artifact_name(self.nodeid, "-input.log")
                shutil.copy2(input_log, target)
                saved.append(target)
        for log in (self.scratch / COPIED_KIVY_DIR / "logs").glob("*.log"):
            target = out / artifact_name(self.nodeid, f"-{log.name}")
            shutil.copy2(log, target)
            saved.append(target)
        # The frame the app drew itself (assert_render_not_blank), beside the screen
        # capture above: the two differ when the screen, not the app, was blank.
        frame = self.scratch / "final-frame.png"
        if frame.is_file():
            target = out / artifact_name(self.nodeid, "-frame.png")
            shutil.copy2(frame, target)
            saved.append(target)
        # The profile the app booted from, as it stands now: what a hand reboot
        # into the failing state needs (BARKS_READER_CONFIG_DIR at a copy of it).
        for name in ("barks-reader.ini", "barks-reader.json"):
            source = self.scratch / name
            if source.is_file():
                target = out / artifact_name(self.nodeid, f"-{name}")
                shutil.copy2(source, target)
                saved.append(target)
        return saved

    def assert_log_clean(self) -> None:
        """Fail the test if the app log holds an error, a broken screen pairing or a stray key.

        Called from the fixture teardown once the test body has passed, on every
        path the suite walks. The failure artifacts are saved first.

        Raises:
            AssertionError: Naming the offending lines.

        """
        if self.driver is None:
            return
        try:
            app_log = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        problems = log_problems(app_log, self.expected_errors, self.expected_tracebacks)
        stray = self.stray_key_note()
        if stray:
            problems.append(stray)
        if not problems:
            return
        listing = "\n".join(str(p) for p in self.save_failure_artifacts())
        shown = "\n".join(problems[:PROBLEMS_SHOWN])
        hidden = len(problems) - PROBLEMS_SHOWN
        more = f"\n... and {hidden} more" if hidden > 0 else ""
        msg = f"the app log is not clean:\n{shown}{more}\nartifacts:\n{listing}"
        raise AssertionError(msg)

    def assert_reads_persisted(self) -> None:
        """Fail the test if the profile disagrees with the reads the app logged.

        Called from the fixture teardown once the test body has passed: every
        read's last-read cue and history event, against the lines the app wrote
        them with (``barks_gui.persisted``). The failure artifacts are saved first.

        Raises:
            AssertionError: Naming each disagreement.

        """
        if self.driver is None:
            return
        # Imported here: persisted imports this module for the fixtures directory.
        from barks_gui.persisted import reads_persisted_problems  # noqa: PLC0415

        try:
            app_log = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        problems = reads_persisted_problems(self.scratch, app_log)
        if not problems:
            return
        listing = "\n".join(str(p) for p in self.save_failure_artifacts())
        shown = "\n".join(problems)
        msg = (
            f"the profile does not match the reads the app logged:\n{shown}\nartifacts:\n{listing}"
        )
        raise AssertionError(msg)

    def stray_key_note(self) -> str | None:
        """Return a line for the failure report when keys the probe never sent reached the app."""
        if self.driver is None:
            return None
        input_log = self.driver.log_path.with_name("input.log")
        try:
            app_text = self.driver.log_path.read_text(encoding="utf-8", errors="replace")
            input_text = (
                input_log.read_text(encoding="utf-8", errors="replace")
                if input_log.is_file()
                else ""
            )
        except OSError:
            return None
        stray = stray_key_presses(app_text, input_text)
        if stray == 0:
            return None
        return (
            f"STRAY INPUT: {stray} key press(es) reached the app that the probe did not send."
            " In a visible run the test window takes the host keyboard: was something typed?"
        )

    def stop(self) -> None:
        """Stop the app if a boot was attempted, never raising."""
        if not self._started:
            return
        try:
            gd.probe("stop")
        except gd.DriverError as exc:
            print(f"gui-tests: WARNING {exc}")  # noqa: T201
        os.environ.pop(gd.CONFIG_DIR_ENV_VAR, None)
        os.environ.pop(PROBE_NO_RESTORE_ENV_VAR, None)
        os.environ.pop(PROBE_KEY_GAP_ENV_VAR, None)

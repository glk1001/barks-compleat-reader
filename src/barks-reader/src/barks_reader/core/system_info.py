"""What the app can say about the machine it is running on, in labelled groups. Kivy-free.

One list for the boot log, the System Info popup and the crash report. Each value is read
by a probe of its own: any of them can fail (a deleted folder, a subprocess that cannot
start, a file sysfs does not have), and one that does says why in its row rather than
losing the others. What only Kivy knows (the window, OpenGL) is handed in by the UI as
more probes (``ui.system_info_box``).
"""

from __future__ import annotations

import locale
import os
import platform
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import psutil
from comic_utils.sys_utils import get_os_name, is_virtual_machine
from intspan import intspan
from loguru import logger

from barks_reader._version import VERSION
from barks_reader.core import log_markers

from .config_info import IS_COMPILED
from .screen_metrics import SCREEN_METRICS, ScreenInfo
from .touchscreen_devices import SYSFS_INPUT, find_touchscreen_devices
from .win32_window import windows_touch_points

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping, Sequence

# A row's label and how to read its value. A probe returning ``None`` has nothing to say
# on this machine (a Linux-only fact on Windows), and its row is left out.
type Probe = Callable[[], object]
type ProbeRow = tuple[str, Probe]

APP = "App"
COMICS = "Comics"
OPERATING_SYSTEM = "Operating system"
SESSION = "Session"
DISPLAY = "Display"
GRAPHICS = "Graphics"
INPUT = "Input"
HARDWARE = "Hardware"
STORAGE = "Storage"
LOCALE = "Locale"

# The groups' order, wherever they are shown. A group with no rows is left out.
GROUP_ORDER: tuple[str, ...] = (
    APP,
    COMICS,
    OPERATING_SYSTEM,
    SESSION,
    DISPLAY,
    GRAPHICS,
    INPUT,
    HARDWARE,
    STORAGE,
    LOCALE,
)

# The App group's rows in the order they are shown, a caller's among its own: the
# versions together, then the folders. A row not named here follows these, as it came.
APP_ROW_ORDER: tuple[str, ...] = (
    "Reader version",
    "Build",
    "Python",
    "Kivy",
    "Data pack",
    "Working folder",
    "Log file",
)

PROC_INPUT_DEVICES = Path("/proc/bus/input/devices")
PROC_CPU_INFO = Path("/proc/cpuinfo")

_GIB = 1024**3


class Partition(Protocol):
    """A mounted filesystem, as ``psutil.disk_partitions`` lists them."""

    @property
    def mountpoint(self) -> str:
        """Where it is mounted."""
        ...

    @property
    def fstype(self) -> str:
        """Its type: "ext4", "NTFS", "nfs4"."""
        ...


@dataclass(frozen=True, slots=True)
class InfoGroup:
    """One group of the machine's properties: its title and its (label, value) rows."""

    title: str
    rows: tuple[tuple[str, str], ...]


def system_info(
    paths: Mapping[str, Callable[[], Path]] | None = None,
    extra: Mapping[str, Sequence[ProbeRow]] | None = None,
) -> tuple[InfoGroup, ...]:
    """Return the machine's properties, read now, in `GROUP_ORDER`.

    Args:
        paths: How to read each folder whose free space and filesystem the Storage
            group lists, by label; none leaves the group out. Read inside the row's
            probe, so a setting that cannot be read costs only its row.
        extra: More probes by group title, added after the group's own: what the caller
            alone can read (the UI's window and OpenGL).

    Returns:
        The groups that have rows. A probe that failed gives a row saying why.

    """
    probes: dict[str, list[ProbeRow]] = {
        APP: _app_probes(),
        OPERATING_SYSTEM: _os_probes(),
        SESSION: _session_probes(),
        DISPLAY: _display_probes(),
        INPUT: _input_probes(),
        HARDWARE: _hardware_probes(),
        STORAGE: _storage_probes(paths or {}),
        LOCALE: _locale_probes(),
    }
    for title, rows in (extra or {}).items():
        probes.setdefault(title, []).extend(rows)
    probes[APP].sort(key=_app_row_rank)  # stable: unnamed rows keep their order, last

    groups = []
    for title in GROUP_ORDER:
        rows = tuple(
            (label, value)
            for label, read in probes.get(title, [])
            if (value := _probe(read)) is not None
        )
        if rows:
            groups.append(InfoGroup(title, rows))
    return tuple(groups)


def _app_row_rank(row: ProbeRow) -> int:
    label = row[0]
    return APP_ROW_ORDER.index(label) if label in APP_ROW_ORDER else len(APP_ROW_ORDER)


def system_info_lines(groups: Sequence[InfoGroup]) -> list[str]:
    """Return `groups` as text lines, one a row: ``"Display: Monitor 1: 1920x1080 ..."``."""
    return [f"{group.title}: {label}: {value}" for group in groups for label, value in group.rows]


def log_system_info(groups: Sequence[InfoGroup]) -> None:
    """Log `groups`, a line a row, so a log says what machine its run was on."""
    for line in system_info_lines(groups):
        logger.info(log_markers.SYSTEM_INFO_ROW.format(row=line))
    logger.info(log_markers.SYSTEM_INFO_LOGGED.format(count=sum(len(g.rows) for g in groups)))


def _probe(read: Probe) -> str | None:
    """Return what one probe reads, why it could not be read, or ``None`` for nothing."""
    try:
        value = read()
    except Exception as exc:  # noqa: BLE001 - one failed probe must not lose the others
        return f"unknown ({type(exc).__name__}: {exc})"
    return None if value is None else str(value)


# ---------------------------------------------------------------- the app --


def _app_probes() -> list[ProbeRow]:
    return [
        ("Reader version", lambda: VERSION),
        ("Build", lambda: "standalone executable" if IS_COMPILED else "development run"),
        ("Python", platform.python_version),
        ("Working folder", Path.cwd),
    ]


# ------------------------------------------------------------- the comics --


def volumes_found_text(found: Collection[int], wanted: Collection[int]) -> str:
    """Return the volumes there are files for, as spans, and how many of those wanted.

    Args:
        found: The volumes with a file in the Fantagraphics folder.
        wanted: Every volume the reader is for.

    Returns:
        ``"1-10,13,15-31 (28 of 31)"``, or ``"none (0 of 31)"``.

    """
    return f"{intspan(found) or 'none'} ({len(found)} of {len(wanted)})"


def volumes_missing_text(found: Collection[int], wanted: Collection[int]) -> str:
    """Return the wanted volumes with no file, as spans: ``"11-12,14"``, or ``"none"``."""
    return str(intspan(set(wanted) - set(found))) or "none"


# ------------------------------------------------------- operating system --


def _os_probes() -> list[ProbeRow]:
    return [
        ("Name", get_os_name),
        ("System", lambda: f"{platform.system()} {platform.release()}"),
        ("Version", platform.version),
        ("Architecture", platform.machine),
        ("Virtual machine", lambda: _yes_no(is_virtual_machine())),
    ]


def _session_probes() -> list[ProbeRow]:
    """Return the desktop session's rows: each an environment variable, left out if unset."""
    return [
        ("Session type", lambda: _env("XDG_SESSION_TYPE")),
        ("Desktop", lambda: _env("XDG_CURRENT_DESKTOP")),
        ("X display", lambda: _env("DISPLAY")),
        ("Wayland display", lambda: _env("WAYLAND_DISPLAY")),
        ("SDL video driver asked for", lambda: _env("SDL_VIDEODRIVER")),
    ]


def _env(name: str) -> str | None:
    return os.environ.get(name) or None


# ---------------------------------------------------------------- display --


def _display_probes() -> list[ProbeRow]:
    screens = list(SCREEN_METRICS.SCREEN_INFO)
    return [
        ("Monitors", lambda: len(screens)),
        *((f"Monitor {i + 1}", _monitor_reader(info)) for i, info in enumerate(screens)),
    ]


def _monitor_reader(info: ScreenInfo) -> Probe:
    return lambda: monitor_text(info)


def monitor_text(info: ScreenInfo) -> str:
    """Return one monitor in a line: its pixels, its place, its physical size if known."""
    parts = [f"{info.width_pixels}x{info.height_pixels} at {info.monitor_x},{info.monitor_y}"]
    if info.is_primary:
        parts.append("primary")
    if info.width_mm > 0 and info.height_mm > 0:
        parts.append(f"{info.width_mm}x{info.height_mm} mm")
        parts.append(f"{info.dpi} dpi")
    else:
        parts.append("physical size unknown")
    return ", ".join(parts)


# ------------------------------------------------------------------ input --


def _input_probes() -> list[ProbeRow]:
    return [
        ("Touchscreen", touchscreen_text),
        ("Input devices", lambda: ", ".join(input_device_names()) or None),
    ]


def touchscreen_text(system: str | None = None, sysfs_input: Path = SYSFS_INPUT) -> str:
    """Return whether the machine has a touchscreen, and which, as far as this OS tells.

    Args:
        system: ``platform.system()``'s name for the OS, read here unless a test's.
        sysfs_input: The folder of Linux input devices, sysfs's own unless a test's.

    Returns:
        "yes (...)" with the devices' names (Linux) or the touch points (Windows), "no",
        or that it is not detected on this OS.

    """
    system = platform.system() if system is None else system
    if system == "Linux":
        devices = find_touchscreen_devices(sysfs_input)
        if not devices:
            return "no"
        names = [_sysfs_device_name(sysfs_input, Path(device).name) for device in devices]
        return f"yes ({', '.join(names)})"
    if system == "Windows":
        touches = windows_touch_points()
        return f"yes ({touches} touch points)" if touches > 0 else "no"
    return f"not detected on {system or 'this system'}"


def _sysfs_device_name(sysfs_input: Path, event_name: str) -> str:
    try:
        return (sysfs_input / event_name / "device" / "name").read_text(encoding="utf-8").strip()
    except OSError:
        return event_name


def input_device_names(proc_devices: Path = PROC_INPUT_DEVICES) -> list[str]:
    """Return the names of a Linux machine's input devices, each once, in the kernel's order.

    Args:
        proc_devices: The kernel's list of input devices, its own unless a test's.

    Returns:
        The names; none where there is no such list (Windows, macOS).

    """
    try:
        text = proc_devices.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    names: list[str] = []
    for line in text.splitlines():
        if not line.startswith("N: Name="):
            continue
        name = line.removeprefix("N: Name=").strip().strip('"')
        if name and name not in names:
            names.append(name)
    return names


# --------------------------------------------------------------- hardware --


def _hardware_probes() -> list[ProbeRow]:
    return [
        ("Processor", cpu_name),
        ("Cores", _cores_text),
        ("Memory", _memory_text),
    ]


def cpu_name(proc_cpu_info: Path = PROC_CPU_INFO) -> str:
    """Return the processor's name: the kernel's model name on Linux, else Python's.

    ``platform.processor()`` is empty or only the architecture on Linux.

    Args:
        proc_cpu_info: The kernel's CPU description, its own unless a test's.

    """
    try:
        text = proc_cpu_info.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "model name" and value.strip():
            return value.strip()
    return platform.processor() or platform.machine() or "unknown"


def _cores_text() -> str:
    physical = psutil.cpu_count(logical=False)
    logical = psutil.cpu_count(logical=True)
    return f"{physical or 'unknown'} physical, {logical} logical"


def _memory_text() -> str:
    memory = psutil.virtual_memory()
    return f"{_gib(memory.available)} available of {_gib(memory.total)}"


def _gib(num_bytes: float) -> str:
    return f"{num_bytes / _GIB:.1f} GiB"


# ---------------------------------------------------------------- storage --


def _storage_probes(paths: Mapping[str, Callable[[], Path]]) -> list[ProbeRow]:
    return [(label, _storage_reader(read_path)) for label, read_path in paths.items()]


def _storage_reader(read_path: Callable[[], Path]) -> Probe:
    return lambda: storage_text(read_path())


def storage_text(path: Path) -> str:
    """Return a folder in a line: where it is, the free space there, the filesystem's type."""
    usage = psutil.disk_usage(str(path))
    fs_type = filesystem_type(path, psutil.disk_partitions(all=True))
    return (
        f"{path} ({_gib(usage.free)} free of {_gib(usage.total)}, {fs_type or 'unknown'}"
        " filesystem)"
    )


def filesystem_type(path: Path, partitions: Sequence[Partition]) -> str:
    """Return the type of the filesystem `path` is on: its deepest mount point's.

    Args:
        path: A folder or file.
        partitions: ``psutil.disk_partitions(all=True)``: each has a ``mountpoint`` and
            an ``fstype``, in the order they were mounted.

    Returns:
        The type ("ext4", "NTFS", "nfs4"), or "" when no mount point holds the path.

    """
    resolved = path.resolve()
    best_depth = -1
    best_type = ""
    for partition in partitions:
        mount = Path(partition.mountpoint)
        if resolved != mount and mount not in resolved.parents:
            continue
        depth = len(mount.parts)
        # Of two mounted at one point, the later is the one seen there: an automatic
        # mount's placeholder comes first, and what it mounted over itself after.
        if depth >= best_depth:
            best_depth = depth
            best_type = partition.fstype
    return best_type


# ----------------------------------------------------------------- locale --


def _locale_probes() -> list[ProbeRow]:
    return [
        ("Language", lambda: locale.getlocale()[0] or "not set"),
        ("Text encoding", lambda: locale.getlocale()[1] or locale.getencoding()),
        ("Filename encoding", sys.getfilesystemencoding),
        ("Time zone", lambda: datetime.now().astimezone().tzname()),
    ]


def _yes_no(value: object) -> str:
    return "yes" if value else "no"

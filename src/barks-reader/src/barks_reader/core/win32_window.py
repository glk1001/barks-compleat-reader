"""The app's window on Windows, by its Win32 handle: found, and its calls typed. Kivy-free.

Direct ``user32`` calls, for the window backend that puts the window back after a
fullscreen exit (``ui/platform_window_win32.py``), which keeps the Kivy clock and
window parts. Nothing here is called on another platform, and the module imports
everywhere: ``user32`` is loaded only when a window is bound.
"""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from typing import TYPE_CHECKING, Any

from loguru import logger

if TYPE_CHECKING:
    from collections.abc import Callable

# cspell:ignore NOMOVE NOSIZE WINDOWPOS
# cspell:ignore ERASEBKGND WINDOWPOSCHANGED STYLECHANGING STYLECHANGED SETICON NCPAINT
# cspell:ignore THEMECHANGED DWMCOMPOSITIONCHANGED DWMNCRENDERINGCHANGED
# cspell:ignore GWLP WINDOWPOSCHANGING NCACTIVATE NCUAHDRAWCAPTION NCUAHDRAWFRAME wndproc
# cspell:ignore GETMINMAXINFO MINMAXINFO


class RECT(ctypes.Structure):
    """A Win32 ``RECT``: left, top, right, bottom."""

    _fields_ = (
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    )

    @property
    def pos(self) -> tuple[int, int]:
        """The rectangle's left and top."""
        return self.left, self.top

    @property
    def size(self) -> tuple[int, int]:
        """The rectangle's width and height."""
        return self.right - self.left, self.bottom - self.top

    @property
    def edges(self) -> tuple[int, int, int, int]:
        """The rectangle as a window state's edges are given: left, top, right, bottom."""
        return self.left, self.top, self.right, self.bottom


_CLASS_NAME_LENGTH = 256
# GetSystemMetrics' index for how many touch points the digitizers take.
_SM_MAXIMUMTOUCHES = 95


def _load_user32() -> Any:  # noqa: ANN401
    """Load a fresh ``user32``, leaving the shared ``ctypes.windll.user32`` Kivy calls as it is.

    Raises:
        OSError: When ``user32`` cannot be loaded (not Windows).

    """
    return ctypes.WinDLL("user32", use_last_error=True)  # ty: ignore[missing-attribute]


def windows_touch_points() -> int:
    """Return how many touch points Windows' digitizers take at once: none, no touchscreen.

    Raises:
        OSError: When ``user32`` cannot be loaded (not Windows).

    """
    return int(_load_user32().GetSystemMetrics(_SM_MAXIMUMTOUCHES))


def _typed_user32() -> Any:  # noqa: ANN401
    """Load a fresh ``user32`` with the lookup's calls typed for 64-bit handles.

    Untyped, a handle above 2**31 cannot be passed in (ctypes converts a Python int
    to a C int) and ``GetActiveWindow`` returns it truncated. A fresh load leaves the
    shared ``ctypes.windll.user32`` that Kivy calls as it is.
    """
    user32 = _load_user32()

    user32.GetActiveWindow.argtypes = []
    user32.GetActiveWindow.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.EnumWindows.argtypes = [ctypes.c_void_p, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL

    return user32


def _callback_type(result: Any, *args: Any) -> Any:  # noqa: ANN401
    """Return the type of a function Windows calls back, from its result and argument types."""
    return ctypes.WINFUNCTYPE(result, *args)  # ty: ignore[missing-attribute]


def find_app_hwnd() -> int:
    """Return the app's window: the active one, else the first SDL window of this process.

    Returns:
        The window handle, or 0 when there is none.

    """
    found_hwnd = _typed_user32().GetActiveWindow()
    if found_hwnd:
        logger.info(f"Found hwnd using GetActiveWindow: {hex(found_hwnd)}")
        return found_hwnd
    return find_hwnd_by_enum_windows()


def _sdl_class_name(user32: Any, hwnd: int, pid: int) -> str | None:  # noqa: ANN401
    """Return the window's class name if it is a visible SDL window of process `pid`."""
    if not user32.IsWindowVisible(hwnd):
        return None

    window_pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
    if window_pid.value != pid:
        return None

    # Kivy's window is SDL's.
    class_name = ctypes.create_unicode_buffer(_CLASS_NAME_LENGTH)
    user32.GetClassNameW(hwnd, class_name, _CLASS_NAME_LENGTH)
    return class_name.value if class_name.value.startswith("SDL") else None


def find_hwnd_by_enum_windows() -> int:
    """Find our SDL window by enumerating all top-level windows and matching PID.

    Returns:
        The window handle, or 0 when there is none.

    """
    user32 = _typed_user32()
    current_pid = os.getpid()
    found_hwnd = 0

    def enum_callback(hwnd_candidate: int | None, _lparam: int) -> bool:
        nonlocal found_hwnd
        if not hwnd_candidate:
            return True
        class_name = _sdl_class_name(user32, hwnd_candidate, current_pid)
        if class_name is None:
            return True  # Continue enumeration
        found_hwnd = hwnd_candidate
        logger.info(f"Found SDL window: HWND = {hex(hwnd_candidate)}, class = {class_name}.")
        return False  # Stop enumeration

    enum_windows_proc = _callback_type(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(enum_windows_proc(enum_callback), 0)

    if found_hwnd:
        logger.info(f"Found window via EnumWindows: {hex(found_hwnd)}.")

    return found_hwnd


def _rect_readers(user32: Any) -> tuple[Any, Any]:  # noqa: ANN401
    """Return `user32`'s ``GetWindowRect`` and ``GetClientRect``, typed to fill a `RECT`.

    Each is ``(hwnd, RECT) -> BOOL``: ctypes passes the `RECT` it is given by reference.
    """
    readers = (user32.GetWindowRect, user32.GetClientRect)
    for reader in readers:
        reader.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
        reader.restype = wintypes.BOOL
    return readers


def read_window_frame(
    hwnd: int | None,
    get_window_rect: Callable[..., Any],
    get_client_rect: Callable[..., Any],
) -> tuple[RECT, tuple[int, int]] | None:
    """Read a window's rectangle, and how much bigger it is than its drawable area.

    The one reading of a window's frame, for sizing it (`Win32WindowBackend.set_size`)
    and for its smallest size (`hold_to_client_minimum`).

    Args:
        hwnd: The window handle.
        get_window_rect: ``GetWindowRect``, as `Win32Window` types it.
        get_client_rect: ``GetClientRect``, the same.

    Returns:
        The window's rectangle and its frame (width, height): nothing under the custom
        titlebar, all of the desktop's frame where its titlebar survived. None when
        either rectangle could not be read: what was read is then not a frame.

    """
    window_rect, client_rect = RECT(), RECT()
    if not (get_window_rect(hwnd, window_rect) and get_client_rect(hwnd, client_rect)):
        return None
    width, height = window_rect.size
    return window_rect, (width - client_rect.right, height - client_rect.bottom)


class Win32Window:
    """A window by its handle, with ``user32``'s calls on it typed for 64-bit handles.

    Attributes:
        hwnd: The window handle.
        move_window: ``MoveWindow``: ``(hwnd, x, y, width, height, repaint) -> BOOL``.
        get_window_rect: ``GetWindowRect``: ``(hwnd, RECT) -> BOOL`` (`_rect_readers`).
        get_client_rect: ``GetClientRect``: ``(hwnd, RECT) -> BOOL``.

    """

    def __init__(self, hwnd: int) -> None:
        """Bind to `hwnd`, loading a fresh ``user32`` so Kivy's own calls are not disturbed.

        Raises:
            OSError: When ``user32`` cannot be loaded (not Windows).

        """
        self.hwnd = hwnd

        user32 = _load_user32()

        self.move_window: Any = user32.MoveWindow
        self.move_window.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.BOOL,
        ]
        self.move_window.restype = wintypes.BOOL

        self.get_window_rect: Any
        self.get_client_rect: Any
        self.get_window_rect, self.get_client_rect = _rect_readers(user32)


# The messages whose default handling paints the desktop's own caption straight onto
# the window, over an app that draws its own title bar in the client area.
WM_NCPAINT = 0x0085
WM_NCACTIVATE = 0x0086
WM_NCUAHDRAWCAPTION = 0x00AE  # undocumented; sent by the theme code
WM_NCUAHDRAWFRAME = 0x00AF  # undocumented; sent by the theme code
# As WM_NCACTIVATE's lParam: change the active state, repaint nothing.
NO_FRAME_REPAINT = -1
_GWLP_WNDPROC = -4

# Sent before a window is moved or sized, with the WINDOWPOS it is about to take.
WM_WINDOWPOSCHANGING = 0x0046
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
# A rectangle is held for no longer than this, whoever forgets to let it go.
_HELD_RECT_SECONDS = 2.0

# Sent to ask a window the smallest and largest it may be made, with a MINMAXINFO.
WM_GETMINMAXINFO = 0x0024

# The messages that change or paint a window's frame, logged for a window held
# through a fullscreen exit: what could paint the desktop's caption during one.
_FRAME_MESSAGE_NAMES = {
    0x000C: "WM_SETTEXT",
    0x000F: "WM_PAINT",
    0x0014: "WM_ERASEBKGND",
    WM_WINDOWPOSCHANGING: "WM_WINDOWPOSCHANGING",
    0x0047: "WM_WINDOWPOSCHANGED",
    0x007C: "WM_STYLECHANGING",
    0x007D: "WM_STYLECHANGED",
    0x0080: "WM_SETICON",
    0x0083: "WM_NCCALCSIZE",
    WM_NCPAINT: "WM_NCPAINT",
    WM_NCACTIVATE: "WM_NCACTIVATE",
    WM_NCUAHDRAWCAPTION: "WM_NCUAHDRAWCAPTION",
    WM_NCUAHDRAWFRAME: "WM_NCUAHDRAWFRAME",
    0x031A: "WM_THEMECHANGED",
    0x031E: "WM_DWMCOMPOSITIONCHANGED",
    0x031F: "WM_DWMNCRENDERINGCHANGED",
}
_MAX_FRAME_MESSAGES_LOGGED = 200


class WINDOWPOS(ctypes.Structure):
    """A Win32 ``WINDOWPOS``: where a window is about to be put."""

    _fields_ = (
        ("hwnd", wintypes.HWND),
        ("hwndInsertAfter", wintypes.HWND),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("cx", ctypes.c_int),
        ("cy", ctypes.c_int),
        ("flags", wintypes.UINT),
    )


class MINMAXINFO(ctypes.Structure):
    """A Win32 ``MINMAXINFO``: the sizes a window may be made, its frame included."""

    _fields_ = (
        ("ptReserved", wintypes.POINT),
        ("ptMaxSize", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("ptMinTrackSize", wintypes.POINT),
        ("ptMaxTrackSize", wintypes.POINT),
    )


def hold_to_client_minimum(
    info: MINMAXINFO, client_minimum: tuple[int, int], frame: tuple[int, int]
) -> None:
    """Make a window's smallest size its drawable area's minimum plus the frame it has.

    SDL answers ``WM_GETMINMAXINFO`` with its minimum plus the frame its window style
    declares (16x39 at 100% scaling). Under the custom titlebar the drawable area fills
    the whole window, so the window could not be made smaller than the minimum and
    that frame: raised to the minimum, it came up the frame bigger, and on a
    1920x1080 screen a move then added the frame again, the window ending taller
    than the screen (2026-11-27).

    Args:
        info: The ``MINMAXINFO`` of a ``WM_GETMINMAXINFO``, changed in place.
        client_minimum: The smallest the drawable area may be: width, height.
        frame: How much bigger the window is than its drawable area: width, height.
            Nothing under the custom titlebar; all of the frame when the desktop's
            titlebar survived.

    """
    info.ptMinTrackSize.x = client_minimum[0] + frame[0]
    info.ptMinTrackSize.y = client_minimum[1] + frame[1]


def put_at_held_rect(window_pos: WINDOWPOS, held: tuple[int, int, int, int]) -> None:
    """Change where a window is about to be put to the rectangle held for it.

    Only what the move changes is replaced: a move that keeps the size keeps it,
    and one that keeps the position keeps that.

    Args:
        window_pos: The ``WINDOWPOS`` of a ``WM_WINDOWPOSCHANGING``, changed in place.
        held: The rectangle to put the window at: left, top, width, height.

    """
    left, top, width, height = held
    if not window_pos.flags & SWP_NOMOVE:
        window_pos.x, window_pos.y = left, top
    if not window_pos.flags & SWP_NOSIZE:
        window_pos.cx, window_pos.cy = width, height


def guarded_frame_message(msg: int, lparam: int) -> int | None:
    """Say what becomes of a window message, so the desktop never paints its caption.

    A window with a custom title bar keeps its caption style, with a client area
    that covers it. On losing or gaining the focus, the default handling of
    ``WM_NCACTIVATE`` repaints the caption it thinks is there, in the old unthemed
    look, over the top of the client area; the two theme messages do the same.

    Args:
        msg: The window message.
        lparam: Its lParam.

    Returns:
        The lParam to pass the message on with, or None to answer it here with 0.

    """
    if msg in (WM_NCUAHDRAWCAPTION, WM_NCUAHDRAWFRAME):
        return None
    if msg == WM_NCACTIVATE:
        return NO_FRAME_REPAINT
    return lparam


class CaptionGuard:
    """A window procedure put before a window's own, keeping the desktop's caption off it.

    The window keeps this object's callback as its procedure, so the object must
    live as long as the window: `guard_against_native_caption` sees to that.
    """

    def __init__(self, hwnd: int) -> None:
        """Put the guard before the window procedure of `hwnd`.

        Raises:
            OSError: When ``user32`` cannot be loaded (not Windows), or the window
                would not take the new procedure.

        """
        user32 = _load_user32()
        lresult = wintypes.LPARAM

        self._call_window_proc: Any = user32.CallWindowProcW
        self._call_window_proc.argtypes = [
            ctypes.c_void_p,
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        self._call_window_proc.restype = lresult

        self._get_window_rect: Any
        self._get_client_rect: Any
        self._get_window_rect, self._get_client_rect = _rect_readers(user32)

        set_window_long_ptr: Any = user32.SetWindowLongPtrW
        set_window_long_ptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        set_window_long_ptr.restype = ctypes.c_void_p

        wndproc_type = _callback_type(
            lresult, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )
        self._wndproc = wndproc_type(self._on_message)  # held: the window calls it

        self.hwnd = hwnd
        self._held_rect: tuple[int, int, int, int] | None = None
        self._held_until = 0.0
        self._quiet_from = 0.0
        self._quiet_until = 0.0
        self._quiet_number = 0  # the newest quiet's, from 1: what `end_quiet` is given
        self._frame_messages: list[tuple[int, str]] = []
        self._client_minimum: tuple[int, int] | None = None

        self._next_proc: int | None = None
        next_proc = set_window_long_ptr(
            hwnd, _GWLP_WNDPROC, ctypes.cast(self._wndproc, ctypes.c_void_p).value
        )
        if not next_proc:
            msg = f"SetWindowLongPtrW refused window {hex(hwnd)} a new procedure."
            raise OSError(msg)
        self._next_proc = next_proc

    def hold_rect(self, rect: tuple[int, int, int, int]) -> None:
        """Put the window at `rect` (left, top, width, height) wherever it is next sent.

        For a move the app does not make itself and knows to be wrong: SDL's
        fullscreen exit sizes the window for a frame that the custom title bar
        hides. Held until `release_rect`, and never longer than a couple of seconds.

        Args:
            rect: Where to keep the window: left, top, width, height.

        """
        self._held_rect = rect
        self._held_until = time.monotonic() + _HELD_RECT_SECONDS
        self.quiet_frame(_HELD_RECT_SECONDS)

    def set_client_minimum(self, width: int, height: int) -> None:
        """Hold the window's drawable area to this minimum, whatever frame SDL counts.

        Args:
            width: The smallest the drawable area may be made.
            height: The shortest it may be made.

        """
        self._client_minimum = width, height

    def _frame(self, hwnd: int | None) -> tuple[int, int]:
        """Return how much bigger the window is than its drawable area: width, height."""
        found = read_window_frame(hwnd, self._get_window_rect, self._get_client_rect)
        return (0, 0) if found is None else found[1]

    def release_rect(self) -> None:
        """Let the window go where it is sent again, and log the frame messages it had."""
        self._held_rect = None
        self._quiet_until = 0.0
        self._log_frame_messages("while the window was held")

    def quiet_frame(self, seconds: float) -> int:
        """Answer the window's requests to paint its frame here, for `seconds`.

        For a change of fullscreen, either way: it changes the window's caption
        style, and for a moment the desktop does not draw this window's frame
        itself (it sends WM_DWMNCRENDERINGCHANGED when it does again). A
        WM_NCPAINT passed on in that moment paints the old unthemed caption, a
        flash of silver along the top of the window. The window has no frame to
        paint: its client area covers it.

        The messages that change or paint the frame are kept meanwhile, for
        `end_quiet` or `release_rect` to log.

        Args:
            seconds: How long the quiet lasts, at most.

        Returns:
            This quiet's number, never 0, for `end_quiet`.

        """
        self._quiet_from = time.monotonic()
        self._quiet_until = self._quiet_from + seconds
        self._quiet_number += 1
        self._frame_messages = []
        return self._quiet_number

    def end_quiet(self, quiet: int) -> None:
        """Log the frame messages of the quiet `quiet_frame` numbered `quiet`, and end it.

        Does nothing when a quiet has started since: fullscreen, back and fullscreen
        again inside the first quiet's time, and its late end cut the second short,
        letting the caption flash. Nor while a rectangle is held: that quiet is the
        hold's, which a fullscreen exit started since, and `release_rect` ends it.

        Args:
            quiet: The number `quiet_frame` returned.

        """
        if quiet != self._quiet_number or self._held_rect is not None:
            return
        self._quiet_until = 0.0
        self._log_frame_messages("while the window's frame was quiet")

    def _log_frame_messages(self, when: str) -> None:
        if self._frame_messages:
            seen = ", ".join(f"+{ms}ms {name}" for ms, name in self._frame_messages)
            logger.debug(f"Frame messages {when}: {seen}.")
            self._frame_messages = []

    def _on_message(self, hwnd: int | None, msg: int, wparam: int, lparam: int) -> int:
        if self._quiet_until:
            now = time.monotonic()
            if now > self._quiet_until:
                self._quiet_until = 0.0
            else:
                # Kept, not logged: this runs inside the window procedure.
                name = _FRAME_MESSAGE_NAMES.get(msg)
                if name and len(self._frame_messages) < _MAX_FRAME_MESSAGES_LOGGED:
                    elapsed_ms = round((now - self._quiet_from) * 1000)
                    self._frame_messages.append((elapsed_ms, name))
                if msg == WM_NCPAINT:
                    return 0

        if msg == WM_WINDOWPOSCHANGING and self._held_rect is not None and lparam:
            if time.monotonic() > self._held_until:
                self._held_rect = None
            else:
                put_at_held_rect(WINDOWPOS.from_address(lparam), self._held_rect)

        passed_on = guarded_frame_message(msg, lparam)
        if passed_on is None:
            return 0
        result = self._call_window_proc(self._next_proc, hwnd, msg, wparam, passed_on)
        if msg == WM_GETMINMAXINFO and self._client_minimum is not None and lparam:
            hold_to_client_minimum(
                MINMAXINFO.from_address(lparam), self._client_minimum, self._frame(hwnd)
            )
        return result


# Each guard's callback is its window's procedure until the window is gone.
_caption_guards: list[CaptionGuard] = []


def guard_against_native_caption(hwnd: int) -> bool:
    """Keep the desktop from painting its caption over the window `hwnd`.

    For a window with a custom title bar. The guard stays for the life of the process.

    Args:
        hwnd: The window handle.

    Returns:
        Whether the guard is in place; a failure is logged, and the window is as it was.

    """
    try:
        _caption_guards.append(CaptionGuard(hwnd))
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not guard the window against the desktop's caption: {e}")
        return False

    logger.info(f"Guarding window {hex(hwnd)} against the desktop's caption.")
    return True


def _guard_for(hwnd: int) -> CaptionGuard | None:
    """Return the guard on the window `hwnd`, or None when it has none."""
    for guard in _caption_guards:
        if guard.hwnd == hwnd:
            return guard
    return None


def hold_window_rect(hwnd: int, rect: tuple[int, int, int, int]) -> bool:
    """Hold the window `hwnd` at `rect` through moves the app does not make itself.

    Args:
        hwnd: The window handle.
        rect: Where to keep the window: left, top, width, height.

    Returns:
        Whether the window has a guard to hold it; without one nothing is held.

    """
    guard = _guard_for(hwnd)
    if guard is None:
        return False
    guard.hold_rect(rect)
    return True


def quiet_window_frame(hwnd: int, seconds: float) -> int:
    """Keep the window `hwnd` from painting a frame for `seconds`: it is changing fullscreen.

    Args:
        hwnd: The window handle.
        seconds: How long, at most; `end_window_frame_quiet` ends it sooner.

    Returns:
        The quiet's number, for `end_window_frame_quiet`; 0 when the window has no
        guard to do it, and nothing changes.

    """
    guard = _guard_for(hwnd)
    return guard.quiet_frame(seconds) if guard is not None else 0


def end_window_frame_quiet(hwnd: int, quiet: int) -> None:
    """End the quiet `quiet_window_frame` began for the window `hwnd`, logging its messages.

    Args:
        hwnd: The window handle.
        quiet: The number `quiet_window_frame` returned: a quiet begun since is left alone.

    """
    guard = _guard_for(hwnd)
    if guard is not None:
        guard.end_quiet(quiet)


def release_window_rect(hwnd: int) -> None:
    """Let the window `hwnd` go where it is sent again. Safe when nothing is held."""
    guard = _guard_for(hwnd)
    if guard is not None:
        guard.release_rect()


def set_window_client_minimum(hwnd: int, width: int, height: int) -> bool:
    """Hold the drawable area of the window `hwnd` to a minimum (`hold_to_client_minimum`).

    Args:
        hwnd: The window handle.
        width: The smallest the drawable area may be made.
        height: The shortest it may be made.

    Returns:
        Whether the window has a guard to hold it; without one SDL's minimum stands.

    """
    guard = _guard_for(hwnd)
    if guard is None:
        return False
    guard.set_client_minimum(width, height)
    return True

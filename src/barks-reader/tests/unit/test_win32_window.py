"""The Win32 window lookup's matching, on any OS, through a stand-in ``user32``.

``test_platform_window_win32_live.py`` runs the real calls on Windows; this pins
which window the lookup takes, and that a 64-bit handle comes back whole.
"""

# ruff: noqa: N802, SLF001
# cspell:ignore NOMOVE NOSIZE WINDOWPOS NCPAINT wndproc
# cspell:ignore WINDOWPOSCHANGING NCACTIVATE NCUAHDRAWCAPTION NCUAHDRAWFRAME
# cspell:ignore GETMINMAXINFO MINMAXINFO

from __future__ import annotations

import ctypes
import os
from contextlib import ExitStack
from ctypes import wintypes
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core import win32_window

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

OUR_PID = os.getpid()
OTHER_PID = OUR_PID + 1
HIGH_HWND = 0x1_0000_0010  # above 2**31: an untyped call cannot carry it


class FakeUser32:
    """The lookup's ``user32`` calls over a table of windows: hwnd -> (visible, pid, class)."""

    def __init__(
        self, windows: dict[int, tuple[bool, int, str]], active: int | None = None
    ) -> None:
        self.windows = windows
        self.active = active
        self.visited: list[int | None] = []

    def GetActiveWindow(self) -> int | None:
        return self.active

    def IsWindowVisible(self, hwnd: int) -> bool:
        return self.windows[hwnd][0]

    def GetWindowThreadProcessId(self, hwnd: int, pid_ref: Any) -> int:  # noqa: ANN401
        pid_ref._obj.value = self.windows[hwnd][1]
        return 1

    def GetClassNameW(self, hwnd: int, buffer: Any, _length: int) -> int:  # noqa: ANN401
        buffer.value = self.windows[hwnd][2]
        return len(buffer.value)

    def EnumWindows(self, callback: Callable[[int | None, int], bool], _lparam: int) -> bool:
        for hwnd in [None, *self.windows]:
            self.visited.append(hwnd)
            if not callback(hwnd, 0):
                return False
        return True


@pytest.fixture
def use_user32() -> Iterator[Callable[[FakeUser32], FakeUser32]]:
    """Stand a `FakeUser32` in for the typed ``user32``, and a pass-through callback type."""
    with ExitStack() as patches:
        patches.enter_context(
            patch.object(ctypes, "WINFUNCTYPE", create=True, new=lambda *_types: lambda f: f)
        )

        def install(fake: FakeUser32) -> FakeUser32:
            patches.enter_context(patch.object(win32_window, "_typed_user32", return_value=fake))
            return fake

        yield install


class TestRect:
    """A window rectangle read as a window state keeps one: position, size, edges."""

    def test_its_position_size_and_edges(self) -> None:
        rect = win32_window.RECT(150, 120, 850, 620)
        assert rect.pos == (150, 120)
        assert rect.size == (700, 500)
        assert rect.edges == (150, 120, 850, 620)

    def test_a_window_left_of_and_above_the_main_monitor(self) -> None:
        rect = win32_window.RECT(-1920, -200, -1220, 300)
        assert rect.pos == (-1920, -200)
        assert rect.size == (700, 500)


class TestFindHwndByEnumWindows:
    def test_the_visible_sdl_window_of_this_process_is_found(
        self, use_user32: Callable[[FakeUser32], FakeUser32]
    ) -> None:
        fake = use_user32(FakeUser32({10: (True, OUR_PID, "SDL_app"), 20: (True, OUR_PID, "SDL")}))

        assert win32_window.find_hwnd_by_enum_windows() == 10  # noqa: PLR2004
        assert fake.visited == [None, 10]  # the enumeration stops at it

    @pytest.mark.parametrize(
        "window",
        [
            (False, OUR_PID, "SDL_app"),  # hidden
            (True, OTHER_PID, "SDL_app"),  # another process
            (True, OUR_PID, "ConsoleWindowClass"),  # not SDL's
        ],
    )
    def test_any_other_window_is_passed_over(
        self, use_user32: Callable[[FakeUser32], FakeUser32], window: tuple[bool, int, str]
    ) -> None:
        use_user32(FakeUser32({10: window, 20: (True, OUR_PID, "SDL_app")}))

        assert win32_window.find_hwnd_by_enum_windows() == 20  # noqa: PLR2004

    def test_no_window_gives_zero(self, use_user32: Callable[[FakeUser32], FakeUser32]) -> None:
        use_user32(FakeUser32({10: (True, OTHER_PID, "SDL_app")}))

        assert win32_window.find_hwnd_by_enum_windows() == 0

    def test_a_64_bit_handle_comes_back_whole(
        self, use_user32: Callable[[FakeUser32], FakeUser32]
    ) -> None:
        use_user32(FakeUser32({HIGH_HWND: (True, OUR_PID, "SDL_app")}))

        assert win32_window.find_hwnd_by_enum_windows() == HIGH_HWND


class TestFindAppHwnd:
    def test_the_active_window_is_taken_first(
        self, use_user32: Callable[[FakeUser32], FakeUser32]
    ) -> None:
        fake = use_user32(FakeUser32({10: (True, OUR_PID, "SDL_app")}, active=HIGH_HWND))

        assert win32_window.find_app_hwnd() == HIGH_HWND
        assert fake.visited == []

    def test_with_no_active_window_the_windows_are_enumerated(
        self, use_user32: Callable[[FakeUser32], FakeUser32]
    ) -> None:
        use_user32(FakeUser32({10: (True, OUR_PID, "SDL_app")}, active=None))

        assert win32_window.find_app_hwnd() == 10  # noqa: PLR2004


@pytest.fixture
def fresh_user32() -> Iterator[MagicMock]:
    """Stand in for ``ctypes.WinDLL`` (Windows only), returning the library it loads."""
    library = MagicMock()
    with patch.object(ctypes, "WinDLL", create=True, return_value=library) as win_dll:
        yield library
    win_dll.assert_called_with("user32", use_last_error=True)


class TestTyping:
    """Each call carries a handle as ``HWND``, so a 64-bit one goes in and out whole."""

    def test_the_lookups_calls_are_typed(self, fresh_user32: MagicMock) -> None:
        user32 = win32_window._typed_user32()

        assert user32 is fresh_user32
        typing = {
            "GetActiveWindow": ([], wintypes.HWND),
            "IsWindowVisible": ([wintypes.HWND], wintypes.BOOL),
            "GetWindowThreadProcessId": (
                [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)],
                wintypes.DWORD,
            ),
            "GetClassNameW": ([wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
            "EnumWindows": ([ctypes.c_void_p, wintypes.LPARAM], wintypes.BOOL),
        }
        for call, (argtypes, restype) in typing.items():
            assert getattr(user32, call).argtypes == argtypes, call
            assert getattr(user32, call).restype is restype, call

    def test_the_guards_rectangle_reads_are_typed_as_the_windows_are(
        self, guard_user32: MagicMock
    ) -> None:
        """Untyped, a 64-bit handle is cut short and the read fails inside the procedure."""
        win32_window.guard_against_native_caption(HIGH_HWND)

        for call in (guard_user32.GetWindowRect, guard_user32.GetClientRect):
            assert call.argtypes == [wintypes.HWND, ctypes.POINTER(win32_window.RECT)]
            assert call.restype is wintypes.BOOL

    def test_the_windows_calls_are_typed(self, fresh_user32: MagicMock) -> None:
        window = win32_window.Win32Window(HIGH_HWND)

        assert window.hwnd == HIGH_HWND
        assert window.move_window is fresh_user32.MoveWindow
        for call in (window.move_window, window.get_window_rect, window.get_client_rect):
            assert call.argtypes[0] is wintypes.HWND
            assert call.restype is wintypes.BOOL
        assert window.get_window_rect.argtypes[1] is ctypes.POINTER(win32_window.RECT)
        assert window.get_client_rect.argtypes[1] is ctypes.POINTER(win32_window.RECT)


OTHER_MESSAGE = 0x0401
NEXT_PROC = 0x7FF0_0000_1000


class TestGuardedFrameMessage:
    def test_an_activation_is_passed_on_with_no_repaint_of_the_frame(self) -> None:
        passed_on = win32_window.guarded_frame_message(win32_window.WM_NCACTIVATE, 0)
        assert passed_on == win32_window.NO_FRAME_REPAINT

    @pytest.mark.parametrize(
        "msg", [win32_window.WM_NCUAHDRAWCAPTION, win32_window.WM_NCUAHDRAWFRAME]
    )
    def test_the_themes_caption_drawing_is_answered_here(self, msg: int) -> None:
        assert win32_window.guarded_frame_message(msg, 5) is None

    def test_every_other_message_goes_on_as_it_came(self) -> None:
        assert win32_window.guarded_frame_message(OTHER_MESSAGE, 5) == 5  # noqa: PLR2004


@pytest.fixture
def guard_user32() -> Iterator[MagicMock]:
    """Stand in for the ``user32`` a guard loads, on any OS; its window takes the guard."""
    user32 = MagicMock()
    user32.SetWindowLongPtrW.return_value = NEXT_PROC
    with (
        patch.object(ctypes, "WinDLL", create=True, return_value=user32),
        patch.object(ctypes, "WINFUNCTYPE", create=True, new=lambda *_types: lambda f: f),
        patch.object(ctypes, "cast", return_value=MagicMock(value=1)),
        patch.object(win32_window, "_caption_guards", []),
    ):
        yield user32


@pytest.fixture
def guard(guard_user32: MagicMock) -> win32_window.CaptionGuard:
    """Guard the window `HIGH_HWND`, and return its guard."""
    assert guard_user32 is not None
    win32_window.guard_against_native_caption(HIGH_HWND)
    (guard,) = win32_window._caption_guards
    return guard


class TestCaptionGuard:
    def test_the_guard_goes_before_the_windows_own_procedure(
        self, guard_user32: MagicMock, loguru_sink: list[str]
    ) -> None:
        assert win32_window.guard_against_native_caption(HIGH_HWND)

        (hwnd, index, _proc), _ = guard_user32.SetWindowLongPtrW.call_args
        assert (hwnd, index) == (HIGH_HWND, -4)
        assert len(win32_window._caption_guards) == 1  # held: the window calls it
        assert any("Guarding window 0x100000010" in s for s in loguru_sink)

    def test_an_activation_reaches_the_window_with_no_repaint(
        self, guard_user32: MagicMock
    ) -> None:
        win32_window.guard_against_native_caption(HIGH_HWND)
        (guard,) = win32_window._caption_guards
        guard_user32.CallWindowProcW.return_value = 1

        result = guard._on_message(HIGH_HWND, win32_window.WM_NCACTIVATE, 0, 0)

        assert result == 1
        guard_user32.CallWindowProcW.assert_called_once_with(
            NEXT_PROC, HIGH_HWND, win32_window.WM_NCACTIVATE, 0, win32_window.NO_FRAME_REPAINT
        )

    def test_the_themes_caption_drawing_never_reaches_the_window(
        self, guard_user32: MagicMock
    ) -> None:
        win32_window.guard_against_native_caption(HIGH_HWND)
        (guard,) = win32_window._caption_guards

        assert guard._on_message(HIGH_HWND, win32_window.WM_NCUAHDRAWCAPTION, 1, 2) == 0
        guard_user32.CallWindowProcW.assert_not_called()

    def test_another_message_reaches_the_window_unchanged(self, guard_user32: MagicMock) -> None:
        win32_window.guard_against_native_caption(HIGH_HWND)
        (guard,) = win32_window._caption_guards

        guard._on_message(HIGH_HWND, OTHER_MESSAGE, 1, 2)

        guard_user32.CallWindowProcW.assert_called_once_with(
            NEXT_PROC, HIGH_HWND, OTHER_MESSAGE, 1, 2
        )

    def test_a_window_that_refuses_the_guard_is_left_and_it_says_so(
        self, guard_user32: MagicMock, loguru_sink: list[str]
    ) -> None:
        guard_user32.SetWindowLongPtrW.return_value = None

        assert not win32_window.guard_against_native_caption(HIGH_HWND)

        assert win32_window._caption_guards == []
        assert any("Could not guard the window" in s for s in loguru_sink)


class TestCaptionGuardWiring:
    """How the guard is put in: each call typed, its callback typed and handed over."""

    def test_user32_is_loaded_with_its_last_error_kept(self, guard_user32: MagicMock) -> None:
        with patch.object(ctypes, "WinDLL", create=True, return_value=guard_user32) as win_dll:
            win32_window.CaptionGuard(HIGH_HWND)

        win_dll.assert_called_once_with("user32", use_last_error=True)

    def test_the_calls_are_typed_so_a_64_bit_handle_and_procedure_go_whole(
        self, guard_user32: MagicMock
    ) -> None:
        win32_window.CaptionGuard(HIGH_HWND)

        call_proc, set_proc = guard_user32.CallWindowProcW, guard_user32.SetWindowLongPtrW
        assert call_proc.argtypes == [
            ctypes.c_void_p,
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        assert call_proc.restype is wintypes.LPARAM
        assert set_proc.argtypes == [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        assert set_proc.restype is ctypes.c_void_p

    def test_the_window_is_handed_the_guards_own_callback(self, guard_user32: MagicMock) -> None:
        """A window procedure's type, wrapping `_on_message`, given as the window's procedure."""
        made: dict[str, tuple[Any, ...]] = {}

        def callback_type(*types: Any) -> Callable[[Any], tuple[str, Any]]:  # noqa: ANN401
            made["types"] = types
            return lambda function: ("callback", function)

        cast = MagicMock(return_value=MagicMock(value=0xC0DE))
        with (
            patch.object(ctypes, "WINFUNCTYPE", create=True, new=callback_type),
            patch.object(ctypes, "cast", cast),
        ):
            guard = win32_window.CaptionGuard(HIGH_HWND)

        assert made["types"] == (
            wintypes.LPARAM,
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )
        assert guard._wndproc == ("callback", guard._on_message)
        cast.assert_called_once_with(guard._wndproc, ctypes.c_void_p)
        guard_user32.SetWindowLongPtrW.assert_called_once_with(HIGH_HWND, -4, 0xC0DE)

    def test_a_window_that_refuses_the_guard_is_named(self, guard_user32: MagicMock) -> None:
        guard_user32.SetWindowLongPtrW.return_value = None

        with pytest.raises(
            OSError, match="SetWindowLongPtrW refused window 0x100000010 a new procedure"
        ):
            win32_window.CaptionGuard(HIGH_HWND)


HELD = (150, 120, 700, 500)  # left, top, width, height
ASKED = (142, 89, 716, 539)  # where SDL's fullscreen exit asks for: a frame too big


def _window_pos(flags: int = 0) -> win32_window.WINDOWPOS:
    window_pos = win32_window.WINDOWPOS()
    window_pos.x, window_pos.y, window_pos.cx, window_pos.cy = ASKED
    window_pos.flags = flags
    return window_pos


def _rect_of(window_pos: win32_window.WINDOWPOS) -> tuple[int, int, int, int]:
    return window_pos.x, window_pos.y, window_pos.cx, window_pos.cy


class TestPutAtHeldRect:
    def test_a_move_and_resize_goes_to_the_held_rectangle(self) -> None:
        window_pos = _window_pos()
        win32_window.put_at_held_rect(window_pos, HELD)
        assert _rect_of(window_pos) == HELD

    def test_a_move_that_keeps_the_size_keeps_it(self) -> None:
        window_pos = _window_pos(win32_window.SWP_NOSIZE)
        win32_window.put_at_held_rect(window_pos, HELD)
        assert _rect_of(window_pos) == (*HELD[:2], *ASKED[2:])

    def test_a_resize_that_keeps_the_position_keeps_it(self) -> None:
        window_pos = _window_pos(win32_window.SWP_NOMOVE)
        win32_window.put_at_held_rect(window_pos, HELD)
        assert _rect_of(window_pos) == (*ASKED[:2], *HELD[2:])


class TestHeldRect:
    """A guard holding its window at a rectangle, through moves the app does not make."""

    @staticmethod
    def _changing(guard: win32_window.CaptionGuard) -> tuple[int, int, int, int]:
        """Send the guard a move to `ASKED`; return where the window is then to go."""
        window_pos = _window_pos()
        guard._on_message(
            HIGH_HWND, win32_window.WM_WINDOWPOSCHANGING, 0, ctypes.addressof(window_pos)
        )
        return _rect_of(window_pos)

    def test_with_nothing_held_the_window_goes_where_it_is_sent(
        self, guard: win32_window.CaptionGuard
    ) -> None:
        assert self._changing(guard) == ASKED

    def test_a_held_window_goes_to_its_rectangle_and_the_move_still_goes_on(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        assert win32_window.hold_window_rect(HIGH_HWND, HELD)

        assert self._changing(guard) == HELD
        guard_user32.CallWindowProcW.assert_called_once()  # the window is still told

    def test_a_held_window_is_not_asked_to_paint_its_frame(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        """Passed on during a fullscreen exit, it paints the old unthemed caption."""
        win32_window.hold_window_rect(HIGH_HWND, HELD)

        assert guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0) == 0

        guard_user32.CallWindowProcW.assert_not_called()

    def test_a_window_not_held_paints_its_frame_as_ever(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        win32_window.hold_window_rect(HIGH_HWND, HELD)
        win32_window.release_window_rect(HIGH_HWND)
        guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)

        assert guard_user32.CallWindowProcW.call_count == 2  # noqa: PLR2004

    def test_a_quiet_window_is_not_asked_to_paint_its_frame_and_goes_where_it_is_sent(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock, loguru_sink: list[str]
    ) -> None:
        """Going fullscreen: nothing is held, but the caption must not flash."""
        quiet = win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        assert quiet

        assert guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0) == 0
        guard_user32.CallWindowProcW.assert_not_called()
        assert self._changing(guard) == ASKED

        win32_window.end_window_frame_quiet(HIGH_HWND, quiet)

        lines = [s for s in loguru_sink if "Frame messages while the window's frame" in s]
        assert len(lines) == 1
        assert "WM_NCPAINT" in lines[0]
        guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        assert guard_user32.CallWindowProcW.call_count == 2  # noqa: PLR2004

    def test_a_quiet_ends_by_itself_when_its_time_is_up(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        with patch.object(win32_window.time, "monotonic", return_value=100.0):
            win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        with patch.object(win32_window.time, "monotonic", return_value=100.6):
            guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)

        guard_user32.CallWindowProcW.assert_called_once()

    def test_ending_a_quiet_leaves_a_hold_begun_since_alone(
        self, guard: win32_window.CaptionGuard, loguru_sink: list[str]
    ) -> None:
        """Fullscreen and straight back: the entry's late end must not end the exit's hold."""
        quiet = win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        win32_window.hold_window_rect(HIGH_HWND, HELD)

        win32_window.end_window_frame_quiet(HIGH_HWND, quiet)

        assert self._changing(guard) == HELD
        assert guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0) == 0
        assert not any("Frame messages" in s for s in loguru_sink)

    def test_the_late_end_of_one_quiet_leaves_a_quiet_begun_since_alone(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock, loguru_sink: list[str]
    ) -> None:
        """Fullscreen, back, and fullscreen again inside the first quiet's half second.

        The first entry's end came due in the middle of the second's quiet and ended
        it, and the caption could flash for the rest of that transition.
        """
        first = win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        win32_window.hold_window_rect(HIGH_HWND, HELD)  # the exit between them
        win32_window.release_window_rect(HIGH_HWND)
        second = win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        # Numbered from 1, each its own (the hold between took 2): 0 is the answer for a
        # window with no guard.
        assert (first, second) == (1, 3)

        win32_window.end_window_frame_quiet(HIGH_HWND, first)

        assert guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0) == 0
        guard_user32.CallWindowProcW.assert_not_called()
        assert not any("frame was quiet" in s for s in loguru_sink)

        win32_window.end_window_frame_quiet(HIGH_HWND, second)

        guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        guard_user32.CallWindowProcW.assert_called_once()
        assert any("frame was quiet: +" in s and "WM_NCPAINT" in s for s in loguru_sink)

    def test_a_window_with_no_guard_is_not_quieted(self, guard_user32: MagicMock) -> None:
        assert guard_user32 is not None
        assert win32_window.quiet_window_frame(HIGH_HWND, 0.5) == 0
        win32_window.end_window_frame_quiet(HIGH_HWND, 0)  # and nothing to end

    def test_letting_go_logs_the_frame_messages_the_held_window_had(
        self, guard: win32_window.CaptionGuard, loguru_sink: list[str]
    ) -> None:
        """What a log has to say whether the desktop painted its caption during an exit."""
        guard._on_message(HIGH_HWND, 0x0085, 0, 0)  # before the hold: not kept
        win32_window.hold_window_rect(HIGH_HWND, HELD)
        guard._on_message(HIGH_HWND, 0x0085, 0, 0)
        guard._on_message(HIGH_HWND, OTHER_MESSAGE, 0, 0)
        guard._on_message(HIGH_HWND, win32_window.WM_NCUAHDRAWCAPTION, 0, 0)

        win32_window.release_window_rect(HIGH_HWND)
        win32_window.release_window_rect(HIGH_HWND)  # nothing new: no second line

        lines = [s for s in loguru_sink if "Frame messages while the window was held" in s]
        assert len(lines) == 1
        assert "WM_NCPAINT, +" in lines[0]
        assert lines[0].count("WM_NCPAINT") == 1
        assert "WM_NCUAHDRAWCAPTION." in lines[0]
        assert "None" not in lines[0]  # the other message has no name, and is not kept

    def test_once_let_go_the_window_goes_where_it_is_sent(
        self, guard: win32_window.CaptionGuard
    ) -> None:
        win32_window.hold_window_rect(HIGH_HWND, HELD)
        win32_window.release_window_rect(HIGH_HWND)

        assert self._changing(guard) == ASKED

    def test_a_rectangle_nobody_let_go_is_dropped_in_a_couple_of_seconds(
        self, guard: win32_window.CaptionGuard
    ) -> None:
        """A forgotten hold would pin the window where it was for good."""
        with patch.object(win32_window.time, "monotonic", return_value=100.0):
            win32_window.hold_window_rect(HIGH_HWND, HELD)
        with patch.object(win32_window.time, "monotonic", return_value=103.0):
            assert self._changing(guard) == ASKED
        assert self._changing(guard) == ASKED  # and it stays dropped

    def test_a_quiet_still_holds_at_its_last_moment(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        with patch.object(win32_window.time, "monotonic", return_value=100.0):
            win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        with patch.object(win32_window.time, "monotonic", return_value=100.5):
            assert guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0) == 0

        guard_user32.CallWindowProcW.assert_not_called()

    def test_a_rectangle_still_holds_at_its_last_moment(
        self, guard: win32_window.CaptionGuard
    ) -> None:
        with patch.object(win32_window.time, "monotonic", return_value=100.0):
            win32_window.hold_window_rect(HIGH_HWND, HELD)
        with patch.object(
            win32_window.time, "monotonic", return_value=100.0 + win32_window._HELD_RECT_SECONDS
        ):
            assert self._changing(guard) == HELD

    def test_each_frame_message_is_logged_with_its_time_into_the_quiet(
        self, guard: win32_window.CaptionGuard, loguru_sink: list[str]
    ) -> None:
        with patch.object(win32_window.time, "monotonic", return_value=100.0):
            quiet = win32_window.quiet_window_frame(HIGH_HWND, 2.0)
        with patch.object(win32_window.time, "monotonic", return_value=101.5):
            guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        win32_window.end_window_frame_quiet(HIGH_HWND, quiet)

        assert any(s.endswith("quiet: +1500ms WM_NCPAINT.") for s in loguru_sink)

    def test_a_quiet_keeps_no_more_frame_messages_than_its_cap(
        self, guard: win32_window.CaptionGuard, loguru_sink: list[str]
    ) -> None:
        """A desktop that floods the window with paints must not grow the log without end."""
        cap = win32_window._MAX_FRAME_MESSAGES_LOGGED
        quiet = win32_window.quiet_window_frame(HIGH_HWND, 60.0)
        for _ in range(cap + 1):
            guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        win32_window.end_window_frame_quiet(HIGH_HWND, quiet)

        (line,) = [s for s in loguru_sink if "Frame messages while" in s]
        assert line.count("WM_NCPAINT") == cap

    def test_a_quiet_with_nothing_ever_held_logs_its_messages(
        self, guard: win32_window.CaptionGuard, loguru_sink: list[str]
    ) -> None:
        """Going fullscreen first thing: no window move has come in yet."""
        quiet = win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        win32_window.end_window_frame_quiet(HIGH_HWND, quiet)

        assert any("Frame messages while the window's frame was quiet" in s for s in loguru_sink)

    def test_a_quiet_after_a_dropped_rectangle_logs_its_messages(
        self, guard: win32_window.CaptionGuard, loguru_sink: list[str]
    ) -> None:
        """A rectangle dropped by its time is gone: it holds no later quiet open."""
        with patch.object(win32_window.time, "monotonic", return_value=100.0):
            win32_window.hold_window_rect(HIGH_HWND, HELD)
        with patch.object(win32_window.time, "monotonic", return_value=103.0):
            self._changing(guard)
        quiet = win32_window.quiet_window_frame(HIGH_HWND, 0.5)
        guard._on_message(HIGH_HWND, win32_window.WM_NCPAINT, 1, 0)
        win32_window.end_window_frame_quiet(HIGH_HWND, quiet)

        assert any("Frame messages while the window's frame was quiet" in s for s in loguru_sink)

    @pytest.mark.usefixtures("guard")
    def test_a_window_with_no_guard_holds_nothing(self) -> None:
        assert not win32_window.hold_window_rect(HIGH_HWND + 1, HELD)
        win32_window.release_window_rect(HIGH_HWND + 1)  # and letting go is safe


# The app's minimum, and what SDL answers WM_GETMINMAXINFO with: it plus the frame it counts.
CLIENT_MINIMUM = (633, 1000)
SDL_MIN_TRACK = (649, 1039)


def _fill_rect(edges: tuple[int, int, int, int]) -> Callable[[int, win32_window.RECT], int]:
    """Stand in for GetWindowRect or GetClientRect: fill the RECT it is passed."""

    def fill(_hwnd: int, rect: win32_window.RECT) -> int:
        rect.left, rect.top, rect.right, rect.bottom = edges
        return 1

    return fill


class TestReadWindowFrame:
    """The one reading of a window's frame: for its size and for its smallest size."""

    WINDOW = (644, 40, 644 + 649, 40 + 1039)
    CLIENT = (0, 0, 633, 1000)

    def test_the_frame_is_what_the_window_has_over_its_drawable_area(self) -> None:
        get_window_rect = MagicMock(side_effect=_fill_rect(self.WINDOW))
        get_client_rect = MagicMock(side_effect=_fill_rect(self.CLIENT))

        found = win32_window.read_window_frame(HIGH_HWND, get_window_rect, get_client_rect)

        assert found is not None
        window_rect, frame = found
        assert window_rect.edges == self.WINDOW
        assert frame == (16, 39)
        assert get_window_rect.call_args.args[0] == HIGH_HWND
        assert get_client_rect.call_args.args[0] == HIGH_HWND

    def test_under_the_custom_titlebar_there_is_no_frame(self) -> None:
        found = win32_window.read_window_frame(
            HIGH_HWND, _fill_rect((644, 40, 644 + 633, 40 + 1000)), _fill_rect(self.CLIENT)
        )

        assert found is not None
        assert found[1] == (0, 0)

    @pytest.mark.parametrize("unreadable", [0, 1], ids=["window", "client"])
    def test_a_rectangle_that_cannot_be_read_gives_no_frame_at_all(self, unreadable: int) -> None:
        """A failed read fills nothing in, or leaves the other's rectangle: not a frame."""
        readers = [_fill_rect(self.WINDOW), _fill_rect(self.CLIENT)]
        fill = readers[unreadable]
        readers[unreadable] = lambda hwnd, rect: fill(hwnd, rect) * 0

        assert win32_window.read_window_frame(HIGH_HWND, *readers) is None


class TestHoldToClientMinimum:
    def test_the_smallest_size_is_the_minimum_plus_the_frame_the_window_has(self) -> None:
        info = win32_window.MINMAXINFO()
        info.ptMinTrackSize.x, info.ptMinTrackSize.y = SDL_MIN_TRACK

        win32_window.hold_to_client_minimum(info, CLIENT_MINIMUM, (20, 45))

        assert (info.ptMinTrackSize.x, info.ptMinTrackSize.y) == (653, 1045)

    def test_under_the_custom_titlebar_it_is_the_minimum_itself(self) -> None:
        info = win32_window.MINMAXINFO()
        info.ptMinTrackSize.x, info.ptMinTrackSize.y = SDL_MIN_TRACK

        win32_window.hold_to_client_minimum(info, CLIENT_MINIMUM, (0, 0))

        assert (info.ptMinTrackSize.x, info.ptMinTrackSize.y) == CLIENT_MINIMUM


class TestClientMinimum:
    """A guard answering WM_GETMINMAXINFO with the app's minimum, not SDL's."""

    @staticmethod
    def _sdl_answers(guard_user32: MagicMock) -> None:
        """Have the window's own procedure (SDL's) answer with its minimum."""

        def answer(_proc: int, _hwnd: int, msg: int, _wparam: int, lparam: int) -> int:
            if msg == win32_window.WM_GETMINMAXINFO:
                info = win32_window.MINMAXINFO.from_address(lparam)
                info.ptMinTrackSize.x, info.ptMinTrackSize.y = SDL_MIN_TRACK
            return 0

        guard_user32.CallWindowProcW.side_effect = answer

    @staticmethod
    def _min_track_asked(guard: win32_window.CaptionGuard) -> tuple[int, int]:
        info = win32_window.MINMAXINFO()
        guard._on_message(HIGH_HWND, win32_window.WM_GETMINMAXINFO, 0, ctypes.addressof(info))
        return info.ptMinTrackSize.x, info.ptMinTrackSize.y

    def test_with_no_minimum_given_the_answer_of_sdl_stands(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        self._sdl_answers(guard_user32)
        assert self._min_track_asked(guard) == SDL_MIN_TRACK

    def test_under_the_custom_titlebar_the_window_may_go_down_to_the_minimum(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        """SDL's answer held the window the frame bigger: 649x1039, on Windows (2026-11-27)."""
        self._sdl_answers(guard_user32)
        guard_user32.GetWindowRect.side_effect = _fill_rect((644, 40, 644 + 633, 40 + 1000))
        guard_user32.GetClientRect.side_effect = _fill_rect((0, 0, 633, 1000))
        assert win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)

        assert self._min_track_asked(guard) == CLIENT_MINIMUM

    def test_with_the_desktops_titlebar_the_frame_is_added(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        """The frame is the window's own, read now: here thicker than the one SDL counts."""
        self._sdl_answers(guard_user32)
        guard_user32.GetWindowRect.side_effect = _fill_rect((644, 40, 644 + 653, 40 + 1045))
        guard_user32.GetClientRect.side_effect = _fill_rect((0, 0, 633, 1000))
        win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)

        assert self._min_track_asked(guard) == (653, 1045)

    @pytest.mark.parametrize("unreadable", ["GetWindowRect", "GetClientRect"])
    def test_a_window_whose_rectangles_cannot_be_read_counts_no_frame(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock, unreadable: str
    ) -> None:
        """Either read failing: what the calls filled in, or left over, is not a frame."""
        self._sdl_answers(guard_user32)
        guard_user32.GetWindowRect.side_effect = _fill_rect((644, 40, 644 + 649, 40 + 1039))
        guard_user32.GetClientRect.side_effect = _fill_rect((0, 0, 633, 1000))
        fill = getattr(guard_user32, unreadable).side_effect
        getattr(guard_user32, unreadable).side_effect = lambda *args: fill(*args) * 0
        win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)

        assert self._min_track_asked(guard) == CLIENT_MINIMUM

    def test_the_frame_is_read_from_the_window_that_was_asked(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        self._sdl_answers(guard_user32)
        win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)

        self._min_track_asked(guard)

        assert guard_user32.GetWindowRect.call_args.args[0] == HIGH_HWND
        assert guard_user32.GetClientRect.call_args.args[0] == HIGH_HWND

    def test_the_answer_of_the_window_is_still_what_is_returned(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        guard_user32.CallWindowProcW.return_value = 7
        win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)
        info = win32_window.MINMAXINFO()

        result = guard._on_message(
            HIGH_HWND, win32_window.WM_GETMINMAXINFO, 0, ctypes.addressof(info)
        )

        assert result == 7  # noqa: PLR2004

    def test_a_question_with_nowhere_to_answer_is_left_alone(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        """A null lParam is no MINMAXINFO: writing through it would stop the app."""
        guard_user32.CallWindowProcW.return_value = 0
        win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)

        # Stood in for: the real one, wrongly called, would write through address 0.
        with patch.object(win32_window, "hold_to_client_minimum") as hold:
            assert guard._on_message(HIGH_HWND, win32_window.WM_GETMINMAXINFO, 0, 0) == 0

        hold.assert_not_called()

    def test_another_message_is_left_as_the_window_answered_it(
        self, guard: win32_window.CaptionGuard, guard_user32: MagicMock
    ) -> None:
        guard_user32.CallWindowProcW.return_value = 7
        win32_window.set_window_client_minimum(HIGH_HWND, *CLIENT_MINIMUM)

        assert guard._on_message(HIGH_HWND, OTHER_MESSAGE, 1, 2) == 7  # noqa: PLR2004
        guard_user32.GetWindowRect.assert_not_called()

    @pytest.mark.usefixtures("guard")
    def test_a_window_with_no_guard_keeps_the_minimum_of_sdl(self) -> None:
        assert not win32_window.set_window_client_minimum(HIGH_HWND + 1, *CLIENT_MINIMUM)


def test_the_touch_points_are_asked_of_a_fresh_user32() -> None:
    user32 = MagicMock()
    touch_points = 10
    user32.GetSystemMetrics.return_value = touch_points
    with patch.object(win32_window, "_load_user32", return_value=user32):
        assert win32_window.windows_touch_points() == touch_points

    user32.GetSystemMetrics.assert_called_once_with(95)  # SM_MAXIMUMTOUCHES

# ruff: noqa: SLF001
"""The app's edges no GUI run reaches: failures, refusals and the rarer settings.

Each runs on a stand-in for the app, or calls a module function directly, with
the window and Kivy's clock stood in for; no Kivy app is booted.
"""

from __future__ import annotations

import signal
import sys
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, patch

import barks_reader.ui.barks_reader_app as app_module
import pytest
from barks_reader.core import log_markers
from barks_reader.core.main_layout import MainLayoutMode
from barks_reader.core.platform_info import Platform
from barks_reader.core.popup_gallery import POPUP_GALLERY_ENV_VAR
from barks_reader.ui import popup_gallery
from barks_reader.ui.barks_reader_app import BarksReaderApp
from barks_reader.ui.popup_frame import PopupFrame
from kivy.uix.modalview import ModalView

if TYPE_CHECKING:
    from collections.abc import Iterator


def _app(**attrs: object) -> Any:  # noqa: ANN401
    return cast("Any", SimpleNamespace(**attrs))


def test_the_layout_mode_reaches_every_full_window_screen() -> None:
    """The comic reader opens two-up, the document reader pairs, the bars widen."""
    app = _app(
        _main_screen=MagicMock(),
        _comic_reader_screen=MagicMock(),
        _document_reader_screen=MagicMock(),
        _wiki_reader_screen=MagicMock(),
        _corpus_stats_screen=MagicMock(),
        _atlas_screen=MagicMock(),
        _ledger_screen=MagicMock(),
        _quotes_screen=MagicMock(),
        _sound_effects_screen=MagicMock(),
        _characters_screen=MagicMock(),
        _signs_screen=MagicMock(),
        _splashes_screen=MagicMock(),
        _silhouettes_screen=MagicMock(),
        _irregular_panels_screen=MagicMock(),
    )
    BarksReaderApp._set_layout_mode(app, MainLayoutMode.SPREAD)
    app._main_screen.set_layout_mode.assert_called_once_with(MainLayoutMode.SPREAD)
    assert app._comic_reader_screen.layout_mode == "spread"
    assert app._document_reader_screen.layout_mode == "spread"
    assert app._wiki_reader_screen.layout_mode == "spread"
    assert app._corpus_stats_screen.layout_mode == "spread"
    assert app._atlas_screen.layout_mode == "spread"
    assert app._ledger_screen.layout_mode == "spread"
    assert app._quotes_screen.layout_mode == "spread"
    assert app._sound_effects_screen.layout_mode == "spread"
    assert app._characters_screen.layout_mode == "spread"
    assert app._signs_screen.layout_mode == "spread"
    assert app._splashes_screen.layout_mode == "spread"
    assert app._silhouettes_screen.layout_mode == "spread"
    assert app._irregular_panels_screen.layout_mode == "spread"


def test_settings_before_any_window_is_refused() -> None:
    with pytest.raises(RuntimeError, match="you cannot open settings yet"):
        BarksReaderApp.display_settings(_app(_app_window=None), MagicMock())


_HWND = 0x1_0000_0010


class TestCustomTitleBar:
    def _set(
        self, *, allowed: bool, platform: Platform = Platform.LINUX, hwnd: int = _HWND
    ) -> MagicMock:
        with (
            patch.object(app_module, "Window") as window,
            patch.object(app_module, "PLATFORM", platform),
            patch.object(app_module, "find_app_hwnd", return_value=hwnd),
            patch.object(app_module, "guard_against_native_caption") as guard,
        ):
            window.set_custom_titlebar.return_value = allowed
            window.guard = guard
            BarksReaderApp._set_custom_title_bar(_app(_main_screen=MagicMock()))
        return window

    def test_on_windows_the_window_is_guarded_against_the_desktops_caption(self) -> None:
        """Windows paints the caption it no longer shows when the focus changes."""
        self._set(allowed=True, platform=Platform.WIN).guard.assert_called_once_with(_HWND)

    def test_a_window_that_cannot_be_found_is_said_so_not_guarded(
        self, loguru_sink: list[str]
    ) -> None:
        """Handle 0 went to the guard, and the log blamed Windows for refusing window 0x0."""
        window = self._set(allowed=True, platform=Platform.WIN, hwnd=0)

        window.guard.assert_not_called()
        assert "Window: none found to guard against the desktop's caption." in loguru_sink

    def test_elsewhere_there_is_no_caption_to_guard_against(self) -> None:
        self._set(allowed=True, platform=Platform.MACOS_ARM64).guard.assert_not_called()

    def test_a_window_that_kept_the_system_bar_is_not_guarded(self) -> None:
        self._set(allowed=False, platform=Platform.WIN).guard.assert_not_called()

    def test_where_the_system_allows_it_the_bar_drags_the_window(
        self, loguru_sink: list[str]
    ) -> None:
        window = self._set(allowed=True)
        assert window.custom_titlebar is True
        assert "Window: setting custom titlebar successful" in loguru_sink

    def test_where_it_does_not_the_system_bar_stays_and_it_says_so(
        self, loguru_sink: list[str]
    ) -> None:
        self._set(allowed=False)
        assert "Window: setting custom titlebar not allowed on this system." in loguru_sink


def test_the_app_config_holds_the_settings_and_no_window_geometry() -> None:
    """The window comes from main.py, through Kivy's own config rather than this one."""
    reader_settings = MagicMock()
    config = MagicMock()
    BarksReaderApp.build_config(_app(reader_settings=reader_settings), config)
    reader_settings.build_config.assert_called_once_with(config)
    config.setdefaults.assert_not_called()


class TestFinalizeWindowSetup:
    @pytest.fixture
    def app(self) -> Any:  # noqa: ANN401
        reader_settings = MagicMock()
        reader_settings.sys_file_paths.get_barks_reader_app_window_icon_path.return_value = Path(
            "/icons/app.png"
        )
        return _app(
            reader_settings=reader_settings,
            _window_geometry=MagicMock(),
            _main_screen=MagicMock(),
            icon=None,
        )

    def _finalize(self, app: Any) -> tuple[MagicMock, MagicMock]:  # noqa: ANN401
        with (
            patch.object(app_module, "Window") as window,
            patch.object(app_module, "Config") as config,
            patch.object(app_module, "Clock") as clock,
            patch.object(app_module, "write_linux_desktop_entry"),
            patch.object(app_module, "force_x11_wm_class"),
        ):
            config.getint.side_effect = lambda _section, key: {"left": 40, "top": 30}[key]
            BarksReaderApp._finalize_window_setup(app)
        return window, clock

    @pytest.mark.parametrize("monitors", [1, 2])
    def test_a_move_and_a_resize_are_followed_however_many_monitors_there_are_at_boot(
        self,
        app: Any,  # noqa: ANN401
        monitors: int,
    ) -> None:
        """One plugged in later has to be followed too."""
        with patch.object(app_module.SCREEN_METRICS, "NUM_MONITORS", monitors):
            window, _ = self._finalize(app)
        window.bind.assert_any_call(on_move=app._window_geometry.on_window_pos_change)
        window.bind.assert_any_call(on_resize=app._window_geometry.on_window_resize)

    def test_full_screen_at_start_when_set_and_shown_after_the_delay(
        self,
        app: Any,  # noqa: ANN401
    ) -> None:
        app.reader_settings.goto_fullscreen_on_app_start = True

        window, clock = self._finalize(app)

        app._main_screen.force_fullscreen.assert_called_once_with()
        assert app.icon == str(Path("/icons/app.png"))
        assert (window.left, window.top) == (40, 30)  # nudged and put back
        assert clock.schedule_once.call_args.args[1] == app_module.WINDOW_SHOW_DELAY

    def test_not_full_screen_when_not_set(self, app: Any) -> None:  # noqa: ANN401
        app.reader_settings.goto_fullscreen_on_app_start = False
        self._finalize(app)
        app._main_screen.force_fullscreen.assert_not_called()

    def test_once_shown_a_too_small_screen_is_warned_of(self, app: Any) -> None:  # noqa: ANN401
        app._window_geometry.current_monitor.width_pixels = 1366
        app._window_geometry.current_monitor.height_pixels = 768
        _, clock = self._finalize(app)
        show_the_window = clock.schedule_once.call_args.args[0]

        with (
            patch.object(app_module, "_show_main_window") as show,
            patch.object(app_module, "gather_system_info") as gather,
            patch.object(app_module, "log_system_info") as log_info,
        ):
            show_the_window(0.0)

        show.assert_called_once_with(app_module.Window, app._window_geometry)
        # The machine's properties are logged once there is a window and its OpenGL to ask.
        gather.assert_called_once_with(app.reader_settings)
        log_info.assert_called_once_with(gather.return_value)
        app._main_screen.warn_if_screen_too_small.assert_called_once_with(1366, 768)


class TestThePopupGalleryIsImportedOnlyWhenAskedFor:
    """A table of the gallery's out of step with the popups must not stop the app's boot."""

    def test_unasked_its_module_is_not_imported(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv(POPUP_GALLERY_ENV_VAR, raising=False)
        # None in sys.modules makes an import of the module raise.
        with patch.dict(sys.modules, {popup_gallery.__name__: None}):
            app_module._install_popup_gallery(_app())

    def test_asked_for_it_is_installed(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(POPUP_GALLERY_ENV_VAR, "live")
        app = _app()
        with patch.object(popup_gallery, "install_popup_gallery_service") as install:
            app_module._install_popup_gallery(app)
        install.assert_called_once_with(app)


class TestAltEscapeDismissesTheTopPopup:
    ALT_KEY = 113

    def _press(self, children: list[object], key: int = ALT_KEY) -> bool:
        with (
            patch.object(app_module, "get_alt_escape_key", return_value=self.ALT_KEY),
            patch.object(app_module, "Window") as window,
        ):
            window.children = children
            return app_module._dismiss_top_popup_on_alt_escape(None, key, 0, "", [])

    @staticmethod
    def _popup(*, auto_dismiss: bool) -> MagicMock:
        popup = MagicMock(spec=ModalView)
        popup.auto_dismiss = auto_dismiss
        return popup

    def test_the_top_popup_is_closed_not_one_beneath_it(self) -> None:
        top = self._popup(auto_dismiss=True)
        beneath = self._popup(auto_dismiss=True)

        assert self._press([object(), top, beneath]) is True

        top.dismiss.assert_called_once_with()
        beneath.dismiss.assert_not_called()

    def test_a_top_popup_that_stays_up_keeps_one_beneath_it_from_closing(self) -> None:
        top = self._popup(auto_dismiss=False)
        beneath = self._popup(auto_dismiss=True)

        assert self._press([top, beneath]) is False

        beneath.dismiss.assert_not_called()

    def test_a_popup_frame_is_left_to_answer_the_key_itself(self) -> None:
        """What a frame passes on is a letter typed into its text box: not a request to close."""
        frame = MagicMock(spec=PopupFrame)
        frame.auto_dismiss = True

        assert self._press([frame]) is False

        frame.dismiss.assert_not_called()

    def test_with_no_alternate_key_set_the_key_is_left_alone(self) -> None:
        popup = self._popup(auto_dismiss=True)
        with patch.object(app_module, "get_alt_escape_key", return_value=0):
            assert app_module._dismiss_top_popup_on_alt_escape(None, 0, 0, "", []) is False
        popup.dismiss.assert_not_called()

    def test_with_no_such_popup_the_key_is_left_alone(self) -> None:
        assert self._press([object(), self._popup(auto_dismiss=False)]) is False

    def test_another_key_is_left_alone(self) -> None:
        popup = self._popup(auto_dismiss=True)
        assert self._press([popup], key=self.ALT_KEY + 1) is False
        popup.dismiss.assert_not_called()


class TestAppFailure:
    def test_an_uncaught_error_shows_the_apps_error_popup(self) -> None:
        config_info = MagicMock()
        error = ValueError("boom")
        with patch.object(app_module, "handle_app_fail_with_traceback") as fail:
            app_module._handle_app_exception(config_info, ValueError, error, None)

        args = fail.call_args
        assert args.args == ("app", "Barks Reader", ValueError, error, None)
        assert args.kwargs == {
            "log_path": str(config_info.app_log_path),
            "log_the_error": False,
            "background_image_file": config_info.error_background_path,
        }

    def test_a_clean_run_runs_the_app_and_reports_the_final_window(
        self, loguru_sink: list[str]
    ) -> None:
        config_info = MagicMock()
        with (
            patch.object(app_module, "log_screen_metrics"),
            patch.object(app_module, "ComicsDatabase") as database,
            patch.object(app_module, "Config") as config,
            patch.object(app_module, "BarksReaderApp") as app_class,
            patch.object(app_module, "_handle_app_exception") as handle,
            patch.object(app_module, "Window"),
        ):
            config.getint.return_value = 0
            app_module.reader_main(config_info)

        database.assert_called_once_with(for_building_comics=False)
        app_class.assert_called_once_with(config_info, database.return_value)
        app_class.return_value.run.assert_called_once_with()
        handle.assert_not_called()
        assert any(line.startswith("Final window size = ") for line in loguru_sink)

    def test_an_error_while_running_is_logged_and_handled(self, loguru_sink: list[str]) -> None:
        config_info = MagicMock()
        with (
            patch.object(app_module, "log_screen_metrics", side_effect=RuntimeError("no screen")),
            patch.object(app_module, "_handle_app_exception") as handle,
            patch.object(app_module, "Window"),
        ):
            app_module.reader_main(config_info)

        handled_config, exc_type, exc_value, _ = handle.call_args.args
        assert handled_config is config_info
        assert exc_type is RuntimeError
        assert str(exc_value) == "no screen"
        assert any(
            line.startswith("There's been a program error - the Barks reader app is terminating")
            for line in loguru_sink
        )

    def test_with_no_window_the_failure_ends_without_a_second_traceback(
        self, loguru_sink: list[str]
    ) -> None:
        with (
            patch.object(app_module, "log_screen_metrics", side_effect=RuntimeError("no screen")),
            patch.object(app_module, "_handle_app_exception") as handle,
            patch.object(app_module, "Window", None),
        ):
            app_module.reader_main(MagicMock())

        handle.assert_called_once()
        assert not any(line.startswith("Final window size") for line in loguru_sink)

    def test_an_interrupt_is_the_app_s_to_handle_only_while_it_runs(self) -> None:
        found = signal.getsignal(signal.SIGINT)
        while_running: list[object] = []
        with (
            patch.object(app_module, "log_screen_metrics"),
            patch.object(app_module, "ComicsDatabase"),
            patch.object(app_module, "Config") as config,
            patch.object(app_module, "BarksReaderApp") as app_class,
            patch.object(app_module, "Window"),
        ):
            config.getint.return_value = 0
            app_class.return_value.run.side_effect = lambda: while_running.append(
                signal.getsignal(signal.SIGINT)
            )
            app_module.reader_main(MagicMock())

        assert len(while_running) == 1
        assert while_running[0] is not found
        assert callable(while_running[0])
        assert signal.getsignal(signal.SIGINT) is found


class TestAnInterruptWhileRunning:
    """An interrupt signal closes the app as a confirmed quit does; a second is Python's own."""

    @pytest.fixture(autouse=True)
    def _the_handler_found_is_left(self) -> Iterator[None]:
        found = signal.getsignal(signal.SIGINT)
        yield
        signal.signal(signal.SIGINT, found)

    @staticmethod
    def _interrupt() -> None:
        handler = signal.getsignal(signal.SIGINT)
        assert callable(handler)
        handler(signal.SIGINT, None)

    def test_the_close_is_scheduled_and_logged_only_when_it_runs(
        self, loguru_sink: list[str]
    ) -> None:
        kivy_app = MagicMock()
        with (
            patch.object(app_module, "Clock") as clock,
            app_module._an_interrupt_closes(kivy_app),
        ):
            self._interrupt()

            # Not from the handler: it runs between any two instructions, the log's too.
            kivy_app.close_app.assert_not_called()
            assert loguru_sink == []
            close, delay = clock.schedule_once.call_args.args
            assert delay == 0
            close(0.0)

        kivy_app.close_app.assert_called_once_with()
        assert loguru_sink == [log_markers.INTERRUPT_CLOSING]

    def test_a_second_interrupt_is_python_s_own(self) -> None:
        with patch.object(app_module, "Clock"), app_module._an_interrupt_closes(MagicMock()):
            self._interrupt()

            assert signal.getsignal(signal.SIGINT) is signal.default_int_handler

    @pytest.mark.parametrize("the_run_fails", [False, True])
    def test_the_handler_found_is_put_back_when_the_run_ends(self, the_run_fails: bool) -> None:
        def found(_signal_number: int, _frame: object) -> None:
            """Stand in for whatever handled the signal before the app ran."""

        signal.signal(signal.SIGINT, found)

        def run() -> None:
            with app_module._an_interrupt_closes(MagicMock()):
                assert signal.getsignal(signal.SIGINT) is not found
                if the_run_fails:
                    raise RuntimeError

        if the_run_fails:
            with pytest.raises(RuntimeError):
                run()
        else:
            run()

        assert signal.getsignal(signal.SIGINT) is found


class TestOnStop:
    """Closing saves the main screen's and the wiki's state, whichever of them exists."""

    @pytest.mark.parametrize("has_main", [False, True])
    @pytest.mark.parametrize("has_wiki", [False, True])
    def test_whatever_screens_were_built_are_saved_once(
        self, has_main: bool, has_wiki: bool
    ) -> None:
        main = MagicMock() if has_main else None
        wiki = MagicMock() if has_wiki else None
        app = _app(
            _on_stop_done=False,
            _window_geometry=MagicMock(),
            _main_screen=main,
            _wiki_reader_screen=wiki,
        )
        BarksReaderApp.on_stop(app)
        BarksReaderApp.on_stop(app)

        app._window_geometry.stop_polling.assert_called_once_with()
        if main is not None:
            main.app_closing.assert_called_once_with()
        if wiki is not None:
            wiki.save_session.assert_called_once_with()

    def test_a_failed_save_does_not_cost_the_one_after_it(self, loguru_sink: list[str]) -> None:
        main = MagicMock()
        main.app_closing.side_effect = OSError("disk full")
        wiki = MagicMock()
        app = _app(
            _on_stop_done=False,
            _window_geometry=MagicMock(),
            _main_screen=main,
            _wiki_reader_screen=wiki,
        )

        BarksReaderApp.on_stop(app)

        wiki.save_session.assert_called_once_with()
        assert any(line.startswith("Could not save the main screen state") for line in loguru_sink)


def test_build_hands_the_window_managers_sizing_and_moving_to_the_geometry_helper() -> None:
    """Left out, the helper sizes and moves through Kivy: on Windows, the frame bigger.

    Nothing else fails then: only a Windows run on a 1920x1080 screen showed the
    window come up taller than the screen (2026-11-27).
    """
    app = MagicMock()
    with (
        patch.object(app_module, "Builder"),
        patch.object(app_module, "Window"),
    ):
        BarksReaderApp.build(app)

    manager = app._window_manager
    app._window_geometry.set_main_screen_callbacks.assert_called_once_with(
        update_fonts=app._main_screen.update_fonts,
        layout_mode_changed=app._set_layout_mode,
        reshape_saved_window=manager.reshape_saved_window,
        set_window_size=manager.set_window_size,
        set_window_minimum_size=manager.set_window_minimum_size,
        move_window=manager.move_window,
    )
    manager.set_on_fullscreen_left.assert_called_once_with(app._window_geometry.on_fullscreen_left)


# Everything _build_screens makes before the wiki screen, stood in for.
_BUILT_BEFORE_THE_WIKI = (
    "UserErrorHandler",
    "FilteredTitleLists",
    "ReaderTreeBuilderEventDispatcher",
    "TreeViewScreen",
    "BottomTitleViewScreen",
    "FunImageViewScreen",
    "MainIndexScreen",
    "SpeechIndexScreen",
    "EntityIndexScreen",
    "StatisticsScreen",
    "HistoryScreen",
    "SearchScreen",
    "WindowManager",
    "ScreenBundle",
    "MainScreen",
    "get_barks_comic_reader_screen",
    "get_document_reader_screen",
)


class TestWikiSessionMigration:
    """At build, a wiki session kept beside the app data is copied into the profile."""

    class _StopBuildError(Exception):
        pass

    def _build_to_the_wiki(self, bundle: Path | None, migrated: Path | None) -> MagicMock:
        app = _app(
            reader_settings=MagicMock(wiki_bundle_dir=bundle),
            font_manager=MagicMock(),
            _reader_screen_manager=MagicMock(),
            _screen_switchers=MagicMock(),
            _comics_database=MagicMock(),
            _config_info=SimpleNamespace(app_config_dir="/profile", app_data_dir="/data"),
            _set_custom_title_bar=MagicMock(),
            _main_screen=None,
            _wiki_search=MagicMock(),
        )
        with ExitStack() as stack:
            for name in _BUILT_BEFORE_THE_WIKI:
                stack.enter_context(patch.object(app_module, name))
            stack.enter_context(patch.object(app_module.Config, "getint", return_value=1000))
            migrate = stack.enter_context(
                patch.object(app_module, "migrate_wiki_session", return_value=migrated)
            )
            stack.enter_context(
                patch.object(app_module, "get_wiki_reader_screen", side_effect=self._StopBuildError)
            )
            with pytest.raises(self._StopBuildError):
                BarksReaderApp._build_screens(app)
        return migrate

    def test_a_session_found_is_copied_and_said(self, loguru_sink: list[str]) -> None:
        migrate = self._build_to_the_wiki(Path("/bundle"), Path("/profile/wiki-session.json"))
        migrate.assert_called_once_with(Path("/data"), Path("/profile"), Path("/bundle"))
        assert (
            f'Copied the wiki session into the profile: "{Path("/profile/wiki-session.json")}".'
            in loguru_sink
        )

    def test_none_found_is_not_said(self, loguru_sink: list[str]) -> None:
        self._build_to_the_wiki(Path("/bundle"), None)
        assert not any("Copied the wiki session" in line for line in loguru_sink)

    def test_with_no_wiki_bundle_nothing_is_looked_for(self) -> None:
        migrate = self._build_to_the_wiki(None, None)
        migrate.assert_not_called()

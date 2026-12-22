"""The GUI suite's harness helpers: pure functions, so they run here without an app.

The harness lives beside the GUI tests (``tests/gui/barks_gui``), outside the
unit tree and not installed, so the paths go in by hand the way the GUI
conftest does. ``gui_driver`` is stdlib-only, so nothing here touches Kivy.
"""

# cspell:ignore getloadavg

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

_TESTS_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _TESTS_DIR.parents[2]
for _path in (_REPO_ROOT / "scripts", _TESTS_DIR / "gui"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import gui_driver as gd  # noqa: E402
from barks_gui import expected, harness, logs, memory, persisted, shots, timings  # noqa: E402
from barks_reader.core import log_markers as markers  # noqa: E402
from barks_reader.core.memory_census import MemoryCensus  # noqa: E402
from barks_reader.core.wiki_integration import wiki_session_path  # noqa: E402
from okf_reader.core.session import load_session_state  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

LIVE_INI = """[Barks Reader]
confirm_quit = 0
Fanta_Dir = /library
goto_fullscreen_on_app_start = 1

[kivy]
log_level = info
"""
# A file's times, years before any run: what copy2 would have carried over.
OLD_TIME = 1_000_000_000.0
DAY_SECS = 24 * 60 * 60


class TestDisplayForWorker:
    @pytest.mark.parametrize(
        ("worker", "base", "want"),
        [
            ("master", ":2", ":2"),
            ("gw0", ":2", ":2"),
            ("gw3", ":2", ":5"),
            ("gw1", ":7", ":8"),
            ("gw1", ":", ":3"),  # a bare colon falls back to the probe's default base
            ("gwX", ":2", ":2"),  # not a numbered worker
        ],
    )
    def test_each_worker_gets_its_own_display(self, worker: str, base: str, want: str) -> None:
        assert harness.display_for_worker(worker, base) == want


class TestArtifactName:
    def test_drops_the_module_path_and_makes_the_rest_a_file_name(self) -> None:
        nodeid = "src/barks-reader/tests/gui/test_x.py::test_a[b c/d]"
        assert harness.artifact_name(nodeid, ".png") == "test_a_b_c_d_.png"

    def test_keeps_a_class_in_the_name(self) -> None:
        assert harness.artifact_name("t.py::TestK::test_a", "-tail.log") == "TestK_test_a-tail.log"

    def test_keeps_a_stem_of_the_longest_length_whole(self) -> None:
        name = "t" * harness.ARTIFACT_STEM_MAX
        assert harness.artifact_name(f"t.py::{name}", ".png") == f"{name}.png"

    def test_cuts_a_long_stem_to_the_longest_length(self) -> None:
        # The case that made a 267-character path on Windows (2026-11-27).
        nodeid = (
            "src/barks-reader/tests/gui/test_indexes.py::"
            "test_a_cross_reference_to_another_page_opens_its_target_in_view"
            "[S-Scrooge. [i]See[/i] Uncle Scrooge: outside the Uncle Scrooge series"
            "-Uncle Scrooge: outside the Uncle Scrooge series]"
        )
        name = harness.artifact_name(nodeid, "-tail.log")
        assert len(name) == harness.ARTIFACT_STEM_MAX + len("-tail.log")
        assert name.startswith("test_a_cross_reference_to_another_page")
        assert name.endswith("-tail.log")

    def test_long_stems_that_start_alike_stay_apart(self) -> None:
        common = "t.py::test_" + "x" * harness.ARTIFACT_STEM_MAX
        first = harness.artifact_name(f"{common}[a]", ".png")
        second = harness.artifact_name(f"{common}[b]", ".png")
        assert first != second
        assert len(first) == len(second)


class TestIniOverrides:
    @pytest.fixture
    def ini(self, tmp_path: Path) -> Path:
        path = tmp_path / "barks-reader.ini"
        path.write_text(LIVE_INI)
        return path

    def test_sets_the_keys_and_keeps_everything_else(self, ini: Path) -> None:
        harness.apply_ini_overrides(ini, {"confirm_quit": "1", "log_level": "DEBUG"})
        assert harness.read_ini_value(ini, "confirm_quit") == "1"
        assert harness.read_ini_value(ini, "log_level") == "DEBUG"  # added to the section
        assert harness.read_ini_value(ini, "goto_fullscreen_on_app_start") == "1"
        text = ini.read_text()
        assert "Fanta_Dir = /library" in text, "key case must survive, as the app writes it"
        assert "[kivy]\nlog_level = info" in text, "other sections are untouched"

    def test_creates_the_section_when_the_ini_has_none(self, tmp_path: Path) -> None:
        ini = tmp_path / "barks-reader.ini"
        ini.write_text("[kivy]\nlog_level = info\n")
        harness.apply_ini_overrides(ini, {"confirm_quit": "1"})
        assert harness.read_ini_value(ini, "confirm_quit") == "1"


class TestBuildTemplate:
    @pytest.fixture
    def live(self, tmp_path: Path) -> Path:
        live = tmp_path / "live"
        (live / "kivy" / "logs").mkdir(parents=True)
        (live / "barks-reader.ini").write_text(LIVE_INI)
        (live / "log-config.yaml").write_text("sinks: []\n")
        (live / "barks-reader.json").write_text("{}")  # the live json is never copied
        (live / "kivy" / "config.ini").write_text("[graphics]\nposition = custom\n")
        (live / "kivy" / "logs" / "kivy_1.txt").write_text("old log")
        return live

    def test_copies_the_profile_with_the_overrides_pinned(self, live: Path, tmp_path: Path) -> None:
        (tmp_path / "template").mkdir()  # the caller hands over an empty directory
        template = harness.build_template(live, tmp_path / "template")
        assert (template / "log-config.yaml").read_text() == "sinks: []\n"
        assert (template / "kivy" / "config.ini").is_file()
        assert not (template / "kivy" / "logs").exists(), "Kivy's logs are not part of a profile"
        assert not (template / "barks-reader.json").exists()
        assert harness.read_ini_value(template / "barks-reader.ini", "confirm_quit") == "1"
        assert harness.read_ini_value(template / "barks-reader.ini", "Fanta_Dir") == "/library"
        for key, value in harness.INI_OVERRIDES.items():
            assert harness.read_ini_value(template / "barks-reader.ini", key) == value
        for key, value in harness.INI_DEFAULTS.items():
            assert harness.read_ini_value(template / "barks-reader.ini", key) == value

    def test_the_copies_are_fresh_not_dated_like_the_live_files(
        self, live: Path, tmp_path: Path
    ) -> None:
        # macOS's temp cleaner deletes what looks days unused, mid-run (mac-vm, 2026-10-26).
        for path in (live / "log-config.yaml", live / "kivy" / "config.ini"):
            os.utime(path, (OLD_TIME, OLD_TIME))
        (tmp_path / "template").mkdir()
        template = harness.build_template(live, tmp_path / "template")
        for path in (template / "log-config.yaml", template / "kivy" / "config.ini"):
            assert path.stat().st_mtime > OLD_TIME + DAY_SECS

    def test_refuses_a_profile_with_no_ini(self, tmp_path: Path) -> None:
        live = tmp_path / "live"
        live.mkdir()
        (tmp_path / "template").mkdir()
        with pytest.raises(FileNotFoundError, match=r"no barks-reader\.ini"):
            harness.build_template(live, tmp_path / "template")


class TestMakeScratch:
    def test_copies_the_template_and_the_canned_files_all_fresh(self, tmp_path: Path) -> None:
        template = tmp_path / "template"
        (template / "kivy").mkdir(parents=True)
        for path in (template / "log-config.yaml", template / "kivy" / "config.ini"):
            path.write_text("x")
            os.utime(path, (OLD_TIME, OLD_TIME))

        scratch = harness.make_scratch(template, tmp_path / "config")

        names = ("log-config.yaml", "kivy/config.ini", "barks-reader.json")
        copied = [scratch / name for name in (*names, "barks-reader-history.json")]
        assert all(path.is_file() for path in copied)
        assert all(path.stat().st_mtime > OLD_TIME + DAY_SECS for path in copied)
        canned = harness.FIXTURES_DIR / "barks-reader-history.json"
        assert (scratch / "barks-reader-history.json").read_bytes() == canned.read_bytes()


class TestArtifactsDir:
    @pytest.fixture(autouse=True)
    def _fresh_run(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
        monkeypatch.setattr(harness, "ARTIFACTS_ROOT", tmp_path / "gui-tests")
        monkeypatch.setattr(harness._RUN, "dir", None)  # noqa: SLF001
        yield
        monkeypatch.setattr(harness._RUN, "dir", None)  # noqa: SLF001

    def test_uses_the_runner_stamp_so_workers_share_one_directory(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(harness.RUN_STAMP_ENV_VAR, "20260921-120000")
        out = harness.artifacts_dir()
        assert out == tmp_path / "gui-tests" / "20260921-120000"
        assert out.is_dir()
        assert harness.artifacts_dir() == out, "made once, then reused"

    def test_stamps_itself_when_run_outside_the_runner(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv(harness.RUN_STAMP_ENV_VAR, raising=False)
        out = harness.artifacts_dir()
        assert out.parent == tmp_path / "gui-tests"
        assert out.is_dir()


class TestAssertWindowSizeKept:
    """The teardown check: same size passes, a changed size fails with artifacts saved."""

    class _Driver:
        def __init__(
            self,
            geometry: tuple[int, int, int, int],
            log_path: Path,
            *,
            gone: bool = False,
        ) -> None:
            self.geometry = geometry
            self.log_path = log_path
            self.gone = gone

        def settle(self) -> None:
            pass

        def window_geometry(self) -> tuple[int, int, int, int]:
            if self.gone:
                msg = "app window not found"
                raise gd.DriverError(msg)
            return self.geometry

    @pytest.fixture
    def log(self, tmp_path: Path) -> Path:
        """Write an app log whose resize events go out to fullscreen and back."""
        lines = [
            markers.WINDOW_RESIZED.format(width=782, height=1225) + " Window.fullscreen = False,",
            "Entered fullscreen mode on MainScreen.",
            markers.WINDOW_RESIZED.format(width=900, height=1300) + " Window.fullscreen = auto,",
            markers.WINDOW_RESIZED.format(width=782, height=1225) + " Window.fullscreen = False,",
        ]
        path = tmp_path / "app.log"
        path.write_text("\n".join(lines) + "\n")
        return path

    @pytest.fixture
    def app_boot(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> harness.AppBoot:
        app_boot = harness.AppBoot(scratch=tmp_path, nodeid="test_x.py::test_y")
        app_boot.boot_geometry = (782, 1225, 59, 10)
        monkeypatch.setattr(app_boot, "save_failure_artifacts", lambda: [tmp_path / "test_y.png"])
        return app_boot

    def test_same_size_passes(self, app_boot: harness.AppBoot, log: Path) -> None:
        app_boot.driver = self._Driver((782, 1225, 59, 10), log)  # ty: ignore[invalid-assignment]
        app_boot.assert_window_size_kept()

    def test_a_moved_window_still_passes(self, app_boot: harness.AppBoot, log: Path) -> None:
        app_boot.driver = self._Driver((782, 1225, 0, 0), log)  # ty: ignore[invalid-assignment]
        app_boot.assert_window_size_kept()

    def test_a_smaller_x_window_fails_naming_both_sizes_and_the_artifacts(
        self, app_boot: harness.AppBoot, log: Path, tmp_path: Path
    ) -> None:
        app_boot.driver = self._Driver((566, 900, 59, 10), log)  # ty: ignore[invalid-assignment]
        with pytest.raises(AssertionError, match=r"\(566, 900\).*\(782, 1225\)") as excinfo:
            app_boot.assert_window_size_kept()
        assert str(tmp_path / "test_y.png") in str(excinfo.value)

    def test_a_smaller_last_resize_event_fails_even_when_the_x_window_is_unchanged(
        self, app_boot: harness.AppBoot, log: Path
    ) -> None:
        with log.open("a") as out:
            out.write(markers.WINDOW_RESIZED.format(width=566, height=900) + "\n")
        app_boot.driver = self._Driver((782, 1225, 59, 10), log)  # ty: ignore[invalid-assignment]
        with pytest.raises(AssertionError, match=r"last resize event was \(566, 900\)"):
            app_boot.assert_window_size_kept()

    def test_a_smaller_settled_geometry_fails_even_when_the_rest_is_unchanged(
        self, app_boot: harness.AppBoot, log: Path
    ) -> None:
        # The app said where its window settled: at boot, then after a reader close.
        with log.open("a") as out:
            for reason, width, height in (("boot", 782, 1225), ("reader windowed", 566, 900)):
                out.write(
                    markers.WINDOW_GEOMETRY.format(
                        reason=reason, width=width, height=height, left=59, top=10
                    )
                    + "\n"
                )
        app_boot.driver = self._Driver((782, 1225, 59, 10), log)  # ty: ignore[invalid-assignment]
        with pytest.raises(AssertionError, match=r"last settled at \(566, 900\), at boot"):
            app_boot.assert_window_size_kept()

    def test_a_round_trip_with_no_resize_event_at_boot_passes(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        """Windows: the window is created at its size, so the first resize is the test's own."""
        log = tmp_path / "windows.log"
        log.write_text(
            "\n".join(
                [
                    markers.WINDOW_GEOMETRY.format(
                        reason="boot", width=782, height=1225, left=59, top=10
                    ),
                    markers.WINDOW_RESIZED.format(width=2105, height=1299),
                    markers.WINDOW_RESIZED.format(width=782, height=1225),
                    markers.WINDOW_GEOMETRY.format(
                        reason="MainScreen windowed", width=782, height=1225, left=59, top=10
                    ),
                ]
            )
            + "\n"
        )
        app_boot.driver = self._Driver((782, 1225, 59, 10), log)  # ty: ignore[invalid-assignment]
        app_boot.assert_window_size_kept()

    def test_a_last_resize_off_the_boot_geometry_fails_with_no_boot_resize(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        log = tmp_path / "windows.log"
        log.write_text(
            markers.WINDOW_GEOMETRY.format(reason="boot", width=782, height=1225, left=59, top=10)
            + "\n"
            + markers.WINDOW_RESIZED.format(width=2105, height=1299)
            + "\n"
            + markers.WINDOW_RESIZED.format(width=566, height=900)
            + "\n"
        )
        app_boot.driver = self._Driver((782, 1225, 59, 10), log)  # ty: ignore[invalid-assignment]
        with pytest.raises(
            AssertionError, match=r"last resize event was \(566, 900\), but it booted"
        ):
            app_boot.assert_window_size_kept()

    def test_a_settled_window_that_only_moved_passes(
        self, app_boot: harness.AppBoot, log: Path
    ) -> None:
        with log.open("a") as out:
            for left in (59, 61):
                out.write(
                    markers.WINDOW_GEOMETRY.format(
                        reason="x", width=782, height=1225, left=left, top=10
                    )
                    + "\n"
                )
        app_boot.driver = self._Driver((782, 1225, 59, 10), log)  # ty: ignore[invalid-assignment]
        app_boot.assert_window_size_kept()

    def test_a_log_with_no_resize_events_checks_only_the_x_window(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        empty = tmp_path / "empty.log"
        empty.write_text("Main screen is active (from start).\n")
        app_boot.driver = self._Driver((782, 1225, 59, 10), empty)  # ty: ignore[invalid-assignment]
        app_boot.assert_window_size_kept()

    def test_a_window_the_probe_cannot_find_is_not_a_failure(
        self, app_boot: harness.AppBoot, log: Path
    ) -> None:
        app_boot.driver = self._Driver((0, 0, 0, 0), log, gone=True)  # ty: ignore[invalid-assignment]
        app_boot.assert_window_size_kept()

    def test_without_a_boot_there_is_nothing_to_check(self, app_boot: harness.AppBoot) -> None:
        app_boot.driver = None
        app_boot.assert_window_size_kept()


class TestResizeEvents:
    def test_reads_every_size_in_order(self) -> None:
        text = "\n".join(
            [
                markers.WINDOW_RESIZED.format(width=782, height=1225)
                + " Window.fullscreen = False,",
                "Some other line.",
                markers.WINDOW_RESIZED.format(width=900, height=1300) + " guard = None,",
            ]
        )
        assert harness.resize_events(text) == [(782, 1225), (900, 1300)]

    def test_nothing_logged_is_an_empty_list(self) -> None:
        assert harness.resize_events("Main screen is active (from start).") == []


class TestIniOverridesFromEnv:
    def test_parses_pairs_in_order_ignoring_blanks(self) -> None:
        parsed = harness.ini_overrides_from_env(" use_prebuilt_comics=0 ; ;use_png_images = 1;")
        assert parsed == {"use_prebuilt_comics": "0", "use_png_images": "1"}

    def test_empty_is_nothing(self) -> None:
        assert harness.ini_overrides_from_env("") == {}

    @pytest.mark.parametrize("bad", ["use_prebuilt_comics", "=0", "a=b;junk"])
    def test_an_entry_that_is_not_key_value_is_refused(self, bad: str) -> None:
        with pytest.raises(ValueError, match="expected key=value"):
            harness.ini_overrides_from_env(bad)

    def test_a_setting_the_harness_pins_is_refused(self) -> None:
        with pytest.raises(ValueError, match="pinned by the GUI harness"):
            harness.ini_overrides_from_env("confirm_quit=0")

    def test_a_default_the_harness_only_starts_from_is_accepted(self) -> None:
        assert harness.ini_overrides_from_env("main_screen_layout=Two-page spread") == {
            "main_screen_layout": "Two-page spread"
        }
        assert "main_screen_layout" in harness.INI_DEFAULTS
        assert "main_screen_layout" not in harness.INI_OVERRIDES


def _layout_line(mode: str, screen: str, reason: str = "boot") -> str:
    return markers.MAIN_LAYOUT_MODE.format(mode=mode, reason=reason, screen=screen) + "\n"


class TestLayoutMatchingTheScreen:
    @pytest.mark.parametrize(("width", "height"), [(900, 1300), (1080, 1920), (1000, 1000)])
    def test_a_portrait_or_square_screen_gives_the_single_page(
        self, width: int, height: int
    ) -> None:
        assert harness.layout_matching_the_screen(width, height) == "single"

    @pytest.mark.parametrize(
        ("width", "height"), [(1920, 1080), (2560, 1440), (3840, 2160), (1600, 1200)]
    )
    def test_a_wide_or_4_3_screen_gives_the_spread(self, width: int, height: int) -> None:
        assert harness.layout_matching_the_screen(width, height) == "spread"

    @pytest.mark.parametrize(("width", "height"), [(1280, 1024), (1600, 1280)])
    def test_a_shape_the_action_bar_decides_gives_no_answer(self, width: int, height: int) -> None:
        assert harness.layout_matching_the_screen(width, height) is None


class TestLayoutProblem:
    def test_an_explicit_setting_is_held_to_its_layout(self) -> None:
        assert harness.layout_problem("Single page", _layout_line("single", "1920x1080")) is None
        problem = harness.layout_problem("Single page", _layout_line("spread", "1920x1080"))
        assert problem is not None
        assert "booted on the spread layout on a 1920x1080 screen" in problem

    def test_matching_the_screen_is_held_to_the_screens_shape(self) -> None:
        assert (
            harness.layout_problem("Match the screen", _layout_line("single", "900x1300")) is None
        )
        assert (
            harness.layout_problem("Match the screen", _layout_line("spread", "1920x1080")) is None
        )
        problem = harness.layout_problem("Match the screen", _layout_line("single", "1920x1080"))
        assert problem is not None
        assert "the ini says 'Match the screen'" in problem

    def test_matching_a_shape_the_bar_decides_passes_either_layout(self) -> None:
        for mode in ("single", "spread"):
            assert (
                harness.layout_problem("Match the screen", _layout_line(mode, "1280x1024")) is None
            )

    def test_the_last_line_is_the_layout_in_force(self) -> None:
        log = _layout_line("single", "900x1300") + _layout_line(
            "spread", "1920x1080", "monitor change"
        )
        assert harness.layout_problem("Match the screen", log) is None
        assert harness.layout_problem("Single page", log) is not None

    def test_a_boot_that_logged_no_layout_is_a_problem(self) -> None:
        problem = harness.layout_problem("Match the screen", "Main window shown.\n")
        assert problem == "the app logged no main screen layout (the ini says 'Match the screen')"


class TestBuildTemplateRunOverrides:
    def test_run_overrides_go_on_top_of_the_pins(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        live = tmp_path / "live"
        live.mkdir()
        (live / "barks-reader.ini").write_text(
            "[Barks Reader]\nuse_prebuilt_comics = 1\nconfirm_quit = 0\n"
        )
        monkeypatch.setenv(harness.INI_ENV_VAR, "use_prebuilt_comics=0")
        (tmp_path / "template").mkdir()

        template = harness.build_template(live, tmp_path / "template")

        ini = template / "barks-reader.ini"
        assert harness.read_ini_value(ini, "use_prebuilt_comics") == "0"
        assert harness.read_ini_value(ini, "confirm_quit") == harness.INI_OVERRIDES["confirm_quit"]

    def test_a_run_override_replaces_a_harness_default(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        live = tmp_path / "live"
        live.mkdir()
        (live / "barks-reader.ini").write_text("[Barks Reader]\nmain_screen_layout = Single page\n")
        monkeypatch.setenv(harness.INI_ENV_VAR, "main_screen_layout=Two-page spread")
        (tmp_path / "template").mkdir()

        template = harness.build_template(live, tmp_path / "template")

        ini = template / "barks-reader.ini"
        assert harness.read_ini_value(ini, "main_screen_layout") == "Two-page spread"
        assert harness.booted_two_up(template)


class TestStrayKeyPresses:
    @staticmethod
    def _pressed(*names: str) -> str:
        codes = {"escape": 27, "down": 274, "enter": 13, "shift": 304, "g": 103}
        return "\n".join(markers.KEY_PRESSED.format(key=codes[n], name=n) for n in names)

    def test_every_press_the_probe_sent_is_accounted_for(self) -> None:
        app = self._pressed("escape", "down", "enter")
        probe = "10:00:00.000 key Escape\n10:00:00.150 key Down\n10:00:00.300 key Return\n"
        assert harness.stray_key_presses(app, probe) == 0

    def test_a_press_the_probe_never_sent_is_stray(self) -> None:
        app = self._pressed("escape", "escape")
        probe = "10:00:00.000 key Escape\n"
        assert harness.stray_key_presses(app, probe) == 1

    def test_typed_text_counts_one_press_per_character_and_shift_is_ignored(self) -> None:
        app = self._pressed("shift", "g", "g")
        probe = "10:00:00.000 type Gg\n"
        assert harness.stray_key_presses(app, probe) == 0

    def test_clicks_and_other_lines_are_not_keys(self) -> None:
        app = self._pressed("down")
        probe = "10:00:00.000 click 10 20\n10:00:00.100 key Down\nnoise\n"
        assert harness.stray_key_presses(app, probe) == 0

    def test_fewer_presses_than_sent_is_not_negative(self) -> None:
        assert harness.stray_key_presses("", "10:00:00.000 key Down\n") == 0


class TestLogProblems:
    STAMP = "2026-09-22 16:47:07.257"

    def _line(self, level: str, message: str) -> str:
        return f"{self.STAMP} | {level:<8} | app : some.module:func:12 - {message}"

    def test_a_clean_log_has_none(self) -> None:
        text = "\n".join(
            [
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("WARNING", "kivy: Factory: Ignored class re-declaration."),
                self._line("INFO", "Showed page 3 in 12ms."),
            ]
        )
        assert harness.log_problems(text) == []

    @pytest.mark.parametrize("level", ["ERROR", "CRITICAL"])
    def test_an_error_level_line_is_a_problem(self, level: str) -> None:
        text = self._line(level, "Could not find monitor for pos (0,0).")
        assert harness.log_problems(text) == [text]

    def test_an_expected_error_is_excused_and_no_other(self) -> None:
        """A test that leaves a volume out expects its error; any other still fails it."""
        expected = self._line("ERROR", 'Cannot show the title "X". The volume 5 is missing.')
        other = self._line("ERROR", "Could not find monitor for pos (0,0).")
        traceback = self._line("DEBUG", "Traceback (most recent call last):")
        text = f"{expected}\n{other}\n{traceback}"
        excused = [r"Cannot show the title .* is missing"]
        assert harness.log_problems(text, excused) == [other, traceback]

    def test_only_the_expected_number_of_tracebacks_is_excused(self) -> None:
        traceback = self._line("DEBUG", "Traceback (most recent call last):")
        text = f"{traceback}\n{traceback}\n{traceback}"
        assert harness.log_problems(text, expected_tracebacks=3) == []
        assert harness.log_problems(text, expected_tracebacks=2) == [traceback]

    def test_a_traceback_and_an_image_failure_are_problems_at_any_level(self) -> None:
        text = "\n".join(
            [
                self._line("DEBUG", "Traceback (most recent call last):"),
                self._line("WARNING", "kivy: Image: Unable to load image </x/y.png>"),
            ]
        )
        problems = harness.log_problems(text)
        assert [p.split(" - ", 1)[1] for p in problems] == [
            "Traceback (most recent call last):",
            "kivy: Image: Unable to load image </x/y.png>",
        ]

    def test_the_screen_still_showing_is_allowed(self) -> None:
        text = "\n".join(
            [
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("DEBUG", "Screen 'wiki_reader' entered."),
                self._line("DEBUG", "Screen 'main_screen' left."),
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("DEBUG", "Screen 'wiki_reader' left."),
            ]
        )
        assert harness.log_problems(text) == []

    def test_after_a_quit_no_screen_need_be_showing(self) -> None:
        text = "\n".join(
            [
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("DEBUG", "Screen 'main_screen' left."),
            ]
        )
        assert harness.log_problems(text) == []

    def test_two_screens_never_left_is_a_problem(self) -> None:
        text = "\n".join(
            [
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("DEBUG", "Screen 'wiki_reader' entered."),
            ]
        )
        problems = harness.log_problems(text)
        assert problems == ["2 screens entered and never left - only one can be showing"]

    def test_a_screen_left_more_than_entered_is_a_problem(self) -> None:
        text = "\n".join(
            [
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("DEBUG", "Screen 'main_screen' left."),
                self._line("DEBUG", "Screen 'main_screen' left."),
            ]
        )
        assert harness.log_problems(text) == ["screen 'main_screen' entered 1 times, left 2"]

    def test_a_screen_left_but_never_entered_is_a_problem(self) -> None:
        """A screen seen only leaving is counted too, not skipped for never entering."""
        text = "\n".join(
            [
                self._line("DEBUG", "Screen 'main_screen' entered."),
                self._line("DEBUG", "Screen 'wiki_reader' left."),
            ]
        )
        assert harness.log_problems(text) == ["screen 'wiki_reader' entered 0 times, left 1"]


class TestMissingDirsFromSettingChanges:
    STAMP = "2026-10-13 15:31:17.920"
    CHANGE = (
        f"{STAMP} | INFO     | app : barks_reader.ui.barks_reader_app:on_config_change:240 - "
        + markers.CONFIG_CHANGE.format(
            section="Barks Reader", key="use_live_wiki_bundle", value="1"
        )
    )
    MISSING = (
        f"{STAMP} | ERROR    | app : barks_reader.core.reader_settings:_is_valid_dir:423 - "
        'Reader Settings: Required directory not found: "/Users/greg/no/okf".'
    )
    OTHER_ERROR = f"{STAMP} | ERROR    | app : barks_reader.ui.wiki:open:10 - Wiki failed."

    def test_one_right_after_a_setting_change_is_the_walks_doing(self) -> None:
        app_log = f"{self.CHANGE}\n{self.MISSING}\n"
        assert harness.missing_dirs_from_setting_changes(app_log) == [self.MISSING]

    def test_excused_it_leaves_the_log_clean(self) -> None:
        app_log = f"{self.CHANGE}\n{self.MISSING}\n"
        excused = [re.escape(line) for line in harness.missing_dirs_from_setting_changes(app_log)]
        assert harness.log_problems(app_log, excused) == []

    def test_one_with_no_setting_change_before_it_is_not(self) -> None:
        """The same error at boot is a machine short of a folder, not the walk."""
        app_log = f"{self.MISSING}\n{self.CHANGE}\n"
        assert harness.missing_dirs_from_setting_changes(app_log) == []

    def test_another_error_after_a_setting_change_is_not(self) -> None:
        app_log = f"{self.CHANGE}\n{self.OTHER_ERROR}\n"
        assert harness.missing_dirs_from_setting_changes(app_log) == []


class TestMissingVolumesFromFantaDirChanges:
    STAMP = "2026-11-11 03:00:25.923"
    CHANGE = (
        f"{STAMP} | INFO     | app : barks_reader.ui.barks_reader_app:on_config_change:243 - "
        + markers.CONFIG_CHANGE.format(section="Barks Reader", key="fanta_dir", value="C:\\Users")
    )
    OTHER_CHANGE = (
        f"{STAMP} | INFO     | app : barks_reader.ui.barks_reader_app:on_config_change:243 - "
        + markers.CONFIG_CHANGE.format(section="Barks Reader", key="use_prebuilt_comics", value="0")
    )
    DEBUG = f"{STAMP} | DEBUG    | app : barks_reader.ui.popup_widgets:_open:136 - Popup opened."
    MISSING = (
        f"{STAMP} | ERROR    | app : barks_reader.core.comic_reader_manager:_read_comic_book:231"
        ' - Cannot show the title "The Hard Loser". The Fantagraphics volume 2 is missing.'
    )
    LATER_MISSING = (
        f"{STAMP} | ERROR    | app : barks_reader.core.comic_reader_manager:_read_comic_book:231"
        ' - Cannot show the title "Rants About Ants". The Fantagraphics volume 15 is missing.'
    )
    OTHER_ERROR = f"{STAMP} | ERROR    | app : barks_reader.ui.wiki:open:10 - Wiki failed."

    def test_each_one_after_the_folder_changed_is_the_walks_doing(self) -> None:
        app_log = (
            f"{self.CHANGE}\n{self.DEBUG}\n{self.MISSING}\n{self.DEBUG}\n{self.LATER_MISSING}\n"
        )
        assert harness.missing_volumes_from_fanta_dir_changes(app_log) == [
            self.MISSING,
            self.LATER_MISSING,
        ]

    def test_excused_they_leave_the_log_clean(self) -> None:
        app_log = f"{self.CHANGE}\n{self.MISSING}\n{self.LATER_MISSING}\n"
        excused = [
            re.escape(line) for line in harness.missing_volumes_from_fanta_dir_changes(app_log)
        ]
        assert harness.log_problems(app_log, excused) == []

    def test_one_before_the_folder_changed_is_not(self) -> None:
        """A volume missing with the folder as the machine set it is the machine's."""
        app_log = f"{self.MISSING}\n{self.CHANGE}\n"
        assert harness.missing_volumes_from_fanta_dir_changes(app_log) == []

    def test_one_after_another_setting_changed_is_not(self) -> None:
        app_log = f"{self.OTHER_CHANGE}\n{self.MISSING}\n"
        assert harness.missing_volumes_from_fanta_dir_changes(app_log) == []

    def test_another_error_after_the_folder_changed_is_not(self) -> None:
        app_log = f"{self.CHANGE}\n{self.OTHER_ERROR}\n"
        assert harness.missing_volumes_from_fanta_dir_changes(app_log) == []


class TestAssertLogClean:
    class _Driver:
        def __init__(self, log_path: Path) -> None:
            self.log_path = log_path

    @pytest.fixture
    def app_boot(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> harness.AppBoot:
        app_boot = harness.AppBoot(scratch=tmp_path, nodeid="test_x.py::test_y")
        monkeypatch.setattr(app_boot, "save_failure_artifacts", lambda: [tmp_path / "y.png"])
        return app_boot

    def test_a_clean_log_passes(self, app_boot: harness.AppBoot, tmp_path: Path) -> None:
        log = tmp_path / "app.log"
        log.write_text("2026-09-22 16:47:07.257 | DEBUG    | app : m:f:1 - Screen 'a' entered.\n")
        (tmp_path / "input.log").write_text("")
        app_boot.driver = self._Driver(log)  # ty: ignore[invalid-assignment]
        app_boot.assert_log_clean()

    def test_an_error_line_fails_naming_it_and_the_artifacts(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        log = tmp_path / "app.log"
        log.write_text("2026-09-22 16:47:07.257 | ERROR    | app : m:f:1 - Boom.\n")
        (tmp_path / "input.log").write_text("")
        app_boot.driver = self._Driver(log)  # ty: ignore[invalid-assignment]
        with pytest.raises(AssertionError, match="Boom") as excinfo:
            app_boot.assert_log_clean()
        assert str(tmp_path / "y.png") in str(excinfo.value)

    def test_a_stray_key_fails_too(self, app_boot: harness.AppBoot, tmp_path: Path) -> None:
        log = tmp_path / "app.log"
        log.write_text(markers.KEY_PRESSED.format(key=27, name="escape") + "\n")
        (tmp_path / "input.log").write_text("")
        app_boot.driver = self._Driver(log)  # ty: ignore[invalid-assignment]
        with pytest.raises(AssertionError, match="STRAY INPUT"):
            app_boot.assert_log_clean()


class TestLogMessages:
    def test_the_location_suffix_is_stripped_from_every_line(self) -> None:
        text = (
            "2026-09-22 16:47:07.257 | INFO     | app : m:f:1 - Last page: requested index = 28."
            "  [barks_reader.ui.comic_book_reader:goto_last_page:186]\n"
            "2026-09-22 16:47:07.258 | DEBUG    | kivy: ImageSDL2: Load <x.png>  [kivy:load:454]\n"
        )
        stripped = logs.messages(text)
        first, second = stripped.splitlines()
        assert first.endswith("requested index = 28.")
        assert second.endswith("ImageSDL2: Load <x.png>")

    def test_a_message_ending_in_brackets_of_its_own_is_kept(self) -> None:
        line = "... - Index item pressed: IndexItem(id='a-1')  [barks_reader.ui.index_screen:_on:1]"
        assert logs.messages(line) == "... - Index item pressed: IndexItem(id='a-1')"


class TestLastSize:
    class _Driver:
        def __init__(self, tmp_path: Path, *lines: str) -> None:
            self.log_path = tmp_path / "app.log"
            self.log_path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")

    def test_the_most_recent_line_gives_its_width_and_height(self, tmp_path: Path) -> None:
        resized = markers.WINDOW_RESIZED
        d = self._Driver(
            tmp_path,
            f"... - {resized.format(width=700, height=1080)} Window.fullscreen = False.  [m:f:1]",
            f"... - {resized.format(width=1406, height=1080)} Window.fullscreen = False.  [m:f:1]",
        )

        assert logs.last_size(d, resized) == (1406, 1080)  # ty: ignore[invalid-argument-type]

    def test_another_field_can_be_pinned(self, tmp_path: Path) -> None:
        """The last windowed layout size, with a fullscreen one logged after it."""
        size = markers.MAIN_LAYOUT_SIZE
        d = self._Driver(
            tmp_path,
            f"... - {size.format(width=700, height=1080, mode='windowed')}  [m:f:1]",
            f"... - {size.format(width=2560, height=1440, mode='auto')}  [m:f:1]",
        )

        assert logs.last_size(d, size, mode="windowed") == (700, 1080)  # ty: ignore[invalid-argument-type]
        assert logs.last_size(d, size) == (2560, 1440)  # ty: ignore[invalid-argument-type]

    def test_a_line_the_app_never_logged_fails_naming_it(self, tmp_path: Path) -> None:
        d = self._Driver(tmp_path, "... - Something else.  [m:f:1]")

        with pytest.raises(AssertionError, match=r"the app has not logged /Main.*window.*resize"):
            logs.last_size(d, markers.WINDOW_RESIZED)  # ty: ignore[invalid-argument-type]


class TestImageExists:
    def test_a_file_on_disk(self, tmp_path: Path) -> None:
        image = tmp_path / "072-5.png"
        image.write_bytes(b"png")
        assert logs.image_exists(image)
        assert not logs.image_exists(tmp_path / "missing.png")

    def test_a_member_logged_as_if_the_zip_were_a_directory(self, tmp_path: Path) -> None:
        archive = tmp_path / "Barks Panels.zip"
        with zipfile.ZipFile(archive, "w") as out:
            out.writestr("Favourites/Knights of the Flying Sleds/072-5.jpg", b"jpg")
        assert logs.image_exists(archive / "Favourites/Knights of the Flying Sleds/072-5.jpg")
        assert not logs.image_exists(archive / "Favourites/Other/072-5.jpg")

    def test_no_zip_on_the_way_is_missing(self, tmp_path: Path) -> None:
        assert not logs.image_exists(tmp_path / "no.zip" / "a.jpg")


class TestExpected:
    """The data-free parts; the rest needs the real corpus, which only a GUI run has."""

    def test_a_titles_member_name_is_a_title_and_a_node_text_is_not(self) -> None:
        assert expected.is_title("GHOST_OF_THE_GROTTO_THE")
        assert not expected.is_title("Main Index")
        assert not expected.is_title("")

    def test_document_pages_are_its_image_files_whatever_their_case(self, tmp_path: Path) -> None:
        pages = ("page-1.jpg", "page-2.PNG", "page-3.jpeg")
        for name in (*pages, "notes.txt", "cover.gif"):
            (tmp_path / name).write_bytes(b"")
        assert expected.document_page_count(tmp_path) == len(pages)


class TestExpandPath:
    def test_home_is_the_users_home_when_the_environment_has_no_home(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A nightly run on the Windows desktop has no HOME (2026-10-12)."""
        monkeypatch.delenv("HOME", raising=False)
        with patch.object(Path, Path.home.__name__, return_value=tmp_path):
            assert harness.expand_path("${HOME}/Books/Comics") == tmp_path / "Books" / "Comics"

    def test_a_set_home_is_used(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        assert harness.expand_path("${HOME}/Books") == tmp_path / "Books"

    def test_a_plain_path_is_kept(self, tmp_path: Path) -> None:
        assert harness.expand_path(str(tmp_path / "library")) == tmp_path / "library"


class TestAppDataDir:
    def test_the_env_var_wins(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("BARKS_READER_DATA_DIR", str(tmp_path))
        assert harness.app_data_dir() == tmp_path

    def test_else_env_runtime_with_home_expanded(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.delenv("BARKS_READER_DATA_DIR", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path))
        (tmp_path / ".env.runtime").write_text('BARKS_READER_DATA_DIR="${HOME}/opt/barks-reader"\n')
        monkeypatch.setattr(harness, "REPO_ROOT", tmp_path)
        assert harness.app_data_dir() == tmp_path / "opt" / "barks-reader"

    def test_nothing_configured_is_none(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.delenv("BARKS_READER_DATA_DIR", raising=False)
        monkeypatch.setattr(harness, "REPO_ROOT", tmp_path)
        assert harness.app_data_dir() is None


class TestBlockLegacyWikiSession:
    """A machine's old wiki session, left in the data dir, never reaches a scratch profile."""

    @staticmethod
    def _dirs(tmp_path: Path, live_bundle: str = "") -> tuple[Path, Path, Path]:
        data, profile = tmp_path / "data", tmp_path / "profile"
        bundle = data / "Reader Files" / "Carl Barks Wiki"
        bundle.mkdir(parents=True)
        profile.mkdir()
        (profile / "barks-reader.ini").write_text(
            f"[Barks Reader]\nwiki_bundle_dir = {live_bundle}\n", encoding="utf-8"
        )
        return data, profile, bundle

    def test_a_leftover_is_blocked_by_an_empty_session(self, tmp_path: Path) -> None:
        data, profile, bundle = self._dirs(tmp_path)
        wiki_session_path(data, bundle).write_text('{"page": "concept/x.md"}', encoding="utf-8")
        with patch.object(harness, "app_data_dir", return_value=data):
            written = harness.block_legacy_wiki_session(profile)
        target = wiki_session_path(profile, bundle)
        assert written == [target]
        # Present to the app (no migration), no session to the viewer (the home page).
        assert target.read_text(encoding="utf-8") == "{}\n"
        assert load_session_state(target, bundle) is None

    def test_the_live_bundle_is_covered_too(self, tmp_path: Path) -> None:
        live = tmp_path / "okf"
        live.mkdir()
        data, profile, _ = self._dirs(tmp_path, str(live))
        wiki_session_path(data, live).write_text('{"page": "index.md"}', encoding="utf-8")
        with patch.object(harness, "app_data_dir", return_value=data):
            assert harness.block_legacy_wiki_session(profile) == [wiki_session_path(profile, live)]

    def test_nothing_is_written_without_a_leftover(self, tmp_path: Path) -> None:
        data, profile, _ = self._dirs(tmp_path)
        with patch.object(harness, "app_data_dir", return_value=data):
            assert harness.block_legacy_wiki_session(profile) == []
        assert list(profile.glob("okf-reader-session-*.json")) == []

    def test_a_session_the_profile_has_is_kept(self, tmp_path: Path) -> None:
        data, profile, bundle = self._dirs(tmp_path)
        wiki_session_path(data, bundle).write_text("{}", encoding="utf-8")
        own = wiki_session_path(profile, bundle)
        own.write_text('{"page": "concept/mine.md"}', encoding="utf-8")
        with patch.object(harness, "app_data_dir", return_value=data):
            assert harness.block_legacy_wiki_session(profile) == []
        assert own.read_text(encoding="utf-8") == '{"page": "concept/mine.md"}'

    def test_no_data_dir_is_nothing_to_do(self, tmp_path: Path) -> None:
        with patch.object(harness, "app_data_dir", return_value=None):
            assert harness.block_legacy_wiki_session(tmp_path) == []


class TestReadsPersisted:
    """The profile against the reads the app logged."""

    TITLE = "The Ghost of the Grotto"

    @pytest.fixture(autouse=True)
    def _no_layout(self) -> Iterator[None]:
        """Judge by the cue unless a test says otherwise: CI has no data pack for layouts."""
        with patch.object(persisted, "_page_is_inside_body", return_value=None):
            yield

    @staticmethod
    def _scratch(
        tmp_path: Path, cue: dict[str, object] | None, events: list[dict[str, object]]
    ) -> Path:
        settings: dict[str, object] = {"AAA_Settings": {"last_selected_node": ["root"]}}
        if cue is not None:
            settings[TestReadsPersisted.TITLE] = {"last_read_page": cue}
        (tmp_path / "barks-reader.json").write_text(json.dumps(settings))
        canned = json.loads((harness.FIXTURES_DIR / "barks-reader-history.json").read_text())
        canned["events"] = [*canned["events"], *events]
        (tmp_path / "barks-reader-history.json").write_text(json.dumps(canned))
        return tmp_path

    @staticmethod
    def _turned_to(left: int, right: int | None = None) -> list[str]:
        """Return the lines a page turn logs before the page is shown, with one page up or two."""
        lines = [markers.PAGE_IMAGE_SHOWN.format(index=left, page_type="BODY", image='"a.jpg"')]
        if right is not None:
            lines.append(markers.PAGE_PAIR_SHOWN.format(left=left, right=right))
        return lines

    def _log(
        self, *, page: str = "4", index: int = 3, right: int | None = None, closed: bool = True
    ) -> str:
        lines = [
            markers.HISTORY_OPEN_RECORDED.format(title=self.TITLE),
            *self._turned_to(0),
            markers.SHOWED_PAGE.format(index=0, elapsed="1s"),
            *self._turned_to(index, right),
            markers.SHOWED_PAGE.format(index=index, elapsed="1s"),
        ]
        if closed:
            lines += [
                markers.LAST_READ_PAGE_SAVED.format(title=self.TITLE, page=page),
                markers.HISTORY_CLOSE_RECORDED.format(title=self.TITLE),
            ]
        return "\n".join(lines) + "\n"

    def _event(self, *, page: str = "4", closed: bool = True) -> dict[str, object]:
        return {
            "id": "ffffffffffffffffffffffffffffffff",
            "title": self.TITLE,
            "opened_at": "2026-09-22T10:00:00",
            "closed_at": "2026-09-22T10:05:00" if closed else None,
            "last_display_page": page if closed else "",
            "last_body_page": "26",
        }

    def _cue(self, *, page: str = "4", index: int = 3) -> dict[str, object]:
        return {
            "page_index": index,
            "display_page_num": page,
            "page_type": "BODY",
            "last_body_page": "26",
        }

    def test_a_read_saved_as_logged_is_clean(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, self._cue(), [self._event()])
        assert persisted.reads_persisted_problems(scratch, self._log()) == []

    def test_no_reads_and_only_the_canned_history_is_clean(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, None, [])
        assert persisted.reads_persisted_problems(scratch, "Main screen is active.\n") == []

    def test_a_missing_cue_is_a_problem(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, None, [self._event()])
        assert persisted.reads_persisted_problems(scratch, self._log()) == [
            f'no last-read cue for "{self.TITLE}", which the app said it saved'
        ]

    def test_a_cue_on_another_page_than_logged_is_a_problem(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, self._cue(page="9", index=8), [self._event()])
        problems = persisted.reads_persisted_problems(scratch, self._log())
        assert len(problems) == 2, problems  # noqa: PLR2004
        assert "cue page '9', app saved '4'" in problems[0]
        assert "cue page index 8, the reader was last on 3" in problems[1]

    def test_a_page_turned_to_and_still_loading_is_the_one_the_reader_is_on(
        self, tmp_path: Path
    ) -> None:
        """The soak, 2026-10-06: Left to a page not loaded yet, then Close before it came."""
        scratch = self._scratch(tmp_path, self._cue(page="3", index=2), [self._event(page="3")])
        log = self._log(page="3").replace(
            markers.LAST_READ_PAGE_SAVED.format(title=self.TITLE, page="3"),
            "\n".join(
                [
                    *self._turned_to(2),
                    markers.PAGE_AWAITING_LOAD.format(index=2),
                    markers.LAST_READ_PAGE_SAVED.format(title=self.TITLE, page="3"),
                ]
            ),
        )
        assert persisted.reads_persisted_problems(scratch, log) == []

    @pytest.mark.parametrize("saved", [3, 4])
    def test_with_two_pages_up_either_may_be_the_one_saved(
        self, tmp_path: Path, saved: int
    ) -> None:
        scratch = self._scratch(tmp_path, self._cue(index=saved), [self._event()])
        assert persisted.reads_persisted_problems(scratch, self._log(index=3, right=4)) == []

    def test_with_two_pages_up_a_third_page_saved_is_a_problem(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, self._cue(index=5), [self._event()])
        assert persisted.reads_persisted_problems(scratch, self._log(index=3, right=4)) == [
            f'"{self.TITLE}": cue page index 5, the reader was last on 3 and 4'
        ]

    @pytest.mark.parametrize("layout", ["Match the screen", "Two-page spread"])
    def test_the_layout_setting_at_the_end_does_not_say_how_many_pages_were_up(
        self, tmp_path: Path, layout: str
    ) -> None:
        """The soak, 2026-12-16: the walk's own keys changed the setting it had booted with."""
        scratch = self._scratch(tmp_path, self._cue(index=4), [self._event()])
        (scratch / "barks-reader.ini").write_text(
            f"[Barks Reader]\nmain_screen_layout = {layout}\n"
        )
        assert persisted.reads_persisted_problems(scratch, self._log(index=3, right=4)) == []
        assert persisted.reads_persisted_problems(scratch, self._log(index=3)) == [
            f'"{self.TITLE}": cue page index 4, the reader was last on 3'
        ]

    def test_back_on_one_page_the_pair_before_it_is_forgotten(self, tmp_path: Path) -> None:
        """Double Page pressed off: the same page, alone now, so its neighbor is not on show."""
        scratch = self._scratch(tmp_path, self._cue(index=4), [self._event()])
        log = self._log(index=3).replace(
            markers.HISTORY_OPEN_RECORDED.format(title=self.TITLE),
            "\n".join(
                [markers.HISTORY_OPEN_RECORDED.format(title=self.TITLE), *self._turned_to(3, 4)]
            ),
        )
        assert persisted.reads_persisted_problems(scratch, log) == [
            f'"{self.TITLE}": cue page index 4, the reader was last on 3'
        ]

    def test_an_open_without_its_event_is_a_problem(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, self._cue(), [])
        problems = persisted.reads_persisted_problems(scratch, self._log())
        assert any("do not match the opens" in p for p in problems)

    def test_a_close_that_left_no_close_time_is_a_problem(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, self._cue(), [self._event(closed=False)])
        problems = persisted.reads_persisted_problems(scratch, self._log())
        assert any("has no close time" in p for p in problems)

    def test_a_read_still_open_needs_no_close_time(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, None, [self._event(closed=False)])
        assert persisted.reads_persisted_problems(scratch, self._log(closed=False)) == []

    def test_a_read_that_ended_on_the_last_body_page_is_recorded_at_the_beginning(
        self, tmp_path: Path
    ) -> None:
        """The cue keeps the page; the history gets the normalised one (the next open restarts)."""
        scratch = self._scratch(tmp_path, self._cue(page="26", index=28), [self._event(page="0")])
        assert persisted.reads_persisted_problems(scratch, self._log(page="26", index=28)) == []

    def _two_reads(self) -> str:
        """Return the log of the title read twice: ending on front matter ("i"), then the body."""
        return self._log(page="i", index=1) + self._log(page="4", index=3)

    def test_each_save_is_judged_by_its_own_page(self, tmp_path: Path) -> None:
        """The layout says "i" is outside the body, whatever the title's last cue says."""
        events = [self._event(page="0"), {**self._event(page="4"), "id": "e" * 32}]
        scratch = self._scratch(tmp_path, self._cue(), events)
        with patch.object(
            persisted, "_page_is_inside_body", side_effect=lambda _t, p, _n: p != "i"
        ):
            assert persisted.reads_persisted_problems(scratch, self._two_reads()) == []

    def test_without_a_layout_the_last_cue_judges_every_save(self, tmp_path: Path) -> None:
        """The limit the layout lifts: the body cue of the second read misjudges the first."""
        events = [self._event(page="0"), {**self._event(page="4"), "id": "e" * 32}]
        scratch = self._scratch(tmp_path, self._cue(), events)
        problems = persisted.reads_persisted_problems(scratch, self._two_reads())
        assert any("are not the pages saved" in p for p in problems)

    def test_an_event_page_other_than_the_one_saved_is_a_problem(self, tmp_path: Path) -> None:
        scratch = self._scratch(tmp_path, self._cue(), [self._event(page="7")])
        problems = persisted.reads_persisted_problems(scratch, self._log())
        assert any("are not the pages saved" in p for p in problems)

    def test_a_read_closed_while_loading_keeps_no_count_from_the_read_before(self) -> None:
        """The soak closed a story before its pages loaded; the count was the last story's."""
        log = "\n".join(
            [
                markers.HISTORY_OPEN_RECORDED.format(title="Rocks to Riches"),
                *self._turned_to(0),
                markers.COMIC_IMAGES_LOADED.format(count=11, comic="Rocks to Riches.cbz"),
                markers.LAST_READ_PAGE_SAVED.format(title="Rocks to Riches", page="i"),
                markers.HISTORY_OPEN_RECORDED.format(title=self.TITLE),
                markers.LAST_READ_PAGE_SAVED.format(title=self.TITLE, page="i"),
            ]
        )

        assert persisted._saves_logged(log) == [  # noqa: SLF001
            ("Rocks to Riches", "i", (0,), 11),
            (self.TITLE, "i", None, None),
        ]


class TestRenderStats:
    """A capture of the nested screen, judged by the app window's part of it alone."""

    WINDOW = (80, 60, 10, 5)  # width, height, left, top on a 100x70 screen

    @staticmethod
    def _capture(tmp_path: Path, paint: Callable[[int, int], tuple[int, int, int]]) -> Path:
        image = Image.new("RGB", (100, 70))
        for y in range(70):
            for x in range(100):
                image.putpixel((x, y), paint(x, y))
        path = tmp_path / "shot.png"
        image.save(path)
        return path

    def test_a_flat_window_is_blank(self, tmp_path: Path) -> None:
        capture = self._capture(tmp_path, lambda _x, _y: (0, 0, 0))
        stats = shots.render_stats(capture, self.WINDOW)
        assert stats.dominant_fraction == 1.0
        assert stats.distinct_colours == 1
        assert shots.looks_blank(stats)

    def test_a_drawn_window_is_not(self, tmp_path: Path) -> None:
        capture = self._capture(tmp_path, lambda x, y: (x * 2 % 256, y * 3 % 256, (x + y) % 256))
        stats = shots.render_stats(capture, self.WINDOW)
        assert stats.dominant_fraction < shots.BLANK_DOMINANT_FRACTION
        assert stats.distinct_colours >= shots.BLANK_MIN_COLOURS
        assert not shots.looks_blank(stats)

    def test_only_the_window_counts(self, tmp_path: Path) -> None:
        """A busy screen around a flat window must not rescue it."""
        width, height, left, top = self.WINDOW

        def paint(x: int, y: int) -> tuple[int, int, int]:
            inside = left <= x < left + width and top <= y < top + height
            return (255, 255, 255) if inside else (x % 256, y % 256, 7)

        stats = shots.render_stats(self._capture(tmp_path, paint), self.WINDOW)
        assert shots.looks_blank(stats)

    def test_samples_cover_the_window_at_the_sample_step(self, tmp_path: Path) -> None:
        capture = self._capture(tmp_path, lambda _x, _y: (1, 2, 3))
        stats = shots.render_stats(capture, self.WINDOW)
        assert stats.samples == (80 // shots.SAMPLE_STEP) * (60 // shots.SAMPLE_STEP)

    @staticmethod
    def _window_capture(tmp_path: Path, paint: Callable[[int, int], tuple[int, int, int]]) -> Path:
        """Save a capture of the window alone, as the Windows probe takes it."""
        image = Image.new("RGB", (80, 60))
        for y in range(60):
            for x in range(80):
                image.putpixel((x, y), paint(x, y))
        path = tmp_path / "window.png"
        image.save(path)
        return path

    def test_a_window_only_capture_is_judged_whole(self, tmp_path: Path) -> None:
        """Not cropped at the window's screen position, which pads it with black."""
        capture = self._window_capture(tmp_path, lambda x, y: (x * 3 % 256, y * 4 % 256, 9))
        stats = shots.render_stats(capture, self.WINDOW)
        assert stats.samples == (80 // shots.SAMPLE_STEP) * (60 // shots.SAMPLE_STEP)
        assert not shots.looks_blank(stats)

    def test_a_flat_window_only_capture_is_still_blank(self, tmp_path: Path) -> None:
        capture = self._window_capture(tmp_path, lambda _x, _y: (0, 0, 0))
        assert shots.looks_blank(shots.render_stats(capture, self.WINDOW))


class TestTimings:
    """The durations the app logs, read back and held to their budgets."""

    def test_elapsed_fields_parse_in_both_forms_the_app_writes(self) -> None:
        assert timings.parse_elapsed("2.4s") == 2.4  # noqa: PLR2004
        assert timings.parse_elapsed("12ms") == 0.012  # noqa: PLR2004
        assert timings.parse_elapsed(" 0.3s ") == 0.3  # noqa: PLR2004
        for bad in ("2.4", "fast", "1m", ""):
            with pytest.raises(ValueError, match="not an elapsed time"):
                timings.parse_elapsed(bad)

    @staticmethod
    def _log() -> str:
        return "\n".join(
            [
                "prefix | " + markers.TREE_NODES_LOADED.format(elapsed="1.2s"),
                "prefix | " + markers.IMAGE_LOADED.format(filename="a.png", elapsed="87ms"),
                "prefix | " + markers.IMAGE_LOADED.format(filename="b.png", elapsed="0.4s"),
                "prefix | " + markers.SHOWED_PAGE.format(index=3, elapsed="0.2s"),
                "prefix | Main screen is active (from comic reader).",
            ]
        )

    def test_a_line_with_the_log_location_after_it_is_still_read(self) -> None:
        """The first calibration pass saw only the two markers whose elapsed is not last."""
        line = (
            "2026-09-23 01:15:19.003 | INFO     | app : "
            + markers.TREE_NODES_LOADED.format(elapsed="2.4s")
            + "  [barks_reader.ui.reader_tree_builder:build_main_screen_tree:127]"
        )
        (found,) = timings.durations(line)
        assert (found.name, found.seconds) == ("tree nodes loaded", 2.4)

    def test_every_timed_line_is_read_with_its_seconds(self) -> None:
        found = timings.durations(self._log())
        assert [(d.name, d.seconds) for d in found] == [
            ("tree nodes loaded", 1.2),
            ("view image loaded", 0.087),
            ("view image loaded", 0.4),
            ("page shown", 0.2),
        ]
        assert found[0].line.endswith("Finished loading all nodes in 1.2s.")

    def test_the_slowest_of_each_kind_is_kept(self) -> None:
        assert timings.slowest(timings.durations(self._log())) == {
            "tree nodes loaded": 1.2,
            "view image loaded": 0.4,
            "page shown": 0.2,
        }

    def test_within_budget_is_no_problem(self) -> None:
        assert timings.budget_problems(self._log(), timings.BUDGETS) == []

    @staticmethod
    def _at(time: str, message: str) -> str:
        return f"2026-10-01 {time} | INFO     | app : {message}  [barks_reader.ui.x:y:1]"

    def _census_log(self) -> str:
        """Return the soak walk's lines on the second PC: a census during a comic's load."""
        census = markers.MEMORY_CENSUS.format(
            request=2, widgets=4109, textures=2941, objects=2337576, rss_mib=1570, took_ms=6659
        )
        return "\n".join(
            [
                self._at("15:50:20.000", markers.SHOWED_PAGE.format(index=3, elapsed="0.9s")),
                self._at("15:50:33.742", census),
                self._at("15:50:33.749", markers.ALL_IMAGES_LOADED.format(elapsed="7.5s", index=0)),
                self._at("15:50:40.000", markers.SHOWED_PAGE.format(index=4, elapsed="0.3s")),
            ]
        )

    def test_a_census_runs_from_its_took_ms_before_its_answer(self) -> None:
        ((start, end),) = timings.census_spans(self._census_log())
        assert (end - start).total_seconds() == 6.659  # noqa: PLR2004

    def test_a_duration_a_census_ran_into_is_left_out(self) -> None:
        found = timings.durations(self._census_log())
        assert [(d.name, d.seconds) for d in found] == [("page shown", 0.9), ("page shown", 0.3)]
        assert timings.budget_problems(self._census_log(), timings.BUDGETS) == []

    def test_a_duration_a_census_did_not_touch_is_still_held_to_its_budget(self) -> None:
        log = (
            self._census_log()
            + "\n"
            + self._at("15:51:00.000", markers.ALL_IMAGES_LOADED.format(elapsed="7.5s", index=0))
        )
        (problem,) = timings.budget_problems(log, timings.BUDGETS)
        assert problem.startswith("comic images loaded took 7.5s, over its 6s budget")

    def _jump_log(self, built_at: str, *, rows: int = 138, elapsed: str = "5.2s") -> str:
        """Return a jump to a title whose inset was set at 07:03:07.583, `elapsed` after asked for.

        The overnight soak of 2026-12-08: the rows of '1958-1961' built at 07:03:02.362.
        """
        built = markers.POPULATED_NODE.format(name="1958-1961", count=rows)
        inset = markers.TITLE_INSET_IMAGE_SET.format(elapsed=elapsed)
        return "\n".join([self._at(built_at, built), self._at("07:03:07.583", inset)])

    _INSET_BUDGET: ClassVar[dict[str, float]] = {"title inset image set": 3.9}

    def test_rows_built_are_read_with_their_time_and_count(self) -> None:
        log = "\n".join(
            [
                self._at(
                    "07:03:02.362", markers.POPULATED_NODE.format(name="1958-1961", count=138)
                ),
                self._at("07:04:00.000", markers.REPOPULATED_NODE.format(name="Unread", count=7)),
                "no time | " + markers.POPULATED_NODE.format(name="1951-1954", count=74),
                self._at("07:05:00.000", markers.SHOWED_PAGE.format(index=3, elapsed="0.9s")),
            ]
        )
        built = timings.rows_built(log)
        assert [(when.strftime("%H:%M:%S.%f")[:-3], rows) for when, rows in built] == [
            ("07:03:02.362", 138),
            ("07:04:00.000", 7),
        ]

    def test_an_inset_set_behind_a_year_ranges_new_rows_is_given_their_time(self) -> None:
        log = self._jump_log("07:03:02.362")
        assert timings.budget_problems(log, self._INSET_BUDGET) == []

    def test_the_same_inset_with_no_rows_built_is_over_its_budget(self) -> None:
        log = self._at("07:03:07.583", markers.TITLE_INSET_IMAGE_SET.format(elapsed="5.2s"))
        (problem,) = timings.budget_problems(log, self._INSET_BUDGET)
        assert problem.startswith("title inset image set took 5.2s, over its 3.9s budget: ")

    def test_each_row_adds_its_allowance_and_no_more(self) -> None:
        # 3.9s and 16 rows' 1.28s: 5.18s allowed, and 5.2s taken.
        few = self._jump_log("07:03:02.362", rows=16)
        (problem,) = timings.budget_problems(few, self._INSET_BUDGET)
        assert problem.startswith(
            "title inset image set took 5.2s, over its 5.18s budget"
            " (3.9s, and 1.28s for the 16 tree rows built in its way): "
        )
        enough = self._jump_log("07:03:02.362", rows=17)
        assert timings.budget_problems(enough, self._INSET_BUDGET) == []

    @pytest.mark.parametrize(
        ("built_at", "counted"),
        [
            ("07:03:01.900", True),  # just under half a second before the load began
            ("07:03:01.800", False),  # just over it
            ("07:03:05.000", True),  # while the load was going on
            ("07:03:07.583", True),  # as it ended
            ("07:03:07.600", False),  # after it
            ("07:02:00.000", False),  # a minute before
        ],
    )
    def test_only_rows_built_as_a_duration_began_or_went_on_are_in_its_way(
        self, built_at: str, counted: bool
    ) -> None:
        problems = timings.budget_problems(self._jump_log(built_at), self._INSET_BUDGET)
        assert (problems == []) is counted

    def test_rows_built_twice_in_a_durations_way_both_count(self) -> None:
        again = markers.REPOPULATED_NODE.format(name="Unread", count=8)
        log = self._jump_log("07:03:02.362", rows=9) + "\n" + self._at("07:03:04.000", again)
        assert timings.budget_problems(log, self._INSET_BUDGET) == []  # 17 rows, as above
        assert timings.budget_problems(self._jump_log("07:03:02.362", rows=9), self._INSET_BUDGET)

    def test_a_duration_with_no_time_on_its_line_has_no_rows_in_its_way(self) -> None:
        built = self._at("07:03:02.362", markers.POPULATED_NODE.format(name="1958-1961", count=138))
        log = built + "\nno time | " + markers.TITLE_INSET_IMAGE_SET.format(elapsed="5.2s")
        (problem,) = timings.budget_problems(log, self._INSET_BUDGET)
        assert "over its 3.9s budget: " in problem

    def test_over_budget_names_the_duration_its_budget_and_the_line(self) -> None:
        slow = self._log() + "\n" + markers.SHOWED_PAGE.format(index=4, elapsed="9.5s")
        (problem,) = timings.budget_problems(slow, {**timings.BUDGETS, "page shown": 2.5})
        assert problem.startswith("page shown took 9.5s, over its 2.5s budget: Showed page 4")

    def test_every_timed_marker_has_a_budget_of_at_least_a_second(self) -> None:
        assert set(timings.TIMED) == set(timings.BUDGETS)
        assert all(budget >= 1.0 for budget in timings.BUDGETS.values())

    def test_the_load_rule_discounts_the_runs_own_workers(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Four workers on eight cores must not silence the check on their own."""
        monkeypatch.setattr(timings.os, "cpu_count", lambda: 8)
        monkeypatch.setattr(timings.os, "getloadavg", lambda: (12.0, 0.0, 0.0), raising=False)
        assert timings.machine_is_busy(workers=4) is None  # 8 + 3 * 4 = 20 allowed
        monkeypatch.setattr(timings.os, "getloadavg", lambda: (21.5, 0.0, 0.0), raising=False)
        assert timings.machine_is_busy(workers=4) == (
            "the load average is 22, over the 20 that 8 cores and 4 worker(s) account for"
        )

    def test_the_worker_count_comes_from_the_runner_when_not_given(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(timings.os, "cpu_count", lambda: 8)
        monkeypatch.setattr(timings.os, "getloadavg", lambda: (12.0, 0.0, 0.0), raising=False)
        monkeypatch.delenv(timings.WORKERS_ENV_VAR, raising=False)
        assert timings.machine_is_busy() is not None  # one worker: 11 allowed
        monkeypatch.setenv(timings.WORKERS_ENV_VAR, "4")
        assert timings.machine_is_busy() is None

    def test_a_platform_without_a_load_average_is_never_busy(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Windows has no ``os.getloadavg``: the check runs rather than crash."""
        monkeypatch.delattr(timings.os, "getloadavg", raising=False)
        assert timings.machine_is_busy(workers=4) is None

    def test_a_recording_run_folds_to_the_slowest_of_each_kind(self, tmp_path: Path) -> None:
        jsonl = tmp_path / "timings.jsonl"
        timings.record_slowest(jsonl, "a", {"page shown": 0.2, "tree nodes loaded": 0.5})
        timings.record_slowest(jsonl, "b", {"page shown": 0.9})
        timings.record_slowest(jsonl, "c", {})
        assert timings.fold(jsonl) == {"page shown": 0.9, "tree nodes loaded": 0.5}

    def test_a_ranked_fold_takes_that_slowest_test_or_the_fastest_of_fewer(
        self, tmp_path: Path
    ) -> None:
        jsonl = tmp_path / "timings.jsonl"
        for name, seconds in [("a", 0.7), ("b", 2.7), ("c", 0.9), ("d", 1.5)]:
            timings.record_slowest(jsonl, name, {"title inset image set": seconds})
        timings.record_slowest(jsonl, "e", {"page shown": 0.4})
        assert timings.fold(jsonl, 3) == {"title inset image set": 0.9, "page shown": 0.4}

    def test_a_baseline_round_trips_with_its_date_host_and_workers(self, tmp_path: Path) -> None:
        path = tmp_path / ".benchmarks" / "gui-timings.json"
        written = timings.write_baseline(path, {"page shown": 0.9}, workers=4)
        assert timings.read_baseline(path) == written
        assert written.workers == 4  # noqa: PLR2004
        assert written.slowest == {"page shown": 0.9}
        assert len(written.calibrated) == len("2026-09-23")

    def test_no_baseline_or_a_broken_one_reads_as_none(self, tmp_path: Path) -> None:
        assert timings.read_baseline(tmp_path / "missing.json") is None
        (tmp_path / "broken.json").write_text("{not json")
        assert timings.read_baseline(tmp_path / "broken.json") is None
        (tmp_path / "partial.json").write_text('{"calibrated": "x"}')
        assert timings.read_baseline(tmp_path / "partial.json") is None

    def test_budgets_come_from_the_baseline_when_there_is_one(self, tmp_path: Path) -> None:
        """Three times the slowest seen, never under a second; unseen kinds stay committed."""
        path = tmp_path / "gui-timings.json"
        seen = {"page shown": 0.9, "index built": 0.01, "volumes loaded": 0.2}
        timings.write_baseline(path, seen, workers=1)
        in_force, source = timings.budgets(path)
        assert in_force["page shown"] == pytest.approx(2.7)
        assert in_force["index built"] == 1.0
        assert in_force["volumes loaded"] == timings.MIN_BUDGETS["volumes loaded"]  # cold cache
        assert in_force["view image loaded"] == timings.BUDGETS["view image loaded"]
        assert source.startswith("budgets calibrated on ")
        assert str(path) in source

    def test_a_page_shown_quickly_in_calibration_still_gets_its_floor(self, tmp_path: Path) -> None:
        """A first page opened full screen is slower than any calibration run sees."""
        path = tmp_path / "gui-timings.json"
        timings.write_baseline(path, {"page shown": 0.2}, workers=1)
        in_force, _ = timings.budgets(path)
        assert in_force["page shown"] == timings.MIN_BUDGETS["page shown"]

    def test_budgets_are_the_committed_ones_without_a_baseline(self, tmp_path: Path) -> None:
        in_force, source = timings.budgets(tmp_path / "none.json")
        assert in_force == timings.BUDGETS
        assert source == "the committed budgets"

    def test_calibrate_writes_the_baseline_and_prints_every_kind(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        jsonl = tmp_path / "timings.jsonl"
        timings.record_slowest(jsonl, "a", {"page shown": 0.9})
        monkeypatch.setattr(timings, "BASELINE_FILE", tmp_path / "gui-timings.json")
        assert timings.main(["calibrate", str(jsonl), "4"]) == 0
        out = capsys.readouterr().out
        assert "page shown" in out
        assert "0.9s seen" in out
        assert "not seen, committed budget" in out
        assert timings.read_baseline(tmp_path / "gui-timings.json") is not None
        assert timings.main(["nonsense"]) == 2  # noqa: PLR2004

    def test_drift_is_a_factor_past_the_calibration_and_not_a_mere_tenth(self) -> None:
        calibrated = {"page shown": 0.9, "index built": 0.01, "tree nodes loaded": 0.5}
        seen = {
            "page shown": 1.4,
            "index built": 0.05,
            "tree nodes loaded": 0.7,
            "post tree setup": 9,
        }
        (problem,) = timings.drifted(seen, calibrated)  # only page shown: 1.56x and 0.5s more
        assert problem == "page shown: 1.4s, calibrated 0.9s (1.6x)"
        assert timings.drifted(calibrated, calibrated) == []

    def test_drift_compares_a_recording_with_the_calibration(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        baseline = tmp_path / "gui-timings.json"
        monkeypatch.setattr(timings, "BASELINE_FILE", baseline)
        jsonl = tmp_path / "timings.jsonl"
        timings.record_slowest(jsonl, "a", {"page shown": 0.9})

        assert timings.main(["drift", str(jsonl)]) == 0  # no calibration: nothing to compare
        assert "no calibration" in capsys.readouterr().out

        timings.write_baseline(baseline, {"page shown": 0.9}, workers=4)
        assert timings.main(["drift", str(jsonl)]) == 0
        assert "no drift" in capsys.readouterr().out

        # One stalled worker's sample is the slowest, not a drift.
        timings.record_slowest(jsonl, "b", {"page shown": 2.7})
        timings.record_slowest(jsonl, "c", {"page shown": 0.8})
        assert timings.main(["drift", str(jsonl)]) == 0
        assert "no drift" in capsys.readouterr().out

        # Every test slower is.
        for name in ("a", "b", "c"):
            timings.record_slowest(jsonl, name, {"page shown": 2.0})
        assert timings.main(["drift", str(jsonl)]) == 1
        assert "page shown: 2s, calibrated 0.9s (2.2x)" in capsys.readouterr().out

        assert timings.main(["drift", str(tmp_path / "missing.jsonl")]) == 2  # noqa: PLR2004

    def test_slowest_durations_are_appended_as_json_lines(self, tmp_path: Path) -> None:
        out = tmp_path / "timings.jsonl"
        timings.record_slowest(out, "test_a", {"page shown": 0.2})
        timings.record_slowest(out, "test_b", {})
        lines = [json.loads(ln) for ln in out.read_text().splitlines()]
        assert lines == [
            {"test": "test_a", "slowest": {"page shown": 0.2}},
            {"test": "test_b", "slowest": {}},
        ]


class TestKeepArtifactsIfAsked:
    """--keep-logs saves a passing test's artifacts as a failure's; off, nothing is saved."""

    @pytest.fixture
    def app_boot(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> harness.AppBoot:
        app_boot = harness.AppBoot(scratch=tmp_path, nodeid="test_x.py::test_y")
        monkeypatch.setattr(app_boot, "save_failure_artifacts", lambda: [tmp_path / "test_y.log"])
        return app_boot

    def test_on_it_saves_them(
        self, app_boot: harness.AppBoot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(harness.KEEP_LOGS_ENV_VAR, "1")
        assert app_boot.keep_artifacts_if_asked() == [tmp_path / "test_y.log"]

    @pytest.mark.parametrize("value", [None, "", "0"])
    def test_off_it_saves_nothing(
        self, app_boot: harness.AppBoot, monkeypatch: pytest.MonkeyPatch, value: str | None
    ) -> None:
        if value is None:
            monkeypatch.delenv(harness.KEEP_LOGS_ENV_VAR, raising=False)
        else:
            monkeypatch.setenv(harness.KEEP_LOGS_ENV_VAR, value)
        assert app_boot.keep_artifacts_if_asked() == []


class TestLiveProfileGuardMessage:
    """A live profile changed by a hand-started reader says so, not blames the tests."""

    SINCE = datetime(2026, 9, 27, 16, 36, 58)  # noqa: DTZ001 - the app logs local time

    @staticmethod
    def _live_dir(tmp_path: Path, *starts: str) -> Path:
        log = tmp_path / harness.APP_LOG_IN_CONFIG
        log.parent.mkdir(parents=True)
        log.write_text(
            "".join(
                f"{start}.220 | INFO     | app : __main__:start_logging:109"
                f" - {markers.APP_STARTING}\n{start}.221 | INFO     | app : x - app dir = x.\n"
                for start in starts
            )
        )
        return tmp_path

    def test_runs_started_during_the_session_are_named(self, tmp_path: Path) -> None:
        live = self._live_dir(tmp_path, "2026-09-26 19:58:10", "2026-09-27 16:55:11")
        assert harness.live_runs_since(live / harness.APP_LOG_IN_CONFIG, self.SINCE) == [
            "2026-09-27 16:55:11"
        ]
        message = harness.live_profile_changed_message(["barks-reader.json"], live, self.SINCE)
        assert message.startswith("the GUI tests changed the live profile: ['barks-reader.json']")
        assert (
            "reader was started with the live profile, outside the tests, at 2026-09-27 16:55:11"
            in message
        )

    def test_with_no_such_run_the_message_blames_the_tests_alone(self, tmp_path: Path) -> None:
        live = self._live_dir(tmp_path, "2026-09-26 19:58:10")
        message = harness.live_profile_changed_message(["barks-reader.json"], live, self.SINCE)
        assert "outside the tests" not in message

    def test_no_log_is_no_runs(self, tmp_path: Path) -> None:
        assert harness.live_runs_since(tmp_path / "missing.log", self.SINCE) == []


def _census(widgets: int, textures: int) -> MemoryCensus:
    return MemoryCensus(widgets=widgets, textures=textures, objects=0, rss_mib=0, took_ms=0)


class TestMemoryGrowth:
    """The leak tests' rule: after the warm-up, rounds may add only the slack."""

    def test_within_the_slack_is_no_problem(self) -> None:
        first = _census(900, 800)
        last = _census(900 + memory.WIDGET_SLACK, 800 + memory.TEXTURE_SLACK)
        assert memory.growth_problems(first, last) == []

    def test_fewer_is_no_problem(self) -> None:
        assert memory.growth_problems(_census(900, 800), _census(850, 700)) == []

    def test_past_the_slack_names_each_count(self) -> None:
        first = _census(900, 800)
        last = _census(901 + memory.WIDGET_SLACK, 801 + memory.TEXTURE_SLACK)
        problems = memory.growth_problems(first, last)
        assert [p.split(":")[0] for p in problems] == ["widgets", "textures"]
        assert problems[0] == (
            f"widgets: 900 after the warm-up, {901 + memory.WIDGET_SLACK} after the last round"
        )


class TestLayoutOfAnotherLength:
    """A prebuilt collection can hold fewer pages than its data lists; its layout cannot judge."""

    @pytest.fixture
    def layout(self) -> Iterator[MagicMock]:
        """Stand in a 133-page layout (the collection's data) that calls every page body."""
        stand_in = MagicMock()
        stand_in.page_map = {str(n): n for n in range(133)}
        stand_in.is_inside_body.return_value = True
        with patch.object(persisted, "_layout", return_value=stand_in):
            yield stand_in

    def test_a_layout_of_the_loaded_length_judges(self, layout: MagicMock) -> None:
        assert persisted._page_is_inside_body("All One-Pagers", "43", 133) is True  # noqa: SLF001
        layout.is_inside_body.assert_called_once()

    def test_a_layout_of_another_length_cannot_say(self, layout: MagicMock) -> None:
        """The 43-page prebuilt comic's page 43 is its last: the 133-page layout must not judge."""
        assert persisted._page_is_inside_body("All One-Pagers", "43", 43) is None  # noqa: SLF001
        layout.is_inside_body.assert_not_called()

    @pytest.mark.usefixtures("layout")
    def test_with_no_load_logged_the_layout_judges(self) -> None:
        assert persisted._page_is_inside_body("All One-Pagers", "43", None) is True  # noqa: SLF001

    @pytest.mark.usefixtures("layout")
    def test_the_soaks_read_passes(self, tmp_path: Path) -> None:
        """The overnight soak's read: the last page of the 43-page comic, recorded at the start."""
        title = "All One-Pagers"
        cue = {
            "display_page_num": "43",
            "page_index": 42,
            "page_type": "BODY",
            "last_body_page": "43",
        }
        settings = {"AAA_Settings": {}, title: {"last_read_page": cue}}
        (tmp_path / "barks-reader.json").write_text(json.dumps(settings))
        canned = json.loads((harness.FIXTURES_DIR / "barks-reader-history.json").read_text())
        event = {"id": "f" * 32, "title": title, "last_display_page": "0", "closed_at": "x"}
        canned["events"] = [*canned["events"], event]
        (tmp_path / "barks-reader-history.json").write_text(json.dumps(canned))
        log = "\n".join(
            [
                markers.HISTORY_OPEN_RECORDED.format(title=title),
                markers.COMIC_IMAGES_LOADED.format(count=43, comic="459 All One-Pagers.cbz"),
                markers.PAGE_IMAGE_SHOWN.format(index=42, page_type="BODY", image='"43.jpg"'),
                markers.SHOWED_PAGE.format(index=42, elapsed=17),
                markers.LAST_READ_PAGE_SAVED.format(title=title, page="43"),
                markers.HISTORY_CLOSE_RECORDED.format(title=title),
            ]
        )
        assert persisted.reads_persisted_problems(tmp_path, log) == []


def _placed_line(stamp: str, x: int, width: int = 1280, win_width: int = 2560) -> str:
    """Return a PAGE_PLACED line as the app's log writes it, at `stamp` (HH:MM:SS.mmm)."""
    message = markers.PAGE_PLACED.format(
        width=width, height=1440, x=x, y=0, win_width=win_width, win_height=1440
    )
    return f"2026-10-02 {stamp} | DEBUG    | app : barks_reader.core.page_placement - {message}"


def _reader_line(stamp: str, *, entered: bool = True) -> str:
    """Return the line the reader's screen logs as it comes to rest on show, or leaves."""
    marker = markers.SCREEN_ENTERED if entered else markers.SCREEN_LEFT
    message = marker.format(name="comic_book_reader")
    return f"2026-10-02 {stamp} | DEBUG    | app : barks_reader.ui.reader_screens - {message}"


def _page_shown_line(
    stamp: str, *, page_type: str = "BODY", image: str = '"12.jpg" (from archive)'
) -> str:
    """Return the line the comic reader logs as it shows a page, at `stamp` (HH:MM:SS.mmm)."""
    message = markers.PAGE_IMAGE_SHOWN.format(index=35, page_type=page_type, image=image)
    return f"2026-10-02 {stamp} | DEBUG    | app : barks_reader.ui.comic_book_reader - {message}"


EMPTY_PAGE_SHOWN = f'"{markers.EMPTY_PAGE_IMAGE}" (from override)'


def _on_screen(*lines: str) -> str:
    """Return `lines` as a log in which the reader's screen came on show first."""
    return "\n".join([_reader_line("12:00:00.000"), *lines])


def _census_line(stamp: str, took_ms: int) -> str:
    """Return the line the app logs as it answers a memory census, at `stamp`."""
    message = markers.MEMORY_CENSUS.format(
        request=2, widgets=1988, textures=1483, objects=1256598, rss_mib=685, took_ms=took_ms
    )
    return f"2026-10-02 {stamp} | DEBUG    | app : barks_reader.ui.memory_census - {message}"


class TestPagePlacement:
    def test_a_placement_line_is_read_back_with_its_time(self) -> None:
        (placed,) = harness.page_placements(_placed_line("13:43:30.131", x=640))
        assert (placed.x, placed.width, placed.win_width) == (640, 1280, 2560)
        assert placed.at == datetime(2026, 10, 2, 13, 43, 30, 131000)  # noqa: DTZ001
        assert placed.off_centre == 0

    def test_a_spread_left_past_the_middle_is_off_centre(self) -> None:
        """The layout seen on the macOS guest: the spread's left edge past half way."""
        problems = harness.off_centre_pages(_on_screen(_placed_line("13:43:30.131", x=1400)))
        assert len(problems) == 1
        assert "+760px" in problems[0]

    def test_a_centred_page_and_a_pixel_of_rounding_pass(self) -> None:
        log = _on_screen(_placed_line("13:00:00.000", x=640), _placed_line("13:00:05.000", x=641))
        assert harness.off_centre_pages(log) == []

    def test_a_frame_on_the_way_through_a_resize_is_not_judged(self) -> None:
        """Replaced within the settle time it never stood on screen."""
        log = _on_screen(_placed_line("13:00:00.000", x=1400), _placed_line("13:00:00.300", x=640))
        assert harness.off_centre_pages(log) == []

    def test_a_frame_a_census_held_up_is_not_judged(self) -> None:
        """A frame stood longer only while the test's own census held the app.

        The macOS soak, 2026-10-05: a closing reader's fullscreen-sized frame stood
        1.045s, 952ms of it while the app answered the census.
        """
        log = _on_screen(
            _placed_line("21:15:17.543", x=804, width=954, win_width=838),
            _census_line("21:15:18.576", took_ms=952),
            _placed_line("21:15:18.588", x=0, width=838, win_width=838),
        )
        assert harness.off_centre_pages(log) == []

    def test_a_placement_that_stood_beyond_a_census_is_judged(self) -> None:
        log = _on_screen(
            _placed_line("13:00:00.000", x=1400),
            _census_line("13:00:01.000", took_ms=300),
            _placed_line("13:00:01.500", x=640),
        )
        assert len(harness.off_centre_pages(log)) == 1

    def test_a_placement_that_stood_is_judged_though_a_later_one_is_fine(self) -> None:
        log = _on_screen(_placed_line("13:00:00.000", x=1400), _placed_line("13:00:04.000", x=640))
        assert len(harness.off_centre_pages(log)) == 1

    def test_the_last_placement_stands_while_the_reader_is_on_show(self) -> None:
        log = _on_screen(_placed_line("13:00:00.000", x=640), _placed_line("13:00:00.200", x=-300))
        problems = harness.off_centre_pages(log)
        assert len(problems) == 1
        assert "x=-300" in problems[0]

    def test_a_windowed_page_is_judged_against_its_own_window(self) -> None:
        line = _placed_line("13:00:00.000", x=0, width=838, win_width=838)
        assert harness.off_centre_pages(_on_screen(line)) == []

    def test_a_placement_as_the_reader_slides_in_is_not_judged(self) -> None:
        """The screen moves, not the page: measured mid-transition, then afresh at rest."""
        log = "\n".join(
            [
                _placed_line("19:24:06.608", x=501, width=924),
                _reader_line("19:24:06.780"),
                _placed_line("19:24:06.800", x=818, width=924),
            ]
        )
        assert harness.off_centre_pages(log) == []

    def test_a_placement_after_the_reader_left_is_not_judged(self) -> None:
        """A closing reader laid out in a window that went fullscreen as it left."""
        log = _on_screen(
            _placed_line("19:17:00.000", x=0, width=838, win_width=838),
            _reader_line("19:17:02.500", entered=False),
            _placed_line("19:17:03.158", x=0, width=838),
        )
        assert harness.off_centre_pages(log) == []

    def test_a_placement_the_reader_left_soon_after_is_not_judged(self) -> None:
        log = _on_screen(
            _placed_line("13:00:00.000", x=1400), _reader_line("13:00:00.400", entered=False)
        )
        assert harness.off_centre_pages(log) == []

    def test_a_placement_that_stood_until_the_reader_left_is_judged(self) -> None:
        log = _on_screen(
            _placed_line("13:00:00.000", x=1400), _reader_line("13:00:05.000", entered=False)
        )
        assert len(harness.off_centre_pages(log)) == 1

    def test_the_reader_on_show_is_read_from_its_screen_lines(self) -> None:
        log = "\n".join(
            [
                _reader_line("13:00:00.000"),
                _reader_line("13:00:05.000", entered=False),
                _reader_line("13:00:09.000"),
            ]
        )
        (first, second) = harness.reader_on_screen(log)
        assert first[1] is not None
        assert second[1] is None


def _png(path: Path, size: tuple[int, int], *, drawn: bool) -> Path:
    """Write a PNG `size` big: black, or striped in many colours."""
    image = Image.new("RGB", size)
    if drawn:
        for x in range(size[0]):
            for y in range(size[1]):
                image.putpixel((x, y), ((x * 7) % 256, (y * 5) % 256, (x + y) % 256))
    image.save(path)
    return path


def _blank_page_png(path: Path) -> Path:
    """Write a plain page with a bar of many colours across its top, as a blank page shows."""
    size = (200, 200)
    image = Image.new("RGB", size, (246, 238, 226))
    for x in range(size[0]):
        for y in range(8):
            image.putpixel((x, y), ((x * 5) % 256, (y * 40) % 256, 90))
    image.save(path)
    return path


class TestReaderShowsABlankPage:
    """Whether a final frame of one plain colour may be a blank page, drawn as it should be."""

    def test_the_readers_empty_page_on_show(self) -> None:
        """The Windows VM soak, 2026-10-16: Goto End onto the empty page, then a dropdown."""
        log = _on_screen(_page_shown_line("12:00:01.000", page_type="BODY", image=EMPTY_PAGE_SHOWN))
        assert harness.reader_shows_a_blank_page(log)

    def test_a_prebuilt_comics_blank_page_on_show(self) -> None:
        log = _on_screen(_page_shown_line("12:00:01.000", page_type="BLANK_PAGE"))
        assert harness.reader_shows_a_blank_page(log)

    def test_a_page_of_the_story_is_not(self) -> None:
        log = _on_screen(_page_shown_line("12:00:01.000"))
        assert not harness.reader_shows_a_blank_page(log)

    def test_only_the_last_page_shown_counts(self) -> None:
        log = _on_screen(
            _page_shown_line("12:00:01.000", image=EMPTY_PAGE_SHOWN),
            _page_shown_line("12:00:02.000"),
        )
        assert not harness.reader_shows_a_blank_page(log)

    def test_a_reader_that_has_left_the_screen_shows_nothing(self) -> None:
        log = _on_screen(
            _page_shown_line("12:00:01.000", image=EMPTY_PAGE_SHOWN),
            _reader_line("12:00:02.000", entered=False),
        )
        assert not harness.reader_shows_a_blank_page(log)

    def test_with_no_reader_there_is_no_blank_page(self) -> None:
        assert not harness.reader_shows_a_blank_page("")


class TestLooksBlankOnABlankPage:
    def test_a_blank_page_with_its_bar_drawn_is_drawn(self, tmp_path: Path) -> None:
        capture = _blank_page_png(tmp_path / "page.png")
        stats = shots.render_stats(capture, (*shots.image_size(capture), 0, 0))
        assert stats.dominant_fraction > shots.BLANK_DOMINANT_FRACTION  # mostly one colour
        assert shots.looks_blank(stats), "without the blank page, this reads as not drawn"
        assert not shots.looks_blank(stats, blank_page=True)

    def test_a_flat_window_is_blank_whatever_the_reader_shows(self, tmp_path: Path) -> None:
        capture = _png(tmp_path / "flat.png", (40, 30), drawn=False)
        stats = shots.render_stats(capture, (40, 30, 0, 0))
        assert shots.looks_blank(stats, blank_page=True)

    @pytest.mark.parametrize("margin", [2, 62], ids=["window", "wide full screen"])
    def test_a_blank_page_with_its_bar_hidden_is_drawn(self, tmp_path: Path, margin: int) -> None:
        """The page and its black margins alone (a Linux soak, 2026-12-23)."""
        stats = self._page_and_margins(tmp_path, shots.BLANK_PAGE_COLOUR, margin)
        assert stats.distinct_colours == 2  # noqa: PLR2004 - the page and the margins
        assert shots.looks_blank(stats), "without the blank page, this reads as not drawn"
        assert not shots.looks_blank(stats, blank_page=True)

    @pytest.mark.parametrize("colour", [(0, 0, 0), (255, 255, 255), (128, 128, 128)])
    def test_a_window_without_the_pages_colour_is_blank(
        self, tmp_path: Path, colour: tuple[int, int, int]
    ) -> None:
        stats = self._page_and_margins(tmp_path, colour, 2)
        assert shots.looks_blank(stats, blank_page=True)

    def test_a_sliver_of_the_pages_colour_is_not_a_page(self, tmp_path: Path) -> None:
        stats = self._page_and_margins(tmp_path, shots.BLANK_PAGE_COLOUR, 92)
        assert 0 < stats.blank_page_fraction < shots.BLANK_PAGE_MIN_FRACTION
        assert shots.looks_blank(stats, blank_page=True)

    @staticmethod
    def _page_and_margins(
        tmp_path: Path, colour: tuple[int, int, int], margin: int
    ) -> shots.RenderStats:
        """Judge a window of one plain page between two black margins, 200 pixels wide."""
        size = (200, 100)
        image = Image.new("RGB", size)
        image.paste(colour, (margin, 0, size[0] - margin, size[1]))
        path = tmp_path / "page.png"
        image.save(path)
        return shots.render_stats(path, (*size, 0, 0))


class TestFinalFrame:
    """The final frame is the app's own, drawn again off screen; the screen's if it cannot."""

    class _Driver:
        def __init__(self, *, frame: Path | None, screen: Path | None, log: str = "") -> None:
            self.frame = frame
            self.screen = screen
            self.shots: list[Path] = []
            folder = next(path for path in (frame, screen) if path is not None).parent
            self.log_path = folder / "app.log"
            self.log_path.write_text(log, encoding="utf-8")

        def window_geometry(self) -> tuple[int, int, int, int]:
            return (40, 30, 500, 600)

        def frame_capture(self, path: Path, _request: str) -> Path:
            if self.frame is None:
                msg = "beat stalled"
                raise gd.DriverError(msg)
            shutil.copyfile(self.frame, path)
            return path

        def shot(self, path: Path) -> Path:
            if self.screen is None:
                msg = "no display"
                raise gd.DriverError(msg)
            self.shots.append(path)
            shutil.copyfile(self.screen, path)
            return path

    @pytest.fixture
    def app_boot(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> harness.AppBoot:
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        app_boot = harness.AppBoot(scratch=scratch, nodeid="test_x.py::test_y")
        monkeypatch.setattr(app_boot, "save_failure_artifacts", lambda: [tmp_path / "test_y.png"])
        return app_boot

    def test_the_apps_frame_is_judged_though_the_screen_reads_black(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        """The Windows soak: a fullscreen reader showing a page, a black screen capture."""
        driver = self._Driver(
            frame=_png(tmp_path / "frame.png", (40, 30), drawn=True),
            screen=_png(tmp_path / "screen.png", (40, 30), drawn=False),
        )
        app_boot.driver = driver  # ty: ignore[invalid-assignment]

        app_boot.assert_render_not_blank()

        assert driver.shots == []

    def test_a_blank_frame_from_the_app_fails(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        app_boot.driver = self._Driver(  # ty: ignore[invalid-assignment]
            frame=_png(tmp_path / "frame.png", (40, 30), drawn=False), screen=None
        )
        with pytest.raises(AssertionError, match="the final frame looks blank"):
            app_boot.assert_render_not_blank()

    def test_a_frame_the_window_size_in_other_units_is_judged_whole(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        """A frame in pixels for a window measured in points (a Retina Mac) is not cropped."""
        app_boot.driver = self._Driver(  # ty: ignore[invalid-assignment]
            frame=_png(tmp_path / "frame.png", (80, 60), drawn=True), screen=None
        )
        app_boot.assert_render_not_blank()

    def test_without_an_answer_the_screen_is_judged(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        driver = self._Driver(frame=None, screen=_png(tmp_path / "s.png", (40, 30), drawn=False))
        app_boot.driver = driver  # ty: ignore[invalid-assignment]

        with pytest.raises(AssertionError, match="the final frame looks blank"):
            app_boot.assert_render_not_blank()

        assert driver.shots == [app_boot.scratch / "final-frame.png"]

    def test_a_blank_page_on_show_with_its_bar_drawn_passes(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        app_boot.driver = self._Driver(  # ty: ignore[invalid-assignment]
            frame=_blank_page_png(tmp_path / "frame.png"),
            screen=None,
            log=_on_screen(_page_shown_line("12:00:01.000", image=EMPTY_PAGE_SHOWN)),
        )
        app_boot.assert_render_not_blank()

    def test_the_same_frame_with_a_story_page_on_show_fails(
        self, app_boot: harness.AppBoot, tmp_path: Path
    ) -> None:
        app_boot.driver = self._Driver(  # ty: ignore[invalid-assignment]
            frame=_blank_page_png(tmp_path / "frame.png"),
            screen=None,
            log=_on_screen(_page_shown_line("12:00:01.000")),
        )
        with pytest.raises(AssertionError, match="the final frame looks blank"):
            app_boot.assert_render_not_blank()

    def test_the_apps_frame_is_kept_with_a_failures_artifacts(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        _png(scratch / "final-frame.png", (4, 3), drawn=True)
        out = tmp_path / "artifacts"
        out.mkdir()
        monkeypatch.setattr(harness, "artifacts_dir", lambda: out)
        app_boot = harness.AppBoot(scratch=scratch, nodeid="test_x.py::test_y")

        saved = app_boot.save_failure_artifacts()

        assert out / "test_y-frame.png" in saved
        assert (out / "test_y-frame.png").read_bytes() == (scratch / "final-frame.png").read_bytes()

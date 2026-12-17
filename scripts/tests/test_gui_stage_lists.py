"""The overnight GUI run still tests every setting, and measures the suite alone.

The settings matrix puts several settings in one pass, so a setting dropped from a
variant would go untested without any run failing: what the variants must cover between
them is written out here. The overnight runner is driven with stand-ins for the scripts
it calls, each writing down how it was called.
"""

# cspell:ignore pytestmark

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent

# The runners are Linux's alone, and macOS's own bash is too old for them.
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the runners are for Linux")

# Each setting, and the values the variants must give it between them.
COVERED = {
    "color_theme": {"Four Color", "Duckburg"},
    "main_screen_layout": {"Two-page spread"},
    "use_virtual_keyboard": {"1"},
    "show_tree_view_title_info": {"0"},
    "show_fun_view_title_info": {"0"},
    "use_harpies": {"1"},
    "use_deah": {"1"},
    "use_blank_eyeballs": {"1"},
    "use_glk_firebug_ending": {"1"},
    "use_png_images": {"0", "1"},
    "use_prebuilt_comics": {"0", "1"},
}
STAGES = [
    "suite",
    "matrix",
    "notes-fit",
    "touch",
    "soak",
    "spread-soak",
    "built-app",
    "built-app-matrix",
    "built-app-soak",
]

# Stands in for a script the runner calls: a line of the stand-in's name, what
# coverage it was asked for and its arguments.
RECORDER = """#!/usr/bin/env bash
echo "$(basename "$0")|${BARKS_PROBE_COVERAGE:-off}|$*" >> "CALLS"
"""


def _run(script: Path, *args: str, **env: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["bash", str(script), *args],  # noqa: S607
        capture_output=True,
        text=True,
        env={**os.environ, **env},
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def _variants() -> dict[str, tuple[dict[str, str], str]]:
    """Return each variant's settings and what --list says after them, by name."""
    variants = {}
    for line in _run(SCRIPTS / "run_gui_matrix.sh", "--list").splitlines():
        name, rest = line.split(maxsplit=1)
        settings, _, screen = rest.partition(" (on a ")
        variants[name] = (dict(entry.split("=", 1) for entry in settings.split(";")), screen)
    return variants


class TestMatrixVariants:
    def test_every_setting_is_still_run_by_some_variant(self) -> None:
        given: dict[str, set[str]] = {}
        for settings, _ in _variants().values():
            for key, value in settings.items():
                given.setdefault(key, set()).add(value)
        assert given == COVERED

    def test_the_spread_and_the_single_page_each_get_a_1080p_screen(self) -> None:
        on_1080p = {
            settings.get("main_screen_layout", "single page")
            for settings, screen in _variants().values()
            if screen.startswith("1920x1080")
        }
        assert on_1080p == {"Two-page spread", "single page"}


class _Overnight(NamedTuple):
    """One run against the stand-ins: its output, and each call's script, coverage and arguments."""

    output: str
    calls: list[list[str]]


class TestOvernightStages:
    @pytest.fixture
    def overnight(self, tmp_path: Path) -> _Overnight:
        """Run every stage, the built app's too, against stand-ins for the scripts it calls."""
        scripts = tmp_path / "scripts"
        scripts.mkdir()
        for name in ("run_gui_overnight.sh", "_gui_run.sh"):
            shutil.copy(SCRIPTS / name, scripts / name)
        record = tmp_path / "calls.txt"
        for name in ("run_gui_tests.sh", "run_gui_matrix.sh", "gui-probe.sh"):
            (scripts / name).write_text(RECORDER.replace("CALLS", str(record)), encoding="utf-8")
        app = _executable(tmp_path / "built-reader", "")
        # An inhibitor refused its lock, as on CI's runners: gone before the run ends.
        _executable(tmp_path / "bin" / "systemd-inhibit", "#!/usr/bin/env bash\nexit 1\n")
        output = _run(
            scripts / "run_gui_overnight.sh",
            "--app",
            str(app),
            BARKS_PROBE_COVERAGE="measured",
            BARKS_OVERNIGHT_SOAK_SEEDS="1",
            PATH=f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
        )
        lines = record.read_text(encoding="utf-8").splitlines()
        calls = [line.split("|") for line in lines if not line.startswith("gui-probe.sh")]
        return _Overnight(output, calls)

    def test_only_the_first_pass_of_the_suite_is_measured(self, overnight: _Overnight) -> None:
        first, *rest = overnight.calls
        assert first == ["run_gui_tests.sh", "measured", "--headless --progress"]
        assert {coverage for _, coverage, _ in rest} == {"off"}

    def test_the_matrix_runs_on_the_workspace_app_and_on_the_build(
        self, overnight: _Overnight, tmp_path: Path
    ) -> None:
        matrix = [args for script, _, args in overnight.calls if script == "run_gui_matrix.sh"]
        assert matrix == ["--progress", f"--progress --app {tmp_path / 'built-reader'}"]

    def test_every_stage_runs_and_is_described_in_the_list(self, overnight: _Overnight) -> None:
        assert f"{len(STAGES)} stages: {' '.join(STAGES)}" in overnight.output
        listed = _run(SCRIPTS / "run_gui_overnight.sh", "--list")
        assert [line.split()[0] for line in listed.splitlines() if _names_a_stage(line)] == STAGES


def _executable(path: Path, text: str) -> Path:
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
    return path


def _names_a_stage(line: str) -> bool:
    """Say whether a line of --list opens a stage's entry (two spaces, then its name)."""
    return line.startswith("  ") and not line.startswith("   ")

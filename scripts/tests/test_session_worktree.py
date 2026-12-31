"""The session folders: scripts/session-worktree.sh, in throwaway repositories.

`uv` is a stand-in, so nothing is installed.
"""

# cspell:ignore pytestmark

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from script_test_helpers import git, write_tree

if TYPE_CHECKING:
    from collections.abc import Callable

    Session = Callable[..., subprocess.CompletedProcess[str]]

pytestmark = [
    pytest.mark.skipif(sys.platform != "linux", reason="the session folders are for Linux"),
    pytest.mark.usefixtures("no_outer_git"),
]

SCRIPT = Path(__file__).resolve().parent.parent / "session-worktree.sh"
IGNORED = """.env.runtime
.benchmarks/
.claude/*
_version.py
get_panel_bytes.py
build/
"""
NEEDED = {
    ".env.runtime": "KEY=1\n",
    ".benchmarks/0001_baseline.json": "{}",
    "src/comic-utils/src/comic_utils/get_panel_bytes.py": "",
    "src/barks-reader/src/barks_reader/_version.py": "",
}
UI = "src/barks-reader/src/barks_reader/ui/screen.py"
OTHER_UI = "src/barks-reader/src/barks_reader/ui/popup.py"
CORE = "src/barks-reader/src/barks_reader/core/tags.py"
CPI = "src/comic-utils/src/comic_utils/cpi.py"


@pytest.fixture
def main(tmp_path: Path) -> Path:
    """Make the main folder: a repository on main, with what git does not carry beside it."""
    main = write_tree(
        tmp_path / "reader",
        {
            ".gitignore": IGNORED,
            UI: "a = 1\n",
            OTHER_UI: "b = 1\n",
            CORE: "c = 1\n",
            "a.md": "a\n",
            CPI: "",
        },
    )
    git(main, "init", "-q", "-b", "main")
    git(main, "add", ".")
    git(main, "commit", "-q", "-m", "first")
    write_tree(main, NEEDED)
    write_tree(
        tmp_path, {"barks-wiki/okf/index.md": "wiki", "bin/uv": "#!/bin/sh\nexit $UV_EXIT\n"}
    )
    (tmp_path / "bin" / "uv").chmod(0o755)
    return main


@pytest.fixture
def session(main: Path, tmp_path: Path) -> Session:
    """Run the script, in the main folder unless told another."""

    def _session(
        *args: str, cwd: Path = main, uv_exit: int = 0
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            ["bash", str(SCRIPT), *args],  # noqa: S607
            cwd=cwd,
            env={
                **os.environ,
                "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
                "UV_EXIT": str(uv_exit),
            },
            capture_output=True,
            text=True,
            check=False,
        )

    return _session


@pytest.fixture
def wall(main: Path, session: Session) -> Path:
    """Start a session folder called splash-wall."""
    done = session("start", "splash-wall")
    assert done.returncode == 0, done.stderr
    folder = main / ".claude" / "worktrees" / "splash-wall"
    assert done.stdout.strip() == str(folder)
    return folder


def _commit(folder: Path, name: str, text: str = "changed\n") -> str:
    write_tree(folder, {name: text})
    git(folder, "add", name)
    git(folder, "commit", "-q", "-m", f"change {Path(name).name}")
    return git(folder, "rev-parse", "HEAD")


def _head(folder: Path) -> str:
    return git(folder, "rev-parse", "HEAD")


class TestStart:
    def test_the_folder_is_at_main_with_all_it_needs(self, main: Path, wall: Path) -> None:
        assert _head(wall) == _head(main)
        assert git(wall, "branch", "--show-current") == "session/splash-wall"
        for name, text in NEEDED.items():
            assert (wall / name).read_text() == text
        assert (wall / ".." / "barks-wiki" / "okf" / "index.md").read_text() == "wiki"
        assert git(wall, "status", "--porcelain") == ""
        assert git(main, "status", "--porcelain") == ""

    def test_a_name_in_use_or_not_plain_is_refused(self, wall: Path, session: Session) -> None:
        assert "is there already" in session("start", wall.name).stderr
        assert "small letters" in session("start", "../Wall").stderr

    def test_a_failed_install_leaves_nothing_behind(self, main: Path, session: Session) -> None:
        done = session("start", "bad", uv_exit=1)
        assert done.returncode == 1
        assert not (main / ".claude" / "worktrees" / "bad").exists()
        assert "session/" not in git(main, "branch")
        assert session("start", "bad").returncode == 0

    def test_a_missing_file_is_said(self, main: Path, session: Session) -> None:
        (main / ".env.runtime").unlink()
        done = session("start", "bare")
        assert done.returncode == 0
        assert "has no .env.runtime to copy" in done.stderr


class TestList:
    def test_each_folder_with_its_work_and_no_sibling(
        self, main: Path, wall: Path, session: Session
    ) -> None:
        base = git(main, "rev-parse", "--short", "HEAD")
        _commit(wall, CORE)
        write_tree(wall, {"new.py": "", "a.md": "edited"})
        _commit(main, "b.md")
        assert session("list").stdout == (
            f"splash-wall          from {base}, 1 commit(s) not on main, 2 file(s) uncommitted; "
            "main has moved 1 since\n"
        )

    def test_none(self, session: Session) -> None:
        assert session("list").stdout == "no session folders\n"


class TestLand:
    def test_the_commits_go_on_main(self, main: Path, wall: Path, session: Session) -> None:
        _commit(wall, CORE)
        head = _commit(wall, UI)
        done = session("land", cwd=wall)
        assert done.returncode == 0, done.stderr
        assert _head(main) == head
        assert (main / UI).read_text() == "changed\n"
        assert "change tags.py" in done.stdout
        assert "uv sync" not in done.stdout
        assert "nothing to land" in session("land", wall.name).stdout

    def test_changed_packages_are_said(self, wall: Path, session: Session) -> None:
        _commit(wall, "uv.lock")
        assert "run 'uv sync --locked'" in session("land", wall.name).stdout

    def test_unfinished_work_in_main_stays_and_only_stops_its_own_file(
        self, main: Path, wall: Path, session: Session
    ) -> None:
        write_tree(main, {"a.md": "ticked\n", "plan.md": "new\n"})
        git(main, "add", "a.md")
        head = _commit(wall, CORE)
        assert session("land", wall.name).returncode == 0
        assert _head(main) == head
        assert (main / "a.md").read_text() == "ticked\n"

        _commit(wall, "a.md")
        done = session("land", wall.name)
        assert done.returncode != 0
        assert "a.md" in done.stderr
        assert _head(main) == head
        assert (main / "a.md").read_text() == "ticked\n"

    def test_uncommitted_work_in_the_session_is_not_left_out(
        self, main: Path, wall: Path, session: Session
    ) -> None:
        before = _head(main)
        _commit(wall, CORE)
        write_tree(wall, {"new.py": ""})
        done = session("land", wall.name)
        assert done.returncode == 1
        assert "new.py" in done.stderr
        assert _head(main) == before

    @pytest.mark.parametrize(
        ("on_main", "gui_too"), [(OTHER_UI, True), (CORE, False)], ids=["both ui", "one ui"]
    )
    def test_when_main_has_moved_it_says_what_to_run_again(
        self, on_main: str, gui_too: bool, main: Path, wall: Path, session: Session
    ) -> None:
        _commit(wall, UI)
        moved = _commit(main, on_main)
        done = session("land", wall.name)
        assert done.returncode == 1
        assert _head(main) == moved
        assert f"git -C {wall} rebase main" in done.stderr
        assert "the unit tests and the static checks" in done.stderr
        assert ("the GUI tests" in done.stderr) is gui_too

        git(wall, "rebase", "-q", "main")
        assert session("land", wall.name).returncode == 0

    def test_the_main_folder_must_be_on_main(
        self, main: Path, wall: Path, session: Session
    ) -> None:
        _commit(wall, CORE)
        git(main, "switch", "-q", "-c", "other")
        assert "not on main" in session("land", wall.name).stderr

    def test_the_main_folder_is_no_session(self, session: Session) -> None:
        assert "not in a session folder" in session("land").stderr


class TestRemove:
    def test_a_landed_folder_and_its_branch_go(
        self, main: Path, wall: Path, session: Session, tmp_path: Path
    ) -> None:
        _commit(wall, CORE)
        session("land", wall.name)
        done = session("remove", wall.name)
        assert done.returncode == 0, done.stderr
        assert not wall.exists()
        assert "session/" not in git(main, "branch")
        assert (tmp_path / "barks-wiki" / "okf" / "index.md").exists()

    def test_work_that_would_be_lost_keeps_it(self, wall: Path, session: Session) -> None:
        write_tree(wall, {"new.py": ""})
        assert "uncommitted work" in session("remove", wall.name).stderr
        _commit(wall, "new.py")
        assert "commits that are not on main" in session("remove", wall.name).stderr
        assert wall.exists()

    def test_a_process_working_in_it_keeps_it(self, wall: Path, session: Session) -> None:
        sleep = shutil.which("sleep")
        assert sleep is not None
        with subprocess.Popen([sleep, "60"], cwd=wall / "src") as process:  # noqa: S603
            done = session("remove", wall.name)
            process.kill()
        assert done.returncode == 1
        assert f"{process.pid} {sleep} 60" in done.stderr
        assert wall.exists()

    def test_hooks_that_run_from_it_keep_it(self, main: Path, wall: Path, session: Session) -> None:
        (main / ".git" / "hooks" / "pre-commit").write_text(f'PREK="{wall}/.venv/bin/prek"\n')
        assert "git hooks run from splash-wall" in session("remove", wall.name).stderr
        assert wall.exists()

    def test_only_a_session_folder(self, wall: Path, session: Session) -> None:
        assert "no session folder called barks-wiki" in session("remove", "barks-wiki").stderr
        assert "small letters" in session("remove", "../..").stderr
        assert wall.exists()


def test_anything_else_shows_how_to_use_it(session: Session) -> None:
    done = session("tidy")
    assert done.returncode == 2  # noqa: PLR2004
    assert "session-worktree.sh land [NAME]" in done.stderr

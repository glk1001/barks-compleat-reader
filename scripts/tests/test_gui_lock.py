"""The queue for GUI runs and benchmarks: scripts/_gui_lock.sh and the scripts that use it.

The real runners take the lock; `uv`, the probe and the clock check are stand-ins, so
no app starts. Every test has a lock folder of its own.
"""

# cspell:ignore pytestmark

from __future__ import annotations

import contextlib
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

import gui_driver
import pytest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    Start = Callable[..., subprocess.Popen[str]]

# flock and /proc: the queue is for the Linux machines alone.
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the queue is Linux only")

SCRIPTS = Path(__file__).resolve().parent.parent
RUNNERS = {
    "run_gui_tests": ("run_gui_tests.sh", "a GUI run"),
    "run_benchmark": ("run_benchmark.sh", "a benchmark"),
    "record_benchmark_baseline": ("record_benchmark_baseline.sh", "a benchmark recording"),
}
BUSY = 75
SOON = 20.0
# pytest's stand-in: leaves a child behind as the probe leaves an X server (Python closes the
# lock for it, as pytest does), notes that it began, and runs until it is let go. The note is
# last: a test that has seen it reads the child's file.
STAND_IN = f"""#!{sys.executable}
import os, pathlib, subprocess, sys, time
here = pathlib.Path({{here!r}})
child = subprocess.Popen(
    ["sleep", "60"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
(here / "child").write_text(str(child.pid))
with (here / "log").open("a") as log:
    log.write(f"began {{{{os.getpid()}}}}\\n")
while not (here / "go").exists():
    time.sleep(0.02)
with (here / "log").open("a") as log:
    log.write("ended\\n")
"""


def _wait_for(ready: Callable[[], bool], what: str) -> None:
    deadline = time.monotonic() + SOON
    while not ready():
        assert time.monotonic() < deadline, f"never came: {what}"
        time.sleep(0.02)


def _write_script(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Lay out a session folder with the real runners and stand-ins for what they start."""
    repo = tmp_path / ".claude" / "worktrees" / "splash-wall"
    scripts = repo / "scripts"
    scripts.mkdir(parents=True)
    for name in (*(file for file, _ in RUNNERS.values()), "_gui_lock.sh", "_gui_run.sh"):
        shutil.copy(SCRIPTS / name, scripts / name)
    for name in ("_show_cmd.sh", "gui-queue.sh"):
        shutil.copy(SCRIPTS / name, scripts / name)
    _write_script(scripts / "gui-probe.sh", "#!/usr/bin/env bash\n")
    _write_script(scripts / "_benchmark_cpu_guard.sh", "require_stable_cpu() { :; }\n")
    _write_script(repo / ".benchmarks" / "0001_baseline.json", "{}")
    _write_script(repo / "bin" / "uv", STAND_IN.format(here=str(repo)))
    return repo


@pytest.fixture
def start(repo: Path, tmp_path: Path) -> Iterator[Start]:
    """Start a script of `repo` in the background, and leave nothing running after the test."""
    started: list[subprocess.Popen[str]] = []

    def _start(script: str, *args: str, **env: str) -> subprocess.Popen[str]:
        process = subprocess.Popen(  # noqa: S603
            ["bash", str(repo / "scripts" / script), *args],  # noqa: S607
            cwd=repo,
            env={
                **{k: v for k, v in os.environ.items() if not k.startswith("BARKS_")},
                "PATH": f"{repo / 'bin'}{os.pathsep}{os.environ['PATH']}",
                "BARKS_GUI_LOCK_DIR": str(tmp_path / "lock"),
                # Any executable: it stands in for the app, so the generated modules a
                # workspace run needs are not asked for.
                "BARKS_PROBE_APP": sys.executable,
                **env,
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        started.append(process)
        return process

    yield _start
    (repo / "go").touch()
    for process in started:
        _kill(-process.pid)
        process.communicate()
    if (repo / "child").exists():
        _kill(int((repo / "child").read_text()))


def _kill(pid: int) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, signal.SIGKILL)


def _alive(pid: int) -> bool:
    try:
        # A zombie is gone as far as the lock goes.
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except FileNotFoundError:
        return False


def _log(repo: Path) -> list[str]:
    log = repo / "log"
    return log.read_text().splitlines() if log.exists() else []


def _begun(repo: Path) -> list[int]:
    """Return the pid of each stand-in for pytest that has begun."""
    return [int(line.split()[1]) for line in _log(repo) if line.startswith("began ")]


def _hold(repo: Path, start: Start, script: str = "run_gui_tests.sh") -> subprocess.Popen[str]:
    """Start a run and wait until its tests are going."""
    holder = start(script)
    _wait_for(lambda: len(_begun(repo)) == 1, "the first run's tests")
    return holder


def _queue(start: Start) -> list[str]:
    return start("gui-queue.sh").communicate(timeout=SOON)[0].splitlines()


@pytest.mark.parametrize("name", RUNNERS)
class TestEveryRunner:
    def test_it_waits_for_the_run_before_it_and_names_it(
        self, name: str, repo: Path, start: Start
    ) -> None:
        holder = _hold(repo, start)
        script, what = RUNNERS[name]
        waiter = start(script)
        _wait_for(lambda: any(what in line for line in _queue(start)[1:]), "the waiting run")
        assert len(_begun(repo)) == 1

        (repo / "go").touch()
        output = waiter.communicate(timeout=SOON)[0]

        assert holder.wait(timeout=SOON) == 0
        assert waiter.returncode == 0, output
        assert [line.split()[0] for line in _log(repo)] == ["began", "ended"] * 2
        assert re.search(
            rf"^{name}: waiting for a GUI run started \d\d:\d\d in worktrees/splash-wall "
            rf"\(pid {holder.pid}\)$",
            output,
            re.MULTILINE,
        )
        assert re.search(rf"^{name}: its turn came after \d+s$", output, re.MULTILINE)

    def test_it_has_the_lock_while_it_runs(self, name: str, repo: Path, start: Start) -> None:
        script, what = RUNNERS[name]
        holder = _hold(repo, start, script)
        running, *waiting = _queue(start)
        assert re.fullmatch(
            rf"running: {what} started \d\d:\d\d in worktrees/splash-wall \(pid {holder.pid}\)",
            running,
        )
        assert waiting == []

    def test_no_wait_gives_up_at_once(self, name: str, repo: Path, start: Start) -> None:
        _hold(repo, start)
        output = (late := start(RUNNERS[name][0], "--no-wait")).communicate(timeout=SOON)[0]
        assert late.returncode == BUSY
        assert f"{name}: not started: the machine is taken by a GUI run started" in output
        assert len(_begun(repo)) == 1


class TestTheWait:
    def test_a_limit_ends_it(self, repo: Path, start: Start) -> None:
        _hold(repo, start)
        output = (late := start("run_benchmark.sh", BARKS_GUI_LOCK_WAIT="1")).communicate(
            timeout=SOON
        )[0]
        assert late.returncode == BUSY
        assert "run_benchmark: gave up after 1s" in output
        assert len(_begun(repo)) == 1
        assert len(_queue(start)) == 1

    def test_a_limit_that_is_no_number_is_refused(self, start: Start) -> None:
        output = (run := start("run_benchmark.sh", BARKS_GUI_LOCK_WAIT="1h")).communicate(
            timeout=SOON
        )[0]
        assert run.returncode not in (0, BUSY)
        assert "BARKS_GUI_LOCK_WAIT must be whole seconds, not '1h'" in output

    def test_one_stopped_while_it_waits_leaves_the_queue(self, repo: Path, start: Start) -> None:
        _hold(repo, start)
        waiter = start("run_benchmark.sh")
        _wait_for(lambda: len(_queue(start)) == 2, "the waiting run")  # noqa: PLR2004
        waiter.terminate()
        waiter.wait(timeout=SOON)
        assert len(_queue(start)) == 1

    def test_nothing_running_is_said(self, start: Start) -> None:
        assert _queue(start) == ["running: nothing"]

    def test_without_a_lock_folder_a_run_starts_and_says_so(
        self, repo: Path, tmp_path: Path, start: Start
    ) -> None:
        (tmp_path / "lock").write_text("a file where the folder should be")
        (repo / "go").touch()
        output = (run := start("run_benchmark.sh")).communicate(timeout=SOON)[0]
        assert run.returncode == 0
        assert "WARNING no queue here" in output


class TestAKilledRun:
    def test_what_its_tests_left_behind_does_not_hold_the_lock(
        self, repo: Path, start: Start
    ) -> None:
        holder = _hold(repo, start)
        child = int((repo / "child").read_text())
        _kill(-holder.pid)
        holder.wait(timeout=SOON)
        _wait_for(lambda: _queue(start) == ["running: nothing"], "the lock's release")
        assert _alive(child)

    def test_its_tests_still_going_keep_the_next_run_waiting(
        self, repo: Path, start: Start
    ) -> None:
        holder = _hold(repo, start)
        holder.kill()
        holder.wait(timeout=SOON)
        assert _alive(_begun(repo)[0])
        assert f"(pid {holder.pid} was killed, but its tests are still going)" in _queue(start)[0]

        waiter = start("run_benchmark.sh")
        _wait_for(lambda: len(_queue(start)) == 2, "the waiting run")  # noqa: PLR2004
        (repo / "go").touch()
        assert waiter.wait(timeout=SOON) == 0


class TestAnAppOpenedByHand:
    """The real gui-probe.sh, on a PATH without an X server: a start let through ends there."""

    LET_THROUGH = "missing required tool"

    @pytest.fixture
    def probe(self, repo: Path, start: Start, tmp_path: Path) -> Callable[..., str]:
        real = repo / "scripts" / "probe.sh"
        shutil.copy(SCRIPTS / "gui-probe.sh", real)
        tools = tmp_path / "tools"
        tools.mkdir()
        for tool in ("bash", "cat", "date", "dirname", "flock", "md5sum", "mkdir", "rm", "sleep"):
            found = shutil.which(tool)
            assert found is not None, tool
            (tools / tool).symlink_to(found)

        def _probe(*args: str, **env: str) -> str:
            run = start("probe.sh", *args, PATH=str(tools), BARKS_PROBE_ORIGIN="0,0", **env)
            return run.communicate(timeout=SOON)[0]

        return _probe

    def test_it_is_refused_while_a_run_has_the_machine(
        self, repo: Path, start: Start, probe: Callable[..., str]
    ) -> None:
        holder = _hold(repo, start)
        output = probe("start")
        assert "not started beside a GUI run started" in output
        assert f"(pid {holder.pid}): 'start --wait' waits for it" in output
        assert self.LET_THROUGH not in output

    @pytest.mark.parametrize(
        ("args", "env"),
        [(("--beside",), {}), ((), {"BARKS_PROBE_OWNER_PID": "1"})],
        ids=["beside", "a run's own"],
    )
    def test_it_starts_beside_one_when_told_to_or_when_it_is_the_run_s_own(
        self,
        args: Sequence[str],
        env: dict[str, str],
        repo: Path,
        start: Start,
        probe: Callable[..., str],
    ) -> None:
        _hold(repo, start)
        assert self.LET_THROUGH in probe("start", *args, **env)

    def test_with_nothing_running_it_starts(self, probe: Callable[..., str]) -> None:
        assert self.LET_THROUGH in probe("start")

    def test_wait_starts_it_after_the_run_and_does_not_keep_the_lock(
        self, repo: Path, start: Start, probe: Callable[..., str]
    ) -> None:
        _hold(repo, start)
        assert "gave up after 1s" in probe("start", "--wait", BARKS_GUI_LOCK_WAIT="1")
        (repo / "go").touch()
        assert self.LET_THROUGH in probe("start", "--wait")
        assert _queue(start) == ["running: nothing"]

    def test_the_driver_and_the_probe_work_out_the_same_display(
        self, repo: Path, probe: Callable[..., str]
    ) -> None:
        display = probe("display").strip()
        assert display == gui_driver.default_display(repo.resolve())
        assert re.fullmatch(r":[1-9]\d\d", display)
        assert probe("display", BARKS_PROBE_DISPLAY=":7").strip() == ":7"

    def test_another_checkout_has_another_display(self, tmp_path: Path) -> None:
        displays = {gui_driver.default_display(tmp_path / name) for name in ("one", "two", "three")}
        assert len(displays) > 1

"""The durations the app logs, held to a loose budget: a startup or load regression fails a test.

The app times its own work - the tree build and the setup after it, every view
image, a comic's pages and each page shown, the volumes, the index - and logs
each with an ``{elapsed}`` field ("2.4s" or "12ms"). The benchmarks see only
core functions; these lines see the app as it runs.

A budget is about three times the slowest that duration was seen, and never
under a second. Which "seen": this machine's, when ``run_gui_tests.sh
--calibrate`` has written ``.benchmarks/gui-timings.json`` (gitignored, like
the benchmark baseline beside it); the committed ``BUDGETS`` otherwise, which
came from the desktop that built the suite. A laptop calibrates once and its
budgets fit it.

A duration a memory census ran into is not held to its budget, nor calibrated
from: the census is the test's own full garbage collection (``barks_gui.memory``),
which stops the app for up to seconds. A soak walk takes one every hundred keys,
and one that landed during a comic's load took it from five seconds to 7.5.

A duration the tree's rows got in the way of is given more: the tree makes a
node's rows all at once on the app's one thread, the first time the node is
opened or jumped into, and an image loaded meanwhile is not set until they are
drawn. Its budget grows by ROW_ALLOWANCE_SECS for each row built as it began
(`rows_built`), so a jump into the largest year range is held to what its 138
rows take, and a load that met no new rows to what a load takes.

A busy machine is not a regression: the check is skipped, with a warning that
says so, when the one-minute load average is above what the machine and the
run's own workers account for (a six-process image job once stretched boot
image loads from a fraction of a second to eight). ``BARKS_GUI_NO_BUDGETS=1``
turns the check off for a run, and ``BARKS_GUI_TIMINGS=<file>`` appends each
test's slowest durations to that file as JSON lines, which ``--calibrate``
folds into the baseline.
"""

# cspell:ignore getloadavg gethostname

from __future__ import annotations

import datetime as dt
import json
import os
import re
import socket
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from barks_gui.logs import messages
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import capture

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

NO_BUDGETS_ENV_VAR = "BARKS_GUI_NO_BUDGETS"
TIMINGS_FILE_ENV_VAR = "BARKS_GUI_TIMINGS"
# Set by run_gui_tests.sh: how many workers this run has, for the load rule.
WORKERS_ENV_VAR = "BARKS_GUI_WORKER_COUNT"

REPO_ROOT = Path(__file__).resolve().parents[5]
# Written by `run_gui_tests.sh --calibrate`; read whenever it exists.
BASELINE_FILE = REPO_ROOT / ".benchmarks" / "gui-timings.json"
BUDGET_FACTOR = 3.0
MIN_BUDGET_SECS = 1.0
# Floors above the minimum for a kind whose calibration run cannot see its
# worst case: the volumes are read from a warm cache in a run (0.2s), and
# from disk after a reboot. A comic's first page opened full screen is drawn
# at the screen's size while the loader's threads build the rest: on the Mac
# guest's software OpenGL, 1.4s in 2 of 24 nights (test_fullscreen, from
# 2026-10-03), against a calibrated slowest of 0.2s.
MIN_BUDGETS: dict[str, float] = {"volumes loaded": 10.0, "page shown": 2.0}
# What each tree row built in a duration's way adds to its budget. About three
# times the slowest seen, as for a budget: a jump into '1958-1961', 138 rows, 22
# seconds after the boot, set its title's inset 5.2s later on the desktop that
# built the suite (headless, four workers, 2026-12-08; 38ms a row), where the
# same jump into rows already built took 0.2s. Alone, that app took 2.5s: half
# a second making the rows and the rest making and drawing their text.
ROW_ALLOWANCE_SECS = 0.08
# How long before a duration began its rows may have been built and still count:
# the load is asked for in the same call that built them, a few hundredths of a
# second on, and the elapsed field it is worked back from is rounded to a tenth.
ROWS_JUST_BUILT_SECS = 0.5
# The load one headless worker adds (its Xvfb, the app and its image threads):
# a four-worker run took a quiet 16-core machine to about 12.
PER_WORKER_LOAD = 3.0
# `drift`: the overnight run's early warning, well inside a budget's
# BUDGET_FACTOR. A kind has drifted when its DRIFT_RANK-th slowest test is this
# many times the calibrated slowest and at least DRIFT_MIN_SECS more. Not the
# slowest: one worker starved of the CPU for a moment doubles one sample (a
# title inset set in 2.7s, its median test 0.9s, warned three nights running),
# where a real slowdown moves every test, the third-slowest with them.
DRIFT_FACTOR = 1.5
DRIFT_MIN_SECS = 0.25
DRIFT_RANK = 3

# What is timed, by the marker that carries its {elapsed}.
TIMED: dict[str, str] = {
    "tree nodes loaded": markers.TREE_NODES_LOADED,
    "post tree setup": markers.POST_TREE_SETUP,
    "view image loaded": markers.IMAGE_LOADED,
    "title inset image set": markers.TITLE_INSET_IMAGE_SET,
    "volumes loaded": markers.VOLUMES_LOADED,
    "comic images loaded": markers.ALL_IMAGES_LOADED,
    "page shown": markers.SHOWED_PAGE,
    "index built": markers.INDEX_BUILD_COMPLETE,
    "index letter populated": markers.INDEX_LETTER_POPULATED,
    "atlas map shown": markers.ATLAS_MAP_SHOWN,
    "atlas wallpaper up": markers.ATLAS_WALLPAPER_UP,
    "atlas map wallpaper up": markers.ATLAS_MAP_WALLPAPER_UP,
    "ledger chapter shown": markers.for_book(markers.QUOTE_BOOK_CHAPTER_SHOWN, "Ledger"),
    "ledger wallpaper up": markers.for_book(markers.QUOTE_BOOK_WALLPAPER_UP, "Ledger"),
    "quotes chapter shown": markers.for_book(markers.QUOTE_BOOK_CHAPTER_SHOWN, "Quotable Barks"),
    "quotes wallpaper up": markers.for_book(markers.QUOTE_BOOK_WALLPAPER_UP, "Quotable Barks"),
    "sound effects wall up": markers.for_wall(markers.WALL_UP, "Sound effects"),
    "sound effects panel up": markers.for_wall(markers.WALL_PANEL_UP, "Sound effects"),
    "sound effects wallpaper up": markers.for_wall(markers.WALL_WALLPAPER_UP, "Sound effects"),
    "characters wall up": markers.for_wall(markers.WALL_UP, "Characters"),
    "characters panel up": markers.for_wall(markers.WALL_PANEL_UP, "Characters"),
    "characters wallpaper up": markers.for_wall(markers.WALL_WALLPAPER_UP, "Characters"),
    "signs wall up": markers.for_wall(markers.WALL_UP, "Signs and headlines"),
    "signs panel up": markers.for_wall(markers.WALL_PANEL_UP, "Signs and headlines"),
    "signs wallpaper up": markers.for_wall(markers.WALL_WALLPAPER_UP, "Signs and headlines"),
    "splashes wall up": markers.for_wall(markers.WALL_UP, "Splashes"),
    "splashes panel up": markers.for_wall(markers.WALL_PANEL_UP, "Splashes"),
    "splashes wallpaper up": markers.for_wall(markers.WALL_WALLPAPER_UP, "Splashes"),
    "silhouettes wall up": markers.for_wall(markers.WALL_UP, "Silhouettes"),
    "silhouettes panel up": markers.for_wall(markers.WALL_PANEL_UP, "Silhouettes"),
    "silhouettes wallpaper up": markers.for_wall(markers.WALL_WALLPAPER_UP, "Silhouettes"),
    "irregular panels wall up": markers.for_wall(markers.WALL_UP, "Irregular panels"),
    "irregular panels page up": markers.for_wall(markers.WALL_PANEL_UP, "Irregular panels"),
    "irregular panels wallpaper up": markers.for_wall(
        markers.WALL_WALLPAPER_UP, "Irregular panels"
    ),
}

# Seconds, the committed fallback: calibrated on 2026-09-23 from the slowest of
# each kind across all 62 tests on the desktop that built the suite (headless,
# four workers sharing the machine, otherwise quiet): about three times that,
# and never under a second, since a tenth of a second seen is no evidence a
# tenth is all it may ever take. The slowest seen is noted. A machine with a
# baseline file uses its own numbers instead (`budgets`).
BUDGETS: dict[str, float] = {
    "tree nodes loaded": 2.0,  # 0.5s
    "post tree setup": 3.0,  # 0.7s
    "view image loaded": 8.0,  # 2.7s
    "title inset image set": 6.0,  # 2.0s
    "volumes loaded": 10.0,  # 0.1s warm; a cold cache reads every volume's table
    "comic images loaded": 6.0,  # 2.1s
    "page shown": 3.0,  # 0.9s
    "index built": 1.0,  # 0.01s
    "index letter populated": 1.0,  # 0.2s
    # The atlas's, from its own tests on 2026-12-14, one page and the spread: a map
    # drawn, and a wallpaper loaded behind the place and behind the map.
    "atlas map shown": 1.0,  # 0.3s
    "atlas wallpaper up": 2.0,  # 0.3s; the same work as the next
    "atlas map wallpaper up": 2.0,  # 0.6s
    # 2026-12-24: the rows of the longest chapter made, the 107 prices.
    "ledger chapter shown": 1.0,  # 0.2s
    "ledger wallpaper up": 2.0,  # the same work as the atlas's
    # 2026-12-29: the same work, for the 148 quotes on money.
    # 0.3s; and in the leak test 0.7s, 0.4s of it the collector's, soon after a census.
    "quotes chapter shown": 2.0,
    "quotes wallpaper up": 2.0,
    # 2026-12-25: from the open, with the switch of screens in it.
    "sound effects wall up": 3.0,  # 0.8s
    # A page of a volume decoded, and cut. Seen again on 2026-12-28, now on one page as well.
    "sound effects panel up": 3.0,  # 0.7s
    "sound effects wallpaper up": 2.0,  # 0.2s; the same work as the atlas's
    # 2026-12-28: the same work as the sound effects', by the same screen.
    "characters wall up": 3.0,  # 0.7s
    "characters panel up": 3.0,  # 1.0s
    "characters wallpaper up": 2.0,  # 0.2s
    # 2026-12-28: the same again, with five tests at once.
    "signs wall up": 4.0,  # 1.1s
    "signs panel up": 4.0,  # 1.2s
    "signs wallpaper up": 2.0,  # 0.3s
    # 2026-12-31: the same again. Fewer tiles, and larger.
    "splashes wall up": 4.0,
    "splashes panel up": 4.0,
    "splashes wallpaper up": 2.0,
    # 2027-01-01: the same again.
    "silhouettes wall up": 4.0,
    "silhouettes panel up": 4.0,
    "silhouettes wallpaper up": 2.0,
    # 2027-01-02: the same again, but its panels are whole pages, and it opens on larger tiles.
    "irregular panels wall up": 4.0,
    "irregular panels page up": 4.0,
    "irregular panels wallpaper up": 2.0,
}

_ELAPSED_RE = re.compile(r"^(\d+(?:\.\d+)?)(ms|s)$")
# A log line's own time, at its start: "2026-10-01 15:50:33.749 | INFO ...".
_STAMP_RE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) \|")
_CENSUS_RE = re.compile(capture(markers.MEMORY_CENSUS, "took_ms"))
_ROWS_BUILT_RES = tuple(
    re.compile(capture(template, "count"))
    for template in (markers.POPULATED_NODE, markers.REPOPULATED_NODE)
)
_TIMED_RE: dict[str, re.Pattern[str]] = {
    name: re.compile(capture(template, "elapsed")) for name, template in TIMED.items()
}


@dataclass(frozen=True)
class Duration:
    """One timed line: what was timed, how long it took, the line, and when it was logged."""

    name: str
    seconds: float
    line: str
    end: dt.datetime | None = None  # None for a line without its time

    def overlaps(self, span: tuple[dt.datetime, dt.datetime]) -> bool:
        """Return whether the timed work and `span` were going on at the same time."""
        if self.end is None:
            return False
        start = self.end - dt.timedelta(seconds=self.seconds)
        return start < span[1] and span[0] < self.end

    def rows_in_its_way(self, built: Sequence[tuple[dt.datetime, int]]) -> int:
        """Return how many tree rows were built while the timed work went on, or just before."""
        if self.end is None:
            return 0
        earliest = self.end - dt.timedelta(seconds=self.seconds + ROWS_JUST_BUILT_SECS)
        return sum(rows for when, rows in built if earliest <= when <= self.end)


def parse_elapsed(text: str) -> float:
    """Return the seconds in an elapsed field the app formatted ("2.4s", "12ms").

    Raises:
        ValueError: If the text is not in either form.

    """
    found = _ELAPSED_RE.fullmatch(text.strip())
    if not found:
        msg = f"not an elapsed time the app formats: {text!r}"
        raise ValueError(msg)
    value, unit = float(found.group(1)), found.group(2)
    return value / 1000 if unit == "ms" else value


def _stamp(line: str) -> dt.datetime | None:
    found = _STAMP_RE.match(line)
    return None if found is None else dt.datetime.fromisoformat(found[1])


def census_spans(app_log: str) -> list[tuple[dt.datetime, dt.datetime]]:
    """Return when each memory census held the app: from its start to its answer."""
    spans = []
    for line in app_log.splitlines():
        found = _CENSUS_RE.search(line)
        end = None if found is None else _stamp(line)
        if found is not None and end is not None:
            spans.append((end - dt.timedelta(milliseconds=int(found["took_ms"])), end))
    return spans


def rows_built(app_log: str) -> list[tuple[dt.datetime, int]]:
    """Return when the tree built a node's rows, and how many, each time it did."""
    built = []
    for line in messages(app_log).splitlines():
        for regex in _ROWS_BUILT_RES:
            found = regex.search(line)
            when = None if found is None else _stamp(line)
            if found is not None and when is not None and found["count"].isdigit():
                built.append((when, int(found["count"])))
                break
    return built


def durations(app_log: str) -> list[Duration]:
    """Return every timed line in the log, in order, but those a memory census ran into.

    Read from the messages, without each line's trailing location: an elapsed
    field at the end of a message ("...in 0.3s.") would otherwise run on into
    the module path and parse as nothing.
    """
    censuses = census_spans(app_log)
    found: list[Duration] = []
    for line in messages(app_log).splitlines():
        for name, regex in _TIMED_RE.items():
            match = regex.search(line)
            if match is None:
                continue
            try:
                seconds = parse_elapsed(match["elapsed"])
            except ValueError:
                continue
            duration = Duration(name, seconds, line.strip(), _stamp(line))
            if not any(duration.overlaps(span) for span in censuses):
                found.append(duration)
            break
    return found


def slowest(found: list[Duration]) -> dict[str, float]:
    """Return the longest duration seen for each name that was seen at all."""
    worst: dict[str, float] = {}
    for d in found:
        worst[d.name] = max(worst.get(d.name, 0.0), d.seconds)
    return worst


def budget_problems(app_log: str, budgets: Mapping[str, float]) -> list[str]:
    """Return one line per timed line that took longer than its budget.

    A duration's budget is its kind's, and ROW_ALLOWANCE_SECS more for each tree
    row built in its way (`Duration.rows_in_its_way`).
    """
    built = rows_built(app_log)
    problems = []
    for d in durations(app_log):
        rows = d.rows_in_its_way(built)
        allowed = budgets[d.name] + ROW_ALLOWANCE_SECS * rows
        if d.seconds <= allowed:
            continue
        budget = f"{allowed:g}s budget"
        if rows:
            budget += f" ({budgets[d.name]:g}s, and {allowed - budgets[d.name]:g}s for"
            budget += f" the {rows} tree rows built in its way)"
        problems.append(f"{d.name} took {d.seconds:g}s, over its {budget}: {d.line}")
    return problems


@dataclass(frozen=True)
class Baseline:
    """What a calibration run wrote: when and where, and the slowest of each kind."""

    calibrated: str
    host: str
    workers: int
    slowest: dict[str, float]


def fold(jsonl: Path, rank: int = 1) -> dict[str, float]:
    """Return the slowest of each kind across every test recorded in the JSON lines file.

    Args:
        jsonl: The recording, one test's slowest durations per line.
        rank: Which slowest test's figure: 1 the slowest, 3 the third-slowest; a
            kind seen in fewer tests than that gives its fastest.

    Returns:
        Seconds, by kind.

    """
    seen: dict[str, list[float]] = {}
    for line in jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        for name, seconds in json.loads(line)["slowest"].items():
            seen.setdefault(name, []).append(float(seconds))
    return {
        name: sorted(values, reverse=True)[min(rank, len(values)) - 1]
        for name, values in seen.items()
    }


def write_baseline(path: Path, slowest: Mapping[str, float], workers: int) -> Baseline:
    """Write this machine's baseline, dated and named, and return it."""
    baseline = Baseline(
        calibrated=dt.datetime.now(tz=dt.UTC).date().isoformat(),
        host=socket.gethostname(),
        workers=workers,
        slowest=dict(sorted(slowest.items())),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(baseline.__dict__, indent=2) + "\n", encoding="utf-8")
    return baseline


def read_baseline(path: Path) -> Baseline | None:
    """Return the baseline at `path`, or None when there is none (or it is unreadable)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Baseline(
            calibrated=str(data["calibrated"]),
            host=str(data["host"]),
            workers=int(data["workers"]),
            slowest={str(k): float(v) for k, v in data["slowest"].items()},
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def budgets(baseline_file: Path = BASELINE_FILE) -> tuple[dict[str, float], str]:
    """Return the budgets in force and where they came from.

    This machine's baseline when it has one - BUDGET_FACTOR times the slowest
    each kind was seen, never under MIN_BUDGET_SECS (or the kind's own floor in
    MIN_BUDGETS), with the committed budget for a kind the baseline never saw -
    and the committed budgets otherwise.
    """
    baseline = read_baseline(baseline_file)
    if baseline is None:
        return dict(BUDGETS), "the committed budgets"
    in_force = dict(BUDGETS)
    for name, seconds in baseline.slowest.items():
        if name in in_force:
            floor = MIN_BUDGETS.get(name, MIN_BUDGET_SECS)
            in_force[name] = round(max(BUDGET_FACTOR * seconds, floor), 3)
    source = (
        f"budgets calibrated on {baseline.host} on {baseline.calibrated}"
        f" with {baseline.workers} worker(s), from {baseline_file}"
    )
    return in_force, source


def machine_is_busy(workers: int | None = None) -> str | None:
    """Return why the budgets should not be trusted right now, or None when they can be.

    The one-minute load average against what the machine and this run account
    for: the core count plus PER_WORKER_LOAD for each of the run's workers.
    Above that, something else was competing for the CPU and the app's
    durations say nothing about the app.

    Args:
        workers: The run's worker count; the runner's environment variable, or
            one, when not given.

    """
    try:
        load = os.getloadavg()[0]
    except (AttributeError, OSError):  # no getloadavg on Windows; OSError if unobtainable
        return None
    if workers is None:
        workers = int(os.environ.get(WORKERS_ENV_VAR, "1") or 1)
    cores = os.cpu_count() or 1
    allowed = cores + PER_WORKER_LOAD * workers
    if load > allowed:
        return (
            f"the load average is {load:.0f}, over the {allowed:g} that {cores} cores"
            f" and {workers} worker(s) account for"
        )
    return None


def record_slowest(path: Path, nodeid: str, worst: dict[str, float]) -> None:
    """Append one JSON line with a test's slowest durations, for calibrating the budgets."""
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"test": nodeid, "slowest": worst}) + "\n")


def drifted(seen: Mapping[str, float], calibrated: Mapping[str, float]) -> list[str]:
    """Return a line for each kind now DRIFT_FACTOR times slower than its calibrated slowest.

    `seen` is a recording's DRIFT_RANK-th slowest of each kind (`fold`). Only
    kinds both runs saw, and only when the difference is at least
    DRIFT_MIN_SECS: a tenth of a second doubled is noise, not a regression.
    """
    problems = []
    for name in TIMED:
        now, then = seen.get(name), calibrated.get(name)
        if now is None or then is None:
            continue
        if now >= DRIFT_FACTOR * then and now - then >= DRIFT_MIN_SECS:
            ratio = f" ({now / then:.1f}x)" if then > 0 else ""
            problems.append(f"{name}: {now:g}s, calibrated {then:g}s{ratio}")
    return problems


def _calibrate(jsonl: Path, workers: int) -> int:
    baseline = write_baseline(BASELINE_FILE, fold(jsonl), workers)
    in_force, _ = budgets()
    print(f"timing budgets calibrated on {baseline.host}, written to {BASELINE_FILE}:")  # noqa: T201
    for name in TIMED:
        seen = baseline.slowest.get(name)
        shown = f"{seen:g}s seen" if seen is not None else "not seen, committed budget"
        print(f"  {name:24s} {in_force[name]:5g}s  ({shown})")  # noqa: T201
    return 0


def _drift(jsonl: Path) -> int:
    baseline = read_baseline(BASELINE_FILE)
    if baseline is None:
        print(f"no calibration at {BASELINE_FILE}: nothing to compare with")  # noqa: T201
        print("  (run: bash scripts/run_gui_tests.sh --headless --calibrate)")  # noqa: T201
        return 0
    if not jsonl.is_file():
        print(f"no recorded timings at {jsonl}")  # noqa: T201
        return 2
    slowest, seen = fold(jsonl), fold(jsonl, DRIFT_RANK)
    print(  # noqa: T201
        f"each kind's slowest test, and its test #{DRIFT_RANK} (what drift compares), against"
        f" the calibration on {baseline.host} of {baseline.calibrated}:"
    )
    for name in TIMED:
        now, worst, then = seen.get(name), slowest.get(name), baseline.slowest.get(name)
        worst_shown = f"{worst:g}s" if worst is not None else "not seen"
        now_shown = f"{now:g}s" if now is not None else "-"
        then_shown = f"{then:g}s" if then is not None else "not calibrated"
        print(  # noqa: T201
            f"  {name:24s} {worst_shown:>9s} {now_shown:>9s}  (calibrated {then_shown})"
        )
    problems = drifted(seen, baseline.slowest)
    if not problems:
        print(f"no drift: no test #{DRIFT_RANK} {DRIFT_FACTOR:g}x its calibrated slowest")  # noqa: T201
        return 0
    print(  # noqa: T201
        f"drifted, test #{DRIFT_RANK} {DRIFT_FACTOR:g}x or more past the calibration"
        " (still inside the budgets?):"
    )
    for problem in problems:
        print(f"  {problem}")  # noqa: T201
    return 1


def main(argv: list[str]) -> int:
    """Fold a recording run into this machine's baseline, or compare one with it.

    Usage: ``calibrate <timings.jsonl> <workers>`` or ``drift <timings.jsonl>``.
    ``drift`` exits 1 when a kind has drifted (see `drifted`), 0 otherwise,
    including when this machine has no calibration to compare with.
    """
    if len(argv) == 3 and argv[0] == "calibrate":  # noqa: PLR2004
        return _calibrate(Path(argv[1]), int(argv[2]))
    if len(argv) == 2 and argv[0] == "drift":  # noqa: PLR2004
        return _drift(Path(argv[1]))
    print(  # noqa: T201
        "usage: python -m barks_gui.timings calibrate <timings.jsonl> <workers>\n"
        "       python -m barks_gui.timings drift <timings.jsonl>"
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

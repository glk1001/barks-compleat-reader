#!/usr/bin/env bash
# Run the GUI path tests against the real app on the nested Xephyr display, or
# headless on Xvfb with --headless (or BARKS_PROBE_HEADLESS=1): no window, no
# graphical session needed, software OpenGL.
#
# Headless runs the tests in parallel, one Xvfb per pytest worker on displays
# :2, :3, ... (--workers N, default 4; BARKS_GUI_WORKERS). Visible runs stay
# serial on one Xephyr window unless --workers says otherwise: several windows
# would pile up on the second monitor, and the point of watching is one at a time.
#
# A visible run opens one Xephyr window per worker, which takes the host keyboard
# focus when it appears: click back to your own window once it is up, and do not
# type into it. A key that reaches the app from the host fails the test with a
# "STRAY INPUT" line in the report (the app logs every key press, and the report
# counts them against the probe's input log).
#
# --notes-fit runs only the walk over every story's notes (test_notes_fit.py, marker
# "notes_fit"), which the default run also skips.
# --soak runs only the random walk (test_random_walk.py, marker "soak"), which the
# default run skips; BARKS_GUI_WALK_STEPS and BARKS_GUI_WALK_SEED set its length
# and seed. --app PATH runs the suite against a built executable instead of
# `uv run main.py` (BARKS_PROBE_APP), for the packaging the workspace run never
# exercises: the binary must honour the config and data dir env vars, as the
# app does when they are set.
#
# Every duration the app logs is held to a budget at teardown (barks_gui.timings):
# this machine's budgets once --calibrate has run, the committed ones before.
# --calibrate runs the suite with the budgets off, recording each test's slowest
# durations, and folds them into .benchmarks/gui-timings.json (gitignored, like
# the benchmark baseline); run it once on a new machine, and again after a
# change that is meant to be faster. BARKS_GUI_NO_BUDGETS=1 turns the check off
# for a run; BARKS_GUI_TIMINGS=<file> records the durations without calibrating.
#
# --quiet prints the pytest command it is about to run and then only failures
# and the summary line (for full-lint.sh, where the per-test verbosity is noise).
# --progress is --quiet plus one short line per test as it finishes ("[ 12%]
# PASSED test_x.py::test_y"), for a long unattended run; pytest's whole verbose
# output goes to build/gui-tests/<run>/pytest.log beside it.
#
# --screen WxH runs the suite on a nested screen of that size instead of the
# 900x1300 default, e.g. --screen 1920x1080 to see the app as a 1080p monitor
# shows it (there the window is height-limited, about 636x1005, as on a real
# 1080p desktop). Only the size is simulated: Kivy's density is fixed at 1.0 on
# Linux, so dp() is plain pixels whatever DPI the screen reports.
#
# --prebuilt 0|1 and --png-images 0|1 run the whole suite on the other comic or
# panel source than the live profile uses (use_prebuilt_comics, use_png_images);
# --ini key=value (repeatable) sets any other Barks Reader setting for the run.
# Settings the harness pins (fullscreen, quit confirm, ...) are refused; the
# ones it only starts from (main_screen_layout) are not. The tests in
# test_comic_sources.py pin their own source, so every source with its data on
# this machine is read once whatever the run's default. run_gui_matrix.sh runs
# this once per settings variant.
#
# --touch (BARKS_PROBE_TOUCH=1) taps by touch as well as by click: a virtual
# touchscreen made before each boot (scripts/gui_touch.py), which every app on
# the machine reads, so it runs one worker. Needs the udev rule in scripts/udev/
# once (`BARKS_PROBE_TOUCH=1 bash scripts/gui-probe.sh doctor` says how). Only
# the tap tests change (test_taps.py); they turn the virtual keyboard setting
# on, since that is what makes the app read a touchscreen on Linux.
#
# --keep-logs (BARKS_GUI_KEEP_LOGS=1) saves every passing test's artifacts too -
# its app and input logs, scratch ini and json, and final frame - beside a
# failure's in build/gui-tests/<run>/, for reading what a run did when nothing
# failed (a transition's log lines, this machine's timings). Off by default.
#
# One run at a time on a machine: a run waits for another GUI run or a benchmark to
# end, saying whose it is (_gui_lock.sh; `bash scripts/gui-queue.sh` lists them).
# --no-wait gives up at once instead, with exit code 75; BARKS_GUI_LOCK_WAIT=<seconds>
# waits no longer than that.
#
# BARKS_PROBE_COVERAGE=<dir> measures the app's coverage (gui-probe.sh runs it
# under `coverage run --parallel-mode`); each boot writes about 2 MB, so the run
# merges its boots into <dir>/.coverage.gui as it ends, appending to what earlier
# runs left there. The overnight run combines that with the unit suite's.
#
# They live outside pytest's testpaths (like the benchmarks) because each test
# boots the real app, which needs a graphical session, Xephyr, xte and the
# reader's data directories, and drives it in real time (the first three tests
# took 84s together). Extra arguments go to pytest, e.g. `-k speech` or `-x`.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$REPO_ROOT"

# The app sizes its window from the nested screen. Nothing in the suite clicks
# by pixel any more (every move is a key, waited on through the log), but the
# fullscreen round trips compare the window size before and after, so the size
# is fixed here rather than left to the probe's default. --screen, or an
# exported BARKS_PROBE_SCREEN, picks another size for the whole run.
export BARKS_PROBE_SCREEN="${BARKS_PROBE_SCREEN:-900x1300}"

workers="${BARKS_GUI_WORKERS:-}"
quiet=""
soak=""
notes_fit=""
calibrate=""
lock_wait=()
# Run-wide settings, handed to the harness as "key=value;key=value".
add_ini() {
    export BARKS_GUI_INI="${BARKS_GUI_INI:+$BARKS_GUI_INI;}$1"
}
while [[ "${1:-}" == --* ]]; do
    case "$1" in
    --headless)
        export BARKS_PROBE_HEADLESS=1
        shift
        ;;
    --quiet)
        quiet=1
        shift
        ;;
    --progress)
        quiet=progress
        shift
        ;;
    --no-wait)
        lock_wait=(0)
        shift
        ;;
    --keep-logs)
        export BARKS_GUI_KEEP_LOGS=1
        shift
        ;;
    --touch)
        export BARKS_PROBE_TOUCH=1
        shift
        ;;
    --workers)
        workers="${2:?--workers needs a count}"
        shift 2
        ;;
    --screen)
        export BARKS_PROBE_SCREEN="${2:?--screen needs WxH, e.g. 1920x1080}"
        shift 2
        ;;
    --ini)
        add_ini "${2:?--ini needs key=value}"
        shift 2
        ;;
    --soak)
        soak=1
        shift
        ;;
    --notes-fit)
        notes_fit=1
        shift
        ;;
    --calibrate)
        calibrate=1
        shift
        ;;
    --app)
        export BARKS_PROBE_APP="${2:?--app needs the path of the executable}"
        [[ -x "$BARKS_PROBE_APP" ]] || { echo "run_gui_tests: not an executable: $BARKS_PROBE_APP" >&2; exit 2; }
        shift 2
        ;;
    --prebuilt)
        add_ini "use_prebuilt_comics=${2:?--prebuilt needs 0 or 1}"
        shift 2
        ;;
    --png-images)
        add_ini "use_png_images=${2:?--png-images needs 0 or 1}"
        shift 2
        ;;
    *) break ;;
    esac
done
# Xvfb and Xephyr take the size as WxH; anything else only fails later as "the X
# server did not come up", so say what was wrong here.
if ! [[ "$BARKS_PROBE_SCREEN" =~ ^[0-9]+x[0-9]+$ ]]; then
    echo "run_gui_tests: screen size must be WxH (e.g. 1920x1080), not '$BARKS_PROBE_SCREEN'" >&2
    exit 2
fi
# A workspace run imports two gitignored, generated modules a fresh clone lacks;
# without them every boot dies on an import and each test fails only at its boot timeout.
if [[ -z "${BARKS_PROBE_APP:-}" ]]; then
    [[ -f src/comic-utils/src/comic_utils/get_panel_bytes.py ]] || {
        echo "run_gui_tests: get_panel_bytes.py is missing: run 'bash scripts/generate-panel-module.sh'" >&2
        exit 2
    }
    [[ -f src/barks-reader/src/barks_reader/_version.py ]] || {
        echo "run_gui_tests: _version.py is missing: run 'bash scripts/build.sh' once" >&2
        exit 2
    }
fi
if [[ -n "${BARKS_PROBE_TOUCH:-}" ]]; then
    # Every app reads every touchscreen: two workers would tap each other's app.
    if [[ -n "$workers" && "$workers" != 1 ]]; then
        echo "run_gui_tests: --touch runs one worker (every app reads the test touchscreen)" >&2
        exit 2
    fi
    workers=1
fi
if [[ -z "$workers" ]]; then
    workers=1
    [[ -n "${BARKS_PROBE_HEADLESS:-}" ]] && workers=4
fi
parallel=()
[[ "$workers" -gt 1 ]] && parallel=(-n "$workers" --dist load)
# The load rule in the timing budgets discounts this run's own workers.
export BARKS_GUI_WORKER_COUNT="$workers"

# From here until this run and its tests are gone, no other GUI run or benchmark starts.
# shellcheck source=scripts/_gui_lock.sh
source "${SCRIPT_DIR}/_gui_lock.sh"
gui_lock_take run_gui_tests "a GUI run" "${lock_wait[@]}"

# One artifacts directory for the whole run, whichever worker writes into it.
export BARKS_GUI_RUN_STAMP
BARKS_GUI_RUN_STAMP="$(date +%Y%m%d-%H%M%S)"

if [[ -n "$calibrate" ]]; then
    export BARKS_GUI_NO_BUDGETS=1
    export BARKS_GUI_TIMINGS="${REPO_ROOT}/build/gui-tests/${BARKS_GUI_RUN_STAMP}/timings.jsonl"
    mkdir -p "$(dirname "$BARKS_GUI_TIMINGS")"
    echo "run_gui_tests: calibrating the timing budgets (recording to ${BARKS_GUI_TIMINGS})"
fi

[[ -n "${BARKS_GUI_INI:-}" ]] && echo "run_gui_tests: settings for this run: ${BARKS_GUI_INI}"

# Stopping this run stops everything it started. The probe marks each display
# with this runner's pid; the traps stop pytest's process tree on INT, TERM or
# HUP; and on the way out, however it ends, the displays still marked as ours are
# stopped (gui-probe.sh cleanup). A run killed with -9 gets no say: the next run
# clears what it left, below, and `gui-probe.sh cleanup` does it by hand.
export BARKS_PROBE_OWNER_PID=$$
GUI_RUNNER=run_gui_tests
# shellcheck source=scripts/_gui_run.sh
source "${SCRIPT_DIR}/_gui_run.sh"
gui_trap_signals
trap 'bash "${SCRIPT_DIR}/gui-probe.sh" cleanup --owner "$BARKS_PROBE_OWNER_PID" --quiet' EXIT
bash "${SCRIPT_DIR}/gui-probe.sh" cleanup --quiet  # what an earlier, killed run left

bash "${SCRIPT_DIR}/gui-probe.sh" doctor >/dev/null || {
    echo "run_gui_tests: this machine is not ready - see: bash scripts/gui-probe.sh doctor" >&2
    exit 1
}

# The benchmark plugin (kept loaded: pyproject's pytest options are its flags)
# warns from every worker that it disables itself under xdist. Nothing here
# benchmarks, so drop that one warning by its message.
export PYTHONWARNINGS="${PYTHONWARNINGS:+$PYTHONWARNINGS,}ignore:Benchmarks are automatically disabled"
# The two long walks run only when asked for, and then alone.
select=(-m "not soak and not notes_fit")
[[ -n "$soak" ]] && select=(-m soak)
[[ -n "$notes_fit" ]] && select=(-m notes_fit)
[[ -n "${BARKS_PROBE_APP:-}" ]] && echo "run_gui_tests: running the built executable ${BARKS_PROBE_APP}"
cmd=(uv run pytest src/barks-reader/tests/gui/ "${parallel[@]}" "${select[@]}" "$@")
# shellcheck source=scripts/_show_cmd.sh
source "${SCRIPT_DIR}/_show_cmd.sh"
# pytest, in the output mode asked for; its status is the run's.
run_pytest() {
    local status=0
    if [[ -z "$quiet" ]]; then
        # Per-test lines and every duration: the durations say whether a boot-per-test
        # stays tolerable, so they are the point of a hands-on run.
        "${cmd[@]}" -v --durations=0 || status=$?
    elif [[ "$quiet" == progress ]]; then
        full_log="build/gui-tests/${BARKS_GUI_RUN_STAMP}/pytest.log"
        mkdir -p "$(dirname "$full_log")"
        show_cmd "${cmd[@]}" -v --tb=short
        echo "run_gui_tests: pytest's whole output: ${full_log}"
        # One line per test as it finishes, plus what --quiet keeps. Unbuffered and
        # line-buffered all the way, or the lines arrive in bursts, long after the tests.
        # With workers, pytest -v writes "[gw0] [ 12%] PASSED path::test"; alone,
        # "path::test PASSED [ 12%]". Both come out as "[ 12%] PASSED file::test".
        if ! PYTHONUNBUFFERED=1 "${cmd[@]}" -v --tb=short | tee "$full_log" |
            grep --line-buffered -E " (PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)( |$)|^(FAILED|ERROR) |^E  |[0-9]+ (passed|failed|error|skipped)" |
            sed -u -E 's#^\[gw[0-9]+\] ##; s#src/barks-reader/tests/gui/##; s#^(\S+) (PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) +(\[ *[0-9]+%\])#\3 \2 \1#'; then
            echo "run_gui_tests: artifacts in build/gui-tests/${BARKS_GUI_RUN_STAMP}" >&2
            status=1
        fi
    else
        show_cmd "${cmd[@]}" -q --tb=short
        # Keep failures (their name, the short traceback's E lines) and the summary
        # line, which in -q mode has no bars; pipefail hands pytest's status through.
        # "skipped" is kept so a run that skipped everything says so rather than
        # printing nothing.
        if ! "${cmd[@]}" -q --tb=short | grep -E "^(FAILED|ERROR) |^E  |[0-9]+ (passed|failed|error|skipped)"; then
            echo "run_gui_tests: artifacts in build/gui-tests/${BARKS_GUI_RUN_STAMP}" >&2
            status=1
        fi
    fi
    return "$status"
}
status=0
gui_run run_pytest || status=$?
# A built executable measures nothing (only the workspace app runs under coverage),
# so a run with --app has no boots to merge.
if [[ -n "${BARKS_PROBE_COVERAGE:-}" && -d "$BARKS_PROBE_COVERAGE" && -z "${BARKS_PROBE_APP:-}" ]]; then
    # Whatever the tests did, keep what the boots measured - small.
    uv run coverage combine --append --quiet \
        --data-file="${BARKS_PROBE_COVERAGE}/.coverage.gui" "$BARKS_PROBE_COVERAGE" ||
        echo "run_gui_tests: could not merge the coverage in $BARKS_PROBE_COVERAGE" >&2
fi
if [[ -n "$GUI_INTERRUPTED" ]]; then
    echo "run_gui_tests: stopped; what it started is being cleaned up" >&2
    exit "$GUI_INTERRUPTED"
fi
# A calibration counts only when every test passed: a failed test's app may
# have been stuck, and its durations would set the baseline wrong.
if [[ -n "$calibrate" && "$status" -eq 0 ]]; then
    PYTHONPATH="src/barks-reader/tests/gui:scripts" uv run python -m barks_gui.timings \
        calibrate "$BARKS_GUI_TIMINGS" "$workers" || status=$?
fi
exit "$status"

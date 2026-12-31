#!/usr/bin/env bash
# Run every GUI test there is, every way it can run: the overnight run.
#
# The default GUI run is one pass of the suite on this machine's settings. Each
# stage below is another pass the default never makes - the settings matrix (which
# also reads the other comic and panel sources, on another screen shape), real touch,
# the random-walk soak, and a built executable when one is given - run one after
# another, headless, every stage even after one fails. The summary at the end
# says which passed, which failed and how long each took; the exit status is
# non-zero if any failed.
#
# Stages (name: what it runs):
#   suite          the whole suite, as this machine is configured; the one stage whose
#                  coverage is measured, when BARKS_PROBE_COVERAGE asks for it
#   matrix         run_gui_matrix.sh: the suite once per settings variant, three passes
#                  that between them take both other themes, the virtual keyboard, title
#                  info off, the censorship fixes, each comic source (volumes, prebuilt)
#                  and panel source (PNG, the JPG zip), a 1920x1080 screen, and there
#                  the two-page spread, where comics open two-up
#   notes-fit      test_notes_fit.py: every story's notes show all their lines, single
#                  page on 1080p, 1440 and 4K screens, the spread on 1080p and 1440,
#                  and fullscreen on a portrait 1440x2560
#   touch          the tap tests by real touch (--touch); skipped, and said so,
#                  when the machine lacks the udev rule (scripts/udev/)
#   soak           the random walk, SOAK_STEPS keys from each of SOAK_SEEDS
#   spread-soak    the random walk on the two-page spread (the setting forced, a
#                  1920x1080 screen), from the first of SOAK_SEEDS: the fun page
#                  holds two art images at once, so its memory census is its own
#   built-app      the suite against a Nuitka build; only with --app PATH
#   built-app-matrix  the settings matrix against that build: a setting that loads
#                  files only it needs (the virtual keyboard's layouts) tests the
#                  packaging; only with --app
#   built-app-soak the random walk against that build, from the first of
#                  SOAK_SEEDS: deep paths reach lazy imports the suite never does;
#                  only with --app
#
# Usage: scripts/run_gui_overnight.sh [--list] [--only A,B] [--skip A,B] [--app PATH]
#   --list   print the stages and exit
#   --only   run only these stages (comma-separated)
#   --skip   run every stage but these
#   --app    also run the suite, the matrix and one soak seed against this built
#            executable (the built-app stages)
# Env: BARKS_OVERNIGHT_SOAK_STEPS (default 500), BARKS_OVERNIGHT_SOAK_SEEDS
# (default "1 2 3"). BARKS_PROBE_COVERAGE (run_gui_tests.sh) measures the suite stage
# only: measuring makes a pass a fifth slower, and all the other stages together added
# 0.03 points to what the unit suite and one pass reach (2026-12-17).
#
# A laptop left overnight goes to sleep, and a run on battery is throttled, which
# the timing budgets can fail. So the run holds off sleep while it lasts (through
# systemd-inhibit, when there is one) and warns when on battery. Each stage says
# its number and start time, then a line per test as it finishes; summary.txt
# holds the results so far, rewritten after every stage. Each stage's output goes
# to build/gui-tests/overnight-<stamp>/<stage>.log, pytest's whole verbose output
# to that run's build/gui-tests/<run>/pytest.log, and a failing test's artifacts
# land where run_gui_tests.sh always puts them.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$REPO_ROOT"

SOAK_STEPS="${BARKS_OVERNIGHT_SOAK_STEPS:-500}"
SOAK_SEEDS="${BARKS_OVERNIGHT_SOAK_SEEDS:-1 2 3}"
STAGES=(suite matrix notes-fit touch soak spread-soak built-app built-app-matrix built-app-soak)

only=""
skip=""
app=""
while [[ "${1:-}" == --* ]]; do
    case "$1" in
    --list)
        sed -n '/^# Stages/,/^# Usage/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
        exit 0
        ;;
    --only)
        only="${2:?--only needs stage names (see --list)}"
        shift 2
        ;;
    --skip)
        skip="${2:?--skip needs stage names (see --list)}"
        shift 2
        ;;
    --app)
        app="${2:?--app needs the path of the executable}"
        [[ -x "$app" ]] || { echo "run_gui_overnight: not an executable: $app" >&2; exit 2; }
        shift 2
        ;;
    *)
        echo "run_gui_overnight: unknown option $1 (see --list, or the header)" >&2
        exit 2
        ;;
    esac
done

for name in ${only//,/ } ${skip//,/ }; do
    if [[ " ${STAGES[*]} " != *" $name "* ]]; then
        echo "run_gui_overnight: no stage called $name (see --list)" >&2
        exit 2
    fi
done

# Hold off sleep for the whole run: a background systemd-inhibit holds the lock
# until this script exits. (Not re-running the script under it: this script
# stays the process you started, so a `kill` of it is what stops the run.)
inhibitor=""
if command -v systemd-inhibit >/dev/null; then
    systemd-inhibit --what=sleep:idle --who="Barks Reader GUI tests" \
        --why="The overnight GUI test run" sleep infinity >/dev/null 2>&1 &
    inhibitor=$!
    # `|| true`: an inhibitor refused its lock has already gone, and under set -e a kill
    # that finds nothing would make a run that passed exit 1.
    trap '[[ -n "$inhibitor" ]] && kill "$inhibitor" 2>/dev/null || true' EXIT
fi

# As in run_overnight.sh: wait for another GUI run, but not for ever (_gui_lock.sh).
export BARKS_GUI_LOCK_WAIT="${BARKS_GUI_LOCK_WAIT:-3600}"

# Let blanked monitors stay blank: see SDL_VIDEO_ALLOW_SCREENSAVER in run_overnight.sh.
export SDL_VIDEO_ALLOW_SCREENSAVER=1

wanted() {
    local name="$1"
    [[ -n "$only" && ",$only," != *",$name,"* ]] && return 1
    [[ -n "$skip" && ",$skip," == *",$name,"* ]] && return 1
    [[ "$name" == built-app* && -z "$app" ]] && return 1
    return 0
}

on_battery() {
    local supply
    for supply in /sys/class/power_supply/*; do
        [[ -f "$supply/type" && "$(cat "$supply/type")" == Mains ]] || continue
        [[ "$(cat "$supply/online" 2>/dev/null)" == 0 ]] && return 0
    done
    return 1
}
if on_battery; then
    echo "run_gui_overnight: WARNING - on battery: a throttled CPU can fail the timing budgets; plug in"
fi

stamp="$(date +%Y%m%d-%H%M%S)"
log_dir="build/gui-tests/overnight-${stamp}"
mkdir -p "$log_dir"
# --progress: a line per test as it finishes, so a long stage is not silent.
gui=(bash "${SCRIPT_DIR}/run_gui_tests.sh" --headless --progress)

# Run one stage's command, its output to the screen and its log. A stage that
# returns 3 was skipped (it says why); anything else non-zero failed.
run_stage() {
    # Only the suite is measured (Env, above); empty is off, for this stage alone.
    [[ "$1" == suite ]] || local -x BARKS_PROBE_COVERAGE=""
    case "$1" in
    suite) "${gui[@]}" ;;
    matrix) bash "${SCRIPT_DIR}/run_gui_matrix.sh" --progress ;;
    notes-fit)
        local screen status=0
        for screen in 1920x1080 2560x1440 3840x2160; do
            echo "notes-fit: single page, ${screen}"
            "${gui[@]}" --notes-fit --screen "$screen" || status=1
        done
        for screen in 1920x1080 2560x1440; do
            echo "notes-fit: two-page spread, ${screen}"
            BARKS_GUI_INI="main_screen_layout=Two-page spread" \
                "${gui[@]}" --notes-fit --screen "$screen" || status=1
        done
        echo "notes-fit: fullscreen, portrait 1440x2560"
        BARKS_GUI_NOTES_FULLSCREEN=1 \
            "${gui[@]}" --notes-fit --screen 1440x2560 || status=1
        return "$status"
        ;;
    touch)
        if ! BARKS_PROBE_TOUCH=1 BARKS_PROBE_HEADLESS=1 bash "${SCRIPT_DIR}/gui-probe.sh" doctor >/dev/null 2>&1; then
            echo "touch: skipped - this machine is not set up for touch mode;"
            echo "       see: BARKS_PROBE_TOUCH=1 bash scripts/gui-probe.sh doctor"
            return 3
        fi
        "${gui[@]}" --touch -k test_taps
        ;;
    soak)
        local seed status=0
        for seed in $SOAK_SEEDS; do
            echo "soak: seed ${seed}, ${SOAK_STEPS} keys"
            BARKS_GUI_WALK_SEED="$seed" BARKS_GUI_WALK_STEPS="$SOAK_STEPS" \
                "${gui[@]}" --soak || status=1
        done
        return "$status"
        ;;
    spread-soak)
        local first="${SOAK_SEEDS%% *}"
        echo "spread-soak: seed ${first}, ${SOAK_STEPS} keys"
        BARKS_GUI_INI="main_screen_layout=Two-page spread" BARKS_GUI_WALK_SEED="$first" \
            BARKS_GUI_WALK_STEPS="$SOAK_STEPS" "${gui[@]}" --soak --screen 1920x1080
        ;;
    built-app) "${gui[@]}" --app "$app" ;;
    built-app-matrix) bash "${SCRIPT_DIR}/run_gui_matrix.sh" --progress --app "$app" ;;
    built-app-soak)
        local first="${SOAK_SEEDS%% *}"
        echo "built-app-soak: seed ${first}, ${SOAK_STEPS} keys"
        BARKS_GUI_WALK_SEED="$first" BARKS_GUI_WALK_STEPS="$SOAK_STEPS" \
            "${gui[@]}" --soak --app "$app"
        ;;
    esac
}

elapsed() {
    printf '%dh%02dm' $(($1 / 3600)) $(($1 % 3600 / 60))
}

# The results so far, to the screen and to summary.txt - rewritten after every
# stage, so a run stopped part way still leaves what it found.
write_summary() {
    {
        echo "==== overnight GUI run, ${stamp}: $1 ===="
        for i in "${!names[@]}"; do
            printf '%-16s %-8s %3dm%02ds\n' "${names[$i]}" "${results[$i]}" \
                "$((durations[i] / 60))" "$((durations[i] % 60))"
        done
        echo "logs: ${log_dir}/"
    } >"${log_dir}/summary.txt"
}

selected=()
for name in "${STAGES[@]}"; do
    wanted "$name" && selected+=("$name")
done
echo "run_gui_overnight: ${#selected[@]} stages: ${selected[*]}"
echo "run_gui_overnight: to stop it and everything it started: Ctrl-C, or kill $$"
echo "run_gui_overnight: results so far in ${log_dir}/summary.txt"

# A stage, its output to the screen and its log; the status is run_stage's
# (pipefail: tee's own never masks it).
log_stage() {
    run_stage "$1" 2>&1 | tee "${log_dir}/$1.log"
}

# Stopping the run stops the stage running, whose runner cleans up what it
# started (see _gui_run.sh); the stages after it are not started.
GUI_RUNNER=run_gui_overnight
# shellcheck source=scripts/_gui_run.sh
source "${SCRIPT_DIR}/_gui_run.sh"
gui_trap_signals

names=()
results=()
durations=()
failed=0
run_started=$SECONDS
for n in "${!selected[@]}"; do
    name="${selected[$n]}"
    echo
    echo "==== [$((n + 1))/${#selected[@]}] ${name}, started $(date +%H:%M)" \
        "($(elapsed $((SECONDS - run_started))) into the run) ===="
    started=$SECONDS
    status=0
    gui_run log_stage "$name" || status=$?
    if [[ -n "$GUI_INTERRUPTED" ]]; then
        results+=("stopped")
    else
        case "$status" in
        0) results+=("passed") ;;
        3) results+=("skipped") ;;
        *)
            results+=("FAILED")
            failed=1
            ;;
        esac
    fi
    names+=("$name")
    durations+=("$((SECONDS - started))")
    echo "==== ${name}: ${results[-1]} in $((durations[-1] / 60))m$((durations[-1] % 60))s ===="
    if [[ -n "$GUI_INTERRUPTED" ]]; then
        write_summary "stopped during ${name}, $(elapsed $((SECONDS - run_started))) in"
        # The stage's runner cleans up what it started on its way out; this
        # catches anything a runner that died outright left behind.
        bash "${SCRIPT_DIR}/gui-probe.sh" cleanup --quiet
        echo
        cat "${log_dir}/summary.txt"
        exit "$GUI_INTERRUPTED"
    fi
    write_summary "$((n + 1)) of ${#selected[@]} stages done"
done

write_summary "finished in $(elapsed $((SECONDS - run_started)))"
echo
cat "${log_dir}/summary.txt"
exit "$failed"

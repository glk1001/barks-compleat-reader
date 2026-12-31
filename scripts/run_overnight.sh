#!/usr/bin/env bash
# cspell:ignore servernum subshell
# Run everything worth a night: the overnight run of the whole repo.
#
# The gates (pre-commit, pre-push, CI) run what is fast and needs no local data.
# This runs the rest - the checks on the real data pack and the sibling repos,
# the whole lint and test suite from a synced venv, the tests in random order and
# against tomorrow's dependencies, a Nuitka build and its smoke test, every GUI
# test every way (run_gui_overnight.sh, against that build), the GUI timings
# against this machine's calibration, and a slice of mutation testing - one
# stage after another, every stage even after one fails. The data checks come
# first: when the data is broken, what fails later is only a symptom.
#
# Stages (name: what it runs):
#   data           data_manifest.py: this machine's data pack (the Reader Files
#                  folders, prebuilt comics, PNG panels) against the manifest the
#                  main PC wrote; warns, naming each folder that differs - a stale
#                  copy otherwise passes, as the tests read the same data the app does.
#                  On the main PC, also its Reader Files against the published data
#                  pack (scripts/data-pack-manifest.json): warns when a new one is due
#   validate       validate-barks-reader-files.py: every title's panels, prebuilt
#                  comic, layout, panel segments, wiki joins and the search index, on the real data;
#                  --full-load-check decodes every source page, --strict-wiki fails
#                  a story with no wiki page
#   panel-sources  check-barks-panel-sources.py: every PNG panel belongs to a title
#   build-check    the ../barks-comic-building integrity checker on the whole build
#                  tree: every check (pre-push runs only the censorship one), with
#                  each panel segments file's page size against its restored image
#   wiki-order     check_wiki_story_order.py on the sibling barks-wiki bundle, first
#                  pulled to its upstream where that is safe (pull_sibling.py; WARNED
#                  where it is not, as this and wiki-copy then read an old bundle);
#                  warns only, as in full-lint (that repo gates its own order)
#   wiki-copy      check_wiki_copy.py: the wiki copy shipped in Reader Files, which
#                  the live-bundle setting hides from validate - a broken join
#                  there fails; a copy older than a fresh export of the live
#                  bundle (barks-wiki's own export, into a temp dir) is only a note
#                  - and the illustrated history's copy, which fails when it
#                  differs from barks-wiki's illustrated-history/reader folder
#                  (checked only where that folder is: it is not in git)
#   lint           full-lint.sh: every static check, and the benchmarks against
#                  their baseline (a quiet machine is when those numbers mean most)
#   audit          uv audit, the locked dependencies' known CVEs; warns only
#   pytest         uv sync --locked, then the whole suite with coverage (kept for
#                  the coverage stage)
#   random-order   the whole suite shuffled (pytest-randomly, not a dependency:
#                  uv run --with); its seed, and the command to replay it, are the
#                  log's first line
#   dep-drift      the suite against every dependency upgraded as far as
#                  pyproject.toml allows, in a venv of its own; uv.lock is put back
#   siblings       the sibling repos that use barks-fantagraphics and comic-utils,
#                  against this checkout (their venvs install it editable): each
#                  one pulled to its upstream first where that is safe
#                  (pull_sibling.py; WARNED where it is not), then its own ty and
#                  pyrefly, then its tests where it has any (../barks-ocr has none,
#                  so its type checks are its only guard)
#   build          scripts/build.sh, the Nuitka executable; skipped with --app
#   smoke          smoke-test-build.sh on that build (or on --app PATH), pressing
#                  Escape to close its popup, as CI does
#   gui            run_gui_overnight.sh: every GUI stage, the built app's three too,
#                  and a longer soak on new seeds each night; its suite stage's
#                  coverage is measured (BARKS_PROBE_COVERAGE, ~20% slower); only
#                  those BARKS_OVERNIGHT_GUI_STAGES names, when it is set
#   gui-timings    the GUI suite once more, recording its timings, then each
#                  kind's third-slowest test against .benchmarks/gui-timings.json
#                  (not the slowest: one starved worker is not a drift); warns
#                  when one has drifted, well before its budget would fail
#   coverage       the unit suite's and the GUI tests' coverage combined: all
#                  three totals, an HTML report of what nothing tests, how much of
#                  scripts/ its own tests run (a figure only), and a floor -
#                  fails when the combined total is COVERAGE_TOLERANCE points below
#                  the best recorded (coverage_floor.py, .benchmarks/); only when both the
#                  pytest and gui stages passed, else it reports without judging
#   dead-code      dead_code_report.py: vulture's unused functions, methods and
#                  classes (at 60%, below the gate's 80) that the coverage stage's
#                  data never ran and no .kv file, script or sibling repo names;
#                  warns when there are any
#   docs-refs      check_docs_refs.py: a doc naming a path, module, script flag,
#                  link or BARKS_* variable the repo does not have, or a line
#                  number in an evergreen doc; warns when there are any
#   mutation       mutmut.sh on all of core/ (about eight minutes) and on the
#                  barks_fantagraphics search modules (under three), or on the share
#                  BARKS_OVERNIGHT_MUTATION_SCOPE names; warns on a survivor neither a
#                  known equivalent nor in the backlog, by what it changes
#                  (mutation_survivors.py, docs/mutation-equivalents.toml)
#   tidy           what the runs leave behind: the built app's old unpack folders
#                  (prune_onefile_cache.py: one of about 360 MB a build, kept to the
#                  newest three) and uv's dangling cache entries and cached
#                  environments (uv cache prune, given ten minutes: another uv
#                  process holding the cache makes it wait); warns only
#
# Usage: scripts/run_overnight.sh [--list] [--only A,B] [--skip A,B] [--app PATH]
#   --list   print the stages and exit
#   --only   run only these stages (comma-separated)
#   --skip   run every stage but these
#   --app    use this built executable instead of building one (skips build)
# Env: BARKS_OVERNIGHT_SOAK_STEPS (default here 1000) and BARKS_OVERNIGHT_SOAK_SEEDS
# (default: three seeds from the day of the year, so each night walks new paths);
# BARKS_OVERNIGHT_MUTATION_SCOPE (all, core or fantagraphics; default all) is what the
# mutation stage mutates: two Linux machines can each take a share.
# BARKS_OVERNIGHT_GUI_STAGES (comma-separated, run_gui_overnight.sh --list; default all)
# is what the gui stage runs: a slower machine, or another distro's container, can run
# a few of them (scripts/run_overnight_container.sh does). A machine keeps its
# own in .env.overnight (gitignored, and not copied by copy-to-overnight-host.sh), one
# NAME=value per line; the environment, a one-off on the command line, wins over it.
#
# Linux only (xvfb, systemd-inhibit, the GUI probe). A stage's output goes to
# build/overnight/<stamp>/<stage>.log and summary.txt holds the results so far,
# rewritten after every stage. Results: passed, FAILED, WARNED (a warn-only stage
# found something), skipped (the stage says why) or stopped. The exit status is
# non-zero if any stage FAILED; warnings do not count.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$REPO_ROOT"

# bun (the cspell checks): its installer puts ~/.bun/bin on the PATH in .bashrc, past the
# line that returns for a non-interactive shell, so a run started over ssh or from a tmux
# one-liner lacks it, and lint failed on "bunx: command not found" (2026-10-11).
if ! command -v bunx >/dev/null 2>&1 && [[ -x "${HOME}/.bun/bin/bunx" ]]; then
    export PATH="${HOME}/.bun/bin:${PATH}"
fi

# This machine's own settings: each BARKS_OVERNIGHT_ line of .env.overnight the
# environment does not already set. Read, not sourced: nothing in it runs.
FROM_OVERNIGHT_ENV=""
if [[ -f .env.overnight ]]; then
    while IFS='=' read -r name value || [[ -n "$name" ]]; do
        [[ "$name" =~ ^BARKS_OVERNIGHT_[A-Z_]+$ && -z "${!name+x}" ]] || continue
        export "${name}=${value%$'\r'}"
        FROM_OVERNIGHT_ENV+=" ${name}"
    done <.env.overnight
fi

# An unattended run must not wait for ever behind someone else's GUI run (_gui_lock.sh).
export BARKS_GUI_LOCK_WAIT="${BARKS_GUI_LOCK_WAIT:-3600}"

STAGES=(data validate panel-sources build-check wiki-order wiki-copy lint audit pytest random-order
    dep-drift siblings build smoke gui gui-timings coverage dead-code docs-refs mutation tidy)
SIBLINGS=(../barks-comic-building ../barks-ocr)
BUILT_EXE="${REPO_ROOT}/barks-reader-linux" # where scripts/build.sh leaves it on Linux

# Status codes a stage returns besides pass (0) and fail (anything else).
SKIPPED=3
WARNED=4

# How far, in percentage points, the combined coverage may fall below its best.
COVERAGE_TOLERANCE=1.0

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
        [[ -x "$app" ]] || { echo "run_overnight: not an executable: $app" >&2; exit 2; }
        app="$(realpath "$app")"
        shift 2
        ;;
    *)
        echo "run_overnight: unknown option $1 (see --list, or the header)" >&2
        exit 2
        ;;
    esac
done

for name in ${only//,/ } ${skip//,/ }; do
    if [[ " ${STAGES[*]} " != *" $name "* ]]; then
        echo "run_overnight: no stage called $name (see --list)" >&2
        exit 2
    fi
done

if [[ "$(uname -s)" != Linux* ]]; then
    echo "run_overnight: Linux only (xvfb, systemd-inhibit, the GUI probe)" >&2
    exit 2
fi

# Hold off sleep for the whole run, as run_gui_overnight.sh does (see there).
inhibitor=""
if command -v systemd-inhibit >/dev/null; then
    systemd-inhibit --what=sleep:idle --who="Barks Reader overnight run" \
        --why="The overnight test run" sleep infinity >/dev/null 2>&1 &
    inhibitor=$!
    # `|| true`: an inhibitor refused its lock has already gone, and under set -e a kill
    # that finds nothing would make a run that passed exit 1.
    trap '[[ -n "$inhibitor" ]] && kill "$inhibitor" 2>/dev/null || true' EXIT
fi

# Every SDL (Kivy) process this run starts - the kv-imports check, the benchmarks,
# each GUI test's app, on Xvfb too - asks the session bus to inhibit the
# screensaver, and gnome-settings-daemon answers by switching blanked monitors
# back on. SDL's own hint stops the request. Linux only: on Windows the desktop
# runner needs SDL's inhibit to keep the display awake for its GUI stages.
export SDL_VIDEO_ALLOW_SCREENSAVER=1

on_battery() {
    local supply
    for supply in /sys/class/power_supply/*; do
        [[ -f "$supply/type" && "$(cat "$supply/type")" == Mains ]] || continue
        [[ "$(cat "$supply/online" 2>/dev/null)" == 0 ]] && return 0
    done
    return 1
}
if on_battery; then
    echo "run_overnight: WARNING - on battery: a throttled CPU can fail the timing budgets; plug in"
fi

wanted() {
    local name="$1"
    [[ -n "$only" && ",$only," != *",$name,"* ]] && return 1
    [[ -n "$skip" && ",$skip," == *",$name,"* ]] && return 1
    return 0
}

stamp="$(date +%Y%m%d-%H%M%S)"
log_dir="build/overnight/${stamp}"
mkdir -p "$log_dir"
# Absolute: the GUI runs reach it from the app's own directory.
cov_dir="${REPO_ROOT}/${log_dir}/coverage"
mkdir -p "$cov_dir"

# The executable the smoke and GUI stages use: --app's, else the one the build
# stage made this run. Empty until there is one.
exe="$app"

# The Kivy tests in the unit suite need a display; a run started from a timer
# or ssh has none, so pytest runs on a throwaway Xvfb, as in CI.
with_display() {
    if command -v xvfb-run >/dev/null; then
        xvfb-run --auto-servernum "$@"
    else
        "$@"
    fi
}

# pyproject.toml pins what may move, so `uv lock --upgrade` moves each
# dependency as far as it allows. The upgraded lock is only needed to sync the
# drift venv, so uv.lock is put back straight after - and on any exit, in case
# the run is stopped in between. A subshell, so its traps are its own.
dep_drift() (
    local drift_env="${REPO_ROOT}/build/overnight/venv-drift"
    local saved="${REPO_ROOT}/${log_dir}/uv.lock.saved"
    cp uv.lock "$saved"
    trap 'cp "$saved" uv.lock' EXIT
    trap 'exit 143' TERM
    trap 'exit 130' INT
    trap 'exit 129' HUP
    local moved
    moved="$(uv lock --upgrade 2>&1)"
    echo "dep-drift: what an upgrade moves:"
    grep -E '^(Updated|Added|Removed) ' <<<"$moved" | sed 's/^/  /' || echo "  nothing"
    export UV_PROJECT_ENVIRONMENT="$drift_env"
    uv sync --locked --quiet
    cp "$saved" uv.lock
    echo "dep-drift: uv.lock put back; running the suite in ${drift_env}"
    with_display uv run --no-sync pytest -q
)

siblings() {
    local repo status=0 ran=0 stale=0
    for repo in "${SIBLINGS[@]}"; do
        if [[ ! -d "$repo" ]]; then
            echo "siblings: ${repo}: not checked out, nothing to run"
            continue
        fi
        ran=1
        # Up to its upstream first: a sibling left behind fails on names this repo
        # has changed and it has caught up with. One that cannot be pulled safely is
        # tested as it is, and the stage warns.
        uv run python "${SCRIPT_DIR}/pull_sibling.py" "$repo" || stale=1
        # Their own venv, config and lock as it is (--frozen: never rewritten from
        # here); VIRTUAL_ENV unset, since ours is not theirs. A name renamed or
        # removed here fails their type checks before it fails one of their runs.
        echo "siblings: ${repo}: ty"
        (cd "$repo" && unset VIRTUAL_ENV && uv run --frozen ty check) || status=1
        echo "siblings: ${repo}: pyrefly"
        (cd "$repo" && unset VIRTUAL_ENV && uv run --frozen pyrefly check) || status=1
        if [[ ! -d "$repo/tests" ]]; then
            echo "siblings: ${repo}: no tests/"
            continue
        fi
        echo "siblings: ${repo}: tests"
        (cd "$repo" && unset VIRTUAL_ENV && with_display uv run --frozen pytest -q) || status=1
    done
    ((ran)) || return "$SKIPPED"
    ((status == 0 && stale)) && return "$WARNED"
    return "$status"
}

# The result a stage got earlier in this run, or "" when it did not run.
result_of() {
    local i
    for i in "${!names[@]}"; do
        [[ "${names[$i]}" == "$1" ]] && { echo "${results[$i]}"; return; }
    done
    echo ""
}

# How much of scripts/ its own tests run: a figure to read, with no floor. The totals
# above measure the app's packages alone ([tool.coverage.run] source), and CI's
# diff-coverage with them, so an untested script was invisible everywhere.
scripts_coverage() {
    local data="${cov_dir}/.coverage.scripts" log="${cov_dir}/scripts-coverage.log"
    if COVERAGE_FILE="$data" with_display uv run pytest scripts/tests -q \
        --cov=scripts --cov-report= --cov-fail-under=0 >"$log" 2>&1; then
        echo "coverage: scripts     $(uv run coverage report --fail-under=0 --format=total \
            --precision=1 --data-file="$data")% (its own tests; not judged)"
    else
        echo "coverage: scripts     not measured - its tests failed (${log})"
    fi
}

# The unit suite's and the GUI tests' coverage, each and combined. The floor is
# judged only on a night both ran whole: a failed GUI stage measures less, and
# that is its own failure already.
coverage_stage() {
    local unit="${cov_dir}/.coverage.unit" gui="${cov_dir}/.coverage.gui"
    local all="${cov_dir}/.coverage.all" total
    if [[ ! -f "$unit" && ! -f "$gui" ]]; then
        echo "coverage: skipped - neither the pytest nor the gui stage measured any"
        return "$SKIPPED"
    fi
    local report=(uv run coverage report --fail-under=0 --format=total --precision=1)
    [[ -f "$unit" ]] && echo "coverage: unit suite  $("${report[@]}" --data-file="$unit")%"
    [[ -f "$gui" ]] && echo "coverage: GUI tests   $("${report[@]}" --data-file="$gui")%"
    local parts=()
    [[ -f "$unit" ]] && parts+=("$unit")
    [[ -f "$gui" ]] && parts+=("$gui")
    uv run coverage combine --keep --quiet --data-file="$all" "${parts[@]}"
    total="$("${report[@]}" --data-file="$all")"
    echo "coverage: combined    ${total}%"
    uv run coverage html --fail-under=0 --quiet --data-file="$all" -d "${cov_dir}/html"
    echo "coverage: what nothing tests: ${cov_dir}/html/index.html"
    scripts_coverage

    if [[ "$(result_of pytest)" != passed || "$(result_of gui)" != passed ]]; then
        echo "coverage: not judged - the pytest and gui stages did not both pass"
        return 0
    fi
    uv run python "${SCRIPT_DIR}/coverage_floor.py" "$total" --tolerance "$COVERAGE_TOLERANCE"
}

# Unused code that nothing ran, judged on the coverage stage's combined data. With
# a GUI stage that did not pass, less ran, so more may be listed: a warning either way.
dead_code() {
    local all="${cov_dir}/.coverage.all" status=0
    if [[ ! -f "$all" ]]; then
        echo "dead-code: skipped - the coverage stage combined no data"
        return "$SKIPPED"
    fi
    [[ "$(result_of gui)" != passed ]] && echo "dead-code: the gui stage did not pass; less ran"
    uv run python "${SCRIPT_DIR}/dead_code_report.py" "$all" --siblings "${SIBLINGS[@]}" \
        || status=$?
    ((status == 1)) && return "$WARNED"
    return "$status"
}

# All of core/'s modules (the testing helpers left out: they are not the code under
# test), every night: about 8,500 mutants in about eight minutes, so new code is
# checked the next morning rather than on its weekday a week later.
mutation_core() {
    local core="src/barks-reader/src/barks_reader/core"
    local globs=() path
    while read -r path; do
        globs+=("*/core/${path#"${core}/"}")
    # Not popup_gallery_samples.py: the popup gallery's sample text, dates and page
    # numbers, where no test can care which words a sample has (61 survivors the night
    # it joined core/, 2026-11-23).
    done < <(find "$core" -name '*.py' ! -name '__init__.py' ! -path '*/testing/*' \
        ! -name 'popup_gallery_samples.py' ! -path '*/__pycache__/*' | sort)
    echo "mutation: core/, ${#globs[@]} module(s)"
    # mutmut.sh writes its argument as setup.cfg's only_mutate, where configparser
    # reads further lines of a value only when they are indented. Its tests import
    # the screen metrics, which need a display. A failed run records nothing: the
    # stage runs under `||`, where set -e does not stop it, so return explicitly.
    with_display bash "${SCRIPT_DIR}/mutmut.sh" \
        "$(printf '%s\n' "${globs[@]}" | sed -e '2,$s/^/    /')" || return 1
    # mutmut passes whatever survives; a survivor neither a known equivalent nor in
    # the backlog (docs/mutation-equivalents.toml) is the one worth a look: a warning.
    uv run python "${SCRIPT_DIR}/mutation_survivors.py" --package-dir src/barks-reader \
        || return "$WARNED"
}

# The barks_fantagraphics search modules (mutmut.sh --package fantagraphics), under
# three minutes.
mutation_fantagraphics() {
    echo "mutation: barks_fantagraphics search modules"
    with_display bash "${SCRIPT_DIR}/mutmut.sh" --package fantagraphics || return 1
    uv run python "${SCRIPT_DIR}/mutation_survivors.py" --package-dir src/barks-fantagraphics \
        || return "$WARNED"
}

# What this machine mutates: BARKS_OVERNIGHT_MUTATION_SCOPE, so two Linux machines can
# share the work rather than both doing all of it. A failure outranks a warning.
mutation() {
    local scope="${BARKS_OVERNIGHT_MUTATION_SCOPE:-all}" status=0 part from="the environment"
    if [[ " ${FROM_OVERNIGHT_ENV} " == *" BARKS_OVERNIGHT_MUTATION_SCOPE "* ]]; then
        from=".env.overnight"
    elif [[ -z "${BARKS_OVERNIGHT_MUTATION_SCOPE+x}" ]]; then
        from="the default"
    fi
    echo "mutation: scope ${scope} (from ${from})"
    case "$scope" in
    all | core | fantagraphics) ;;
    *)
        echo "mutation: BARKS_OVERNIGHT_MUTATION_SCOPE is '${scope}': all, core or fantagraphics"
        return 1
        ;;
    esac
    for part in core fantagraphics; do
        [[ "$scope" == all || "$scope" == "$part" ]] || continue
        local part_status=0
        "mutation_${part}" || part_status=$?
        if ((part_status == 1)); then
            status=1
        elif ((part_status != 0 && status == 0)); then
            status=$part_status
        fi
    done
    return "$status"
}

# What the runs leave behind, last, when nothing else is running: a warning, never a
# failure, as nothing tested is wrong when it cannot.
tidy() {
    local status=0 prune
    uv run python "${SCRIPT_DIR}/prune_onefile_cache.py" || status=$WARNED
    echo "tidy: uv's cache, $(uv cache size -H 2>/dev/null || echo '?') before pruning"
    prune=0
    timeout 600 uv cache prune || prune=$?
    if ((prune == 124)); then
        echo "tidy: uv cache prune still waiting after ten minutes: another uv process holds the cache"
        status=$WARNED
    elif ((prune != 0)); then
        status=$WARNED
    fi
    echo "tidy: uv's cache, $(uv cache size -H 2>/dev/null || echo '?') after"
    return "$status"
}

# Run one stage. It returns SKIPPED (saying why) or WARNED as well as pass/fail.
run_stage() {
    local status=0
    case "$1" in
    data)
        uv run scripts/data_manifest.py || status=$?
        # Its 3 is a folder that differs from the manifest: a warning, not a failure.
        ((status == 3)) && return "$WARNED"
        return "$status"
        ;;
    validate) uv run scripts/validate-barks-reader-files.py --full-load-check --strict-wiki ;;
    panel-sources) uv run scripts/check-barks-panel-sources.py ;;
    build-check)
        env -u VIRTUAL_ENV uv run --offline --project ../barks-comic-building \
            barks-check-build --log-level SUCCESS --check-panel-segment-image-size
        ;;
    wiki-order)
        if [[ -d ../barks-wiki ]]; then
            uv run python scripts/pull_sibling.py ../barks-wiki --stage wiki-order || status=$WARNED
        fi
        uv run scripts/check_wiki_story_order.py --quiet || return "$WARNED"
        return "$status"
        ;;
    wiki-copy) uv run scripts/check_wiki_copy.py ;;
    # The benchmarks import the UI, whose screen metrics need a display.
    lint) with_display bash "${SCRIPT_DIR}/full-lint.sh" ;;
    audit) uv audit || return "$WARNED" ;;
    pytest)
        uv sync --locked
        COVERAGE_FILE="${cov_dir}/.coverage.unit" \
            with_display uv run pytest -q --cov --cov-report=term:skip-covered
        ;;
    # The seed is chosen here and printed: -q hides pytest-randomly's own header
    # line, so a shuffled failure could not be replayed.
    random-order)
        local seed=$((RANDOM * 32768 + RANDOM))
        echo "random-order: seed ${seed}; replay with:"
        echo "  uv run --with pytest-randomly pytest -q --randomly-seed=${seed}"
        with_display uv run --with pytest-randomly pytest -q --randomly-seed="$seed"
        ;;
    dep-drift) dep_drift ;;
    siblings) siblings ;;
    build)
        if [[ -n "$app" ]]; then
            echo "build: skipped - using --app ${app}"
            return "$SKIPPED"
        fi
        bash "${SCRIPT_DIR}/build.sh"
        ;;
    smoke)
        if [[ -z "$exe" ]]; then
            echo "smoke: skipped - no executable (the build stage did not make one; or give --app)"
            return "$SKIPPED"
        fi
        bash "${SCRIPT_DIR}/smoke-test-build.sh" --press-escape "$exe"
        ;;
    gui)
        local args=()
        [[ -n "$exe" ]] && args=(--app "$exe")
        [[ -z "$exe" ]] && echo "gui: no executable, so no built-app stage"
        if [[ -n "${BARKS_OVERNIGHT_GUI_STAGES:-}" ]]; then
            echo "gui: only ${BARKS_OVERNIGHT_GUI_STAGES} (BARKS_OVERNIGHT_GUI_STAGES)"
            args+=(--only "$BARKS_OVERNIGHT_GUI_STAGES")
        fi
        BARKS_OVERNIGHT_SOAK_STEPS="${BARKS_OVERNIGHT_SOAK_STEPS:-1000}" \
            BARKS_OVERNIGHT_SOAK_SEEDS="${BARKS_OVERNIGHT_SOAK_SEEDS:-$(soak_seeds)}" \
            BARKS_PROBE_COVERAGE="$cov_dir" \
            bash "${SCRIPT_DIR}/run_gui_overnight.sh" "${args[@]}"
        ;;
    gui-timings)
        local jsonl="${REPO_ROOT}/${log_dir}/gui-timings.jsonl"
        BARKS_GUI_TIMINGS="$jsonl" bash "${SCRIPT_DIR}/run_gui_tests.sh" --headless --progress \
            || status=$?
        # A failed suite outranks drift; drift alone is a warning.
        if ! PYTHONPATH="src/barks-reader/tests/gui:scripts" uv run python -m barks_gui.timings \
            drift "$jsonl" && ((status == 0)); then
            status=$WARNED
        fi
        return "$status"
        ;;
    coverage) coverage_stage ;;
    dead-code) dead_code ;;
    docs-refs) uv run scripts/check_docs_refs.py --quiet || return "$WARNED" ;;
    mutation) mutation ;;
    tidy) tidy ;;
    esac
}

# Three walks a night, new ones each night (10#: day 008 is not octal).
soak_seeds() {
    local day=$((10#$(date +%j)))
    echo "$((day * 10 + 1)) $((day * 10 + 2)) $((day * 10 + 3))"
}

elapsed() {
    printf '%dh%02dm' $(($1 / 3600)) $(($1 % 3600 / 60))
}

# The results so far, to summary.txt - rewritten after every stage, so a run
# stopped part way still leaves what it found.
write_summary() {
    {
        echo "==== overnight run, ${stamp} ($(git rev-parse --short HEAD)): $1 ===="
        for i in "${!names[@]}"; do
            printf '%-14s %-8s %4dm%02ds\n' "${names[$i]}" "${results[$i]}" \
                "$((durations[i] / 60))" "$((durations[i] % 60))"
        done
        echo "logs: ${log_dir}/"
    } >"${log_dir}/summary.txt"
}

selected=()
for name in "${STAGES[@]}"; do
    wanted "$name" && selected+=("$name")
done
echo "run_overnight: ${#selected[@]} stages: ${selected[*]}"
echo "run_overnight: to stop it and everything it started: Ctrl-C, or kill $$"
echo "run_overnight: results so far in ${log_dir}/summary.txt"

# A stage, its output to the screen and its log; the status is run_stage's
# (pipefail: tee's own never masks it).
log_stage() {
    run_stage "$1" 2>&1 | tee "${log_dir}/$1.log"
}

# Stopping the run stops the stage running, and the stages after it are not
# started: the same signal handling as the GUI runners (see _gui_run.sh).
GUI_RUNNER=run_overnight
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
        "$SKIPPED") results+=("skipped") ;;
        "$WARNED") results+=("WARNED") ;;
        *)
            results+=("FAILED")
            failed=1
            ;;
        esac
    fi
    # The build stage runs in a child, so its executable is picked up here.
    if [[ "$name" == build && "$status" -eq 0 && -x "$BUILT_EXE" ]]; then
        exe="$BUILT_EXE"
    fi
    names+=("$name")
    durations+=("$((SECONDS - started))")
    echo "==== ${name}: ${results[-1]} in $((durations[-1] / 60))m$((durations[-1] % 60))s ===="
    if [[ -n "$GUI_INTERRUPTED" ]]; then
        write_summary "stopped during ${name}, $(elapsed $((SECONDS - run_started))) in"
        # A GUI stage's runner cleans up what it started on its way out; this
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

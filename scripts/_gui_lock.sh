#!/usr/bin/env bash
# Sourced by run_gui_tests.sh, run_benchmark.sh and record_benchmark_baseline.sh (which
# take the lock), gui-probe.sh (which looks at it) and gui-queue.sh (which lists it):
# one GUI run or benchmark at a time on this machine, whichever folder each starts from.
#
# The lock is an flock on ~/.cache/barks-gui/lock: in the home folder, as the nightly
# job may have no $XDG_RUNTIME_DIR. The kernel frees it when the last process holding the
# file open has gone, so nothing needs clearing after a kill. Besides the runner only
# what the runner starts directly holds it, pytest above all. That is on purpose: pytest
# outlives a runner killed with -9 and goes on driving its displays, so the next run must
# wait for it. It goes no further: Python closes the file for whatever it starts, so a
# leftover X server or app holds up nobody.
#
# When several wait, whose turn is next is the kernel's choice. A run that waits asks
# before the next stage of a long run can, so a day's work slips in between two stages.
#
# Env: BARKS_GUI_LOCK_WAIT (seconds to wait at most; 0 gives up at once; unset waits
# until its turn), BARKS_GUI_LOCK_DIR (another folder for the lock: the tests').

GUI_LOCK_DIR="${BARKS_GUI_LOCK_DIR:-$HOME/.cache/barks-gui}"
GUI_LOCK_FD=""
# The exit code of a run that gave up waiting (EX_TEMPFAIL: try again later).
GUI_LOCK_BUSY=75
# How often a waiting run looks whether someone else has the lock by now. It gets the
# lock the moment it is free, whatever this says.
_GUI_LOCK_LOOK_SECS=5

# Open the lock file on GUI_LOCK_FD, or fail when this machine cannot have a queue.
_gui_lock_open() {
    command -v flock >/dev/null || return 1
    mkdir -p "$GUI_LOCK_DIR/waiting" 2>/dev/null || return 1
    [[ -w "$GUI_LOCK_DIR" ]] || return 1
    exec {GUI_LOCK_FD}>>"$GUI_LOCK_DIR/lock"
}

# One line about this process, for the others to read: pid, start time, folder, what.
_gui_lock_card() {
    printf '%s\t%s\t%s\t%s\n' "$$" "$(date +%s)" "$PWD" "$1"
}

# "a GUI run started 15:02 in worktrees/splash-wall (pid 38512)", from such a line.
gui_lock_describe() {
    local pid started folder what when
    IFS=$'\t' read -r pid started folder what <<<"$1"
    if [[ -z "$what" ]]; then
        echo "a run that has not said what it is"
        return
    fi
    when="$(date -d "@$started" +%H:%M)"
    [[ "$(date -d "@$started" +%F)" == "$(date +%F)" ]] || when="$(date -d "@$started" '+%F %H:%M')"
    case "$folder" in
    */.claude/worktrees/*) folder="worktrees/${folder##*/.claude/worktrees/}" ;;
    *) folder="${folder##*/}" ;;
    esac
    if kill -0 "$pid" 2>/dev/null; then
        echo "$what started $when in $folder (pid $pid)"
    else
        echo "$what started $when in $folder (pid $pid was killed, but its tests are still going)"
    fi
}

# Who has the lock, in words.
gui_lock_holder() {
    gui_lock_describe "$(cat "$GUI_LOCK_DIR/holder" 2>/dev/null || true)"
}

# Whether a run has the lock now. Asked in a subshell, so nothing stays open.
gui_lock_taken() (
    _gui_lock_open || exit 1
    # Shared, so that two that only look do not get in each other's way.
    flock -n -s "$GUI_LOCK_FD" && exit 1
    exit 0
)

# gui_lock_wait NAME WHAT [LIMIT]: open the lock and get it, saying on stderr who has it
# meanwhile. Returns GUI_LOCK_BUSY when LIMIT seconds (BARKS_GUI_LOCK_WAIT) were not enough.
gui_lock_wait() {
    local name="$1" what="$2" limit="${3:-${BARKS_GUI_LOCK_WAIT:-}}"
    if [[ -n "$limit" && ! "$limit" =~ ^[0-9]+$ ]]; then
        echo "$name: BARKS_GUI_LOCK_WAIT must be whole seconds, not '$limit'" >&2
        return 2
    fi
    if ! _gui_lock_open; then
        echo "$name: WARNING no queue here (needs flock and $GUI_LOCK_DIR): starting at once" >&2
        return 0
    fi
    flock -n "$GUI_LOCK_FD" && return 0

    # A run that took the lock this instant is still writing down who it is.
    sleep 0.2
    if [[ "$limit" == 0 ]]; then
        echo "$name: not started: the machine is taken by $(gui_lock_holder)" >&2
        return "$GUI_LOCK_BUSY"
    fi
    local card="$GUI_LOCK_DIR/waiting/$$" begun=$SECONDS told="" holder slice left
    _gui_lock_card "$what" >"$card"
    while :; do
        holder="$(gui_lock_holder)"
        if [[ "$holder" != "$told" ]]; then
            echo "$name: waiting for $holder" >&2
            told="$holder"
        fi
        slice=$_GUI_LOCK_LOOK_SECS
        if [[ -n "$limit" ]]; then
            left=$((limit - (SECONDS - begun)))
            if ((left <= 0)); then
                rm -f "$card"
                echo "$name: gave up after ${limit}s" >&2
                return "$GUI_LOCK_BUSY"
            fi
            ((left < slice)) && slice=$left
        fi
        flock -w "$slice" "$GUI_LOCK_FD" && break
    done
    rm -f "$card"
    echo "$name: its turn came after $((SECONDS - begun))s" >&2
}

# gui_lock_take NAME WHAT [LIMIT]: have the lock until this process and what it runs are
# gone, or exit: GUI_LOCK_BUSY when the wait was too long.
gui_lock_take() {
    local status=0
    gui_lock_wait "$@" || status=$?
    [[ "$status" -eq 0 ]] || exit "$status"
    [[ -z "$GUI_LOCK_FD" ]] || _gui_lock_card "$2" >"$GUI_LOCK_DIR/holder"
}

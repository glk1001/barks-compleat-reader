#!/usr/bin/env bash
# A folder of its own for each working session: a git worktree in .claude/worktrees/NAME,
# on a branch session/NAME, ready to run the app, the tests and every check.
#
#   scripts/session-worktree.sh start NAME     # make one at local main, print its path
#   scripts/session-worktree.sh list           # each one: its commits and unfinished work
#   scripts/session-worktree.sh land [NAME]    # put its commits on local main
#   scripts/session-worktree.sh remove NAME    # take it away again
#
# It works on the main folder's .claude/worktrees wherever it is run from; `land` without
# a name means the folder it is run in.
#
# `land` only moves main forward to commits already made and checked. It stops when main
# has moved since, and then says how to rebase and which tests to run again. It never
# pushes. Unfinished work in the main folder stays as it is: git refuses to land over a
# file that has some.
#
# `remove` refuses while anything would be lost with the folder: uncommitted work, a
# commit that is not on main, a process still working in it. What git ignores there
# (build/, new benchmark baselines) goes with it.
#
# The sibling repos are linked beside the session folders, for the checks that read them.
# Run their own tools from inside (`cd ../barks-ocr`; uv's --project fails through the
# link). They use the main folder's shared packages, not the session's, until it lands.
#
# Never run `prek install` in a session folder: the hooks are shared, and would then run
# from a folder that is soon gone. They already work there.
set -euo pipefail

die() {
    echo "session-worktree: $*" >&2
    exit 1
}

usage() {
    sed -n '/^#   scripts/p' "${BASH_SOURCE[0]}" | sed 's/^# *//' >&2
    exit 2
}

HERE="$(git rev-parse --show-toplevel)" || die "not in a git repository"
MAIN="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
FOLDERS="$MAIN/.claude/worktrees"

# What a checkout needs and git does not carry.
NEEDED=(
    .env.runtime
    .benchmarks
    src/comic-utils/src/comic_utils/get_panel_bytes.py
    src/barks-reader/src/barks_reader/_version.py
)
# Read by checks that look for them beside the checkout.
SIBLINGS=(barks-wiki barks-ocr barks-comic-building)

# The folder of a session that exists.
folder_of() {
    [[ "$1" =~ ^[a-z0-9][a-z0-9-]*$ ]] || die "a name is small letters, digits and hyphens, not '$1'"
    [[ -e "$FOLDERS/$1/.git" ]] || die "no session folder called $1 (see: list)"
    echo "$FOLDERS/$1"
}

unfinished() {
    git -C "$1" status --porcelain
}

# How many commits the second of two has that the first has not.
ahead() {
    git -C "$MAIN" rev-list --count "$1..$2"
}

# Take back a folder half made: it is of no use, and nothing has been done in it yet.
undo_start() {
    git -C "$MAIN" worktree remove --force "$FOLDERS/$1"
    git -C "$MAIN" branch --quiet -D "session/$1"
}

cmd_start() {
    [[ $# -eq 1 ]] || usage
    local name="$1" folder="$FOLDERS/$1" item sibling
    [[ "$name" =~ ^[a-z0-9][a-z0-9-]*$ ]] ||
        die "a name is small letters, digits and hyphens, not '$name'"
    [[ ! -e "$folder" ]] || die "$name is there already: $folder"
    ! git -C "$MAIN" show-ref --verify --quiet "refs/heads/session/$name" ||
        die "the branch session/$name is still there: git branch -d session/$name, or another name"

    mkdir -p "$FOLDERS"
    git -C "$MAIN" worktree add --quiet -b "session/$name" "$folder" main
    # shellcheck disable=SC2064  # the name as it is now
    trap "undo_start $name" EXIT
    for item in "${NEEDED[@]}"; do
        if [[ -e "$MAIN/$item" ]]; then
            cp -r "$MAIN/$item" "$folder/$item"
        else
            echo "session-worktree: WARNING the main folder has no $item to copy" >&2
        fi
    done
    for sibling in "${SIBLINGS[@]}"; do
        if [[ -d "$MAIN/../$sibling" && ! -e "$FOLDERS/$sibling" ]]; then
            ln -s "../../../$sibling" "$FOLDERS/$sibling"
        fi
    done
    env -u VIRTUAL_ENV uv sync --locked --quiet --directory "$folder" >&2 ||
        die "uv sync failed: no session folder made"
    trap - EXIT
    echo "$folder"
}

cmd_list() {
    local folder name head changes line found=""
    for folder in "$FOLDERS"/*/; do
        folder="${folder%/}"
        # The links to the sibling repos are not session folders.
        [[ ! -L "$folder" && -e "$folder/.git" ]] || continue
        found=1
        name="${folder##*/}"
        head="$(git -C "$folder" rev-parse HEAD)"
        changes="$(unfinished "$folder" | wc -l)"
        line="$(ahead main "$head") commit(s) not on main, $changes file(s) uncommitted"
        printf '%-20s from %s, %s; main has moved %s since\n' "$name" \
            "$(git -C "$MAIN" rev-parse --short "$(git -C "$MAIN" merge-base main "$head")")" \
            "$line" "$(ahead "$head" main)"
    done
    [[ -n "$found" ]] || echo "no session folders"
}

# The parts of the app a range of commits touches whose behaviour only the GUI tests see:
# each package's ui/ and core/navigation/, one a line.
gui_parts() {
    git -C "$MAIN" diff --name-only "$1" |
        sed -nE 's#^(src/[^/]+)/.*/(ui|core/navigation)/.*#\1#p' | sort -u
}

cmd_land() {
    [[ $# -le 1 ]] || usage
    local folder head base count both
    if [[ $# -eq 1 ]]; then
        folder="$(folder_of "$1")"
    else
        folder="$HERE"
        [[ "$folder" == "$FOLDERS"/* ]] || die "not in a session folder: name the one to land"
    fi
    [[ -z "$(unfinished "$folder")" ]] || {
        git -C "$folder" status --short >&2
        die "uncommitted work in $folder: commit it first"
    }
    [[ "$(git -C "$MAIN" symbolic-ref --short HEAD 2>/dev/null)" == main ]] ||
        die "the main folder is not on main"

    head="$(git -C "$folder" rev-parse HEAD)"
    count="$(ahead main "$head")"
    if [[ "$count" -eq 0 ]]; then
        echo "session-worktree: nothing to land"
        return
    fi
    base="$(git -C "$MAIN" merge-base main "$head")"
    if [[ "$base" != "$(git -C "$MAIN" rev-parse main)" ]]; then
        echo "session-worktree: not landed: main has moved by $(ahead "$head" main) commit(s):" >&2
        git -C "$MAIN" log --oneline "$base..main" >&2
        echo "Rebase:    git -C $folder rebase main" >&2
        echo "Run again: the unit tests and the static checks" >&2
        both="$(comm -12 <(gui_parts "$base..main") <(gui_parts "$base..$head"))"
        [[ -z "$both" ]] ||
            echo "           and the GUI tests: both changed the screens or the navigation of ${both//$'\n'/, }" >&2
        exit 1
    fi
    git -C "$MAIN" merge --ff-only --quiet "$head" || die "not landed: see above"
    echo "session-worktree: on main now, not pushed:"
    git -C "$MAIN" log --oneline "$base..$head"
    if git -C "$MAIN" diff --name-only "$base..$head" | grep -qx uv.lock; then
        echo "session-worktree: the packages changed: run 'uv sync --locked' in $MAIN"
    fi
}

# Every process whose current folder is "$1" or in it.
working_in() {
    local process
    for process in /proc/[0-9]*; do
        case "$(readlink "$process/cwd" 2>/dev/null)/" in
        "$1"/*) echo "  ${process#/proc/} $(tr '\0' ' ' 2>/dev/null <"$process/cmdline" | cut -c1-100)" ;;
        esac
    done
}

cmd_remove() {
    [[ $# -eq 1 ]] || usage
    local folder branch busy
    folder="$(folder_of "$1")"
    # Out of the folder, so that this script is not found working in it itself.
    cd "$MAIN"
    branch="$(git -C "$folder" symbolic-ref --quiet --short HEAD || true)"
    [[ -z "$(unfinished "$folder")" ]] || {
        git -C "$folder" status --short >&2
        die "$1 has uncommitted work: not removed"
    }
    [[ "$(ahead main "$(git -C "$folder" rev-parse HEAD)")" -eq 0 ]] || {
        git -C "$folder" log --oneline main..HEAD >&2
        die "$1 has commits that are not on main: not removed (land them first)"
    }
    ! grep -qsF "$folder/" "$MAIN"/.git/hooks/* ||
        die "the git hooks run from $1: 'uv run prek install' in $MAIN first"
    busy="$(working_in "$folder")"
    [[ -z "$busy" ]] || {
        echo "$busy" >&2
        die "$1 is in use by these: not removed"
    }
    # --force: git's own objection would be to the ignored files, the packages above all.
    git worktree remove --force "$folder"
    [[ "$branch" != session/* ]] || git branch --quiet -d "$branch"
    echo "session-worktree: $1 removed"
}

case "${1:-}" in
start | list | land | remove) "cmd_$1" "${@:2}" ;;
*) usage ;;
esac

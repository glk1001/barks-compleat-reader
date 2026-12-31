#!/usr/bin/env bash
# Say which GUI run or benchmark has this machine, and which are waiting for it.
#
# The runs queue by themselves (_gui_lock.sh); this only looks. An app opened by hand
# with gui-probe.sh is not in the queue.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/_gui_lock.sh
source "${SCRIPT_DIR}/_gui_lock.sh"

if gui_lock_taken; then
    echo "running: $(gui_lock_holder)"
else
    echo "running: nothing"
fi
for card in "$GUI_LOCK_DIR"/waiting/*; do
    # One whose process has gone was stopped while it waited.
    if ! kill -0 "${card##*/}" 2>/dev/null; then
        rm -f "$card"
        continue
    fi
    echo "waiting: $(gui_lock_describe "$(cat "$card")")"
done

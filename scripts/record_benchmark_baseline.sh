#!/usr/bin/env bash
# Record a fresh benchmark baseline. pytest-benchmark auto-prefixes the save name
# with an incrementing counter, so repeated runs of `--benchmark-save=baseline`
# produce 0003_baseline, 0004_baseline, 0005_baseline, ... in .benchmarks/.
#
# After recording, point run_benchmark.sh's --benchmark-compare= at the new file.
#
# It waits for a GUI run or another benchmark to end first, as either would spoil the
# times (_gui_lock.sh); --no-wait gives up at once instead, with exit code 75.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/_benchmark_cpu_guard.sh
source "${SCRIPT_DIR}/_benchmark_cpu_guard.sh"
# shellcheck source=scripts/_gui_lock.sh
source "${SCRIPT_DIR}/_gui_lock.sh"

lock_wait=()
if [[ "${1:-}" == --no-wait ]]; then
    lock_wait=(0)
    shift
fi
gui_lock_take record_benchmark_baseline "a benchmark recording" "${lock_wait[@]}"
require_stable_cpu

SAVE_NAME="${1:-baseline}"

uv run pytest src/barks-reader/tests/benchmarks/ \
    --benchmark-save="${SAVE_NAME}"

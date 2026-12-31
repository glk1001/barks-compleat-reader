#!/bin/bash
# The width of an image of the given height, at the aspect ratio of an inset or of a view.
#
#   scripts/image_width.sh inset|view HEIGHT

set -euo pipefail

usage() {
    echo "usage: $(basename "$0") inset|view HEIGHT" >&2
    exit 2
}

[[ $# -eq 2 ]] || usage

case "$1" in
    inset) declare -r ASPECT_RATIO=1.036 ;;
    view) declare -r ASPECT_RATIO=1.31 ;;
    *) usage ;;
esac

echo "width = $(echo "${ASPECT_RATIO}*$2" | bc)"

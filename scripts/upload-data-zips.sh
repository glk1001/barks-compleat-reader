#!/bin/bash
# upload-data-zips.sh - Publish the two data packs as a new dedicated data-vN
# GitHub release.
#
# The ~2GB of data packs rarely change, so they live on their own data-v*
# release instead of being duplicated onto every app release (see "Deployment"
# in README.md). Run this only when the data packs have actually changed.
#
# Expects barks-reader-data-1.barkspack and barks-reader-data-2.barkspack to already exist
# (produced by `bash scripts/build-data-zips.sh`). Then:
#   1. Reads the tag from the packs: each carries "Reader Files/data-pack.json" naming
#      its data pack N, so the release is data-vN. Both packs must agree, and N must be
#      above every data-vN release that exists (a stale build is refused, not renumbered).
#   2. Hashes both zips into SHA256SUMS.txt.
#   3. Creates a DRAFT release and uploads both zips plus the checksums to it,
#      so a failed or partial upload is never publicly visible.
#   4. Verifies the uploaded byte sizes match the local files.
#   5. Publishes the release, marked pre-release so it can never become
#      GitHub's "Latest" (the website's version resolver depends on that).
#   6. Points DATA_TAG in website/app.html and the data-pack links in
#      .github/workflows/build.yml at the new tag, copies the pack's version file to
#      scripts/data-pack-manifest.json (the record of what was published, which
#      `data_manifest.py --pack` holds the main PC's data against), and prints the
#      exact commit and push commands. It never commits or pushes itself.
#
# Refuses to run with uncommitted changes to tracked files: the tag bump must land
# as its own commit, and a bump that is not pushed leaves the live website pointing at the
# old release while its download buttons already name the new pack files (404s).
#
# Usage: bash scripts/upload-data-zips.sh [--zips-dir <dir>] [--yes] [--dry-run]

set -eo pipefail

# shellcheck source=scripts/_data_release.sh
source "$(dirname "$0")/_data_release.sh"
# These packs are ~1.2GB each, and a size check cannot see a flipped byte - only a
# truncation. Publish real hashes so a bad copy is identifiable as a bad copy.
CHECKSUMS_FILE="SHA256SUMS.txt"
WEBSITE_FILE="website/app.html"
WORKFLOW_FILE=".github/workflows/build.yml"
PACK_MANIFEST_FILE="scripts/data-pack-manifest.json"

GREEN='\033[0;32m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m'

ZIPS_DIR="."
ASSUME_YES=0
DRY_RUN=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --zips-dir) ZIPS_DIR="$2"; shift 2 ;;
        --yes) ASSUME_YES=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        *) echo -e "${RED}Unknown argument: $1${NC}" >&2; exit 1 ;;
    esac
done

cd "$(dirname "$0")/.."

# --- Refuse a dirty tree ---
# Untracked files are fine (the packs and SHA256SUMS.txt sit in the repo root); only
# modifications to tracked files matter, because step 6 edits two tracked files and
# that edit has to be the only thing in the resulting commit.
DIRTY=$(git status --porcelain --untracked-files=no)
if [[ -n "$DIRTY" ]]; then
    echo -e "${RED}Uncommitted changes to tracked files - commit or stash them first:${NC}" >&2
    echo "$DIRTY" >&2
    exit 1
fi
BRANCH=$(git rev-parse --abbrev-ref HEAD)

for zip in "${ZIPS_DIR}/${DATA1_ZIP}" "${ZIPS_DIR}/${DATA2_ZIP}"; do
    if [[ ! -f "$zip" ]]; then
        echo -e "${RED}Missing \"$zip\" - run 'bash scripts/build-data-zips.sh' first," \
            "or point --zips-dir at the directory holding the zips.${NC}" >&2
        exit 1
    fi
done

sha256_of() {
    # sha256sum is GNU; macOS ships shasum instead.
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | cut -d" " -f1
    else
        shasum -a 256 "$1" | cut -d" " -f1
    fi
}

# Before anything is created: GitHub would refuse an oversized pack partway through.
for zip in "${ZIPS_DIR}/${DATA1_ZIP}" "${ZIPS_DIR}/${DATA2_ZIP}"; do
    check_pack_size "$zip" || exit 1
done

SIZE1=$(file_size "${ZIPS_DIR}/${DATA1_ZIP}")
SIZE2=$(file_size "${ZIPS_DIR}/${DATA2_ZIP}")

# --- The new tag comes from the packs; the previous one from GitHub ---
NEW_N=$(pack_version "${ZIPS_DIR}/${DATA1_ZIP}") || {
    echo -e "${RED}\"${DATA1_ZIP}\" carries no \"${PACK_MEMBER}\": rebuild the packs with" \
        "'bash scripts/build-data-zips.sh'.${NC}" >&2
    exit 1
}
N2=$(pack_version "${ZIPS_DIR}/${DATA2_ZIP}") || N2="none"
if [[ "$N2" != "$NEW_N" ]]; then
    echo -e "${RED}The packs disagree: \"${DATA1_ZIP}\" is data pack ${NEW_N} and" \
        "\"${DATA2_ZIP}\" is ${N2}. Rebuild both.${NC}" >&2
    exit 1
fi
NEW_TAG="data-v${NEW_N}"
LAST_N=$(latest_data_version) || {
    echo -e "${RED}Cannot list the data-vN releases on GitHub (gh offline or not logged in).${NC}" >&2
    exit 1
}
if ((NEW_N <= LAST_N)); then
    echo -e "${RED}The packs are data pack ${NEW_N}, but data-v${LAST_N} is already published:" \
        "rebuild them ('bash scripts/build-data-zips.sh' numbers the next release).${NC}" >&2
    exit 1
fi
if [[ "$LAST_N" == 0 ]]; then
    OLD_TAG=""
else
    OLD_TAG="data-v${LAST_N}"
fi

echo -e "${YELLOW}New release:${NC}  ${NEW_TAG} on ${REPO}"
echo -e "${YELLOW}Uploading:${NC}"
echo "  ${ZIPS_DIR}/${DATA1_ZIP} ($((SIZE1 / 1024 / 1024)) MB)"
echo "  ${ZIPS_DIR}/${DATA2_ZIP} ($((SIZE2 / 1024 / 1024)) MB)"

# Uploading unchanged zips is almost always a mistake - the whole point of
# data-v* releases is that a new one means the data actually changed.
if [[ -n "$OLD_TAG" ]]; then
    # Only the packs, and by size alone: the checksums file differs every release, and
    # comparing by name would miss a pack that was merely renamed (as when the extension
    # changed from .zip to .barkspack).
    OLD_SIZES=$(gh release view "$OLD_TAG" --repo "$REPO" --json assets \
        -q '.assets[] | select(.name | startswith("barks-reader-data-")) | .size' | sort -n)
    NEW_SIZES=$(printf '%s\n%s\n' "$SIZE1" "$SIZE2" | sort -n)
    if [[ "$OLD_SIZES" == "$NEW_SIZES" ]]; then
        echo -e "${YELLOW}WARNING: both zips are byte-for-byte the same SIZE as the ones on" \
            "${OLD_TAG} - are you sure the data packs have changed?${NC}"
    fi
fi

if [[ $DRY_RUN == 1 ]]; then
    echo -e "${GREEN}Dry run - stopping before creating the release.${NC}"
    exit 0
fi

if [[ $ASSUME_YES != 1 ]]; then
    read -r -p "Create and publish ${NEW_TAG}? [y/N] " answer
    [[ "$answer" == "y" || "$answer" == "Y" ]] || { echo "Aborted."; exit 1; }
fi

# --- Checksums ---
# Written with bare filenames, in sha256sum's own format, so a user who downloads
# all three assets into one directory can run "sha256sum -c SHA256SUMS.txt".
echo -e "${YELLOW}Hashing both zips (~2GB, takes a moment)...${NC}"
printf '%s  %s\n%s  %s\n' \
    "$(sha256_of "${ZIPS_DIR}/${DATA1_ZIP}")" "$DATA1_ZIP" \
    "$(sha256_of "${ZIPS_DIR}/${DATA2_ZIP}")" "$DATA2_ZIP" \
    > "${ZIPS_DIR}/${CHECKSUMS_FILE}"
cat "${ZIPS_DIR}/${CHECKSUMS_FILE}"
SIZE_SUMS=$(file_size "${ZIPS_DIR}/${CHECKSUMS_FILE}")

# --- Create draft, upload, verify, publish ---
echo -e "${YELLOW}Creating draft release ${NEW_TAG}...${NC}"
gh release create "$NEW_TAG" --repo "$REPO" --target main --draft --prerelease \
    --title "Barks Reader Data Packs (v${NEW_N})" \
    --notes "The two data packs required by every Barks Reader release. They rarely change, so they live on this dedicated release instead of being duplicated onto each app release.

Download **both** packs and place them beside the app executable before first launch (see the [installation guide](https://glk1001.github.io/barks-compleat-reader/website/app.html#installation)). They are ordinary zip archives with a \`.barkspack\` extension so that browsers (Safari in particular) do not unpack them on download - leave them as they are, the app unpacks them itself.

- ${DATA1_ZIP}
- ${DATA2_ZIP}

\`${CHECKSUMS_FILE}\` lists the SHA-256 of both packs. A download of this size can truncate silently, so if the reader reports a bad or empty archive, check the packs against it first (\`sha256sum -c ${CHECKSUMS_FILE}\`)."

echo -e "${YELLOW}Uploading both zips (this is ~2GB - be patient)...${NC}"
gh release upload "$NEW_TAG" --repo "$REPO" \
    "${ZIPS_DIR}/${DATA1_ZIP}" "${ZIPS_DIR}/${DATA2_ZIP}" "${ZIPS_DIR}/${CHECKSUMS_FILE}"

echo -e "${YELLOW}Verifying uploaded sizes...${NC}"
UPLOADED=$(gh release view "$NEW_TAG" --repo "$REPO" --json assets \
    -q '.assets[] | "\(.name) \(.size)"' | sort)
EXPECTED=$(printf '%s %s\n%s %s\n%s %s\n' \
    "$DATA1_ZIP" "$SIZE1" "$DATA2_ZIP" "$SIZE2" "$CHECKSUMS_FILE" "$SIZE_SUMS" | sort)
if [[ "$UPLOADED" != "$EXPECTED" ]]; then
    echo -e "${RED}Uploaded assets don't match the local files:${NC}" >&2
    diff <(echo "$EXPECTED") <(echo "$UPLOADED") >&2 || true
    echo -e "${RED}Draft ${NEW_TAG} left unpublished - fix and re-upload, or delete it with:" \
        "gh release delete ${NEW_TAG} --repo ${REPO} --cleanup-tag${NC}" >&2
    exit 1
fi

echo -e "${YELLOW}Publishing ${NEW_TAG} (as pre-release)...${NC}"
gh release edit "$NEW_TAG" --repo "$REPO" --draft=false --prerelease

# --- Point the website and CI workflow at the new tag; record what was published ---
perl -pi -e "s/const DATA_TAG = 'data-v[0-9]+'/const DATA_TAG = '${NEW_TAG}'/" "$WEBSITE_FILE"
perl -pi -e "s|releases/download/data-v[0-9]+/|releases/download/${NEW_TAG}/|g" "$WORKFLOW_FILE"
unzip -p "${ZIPS_DIR}/${DATA1_ZIP}" "$PACK_MEMBER" > "$PACK_MANIFEST_FILE"

echo
echo -e "${GREEN}=================================================="
echo -e "Done: https://github.com/${REPO}/releases/tag/${NEW_TAG}"
echo -e "==================================================${NC}"
echo -e "Updated DATA_TAG in ${WEBSITE_FILE} and the data-pack links in ${WORKFLOW_FILE};"
echo -e "wrote the published pack's version file to ${PACK_MANIFEST_FILE}."
echo
echo -e "${YELLOW}The live website now 404s on the data-pack buttons until this is pushed:${NC}"
echo -e "  git add ${WEBSITE_FILE} ${WORKFLOW_FILE} ${PACK_MANIFEST_FILE}"
echo -e "  git commit -m 'chore(release): point the data-pack links at ${NEW_TAG}'"
echo -e "  git push origin ${BRANCH}"
echo
echo -e "Then consider deleting the old ${OLD_TAG:-data-v?} release once nothing links to it."

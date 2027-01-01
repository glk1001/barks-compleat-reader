"""The ``barks-data`` command."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from loguru import logger

from .errors import ExportError
from .schema import Release
from .sqlite_file import write_sqlite
from .tables import get_tables
from .text_files import check_text_folders, write_json_and_csv

if TYPE_CHECKING:
    from collections.abc import Sequence

DEFAULT_OUTPUT_DIR: Final = Path("build/barks-data")
SQLITE_FILES: Final = {
    Release.PUBLIC: Path("public/barks-data.sqlite"),
    # Its name says so too, for when it is copied somewhere else.
    Release.PRIVATE: Path("private/barks-data-private.sqlite"),
}

# A git hook can have these set, and git then answers for the hook's repo wherever it is asked.
_GIT_PLACE_VARS: Final = frozenset({"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"})


def _would_git_track(folder: Path) -> bool:
    """Return whether git would take a file put in a folder, which need not exist yet."""
    existing = folder.absolute()
    while not existing.is_dir():
        existing = existing.parent
    env = {name: value for name, value in os.environ.items() if name not in _GIT_PLACE_VARS}

    def ask_git(*args: str) -> int:
        try:
            return subprocess.run(  # noqa: S603
                ["git", "-C", str(existing), *args],  # noqa: S607
                capture_output=True,
                check=False,
                env=env,
            ).returncode
        except FileNotFoundError:
            return -1  # No git, so nothing for it to take.

    is_in_repo = ask_git("rev-parse", "--show-toplevel") == 0
    return is_in_repo and ask_git("check-ignore", "-q", str(folder.absolute() / "file")) != 0


def _export(output_dir: Path, *, with_speech: bool) -> None:
    if _would_git_track(output_dir):
        msg = f'Git would track what is written to "{output_dir}": choose a folder it ignores.'
        raise ExportError(msg)
    for name in SQLITE_FILES.values():
        check_text_folders((output_dir / name).parent)

    counts: dict[Release, dict[str, int]] = {}
    for release, name in SQLITE_FILES.items():
        tables = get_tables(release, with_speech=with_speech)
        counts[release] = write_sqlite(tables, output_dir / name)
        write_json_and_csv(output_dir / name, tables)

    print(f"{'private':>8} {'public':>8}")  # noqa: T201
    for name, count in counts[Release.PRIVATE].items():
        public_count = counts[Release.PUBLIC].get(name)
        shown = "-" if public_count is None else f"{public_count:,}"
        print(f"{count:>8,} {shown:>8} {name}")  # noqa: T201
    print(f"Written to {output_dir}. What is in its private folder is not to be released.")  # noqa: T201


def main(args: Sequence[str] | None = None) -> int:
    """Run the command.

    Args:
        args: Its arguments, or None for those of the command line.

    Returns:
        The exit status: 0, or 1 when nothing was written.

    """
    parser = argparse.ArgumentParser(prog="barks-data", description="The Barks data, for others.")
    commands = parser.add_subparsers(required=True, metavar="command")
    export = commands.add_parser("export", help="write the data as SQLite, JSON and CSV")
    export.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        metavar="DIR",
        help=f"where to write it (default: {DEFAULT_OUTPUT_DIR})",
    )
    export.add_argument(
        "--with-speech",
        action="store_true",
        help="add the panels and the speech, from the files under ~/Books/Carl Barks",
    )
    options = parser.parse_args(args)

    # It logs each story it looks up, many times over.
    logger.disable("barks_fantagraphics.comics_database")
    try:
        _export(options.output, with_speech=options.with_speech)
    except ExportError as error:
        print(f"barks-data: {error}", file=sys.stderr)  # noqa: T201
        return 1
    finally:
        logger.enable("barks_fantagraphics.comics_database")
    return 0

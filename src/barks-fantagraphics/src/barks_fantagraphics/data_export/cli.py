"""The ``barks-data`` command."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from .sqlite_file import ExportError, write_sqlite
from .tables import TABLES

if TYPE_CHECKING:
    from collections.abc import Sequence

DEFAULT_OUTPUT_DIR: Final = Path("build/barks-data")
PRIVATE_FILE: Final = Path("private/barks-data-private.sqlite")


def _would_git_track(folder: Path) -> bool:
    """Return whether git would take a file put in a folder, which need not exist yet."""
    existing = folder.absolute()
    while not existing.is_dir():
        existing = existing.parent

    def ask_git(*args: str) -> int:
        try:
            return subprocess.run(  # noqa: S603
                ["git", "-C", str(existing), *args],  # noqa: S607
                capture_output=True,
                check=False,
            ).returncode
        except FileNotFoundError:
            return -1  # No git, so nothing for it to take.

    is_in_repo = ask_git("rev-parse", "--show-toplevel") == 0
    return is_in_repo and ask_git("check-ignore", "-q", str(folder.absolute() / "file")) != 0


def _export(output_dir: Path) -> None:
    if _would_git_track(output_dir):
        msg = f'Git would track what is written to "{output_dir}": choose a folder it ignores.'
        raise ExportError(msg)
    file = output_dir / PRIVATE_FILE
    counts = write_sqlite(TABLES, file)
    for name, count in counts.items():
        print(f"{count:>7,} {name}")  # noqa: T201
    print(f"Written, and not to be released: {file}")  # noqa: T201


def main(args: Sequence[str] | None = None) -> int:
    """Run the command.

    Args:
        args: Its arguments, or None for those of the command line.

    Returns:
        The exit status: 0, or 1 when nothing was written.

    """
    parser = argparse.ArgumentParser(prog="barks-data", description="The Barks data, for others.")
    commands = parser.add_subparsers(required=True, metavar="command")
    export = commands.add_parser("export", help="write the data to a SQLite file")
    export.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        metavar="DIR",
        help=f"where to write it (default: {DEFAULT_OUTPUT_DIR})",
    )
    options = parser.parse_args(args)

    try:
        _export(options.output)
    except ExportError as error:
        print(f"barks-data: {error}", file=sys.stderr)  # noqa: T201
        return 1
    return 0

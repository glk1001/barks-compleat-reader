"""The Reader's extra info: a note for some of the titles, in the markup the Reader shows.

The notes are text to be written and read, so they are in a text file, `data/extra-info.md`,
which starts by saying how it is laid out.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from .barks_titles import STR_TITLE_TO_ENUM, Titles
from .comics_consts import INTERNAL_DATA_DIR

if TYPE_CHECKING:
    from pathlib import Path

EXTRA_INFO_FILE: Final = INTERNAL_DATA_DIR / "extra-info.md"

_HEADING: Final = "# "
_COMMENT_LINE: Final = re.compile(r"\s*<!--.*-->\s*")
_BLANK_LINES: Final = re.compile(r"\n{3,}")


def read_extra_info(file: Path = EXTRA_INFO_FILE) -> dict[Titles, str]:
    """Read the notes from their text file.

    Args:
        file: The file to read.

    Returns:
        Each title's note, in the order of the file.

    Raises:
        ValueError: A heading is not a title or is there twice, a title has no note, or there
            is text before the first heading. The message has the line's number.

    """
    lines_of_title: dict[Titles, list[str]] = {}
    heading_line_nums: dict[Titles, int] = {}
    title: Titles | None = None
    for line_num, line in enumerate(file.read_text(encoding="utf-8").split("\n"), start=1):
        where = f"{file.name}, line {line_num}"
        if _COMMENT_LINE.fullmatch(line):
            continue
        if line.startswith(_HEADING):
            name = line.removeprefix(_HEADING).strip()
            title = STR_TITLE_TO_ENUM.get(name)
            if title is None:
                msg = f'{where}: "{name}" is not a title.'
                raise ValueError(msg)
            if title in lines_of_title:
                msg = f'{where}: "{name}" already has a note, at line {heading_line_nums[title]}.'
                raise ValueError(msg)
            lines_of_title[title] = []
            heading_line_nums[title] = line_num
        elif title is not None:
            lines_of_title[title].append(line.rstrip())
        elif line.strip():
            msg = f"{where}: there is text before the first title."
            raise ValueError(msg)

    # A comment between two paragraphs leaves the blank lines of both its sides.
    notes = {
        title: _BLANK_LINES.sub("\n\n", "\n".join(lines).strip())
        for title, lines in lines_of_title.items()
    }
    for title, note in notes.items():
        if not note:
            msg = f"{file.name}, line {heading_line_nums[title]}: this title has no note."
            raise ValueError(msg)
    return notes


BARKS_EXTRA_INFO: Final[dict[Titles, str]] = read_extra_info()

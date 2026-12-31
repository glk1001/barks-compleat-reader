"""Reading the picks for the wall of splash pages, which ``generate_splash_tiles.py`` cuts."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_titles import STR_TITLE_TO_ENUM
from sound_effect_tiles import ChoicesError

if TYPE_CHECKING:
    from barks_fantagraphics.barks_titles import Titles

CHOICES_FILE: Final = Path(__file__).with_name("splash_choices.txt")


def read_splash_choices(text: str) -> dict[Titles, list[str]]:
    """Return the pages of the choices file, by their story.

    Args:
        text: The file: a line for each story, as ``Lost in the Andes! = 17, 20``.

    Raises:
        ChoicesError: A line is not of that form, or its story is not one or is there twice.

    """
    choices: dict[Titles, list[str]] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        name, _, listed = line.rpartition(" = ")
        title = STR_TITLE_TO_ENUM.get(name.strip())
        pages = [page.strip() for page in listed.split(",")]
        if title is None or title in choices or not all(page.isdecimal() for page in pages):
            msg = f"Line {number} is no story and its pages, or has one again: {line!r}."
            raise ChoicesError(msg)
        choices[title] = pages
    return choices

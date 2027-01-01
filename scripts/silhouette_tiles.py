"""Reading the picks for the wall of silhouettes, which ``generate_silhouette_tiles.py`` cuts."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from barks_fantagraphics.barks_titles import STR_TITLE_TO_ENUM
from barks_reader.core.silhouette_wall import SILHOUETTE_KINDS
from sound_effect_tiles import ChoicesError

if TYPE_CHECKING:
    from barks_fantagraphics.barks_titles import Titles

CHOICES_FILE: Final = Path(__file__).with_name("silhouette_choices.txt")
_PANEL: Final = re.compile(r"(\d+)/(\d+)", re.ASCII)


class SilhouetteChoice(NamedTuple):
    """A pick, as the choices file has it.

    Attributes:
        title: The story.
        page: Its page, as the reader numbers it.
        panel: The panel of that page, from 1.
        kind: What kind of silhouette it is, one of ``SILHOUETTE_KINDS``.

    """

    title: Titles
    page: int
    panel: int
    kind: str


def read_silhouette_choices(text: str) -> list[SilhouetteChoice]:
    """Return the picks of the choices file, in its order.

    Args:
        text: The file: under each ``[Classic]``, a line for each story of that kind, as
            ``Back to the Klondike = 19/3, 21/5``: a page and a panel of it.

    Raises:
        ChoicesError: A line is not of that form, its story or its kind is not one, it is under
            no kind, or it has a panel that is there already.

    """
    choices: dict[tuple[Titles, int, int], SilhouetteChoice] = {}
    kind: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("["):
            kind = line.strip().strip("[]")
            if kind not in SILHOUETTE_KINDS:
                msg = f"Line {number} is no kind of silhouette: {line!r}."
                raise ChoicesError(msg)
            continue
        name, _, listed = line.rpartition(" = ")
        title = STR_TITLE_TO_ENUM.get(name.strip())
        panels = [_PANEL.fullmatch(each.strip()) for each in listed.split(",")]
        for panel in panels:
            if kind is None or title is None or panel is None:
                msg = f"Line {number} is no story and its panels under a kind: {line!r}."
                raise ChoicesError(msg)
            key = (title, int(panel[1]), int(panel[2]))
            if key in choices:
                msg = f"Line {number} has panel {panel[0]} again: {line!r}."
                raise ChoicesError(msg)
            choices[key] = SilhouetteChoice(*key, kind)
    return list(choices.values())

"""The panels picked by eye for a wall of whole panels: reading the list, and finding them.

The walls of silhouettes and of irregular panels each have such a list, under the kinds of the
wall. What is made of the panels is each wall's own to say.
"""

from __future__ import annotations

import json
import re
from itertools import groupby
from typing import TYPE_CHECKING, Final, NamedTuple

from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM
from barks_fantagraphics.comic_book_info import ONE_PAGERS, get_one_pager_fanta_vol_and_page
from comic_utils.comic_consts import JSON_FILE_EXT
from sound_effect_tiles import ChoicesError
from wall_cutting import page_file
from whole_panels import PickedPanel, order_drawn, volume_pages

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.comics_database import ComicsDatabase
    from barks_reader.core.comic_book_page_info import ComicLayoutBuilder

_PANEL: Final = re.compile(r"(\d+)/(\d+)", re.ASCII)


class PanelChoice(NamedTuple):
    """A pick, as a choices file has it.

    Attributes:
        title: The story.
        page: Its page, as the reader numbers it.
        panel: The panel of that page, from 1.
        kind: What kind it is, one of the wall's.

    """

    title: Titles
    page: int
    panel: int
    kind: str


def read_panel_choices(text: str, kinds: Collection[str], wall: str) -> list[PanelChoice]:
    """Return the picks of the choices file, in its order.

    Args:
        text: The file: under each ``[Classic]``, a line for each story of that kind, as
            ``Back to the Klondike = 19/3, 21/5``: a page and a panel of it.
        kinds: The kinds there are.
        wall: What is on the wall, as an error is to say: "silhouette".

    Raises:
        ChoicesError: A line is not of that form, its story or its kind is not one, it is under
            no kind, or it has a panel that is there already.

    """
    choices: dict[tuple[Titles, int, int], PanelChoice] = {}
    kind: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("["):
            kind = line.strip().strip("[]")
            if kind not in kinds:
                msg = f"Line {number} is no kind of {wall}: {line!r}."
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
            choices[key] = PanelChoice(*key, kind)
    return list(choices.values())


def _pages_of(
    comics_database: ComicsDatabase, builder: ComicLayoutBuilder, title: Titles
) -> tuple[int, dict[str, str]]:
    """Return a story's volume and its pages there. A one-pager is page 1 of itself."""
    if title not in ONE_PAGERS:
        return volume_pages(comics_database, builder, title)
    volume, page = get_one_pager_fanta_vol_and_page(title)
    if volume is None or page is None:
        msg = f'"{ENUM_TO_STR_TITLE[title]}" is a one-pager in no known volume.'
        raise ChoicesError(msg)
    return volume, {"1": f"{page:03}"}


def find_picked_panels(
    comics_database: ComicsDatabase,
    builder: ComicLayoutBuilder,
    segments_dir: Path,
    choices: Iterable[PanelChoice],
) -> list[tuple[str, PickedPanel]]:
    """Return the kind of each pick, and where its panel is.

    Args:
        comics_database: Where the stories' pages are.
        builder: Lays the stories' pages out as the reader does, from the same directory.
        segments_dir: The directory of the volumes' panel-segments files.
        choices: The picks, as ``read_panel_choices``.

    Returns:
        The picks in the wall's order: by the year of the story, a year's stories in the order
        Barks drew them.

    Raises:
        ChoicesError: A story has no such page, or the page no such panel.

    """

    def volume_dir(volume: int) -> Path:
        return segments_dir / comics_database.get_fantagraphics_volume_title(volume)

    found = []
    in_order = sorted(choices, key=lambda c: (order_drawn(c.title), c.page, c.panel))
    for title, picks in groupby(in_order, key=lambda c: c.title):
        volume, fanta_pages = _pages_of(comics_database, builder, title)
        for pick in picks:
            fanta_page = fanta_pages.get(str(pick.page))
            if fanta_page is None:
                msg = f'"{ENUM_TO_STR_TITLE[title]}" has no page {pick.page}.'
                raise ChoicesError(msg)
            segments_file = page_file(volume, fanta_page, volume_dir, JSON_FILE_EXT)
            segments = json.loads(segments_file.read_text(encoding="utf-8"))
            if not 1 <= pick.panel <= len(segments["panels"]):
                msg = f'"{ENUM_TO_STR_TITLE[title]}" page {pick.page} has no panel {pick.panel}.'
                raise ChoicesError(msg)
            picked = PickedPanel(
                title, str(pick.page), volume, fanta_page, pick.panel, segments_file
            )
            found.append((pick.kind, picked))
    return found

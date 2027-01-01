#!/usr/bin/env python
# ruff: noqa: T201

"""Cut the tiles of the wall of splash pages.

The wall (``docs/plans/splash-kinds.md``) has one tile for each page in ``splash_choices.txt``,
picked by eye. A tile is the page's splash panel, whole, cut along its outline from the
restored page, so this runs only on a machine with the image pipeline's directories. Which
panel that is, and where, is the reader's own panel-segments files', as the app has it.

``--wall-file`` writes the wall as the app reads it (``core/splash_wall.py``): its table, and the
tiles, encrypted with ``BARKS_ZIPS_KEY``. Without it, the picks are only checked.

Usage:
    uv run scripts/generate_splash_tiles.py \
        --segments-dir "~/opt/barks-reader/Reader Files/Fantagraphics-panel-segments" \
        --wall-file "~/opt/barks-reader/Reader Files/On the Wall.zip"
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final

import typer
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.splash_pages import get_panel_fractions, get_splash_panel
from barks_reader.core.splash_wall import SplashTile
from barks_reader.core.wall_file import TILES_DIR
from comic_utils.comic_consts import JSON_FILE_EXT
from dotenv import load_dotenv
from sound_effect_tiles import ChoicesError
from splash_tiles import CHOICES_FILE, read_splash_choices
from validate_barks_reader_core import make_layout_builder
from wall_zip import KEY_VARIABLE, write_wall_file
from whole_panels import PickedPanel, cut_whole_panels, order_drawn, volume_pages

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from barks_fantagraphics.barks_titles import Titles
    from barks_reader.core.comic_book_page_info import ComicLayoutBuilder
    from wall_cutting import CutTile

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
# A tile's height in pixels: that of the wall's highest rows on a page as tall as a 4K screen.
_TILE_HEIGHT: Final = 720


def find_splashes(
    comics_database: ComicsDatabase,
    builder: ComicLayoutBuilder,
    segments_dir: Path,
    choices: Mapping[Titles, Sequence[str]],
) -> list[PickedPanel]:
    """Return where the splash panel of each pick is.

    Args:
        comics_database: Where the stories' pages are.
        builder: Lays the stories' pages out as the reader does, from the same directory.
        segments_dir: The directory of the volumes' panel-segments files.
        choices: The picks, as ``read_splash_choices``.

    Returns:
        The picks in the wall's order: by the year of the story, a year's stories in the order
        Barks drew them.

    Raises:
        ChoicesError: A story has no such page, or the page has no splash.

    """
    splashes = []
    for title in sorted(choices, key=order_drawn):
        volume, fanta_pages = volume_pages(comics_database, builder, title)
        volume_dir = segments_dir / comics_database.get_fantagraphics_volume_title(volume)
        for page in sorted(choices[title], key=int):
            fanta_page = fanta_pages.get(page)
            if fanta_page is None:
                msg = f'"{ENUM_TO_STR_TITLE[title]}" has no page {page}.'
                raise ChoicesError(msg)
            segments_file = volume_dir / (fanta_page + JSON_FILE_EXT)
            segments = json.loads(segments_file.read_text(encoding="utf-8"))
            index = get_splash_panel(get_panel_fractions(segments))
            if index is None:
                msg = f'"{ENUM_TO_STR_TITLE[title]}" page {page} has no splash.'
                raise ChoicesError(msg)
            picked = PickedPanel(title, page, volume, fanta_page, index + 1, segments_file)
            splashes.append(picked)
    return splashes


def wall_table(splashes: Iterable[PickedPanel], cuts: Iterable[CutTile]) -> list[SplashTile]:
    """Return the wall's tiles as the app reads them, in the order of the splashes.

    Args:
        splashes: The splashes.
        cuts: Their tiles.

    """
    return [
        SplashTile(
            title=splash.title,
            page=splash.page,
            volume=splash.volume,
            fanta_page=splash.fanta_page,
            panel=splash.panel,
            image=f"{TILES_DIR}/{number:03}.jpg",
            aspect=cut.aspect,
        )
        for number, (splash, cut) in enumerate(zip(splashes, cuts, strict=True), start=1)
    ]


def main(
    segments_dir: Annotated[
        Path, typer.Option(help="The Barks Reader's Fantagraphics-panel-segments directory.")
    ],
    wall_file: Annotated[
        Path | None, typer.Option(help="Write the wall the app reads to this file.")
    ] = None,
) -> None:
    """Find the picked splashes, and cut the wall's tiles from their pages."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    segments_dir = segments_dir.expanduser()
    comics_database = ComicsDatabase()
    choices = read_splash_choices(CHOICES_FILE.read_text(encoding="utf-8"))
    builder = make_layout_builder(comics_database, segments_dir)
    splashes = find_splashes(comics_database, builder, segments_dir, choices)
    print(f"{len(splashes)} splashes on the wall, from {len(choices)} stories.")
    if wall_file is None:
        return

    load_dotenv(REPO_ROOT / ".env.runtime")
    wall_file = wall_file.expanduser()
    cuts = cut_whole_panels(comics_database, splashes, _TILE_HEIGHT)
    table = wall_table(splashes, cuts)
    pictures = {tile.image: cut.image for tile, cut in zip(table, cuts, strict=True)}
    write_wall_file(wall_file, table, pictures.__getitem__, os.environ[KEY_VARIABLE])
    print(f"Wrote {wall_file}: {wall_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    typer.run(main)

#!/usr/bin/env python
# ruff: noqa: T201

"""Cut the tiles of the wall of silhouettes.

The wall (``docs/plans/silhouette-wall.md``) has one tile for each panel in
``silhouette_choices.txt``, picked by eye. A tile is the panel, whole, cut along its outline from
the restored page, so this runs only on a machine with the image pipeline's directories. Where
the panel is on its page is the reader's own panel-segments files', as the app has it.

``--wall-file`` writes the wall as the app reads it (``core/silhouette_wall.py``): its table, and
the tiles, encrypted with ``BARKS_ZIPS_KEY``. Without it, the picks are only checked.

Usage:
    uv run scripts/generate_silhouette_tiles.py \
        --segments-dir "~/opt/barks-reader/Reader Files/Fantagraphics-panel-segments" \
        --wall-file "~/opt/barks-reader/Reader Files/Silhouettes.zip"
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final

import typer
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_reader.core.silhouette_wall import SilhouetteTile
from barks_reader.core.wall_file import TILES_DIR
from dotenv import load_dotenv
from panel_choices import find_picked_panels
from silhouette_tiles import CHOICES_FILE, read_silhouette_choices
from validate_barks_reader_core import make_layout_builder
from wall_cutting import TILE_HEIGHT, CutTile
from wall_zip import KEY_VARIABLE, write_wall_file
from whole_panels import PickedPanel, cut_whole_panels

if TYPE_CHECKING:
    from collections.abc import Iterable

REPO_ROOT: Final = Path(__file__).resolve().parent.parent


def wall_table(
    silhouettes: Iterable[tuple[str, PickedPanel]], cuts: Iterable[CutTile]
) -> list[SilhouetteTile]:
    """Return the wall's tiles as the app reads them, in the order of the silhouettes.

    Args:
        silhouettes: Each silhouette's kind, and its panel.
        cuts: Their tiles.

    """
    return [
        SilhouetteTile(
            title=picked.title,
            page=None if picked.title in ONE_PAGERS else picked.page,
            kind=kind,
            volume=picked.volume,
            fanta_page=picked.fanta_page,
            panel=picked.panel,
            image=f"{TILES_DIR}/{number:03}.jpg",
            aspect=cut.aspect,
        )
        for number, ((kind, picked), cut) in enumerate(zip(silhouettes, cuts, strict=True), start=1)
    ]


def main(
    segments_dir: Annotated[
        Path, typer.Option(help="The Barks Reader's Fantagraphics-panel-segments directory.")
    ],
    wall_file: Annotated[
        Path | None, typer.Option(help="Write the wall the app reads to this file.")
    ] = None,
) -> None:
    """Find the picked silhouettes, and cut the wall's tiles from their pages."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    segments_dir = segments_dir.expanduser()
    comics_database = ComicsDatabase()
    choices = read_silhouette_choices(CHOICES_FILE.read_text(encoding="utf-8"))
    builder = make_layout_builder(comics_database, segments_dir)
    silhouettes = find_picked_panels(comics_database, builder, segments_dir, choices)
    stories = len({choice.title for choice in choices})
    print(f"{len(silhouettes)} silhouettes on the wall, from {stories} stories.")
    if wall_file is None:
        return

    load_dotenv(REPO_ROOT / ".env.runtime")
    wall_file = wall_file.expanduser()
    picks = [picked for _kind, picked in silhouettes]
    cuts = cut_whole_panels(comics_database, picks, TILE_HEIGHT)
    table = wall_table(silhouettes, cuts)
    pictures = {tile.image: cut.image for tile, cut in zip(table, cuts, strict=True)}
    write_wall_file(wall_file, table, pictures.__getitem__, os.environ[KEY_VARIABLE])
    print(f"Wrote {wall_file}: {wall_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    typer.run(main)

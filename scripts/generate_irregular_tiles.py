#!/usr/bin/env python
# ruff: noqa: T201

"""Cut the tiles of the wall of irregular panels.

The wall (``docs/plans/irregular-panels-wall.md``) has one tile for each panel in
``irregular_choices.txt``, picked by eye. A tile is the rectangle round the panel, cut from the
restored page with what its neighbors have there, so this runs only on a machine with the image
pipeline's directories. The panel's shape is beside it in the wall's table, and the app cuts the
tile to it. Where the panel is on its page is the reader's own panel-segments files', as the app
has it; the shapes of the round ones are ``irregular_round_shapes.json``'s.

``--wall-file`` writes the wall as the app reads it (``core/irregular_wall.py``): its table, and
the tiles, encrypted with ``BARKS_ZIPS_KEY``. Without it, the picks and shapes are only checked.

Usage:
    uv run scripts/generate_irregular_tiles.py \
        --segments-dir "~/opt/barks-reader/Reader Files/Fantagraphics-panel-segments" \
        --wall-file "~/opt/barks-reader/Reader Files/Irregular Panels.zip"
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final

import typer
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_reader.core.irregular_wall import IrregularTile
from barks_reader.core.wall_file import TILES_DIR
from barks_reader.core.wall_shapes import box_round
from dotenv import load_dotenv
from irregular_tiles import (
    CHOICES_FILE,
    ROUND_SHAPES_FILE,
    panel_shape,
    read_irregular_choices,
    read_round_shapes,
    shape_name,
)
from panel_choices import find_picked_panels
from sound_effect_tiles import ChoicesError
from validate_barks_reader_core import make_layout_builder
from wall_zip import KEY_VARIABLE, write_wall_file
from whole_panels import cut_parts_of_pages

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from barks_reader.core.wall_shapes import Shape
    from wall_cutting import CutTile
    from whole_panels import PickedPanel

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
# A row of this wall on a page as tall as a 4K screen: its tiles are large.
_TILE_HEIGHT: Final = 560


def find_shapes(panels: Sequence[PickedPanel], round_shapes: Mapping[str, Shape]) -> list[Shape]:
    """Return the shape of every panel on the wall, in their order.

    Args:
        panels: The panels.
        round_shapes: The shapes of the round ones, as ``read_round_shapes``.

    Raises:
        ChoicesError: A panel has no shape, or there is a shape for a panel not on the wall.

    """
    if spare := sorted(set(round_shapes) - {shape_name(picked) for picked in panels}):
        msg = f"There are shapes for panels that are not on the wall: {', '.join(spare)}."
        raise ChoicesError(msg)
    return [
        panel_shape(
            picked, json.loads(picked.segments_file.read_text(encoding="utf-8")), round_shapes
        )
        for picked in panels
    ]


def wall_table(
    panels: Iterable[tuple[str, PickedPanel]], shapes: Iterable[Shape], cuts: Iterable[CutTile]
) -> list[IrregularTile]:
    """Return the wall's tiles as the app reads them, in the order of the panels.

    Args:
        panels: Each panel's kind, and the panel.
        shapes: Their shapes.
        cuts: Their tiles.

    """
    return [
        IrregularTile(
            title=picked.title,
            page=None if picked.title in ONE_PAGERS else picked.page,
            kind=kind,
            volume=picked.volume,
            fanta_page=picked.fanta_page,
            panel=picked.panel,
            image=f"{TILES_DIR}/{number:03}.jpg",
            aspect=cut.aspect,
            shape=shape,
        )
        for number, ((kind, picked), shape, cut) in enumerate(
            zip(panels, shapes, cuts, strict=True), start=1
        )
    ]


def main(
    segments_dir: Annotated[
        Path, typer.Option(help="The Barks Reader's Fantagraphics-panel-segments directory.")
    ],
    wall_file: Annotated[
        Path | None, typer.Option(help="Write the wall the app reads to this file.")
    ] = None,
) -> None:
    """Find the picked panels and their shapes, and cut the wall's tiles from their pages."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    segments_dir = segments_dir.expanduser()
    comics_database = ComicsDatabase()
    choices = read_irregular_choices(CHOICES_FILE.read_text(encoding="utf-8"))
    builder = make_layout_builder(comics_database, segments_dir)
    found = find_picked_panels(comics_database, builder, segments_dir, choices)
    picks = [picked for _kind, picked in found]
    shapes = find_shapes(picks, read_round_shapes(ROUND_SHAPES_FILE.read_text(encoding="utf-8")))
    stories = len({choice.title for choice in choices})
    print(f"{len(picks)} irregular panels on the wall, from {stories} stories.")
    if wall_file is None:
        return

    load_dotenv(REPO_ROOT / ".env.runtime")
    wall_file = wall_file.expanduser()
    boxes = [box_round(shape) for shape in shapes]
    cuts = cut_parts_of_pages(comics_database, picks, boxes, _TILE_HEIGHT)
    table = wall_table(found, shapes, cuts)
    pictures = {tile.image: cut.image for tile, cut in zip(table, cuts, strict=True)}
    write_wall_file(wall_file, table, pictures.__getitem__, os.environ[KEY_VARIABLE])
    print(f"Wrote {wall_file}: {wall_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    typer.run(main)

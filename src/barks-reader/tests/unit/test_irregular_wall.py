"""Tests for the wall of irregular panels: its tiles, their orders, and what is said."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.irregular_wall import (
    BY_KIND,
    BY_YEAR,
    IRREGULAR_WALL,
    IrregularTile,
    irregular_caption,
    irregular_note,
    read_irregular_wall,
)
from barks_reader.core.wall import WallCaption
from barks_reader.core.wall_file import WALL_TABLE, WallFileError, table_to_json

if TYPE_CHECKING:
    from pathlib import Path

_ROCKET = IrregularTile(
    title=Titles.DONALD_MINES_HIS_OWN_BUSINESS,
    page="9",
    kind="Zigzag",
    volume=5,
    fanta_page="046",
    panel=6,
    image="tiles/020.jpg",
    aspect=1.1,
    shape=((0.1, 0.1), (0.4, 0.1), (0.4, 0.3), (0.2, 0.5)),
)
_NEXT = replace(_ROCKET, panel=7)
_GAG = replace(_ROCKET, title=Titles.HIGH_RIDER, page=None, volume=20, fanta_page="126", panel=5)
_SLANTED = replace(_NEXT, kind="Slanted", panel=1)
_INSET = replace(_NEXT, kind="Inset", panel=2)
_ROUND = replace(_NEXT, kind="Round", panel=3)


def _written(tmp_path: Path, *tiles: IrregularTile) -> Path:
    file = tmp_path / "Irregular Panels.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))
    return file


def test_the_wall_is_read_from_its_file_with_its_shapes(tmp_path: Path) -> None:
    tiles = (_ROCKET, _GAG, _SLANTED)
    assert read_irregular_wall(_written(tmp_path, *tiles)) == tiles


def test_a_wall_with_a_kind_there_is_not_is_refused(tmp_path: Path) -> None:
    file = _written(tmp_path, _ROCKET, replace(_ROCKET, kind="Wavy"))
    with pytest.raises(WallFileError, match=r"no known kind: Wavy\.$"):
        read_irregular_wall(file)


def test_a_wall_without_shapes_is_refused(tmp_path: Path) -> None:
    file = tmp_path / "Irregular Panels.zip"
    table = table_to_json([_ROCKET]).replace('"shape"', '"outline"')
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table)
    with pytest.raises(WallFileError):
        read_irregular_wall(file)


def test_a_panel_is_told_by_its_story_its_shape_and_its_page() -> None:
    # Its title is not one Barks gave it, and is in parentheses.
    assert irregular_caption(_NEXT) == WallCaption(
        name="(Donald Mines His Own Business)", count="Zigzag", story="Page 9, 1947"
    )


def test_a_one_pager_has_no_page_to_say() -> None:
    assert irregular_caption(_GAG).story == "1957"


def test_the_rocket_bomb_alone_is_told_to_be_the_first() -> None:
    caption = irregular_caption(_ROCKET)
    assert caption.count == "The first panel to break right out of the grid"
    assert caption.story == "Zigzag. Page 9, 1947"
    assert irregular_note(_ROCKET) == "The first panel to break\nright out of the grid"
    assert irregular_note(_NEXT) is None


def test_the_panels_of_one_page_are_told_apart_in_the_log() -> None:
    assert _ROCKET.name == "Donald Mines His Own Business, page 9, panel 6"
    assert _GAG.name == "High Rider, panel 5"


def test_the_wall_opens_by_year_and_its_button_puts_it_by_kind() -> None:
    assert IRREGULAR_WALL.orders == (BY_YEAR, BY_KIND)
    tiles = (_ROUND, _ROCKET, _INSET, _SLANTED, _GAG)
    assert BY_YEAR.arrange(tiles) == tiles
    assert BY_KIND.arrange(tiles) == (_SLANTED, _ROCKET, _GAG, _INSET, _ROUND)


def test_its_tiles_have_shapes_and_no_list_of_stories() -> None:
    assert IRREGULAR_WALL.shapes is not None
    assert IRREGULAR_WALL.shapes.shape_of(_ROCKET) == _ROCKET.shape
    assert IRREGULAR_WALL.shapes.note_of(_NEXT) is None
    assert IRREGULAR_WALL.tag_of(_ROCKET) is None

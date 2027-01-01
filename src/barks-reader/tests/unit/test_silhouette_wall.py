"""Tests for the wall of silhouettes: its tiles, their orders, and what is said."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.silhouette_wall import (
    BY_KIND,
    BY_YEAR,
    SILHOUETTE_WALL,
    SilhouetteTile,
    read_silhouette_wall,
    silhouette_caption,
)
from barks_reader.core.wall import WallCaption
from barks_reader.core.wall_file import WALL_TABLE, WallFileError, table_to_json

if TYPE_CHECKING:
    from pathlib import Path

_GOLDIE = SilhouetteTile(
    title=Titles.BACK_TO_THE_KLONDIKE,
    page="19",
    kind="Classic",
    volume=12,
    fanta_page="062",
    panel=8,
    image="tiles/001.jpg",
    aspect=1.2,
)
_GAG = replace(_GOLDIE, title=Titles.HIGH_RIDER, page=None, volume=20, fanta_page="126", panel=5)
_LIGHT = replace(_GOLDIE, kind="Light and dark", panel=1)
_FAR = replace(_GOLDIE, kind="Far off", panel=2)
_SCENERY = replace(_GOLDIE, kind="Scenery", panel=3)


def _written(tmp_path: Path, *tiles: SilhouetteTile) -> Path:
    file = tmp_path / "Silhouettes.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))
    return file


def test_the_wall_is_read_from_its_file(tmp_path: Path) -> None:
    tiles = (_GOLDIE, _GAG, _LIGHT)
    assert read_silhouette_wall(_written(tmp_path, *tiles)) == tiles


def test_a_wall_with_a_kind_there_is_not_is_refused(tmp_path: Path) -> None:
    file = _written(tmp_path, _GOLDIE, replace(_GOLDIE, kind="Background"))
    with pytest.raises(WallFileError, match=r"no known kind: Background\.$"):
        read_silhouette_wall(file)


def test_a_silhouette_is_told_by_its_story_its_kind_and_its_page() -> None:
    assert silhouette_caption(_GOLDIE) == WallCaption(
        name="Back to the Klondike", count="Classic", story="Page 19, 1952"
    )


def test_a_one_pager_has_no_page_to_say() -> None:
    assert silhouette_caption(_GAG).story == "1957"


def test_the_silhouettes_of_one_page_are_told_apart_in_the_log() -> None:
    assert _GOLDIE.name == "Back to the Klondike, page 19, panel 8"
    assert _GAG.name == "High Rider, panel 5"


def test_the_wall_opens_by_year_and_its_button_puts_it_by_kind() -> None:
    assert SILHOUETTE_WALL.orders == (BY_YEAR, BY_KIND)
    tiles = (_SCENERY, _GOLDIE, _FAR, _LIGHT, _GAG)
    assert BY_YEAR.arrange(tiles) == tiles
    assert BY_KIND.arrange(tiles) == (_GOLDIE, _GAG, _LIGHT, _FAR, _SCENERY)


def test_a_silhouette_has_no_list_of_stories() -> None:
    assert SILHOUETTE_WALL.tag_of(_GOLDIE) is None

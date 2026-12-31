"""Tests for the wall of splash pages: its tiles, their orders, and what is said."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.splash_wall import (
    BY_KIND,
    BY_YEAR,
    SPLASH_WALL,
    SplashTile,
    get_kind_of_splash,
    read_splash_wall,
    splash_caption,
)
from barks_reader.core.wall import WallCaption
from barks_reader.core.wall_file import WALL_TABLE, WallFileError, table_to_json

if TYPE_CHECKING:
    from pathlib import Path

# This story has a splash of each kind: page 1 its title, page 6 the rocket, page 15 uncut.
_ROCKET = SplashTile(
    title=Titles.FORBIDIUM_MONEY_BIN_THE,
    page="6",
    volume=22,
    fanta_page="058",
    panel=1,
    image="tiles/001.jpg",
    aspect=1.2,
)
_TITLE = replace(_ROCKET, page="1")
_FULL = replace(_ROCKET, page="15")
_NO_SPLASH = replace(_ROCKET, page="7")


def _written(tmp_path: Path, *tiles: SplashTile) -> Path:
    file = tmp_path / "On the Wall.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))
    return file


def test_the_wall_is_read_from_its_file(tmp_path: Path) -> None:
    tiles = (_TITLE, _ROCKET, _FULL)
    assert read_splash_wall(_written(tmp_path, *tiles)) == tiles


def test_a_wall_with_a_page_that_is_no_splash_is_refused(tmp_path: Path) -> None:
    file = _written(tmp_path, _ROCKET, _NO_SPLASH)
    with pytest.raises(WallFileError, match=r"no splash: The Forbidium Money Bin, page 7\.$"):
        read_splash_wall(file)


def test_the_kind_of_a_splash_is_its_page_s_tag() -> None:
    kinds = [get_kind_of_splash(tile) for tile in (_TITLE, _ROCKET, _FULL, _NO_SPLASH)]
    assert kinds == [Tags.SPLASH_TITLE, Tags.SPLASH_CUT, Tags.SPLASH_FULL, None]


def test_a_splash_is_told_by_its_story_its_kind_and_its_page() -> None:
    assert splash_caption(_ROCKET) == WallCaption(
        name="(The Forbidium Money Bin)", count="Cut splash", story="Page 6, 1958"
    )
    assert splash_caption(_NO_SPLASH).count == ""


def test_the_splashes_of_one_story_are_told_apart_in_the_log() -> None:
    assert _ROCKET.name == "The Forbidium Money Bin, page 6"


def test_the_wall_opens_by_year_and_its_button_puts_it_by_kind() -> None:
    assert SPLASH_WALL.orders == (BY_YEAR, BY_KIND)
    tiles = (_NO_SPLASH, _TITLE, _ROCKET, _FULL)
    assert BY_YEAR.arrange(tiles) == tiles
    assert BY_KIND.arrange(tiles) == (_FULL, _ROCKET, _TITLE, _NO_SPLASH)


def test_a_splash_has_no_list_of_stories() -> None:
    assert SPLASH_WALL.tag_of(_ROCKET) is None

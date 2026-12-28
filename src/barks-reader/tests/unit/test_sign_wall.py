"""Tests for the wall of signs and headlines: the reading of its tiles."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.sign_wall import SIGN_KINDS, SignTile, read_sign_wall
from barks_reader.core.wall_file import WALL_TABLE, WallFileError, table_to_json

if TYPE_CHECKING:
    from pathlib import Path

_OMELET = SignTile(
    name="OMELET POP. 30",
    kind="Places and signposts",
    title=Titles.OMELET,
    page="1",
    volume=13,
    fanta_page="058",
    panel=1,
    image="tiles/001.jpg",
    aspect=1.4,
)


def _written(tmp_path: Path, *tiles: SignTile) -> Path:
    file = tmp_path / "Signs and Headlines.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))
    return file


def test_the_wall_is_read_from_its_file(tmp_path: Path) -> None:
    tiles = tuple(replace(_OMELET, kind=kind) for kind in SIGN_KINDS)
    assert read_sign_wall(_written(tmp_path, *tiles)) == tiles


def test_a_wall_with_a_kind_there_is_not_is_refused(tmp_path: Path) -> None:
    file = _written(tmp_path, _OMELET, replace(_OMELET, kind="Pies"))
    with pytest.raises(WallFileError, match=r"no known kind: Pies\.$"):
        read_sign_wall(file)

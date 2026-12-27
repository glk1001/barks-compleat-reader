"""Tests for the writing of a wall's file."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.wall_file import read_table
from cryptography.fernet import Fernet
from wall_zip import write_wall_file

if TYPE_CHECKING:
    from pathlib import Path

KEY = Fernet.generate_key().decode()


@dataclass(frozen=True)
class Tile:
    """A tile of a wall of nothing in particular."""

    name: str
    title: Titles
    image: str = "tiles/egg.jpg"


@pytest.fixture
def wall_file(tmp_path: Path) -> Path:
    """Return a wall's file that was written before."""
    file = tmp_path / "The Wall.zip"
    file.write_bytes(b"the last one")
    return file


def test_has_the_table_and_each_picture_encrypted(wall_file: Path) -> None:
    # Two tiles with one picture, as they can be given by hand.
    table = [Tile(name, Titles.LOST_IN_THE_ANDES) for name in ("Egg", "Chicken")]

    write_wall_file(wall_file, table, {"tiles/egg.jpg": b"a picture"}.__getitem__, KEY)

    assert read_table(wall_file, Tile) == tuple(table)
    with zipfile.ZipFile(wall_file) as archive:
        assert archive.namelist() == ["tiles.json", "tiles/egg.jpg"]
        assert Fernet(KEY).decrypt(archive.read("tiles/egg.jpg")) == b"a picture"
    assert list(wall_file.parent.glob("*.part")) == []


def test_a_picture_that_is_missing_leaves_the_last_wall_alone(wall_file: Path) -> None:
    with pytest.raises(KeyError):
        write_wall_file(wall_file, [Tile("Egg", Titles.LOST_IN_THE_ANDES)], {}.__getitem__, KEY)

    assert wall_file.read_bytes() == b"the last one"

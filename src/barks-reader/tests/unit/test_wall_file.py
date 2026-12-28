"""Tests for the reading of a wall's file, and for the form of its table."""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.wall_file import (
    WALL_TABLE,
    WallFileError,
    read_table,
    table_from_json,
    table_to_json,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class Tile:
    """A tile of a wall of nothing in particular."""

    name: str
    title: Titles


EGG = Tile("Egg", Titles.LOST_IN_THE_ANDES)
HAT = Tile("Hat", Titles.IF_THE_HAT_FITS)
# The bytes a zip has before a member's name, which its packed bytes follow.
_ZIP_MEMBER_HEADER = 30


def test_a_table_is_read_as_it_was_written() -> None:
    assert table_from_json(table_to_json([EGG, HAT]), Tile) == (EGG, HAT)


def test_the_table_has_a_story_by_its_title() -> None:
    assert json.loads(table_to_json([EGG])) == [{"name": "Egg", "title": "Lost in the Andes!"}]


@pytest.mark.parametrize(
    "text",
    [
        "not JSON",
        "7",
        '["Egg"]',
        "[[]]",
        "[{}]",
        '[{"name": "Egg", "title": "Lost in the Alps!"}]',
        '[{"title": "Lost in the Andes!"}]',
        '[{"name": "Egg", "title": "Lost in the Andes!", "color": "red"}]',
    ],
    ids=["not JSON", "a number", "a string", "a list", "bare", "no such story", "short", "extra"],
)
def test_any_other_text_is_refused(text: str) -> None:
    with pytest.raises(WallFileError, match="Not a wall's table"):
        table_from_json(text, Tile)


class TestReadTable:
    def test_reads_the_table_of_the_file(self, tmp_path: Path) -> None:
        file = tmp_path / "wall.zip"
        with zipfile.ZipFile(file, "w") as archive:
            archive.writestr(WALL_TABLE, table_to_json([EGG]))

        assert read_table(file, Tile) == (EGG,)

    def test_a_file_that_is_not_there_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(WallFileError, match="Cannot read the wall"):
            read_table(tmp_path / "wall.zip", Tile)

    def test_a_file_that_is_no_zip_is_refused(self, tmp_path: Path) -> None:
        (tmp_path / "wall.zip").write_text("CRASH!")

        with pytest.raises(WallFileError, match="Cannot read the wall"):
            read_table(tmp_path / "wall.zip", Tile)

    def test_a_zip_with_no_table_is_refused(self, tmp_path: Path) -> None:
        with zipfile.ZipFile(tmp_path / "wall.zip", "w") as archive:
            archive.writestr("tiles/z.jpg", b"")

        with pytest.raises(WallFileError, match=WALL_TABLE):
            read_table(tmp_path / "wall.zip", Tile)

    def test_a_zip_whose_table_is_damaged_is_refused(self, tmp_path: Path) -> None:
        """Its directory is whole, but not the packed bytes: a bad copy."""
        file = tmp_path / "wall.zip"
        with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(WALL_TABLE, table_to_json([EGG, HAT] * 50))
        data = bytearray(file.read_bytes())
        packed_at = _ZIP_MEMBER_HEADER + len(WALL_TABLE)
        data[packed_at : packed_at + 8] = b"\xff" * 8
        file.write_bytes(data)

        with pytest.raises(WallFileError, match="Cannot read the wall"):
            read_table(file, Tile)

    @pytest.mark.parametrize(
        "error",
        [EOFError(), RuntimeError("encrypted"), NotImplementedError("compression type 9")],
        ids=["cut short", "encrypted", "compression"],
    )
    def test_zipfiles_other_errors_are_refused_too(self, tmp_path: Path, error: Exception) -> None:
        file = tmp_path / "wall.zip"
        with zipfile.ZipFile(file, "w") as archive:
            archive.writestr(WALL_TABLE, table_to_json([EGG]))

        with (
            patch.object(zipfile.ZipFile, zipfile.ZipFile.read.__name__, side_effect=error),
            pytest.raises(WallFileError, match="Cannot read the wall"),
        ):
            read_table(file, Tile)

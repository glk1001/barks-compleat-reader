"""Tests for the wall of sound effects: its table, and the reading of its file."""
# cspell:ignore BAWOOM

from __future__ import annotations

import json
import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.sound_effects import (
    WALL_TABLE,
    SoundEffectsWallError,
    SoundEffectTile,
    TileCaption,
    TileOrder,
    in_order,
    read_wall,
    tile_caption,
    wall_from_json,
    wall_to_json,
)

if TYPE_CHECKING:
    from pathlib import Path

CRASH = SoundEffectTile(
    word="CRASH",
    count=170,
    also=("SMASH", "TINKLE"),
    title=Titles.LOST_IN_THE_ANDES,
    page="7",
    volume=7,
    fanta_page="042",
    panel=3,
    image="tiles/07-042-3.jpg",
    aspect=1.641,
)
# A one-pager's, which has no page to open at.
ZOW = SoundEffectTile("ZOW", 1, (), Titles.IF_THE_HAT_FITS, None, 7, "112", 1, "tiles/z.jpg", 1.0)


def test_a_tile_is_told_by_its_word_its_count_and_its_story() -> None:
    assert tile_caption(replace(CRASH, also=())) == TileCaption(
        word="CRASH", count="lettered 170 times", story="Lost in the Andes!, 1948"
    )


@pytest.mark.parametrize(("count", "said"), [(1, "once"), (2, "twice"), (3, "3 times")])
def test_a_word_lettered_seldom_is_said_to_be(count: int, said: str) -> None:
    assert tile_caption(replace(ZOW, count=count)).count == f"lettered {said}"


@pytest.mark.parametrize(
    ("also", "said"),
    [
        (("SMASH",), "SMASH"),
        (("SMASH", "TINKLE"), "SMASH and TINKLE"),
        (("SMASH", "TINKLE", "ZIP"), "SMASH, TINKLE and ZIP"),
    ],
)
def test_the_words_with_no_tile_of_their_own_are_named_by_the_one_that_has_their_picture(
    also: tuple[str, ...], said: str
) -> None:
    caption = tile_caption(replace(CRASH, also=also))
    assert caption.count == f"lettered 170 times, here with {said}"


def test_a_table_is_read_as_it_was_written() -> None:
    assert wall_from_json(wall_to_json([CRASH, ZOW])) == (CRASH, ZOW)


def test_the_table_has_a_story_by_its_title() -> None:
    (row,) = json.loads(wall_to_json([CRASH]))

    assert row["title"] == "Lost in the Andes!"


def _row(**changes: object) -> str:
    (row,) = json.loads(wall_to_json([CRASH]))
    return json.dumps([{**row, **changes}])


@pytest.mark.parametrize(
    "text",
    [
        "not JSON",
        "7",
        '["CRASH"]',
        "[[]]",
        "[{}]",
        _row(title="Lost in the Alps!"),
        _row(also=None),
        _row(color="red"),
    ],
    ids=["not JSON", "a number", "a string", "a list", "bare", "no such story", "also", "extra"],
)
def test_any_other_text_is_refused(text: str) -> None:
    with pytest.raises(SoundEffectsWallError, match="Not a table of sound effects"):
        wall_from_json(text)


class TestTheOrders:
    TILES = tuple(
        replace(ZOW, word=word, count=count)
        for word, count in (("ZIP", 9), ("BAWOOM", 1), ("CRASH", 9), ("BA-WOOM", 1), ("BAT", 3))
    )

    @staticmethod
    def _words(tiles: tuple[SoundEffectTile, ...]) -> list[str]:
        return [tile.word for tile in tiles]

    def test_the_most_used_are_first_and_words_used_alike_go_by_the_alphabet(self) -> None:
        ordered = in_order(self.TILES, TileOrder.MOST_USED)
        assert self._words(ordered) == ["CRASH", "ZIP", "BAT", "BA-WOOM", "BAWOOM"]

    def test_by_the_alphabet_a_hyphen_counts_for_nothing(self) -> None:
        ordered = in_order(self.TILES, TileOrder.A_TO_Z)
        assert self._words(ordered) == ["BAT", "BA-WOOM", "BAWOOM", "CRASH", "ZIP"]

    def test_each_order_is_the_others_other(self) -> None:
        assert TileOrder.MOST_USED.other is TileOrder.A_TO_Z
        assert TileOrder.A_TO_Z.other is TileOrder.MOST_USED


class TestReadWall:
    def test_reads_the_table_of_the_file(self, tmp_path: Path) -> None:
        file = tmp_path / "wall.zip"
        with zipfile.ZipFile(file, "w") as archive:
            archive.writestr(WALL_TABLE, wall_to_json([CRASH]))

        assert read_wall(file) == (CRASH,)

    def test_a_file_that_is_not_there_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SoundEffectsWallError, match="Cannot read the sound effects"):
            read_wall(tmp_path / "wall.zip")

    def test_a_file_that_is_no_zip_is_refused(self, tmp_path: Path) -> None:
        (tmp_path / "wall.zip").write_text("CRASH!")

        with pytest.raises(SoundEffectsWallError, match="Cannot read the sound effects"):
            read_wall(tmp_path / "wall.zip")

    def test_a_zip_with_no_table_is_refused(self, tmp_path: Path) -> None:
        with zipfile.ZipFile(tmp_path / "wall.zip", "w") as archive:
            archive.writestr("tiles/z.jpg", b"")

        with pytest.raises(SoundEffectsWallError, match=WALL_TABLE):
            read_wall(tmp_path / "wall.zip")

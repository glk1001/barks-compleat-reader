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
    SoundEffectTile,
    TileCaption,
    TileOrder,
    in_order,
    read_wall,
    tile_caption,
)
from barks_reader.core.wall_file import WALL_TABLE, WallFileError, table_to_json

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


def test_the_wall_is_read_from_its_file(tmp_path: Path) -> None:
    file = tmp_path / "wall.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json([CRASH, ZOW]))

    assert read_wall(file) == (CRASH, ZOW)


def test_a_table_with_no_words_for_the_others_in_a_picture_is_refused(tmp_path: Path) -> None:
    (row,) = json.loads(table_to_json([CRASH]))
    file = tmp_path / "wall.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, json.dumps([{**row, "also": None}]))

    with pytest.raises(WallFileError, match="Not a wall's table"):
        read_wall(file)

"""Tests for what one wall of pictures has that another has not."""

from __future__ import annotations

from dataclasses import replace

from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.sound_effects import SOUND_EFFECTS_WALL, SoundEffectTile
from barks_reader.core.wall import WallOrder

_TILES = tuple(
    SoundEffectTile(word, 1, (), Titles.TRICK_OR_TREAT, "3", 1, "010", 1, f"tiles/{word}.jpg", 1.5)
    for word in ("ZOW", "BAM", "POP")
)
_AS_READ: WallOrder[SoundEffectTile] = WallOrder("As read")
_SORTED: WallOrder[SoundEffectTile] = WallOrder("Sorted", key=lambda tile: tile.word)


def test_an_order_sorts_the_tiles_by_its_key_or_leaves_them_as_read() -> None:
    assert _AS_READ.arrange(_TILES) == _TILES
    assert [tile.name for tile in _SORTED.arrange(_TILES)] == ["BAM", "POP", "ZOW"]


def test_the_order_after_the_last_is_the_first() -> None:
    wall = replace(SOUND_EFFECTS_WALL, orders=(_AS_READ, _SORTED))
    assert wall.order_after(_AS_READ) is _SORTED
    assert wall.order_after(_SORTED) is _AS_READ


def test_with_one_order_there_is_no_other() -> None:
    wall = replace(SOUND_EFFECTS_WALL, orders=(_AS_READ,))
    assert wall.order_after(_AS_READ) is _AS_READ


def test_the_log_names_a_wall_as_a_sentence_begins() -> None:
    assert SOUND_EFFECTS_WALL.log_name == "Sound effects"


def test_a_wall_of_anything_but_tags_has_no_lists_of_stories() -> None:
    assert [SOUND_EFFECTS_WALL.tag_of(tile) for tile in _TILES] == [None, None, None]

"""Tests for the wall of signs and headlines: its tiles, their orders, and what is said."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.sign_wall import (
    BY_KIND,
    BY_YEAR,
    SIGN_KINDS,
    SIGNS_WALL,
    SignTile,
    read_sign_wall,
    sign_caption,
)
from barks_reader.core.wall import WallCaption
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


def test_a_sign_is_told_by_its_words_its_kind_and_its_story() -> None:
    assert sign_caption(_OMELET) == WallCaption(
        name="OMELET POP. 30", count="Places and signposts", story="(Omelet), 1952"
    )


def test_a_long_letter_is_cut_short_at_a_word() -> None:
    letter = "Dere Grandma Please take our things and sell them. Maybe it will help some"
    said = sign_caption(replace(_OMELET, name=letter)).name
    assert said == "Dere Grandma Please take our things and sell them. Maybe it…"


def test_an_ornament_the_font_has_not_got_is_not_said() -> None:
    assert sign_caption(replace(_OMELET, name="☆ CHARLIE ☆ EATS")).name == "CHARLIE EATS"


def test_the_wall_opens_by_year_and_its_button_puts_it_by_kind() -> None:
    assert SIGNS_WALL.orders == (BY_YEAR, BY_KIND)
    letter = replace(_OMELET, name="letter", kind="Letters and notes")
    early = replace(_OMELET, name="early", kind="For sale")
    late = replace(_OMELET, name="late", kind="For sale")
    assert BY_YEAR.arrange((letter, early, late)) == (letter, early, late)
    assert BY_KIND.arrange((letter, early, late)) == (early, late, letter)


def test_a_sign_has_no_list_of_stories() -> None:
    assert SIGNS_WALL.tag_of(_OMELET) is None

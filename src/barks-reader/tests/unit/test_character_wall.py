"""Tests for the wall of characters: the reading of its tiles, and what is said of each."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.character_wall import (
    A_TO_Z,
    CHARACTERS_WALL,
    MOST_STORIES,
    CharacterTile,
    character_caption,
    read_characters,
)
from barks_reader.core.wall import WallCaption
from barks_reader.core.wall_file import WALL_TABLE, WallFileError, table_to_json

if TYPE_CHECKING:
    from pathlib import Path


def test_the_wall_is_read_from_its_file(tmp_path: Path) -> None:
    tiles = (
        CharacterTile(
            name="Professor Mollicule",
            stories=1,
            title=Titles.LOST_IN_THE_ANDES,
            page="7",
            volume=7,
            fanta_page="042",
            panel=3,
            image="tiles/professor-mollicule.jpg",
            aspect=1.1,
        ),
        CharacterTile("Donald", 0, Titles.IF_THE_HAT_FITS, None, 7, "112", 1, "tiles/d.jpg", 1.0),
    )
    file = tmp_path / "Characters.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))

    assert read_characters(file) == tiles


def test_a_wall_with_a_tag_there_is_not_is_refused(tmp_path: Path) -> None:
    """One made for another version of the app: Donald has no tag, and is not counted."""
    donald = CharacterTile("Donald", 0, Titles.IF_THE_HAT_FITS, None, 7, "112", 1, "d.jpg", 1.0)
    file = tmp_path / "Characters.zip"
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(
            WALL_TABLE, table_to_json([donald, _MAGICA, replace(_MAGICA, name="Magica the Late")])
        )

    with pytest.raises(WallFileError, match=r"no tag: Magica the Late\.$"):
        read_characters(file)


_MAGICA = CharacterTile(
    "Magica De Spell",
    10,
    Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE,
    "19",
    30,
    "190",
    7,
    "tiles/magica-de-spell.jpg",
    1.08,
)


def test_a_character_of_several_stories_is_told_by_how_many_and_the_one_shown() -> None:
    assert character_caption(_MAGICA) == WallCaption(
        name="Magica De Spell",
        count="in 10 stories",
        story="The Many Faces of Magica De Spell, 1963",
    )


def test_of_a_character_in_one_story_only_the_story_is_said() -> None:
    assert character_caption(replace(_MAGICA, stories=1)).count == ""


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("Donald Duck", "in nearly every story"),
        ("Huey, Dewey and Louie", "in nearly every story"),
        ("Uncle Scrooge", "in all his own stories, and many of Donald's"),
    ],
)
def test_the_ducks_with_no_tag_are_not_counted(name: str, said: str) -> None:
    caption = character_caption(replace(_MAGICA, name=name, stories=0))
    assert (caption.name, caption.count) == (name, said)


def test_a_role_played_in_the_story_is_said() -> None:
    pete = replace(_MAGICA, name="Black Pete", title=Titles.SHERIFF_OF_BULLET_VALLEY)
    assert character_caption(pete).name == "Black Pete, as Blacksnake McQuirt"
    assert character_caption(replace(pete, title=Titles.TRICK_OR_TREAT)).name == "Black Pete"


def test_a_name_told_apart_by_its_story_does_not_say_the_story_twice() -> None:
    butch = replace(_MAGICA, name="Butch (Pool Sharks)", stories=1, title=Titles.POOL_SHARKS)
    assert character_caption(butch).name == "Butch"
    elsewhere = replace(butch, title=Titles.TRICK_OR_TREAT)
    assert character_caption(elsewhere).name == "Butch (Pool Sharks)"


def test_the_wall_opens_in_the_order_of_its_file_and_has_the_alphabets_too() -> None:
    assert CHARACTERS_WALL.orders == (MOST_STORIES, A_TO_Z)
    assert MOST_STORIES.key is None


def test_the_alphabet_files_a_character_where_the_main_index_does() -> None:
    names = [
        "Pablo Mañana",
        "The Mad Scientist",
        "Mr. Growl",
        "Goldie O'Gilt",
        "Mickey Mouse",
        "Mrs. Growl",
        "Bombie the Zombie",
        "Professor Batty",
    ]
    tiles = [replace(_MAGICA, name=name) for name in names]

    assert [tile.name for tile in A_TO_Z.arrange(tiles)] == [
        "Professor Batty",
        "Bombie the Zombie",
        "Mr. Growl",
        "Mrs. Growl",
        "The Mad Scientist",
        "Pablo Mañana",
        "Mickey Mouse",
        "Goldie O'Gilt",
    ]


def test_the_ducks_with_no_tag_are_filed_by_the_names_the_wall_gives_them() -> None:
    untagged = [
        replace(_MAGICA, name=name, stories=0)
        for name in ("Uncle Scrooge", "Huey, Dewey and Louie", "Donald Duck")
    ]

    assert [tile.name for tile in A_TO_Z.arrange([_MAGICA, *untagged])] == [
        "Donald Duck",
        "Huey, Dewey and Louie",
        "Magica De Spell",
        "Uncle Scrooge",
    ]


@pytest.mark.parametrize(
    ("name", "stories", "tag"),
    [
        ("Magica De Spell", 10, Tags.MAGICA_DE_SPELL),
        ("Magica De Spell", 1, None),
        ("Donald Duck", 0, None),
    ],
)
def test_a_character_in_more_than_one_story_has_a_list_of_them(
    name: str, stories: int, tag: Tags | None
) -> None:
    assert CHARACTERS_WALL.tag_of(replace(_MAGICA, name=name, stories=stories)) is tag

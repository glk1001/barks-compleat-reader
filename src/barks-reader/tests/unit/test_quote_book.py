"""Tests for what the quote books share: the name a speaker is shown by."""

from __future__ import annotations

import pytest
from barks_fantagraphics.barks_tags import BARKS_ROLE_NAMES
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.quote_book import speaker_in_story


@pytest.mark.parametrize(
    ("speaker", "title", "shown"),
    [
        ("Black Pete", Titles.FROZEN_GOLD, "Foxy Pete"),
        ("Black Pete", Titles.RIVAL_BOATMEN, "J.P. Diamondtubs"),
        ("Black Pete", Titles.SHERIFF_OF_BULLET_VALLEY, "Blacksnake McQuirt"),
        ("Harpie Ila", Titles.GOLDEN_FLEECING_THE, "Eiprah Ali"),
        ("Blackheart Beagle", Titles.MONEY_WELL_THE, "Grandpa Beagle"),
    ],
)
def test_a_character_with_a_role_in_the_story_is_shown_as_it(
    speaker: str, title: Titles, shown: str
) -> None:
    assert speaker_in_story(speaker, title) == shown


def test_a_character_is_itself_where_it_has_no_role() -> None:
    assert speaker_in_story("Black Pete", Titles.SWIMMING_SWINDLERS) == "Black Pete"


def test_every_role_is_shown() -> None:
    for (tag, title), role in BARKS_ROLE_NAMES.items():
        assert speaker_in_story(tag.value, title) == role


def test_a_name_with_its_own_story_after_it_is_cut_to_the_name() -> None:
    butch = "Butch (Swimming Swindlers)"
    assert speaker_in_story(butch, Titles.SWIMMING_SWINDLERS) == "Butch"
    assert speaker_in_story(butch, Titles.POOL_SHARKS) == butch


def test_a_stranger_is_shown_by_what_he_is() -> None:
    assert speaker_in_story("other:the mynah bird", Titles.FROZEN_GOLD) == "The Mynah Bird"

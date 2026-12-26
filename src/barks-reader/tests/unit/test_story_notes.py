"""What a story's row says of the characters it is listed under: a role, or heard only."""

from __future__ import annotations

from unittest.mock import patch

from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core import story_notes
from barks_reader.core.story_notes import HEARD_ONLY, story_note


def test_daisy_on_the_telephone_is_heard_only() -> None:
    assert story_note((Tags.DAISY,), Titles.SINGAPORE_JOE) == HEARD_ONLY == "heard only"


def test_black_pete_plays_foxy_pete_in_frozen_gold() -> None:
    assert story_note((Tags.BLACK_PETE,), Titles.FROZEN_GOLD) == "as Foxy Pete"


def test_a_story_the_character_is_drawn_in_as_itself_says_nothing() -> None:
    assert story_note((Tags.DAISY,), Titles.DONALDS_PARTY) == ""


def test_a_role_heard_only_says_both() -> None:
    with patch.object(story_notes, "BARKS_HEARD_ONLY", {(Tags.BLACK_PETE, Titles.FROZEN_GOLD)}):
        assert story_note((Tags.BLACK_PETE,), Titles.FROZEN_GOLD) == "as Foxy Pete, heard only"


def test_with_several_tags_the_note_names_each_with_one() -> None:
    tags = (Tags.DAISY, Tags.SINGAPORE_JOE)
    assert story_note(tags, Titles.SINGAPORE_JOE) == "Daisy Duck heard only"
    tags = (Tags.BLACK_PETE, Tags.DAISY)
    assert story_note(tags, Titles.FROZEN_GOLD) == "Black Pete as Foxy Pete"


def test_no_tags_no_note() -> None:
    assert story_note((), Titles.SINGAPORE_JOE) == ""

"""What a story's row says of a character heard in it but not drawn."""

from __future__ import annotations

from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.heard_only import HEARD_ONLY, heard_only_note


def test_daisy_on_the_telephone_is_heard_only() -> None:
    assert heard_only_note((Tags.DAISY,), Titles.SINGAPORE_JOE) == HEARD_ONLY == "heard only"


def test_a_story_the_character_is_drawn_in_says_nothing() -> None:
    assert heard_only_note((Tags.DAISY,), Titles.DONALDS_PARTY) == ""


def test_with_several_tags_the_note_names_the_one_heard_only() -> None:
    tags = (Tags.DAISY, Tags.SINGAPORE_JOE)
    assert heard_only_note(tags, Titles.SINGAPORE_JOE) == "heard only: Daisy Duck"


def test_no_tags_no_note() -> None:
    assert heard_only_note((), Titles.SINGAPORE_JOE) == ""

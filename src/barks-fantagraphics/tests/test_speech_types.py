"""The vocabulary of a speech group's type, which ``../barks-ocr`` writes and the index stores."""

from __future__ import annotations

from barks_fantagraphics import speech_types
from barks_fantagraphics.speech_types import (
    BACKGROUND,
    DIALOGUE,
    GROUP_TYPE_OPTIONS,
    GROUP_TYPES,
    NARRATION,
    SOUND_EFFECT,
    SPOKEN_TYPES,
    THOUGHT,
    TITLE,
)


def test_the_types_are_the_ocr_pipelines_six_in_its_order() -> None:
    # barks_ocr.utils.vision_schema.GROUP_TYPE_OPTIONS, value for value: the prelim
    # OCR files hold these strings, and a seventh there is one this side cannot count.
    assert GROUP_TYPE_OPTIONS == (
        "background",
        "dialogue",
        "narration",
        "sound_effect",
        "thought",
        "title",
    )


def test_each_named_type_is_one_of_the_options() -> None:
    named = (BACKGROUND, DIALOGUE, NARRATION, SOUND_EFFECT, THOUGHT, TITLE)

    assert named == GROUP_TYPE_OPTIONS
    assert frozenset(named) == GROUP_TYPES
    assert len(GROUP_TYPES) == len(GROUP_TYPE_OPTIONS)


def test_the_spoken_types_are_dialogue_thought_and_narration() -> None:
    assert {DIALOGUE, THOUGHT, NARRATION} == SPOKEN_TYPES


def test_a_noise_a_sign_and_a_logo_are_not_spoken() -> None:
    assert {SOUND_EFFECT, BACKGROUND, TITLE} == GROUP_TYPES - SPOKEN_TYPES


def test_no_type_is_empty() -> None:
    # The index stores "" for a group with no type: it must be no type's name.
    assert "" not in GROUP_TYPES
    assert speech_types.GROUP_TYPES is GROUP_TYPES

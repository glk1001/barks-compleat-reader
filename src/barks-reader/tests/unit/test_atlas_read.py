"""Tests for which of the atlas's places the reader has read."""

from __future__ import annotations

from dataclasses import replace

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.atlas import Pin, build_pins
from barks_reader.core.atlas_read import (
    NOTHING_READ,
    ReadMarks,
    count_marks,
    pin_read_state,
    story_read_state,
)
from barks_reader.core.read_state import ReadState, ReadStates

PINS = build_pins()

# As the reading history names them.
LOST = "Lost in the Andes!"
PIZARRO = "The Prize of Pizarro"


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


# Peru has both stories; the Andes the second alone, and Plain Awful the first alone.
PERU, ANDES, PLAIN_AWFUL = _pin("Peru"), _pin("Andes"), _pin("Plain Awful")


def test_the_places_these_tests_lean_on_hold_the_stories_they_say() -> None:
    def titles(pin: Pin) -> list[Titles]:
        return [story.title for story in pin.stories]

    assert titles(PERU) == [Titles.LOST_IN_THE_ANDES, Titles.PRIZE_OF_PIZARRO_THE]
    assert titles(ANDES) == [Titles.PRIZE_OF_PIZARRO_THE]
    assert titles(PLAIN_AWFUL) == [Titles.LOST_IN_THE_ANDES]


class TestAStory:
    def test_it_is_unread_with_no_reading_history(self) -> None:
        assert story_read_state(Titles.LOST_IN_THE_ANDES, NOTHING_READ) is ReadState.UNREAD

    def test_it_is_looked_up_by_the_name_the_history_keeps_it_under(self) -> None:
        read = ReadStates(finished=frozenset({LOST}))
        assert story_read_state(Titles.LOST_IN_THE_ANDES, read) is ReadState.FINISHED
        assert story_read_state(Titles.PRIZE_OF_PIZARRO_THE, read) is ReadState.UNREAD

    def test_one_left_mid_way_is_part_read(self) -> None:
        read = ReadStates(left_mid_way=(LOST,))
        assert story_read_state(Titles.LOST_IN_THE_ANDES, read) is ReadState.PART_READ

    def test_one_finished_and_being_read_again_is_part_read_as_in_the_tree(self) -> None:
        read = ReadStates(finished=frozenset({LOST}), left_mid_way=(LOST,))
        assert story_read_state(Titles.LOST_IN_THE_ANDES, read) is ReadState.PART_READ


class TestAPlace:
    def test_with_no_reading_history_every_place_is_unread(self) -> None:
        assert {pin_read_state(pin, NOTHING_READ) for pin in PINS} == {ReadState.UNREAD}

    def test_it_is_all_read_when_its_one_story_is_finished(self) -> None:
        read = ReadStates(finished=frozenset({PIZARRO}))
        assert pin_read_state(ANDES, read) is ReadState.FINISHED

    def test_it_is_part_read_when_one_of_its_two_stories_is_finished(self) -> None:
        read = ReadStates(finished=frozenset({PIZARRO}))
        assert pin_read_state(PERU, read) is ReadState.PART_READ

    def test_it_is_all_read_when_both_are(self) -> None:
        read = ReadStates(finished=frozenset({PIZARRO, LOST}))
        assert pin_read_state(PERU, read) is ReadState.FINISHED

    def test_it_is_part_read_when_its_one_story_is_left_mid_way(self) -> None:
        read = ReadStates(left_mid_way=(LOST,))
        assert pin_read_state(PLAIN_AWFUL, read) is ReadState.PART_READ

    def test_it_is_part_read_while_a_finished_story_is_being_read_again(self) -> None:
        read = ReadStates(finished=frozenset({PIZARRO, LOST}), left_mid_way=(LOST,))
        assert pin_read_state(PERU, read) is ReadState.PART_READ
        assert pin_read_state(PLAIN_AWFUL, read) is ReadState.PART_READ
        assert pin_read_state(ANDES, read) is ReadState.FINISHED

    def test_what_is_read_of_other_places_leaves_it_unread(self) -> None:
        read = ReadStates(finished=frozenset({PIZARRO}), left_mid_way=("Vacation Time",))
        assert pin_read_state(PLAIN_AWFUL, read) is ReadState.UNREAD

    def test_a_place_with_no_stories_is_unread(self) -> None:
        empty = replace(ANDES, stories=())
        read = ReadStates(finished=frozenset({PIZARRO}))
        assert pin_read_state(empty, read) is ReadState.UNREAD


class TestCounting:
    def test_each_kind_is_counted(self) -> None:
        states = [
            ReadState.FINISHED,
            ReadState.UNREAD,
            ReadState.PART_READ,
            ReadState.FINISHED,
            ReadState.UNREAD,
            ReadState.UNREAD,
        ]
        assert count_marks(states) == ReadMarks(finished=2, part_read=1, unread=3)

    def test_nothing_counts_as_none_of_each(self) -> None:
        assert count_marks(iter(())) == ReadMarks(finished=0, part_read=0, unread=0)

    @pytest.mark.parametrize("state", ReadState)
    def test_a_kind_alone_is_counted_under_its_own_name(self, state: ReadState) -> None:
        marks = count_marks([state])
        assert (marks.finished, marks.part_read, marks.unread) == (
            int(state is ReadState.FINISHED),
            int(state is ReadState.PART_READ),
            int(state is ReadState.UNREAD),
        )

"""Tests for the wallpaper behind the atlas's place panel: which picture is picked."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.fanta_comics_info import get_fanta_info
from barks_reader.core import atlas_wallpaper, story_wallpaper
from barks_reader.core.atlas import REGIONS, Pin, build_pins, pins_in
from barks_reader.core.atlas_wallpaper import (
    pick_another_wallpaper,
    pick_wallpaper,
    wallpaper_titles,
)
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.view_pipeline import TOP_VIEW_IMAGE_TYPES

PINS = build_pins()
SOUTH_AMERICA = REGIONS[1]


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


class TestWhichStories:
    def test_a_pins_are_its_own_in_its_own_order(self) -> None:
        peru = _pin("Peru")
        assert wallpaper_titles(peru, PINS) == (
            Titles.LOST_IN_THE_ANDES,
            Titles.PRIZE_OF_PIZARRO_THE,
        )
        italy = _pin("Italy")
        assert wallpaper_titles(italy, PINS) == tuple(story.title for story in italy.stories)

    def test_a_regions_are_those_of_all_its_places(self) -> None:
        titles = wallpaper_titles(SOUTH_AMERICA, PINS)
        held = pins_in(SOUTH_AMERICA, PINS)
        assert set(titles) == {story.title for pin in held for story in pin.stories}
        assert Titles.VOLCANO_VALLEY in titles

    def test_a_story_set_in_two_of_a_regions_places_is_there_once(self) -> None:
        titles = wallpaper_titles(SOUTH_AMERICA, PINS)
        # Lost in the Andes! is in Peru and in Plain Awful.
        assert titles.count(Titles.LOST_IN_THE_ANDES) == 1
        assert len(titles) == len(set(titles))

    def test_a_regions_are_in_the_order_its_places_hold_them(self) -> None:
        """Not a set's order, which changes from one run of the app to the next."""
        held = pins_in(SOUTH_AMERICA, PINS)
        in_order = [story.title for pin in held for story in pin.stories]
        assert list(wallpaper_titles(SOUTH_AMERICA, PINS)) == list(dict.fromkeys(in_order))


class TestThePick:
    def test_the_apps_selector_picks_from_the_places_stories_as_for_the_trees_wallpaper(
        self,
    ) -> None:
        selector = MagicMock()
        selector.get_random_image.return_value = ImageInfo(from_title=Titles.LOST_IN_THE_ANDES)
        peru = _pin("Peru")

        assert pick_wallpaper(peru, PINS, selector) is selector.get_random_image.return_value

        selector.get_random_image.assert_called_once_with(
            [get_fanta_info(Titles.LOST_IN_THE_ANDES), get_fanta_info(Titles.PRIZE_OF_PIZARRO_THE)],
            file_types=TOP_VIEW_IMAGE_TYPES,
            use_only_edited_if_possible=True,
        )
        assert None not in selector.get_random_image.call_args.args[0]

    def test_for_a_region_it_picks_from_all_the_regions_stories(self) -> None:
        selector = MagicMock()
        pick_wallpaper(SOUTH_AMERICA, PINS, selector)
        (stories,) = selector.get_random_image.call_args.args
        assert [story.comic_book_info.title for story in stories] == [
            title
            for title in wallpaper_titles(SOUTH_AMERICA, PINS)
            if get_fanta_info(title) is not None
        ]
        assert Titles.VOLCANO_VALLEY in [story.comic_book_info.title for story in stories]

    def test_a_story_in_none_of_the_volumes_is_left_out(self) -> None:
        selector = MagicMock()
        lost = get_fanta_info(Titles.LOST_IN_THE_ANDES)

        def only_lost(title: Titles) -> object:
            return lost if title is Titles.LOST_IN_THE_ANDES else None

        with patch.object(story_wallpaper, "get_fanta_info", side_effect=only_lost):
            pick_wallpaper(_pin("Peru"), PINS, selector)
        assert selector.get_random_image.call_args.args == ([lost],)


class TestAnotherPick:
    FIRST = ImageInfo(Path("panels/a.png"), Titles.LOST_IN_THE_ANDES)
    SECOND = ImageInfo(Path("panels/b.png"), Titles.PRIZE_OF_PIZARRO_THE)

    def test_a_pick_that_is_not_the_first_again_is_taken_at_once(self) -> None:
        selector = MagicMock()
        selector.get_random_image.return_value = self.SECOND
        assert pick_another_wallpaper(_pin("Peru"), PINS, selector, self.FIRST) is self.SECOND
        selector.get_random_image.assert_called_once()

    def test_it_is_picked_as_the_first_was(self) -> None:
        selector = MagicMock()
        selector.get_random_image.return_value = self.SECOND
        pick_another_wallpaper(_pin("Peru"), PINS, selector, self.FIRST)
        selector.get_random_image.assert_called_once_with(
            [get_fanta_info(Titles.LOST_IN_THE_ANDES), get_fanta_info(Titles.PRIZE_OF_PIZARRO_THE)],
            file_types=TOP_VIEW_IMAGE_TYPES,
            use_only_edited_if_possible=True,
        )

    def test_the_first_picked_again_is_passed_over_for_another_pick(self) -> None:
        selector = MagicMock()
        selector.get_random_image.side_effect = [self.FIRST, self.FIRST, self.SECOND]
        assert pick_another_wallpaper(_pin("Peru"), PINS, selector, self.FIRST) is self.SECOND
        assert selector.get_random_image.call_count == 1 + 1 + 1

    def test_a_place_with_the_one_picture_gets_it_again_after_a_few_picks(self) -> None:
        selector = MagicMock()
        selector.get_random_image.return_value = self.FIRST
        assert pick_another_wallpaper(_pin("Peru"), PINS, selector, self.FIRST) is self.FIRST
        assert selector.get_random_image.call_count == atlas_wallpaper.TRIES_FOR_ANOTHER

    def test_a_regions_too_is_picked_from_its_places_each_time(self) -> None:
        selector = MagicMock()
        selector.get_random_image.side_effect = [self.FIRST, self.SECOND]
        assert pick_another_wallpaper(SOUTH_AMERICA, PINS, selector, self.FIRST) is self.SECOND
        first, again = selector.get_random_image.call_args_list
        assert first == again

"""Tests for what the atlas's page shows under its map."""

from __future__ import annotations

from barks_fantagraphics.barks_tags import BARKS_TAGGED_PAGES
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_reader.core.atlas import REGIONS, Pin, build_pins, pins_in
from barks_reader.core.atlas_place import PlaceShown, place_shown
from barks_reader.core.reader_formatter import get_display_title_str

PINS = build_pins()


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


class TestAPin:
    def test_it_is_named_by_its_label_and_lists_its_stories_in_the_pins_order(self) -> None:
        italy = _pin("Italy")
        shown = place_shown(italy, PINS)
        assert shown.name == "Italy"
        assert shown.counts == f"{len(italy.stories)} stories"
        assert [line.title for line in shown.stories] == [story.title for story in italy.stories]
        assert shown.places == ()

    def test_one_story_is_counted_as_one(self) -> None:
        assert place_shown(_pin("Atlantis"), PINS).counts == "1 story"

    def test_a_story_is_shown_by_the_apps_title_for_it_and_its_year(self) -> None:
        (line,) = place_shown(_pin("Tralla La"), PINS).stories
        assert line.title is Titles.TRALLA_LA
        # A title Barks did not give is in parentheses.
        assert line.text == get_display_title_str(Titles.TRALLA_LA) == "(Tralla La)"
        assert line.year == BARKS_TITLE_INFO[Titles.TRALLA_LA].submitted_year

    def test_the_years_run_earliest_first(self) -> None:
        years = [line.year for line in place_shown(_pin("Duckburg"), PINS).stories]
        assert years == sorted(years)
        assert len(years) == len(_pin("Duckburg").stories) > 1

    def test_the_name_a_story_gives_the_place_is_its_caption(self) -> None:
        captioned = [
            (pin, story)
            for pin in PINS
            for story in pin.stories
            if story.caption and story.caption != pin.label
        ]
        assert captioned
        pin, story = captioned[0]
        line = next(line for line in place_shown(pin, PINS).stories if line.title == story.title)
        assert line.caption == story.caption

    def test_a_pin_named_by_the_caption_of_its_story_does_not_say_it_twice(self) -> None:
        own_spot = next(
            pin for pin in PINS if any(story.caption == pin.label for story in pin.stories)
        )
        assert all(line.caption is None for line in place_shown(own_spot, PINS).stories)

    def test_a_story_with_no_caption_has_none(self) -> None:
        assert all(line.caption is None for line in place_shown(_pin("Italy"), PINS).stories)

    def test_the_pages_marked_for_the_place_come_with_the_story(self) -> None:
        timbuktu = _pin("Timbuktu")
        lines = {line.title: line for line in place_shown(timbuktu, PINS).stories}
        marked = BARKS_TAGGED_PAGES[timbuktu.tag, Titles.CANDY_KID_THE]
        assert lines[Titles.CANDY_KID_THE].pages == tuple(marked) == ("10",)

    def test_a_story_with_no_page_marked_has_none(self) -> None:
        (line,) = place_shown(_pin("Tralla La"), PINS).stories
        assert line.pages == ()


class TestARegion:
    def test_it_is_named_and_counts_its_places_and_its_stories(self) -> None:
        europe = REGIONS[2]
        held = pins_in(europe, PINS)
        stories = {story.title for pin in held for story in pin.stories}
        shown = place_shown(europe, PINS)
        assert shown.name == "Europe"
        assert shown.counts == f"{len(held)} places, {len(stories)} stories"
        assert shown.stories == ()

    def test_a_story_set_in_two_of_its_places_is_counted_once(self) -> None:
        africa = REGIONS[3]
        held = pins_in(africa, PINS)
        rows = sum(len(pin.stories) for pin in held)
        stories = len({story.title for pin in held for story in pin.stories})
        assert stories < rows
        assert f"{stories} stories" in place_shown(africa, PINS).counts

    def test_its_places_are_named_in_the_order_of_the_alphabet_whatever_their_case(
        self,
    ) -> None:
        south_seas = REGIONS[5]
        places = place_shown(south_seas, PINS).places
        assert set(places) == {pin.label for pin in pins_in(south_seas, PINS)}
        assert list(places) == sorted(places, key=str.casefold)
        # A caption that starts small sorts among the names that start large.
        assert places[0] == "a floating island"
        assert "Australia" in places

    def test_one_place_and_one_story_are_counted_as_one(self) -> None:
        atlantis = _pin("Atlantis")
        only = place_shown(REGIONS[0], (Pin(atlantis.tag, "Here", 40.0, -100.0, atlantis.stories),))
        assert only == PlaceShown("North America", "1 place, 1 story", (), ("Here",))

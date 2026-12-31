import subprocess
import sys

# ruff: noqa: SIM117
from copy import deepcopy
from dataclasses import replace
from enum import Enum  # For creating mock enums in tests
from typing import cast
from unittest.mock import patch

import pytest

# Import the module to be tested and its components
from barks_fantagraphics import barks_tags
from barks_fantagraphics.barks_tags import (
    BARKS_TAG_ALIASES,
    BARKS_TAG_CATEGORIES,
    BARKS_TAG_CATEGORIES_DICT,
    BARKS_TAG_CATEGORIES_TITLES,
    BARKS_TAG_GROUPS,
    BARKS_TAG_GROUPS_ALIASES,
    TagCategories,
    TagGroups,
    Tags,
    Titles,
    get_all_tags_in_tag_category,
    get_place_ancestors,
    get_sorted_tagged_titles,
    get_story_places,
)
from barks_fantagraphics.comic_issues import Issues


def test_initial_validation_passes() -> None:
    """Test that validate_tag_data passes with the default data."""
    barks_tags.validate_tag_data()  # no raise


# --- Tests for validate_tag_data failures ---


def test_validate_invalid_tag_key_in_barks_tagged_titles() -> None:
    invalid_data_content = {"NOT_A_TAG_OBJECT": [Titles.FIREBUG_THE]}
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match="Invalid tag key in BARKS_TAGGED_TITLES"):
            barks_tags.validate_tag_data()


def test_validate_invalid_title_in_barks_tagged_titles() -> None:
    # Deepcopy to avoid modifying the original during test setup
    invalid_data_content = deepcopy(barks_tags.BARKS_TAGGED_TITLES)
    # Ensure the tag exists before trying to append to its list
    if not invalid_data_content or Tags.FIRE not in invalid_data_content:
        # If BARKS_TAGGED_TITLES was empty for some reason
        invalid_data_content[Tags.FIRE] = []

    # Test that bad enum is caught.
    invalid_data_content[Tags.FIRE].append("NOT_A_TITLE_ENUM_MEMBER")  # ty: ignore[invalid-argument-type]

    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match=r"Invalid title .* in BARKS_TAGGED_TITLES"):
            barks_tags.validate_tag_data()


def test_validate_invalid_tag_key_in_barks_tagged_pages() -> None:
    invalid_data_content = {("NOT_A_TAG_ENUM", Titles.FIREBUG_THE): ["1"]}
    with patch.dict(barks_tags.BARKS_TAGGED_PAGES, invalid_data_content, clear=True):
        # This test assumes BARKS_TAGGED_TITLES is valid, otherwise an earlier check might fail.
        with pytest.raises(AssertionError, match="Invalid tag key in BARKS_TAGGED_PAGES"):
            barks_tags.validate_tag_data()


def test_validate_invalid_title_key_in_barks_tagged_pages() -> None:
    invalid_data_content = {(Tags.NEIGHBOR_JONES, "NOT_A_TITLE_ENUM"): ["1"]}
    with patch.dict(barks_tags.BARKS_TAGGED_PAGES, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match="Invalid title key in BARKS_TAGGED_PAGES"):
            barks_tags.validate_tag_data()


def test_validate_tag_in_tagged_pages_not_in_tagged_titles() -> None:
    # Use a valid Tag enum that we'll ensure is not in BARKS_TAGGED_TITLES
    test_tag = Tags.SYRIA  # Assuming SYRIA might not always have page-specific tags

    temp_tagged_titles = deepcopy(barks_tags.BARKS_TAGGED_TITLES)
    if test_tag in temp_tagged_titles:
        del temp_tagged_titles[test_tag]  # Remove it for this test

    temp_tagged_pages = deepcopy(barks_tags.BARKS_TAGGED_PAGES)
    temp_tagged_pages[(test_tag, Titles.FIREBUG_THE)] = ["1"]

    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, temp_tagged_titles, clear=True):
        with patch.dict(barks_tags.BARKS_TAGGED_PAGES, temp_tagged_pages, clear=True):
            with pytest.raises(
                AssertionError,
                match=f"Tag '{test_tag.value}' in BARKS_TAGGED_PAGES is not in BARKS_TAGGED_TITLES",
            ):
                barks_tags.validate_tag_data()


def test_validate_title_in_tagged_pages_not_in_tagged_titles_for_that_tag() -> None:
    test_tag = Tags.FIRE
    # A title that is valid but not associated with Tags.FIRE in BARKS_TAGGED_TITLES
    unassociated_title = Titles.LOST_IN_THE_ANDES

    temp_tagged_titles = deepcopy(barks_tags.BARKS_TAGGED_TITLES)
    if test_tag in temp_tagged_titles:
        if unassociated_title in temp_tagged_titles[test_tag]:
            temp_tagged_titles[test_tag].remove(unassociated_title)
    else:  # If Tags.FIRE isn't in the dict, add it as an empty list
        temp_tagged_titles[test_tag] = []

    temp_tagged_pages = deepcopy(barks_tags.BARKS_TAGGED_PAGES)
    temp_tagged_pages[(test_tag, unassociated_title)] = ["1"]

    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, temp_tagged_titles, clear=True):
        with patch.dict(barks_tags.BARKS_TAGGED_PAGES, temp_tagged_pages, clear=True):
            with pytest.raises(
                AssertionError,
                match=f"Title '{unassociated_title.value}' for tag '{test_tag.value}'"
                f" in BARKS_TAGGED_PAGES is not listed",
            ):
                barks_tags.validate_tag_data()


def test_validate_invalid_page_type_in_barks_tagged_pages() -> None:
    # Ensure the key exists in BARKS_TAGGED_PAGES for the test to be meaningful
    key_to_test = (Tags.NEIGHBOR_JONES, Titles.GOOD_DEEDS)
    if key_to_test not in barks_tags.BARKS_TAGGED_PAGES:
        # If this specific key isn't there, we can't test modifying its value this way.
        # This might indicate a data change in the main module.
        # For now, we'll add it if it's missing, assuming it's a valid combination.
        # A more robust test might pick an existing key.
        pass  # Let's assume it exists as per current data.

    invalid_data_content = deepcopy(barks_tags.BARKS_TAGGED_PAGES)
    # Test invalid int page is caught.
    # Page as int, not str
    invalid_data_content[key_to_test] = [123]  # ty: ignore[invalid-assignment]

    with patch.dict(barks_tags.BARKS_TAGGED_PAGES, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match=r"Page .* must be a string"):
            barks_tags.validate_tag_data()


def test_validate_invalid_category_key_in_barks_tag_categories() -> None:
    invalid_data_content = deepcopy(barks_tags.BARKS_TAG_CATEGORIES)
    invalid_data_content["NOT_A_CATEGORY_ENUM"] = [Tags.FIRE]  # ty: ignore[invalid-assignment]
    with patch.dict(barks_tags.BARKS_TAG_CATEGORIES, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match="Invalid category key"):
            barks_tags.validate_tag_data()


def test_validate_invalid_item_in_barks_tag_categories() -> None:
    invalid_data_content = deepcopy(barks_tags.BARKS_TAG_CATEGORIES)
    # Ensure TagCategories.THINGS exists
    if TagCategories.THINGS not in invalid_data_content:
        invalid_data_content[TagCategories.THINGS] = []
    invalid_data_content[TagCategories.THINGS].append("NOT_A_TAG_OR_GROUP_ENUM")  # ty: ignore[invalid-argument-type]

    with patch.dict(barks_tags.BARKS_TAG_CATEGORIES, invalid_data_content, clear=True):
        with pytest.raises(
            AssertionError,
            match=r"Invalid item .* in category .* Must be Tags or TagGroups",
        ):
            barks_tags.validate_tag_data()


def test_validate_invalid_group_key_in_barks_tag_groups() -> None:
    invalid_data_content = deepcopy(barks_tags.BARKS_TAG_GROUPS)
    invalid_data_content["NOT_A_GROUP_ENUM"] = [Tags.FIRE]  # ty: ignore[invalid-assignment]
    with patch.dict(barks_tags.BARKS_TAG_GROUPS, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match="Invalid group key"):
            barks_tags.validate_tag_data()


def test_validate_invalid_tag_in_barks_tag_groups() -> None:
    invalid_data_content = deepcopy(barks_tags.BARKS_TAG_GROUPS)
    # Ensure TagGroups.AFRICA exists
    if TagGroups.AFRICA not in invalid_data_content:
        invalid_data_content[TagGroups.AFRICA] = []
    invalid_data_content[TagGroups.AFRICA].append("NOT_A_TAG_ENUM")  # ty: ignore[invalid-argument-type]

    with patch.dict(barks_tags.BARKS_TAG_GROUPS, invalid_data_content, clear=True):
        with pytest.raises(AssertionError, match=r"Invalid tag .* in group .* Must be Tags"):
            barks_tags.validate_tag_data()


# --- Tests for getter functions ---
def test_get_tagged_titles() -> None:
    titles_fire = get_sorted_tagged_titles(Tags.FIRE)
    assert isinstance(titles_fire, list)
    assert Titles.FIREBUG_THE in titles_fire
    assert Titles.FIREMAN_DONALD in titles_fire
    assert titles_fire == sorted(set(titles_fire)), "Titles should be sorted and unique"

    titles_square_eggs = get_sorted_tagged_titles(Tags.SQUARE_EGGS)
    assert titles_square_eggs == [Titles.LOST_IN_THE_ANDES]

    # Test with a tag not in BARKS_TAGGED_TITLES
    class MockNonExistentTag(Enum):
        NON_EXISTENT = "Non Existent Tag"

    # Test invalid Tag enum is caught.
    assert get_sorted_tagged_titles(MockNonExistentTag.NON_EXISTENT) == []  # ty: ignore[invalid-argument-type]


def test_barks_tag_categories_titles_computation() -> None:
    # BARKS_TAG_CATEGORIES_TITLES is computed at module import.
    # We test its computed state.
    result = BARKS_TAG_CATEGORIES_TITLES

    assert TagCategories.THINGS in result
    things_titles = result[TagCategories.THINGS]
    assert isinstance(things_titles, list)
    assert Titles.FIREBUG_THE in things_titles  # From Tags.FIRE
    assert Titles.LOST_IN_THE_ANDES in things_titles  # From Tags.SQUARE_EGGS
    assert Titles.TRUANT_NEPHEWS_THE in things_titles  # From Tags.AIRPLANE
    assert things_titles == sorted(set(things_titles)), (
        "Category (THINGS) titles should be sorted and unique"
    )

    assert TagCategories.PLACES in result
    places_titles = result[TagCategories.PLACES]
    # Example: Algeria is in TagGroups.AFRICA, which is in TagCategories.PLACES
    assert Titles.ROCKET_RACE_AROUND_THE_WORLD in places_titles
    # Example: Andes is directly inside TagCategories.PLACES
    assert Titles.LOST_IN_THE_ANDES in places_titles
    assert places_titles == sorted(set(places_titles)), (
        "Category (PLACES) titles should be sorted and unique"
    )


def test_barks_character_tag_groups() -> None:
    character_groups = cast("list[TagGroups]", BARKS_TAG_CATEGORIES[TagCategories.CHARACTERS])
    for tag_group in character_groups:
        mutually_exclusive_groups = character_groups.copy()
        mutually_exclusive_groups.remove(tag_group)
        for tag in BARKS_TAG_GROUPS[tag_group]:
            for excl_group in mutually_exclusive_groups:
                assert tag not in BARKS_TAG_GROUPS[excl_group]


def test_a_whole_tag_offers_its_parts_pages() -> None:
    """Gyro on page 4 of a "Gyro not in GG" story is on a Gyro Gearloose story's page 4."""
    pages = barks_tags.BARKS_TAGGED_PAGES
    assert pages[(Tags.GYRO_GEARLOOSE, Titles.GLADSTONES_TERRIBLE_SECRET)] == ["4"]
    for whole, parts in barks_tags.BARKS_TAG_PARTS.items():
        for (tag, title), part_pages in list(pages.items()):
            if tag in parts:
                assert set(part_pages) <= set(pages[(whole, title)]), (whole, tag, title)


def test_a_whole_tag_offers_the_pages_of_every_part_a_story_is_in() -> None:
    """The Forbidium Money Bin has a splash of each kind, and Tags.SPLASH has all three."""
    pages = barks_tags.BARKS_TAGGED_PAGES
    story = Titles.FORBIDIUM_MONEY_BIN_THE
    assert pages[(Tags.SPLASH_TITLE, story)] == ["1"]
    assert pages[(Tags.SPLASH_CUT, story)] == ["6"]
    assert pages[(Tags.SPLASH_FULL, story)] == ["15"]
    assert pages[(Tags.SPLASH, story)] == ["1", "6", "15"]


def test_every_splash_is_a_story_of_one_of_the_kinds() -> None:
    kinds = barks_tags.BARKS_TAG_PARTS[Tags.SPLASH]
    titles = barks_tags.BARKS_TAGGED_TITLES
    assert titles[Tags.SPLASH] == sorted({title for kind in kinds for title in titles[kind]})
    assert barks_tags.BARKS_TAG_GROUPS[TagGroups.SPLASH_PAGES] == list(kinds)


def test_the_data_module_alone_has_every_splash() -> None:
    """The barks-wiki repo reads Tags.SPLASH from it, and never imports barks_tags."""
    code = (
        "import sys\n"
        "from barks_fantagraphics.barks_tags_data import BARKS_TAGGED_PAGES, BARKS_TAGGED_TITLES\n"
        "from barks_fantagraphics.barks_tags_enums import Tags\n"
        "assert 'barks_fantagraphics.barks_tags' not in sys.modules\n"
        "pages = {t: p for (tag, t), p in BARKS_TAGGED_PAGES.items() if tag is Tags.SPLASH}\n"
        "assert sorted(pages) == BARKS_TAGGED_TITLES[Tags.SPLASH]\n"
        "print(len(pages))\n"
    )
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert int(run.stdout) == len(barks_tags.BARKS_TAGGED_TITLES[Tags.SPLASH]) > 0


def test_splash_names_the_group_and_not_the_unlisted_tag() -> None:
    for name in ("splash", "splashes", "splash pages"):
        assert name not in BARKS_TAG_ALIASES
        assert BARKS_TAG_GROUPS_ALIASES[name] == TagGroups.SPLASH_PAGES


def test_a_splash_page_of_two_kinds_fails() -> None:
    story = Titles.FORBIDIUM_MONEY_BIN_THE
    with (
        patch.dict(barks_tags.BARKS_TAGGED_PAGES, {(Tags.SPLASH_CUT, story): ["6", "15"]}),
        pytest.raises(AssertionError, match="page 15 is SPLASH_FULL and SPLASH_CUT"),
    ):
        barks_tags.validate_tag_data()


def test_a_splash_story_with_no_page_fails() -> None:
    story = Titles.FORBIDIUM_MONEY_BIN_THE
    with (
        patch.dict(barks_tags.BARKS_TAGGED_PAGES, {(Tags.SPLASH_CUT, story): []}),
        pytest.raises(AssertionError, match="In SPLASH_CUT with no page"),
    ):
        barks_tags.validate_tag_data()


def test_a_whole_tag_keeps_the_pages_it_tags_itself() -> None:
    whole, part = Tags.GYRO_GEARLOOSE, Tags.GYRO_NOT_IN_GG
    title = Titles.GLADSTONES_TERRIBLE_SECRET
    own = {(whole, title): ["5"], (part, title): ["4"]}
    with patch.dict(barks_tags.BARKS_TAGGED_PAGES, own, clear=True):
        barks_tags._set_whole_tag_pages()  # noqa: SLF001
        assert barks_tags.BARKS_TAGGED_PAGES[(whole, title)] == ["5"]


def test_barks_tag_aliases() -> None:
    assert BARKS_TAG_ALIASES["fire"] == Tags.FIRE
    assert BARKS_TAG_ALIASES["arabia"] == Tags.ARABIAN_PENINSULA
    assert BARKS_TAG_ALIASES["morganbilt"] == Tags.J_MORGANBILT_GILTWHISKERS
    assert "non_existent_alias" not in BARKS_TAG_ALIASES


def test_the_harpies_play_roles_by_their_names_backwards() -> None:
    """The Golden Fleecing's Harpies go disguised as Eiprah Senga and her "brothers"."""
    fleecing = Titles.GOLDEN_FLEECING_THE
    assert barks_tags.BARKS_ROLE_NAMES[Tags.HARPIE_AGNES, fleecing] == "Eiprah Senga"
    assert barks_tags.BARKS_ROLE_ALIASES["eiprah ali"] == (Tags.HARPIE_ILA, fleecing)
    assert "eiprah ali" not in BARKS_TAG_ALIASES  # a role, not the tag's name everywhere
    assert "senga" not in BARKS_TAG_ALIASES  # never lettered alone


def test_a_role_in_a_story_its_tag_does_not_list_fails() -> None:
    roles = {(Tags.BLACK_PETE, Titles.LOST_IN_THE_ANDES): "Andean Pete"}
    with (
        patch.dict(barks_tags.BARKS_ROLE_NAMES, roles),
        pytest.raises(AssertionError, match="which the tag does not list"),
    ):
        barks_tags.validate_tag_data()


def test_a_role_of_no_character_fails() -> None:
    roles = {(Tags.ANDES, Titles.LOST_IN_THE_ANDES): "The Big Hills"}
    with (
        patch.dict(barks_tags.BARKS_ROLE_NAMES, roles),
        pytest.raises(AssertionError, match="which is no character"),
    ):
        barks_tags.validate_tag_data()


def test_a_role_named_as_a_tag_fails() -> None:
    roles = {(Tags.BLACK_PETE, Titles.FROZEN_GOLD): "Daisy Duck"}
    with (
        patch.dict(barks_tags.BARKS_ROLE_NAMES, roles),
        pytest.raises(AssertionError, match="is a tag's name already"),
    ):
        barks_tags.validate_tag_data()


def test_barks_tag_groups_aliases() -> None:
    assert BARKS_TAG_GROUPS_ALIASES["africa"] == TagGroups.AFRICA
    assert BARKS_TAG_GROUPS_ALIASES["europe"] == TagGroups.EUROPE
    assert "non_existent_group_alias" not in BARKS_TAG_GROUPS_ALIASES


def test_barks_tag_categories_dict() -> None:
    assert BARKS_TAG_CATEGORIES_DICT["Characters"] == TagCategories.CHARACTERS
    assert BARKS_TAG_CATEGORIES_DICT["Places"] == TagCategories.PLACES
    assert BARKS_TAG_CATEGORIES_DICT["Things"] == TagCategories.THINGS
    with pytest.raises(KeyError):
        _ = BARKS_TAG_CATEGORIES_DICT["NON_EXISTENT"]


class TestGetAllTagsInTagCategory:
    """The category flattener is public API, shared with the sibling repos."""

    def test_direct_tags_and_group_members_are_both_returned(self) -> None:
        places = get_all_tags_in_tag_category(TagCategories.PLACES)

        assert Tags.ANDES in places  # listed directly under PLACES
        assert Tags.ALGERIA in places  # reached through TagGroups.AFRICA
        assert all(isinstance(tag, Tags) for tag in places)

    def test_nested_groups_are_flattened_and_deduplicated(self) -> None:
        """A group inside a group contributes its tags, and a repeat adds nothing."""
        categories = {TagCategories.THINGS: [Tags.FIRE, TagGroups.CHEMISTRY]}
        groups = {
            TagGroups.CHEMISTRY: [Tags.FIRE, TagGroups.CHEMICAL_NAMES],
            TagGroups.CHEMICAL_NAMES: [Tags.SQUARE_EGGS],
        }

        with patch.dict(barks_tags.BARKS_TAG_CATEGORIES, categories, clear=True):
            with patch.dict(barks_tags.BARKS_TAG_GROUPS, groups, clear=True):
                assert get_all_tags_in_tag_category(TagCategories.THINGS) == {
                    Tags.FIRE,
                    Tags.SQUARE_EGGS,
                }

    def test_an_empty_category_returns_an_empty_set(self) -> None:
        with patch.dict(barks_tags.BARKS_TAG_CATEGORIES, {TagCategories.THINGS: []}, clear=True):
            assert get_all_tags_in_tag_category(TagCategories.THINGS) == set()


class TestTitleLookups:
    def test_a_tag_with_no_titles_has_none(self) -> None:
        with patch.dict(barks_tags.BARKS_TAGGED_TITLES, {}, clear=True):
            assert barks_tags.get_tag_titles(Tags.CLASSICS) == set()

    def test_the_personal_favourites_are_the_picks_given(self) -> None:
        picks = [Titles.LOST_IN_THE_ANDES, Titles.GOLDEN_HELMET_THE]
        with patch.dict(barks_tags.BARKS_TAGGED_TITLES):
            barks_tags.special_case_personal_favourites_tag_update(picks)
            assert barks_tags.get_tag_titles(Tags.PERSONAL_FAVOURITES) == set(picks)

    def test_the_personal_favourites_join_their_category_and_only_it(self) -> None:
        """The category title lists are import-time snapshots; the update refreshes them."""
        favourites_before = list(BARKS_TAG_CATEGORIES_TITLES[TagCategories.FAVOURITES])
        pick = next(t for t in Titles if t not in favourites_before)
        others_before = {
            c: list(titles)
            for c, titles in BARKS_TAG_CATEGORIES_TITLES.items()
            if c is not TagCategories.FAVOURITES
        }
        with (
            patch.dict(barks_tags.BARKS_TAGGED_TITLES),
            patch.dict(barks_tags.BARKS_TAG_CATEGORIES_TITLES),
            patch.dict(barks_tags.BARKS_TAG_GROUPS_TITLES),
        ):
            barks_tags.special_case_personal_favourites_tag_update([pick])
            favourites = BARKS_TAG_CATEGORIES_TITLES[TagCategories.FAVOURITES]
            assert pick in favourites
            assert favourites == sorted(favourites)
            assert set(favourites) == {*favourites_before, pick}
            assert {
                c: list(titles)
                for c, titles in BARKS_TAG_CATEGORIES_TITLES.items()
                if c is not TagCategories.FAVOURITES
            } == others_before
        assert BARKS_TAG_CATEGORIES_TITLES[TagCategories.FAVOURITES] == favourites_before


def test_the_personal_favourites_join_a_tag_group_that_holds_them() -> None:
    """No group holds the favourites today; one that did would be refreshed the same way."""
    group = TagGroups.FIRSTS
    pick = next(t for t in Titles if t not in barks_tags.BARKS_TAG_GROUPS_TITLES[group])
    with (
        patch.dict(barks_tags.BARKS_TAGGED_TITLES),
        patch.dict(barks_tags.BARKS_TAG_CATEGORIES_TITLES),
        patch.dict(barks_tags.BARKS_TAG_GROUPS_TITLES),
        patch.dict(
            barks_tags.BARKS_TAG_GROUPS,
            {group: [*barks_tags.BARKS_TAG_GROUPS[group], Tags.PERSONAL_FAVOURITES]},
        ),
    ):
        barks_tags.special_case_personal_favourites_tag_update([pick])
        titles = barks_tags.BARKS_TAG_GROUPS_TITLES[group]
        assert pick in titles
        assert titles == sorted(titles)
    assert pick not in barks_tags.BARKS_TAG_GROUPS_TITLES[group]


# --- The Gyro tags: every Gyro story, split by first issue ---

_GG_STORY = Titles.GAB_MUFFER_THE  # Four Color 1047, Gyro's own comic.
_NOT_GG_STORY = Titles.TALKING_DOG_THE  # Comics and Stories 152.


def _gyro_tags(gyro: set[Titles], in_gg: set[Titles], not_in_gg: set[Titles]) -> dict:
    return {
        Tags.GYRO_GEARLOOSE: sorted(gyro),
        Tags.GYRO_IN_GG: sorted(in_gg),
        Tags.GYRO_NOT_IN_GG: sorted(not_in_gg),
    }


def _validate_gyro_with(gyro: set[Titles], in_gg: set[Titles], not_in_gg: set[Titles]) -> None:
    """Validate the real Gyro lists after the given titles have been added or taken away."""
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, _gyro_tags(gyro, in_gg, not_in_gg)):
        barks_tags.validate_tag_data()


def _real_gyro_sets() -> tuple[set[Titles], set[Titles], set[Titles]]:
    return (
        set(barks_tags.BARKS_TAGGED_TITLES[Tags.GYRO_GEARLOOSE]),
        set(barks_tags.BARKS_TAGGED_TITLES[Tags.GYRO_IN_GG]),
        set(barks_tags.BARKS_TAGGED_TITLES[Tags.GYRO_NOT_IN_GG]),
    )


def test_gyro_story_in_both_parts_fails() -> None:
    gyro, in_gg, not_in_gg = _real_gyro_sets()
    with pytest.raises(AssertionError, match="In both GYRO_IN_GG and GYRO_NOT_IN_GG"):
        _validate_gyro_with(gyro, in_gg, not_in_gg | {_GG_STORY})


def test_gyro_story_in_neither_part_fails() -> None:
    gyro, in_gg, not_in_gg = _real_gyro_sets()
    with pytest.raises(AssertionError, match="in neither GYRO_IN_GG nor GYRO_NOT_IN_GG"):
        _validate_gyro_with(gyro, in_gg, not_in_gg - {_NOT_GG_STORY})


def test_gyro_part_not_in_gyro_gearloose_fails() -> None:
    gyro, in_gg, not_in_gg = _real_gyro_sets()
    with pytest.raises(AssertionError, match="Not in GYRO_GEARLOOSE"):
        _validate_gyro_with(gyro - {_NOT_GG_STORY}, in_gg, not_in_gg)


def test_gyro_in_gg_story_from_another_comic_fails() -> None:
    gyro, in_gg, not_in_gg = _real_gyro_sets()
    with pytest.raises(AssertionError, match="In GYRO_IN_GG but not from a Gyro Gearloose issue"):
        _validate_gyro_with(gyro, in_gg | {_NOT_GG_STORY}, not_in_gg - {_NOT_GG_STORY})


def test_gyro_not_in_gg_story_from_gyros_comic_fails() -> None:
    gyro, in_gg, not_in_gg = _real_gyro_sets()
    with pytest.raises(AssertionError, match="In GYRO_NOT_IN_GG but from a Gyro Gearloose issue"):
        _validate_gyro_with(gyro, in_gg - {_GG_STORY}, not_in_gg | {_GG_STORY})


def test_gyro_comic_story_missing_from_gyro_in_gg_fails() -> None:
    gyro, in_gg, not_in_gg = _real_gyro_sets()
    with pytest.raises(AssertionError, match="missing from GYRO_IN_GG"):
        _validate_gyro_with(gyro - {_GG_STORY}, in_gg - {_GG_STORY}, not_in_gg)


def test_gyro_series_missing_from_the_bibliography_fails() -> None:
    with patch.object(barks_tags, "BIBLIOGRAPHY", []):
        with pytest.raises(AssertionError, match="series in the bibliography"):
            barks_tags.validate_tag_data()


# --- Every tag's titles in chronological order ---


def test_tag_titles_out_of_chronological_order_fail() -> None:
    titles = [Titles.FIREMAN_DONALD, Titles.FIREBUG_THE]  # FIREBUG_THE comes first.
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, {Tags.FIRE: titles}):
        with pytest.raises(
            AssertionError, match="not in chronological order:\n  FIRE: move FIREBUG_THE to the top"
        ):
            barks_tags.validate_tag_data()


def test_personal_favourites_keep_their_own_order() -> None:
    titles = [Titles.FIREMAN_DONALD, Titles.FIREBUG_THE]
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, {Tags.PERSONAL_FAVOURITES: titles}):
        barks_tags.validate_tag_data()


# --- No title twice under one tag ---


def test_tag_listing_a_title_twice_fails() -> None:
    titles = [Titles.FIREBUG_THE, Titles.FIREBUG_THE, Titles.FIREMAN_DONALD]
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, {Tags.FIRE: titles}):
        with pytest.raises(AssertionError, match=r"more than once: \{'FIRE': \['FIREBUG_THE'\]\}"):
            barks_tags.validate_tag_data()


def test_personal_favourites_listing_a_title_twice_fails() -> None:
    titles = [Titles.FIREMAN_DONALD, Titles.FIREBUG_THE, Titles.FIREMAN_DONALD]
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, {Tags.PERSONAL_FAVOURITES: titles}):
        with pytest.raises(AssertionError, match="PERSONAL_FAVOURITES"):
            barks_tags.validate_tag_data()


# --- Where to move titles that are out of order ---

_A, _B, _C, _D, _E = sorted(
    [
        Titles.FIREBUG_THE,
        Titles.FIREMAN_DONALD,
        Titles.GOOD_DEEDS,
        Titles.LIFEGUARD_DAZE,
        Titles.RABBITS_FOOT_THE,
    ]
)


@pytest.mark.parametrize(
    ("titles", "moves"),
    [
        ([], []),
        ([_A, _B, _C], []),
        # A new title put on the end goes back to its place.
        ([_A, _C, _D, _B], [f"move {_B.name} after {_A.name}"]),
        ([_B, _C, _A], [f"move {_A.name} to the top"]),
        # One title too early moves, not the run it jumped ahead of.
        ([_D, _A, _B, _C, _E], [f"move {_D.name} after {_C.name}"]),
        # Fully reversed: all but one move.
        (
            [_C, _B, _A],
            [f"move {_A.name} to the top", f"move {_B.name} after {_A.name}"],
        ),
    ],
)
def test_title_moves_name_the_fewest_titles_and_where_they_go(
    titles: list[Titles], moves: list[str]
) -> None:
    assert barks_tags.get_title_moves(titles) == moves


def test_following_the_title_moves_sorts_the_list() -> None:
    titles = [_E, _B, _D, _A, _C]
    moves = barks_tags.get_title_moves(titles)
    for move in moves:
        _, name, *where = move.split()
        title = Titles[name]
        titles.remove(title)
        titles.insert(
            0 if where == ["to", "the", "top"] else titles.index(Titles[where[1]]) + 1, title
        )
    assert titles == sorted(titles)


# --- Little Helper is only in Gyro stories ---


def test_little_helper_story_without_gyro_fails() -> None:
    helper = sorted({*barks_tags.BARKS_TAGGED_TITLES[Tags.LITTLE_HELPER], Titles.FIREBUG_THE})
    with patch.dict(barks_tags.BARKS_TAGGED_TITLES, {Tags.LITTLE_HELPER: helper}):
        with pytest.raises(
            AssertionError, match=r"LITTLE_HELPER but not in GYRO_GEARLOOSE: \['FIREBUG_THE'\]"
        ):
            barks_tags.validate_tag_data()


class TestUncleScroogeTags:
    """SCROOGE_NOT_IN_US must hold no Uncle Scrooge issue, as US or as its Four Color number."""

    @staticmethod
    def _title() -> Titles:
        return barks_tags.BARKS_TAGGED_TITLES[Tags.SCROOGE_NOT_IN_US][0]

    def _validate_with(self, issue_name: Issues, issue_number: int) -> None:
        title = self._title()
        title_info = list(barks_tags.BARKS_TITLE_INFO)
        title_info[title] = replace(
            title_info[title], issue_name=issue_name, issue_number=issue_number
        )
        with patch.object(barks_tags, "BARKS_TITLE_INFO", title_info):
            barks_tags._validate_uncle_scrooge_tags()  # noqa: SLF001

    def test_an_uncle_scrooge_issue_is_refused(self) -> None:
        with pytest.raises(AssertionError, match=self._title().name):
            self._validate_with(Issues.US, 7)

    def test_a_four_color_number_of_uncle_scrooge_is_refused(self) -> None:
        with pytest.raises(AssertionError, match=self._title().name):
            self._validate_with(Issues.FC, 386)

    def test_the_same_number_in_another_series_is_not_uncle_scrooge(self) -> None:
        self._validate_with(Issues.CS, 386)  # no raise

    def test_another_four_color_number_is_not_uncle_scrooge(self) -> None:
        self._validate_with(Issues.FC, 387)  # no raise


def test_a_firsts_tag_holds_the_first_title_of_its_tag_in_titles_order() -> None:
    checked = 0
    for firsts_tag in BARKS_TAG_GROUPS[TagGroups.FIRSTS]:
        if firsts_tag not in barks_tags.BARKS_FIRSTS_MAP:
            continue
        titles = barks_tags.BARKS_TAGGED_TITLES[barks_tags.BARKS_FIRSTS_MAP[firsts_tag]]
        assert barks_tags.BARKS_TAGGED_TITLES[firsts_tag] == [min(titles)], firsts_tag
        checked += 1
    assert checked


# --- Places: the parent table, the stories of the places within, and captions ---


class TestPlaceAncestors:
    def test_they_run_from_the_nearest_place_to_the_continents_group(self) -> None:
        assert get_place_ancestors(Tags.EVERGLADES) == [
            Tags.FLORIDA,
            Tags.USA,
            TagGroups.NORTH_AMERICA,
        ]

    def test_a_place_straight_under_its_continent_has_only_the_group(self) -> None:
        assert get_place_ancestors(Tags.SAHARA) == [TagGroups.AFRICA]

    def test_a_place_within_itself_is_refused(self) -> None:
        loop = {Tags.EVERGLADES: Tags.FLORIDA, Tags.FLORIDA: Tags.EVERGLADES}
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, loop):
            with pytest.raises(AssertionError, match="is within itself"):
                get_place_ancestors(Tags.EVERGLADES)

    def test_a_place_within_a_loop_of_other_places_is_refused(self) -> None:
        loop = {Tags.FLORIDA: Tags.USA, Tags.USA: Tags.FLORIDA}
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, loop):
            with pytest.raises(AssertionError, match="is within a loop of places"):
                get_place_ancestors(Tags.EVERGLADES)


class TestPlacesWithin:
    def test_every_place_lists_a_story(self) -> None:
        empty = [
            tag.name for tag in barks_tags.BARKS_PLACE_PARENTS if not get_sorted_tagged_titles(tag)
        ]
        assert not empty

    def test_a_place_lists_the_stories_of_every_place_within_it(self) -> None:
        # Tagged with the Everglades alone: Florida and the USA are given it.
        assert Titles.MYSTERY_OF_THE_SWAMP in barks_tags.BARKS_TAGGED_TITLES[Tags.FLORIDA]
        assert Titles.MYSTERY_OF_THE_SWAMP in barks_tags.BARKS_TAGGED_TITLES[Tags.USA]
        for tag in barks_tags.BARKS_PLACE_PARENTS:
            within = set(barks_tags.BARKS_TAGGED_TITLES[tag])
            for place in get_place_ancestors(tag):
                if isinstance(place, Tags):
                    assert within <= set(barks_tags.BARKS_TAGGED_TITLES[place]), (tag, place)

    def test_a_place_with_no_story_of_its_own_lists_those_within_it(self) -> None:
        assert barks_tags.BARKS_TAGGED_TITLES[Tags.CAMBODIA] == [Titles.CITY_OF_GOLDEN_ROOFS]

    def test_the_stories_given_to_a_place_are_in_order_and_listed_once(self) -> None:
        parents: dict[Tags, Tags | TagGroups] = {
            Tags.EVERGLADES: Tags.FLORIDA,
            Tags.FLORIDA: TagGroups.NORTH_AMERICA,
        }
        titles = {
            Tags.EVERGLADES: [Titles.MYSTERY_OF_THE_SWAMP, Titles.THATS_NO_FABLE],
            Tags.FLORIDA: [Titles.THATS_NO_FABLE],
        }
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, parents, clear=True):
            with patch.dict(barks_tags.BARKS_TAGGED_TITLES, titles, clear=True):
                with patch.dict(barks_tags.BARKS_TAGGED_PAGES, {}, clear=True):
                    barks_tags._set_place_ancestor_titles()  # noqa: SLF001
                    assert barks_tags.BARKS_TAGGED_TITLES[Tags.FLORIDA] == [
                        Titles.MYSTERY_OF_THE_SWAMP,
                        Titles.THATS_NO_FABLE,
                    ]
                    assert barks_tags.BARKS_TAGGED_PAGES == {}

    def test_a_place_offers_the_pages_of_the_places_within_it_in_page_order(self) -> None:
        parents: dict[Tags, Tags | TagGroups] = {
            Tags.LABRADOR: Tags.CANADA,
            Tags.NEWFOUNDLAND: Tags.CANADA,
            Tags.CANADA: TagGroups.NORTH_AMERICA,
        }
        titles = {
            Tags.LABRADOR: [Titles.GOLDEN_HELMET_THE],
            Tags.NEWFOUNDLAND: [Titles.GOLDEN_HELMET_THE],
        }
        pages = {
            (Tags.LABRADOR, Titles.GOLDEN_HELMET_THE): ["10", "9"],
            (Tags.NEWFOUNDLAND, Titles.GOLDEN_HELMET_THE): ["2", "9", "cover"],
        }
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, parents, clear=True):
            with patch.dict(barks_tags.BARKS_TAGGED_TITLES, titles, clear=True):
                with patch.dict(barks_tags.BARKS_TAGGED_PAGES, pages, clear=True):
                    barks_tags._set_place_ancestor_titles()  # noqa: SLF001
                    assert barks_tags.BARKS_TAGGED_PAGES[
                        (Tags.CANADA, Titles.GOLDEN_HELMET_THE)
                    ] == ["cover", "2", "9", "10"]

    def test_a_place_keeps_the_pages_it_tags_itself(self) -> None:
        parents: dict[Tags, Tags | TagGroups] = {
            Tags.EVERGLADES: Tags.FLORIDA,
            Tags.FLORIDA: TagGroups.NORTH_AMERICA,
        }
        titles = {
            Tags.EVERGLADES: [Titles.MYSTERY_OF_THE_SWAMP],
            Tags.FLORIDA: [Titles.MYSTERY_OF_THE_SWAMP],
        }
        pages = {
            (Tags.EVERGLADES, Titles.MYSTERY_OF_THE_SWAMP): ["8"],
            (Tags.FLORIDA, Titles.MYSTERY_OF_THE_SWAMP): ["3"],
        }
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, parents, clear=True):
            with patch.dict(barks_tags.BARKS_TAGGED_TITLES, titles, clear=True):
                with patch.dict(barks_tags.BARKS_TAGGED_PAGES, pages, clear=True):
                    barks_tags._set_place_ancestor_titles()  # noqa: SLF001
                    assert barks_tags.BARKS_TAGGED_PAGES[
                        (Tags.FLORIDA, Titles.MYSTERY_OF_THE_SWAMP)
                    ] == ["3"]


class TestPlaceValidation:
    def test_a_place_tag_with_no_parent_fails(self) -> None:
        parents = dict(barks_tags.BARKS_PLACE_PARENTS)
        del parents[Tags.SAHARA]
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, parents, clear=True):
            with pytest.raises(AssertionError, match=r"BARKS_PLACE_PARENTS differ: \['SAHARA'\]"):
                barks_tags.validate_tag_data()

    def test_a_parent_for_a_tag_that_is_not_a_place_fails(self) -> None:
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, {Tags.FIRE: TagGroups.AFRICA}):
            with pytest.raises(AssertionError, match=r"BARKS_PLACE_PARENTS differ: \['FIRE'\]"):
                barks_tags.validate_tag_data()

    def test_a_place_within_a_continent_whose_group_does_not_list_it_fails(self) -> None:
        with patch.dict(barks_tags.BARKS_PLACE_PARENTS, {Tags.SAHARA: TagGroups.ASIA}):
            with pytest.raises(AssertionError, match="'Sahara' is within 'Asia' but that group"):
                barks_tags.validate_tag_data()

    def test_a_caption_for_a_tag_that_is_not_a_place_fails(self) -> None:
        caption = {(Tags.FIRE, Titles.FIREBUG_THE): "the fire"}
        with patch.dict(barks_tags.BARKS_PLACE_CAPTIONS, caption):
            with pytest.raises(AssertionError, match="is for 'fire': not a place"):
                barks_tags.validate_tag_data()

    def test_a_caption_for_a_story_its_place_does_not_list_fails(self) -> None:
        caption = {(Tags.SAHARA, Titles.FIREBUG_THE): "the dunes"}
        with patch.dict(barks_tags.BARKS_PLACE_CAPTIONS, caption):
            with pytest.raises(AssertionError, match="'FIREBUG_THE', which 'Sahara' does not list"):
                barks_tags.validate_tag_data()

    @pytest.mark.parametrize("caption", ["", " Tralla La"])
    def test_a_blank_or_padded_caption_fails(self, caption: str) -> None:
        captions = {(Tags.HIMALAYAS, Titles.TRALLA_LA): caption}
        with patch.dict(barks_tags.BARKS_PLACE_CAPTIONS, captions):
            with pytest.raises(AssertionError, match="Caption for 'Himalayas' is blank or padded"):
                barks_tags.validate_tag_data()


class TestStoryPlaces:
    def test_a_story_has_the_place_it_is_tagged_with_and_none_that_contain_it(self) -> None:
        assert get_story_places()[Titles.MYSTERY_OF_THE_SWAMP] == [Tags.EVERGLADES]

    def test_a_story_has_each_place_that_does_not_contain_another(self) -> None:
        # Plain Awful is within the Andes; neither is within Peru.
        assert set(get_story_places()[Titles.LOST_IN_THE_ANDES]) == {Tags.PLAIN_AWFUL, Tags.PERU}

    def test_only_stories_with_a_place_are_listed(self) -> None:
        assert Titles.FIREBUG_THE not in get_story_places()

    def test_a_place_that_only_contains_the_places_of_its_stories_is_not_their_own(self) -> None:
        own = {tag for tags in get_story_places().values() for tag in tags}
        assert Tags.USA not in own
        assert Tags.CAMBODIA not in own


class TestPlacePositions:
    def test_a_spot_for_a_tag_that_is_not_a_place_fails(self) -> None:
        with patch.dict(barks_tags.BARKS_PLACE_POSITIONS, {Tags.FIRE: (0.0, 0.0)}):
            with pytest.raises(AssertionError, match="'fire' has a spot on the atlas: not a place"):
                barks_tags.validate_tag_data()

    @pytest.mark.parametrize("position", [(90.5, 0.0), (-91.0, 0.0), (0.0, 180.5), (0.0, -200.0)])
    def test_a_spot_that_is_not_on_the_globe_fails(self, position: tuple[float, float]) -> None:
        with patch.dict(barks_tags.BARKS_PLACE_POSITIONS, {Tags.SAHARA: position}):
            with pytest.raises(AssertionError, match="spot of 'Sahara' is not on the globe"):
                barks_tags.validate_tag_data()

    def test_latitude_comes_first(self) -> None:
        # The Klondike is far enough west that its longitude is no latitude.
        latitude, longitude = barks_tags.BARKS_PLACE_POSITIONS[Tags.KLONDIKE]
        assert 60 < latitude < 70  # noqa: PLR2004
        assert -145 < longitude < -135  # noqa: PLR2004

    def test_a_place_left_off_the_atlas_that_is_not_a_place_fails(self) -> None:
        off = barks_tags.BARKS_PLACES_OFF_THE_ATLAS | {Tags.FIRE}
        with patch.object(barks_tags, "BARKS_PLACES_OFF_THE_ATLAS", off):
            with pytest.raises(AssertionError, match="'fire' is left off the atlas: not a place"):
                barks_tags.validate_tag_data()

    def test_a_place_both_on_the_atlas_and_left_off_it_fails(self) -> None:
        off = barks_tags.BARKS_PLACES_OFF_THE_ATLAS | {Tags.SAHARA}
        with patch.object(barks_tags, "BARKS_PLACES_OFF_THE_ATLAS", off):
            with pytest.raises(AssertionError, match="'Sahara' is both on the atlas and off it"):
                barks_tags.validate_tag_data()

    def test_the_own_place_of_a_story_with_no_spot_fails(self) -> None:
        positions = dict(barks_tags.BARKS_PLACE_POSITIONS)
        del positions[Tags.TIMBUKTU]
        with patch.dict(barks_tags.BARKS_PLACE_POSITIONS, positions, clear=True):
            with pytest.raises(AssertionError, match="'Timbuktu' has no spot on the atlas, and '"):
                barks_tags.validate_tag_data()

    def test_a_place_needs_no_spot_when_each_of_its_stories_has_its_own(self) -> None:
        own = [title for title, tags in get_story_places().items() if Tags.SOUTH_SEAS in tags]
        assert own
        assert all(
            (Tags.SOUTH_SEAS, title) in barks_tags.BARKS_PLACE_STORY_POSITIONS for title in own
        )
        positions = dict(barks_tags.BARKS_PLACE_POSITIONS)
        del positions[Tags.SOUTH_SEAS]
        with patch.dict(barks_tags.BARKS_PLACE_POSITIONS, positions, clear=True):
            barks_tags.validate_tag_data()

    def test_a_place_that_no_story_has_as_its_own_needs_no_spot(self) -> None:
        assert Tags.USA not in barks_tags.BARKS_PLACE_POSITIONS

    def test_a_place_left_off_the_atlas_needs_no_spot(self) -> None:
        assert Tags.BARNACLE_BAY in barks_tags.BARKS_PLACES_OFF_THE_ATLAS
        assert Tags.BARNACLE_BAY not in barks_tags.BARKS_PLACE_POSITIONS

    def test_a_place_off_the_earth_needs_no_spot_on_it(self) -> None:
        assert Tags.MOON in barks_tags.BARKS_PLACES_OFF_THE_EARTH
        assert Tags.MOON not in barks_tags.BARKS_PLACE_POSITIONS

    def test_a_place_off_the_earth_that_is_not_a_place_fails(self) -> None:
        off = barks_tags.BARKS_PLACES_OFF_THE_EARTH | {Tags.FIRE}
        with patch.object(barks_tags, "BARKS_PLACES_OFF_THE_EARTH", off):
            with pytest.raises(AssertionError, match="'fire' is off the Earth: not a place"):
                barks_tags.validate_tag_data()

    def test_a_place_both_on_the_earth_and_off_it_fails(self) -> None:
        off = barks_tags.BARKS_PLACES_OFF_THE_EARTH | {Tags.SAHARA}
        with patch.object(barks_tags, "BARKS_PLACES_OFF_THE_EARTH", off):
            with pytest.raises(AssertionError, match="'Sahara' is both on the Earth and off it"):
                barks_tags.validate_tag_data()


class TestPlaceStoryPositions:
    def test_a_spot_in_a_place_that_only_contains_the_own_place_fails(self) -> None:
        spot = {(Tags.USA, Titles.MYSTERY_OF_THE_SWAMP): (26.0, -81.0)}
        with patch.dict(barks_tags.BARKS_PLACE_STORY_POSITIONS, spot):
            with pytest.raises(AssertionError, match="in 'USA' is not in a place of its own"):
                barks_tags.validate_tag_data()

    def test_a_spot_for_a_story_the_place_does_not_list_fails(self) -> None:
        spot = {(Tags.SAHARA, Titles.FIREBUG_THE): (22.0, 8.0)}
        with patch.dict(barks_tags.BARKS_PLACE_STORY_POSITIONS, spot):
            with pytest.raises(AssertionError, match="'FIREBUG_THE' in 'Sahara' is not in a place"):
                barks_tags.validate_tag_data()

    def test_a_spot_in_a_place_left_off_the_atlas_fails(self) -> None:
        ((title, _),) = [
            (title, tags) for title, tags in get_story_places().items() if Tags.BARNACLE_BAY in tags
        ]
        with patch.dict(
            barks_tags.BARKS_PLACE_STORY_POSITIONS, {(Tags.BARNACLE_BAY, title): (0.0, 0.0)}
        ):
            with pytest.raises(AssertionError, match="is in a place left off the atlas"):
                barks_tags.validate_tag_data()

    def test_a_spot_on_the_earth_in_a_place_off_it_fails(self) -> None:
        spot = {(Tags.MOON, Titles.FORBIDIUM_MONEY_BIN_THE): (0.0, 0.0)}
        with patch.dict(barks_tags.BARKS_PLACE_STORY_POSITIONS, spot):
            with pytest.raises(AssertionError, match="is in a place off the Earth"):
                barks_tags.validate_tag_data()

    def test_a_spot_with_no_caption_to_label_it_fails(self) -> None:
        spot = {(Tags.EVERGLADES, Titles.MYSTERY_OF_THE_SWAMP): (25.7, -80.9)}
        captions = dict(barks_tags.BARKS_PLACE_CAPTIONS)
        del captions[(Tags.EVERGLADES, Titles.MYSTERY_OF_THE_SWAMP)]
        with patch.dict(barks_tags.BARKS_PLACE_STORY_POSITIONS, spot):
            with patch.dict(barks_tags.BARKS_PLACE_CAPTIONS, captions, clear=True):
                with pytest.raises(AssertionError, match="has no caption to label it"):
                    barks_tags.validate_tag_data()

    def test_a_spot_that_is_not_on_the_globe_fails(self) -> None:
        spot = {(Tags.SOUTH_SEAS, Titles.MYSTERIOUS_STONE_RAY_THE): (-130.0, -20.0)}
        with patch.dict(barks_tags.BARKS_PLACE_STORY_POSITIONS, spot):
            with pytest.raises(AssertionError, match="in 'South Seas' is not on the globe"):
                barks_tags.validate_tag_data()

    def test_an_invented_island_is_labelled_with_its_invented_name(self) -> None:
        spot = (Tags.SOUTH_SEAS, Titles.WISHING_STONE_ISLAND)
        assert spot in barks_tags.BARKS_PLACE_STORY_POSITIONS
        assert barks_tags.BARKS_PLACE_CAPTIONS[spot] == "Tuku Tiva"


def test_a_place_is_found_by_its_other_names() -> None:
    assert BARKS_TAG_ALIASES["united states"] == Tags.USA
    assert BARKS_TAG_ALIASES["yucatan"] == Tags.YUCATAN


# --- One-off Characters, by letter ---


@pytest.mark.parametrize(
    ("name", "filed"),
    [
        ("Mr. Faraway", "Faraway"),
        ("Professor Sliderule", "Sliderule"),
        ("Baron de Sleezy", "Sleezy"),
        ("Miss Lily de la Field", "Lily de la Field"),
        ("Mr. Van Astorbilt", "Van Astorbilt"),
        ("Gnostradamus", "Gnostradamus"),
        ("Old Pupp", "Old Pupp"),
        ("Mister", "Mister"),
        ("King", "King"),
    ],
)
def test_a_character_files_under_its_name_without_its_title(name: str, filed: str) -> None:
    assert barks_tags.get_filing_name(name) == filed


def test_one_off_characters_is_its_letter_groups() -> None:
    letters = barks_tags.ONE_OFF_CHARACTER_LETTERS
    assert BARKS_TAG_GROUPS[TagGroups.ONE_OFF_CHARACTERS] == list(letters)
    assert Tags.MR_FARAWAY in BARKS_TAG_GROUPS[TagGroups.ONE_OFF_D_F]
    assert Tags.MR_FARAWAY in get_all_tags_in_tag_category(TagCategories.CHARACTERS)


def test_the_letter_groups_are_not_searched_for() -> None:
    assert "a" not in BARKS_TAG_GROUPS_ALIASES
    assert "d–f" not in BARKS_TAG_GROUPS_ALIASES  # noqa: RUF001
    assert BARKS_TAG_GROUPS_ALIASES["one-off characters"] == TagGroups.ONE_OFF_CHARACTERS


def test_one_off_characters_listing_more_than_its_letters_fails() -> None:
    groups = [*barks_tags.ONE_OFF_CHARACTER_LETTERS, Tags.MR_FARAWAY]
    with (
        patch.dict(BARKS_TAG_GROUPS, {TagGroups.ONE_OFF_CHARACTERS: groups}),
        pytest.raises(AssertionError, match="must list its letter groups"),
    ):
        barks_tags.validate_tag_data()


def test_a_character_in_the_wrong_letter_fails() -> None:
    tags = [Tags.MR_FARAWAY, *BARKS_TAG_GROUPS[TagGroups.ONE_OFF_A]]
    with (
        patch.dict(BARKS_TAG_GROUPS, {TagGroups.ONE_OFF_A: tags}),
        pytest.raises(AssertionError, match=r"'Mr\. Faraway' files under 'faraway', not in 'A'"),
    ):
        barks_tags.validate_tag_data()


def test_a_character_past_its_group_s_last_letter_fails() -> None:
    tags = [*BARKS_TAG_GROUPS[TagGroups.ONE_OFF_S_SL], Tags.SWAMPHOLE_MCDUCK]
    with (
        patch.dict(BARKS_TAG_GROUPS, {TagGroups.ONE_OFF_S_SL: tags}),
        pytest.raises(AssertionError, match="'Swamphole McDuck' files under"),
    ):
        barks_tags.validate_tag_data()


def test_a_letter_group_out_of_filing_order_fails() -> None:
    tags = list(reversed(BARKS_TAG_GROUPS[TagGroups.ONE_OFF_A]))
    with (
        patch.dict(BARKS_TAG_GROUPS, {TagGroups.ONE_OFF_A: tags}),
        pytest.raises(AssertionError, match="'A' is not in filing order"),
    ):
        barks_tags.validate_tag_data()


def test_a_letter_group_listing_a_group_fails() -> None:
    tags = [*BARKS_TAG_GROUPS[TagGroups.ONE_OFF_A], TagGroups.PIG_VILLAINS]
    with (
        patch.dict(BARKS_TAG_GROUPS, {TagGroups.ONE_OFF_A: tags}),
        pytest.raises(AssertionError, match="'A' lists a group"),
    ):
        barks_tags.validate_tag_data()


def test_a_one_off_in_two_stories_fails() -> None:
    titles = [Titles.GOOD_DEEDS_THE, Titles.FIREBUG_THE]
    titles.sort()
    alvis = Tags.ALVIS_LESSLY
    with (
        patch.dict(barks_tags.BARKS_TAGGED_TITLES, {alvis: titles}),
        pytest.raises(AssertionError, match="'Alvis Lessly' is in more than one story"),
    ):
        barks_tags.validate_tag_data()


# --- Heard only ---


def test_daisy_on_the_telephone_is_heard_only() -> None:
    assert (Tags.DAISY, Titles.SINGAPORE_JOE) in barks_tags.BARKS_HEARD_ONLY


def test_a_heard_only_story_the_tag_does_not_list_fails() -> None:
    heard = barks_tags.BARKS_HEARD_ONLY | {(Tags.DAISY, Titles.LOST_IN_THE_ANDES)}
    with (
        patch.object(barks_tags, "BARKS_HEARD_ONLY", heard),
        pytest.raises(AssertionError, match="which the tag does not list"),
    ):
        barks_tags.validate_tag_data()


def test_a_heard_only_tag_that_is_no_character_fails() -> None:
    heard = barks_tags.BARKS_HEARD_ONLY | {(Tags.ANDES, Titles.LOST_IN_THE_ANDES)}
    with (
        patch.object(barks_tags, "BARKS_HEARD_ONLY", heard),
        pytest.raises(AssertionError, match="'Andes' is heard only, but is no character"),
    ):
        barks_tags.validate_tag_data()

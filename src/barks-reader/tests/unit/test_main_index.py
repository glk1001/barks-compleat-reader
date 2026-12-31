"""The A-Z index of titles, tags and tag groups (barks_reader.core.main_index)."""

from __future__ import annotations

import os
from typing import Literal
from unittest.mock import patch

import barks_reader.core.main_index
import pytest
from barks_fantagraphics.barks_tags import ONE_OFF_CHARACTER_LETTERS, TagGroups, Tags
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import COVERS_SET
from barks_reader.core.index_headings import tag_heading_markup
from barks_reader.core.index_items import IndexItem
from barks_reader.core.main_index import (
    MAIN_INDEX_LETTERS,
    SubIndexRow,
    TitleHierarchy,
    build_main_index,
    index_item_markup,
    index_letter,
    role_item,
    sub_index_rows,
    tag_group_sub_items,
    tag_sub_items,
    tagged_pages,
    tagged_title_with_page_nums,
    titles_for_letter,
)
from barks_reader.core.reader_utils import get_concat_page_nums_str


def _index_scope(fixture_name: str, config: pytest.Config) -> Literal["module", "function"]:  # noqa: ARG001
    """Once per module normally; once per test under mutmut (docs/mutation-testing.md, trap 4).

    A module-scoped index credits all of build_main_index to the first test, and mutmut
    runs only that one against its mutants.
    """
    return "function" if os.environ.get("MUTANT_UNDER_TEST") else "module"


@pytest.fixture(scope=_index_scope)
def index() -> dict[str, list[IndexItem]]:
    return build_main_index()


class TestBuildMainIndex:
    def test_build_index_excludes_individual_covers(
        self, index: dict[str, list[IndexItem]]
    ) -> None:
        indexed_ids = {item.id for items in index.values() for item in items}
        assert not (indexed_ids & COVERS_SET)
        assert Titles.ALL_COVERS in indexed_ids
        assert Titles.DONALD_DUCK_FINDS_PIRATE_GOLD in indexed_ids

    def test_the_kinds_of_splash_are_beside_their_group_and_the_whole_tag_is_not_listed(
        self, index: dict[str, list[IndexItem]]
    ) -> None:
        ids = {item.id for items in index.values() for item in items}
        assert Tags.SPLASH not in ids
        splashes = [i for i in index["S"] if i.display_text.startswith("splash pages")]
        assert [item.id for item in splashes] == [
            TagGroups.SPLASH_PAGES,
            Tags.SPLASH_CUT,
            Tags.SPLASH_FULL,
            Tags.SPLASH_TITLE,
        ]

    def test_tags_are_listed_by_their_index_headings(
        self, index: dict[str, list[IndexItem]]
    ) -> None:
        texts = {
            (item.id, item.display_text, item.see) for items in index.values() for item in items
        }
        assert (Tags.FLINTHEART_GLOMGOLD, "Glomgold, Flintheart", "") in texts
        assert (Tags.DAISY, "Daisy Duck", "") in texts
        assert (Tags.FIRST_DAISY, "Daisy Duck: first appearance", "") in texts
        # A role is an entry of its own, which opens its story.
        assert (Titles.BACK_TO_THE_KLONDIKE, "Glittering Goldie", "") in texts
        # The names a reader looks the leads up by stay findable, as cross-references.
        scrooge = "Uncle Scrooge: outside the Uncle Scrooge series"
        assert (Tags.SCROOGE_NOT_IN_US, "Scrooge", scrooge) in texts
        # So does anyone filed by surname, from the name as the story letters it.
        assert (Tags.CHIEF_FEATHERGOOSE, "Feathergoose, Chief", "") in texts
        assert (Tags.CHIEF_FEATHERGOOSE, "Chief Feathergoose", "Feathergoose, Chief") in texts
        assert (TagGroups.PIG_VILLAINS, "pig villains", "") in texts
        # One-off Characters' letter groups are not entries: the index lists each character.
        assert not any(item in ONE_OFF_CHARACTER_LETTERS for item, _, _ in texts)
        assert (TagGroups.ONE_OFF_CHARACTERS, "one-off characters", "") in texts
        # Search shorthands are no longer index entries.
        assert not any(text == "Amnesia" for _, text, _ in texts)

    def test_a_letter_sorts_word_by_word_ignoring_punctuation(
        self, index: dict[str, list[IndexItem]]
    ) -> None:
        o_texts = [item.display_text for item in index["O"]]
        assert o_texts.index("Officer of the Day") < o_texts.index("O'Gilt, Goldie")
        assert o_texts.index("O'Gilt, Goldie") < o_texts.index("Ohio")
        d_texts = [item.display_text for item in index["D"]]
        assert d_texts.index("Daisy Duck") + 1 == d_texts.index("Daisy Duck: first appearance")

    def test_every_page_of_the_index_is_a_letter_of_its_menu(
        self, index: dict[str, list[IndexItem]]
    ) -> None:
        """And no page is filed under the apostrophe the other indexes' menus have."""
        assert set(index) <= set(MAIN_INDEX_LETTERS)
        assert "'" not in MAIN_INDEX_LETTERS
        assert all(index_letter(letter) == letter for letter in MAIN_INDEX_LETTERS)

    def test_a_digit_heading_lists_on_the_0_page(self) -> None:
        assert (index_letter("313"), index_letter("alaska")) == ("0", "A")
        assert (index_letter("0 to 60"), index_letter("9 lives")) == ("0", "0")
        assert (index_letter("zinc"), index_letter("Zinc")) == ("Z", "Z")

    @pytest.mark.parametrize("heading", ["@home", ":x", "[x]", "_x", "'Twas", "", "Øre"])
    def test_a_heading_must_start_with_a_letter_or_digit(self, heading: str) -> None:
        """A real error, not an assert: one a build with asserts off still raises."""
        with pytest.raises(ValueError, match="No index page for the heading"):
            index_letter(heading)

    def test_an_accented_letter_lists_under_the_plain_one(self) -> None:
        assert (index_letter("Éclair"), index_letter("éclair")) == ("E", "E")

    def test_a_letter_whose_capital_is_two_letters_is_listed_under_the_first(self) -> None:
        assert index_letter("ß") == "S"

    def test_a_cross_reference_row_reads_see_in_italics(self) -> None:
        item = IndexItem(Tags.GOLDIE_OGILT, "Glittering Goldie", see="O'Gilt, Goldie")
        assert index_item_markup(item) == "Glittering Goldie. [i]See[/i] O'Gilt, Goldie"
        assert index_item_markup(IndexItem("Donald & co", "Donald & co")) == "Donald &amp; co"

    def test_a_tag_row_is_its_heading_markup(self) -> None:
        item = IndexItem(Tags.FIRST_REAL_NEIGHBOR_JONES, "Neighbor Jones: first real appearance")
        assert index_item_markup(item) == "Neighbor Jones: first [i]real[/i] appearance"


class TestTitleHierarchy:
    """A title found under a tag says where: "Title (group/tag) "."""

    def test_a_title_found_directly_is_just_its_title(self) -> None:
        hierarchy = TitleHierarchy(None, None, Titles.BACK_TO_THE_KLONDIKE)
        assert hierarchy.get_title_with_hierarchy() == "Back to the Klondike"

    def test_a_title_under_a_tag_in_a_group_names_both(self) -> None:
        hierarchy = TitleHierarchy(TagGroups.AFRICA, Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE)
        assert hierarchy.get_title_with_hierarchy() == (
            f"Back to the Klondike ({TagGroups.AFRICA.value}/{Tags.ALASKA.value}) "
        )

    def test_a_title_under_a_top_level_tag_names_the_tag(self) -> None:
        hierarchy = TitleHierarchy(None, Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE)
        assert hierarchy.get_title_with_hierarchy() == "Back to the Klondike (Alaska) "

    def test_a_title_barks_did_not_name_is_in_parentheses_before_its_tag(self) -> None:
        assert TitleHierarchy(None, None, Titles.VICTORY_GARDEN_THE).get_title_with_hierarchy() == (
            "(The Victory Garden)"
        )
        hierarchy = TitleHierarchy(None, Tags.ALASKA, Titles.VICTORY_GARDEN_THE)
        assert hierarchy.get_title_with_hierarchy() == "(The Victory Garden) (Alaska) "


class TestTitlesForLetter:
    def test_a_titles_entry_is_found_directly_and_a_tags_under_the_tag(self) -> None:
        items = [
            IndexItem(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, "Donald Duck Finds Pirate Gold"),
            IndexItem(Tags.ALASKA, "Alaska"),
        ]
        infos, hierarchies = titles_for_letter(items)
        titles = {info.comic_book_info.title for info in infos}
        assert {Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, Titles.BACK_TO_THE_KLONDIKE} <= titles
        assert len(infos) == len(titles)  # each title once
        assert hierarchies[Titles.DONALD_DUCK_FINDS_PIRATE_GOLD] == TitleHierarchy(
            None, None, Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        )
        assert hierarchies[Titles.BACK_TO_THE_KLONDIKE] == TitleHierarchy(
            None, Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE
        )

    @pytest.mark.parametrize("title_first", [True, False])
    def test_a_title_listed_directly_and_under_a_tag_is_its_title_alone(
        self, *, title_first: bool
    ) -> None:
        """Whichever the page lists first, the title listed directly is not labelled a tag's."""
        title = IndexItem(Titles.BACK_TO_THE_KLONDIKE, "Back to the Klondike")
        tag = IndexItem(Tags.ALASKA, "Alaska")
        _, hierarchies = titles_for_letter([title, tag] if title_first else [tag, title])
        assert hierarchies[Titles.BACK_TO_THE_KLONDIKE] == TitleHierarchy(
            None, None, Titles.BACK_TO_THE_KLONDIKE
        )

    def test_a_title_under_two_tags_is_labelled_by_the_first(self) -> None:
        items = [IndexItem(Tags.CANADA, "Canada"), IndexItem(Tags.CLASSICS, "Classics")]
        _, hierarchies = titles_for_letter(items)
        assert hierarchies[Titles.BACK_TO_THE_KLONDIKE].tag is Tags.CANADA
        _, hierarchies = titles_for_letter(reversed(items))
        assert hierarchies[Titles.BACK_TO_THE_KLONDIKE].tag is Tags.CLASSICS

    def test_a_tag_groups_titles_name_the_group(self) -> None:
        _, hierarchies = titles_for_letter([IndexItem(TagGroups.PIG_VILLAINS, "pig villains")])
        assert hierarchies
        assert all(h.tag_group is TagGroups.PIG_VILLAINS for h in hierarchies.values())

    def test_a_group_in_a_group_is_followed_and_names_itself(self) -> None:
        """Chemistry holds the chemical names group: forbidium is under that, not chemistry."""
        infos, hierarchies = titles_for_letter([IndexItem(TagGroups.CHEMISTRY, "chemistry")])
        titles = {info.comic_book_info.title for info in infos}
        assert {Titles.FORBIDIUM_MONEY_BIN_THE, Titles.MIXED_UP_MIXER} <= titles
        assert hierarchies[Titles.FORBIDIUM_MONEY_BIN_THE] == TitleHierarchy(
            TagGroups.CHEMICAL_NAMES, Tags.FORBIDIUM, Titles.FORBIDIUM_MONEY_BIN_THE
        )
        assert hierarchies[Titles.MIXED_UP_MIXER] == TitleHierarchy(
            TagGroups.CHEMISTRY, Tags.CHEMICAL_FORMULA, Titles.MIXED_UP_MIXER
        )


class TestSubItems:
    def test_a_tags_titles_are_listed_in_the_order_barks_submitted_them(self) -> None:
        titles = [Titles.VICTORY_GARDEN_THE, Titles.DONALD_DUCK_FINDS_PIRATE_GOLD]
        with patch.object(
            barks_reader.core.main_index, "BARKS_TAGGED_TITLES", {Tags.AMNESIA_STORIES: titles}
        ):
            listed = [t for t, _page, _text in tag_sub_items(Tags.AMNESIA_STORIES)]
        assert listed == sorted(titles)
        assert listed[0] == Titles.DONALD_DUCK_FINDS_PIRATE_GOLD  # 1942, before 1943

    def test_a_tags_titles_carry_its_pages(self) -> None:
        titles = [Titles.BACK_TO_THE_KLONDIKE]
        pages = {(Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE): ["7", "8"]}
        with (
            patch.object(
                barks_reader.core.main_index, "BARKS_TAGGED_TITLES", {Tags.ALASKA: titles}
            ),
            patch.object(barks_reader.core.main_index, "BARKS_TAGGED_PAGES", pages),
        ):
            rows = tag_sub_items(Tags.ALASKA)
        assert rows == [(Titles.BACK_TO_THE_KLONDIKE, "7", "Back to the Klondike, 7-8")]

    def test_a_tag_groups_tags_are_listed_by_heading(self) -> None:
        tags = [Tags.SOAPY_SLICK, Tags.P_J_MC_BRINE, Tags.MR_MC_SWINE]
        with patch.object(
            barks_reader.core.main_index, "get_all_tags_in_tag_group", return_value=set(tags)
        ) as group_tags:
            rows = tag_group_sub_items(TagGroups.PIG_VILLAINS)
        group_tags.assert_called_once_with(TagGroups.PIG_VILLAINS)
        assert [t for t, _page, _text in rows] == [
            Tags.P_J_MC_BRINE,
            Tags.MR_MC_SWINE,
            Tags.SOAPY_SLICK,
        ]
        assert {page for _t, page, _text in rows} == {""}  # a tag opens at no page


class TestTaggedTitleRows:
    """A title under a tag shows the pages the tag is on, and opens at the first."""

    def test_a_title_tagged_on_pages_shows_them_and_opens_at_the_first(
        self,
    ) -> None:
        pages = {(Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE): ["7", "8", "9", "12"]}
        with patch.object(barks_reader.core.main_index, "BARKS_TAGGED_PAGES", pages):
            row = tagged_title_with_page_nums(Titles.BACK_TO_THE_KLONDIKE, Tags.ALASKA)
        assert row == ("7", "Back to the Klondike, 7-9,12")

    def test_a_story_the_character_plays_a_role_in_names_it(self) -> None:
        _page, text = tagged_title_with_page_nums(Titles.FROZEN_GOLD, Tags.BLACK_PETE)
        assert text == "Frozen Gold, 7 (as Foxy Pete)"

    def test_a_role_s_entry_opens_its_story_at_the_character_s_pages(self) -> None:
        item = role_item(Tags.BLACK_PETE, Titles.FROZEN_GOLD, "Foxy Pete")
        assert (item.id, item.page_to_goto, item.tagged_pages) == (
            Titles.FROZEN_GOLD,
            "7",
            ("7",),
        )
        assert index_item_markup(item) == "[b]Foxy Pete[/b]: Black Pete in [i]Frozen Gold[/i]"

    def test_a_disguise_s_entry_opens_where_the_disguise_does(self) -> None:
        """Harpie Agnes is herself from p20, but Eiprah Senga from p6."""
        item = role_item(Tags.HARPIE_AGNES, Titles.GOLDEN_FLEECING_THE, "Eiprah Senga")
        assert (item.page_to_goto, item.tagged_pages) == ("6", ("6", "20"))

    def test_a_role_s_entry_reads_the_title_as_written(self) -> None:
        item = role_item(Tags.BLACKHEART_BEAGLE, Titles.MONEY_WELL_THE, "Grandpa Beagle")
        assert index_item_markup(item).endswith("in [i]The Money Well[/i]")

    def test_a_story_the_character_is_heard_only_in_says_so(self) -> None:
        page, text = tagged_title_with_page_nums(Titles.SINGAPORE_JOE, Tags.DAISY)
        assert (page, text) == ("9", "Singapore Joe, 9 (heard only)")
        _page, text = tagged_title_with_page_nums(Titles.TOO_FIT_TO_FIT, Tags.DAISY)
        assert not text.endswith(" (heard only)")

    def test_a_title_tagged_as_a_whole_opens_at_its_start(
        self,
    ) -> None:
        with patch.object(barks_reader.core.main_index, "BARKS_TAGGED_PAGES", {}):
            row = tagged_title_with_page_nums(Titles.BACK_TO_THE_KLONDIKE, Tags.ALASKA)
        assert row == ("", "Back to the Klondike")

    def test_a_title_under_a_tag_carries_all_the_tags_pages(self) -> None:
        pages = {(Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE): ["7", "8", "9", "12"]}
        with patch.object(barks_reader.core.main_index, "BARKS_TAGGED_PAGES", pages):
            assert tagged_pages(Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE) == (
                "7",
                "8",
                "9",
                "12",
            )
            assert tagged_pages(Tags.ALASKA, Titles.TRICK_OR_TREAT) == ()

    def test_a_tag_under_a_group_carries_no_pages(self) -> None:
        assert tagged_pages(TagGroups.AFRICA, Tags.ALASKA) == ()


class TestSubIndexRows:
    """The rows opened under an entry: which they are, how each reads and what it opens."""

    def test_a_tag_s_rows_are_its_titles_in_italics_each_at_the_tag_s_pages(self) -> None:
        rows = sub_index_rows(Tags.ALASKA)

        assert [(row.item.id, row.item.page_to_goto, row.text) for row in rows] == [
            (title, page, text) for title, page, text in tag_sub_items(Tags.ALASKA)
        ]
        assert all(row.italic is True and row.markup is False for row in rows)
        assert all(row.item.display_text == row.text for row in rows)

    def test_a_title_listed_at_pages_steps_through_every_one_of_them(self) -> None:
        paged = [row for row in sub_index_rows(Tags.ALASKA) if row.item.page_to_goto]

        assert paged  # the tag marks pages in at least one story
        for row in paged:
            assert row.item.tagged_pages[0] == row.item.page_to_goto
            assert row.text.endswith(get_concat_page_nums_str(list(row.item.tagged_pages)))

    def test_a_tag_group_s_rows_are_its_tags_by_heading_as_markup_and_not_italic(self) -> None:
        rows = sub_index_rows(TagGroups.PIG_VILLAINS)

        assert [(row.item.id, row.item.display_text) for row in rows] == [
            (tag, text) for tag, _page, text in tag_group_sub_items(TagGroups.PIG_VILLAINS)
        ]
        assert all(isinstance(row, SubIndexRow) for row in rows)
        assert all(row.markup is True and row.italic is False for row in rows)
        assert all(row.item.page_to_goto == "" and row.item.tagged_pages == () for row in rows)
        for row in rows:
            assert isinstance(row.item.id, Tags)
            assert row.text == tag_heading_markup(row.item.id)

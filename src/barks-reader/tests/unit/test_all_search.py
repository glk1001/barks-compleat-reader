# ruff: noqa: SLF001
"""The All search: each section asks what its own search mode would, capped, in order.

Titles and tags come from the package's own data (no disk); the words from a fake index
whose word list each test chooses. What a section should hold is read from the same
`ComicSearch` calls its mode makes, not written out here, so the data can change.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_search import ComicSearch, SearchMode, clear_alpha_split_cache
from barks_fantagraphics.tag_query import TagMatch
from barks_fantagraphics.testing.fake_search import InMemoryFullTextSearch
from barks_reader.core.all_search import (
    MAX_TAGS,
    MAX_TITLES,
    MAX_WORDS,
    AllSearch,
    AllSearchResult,
    HandOff,
    MoreRow,
    Section,
    SectionKind,
    TagRow,
    TitleRow,
    WordQueryRow,
    WordRow,
    hand_off_for,
)
from barks_reader.core.search_focus import SearchScreenMode

if TYPE_CHECKING:
    from collections.abc import Iterator

    from barks_reader.core.all_search import AllSearchRow

# The word list of the fake index: "gyro" and its forms, many words with "gold" in them,
# and a word no title or tag has.
WORDS = [
    "gyro",
    "gyros",
    "gyroscope",
    "gold",
    "golden",
    "goldfish",
    "goldie",
    "golds",
    "goldmine",
    "marigold",
    "xylophone",
]


@pytest.fixture(autouse=True)
def _clear_cache() -> Iterator[None]:
    """Clear the word list, cached by index directory: each test's fake list is its own."""
    clear_alpha_split_cache()
    yield
    clear_alpha_split_cache()


@pytest.fixture
def comic_search() -> ComicSearch:
    search = ComicSearch(Path("idx"))
    search._full_text = InMemoryFullTextSearch(cleaned_terms=list(WORDS))
    return search


@pytest.fixture
def all_search(comic_search: ComicSearch) -> AllSearch:
    return AllSearch(comic_search)


def _section(result: AllSearchResult, kind: SectionKind) -> Section:
    return next(section for section in result.sections if section.kind == kind)


def _kinds(result: AllSearchResult) -> list[SectionKind]:
    return [section.kind for section in result.sections]


class TestWhatIsListed:
    @pytest.mark.parametrize("text", ["", "g", " g ", "  "])
    def test_under_two_characters_lists_nothing(self, all_search: AllSearch, text: str) -> None:
        result = all_search.search(text)
        assert result == AllSearchResult(text)
        assert result.counts() == dict.fromkeys(SectionKind, 0)

    def test_the_sections_come_in_a_fixed_order(self, all_search: AllSearch) -> None:
        assert _kinds(all_search.search("gyro")) == [
            SectionKind.TITLES,
            SectionKind.TAGS,
            SectionKind.WORDS,
        ]

    def test_a_section_with_nothing_in_it_is_left_out(self, all_search: AllSearch) -> None:
        """No title or tag has "xylophone"; the fake index's words do."""
        result = all_search.search("xylophone")
        assert _kinds(result) == [SectionKind.WORDS]
        assert result.counts() == {
            SectionKind.TITLES: 0,
            SectionKind.TAGS: 0,
            SectionKind.WORDS: 1,
        }


class TestTitles:
    def test_the_titles_are_the_title_search_s_first_few_then_more(
        self, all_search: AllSearch, comic_search: ComicSearch
    ) -> None:
        found = comic_search.search("gold", SearchMode.TITLE)
        assert len(found.titles) > MAX_TITLES, "the test needs more titles than are shown"
        section = _section(all_search.search("gold"), SectionKind.TITLES)
        assert section.rows == (
            *(
                TitleRow(title, display)
                for title, display in zip(
                    found.titles[:MAX_TITLES], found.title_strings[:MAX_TITLES], strict=True
                )
            ),
            MoreRow(SectionKind.TITLES, "gold"),
        )
        assert section.total == len(found.titles)

    def test_as_many_titles_as_are_shown_need_no_more_row(
        self, all_search: AllSearch, comic_search: ComicSearch
    ) -> None:
        found = comic_search.search("witch", SearchMode.TITLE)
        assert 0 < len(found.titles) <= MAX_TITLES
        section = _section(all_search.search("witch"), SectionKind.TITLES)
        assert [row.title for row in section.rows if isinstance(row, TitleRow)] == found.titles
        assert not [row for row in section.rows if isinstance(row, MoreRow)]

    def test_an_issue_lists_its_stories(
        self, all_search: AllSearch, comic_search: ComicSearch
    ) -> None:
        """As the title search does: "FC 178" is in no title, but names an issue."""
        found = comic_search.search("FC 178", SearchMode.TITLE)
        assert found.titles
        section = _section(all_search.search("FC 178"), SectionKind.TITLES)
        assert [row.title for row in section.rows if isinstance(row, TitleRow)] == (
            found.titles[:MAX_TITLES]
        )


class TestTags:
    def test_the_tags_are_the_tag_search_s_first_few_then_more(
        self, all_search: AllSearch, comic_search: ComicSearch
    ) -> None:
        matches = comic_search.get_tags_matching("first")
        assert len(matches) > MAX_TAGS, "the test needs more tags than are shown"
        section = _section(all_search.search("first"), SectionKind.TAGS)
        assert section.rows == (
            *(TagRow(match) for match in matches[:MAX_TAGS]),
            MoreRow(SectionKind.TAGS, "first"),
        )
        assert section.total == len(matches)


class TestWords:
    def test_the_words_are_the_word_search_s_first_few_then_more(
        self, all_search: AllSearch, comic_search: ComicSearch
    ) -> None:
        matches = comic_search.get_words_matching("gold", limit=None)
        assert matches.total > MAX_WORDS, "the test needs more words than are shown"
        section = _section(all_search.search("gold"), SectionKind.WORDS)
        assert section.rows == (
            *(WordRow(word) for word in matches.words[:MAX_WORDS]),
            MoreRow(SectionKind.WORDS, "gold"),
        )
        assert section.total == matches.total

    def test_a_word_found_offers_no_query_row(self, all_search: AllSearch) -> None:
        section = _section(all_search.search("gyro"), SectionKind.WORDS)
        assert section.rows == (WordRow("gyro"), WordRow("gyros"), WordRow("gyroscope"))
        assert section.total == len(section.rows)

    @pytest.mark.parametrize("text", ["gold NEAR mine", "tag:scrooge", '"pirate gold"'])
    def test_query_syntax_is_offered_as_a_query_to_run_first(
        self, all_search: AllSearch, text: str
    ) -> None:
        section = _section(all_search.search(text), SectionKind.WORDS)
        assert section.rows[0] == WordQueryRow(text)

    def test_text_no_word_matches_is_offered_as_a_query_alone(self, all_search: AllSearch) -> None:
        """'lost in the andes' is a title, and no one word: the title, then the query."""
        result = all_search.search("lost in the andes")
        assert _kinds(result) == [SectionKind.TITLES, SectionKind.WORDS]
        words = _section(result, SectionKind.WORDS)
        assert words.rows == (WordQueryRow("lost in the andes"),)
        assert words.total == 0, "a query row is not a word found"
        assert result.counts()[SectionKind.WORDS] == 0

    def test_text_nothing_matches_lists_only_the_query(self, all_search: AllSearch) -> None:
        result = all_search.search("xq")
        assert result.sections == (Section(SectionKind.WORDS, (WordQueryRow("xq"),), 0),)
        assert result.counts() == dict.fromkeys(SectionKind, 0)


class TestHandOff:
    def test_a_story_row_opens_its_story_and_hands_off_nothing(self) -> None:
        assert hand_off_for(TitleRow(Titles.GOLDEN_HELMET_THE, "The Golden Helmet")) is None

    @pytest.mark.parametrize(
        ("row", "hand_off"),
        [
            (
                TagRow(TagMatch(Tags.GYRO_GEARLOOSE, "Gyro Gearloose", 47)),
                HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True),
            ),
            (WordRow("gyros"), HandOff(SearchScreenMode.WORD, "gyros", pick=True)),
            (
                WordQueryRow("gold NEAR mine"),
                HandOff(SearchScreenMode.WORD, "gold NEAR mine", run=True),
            ),
            (MoreRow(SectionKind.TITLES, "gold"), HandOff(SearchScreenMode.TITLE, "gold")),
            (MoreRow(SectionKind.TAGS, "gold"), HandOff(SearchScreenMode.TAG, "gold")),
            (MoreRow(SectionKind.WORDS, "gold"), HandOff(SearchScreenMode.WORD, "gold")),
        ],
        ids=["tag", "word", "query", "more titles", "more tags", "more words"],
    )
    def test_every_other_row_sends_the_user_on_to_its_search(
        self, row: AllSearchRow, hand_off: HandOff
    ) -> None:
        assert hand_off_for(row) == hand_off

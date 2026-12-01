# ruff: noqa: SLF001
"""The All search: each section asks what its own search mode would, capped, in order.

Titles and tags come from the package's own data (no disk); the words from a fake index
whose word list each test chooses. What a section should hold is read from the same
`ComicSearch` calls its mode makes, not written out here, so the data can change.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_search import ComicSearch, SearchMode, clear_alpha_split_cache
from barks_fantagraphics.tag_query import TagMatch
from barks_fantagraphics.testing.fake_search import InMemoryFullTextSearch
from barks_reader.core import all_search as all_search_module
from barks_reader.core.all_search import (
    MAX_TAGS,
    MAX_TITLES,
    MAX_WIKI,
    MAX_WORDS,
    WIKI_BUILD_DELAY_ENV_VAR,
    AllSearch,
    AllSearchResult,
    HandOff,
    MoreRow,
    Section,
    SectionKind,
    TagRow,
    TitleRow,
    WikiNoteRow,
    WikiRow,
    WikiState,
    WordQueryRow,
    WordRow,
    hand_off_for,
    wiki_row_detail,
)
from barks_reader.core.search_focus import SearchScreenMode
from barks_reader.core.wiki_search import WikiSearch
from okf_reader.core.search import BREADCRUMB_SEP, BundleSearcher, SearchHit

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

    def test_the_result_is_of_the_text_searched(self, all_search: AllSearch) -> None:
        assert all_search.search("gyro").text == "gyro"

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
            SectionKind.WIKI: 0,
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


class _FakeWikiSearcher(BundleSearcher):
    """A wiki searcher that finds the pages it is given, built once `warm` is called."""

    def __init__(self, bundle: Path, hits: list[SearchHit], *, fails: bool = False) -> None:
        super().__init__(bundle, limit=10)
        self.hits = hits
        self.fails = fails
        self.built = False

    @property
    def is_ready(self) -> bool:
        return self.built

    def warm(self) -> None:
        if self.fails:
            msg = "an unreadable bundle"
            raise OSError(msg)
        self.built = True

    def search(self, query: str) -> list[SearchHit]:
        assert self.built, "searched before the index was built"
        return self.hits if query.strip() else []


ANDES_DIR = Path("concept") / "stories" / "donald-duck-adventures"


DDA = "Donald Duck Adventures"  # a folder whose name has spaces


def _hit(path: Path, title: str) -> SearchHit:
    return SearchHit(path, title, f"Concept{BREADCRUMB_SEP}Characters", "title", 1)


@pytest.fixture
def bundle(tmp_path: Path) -> Path:
    """Return a bundle with one story page written: Lost in the Andes."""
    (tmp_path / ANDES_DIR).mkdir(parents=True)
    (tmp_path / ANDES_DIR / "lost-in-the-andes.md").write_text("x", encoding="utf-8")
    return tmp_path


def _wiki_search(
    comic_search: ComicSearch, bundle: Path | None, hits: list[SearchHit], *, fails: bool = False
) -> tuple[AllSearch, _FakeWikiSearcher]:
    searcher = _FakeWikiSearcher(bundle or Path(), hits, fails=fails)
    return AllSearch(comic_search, WikiSearch(lambda: bundle, lambda _b: searcher)), searcher


def _build(wiki: AllSearch) -> WikiState:
    """Build the wiki index as the worker thread does, the build asked for first."""
    build = wiki.wiki_index_build()
    assert build is not None, "no build was wanted"
    return build()


class TestWiki:
    def test_with_no_wiki_there_is_no_wiki_section(self, comic_search: ComicSearch) -> None:
        wiki, _ = _wiki_search(comic_search, None, [])
        result = wiki.search("gyro")
        assert result.wiki_state is None
        assert SectionKind.WIKI not in _kinds(result)
        assert wiki.wiki_index_build() is None

    def test_no_wiki_section_at_all_without_a_wiki_search(self, all_search: AllSearch) -> None:
        assert all_search.wiki_state() is None
        assert SectionKind.WIKI not in _kinds(all_search.search("gyro"))

    def test_until_its_index_is_built_the_section_says_so(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        wiki, _ = _wiki_search(comic_search, bundle, [_hit(bundle / "a.md", "A")])
        result = wiki.search("gyro")
        assert result.wiki_state is WikiState.BUILDING
        assert _section(result, SectionKind.WIKI) == Section(
            SectionKind.WIKI, (WikiNoteRow(WikiState.BUILDING),), 0
        )
        assert result.counts()[SectionKind.WIKI] == 0, "a note is no page found"

    def test_a_failed_build_says_so_and_is_not_raised(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        wiki, _ = _wiki_search(comic_search, bundle, [], fails=True)
        assert _build(wiki) is WikiState.FAILED
        result = wiki.search("gyro")
        assert result.wiki_state is WikiState.FAILED
        assert _section(result, SectionKind.WIKI).rows == (WikiNoteRow(WikiState.FAILED),)

    def test_once_built_a_few_pages_then_more(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        hits = [_hit(bundle / f"page-{i}.md", f"Page {i}") for i in range(MAX_WIKI + 2)]
        wiki, _ = _wiki_search(comic_search, bundle, hits)
        assert _build(wiki) is WikiState.READY
        section = _section(wiki.search("gyro"), SectionKind.WIKI)
        assert section.rows == (
            *(WikiRow(hit, hit.title) for hit in hits[:MAX_WIKI]),
            MoreRow(SectionKind.WIKI, "gyro"),
        )
        assert section.total == MAX_WIKI + 2
        assert not section.at_least

    def test_a_search_that_stopped_at_its_limit_may_have_found_more(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        wiki, searcher = _wiki_search(comic_search, bundle, [])
        searcher.hits = [_hit(bundle / f"page-{i}.md", "P") for i in range(searcher.limit)]
        _build(wiki)
        section = _section(wiki.search("gyro"), SectionKind.WIKI)
        assert section.total == searcher.limit
        assert section.at_least

    def test_the_wiki_page_of_a_story_listed_in_titles_is_not_listed_again(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        andes = _hit(bundle / ANDES_DIR / "lost-in-the-andes.md", "Lost in the Andes!")
        other = _hit(bundle / "concept" / "characters" / "donald.md", "Donald Duck")
        wiki, _ = _wiki_search(comic_search, bundle, [andes, other])
        _build(wiki)
        result = wiki.search("lost in the andes")
        rows = _section(result, SectionKind.TITLES).rows
        shown = [row.title for row in rows if isinstance(row, TitleRow)]
        assert Titles.LOST_IN_THE_ANDES in shown
        wiki_section = _section(result, SectionKind.WIKI)
        assert wiki_section.rows == (WikiRow(other, "Donald Duck"),)
        assert wiki_section.total == 1

    def test_a_story_s_page_is_titled_as_the_app_titles_it(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        """Lost in the Andes is Barks's own title; a title he did not give is in parentheses."""
        page = bundle / ANDES_DIR / "lost-in-the-andes.md"
        wiki, _ = _wiki_search(comic_search, bundle, [_hit(page, "Lost in the Andes!")])
        _build(wiki)
        with patch.object(all_search_module, "story_pages_of", return_value=set()):
            (row,) = _section(wiki.search("andes"), SectionKind.WIKI).rows
        assert isinstance(row, WikiRow)
        assert row.display == "Lost in the Andes!"

    def test_the_build_waits_as_long_as_the_environment_asks(
        self, comic_search: ComicSearch, bundle: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(WIKI_BUILD_DELAY_ENV_VAR, "2.5")
        wiki, searcher = _wiki_search(comic_search, bundle, [])
        with patch.object(all_search_module.time, "sleep") as sleep:
            _build(wiki)
            sleep.assert_called_once_with(2.5)
            assert searcher.built
        assert wiki.wiki_index_build() is None, "built: no build is wanted"

    def test_a_wait_that_is_no_number_fails_the_build_and_is_not_raised(
        self, comic_search: ComicSearch, bundle: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Raised on the worker thread, it would leave the section searching for good."""
        monkeypatch.setenv(WIKI_BUILD_DELAY_ENV_VAR, "soon")
        wiki, searcher = _wiki_search(comic_search, bundle, [])
        assert _build(wiki) is WikiState.FAILED
        assert not searcher.built
        assert wiki.wiki_state() is WikiState.FAILED

    def test_the_build_is_of_the_searcher_in_use_when_it_is_asked_for(
        self, comic_search: ComicSearch, bundle: Path, tmp_path: Path
    ) -> None:
        """Asked on the UI thread: the worker reads no settings and makes no searcher."""
        bundle_in_use = [bundle]
        searchers: list[_FakeWikiSearcher] = []

        def make(b: Path) -> _FakeWikiSearcher:
            searchers.append(_FakeWikiSearcher(b, []))
            return searchers[-1]

        wiki = AllSearch(comic_search, WikiSearch(lambda: bundle_in_use[0], make))
        build = wiki.wiki_index_build()
        assert build is not None
        bundle_in_use[0] = tmp_path / "another"  # changed before the worker runs
        build()
        assert len(searchers) == 1
        assert searchers[0].built

    def test_unset_the_build_does_not_wait(self, comic_search: ComicSearch, bundle: Path) -> None:
        wiki, _ = _wiki_search(comic_search, bundle, [])
        with patch.object(all_search_module.time, "sleep") as sleep:
            _build(wiki)
        sleep.assert_called_once_with(0.0)

    def test_a_wiki_row_says_where_its_page_sits(self, bundle: Path) -> None:
        assert wiki_row_detail(WikiRow(_hit(bundle / "a.md", "A"), "A")) == "Characters"

    @pytest.mark.parametrize(
        ("breadcrumb", "detail"),
        [
            (BREADCRUMB_SEP.join(["Concept", "Stories", DDA]), DDA),
            ("Concept", "Concept"),
        ],
        ids=["its last folder, spaces and all", "a page at the top"],
    )
    def test_a_wiki_row_s_place_is_its_breadcrumb_s_last_folder(
        self, breadcrumb: str, detail: str
    ) -> None:
        hit = SearchHit(Path("/w/a.md"), "A", breadcrumb, "title", 1)
        assert wiki_row_detail(WikiRow(hit, "A")) == detail

    def test_under_two_characters_still_says_where_the_wiki_is(
        self, comic_search: ComicSearch, bundle: Path
    ) -> None:
        """Shown with the box empty, All still begins the wiki's build: the panel reads this."""
        wiki, _ = _wiki_search(comic_search, bundle, [])
        assert wiki.search("g") == AllSearchResult("g", wiki_state=WikiState.BUILDING)

    @pytest.mark.parametrize(
        "row",
        [
            WikiRow(_hit(Path("/w/a.md"), "A"), "A"),
            WikiNoteRow(WikiState.BUILDING),
            MoreRow(SectionKind.WIKI, "gyro"),
        ],
        ids=["page", "note", "more wiki pages"],
    )
    def test_a_wiki_row_opens_the_wiki_and_hands_off_nothing(self, row: AllSearchRow) -> None:
        assert hand_off_for(row) is None

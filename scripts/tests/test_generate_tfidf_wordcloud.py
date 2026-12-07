# ruff: noqa: SLF001

"""The word-cloud generator makes one document per story, and none of a one-pager."""

from __future__ import annotations

from typing import TYPE_CHECKING

import generate_tfidf_wordcloud as gen
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.testing.whoosh_index import bubble_doc, build_test_index
from barks_fantagraphics.whoosh_search_engine import SearchEngine

if TYPE_CHECKING:
    from pathlib import Path

_ANDES = ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]  # submitted 1948
_HELMET = ENUM_TO_STR_TITLE[Titles.GOLDEN_HELMET_THE]  # submitted 1951
_ONE_PAGER = ENUM_TO_STR_TITLE[Titles.NEST_EGG_COLLECTOR]


class TestGetTitlesInYearRange:
    def test_the_stories_submitted_in_the_years_are_the_documents(self) -> None:
        titles = gen._get_titles_in_year_range(1947, 1950)
        assert _ANDES in titles
        assert _HELMET not in titles

    def test_no_one_pager_is_a_document(self) -> None:
        """A gag of a few words would weigh as much as a long story."""
        one_pagers = {ENUM_TO_STR_TITLE[title] for title in ONE_PAGERS}
        titles = gen._get_titles_in_year_range(1942, 1966)
        assert titles
        assert titles & one_pagers == set()


class TestCollectTitleTexts:
    def test_each_allowed_title_is_one_document_of_its_bubbles(self, tmp_path: Path) -> None:
        build_test_index(
            tmp_path,
            [
                bubble_doc(_ANDES, "square eggs", content_id="1", content_raw="SQUARE EGGS!"),
                bubble_doc(_ANDES, "square chickens", content_id="2", content_raw="CHICKENS!"),
                bubble_doc(_HELMET, "a helmet", content_id="3", content_raw="A HELMET!"),
                bubble_doc(_ONE_PAGER, "old money", content_id="4", content_raw="OLD MONEY!"),
            ],
        )
        texts = gen._collect_title_texts(SearchEngine(tmp_path), {_ANDES, _HELMET})
        assert set(texts) == {_ANDES, _HELMET}
        assert sorted(texts[_ANDES].split()) == ["CHICKENS!", "EGGS!", "SQUARE"]
        assert texts[_HELMET] == "A HELMET!"

    def test_a_one_pager_in_the_index_is_no_document_of_an_era(self, tmp_path: Path) -> None:
        """Indexed under its own title, and still left out by the titles asked for."""
        build_test_index(
            tmp_path,
            [
                bubble_doc(_ANDES, "square eggs", content_id="1", content_raw="SQUARE EGGS!"),
                bubble_doc(_ONE_PAGER, "old money", content_id="2", content_raw="OLD MONEY!"),
            ],
        )
        allowed = gen._get_titles_in_year_range(1942, 1966)
        assert set(gen._collect_title_texts(SearchEngine(tmp_path), allowed)) == {_ANDES}

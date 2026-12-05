"""The generated articles there are, and the pages each one's ini file lists."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import article_pages
import pytest
from article_pages import ARTICLES, Article, article_named, article_page_names, page_numbers

if TYPE_CHECKING:
    from pathlib import Path

INI = "[info]\ntitle =\nsource_comic = FANTA_07\n\n[pages]\n266 = FRONT_MATTER\n260-262 = BODY\n"


class TestPageNumbers:
    def test_they_are_in_the_ini_s_order_with_a_range_opened_out(self) -> None:
        assert page_numbers(INI) == ["266", "260", "261", "262"]

    def test_a_number_keeps_the_zeros_it_is_written_with(self) -> None:
        assert page_numbers("[pages]\n008-010 = BODY\n") == ["008", "009", "010"]

    def test_a_key_that_is_no_page_is_left_out(self) -> None:
        assert page_numbers("[pages]\n268 = BODY\nsolo_pages = 268\n") == ["268"]


class TestTheArticlesThereAre:
    def test_one_is_found_by_its_name(self) -> None:
        assert article_named(ARTICLES[0].name) is ARTICLES[0]

    def test_a_name_that_is_no_article_s_says_which_there_are(self) -> None:
        with pytest.raises(KeyError, match=f"No such article: nope .*{ARTICLES[0].name}"):
            article_named("nope")

    @pytest.mark.parametrize("article", ARTICLES, ids=lambda article: article.name)
    def test_each_has_its_markdown_its_stylesheet_and_an_ini_that_lists_pages(
        self, article: Article
    ) -> None:
        assert article.md.is_file()
        assert article.css.is_file()
        assert article_page_names(article)

    def test_a_page_s_file_is_its_number_as_a_jpeg(self, tmp_path: Path) -> None:
        ini = tmp_path / "article.ini"
        ini.write_text(INI, encoding="utf-8")

        with patch.object(article_pages, "article_ini", return_value=ini):
            names = article_page_names(ARTICLES[0])

        assert names == ["266.jpg", "260.jpg", "261.jpg", "262.jpg"]

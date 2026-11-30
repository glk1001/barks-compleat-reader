# ruff: noqa: INP001, SLF001
"""How long the All search takes over one keystroke: the titles, tags and words for a text.

The All box asks each search on every keystroke, so this is paid once per key. The plan
(docs/plans/search-everything.md) budgets it at under 15 ms. The titles and tags are
the package's own; the words a synthetic list the size of the real index's (~23,000),
shaped as `test_word_matching_benchmark.py`'s is, so it runs without the data pack.
"""

from __future__ import annotations

import random
import string
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.comic_search import ComicSearch, clear_alpha_split_cache
from barks_fantagraphics.testing.fake_search import InMemoryFullTextSearch
from barks_reader.core.all_search import AllSearch

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_benchmark.fixture import BenchmarkFixture

WORD_COUNT = 23_000
BUDGET_SECS = 0.015


def _synthetic_words(count: int) -> list[str]:
    rng = random.Random(1947)  # fixed: the same list every run
    letters = string.ascii_lowercase
    words = set()
    while len(words) < count:
        word = "".join(rng.choice(letters) for _ in range(rng.randint(3, 11)))
        roll = rng.random()
        if roll < 0.06:  # noqa: PLR2004
            word = word.capitalize()
        elif roll < 0.07:  # noqa: PLR2004
            word = f"{word.capitalize()} {word[::-1].capitalize()}"
        words.add(word)
    return sorted(words)


@pytest.fixture(scope="module")
def all_search() -> Iterator[AllSearch]:
    clear_alpha_split_cache()  # the word list is cached by index directory
    comic_search = ComicSearch(Path("all-search-benchmark"))
    comic_search._full_text = InMemoryFullTextSearch(cleaned_terms=_synthetic_words(WORD_COUNT))
    search = AllSearch(comic_search)
    search.search("warm")  # the title, tag and word lists are built on first use
    yield search
    clear_alpha_split_cache()


# Three letters is the first length looked for inside every title, tag and word; "the"
# is in the most titles, and "gol" in titles, tags and words alike.
@pytest.mark.parametrize("text", ["gol", "the", "ing"])
def test_one_keystroke_benchmark(
    benchmark: BenchmarkFixture, all_search: AllSearch, text: str
) -> None:
    result = benchmark(all_search.search, text)
    assert result.sections
    assert benchmark.stats is not None
    assert benchmark.stats["median"] < BUDGET_SECS, "over the plan's 15 ms a keystroke"

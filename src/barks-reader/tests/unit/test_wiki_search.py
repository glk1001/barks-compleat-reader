"""The session's one wiki searcher: made once per bundle, none without one."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from barks_reader.core.wiki_search import WikiSearch
from okf_reader.core.search import BundleSearcher

BUNDLE = Path("/wiki")
OTHER_BUNDLE = Path("/other-wiki")


def test_the_same_bundle_gets_the_same_searcher() -> None:
    make = MagicMock(side_effect=lambda bundle: MagicMock(bundle=bundle))
    wiki = WikiSearch(lambda: BUNDLE, make)
    assert wiki.current() is wiki.searcher_for(BUNDLE)
    assert wiki.current() is wiki.current()
    make.assert_called_once_with(BUNDLE)


def test_a_changed_bundle_gets_a_new_searcher() -> None:
    bundle_in_use = [BUNDLE]
    wiki = WikiSearch(lambda: bundle_in_use[0], MagicMock(side_effect=lambda b: MagicMock(b=b)))
    first = wiki.current()
    bundle_in_use[0] = OTHER_BUNDLE
    second = wiki.current()
    assert first is not second
    assert second is wiki.searcher_for(OTHER_BUNDLE)


def test_no_bundle_set_has_no_searcher() -> None:
    make = MagicMock()
    assert WikiSearch(lambda: None, make).current() is None
    make.assert_not_called()


def test_the_searcher_is_the_wiki_s_own_by_default(tmp_path: Path) -> None:
    searcher = WikiSearch(lambda: tmp_path).current()
    assert isinstance(searcher, BundleSearcher)
    assert searcher.is_ready is False, "made, not built: the index is built on demand"


def test_the_bundle_in_use_is_the_settings_now() -> None:
    bundle_in_use: list[Path | None] = [BUNDLE]
    wiki = WikiSearch(lambda: bundle_in_use[0])
    assert wiki.bundle_in_use() == BUNDLE
    bundle_in_use[0] = None
    assert wiki.bundle_in_use() is None

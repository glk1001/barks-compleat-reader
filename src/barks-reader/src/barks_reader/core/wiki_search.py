"""The session's one wiki search index, shared by the Wiki Reader and the All search.

Kivy-free. The index is a walk of every wiki page and held in memory once built, so
the app keeps one for the bundle in use, not one per screen that searches the wiki
(docs/plans/search-everything.md). The bundle is the `wiki_bundle_dir` setting's,
read afresh on each ask: a changed setting gets a new searcher, and none is made
while no bundle is set.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from okf_reader.core.search import BundleSearcher

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class WikiSearch:
    """Hand out the one `BundleSearcher` for the wiki bundle in use.

    Args:
        bundle_dir: The bundle in use now, or None when none is set
            (`ReaderSettings.wiki_bundle_dir`).
        make_searcher: Makes a searcher over a bundle; a test's stand-in, else
            `BundleSearcher`.

    """

    def __init__(
        self,
        bundle_dir: Callable[[], Path | None],
        make_searcher: Callable[[Path], BundleSearcher] = BundleSearcher,
    ) -> None:
        self._bundle_dir = bundle_dir
        self._make_searcher = make_searcher
        self._bundle: Path | None = None
        self._searcher: BundleSearcher | None = None

    def searcher_for(self, bundle: Path) -> BundleSearcher:
        """Return the searcher over `bundle`: the one already made, unless the bundle changed.

        A searcher for another bundle is let go, its index with it.

        Args:
            bundle: The wiki bundle to search.

        Returns:
            Its searcher, the same one each time it is asked for.

        """
        if self._searcher is None or bundle != self._bundle:
            self._searcher = self._make_searcher(bundle)
            self._bundle = bundle
        return self._searcher

    def bundle_in_use(self) -> Path | None:
        """Return the wiki bundle the settings name now, or None when none is set."""
        return self._bundle_dir()

    def current(self) -> BundleSearcher | None:
        """Return the searcher over the bundle in use now, or None when none is set."""
        bundle = self._bundle_dir()
        if bundle is None:
            return None
        return self.searcher_for(bundle)

"""Unit tests for the kivy-free wiki integration providers (barks_reader.core.wiki_integration).

These pin the CLAUDE.md wiki title convention as code: slug derivation, the
display-title -> canonical-title join, the story-page gate, the reverse join to
a wiki page path, and the table decoration from our own is_barks_title.
"""

from __future__ import annotations

import hashlib
import re
import zipfile
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO
from barks_reader.core import wiki_integration
from barks_reader.core.reader_consts_and_types import (
    ACTION_BAR_BG_COLOR,
    ACTION_BAR_SEPARATOR_COLOR,
    RAW_ACTION_BAR_ICON_WIDTH,
    RAW_ACTION_BAR_SIZE_Y,
    RAW_QUIT_FENCE_WIDTH,
)
from barks_reader.core.reader_file_paths import ALL_TYPES
from barks_reader.core.reader_formatter import escape_kivy_markup, get_action_bar_title
from barks_reader.core.reader_palette import color_to_markup_hex, theme
from barks_reader.core.wiki_integration import (
    SERIES_TO_STORY_DIRS,
    WIKI_TITLE,
    BarksPanelsImageProvider,
    BarksTableRewriter,
    canonical_title,
    migrate_wiki_session,
    story_page_title,
    story_pages_of,
    story_slug,
    title_can_have_wiki_page,
    tree_navigable_title,
    wiki_page_display_title,
    wiki_page_for_title,
    wiki_session_path,
    wiki_theme_spec,
    wiki_top_bar_spec,
)
from hypothesis import given
from hypothesis import strategies as st
from okf_reader.core.backgrounds import PageBackground
from okf_reader.core.theme import ViewerThemeSpec

if TYPE_CHECKING:
    from pathlib import Path


class TestStorySlug:
    def test_apostrophes_dropped_not_hyphenated(self) -> None:
        """Map "You Can't Guess!" -> you-cant-guess (apostrophe removed, not a hyphen)."""
        assert story_slug("You Can't Guess!") == "you-cant-guess"

    def test_curly_apostrophe_dropped(self) -> None:
        """A typographic apostrophe (U+2019) behaves like a straight one."""
        title = f"Ten Cents{chr(0x2019)} Worth of Trouble"
        assert story_slug(title) == "ten-cents-worth-of-trouble"

    def test_curly_apostrophe_dropped_mid_word(self) -> None:
        """Word-internal is where dropping and hyphenating actually differ.

        After a trailing apostrophe the following space collapses the hyphen
        anyway, so "Ten Cents' Worth" cannot tell the two apart — "Don't" can.
        """
        assert story_slug(f"Don{chr(0x2019)}t Give Up") == "dont-give-up"
        assert story_slug("Don't Give Up") == "dont-give-up"

    def test_non_alphanumerics_collapse_to_single_hyphen(self) -> None:
        """Quotes and spaces become one hyphen; leading/trailing hyphens stripped."""
        assert story_slug('Adventure "Down Under"') == "adventure-down-under"
        assert story_slug("Ten-Dollar Dither") == "ten-dollar-dither"


# Property-based checks: invariants the slug must hold for *any* title string, not
# just the hand-picked examples above. Hypothesis searches for counter-examples
# (unicode, control chars, empty, all-punctuation, ...).
#
# These live at module level, deliberately *not* as methods of TestStorySlug: mutmut
# calls pytest.main() many times in one process, and a class-scoped @given sees a
# fresh test-class instance each time, tripping HealthCheck.differing_executors from
# the second run on — which aborts the whole mutation run. Module-level @given has no
# `self`, so the check can never fire. Keep future property tests module-level too.


@given(st.text())
def test_slug_output_is_always_slug_safe(title: str) -> None:
    """The slug only ever contains lowercase ASCII letters, digits, and hyphens."""
    assert re.fullmatch(r"[a-z0-9-]*", story_slug(title)) is not None


@given(st.text())
def test_slug_hyphens_are_collapsed_and_trimmed(title: str) -> None:
    """No run of hyphens survives, and none cling to either end."""
    slug = story_slug(title)
    assert "--" not in slug
    assert slug == slug.strip("-")


@given(st.text())
def test_slug_is_idempotent(title: str) -> None:
    """Re-slugging an already-slugged title is a no-op — a stable join key."""
    slug = story_slug(title)
    assert story_slug(slug) == slug


class TestCanonicalTitle:
    def test_exact_canonical_form(self) -> None:
        """A canonical title string maps straight to its enum."""
        assert canonical_title("Lost in the Andes!") == Titles.LOST_IN_THE_ANDES
        assert canonical_title("No Such Story Ever") is None

    def test_quoted_display_form_tolerated(self) -> None:
        """Straight or curly double quotes in a display form are stripped for the join."""
        canonical = ENUM_TO_STR_TITLE[Titles.ADVENTURE_DOWN_UNDER]
        quoted = canonical.replace("Down Under", '"Down Under"')
        assert canonical_title(quoted) == Titles.ADVENTURE_DOWN_UNDER
        curly = canonical.replace("Down Under", "“Down Under”")
        assert canonical_title(curly) == Titles.ADVENTURE_DOWN_UNDER

    def test_a_curly_apostrophe_reads_as_straight(self) -> None:
        """The slug drops either apostrophe, so the title join takes either too."""
        curly = "The Rabbit\u2019s Foot"

        assert canonical_title(curly) == Titles.RABBITS_FOOT_THE
        assert story_slug(curly) == story_slug("The Rabbit's Foot")

    def test_a_curly_apostrophe_page_is_a_story_page(self, tmp_path: Path) -> None:
        page = tmp_path / "okf" / "concept" / "stories" / "misc" / "x.md"

        assert story_page_title({"title": "The Rabbit\u2019s Foot"}, page) == (
            Titles.RABBITS_FOOT_THE
        )


class TestStoryPageTitle:
    def test_story_page_maps_to_enum(self, tmp_path: Path) -> None:
        """A concept/stories page with a canonical frontmatter title is a story page."""
        page = tmp_path / "okf" / "concept" / "stories" / "comics-and-stories" / "x.md"
        fm = {"title": "Lost in the Andes!"}
        assert story_page_title(fm, page) == Titles.LOST_IN_THE_ANDES

    def test_non_story_location_is_none(self, tmp_path: Path) -> None:
        """The same frontmatter outside concept/stories/ is not a story page."""
        page = tmp_path / "okf" / "reference" / "x.md"
        assert story_page_title({"title": "Lost in the Andes!"}, page) is None

    def test_unknown_or_missing_title_is_none(self, tmp_path: Path) -> None:
        """A non-canonical or absent frontmatter title never matches."""
        page = tmp_path / "okf" / "concept" / "stories" / "misc" / "x.md"
        assert story_page_title({"title": "Not a Barks Story"}, page) is None
        assert story_page_title({}, page) is None

    def test_canonical_title_without_a_fantagraphics_entry_is_none(self, tmp_path: Path) -> None:
        """Both halves of the gate matter: a real Titles member can still miss.

        Most of the Titles enum (192 of them) is outside the Fantagraphics
        collection — those have no comic to open and no backgrounds to draw
        from, so they are not story pages either.
        """
        outside = next(t for t in Titles if t not in ALL_FANTA_COMIC_BOOK_INFO)
        title_str = ENUM_TO_STR_TITLE[outside]
        assert canonical_title(title_str) is outside  # a real canonical title...
        page = tmp_path / "okf" / "concept" / "stories" / "misc" / "x.md"
        assert story_page_title({"title": title_str}, page) is None  # ...still gated out


class TestStoryPageTitleExtras:
    def test_extras_title_is_still_a_story_page(self, tmp_path: Path) -> None:
        """An Extras title (in ALL_FANTA_COMIC_BOOK_INFO) still passes the plain gate."""
        page = tmp_path / "okf" / "concept" / "stories" / "one-pagers" / "x.md"
        assert story_page_title({"title": "All One-Pagers"}, page) == Titles.ALL_ONE_PAGERS


class TestTreeNavigableTitle:
    def test_non_extras_title_is_navigable(self, tmp_path: Path) -> None:
        """A regular story title keeps its tree position, so it passes."""
        page = tmp_path / "okf" / "concept" / "stories" / "comics-and-stories" / "x.md"
        assert (
            tree_navigable_title({"title": "Lost in the Andes!"}, page) == Titles.LOST_IN_THE_ANDES
        )

    def test_extras_title_is_excluded(self, tmp_path: Path) -> None:
        """An Extras title has no chronological tree position, so it is gated out."""
        page = tmp_path / "okf" / "concept" / "stories" / "one-pagers" / "x.md"
        # story_page_title accepts it, tree_navigable_title must not.
        assert story_page_title({"title": "All One-Pagers"}, page) == Titles.ALL_ONE_PAGERS
        assert tree_navigable_title({"title": "All One-Pagers"}, page) is None

    def test_non_story_page_is_none(self, tmp_path: Path) -> None:
        """A page outside concept/stories/ is never tree-navigable."""
        page = tmp_path / "okf" / "reference" / "x.md"
        assert tree_navigable_title({"title": "Lost in the Andes!"}, page) is None


class TestTitleCanHaveWikiPage:
    def test_true_for_series_with_story_dir(self) -> None:
        """A title whose series has a story directory can have a wiki page location."""
        assert title_can_have_wiki_page(Titles.LOST_IN_THE_ANDES) is True

    def test_false_for_extras_series(self) -> None:
        """An Extras title has no story directory, so no page location can exist."""
        assert title_can_have_wiki_page(Titles.ALL_ONE_PAGERS) is False


class TestWikiPageForTitle:
    def test_reverse_join_finds_written_page(self, tmp_path: Path) -> None:
        """A written story page is found via series dir + canonical slug."""
        slug_dir = tmp_path / "concept" / "stories" / "donald-duck-adventures"
        slug_dir.mkdir(parents=True)
        page = slug_dir / "lost-in-the-andes.md"
        page.write_text("---\ntype: story\n---\nX", encoding="utf-8")
        assert wiki_page_for_title(tmp_path, Titles.LOST_IN_THE_ANDES) == page

    def test_unwritten_page_is_none(self, tmp_path: Path) -> None:
        """A known title whose wiki page does not exist yet yields None."""
        assert wiki_page_for_title(tmp_path, Titles.LOST_IN_THE_ANDES) is None

    def test_a_title_outside_the_collection_has_no_page(self, tmp_path: Path) -> None:
        outside = next(t for t in Titles if t not in ALL_FANTA_COMIC_BOOK_INFO)

        assert wiki_page_for_title(tmp_path, outside) is None

    def test_a_series_with_no_story_pages_has_no_page(self, tmp_path: Path) -> None:
        """Covers and Extras have no directory under concept/stories."""
        cover = Titles.FOUR_COLOR_189_COVER
        assert ALL_FANTA_COMIC_BOOK_INFO[cover].series_name not in SERIES_TO_STORY_DIRS
        for story_dir in {d for dirs in SERIES_TO_STORY_DIRS.values() for d in dirs}:
            page = (
                tmp_path
                / "concept"
                / "stories"
                / story_dir
                / f"{story_slug(ENUM_TO_STR_TITLE[cover])}.md"
            )
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text("x", encoding="utf-8")

        assert wiki_page_for_title(tmp_path, cover) is None

    def test_gyro_title_found_in_fallback_misc_dir(self, tmp_path: Path) -> None:
        """A Gyro title filed under the second candidate dir ("misc") is still found."""
        # Gyro Gearloose story dirs are ("gyro-gearloose-stories", "misc"); the
        # page lives only in the fallback dir, so the first candidate misses.
        slug = story_slug(ENUM_TO_STR_TITLE[Titles.TRAPPED_LIGHTNING])
        fallback_dir = tmp_path / "concept" / "stories" / "misc"
        fallback_dir.mkdir(parents=True)
        page = fallback_dir / f"{slug}.md"
        page.write_text("X", encoding="utf-8")
        assert wiki_page_for_title(tmp_path, Titles.TRAPPED_LIGHTNING) == page


class TestStoryPagesOf:
    def test_the_pages_written_of_the_titles(self, tmp_path: Path) -> None:
        slug_dir = tmp_path / "concept" / "stories" / "donald-duck-adventures"
        slug_dir.mkdir(parents=True)
        page = slug_dir / "lost-in-the-andes.md"
        page.write_text("x", encoding="utf-8")
        titles = [Titles.LOST_IN_THE_ANDES, Titles.TRAPPED_LIGHTNING]  # the second unwritten
        assert story_pages_of(tmp_path, titles) == {page}

    def test_no_titles_no_pages(self, tmp_path: Path) -> None:
        assert story_pages_of(tmp_path, []) == set()


class TestWikiPageDisplayTitle:
    def test_a_title_barks_gave_is_shown_as_it_is(self, tmp_path: Path) -> None:
        page = tmp_path / "concept" / "stories" / "donald-duck-adventures" / "x.md"
        assert wiki_page_display_title("Lost in the Andes!", page) == "Lost in the Andes!"

    def test_a_title_barks_did_not_give_is_in_parentheses(self, tmp_path: Path) -> None:
        page = tmp_path / "concept" / "stories" / "gyro-gearloose-stories" / "x.md"
        assert wiki_page_display_title("Gyro Goes for a Dip", page) == "(Gyro Goes for a Dip)"

    def test_a_page_that_is_no_story_s_keeps_its_title(self, tmp_path: Path) -> None:
        """Not under concept/stories: a character's page named like a story is no story."""
        page = tmp_path / "concept" / "characters" / "x.md"
        assert wiki_page_display_title("Gyro Goes for a Dip", page) == "Gyro Goes for a Dip"


class TestWikiSessionPath:
    def test_name_is_keyed_by_bundle_digest(self, tmp_path: Path) -> None:
        """The session filename embeds a stable digest of the resolved bundle path."""
        app_data = tmp_path / "app"
        bundle = tmp_path / "okf-bundle"
        session = wiki_session_path(app_data, bundle)
        digest = hashlib.sha256(str(bundle.resolve()).encode("utf-8")).hexdigest()[:12]
        # The whole name, so the digest length is pinned too: a longer slice
        # would still start with the right characters.
        assert session == app_data / f"okf-reader-session-{digest}.json"
        # Stable across calls for the same bundle.
        assert wiki_session_path(app_data, bundle) == session

    def test_digest_is_of_the_resolved_path(self, tmp_path: Path) -> None:
        """Two spellings of one bundle path share a session file."""
        app_data = tmp_path / "app"
        bundle = tmp_path / "okf-bundle"
        bundle.mkdir()
        indirect = tmp_path / "sub" / ".." / "okf-bundle"
        assert wiki_session_path(app_data, indirect) == wiki_session_path(app_data, bundle)

    def test_different_bundles_get_different_session_files(self, tmp_path: Path) -> None:
        """Opening a different bundle can never clobber another bundle's resume point."""
        app_data = tmp_path / "app"
        one = wiki_session_path(app_data, tmp_path / "bundle-a")
        two = wiki_session_path(app_data, tmp_path / "bundle-b")
        assert one != two


class TestBarksTableRewriter:
    def test_non_barks_set_is_built_from_our_own_title_info(self) -> None:
        """Both the plain and the kivy-escaped spelling of every non-Barks title.

        Cells reach `rewrite` already escaped by okf_reader's renderer, so the
        set has to hold that form too. Today no non-Barks title contains `&[]`,
        so the escaped spelling is a duplicate — asserting the whole set is what
        keeps that line honest if one ever does.
        """
        rewriter = BarksTableRewriter()
        expected = set()
        for cbi in BARKS_TITLE_INFO:
            if not cbi.is_barks_title:
                expected.add(cbi.get_title_str())
                expected.add(escape_kivy_markup(cbi.get_title_str()))
        assert rewriter._non_barks_titles == expected  # noqa: SLF001

    def test_non_barks_title_parenthesized(self) -> None:
        """A non-Barks title in a Title column gains parentheses; Barks titles don't."""
        rewriter = BarksTableRewriter()
        non_barks = next(c.get_title_str() for c in BARKS_TITLE_INFO if not c.is_barks_title)
        header, body = rewriter.rewrite(
            ["Title", "Date"], [[non_barks, "1944-06"], ["Lost in the Andes!", "1948-12"]]
        )
        assert header == ["Title", "Date"]
        assert body[0][0] == f"({non_barks})"
        assert body[1][0] == "Lost in the Andes!"

    def test_barks_flag_column_dropped_and_header_renamed(self) -> None:
        """The redundant "Barks?" column is dropped; "Issue date" renames to "Date"."""
        rewriter = BarksTableRewriter()
        header, body = rewriter.rewrite(
            ["Title", "Barks?", "Issue date"], [["Story A", "yes", "1944-06"]]
        )
        assert header == ["Title", "Date"]
        assert body == [["Story A", "1944-06"]]

    def test_a_table_with_no_title_column_keeps_its_cells(self) -> None:
        rewriter = BarksTableRewriter()
        non_barks = next(c.get_title_str() for c in BARKS_TITLE_INFO if not c.is_barks_title)

        header, body = rewriter.rewrite(["Name", "Barks?"], [[non_barks, "no"]])

        assert header == ["Name"]
        assert body == [[non_barks]]

    def test_wrap_widths_align_with_header(self) -> None:
        """Per-column wrap overrides align positionally; unknown columns get None."""
        rewriter = BarksTableRewriter()
        assert rewriter.wrap_widths(["Tag", "Story", "Title"]) == [20, 24, None]

    def test_wrap_widths_per_table_override_needs_full_header_match(self) -> None:
        """The "in Color" overview table narrows Series/Span/Wiki.

        Other tables with a "Series" column (covers, colorists) keep the
        default width.
        """
        rewriter = BarksTableRewriter()
        in_color_header = ["Series", "INDUCKS", "Issues", "Span", "Contents", "Wiki"]
        assert rewriter.wrap_widths(in_color_header) == [22, None, None, 10, None, 20]
        assert rewriter.wrap_widths(["Series", "Issue", "Date"]) == [None, None, None]


class TestBarksPanelsImageProvider:
    @staticmethod
    def _make_provider(*, encrypted: bool) -> tuple[BarksPanelsImageProvider, MagicMock]:
        settings = MagicMock()
        settings.file_paths.barks_panels_are_encrypted = encrypted
        selector = MagicMock()
        return BarksPanelsImageProvider(settings, selector), selector

    def test_zip_panel_decrypted_via_allow_listed_loader(self, tmp_path: Path) -> None:
        """A zip-member panel's decrypted file is handed on as it is, for Kivy to decode.

        The decrypt must go through panel_image_loader (the compiled decryptor's
        caller allow-list), with the encrypted flag taken from the file paths.
        """
        zip_file = tmp_path / "panels.zip"
        with zipfile.ZipFile(zip_file, "w") as zf:
            zf.writestr("Favourites/x.jpg", b"encrypted-bytes")
        panel = zipfile.Path(zip_file, "Favourites/x.jpg")

        provider, selector = self._make_provider(encrypted=True)
        selector.get_random_image.return_value.filename = panel

        page = tmp_path / "okf" / "reference" / "x.md"
        with patch.object(
            wiki_integration, "load_panel_bytes", return_value=b"jpeg-bytes"
        ) as mock_load:
            bg = provider.background_for({}, page)

        mock_load.assert_called_once_with(panel, encrypted_zip=True)
        assert bg == PageBackground(ext=".jpg", data=b"jpeg-bytes")

    def test_filesystem_panel_passed_through_by_path(self, tmp_path: Path) -> None:
        """A plain filesystem panel is handed to kivy by path, never decoded here."""
        panel = tmp_path / "panel.jpg"
        provider, selector = self._make_provider(encrypted=False)
        selector.get_random_image.return_value.filename = panel

        with patch.object(wiki_integration, "load_panel_bytes") as mock_load:
            bg = provider.background_for({}, tmp_path / "okf" / "reference" / "x.md")

        mock_load.assert_not_called()
        assert bg is not None
        assert bg.path == panel
        assert bg.ext == ".jpg"
        assert bg.data is None

    def test_story_page_selects_title_specific_panel(self, tmp_path: Path) -> None:
        """A story page draws from that title's own panels, across every panel type."""
        panel = tmp_path / "panel.png"
        provider, selector = self._make_provider(encrypted=False)
        selector.get_random_image_for_title.return_value = panel

        page = tmp_path / "okf" / "concept" / "stories" / "donald-duck-adventures" / "x.md"
        bg = provider.background_for({"title": "Lost in the Andes!"}, page)

        # The selector takes the *canonical string* title, not the enum, and is
        # asked for every panel directory — the only way to see either is the
        # call args, since the panel itself is just the mock's return value.
        selector.get_random_image_for_title.assert_called_once_with(
            ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES], ALL_TYPES
        )
        selector.get_random_image.assert_not_called()
        assert bg is not None
        assert bg.path == panel

    def test_non_story_page_draws_from_the_whole_collection(self, tmp_path: Path) -> None:
        """Any other page gets a random panel from every Fantagraphics title."""
        panel = tmp_path / "panel.png"
        provider, selector = self._make_provider(encrypted=False)
        selector.get_random_image.return_value.filename = panel

        provider.background_for({}, tmp_path / "okf" / "reference" / "x.md")

        selector.get_random_image.assert_called_once_with(list(ALL_FANTA_COMIC_BOOK_INFO.values()))
        selector.get_random_image_for_title.assert_not_called()

    def test_default_selector_is_built_over_the_settings_file_paths(self) -> None:
        """Standalone use (no selector passed) builds one from the reader settings.

        The embedded host passes its own selector so the wiki shares its
        no-repeat memory; the launcher relies on this branch instead.
        """
        settings = MagicMock()
        with (
            patch.object(wiki_integration, "ImageSelector") as mock_selector_cls,
            patch.object(wiki_integration, "ReaderFilePathsResolver") as mock_resolver_cls,
        ):
            provider = BarksPanelsImageProvider(settings)

        mock_resolver_cls.assert_called_once_with(settings.file_paths)
        mock_selector_cls.assert_called_once_with(mock_resolver_cls.return_value, settings)
        assert provider._selector is mock_selector_cls.return_value  # noqa: SLF001

    def test_supplied_selector_is_used_as_is(self) -> None:
        """Passing a selector must not build a second one."""
        selector = MagicMock()
        with patch.object(wiki_integration, "ImageSelector") as mock_selector_cls:
            provider = BarksPanelsImageProvider(MagicMock(), selector)

        mock_selector_cls.assert_not_called()
        assert provider._selector is selector  # noqa: SLF001

    def test_no_panel_found_is_none(self, tmp_path: Path) -> None:
        provider, selector = self._make_provider(encrypted=True)
        selector.get_random_image.return_value.filename = None

        assert provider.background_for({}, tmp_path / "okf" / "reference" / "x.md") is None


class TestWikiTopBarSpec:
    def test_routes_shared_action_bar_style(self, mock_font_manager: MagicMock) -> None:
        """The wiki bar's style single-sources from reader_consts_and_types.

        This is the anti-drift guard: the okf viewer renders whatever the spec
        carries, so these fields must be exactly the shared kv-bar constants.
        """
        spec = wiki_top_bar_spec(mock_font_manager, MagicMock())
        assert spec.title_color == theme().app_title
        assert spec.bg_color == ACTION_BAR_BG_COLOR
        assert spec.separator_color == ACTION_BAR_SEPARATOR_COLOR
        assert spec.icon_width == RAW_ACTION_BAR_ICON_WIDTH
        assert spec.quit_fence_width == RAW_QUIT_FENCE_WIDTH
        assert spec.height == RAW_ACTION_BAR_SIZE_Y

    def test_the_style_is_whatever_the_shared_constants_say(
        self, mock_font_manager: MagicMock
    ) -> None:
        """Passed on, not left to the viewer's own defaults, which match them today."""
        with (
            patch.object(wiki_integration, "ACTION_BAR_BG_COLOR", (0.5, 0.0, 0.0, 1)),
            patch.object(wiki_integration, "ACTION_BAR_SEPARATOR_COLOR", (0.0, 0.5, 0.0, 1)),
            patch.object(wiki_integration, "RAW_ACTION_BAR_ICON_WIDTH", 71),
            patch.object(wiki_integration, "RAW_QUIT_FENCE_WIDTH", 18),
        ):
            spec = wiki_top_bar_spec(mock_font_manager, MagicMock())
        assert spec.bg_color == (0.5, 0.0, 0.0, 1)
        assert spec.separator_color == (0.0, 0.5, 0.0, 1)
        assert spec.icon_width == 71  # noqa: PLR2004
        assert spec.quit_fence_width == 18  # noqa: PLR2004

    def test_title_is_the_wiki_name_in_the_carl_barks_font(
        self, mock_font_manager: MagicMock
    ) -> None:
        """The bar title is markup, not a plain string — same builder as the kv bars."""
        spec = wiki_top_bar_spec(mock_font_manager, MagicMock())
        assert spec.title_markup == get_action_bar_title(mock_font_manager, WIKI_TITLE)
        assert WIKI_TITLE in spec.title_markup

    def test_every_icon_comes_from_its_own_system_path(self, mock_font_manager: MagicMock) -> None:
        """Each icon slot is wired to the matching SystemFilePaths getter.

        Five same-shaped `Path | None` fields sitting next to each other is
        exactly where a transposition hides, and the viewer would just show the
        wrong picture.
        """
        sys_paths = MagicMock()
        spec = wiki_top_bar_spec(mock_font_manager, sys_paths)
        assert spec.icon_path is sys_paths.get_barks_reader_app_window_icon_path.return_value
        assert spec.back_icon_path is sys_paths.get_barks_reader_go_back_icon_file.return_value
        assert (
            spec.contrast_on_icon_path
            is sys_paths.get_barks_reader_contrast_on_icon_file.return_value
        )
        assert (
            spec.contrast_off_icon_path
            is sys_paths.get_barks_reader_contrast_off_icon_file.return_value
        )
        assert spec.close_icon_path is sys_paths.get_barks_reader_close_icon_file.return_value

    def test_on_close_is_routed_and_defaults_to_none(self, mock_font_manager: MagicMock) -> None:
        """The embedded screen's leave handler; the standalone launcher passes none."""
        on_close = MagicMock()
        assert wiki_top_bar_spec(mock_font_manager, MagicMock(), on_close).on_close is on_close
        assert wiki_top_bar_spec(mock_font_manager, MagicMock()).on_close is None


class TestWikiThemeSpec:
    def test_maps_active_palette_roles_onto_the_viewer(self) -> None:
        """The viewer spec single-sources from the app's active ReaderTheme.

        Anti-drift guard: the okf viewer renders whatever the spec carries, so
        these must be the reader_palette roles (not hardcoded okf defaults).
        """
        spec = wiki_theme_spec()
        title_hex = color_to_markup_hex(theme().text_title).lstrip("#")
        assert spec.selection == theme().accent_selection
        assert spec.title_text == theme().text_title
        assert spec.secondary_text == theme().text_secondary
        assert spec.row_stripe_even == theme().row_stripe_even
        assert spec.row_stripe_odd == theme().row_stripe_odd
        assert spec.focus_ring == theme().focus_ring
        assert spec.heading_hex == title_hex
        assert spec.title_hex == title_hex
        assert spec.crumb_hex == color_to_markup_hex(theme().text_secondary).lstrip("#")
        assert spec.icon_tint == theme().icon_tint
        assert spec.scrollbar == theme().scrollbar
        assert spec.scrollbar_inactive == theme().scrollbar_inactive

    def test_links_and_dir_text_stay_the_viewer_defaults(self) -> None:
        """Hyperlinks keep the recognizable blue; directory rows stay white."""
        default = ViewerThemeSpec()
        spec = wiki_theme_spec()
        assert spec.link_hex == default.link_hex
        assert spec.dir_text == default.dir_text

    def test_hex_fields_carry_no_leading_hash(self) -> None:
        """render_page bakes hex straight into markup with no leading '#'."""
        spec = wiki_theme_spec()
        assert not spec.heading_hex.startswith("#")
        assert not spec.title_hex.startswith("#")
        assert not spec.crumb_hex.startswith("#")


class TestMigrateWikiSession:
    """The one-time copy of a session file from beside the app data into the profile."""

    def test_copies_a_legacy_file_the_profile_lacks(self, tmp_path: Path) -> None:
        legacy_dir, profile_dir, bundle = tmp_path / "data", tmp_path / "profile", tmp_path / "okf"
        legacy_dir.mkdir()
        legacy = wiki_session_path(legacy_dir, bundle)
        legacy.write_text('{"page": "index.md"}')

        moved = migrate_wiki_session(legacy_dir, profile_dir, bundle)

        assert moved == wiki_session_path(profile_dir, bundle)
        assert moved.read_text() == '{"page": "index.md"}'
        assert legacy.is_file(), "copied, not moved: a throwaway profile must not take it away"

    def test_copies_into_a_profile_folder_that_already_exists(self, tmp_path: Path) -> None:
        """The usual case: the profile holds the settings already, only not the session."""
        legacy_dir, profile_dir, bundle = tmp_path / "data", tmp_path / "profile", tmp_path / "okf"
        legacy_dir.mkdir()
        profile_dir.mkdir()
        wiki_session_path(legacy_dir, bundle).write_text("old")

        assert migrate_wiki_session(legacy_dir, profile_dir, bundle) is not None
        assert wiki_session_path(profile_dir, bundle).read_text() == "old"

    def test_copies_into_a_profile_folder_not_made_yet(self, tmp_path: Path) -> None:
        """Every folder down to the profile is made, not only the last."""
        legacy_dir, bundle = tmp_path / "data", tmp_path / "okf"
        profile_dir = tmp_path / "config" / "profile"
        legacy_dir.mkdir()
        wiki_session_path(legacy_dir, bundle).write_text("old")

        assert migrate_wiki_session(legacy_dir, profile_dir, bundle) is not None
        assert wiki_session_path(profile_dir, bundle).read_text() == "old"

    def test_leaves_an_existing_profile_session_alone(self, tmp_path: Path) -> None:
        legacy_dir, profile_dir, bundle = tmp_path / "data", tmp_path / "profile", tmp_path / "okf"
        legacy_dir.mkdir()
        profile_dir.mkdir()
        wiki_session_path(legacy_dir, bundle).write_text("old")
        wiki_session_path(profile_dir, bundle).write_text("current")

        assert migrate_wiki_session(legacy_dir, profile_dir, bundle) is None
        assert wiki_session_path(profile_dir, bundle).read_text() == "current"

    def test_nothing_to_copy_is_a_no_op(self, tmp_path: Path) -> None:
        assert (
            migrate_wiki_session(tmp_path / "data", tmp_path / "profile", tmp_path / "okf") is None
        )
        assert not (tmp_path / "profile").exists()

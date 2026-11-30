# ruff: noqa: SLF001, PLR2004

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.keys import KEY_DOWN, KEY_ESCAPE, KEY_F, KEY_LEFT, set_alt_escape_key
from barks_reader.core.main_layout import MainLayoutMode, content_aspect_ratio
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO
from barks_reader.ui import wiki_reader
from barks_reader.ui.wiki_reader import WikiReaderScreen
from kivy.uix.screenmanager import Screen

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture
def wiki_screen() -> WikiReaderScreen:
    # Patch Screen.__init__ to avoid Kivy window creation/interaction.
    with patch.object(Screen, "__init__", autospec=True):
        return WikiReaderScreen(
            reader_settings=MagicMock(),
            font_manager=MagicMock(),
            image_selector=MagicMock(),
            profile_dir=Path("/profile"),
            wiki_search=MagicMock(),
            on_goto_title=MagicMock(),
            on_close_screen=MagicMock(),
        )


@pytest.fixture(autouse=True)
def mock_window() -> Iterator[MagicMock]:
    # The screen binds/unbinds the window's key handler on open/close; keep the
    # real Window singleton out of the unit tests.
    with patch.object(wiki_reader, "Window") as window:
        yield window


@pytest.fixture(autouse=True)
def mock_clock() -> Iterator[MagicMock]:
    # open_wiki schedules a deferred re-apply of the viewer sizing; keep the real
    # Kivy Clock out of the unit tests (the deferred call is asserted separately).
    with patch.object(wiki_reader, "Clock") as clock:
        yield clock


@pytest.fixture(autouse=True)
def mock_window_manager() -> Iterator[MagicMock]:
    # _apply_viewer_sizing asks WindowManager whether the window is fullscreen;
    # default to windowed so the real Window singleton is never touched. Tests
    # that exercise the fullscreen path flip is_fullscreen_now.return_value.
    with patch.object(wiki_reader, "WindowManager") as wm:
        wm.is_fullscreen_now.return_value = False
        yield wm


class TestWikiReaderScreenOpenWiki:
    BUNDLE = Path("/bundle")
    PAGE = Path("/bundle/concept/stories/donald-duck/lost-in-the-andes.md")

    def test_first_open_builds_viewer_with_start_page(self, wiki_screen: WikiReaderScreen) -> None:
        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True) as build_mock:
            wiki_screen.open_wiki(self.BUNDLE, self.PAGE)

        build_mock.assert_called_once_with(wiki_screen, self.BUNDLE, start_page=self.PAGE)

    def test_existing_viewer_resets_history_to_page(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._bundle = self.BUNDLE

        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True) as build_mock:
            wiki_screen.open_wiki(self.BUNDLE, self.PAGE)

        build_mock.assert_not_called()
        wiki_screen._viewer.reset_to.assert_called_once_with(self.PAGE)
        wiki_screen._viewer.show_page.assert_not_called()

    def test_existing_viewer_without_page_resets_history(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._bundle = self.BUNDLE

        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True) as build_mock:
            wiki_screen.open_wiki(self.BUNDLE)

        build_mock.assert_not_called()
        wiki_screen._viewer.reset_to.assert_called_once_with(None)

    def test_bundle_change_rebuilds_viewer_with_start_page(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._bundle = Path("/old-bundle")

        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True) as build_mock:
            wiki_screen.open_wiki(self.BUNDLE, self.PAGE)

        build_mock.assert_called_once_with(wiki_screen, self.BUNDLE, start_page=self.PAGE)

    def test_a_text_to_search_is_put_in_the_box_a_frame_on(
        self, wiki_screen: WikiReaderScreen, mock_clock: MagicMock
    ) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._bundle = self.BUNDLE

        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True):
            wiki_screen.open_wiki(self.BUNDLE, search_text="gyro")

        wiki_screen._viewer.search_for.assert_not_called()
        for call in mock_clock.schedule_once.call_args_list:
            call.args[0](0)
        wiki_screen._viewer.search_for.assert_called_once_with("gyro")

    def test_with_no_text_nothing_is_searched(
        self, wiki_screen: WikiReaderScreen, mock_clock: MagicMock
    ) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._bundle = self.BUNDLE

        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True):
            wiki_screen.open_wiki(self.BUNDLE)

        for call in mock_clock.schedule_once.call_args_list:
            call.args[0](0)
        wiki_screen._viewer.search_for.assert_not_called()


@pytest.fixture(autouse=True)
def _reset_alt_escape() -> Iterator[None]:
    # is_escape_key reads a module-global alt-Escape key; keep tests isolated.
    yield
    set_alt_escape_key(0)


def _idle_viewer() -> MagicMock:
    """Build a mock viewer with the search field unfocused (normal navigation).

    ``handle_key`` refuses by default (a bare MagicMock return would be truthy
    and swallow every key before the host's own back handling).
    """
    viewer = MagicMock()
    viewer.search_focused = False
    viewer.handle_key.return_value = False
    return viewer


class TestWikiReaderScreenKeyboard:
    def test_escape_is_owned_by_the_viewer_never_go_back(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        """Escape belongs to the viewer (search unwind / top-bar focus toggle).

        The host must not fall through to go_back even when handle_key refuses.
        """
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, KEY_ESCAPE, 0, "", [])

        assert consumed is False
        wiki_screen._viewer.handle_key.assert_called_once_with(KEY_ESCAPE, set())
        wiki_screen._viewer.go_back.assert_not_called()
        wiki_screen._viewer.escape_search.assert_not_called()

    def test_escape_consumed_by_viewer_reports_consumed(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        wiki_screen._viewer = _idle_viewer()
        wiki_screen._viewer.handle_key.return_value = True  # the viewer's Escape ladder took it

        consumed = wiki_screen._on_key_down(None, KEY_ESCAPE, 0, "", [])

        assert consumed is True
        wiki_screen._viewer.go_back.assert_not_called()

    def test_ctrl_f_focuses_search_and_consumes(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, KEY_F, 0, "", ["ctrl"])

        assert consumed is True
        wiki_screen._viewer.focus_search.assert_called_once_with()
        wiki_screen._viewer.go_back.assert_not_called()

    def test_f_without_ctrl_is_ignored(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, KEY_F, 0, "f", [])

        assert consumed is False
        wiki_screen._viewer.focus_search.assert_not_called()

    def test_alt_left_routes_to_go_back_and_consumes(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, KEY_LEFT, 0, "", ["alt"])

        assert consumed is True
        wiki_screen._viewer.go_back.assert_called_once_with()

    def test_left_without_alt_is_ignored(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, KEY_LEFT, 0, "", [])

        assert consumed is False
        wiki_screen._viewer.go_back.assert_not_called()

    def test_other_key_is_ignored(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, ord("a"), 0, "a", [])

        assert consumed is False
        wiki_screen._viewer.go_back.assert_not_called()

    def test_alt_escape_acts_as_escape_when_search_idle(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        """With the field unfocused, a configured alt-Escape letter is Escape."""
        set_alt_escape_key(ord("r"))
        wiki_screen._viewer = _idle_viewer()
        wiki_screen._viewer.handle_key.return_value = True

        consumed = wiki_screen._on_key_down(None, ord("r"), 0, "r", [])

        assert consumed is True
        wiki_screen._viewer.handle_key.assert_called_once_with(KEY_ESCAPE, set())
        wiki_screen._viewer.go_back.assert_not_called()

    def test_no_viewer_is_ignored(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = None

        assert wiki_screen._on_key_down(None, KEY_ESCAPE, 0, "", []) is False


class TestWikiReaderScreenKeyDelegation:
    """Navigation keys delegate to the viewer's handle_key before back handling."""

    def test_plain_key_delegates_and_consumes_when_viewer_takes_it(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        key_down = 274
        wiki_screen._viewer = _idle_viewer()
        wiki_screen._viewer.handle_key.return_value = True

        consumed = wiki_screen._on_key_down(None, key_down, 0, "", [])

        assert consumed is True
        wiki_screen._viewer.handle_key.assert_called_once_with(key_down, set())
        wiki_screen._viewer.go_back.assert_not_called()

    def test_escape_consumed_by_viewer_skips_back_handling(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        """E.g. an open footnote popup, an active search, the top-bar toggle."""
        wiki_screen._viewer = _idle_viewer()
        wiki_screen._viewer.handle_key.return_value = True

        consumed = wiki_screen._on_key_down(None, KEY_ESCAPE, 0, "", [])

        assert consumed is True
        wiki_screen._viewer.escape_search.assert_not_called()
        wiki_screen._viewer.go_back.assert_not_called()

    def test_alt_escape_letter_is_translated_before_delegation(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        set_alt_escape_key(ord("r"))
        wiki_screen._viewer = _idle_viewer()

        wiki_screen._on_key_down(None, ord("r"), 0, "r", [])

        wiki_screen._viewer.handle_key.assert_called_once_with(KEY_ESCAPE, set())

    def test_ctrl_f_is_not_delegated(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        wiki_screen._on_key_down(None, KEY_F, 0, "", ["ctrl"])

        wiki_screen._viewer.handle_key.assert_not_called()

    def test_while_typing_the_viewer_refuses_a_letter_for_the_field(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        """The viewer sees the key (Down would leave the box) and refuses it, so it types."""
        wiki_screen._viewer = _idle_viewer()
        wiki_screen._viewer.search_focused = True

        consumed = wiki_screen._on_key_down(None, ord("a"), 0, "a", [])

        assert consumed is False
        wiki_screen._viewer.handle_key.assert_called_once_with(ord("a"), set())

    def test_while_typing_down_goes_to_the_viewer(self, wiki_screen: WikiReaderScreen) -> None:
        """Down is the remote's way out of the box, which the viewer takes."""
        wiki_screen._viewer = _idle_viewer()
        wiki_screen._viewer.search_focused = True
        wiki_screen._viewer.handle_key.return_value = True

        assert wiki_screen._on_key_down(None, KEY_DOWN, 0, "", []) is True
        wiki_screen._viewer.handle_key.assert_called_once_with(KEY_DOWN, set())

    def test_alt_left_falls_through_to_go_back(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = _idle_viewer()

        consumed = wiki_screen._on_key_down(None, KEY_LEFT, 0, "", ["alt"])

        assert consumed is True
        wiki_screen._viewer.handle_key.assert_called_once_with(KEY_LEFT, {"alt"})
        wiki_screen._viewer.go_back.assert_called_once_with()


class TestWikiReaderScreenKeyboardWhileTyping:
    """While the search field owns the keyboard, keystrokes must reach it."""

    def test_alt_escape_letter_passes_through(self, wiki_screen: WikiReaderScreen) -> None:
        """The configured alt-Escape letter (e.g. 'r') types instead of navigating."""
        set_alt_escape_key(ord("r"))
        wiki_screen._viewer = MagicMock()
        wiki_screen._viewer.search_focused = True
        wiki_screen._viewer.handle_key.return_value = False  # refused, as the real one does

        consumed = wiki_screen._on_key_down(None, ord("r"), 0, "r", [])

        assert consumed is False
        wiki_screen._viewer.escape_search.assert_not_called()
        wiki_screen._viewer.go_back.assert_not_called()

    def test_plain_letter_passes_through(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._viewer.search_focused = True
        wiki_screen._viewer.handle_key.return_value = False  # refused, as the real one does

        consumed = wiki_screen._on_key_down(None, ord("a"), 0, "a", [])

        assert consumed is False
        wiki_screen._viewer.go_back.assert_not_called()

    def test_alt_left_passes_through_while_typing(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._viewer.search_focused = True
        wiki_screen._viewer.handle_key.return_value = False  # refused, as the real one does

        consumed = wiki_screen._on_key_down(None, KEY_LEFT, 0, "", ["alt"])

        assert consumed is False
        wiki_screen._viewer.go_back.assert_not_called()

    def test_real_escape_backs_out_of_search(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._viewer.search_focused = True
        wiki_screen._viewer.handle_key.return_value = False  # refused, as the real one does

        consumed = wiki_screen._on_key_down(None, KEY_ESCAPE, 0, "", [])

        assert consumed is True
        wiki_screen._viewer.escape_search.assert_called_once_with()
        wiki_screen._viewer.go_back.assert_not_called()

    def test_ctrl_f_still_focuses_while_typing(self, wiki_screen: WikiReaderScreen) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen._viewer.search_focused = True
        wiki_screen._viewer.handle_key.return_value = False  # refused, as the real one does

        consumed = wiki_screen._on_key_down(None, KEY_F, 0, "", ["ctrl"])

        assert consumed is True
        wiki_screen._viewer.focus_search.assert_called_once_with()


class TestWikiReaderScreenKeyBinding:
    BUNDLE = Path("/bundle")

    def test_open_binds_handlers(
        self, wiki_screen: WikiReaderScreen, mock_window: MagicMock
    ) -> None:
        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True):
            wiki_screen.open_wiki(self.BUNDLE)

        mock_window.bind.assert_called_once_with(
            on_key_down=wiki_screen._on_key_down, on_resize=wiki_screen._apply_viewer_sizing
        )
        # Unbind first, so a re-open without an intervening close can't double-bind.
        mock_window.unbind.assert_called_once_with(
            on_key_down=wiki_screen._on_key_down, on_resize=wiki_screen._apply_viewer_sizing
        )

    def test_open_applies_viewer_sizing_immediately(
        self, wiki_screen: WikiReaderScreen, mock_clock: MagicMock
    ) -> None:
        with (
            patch.object(WikiReaderScreen, "_build_viewer", autospec=True),
            patch.object(WikiReaderScreen, "_apply_viewer_sizing", autospec=True) as apply_mock,
        ):
            wiki_screen.open_wiki(self.BUNDLE)

        # Applied immediately (no flash of an unsized viewer), and a deferred
        # re-apply is scheduled for after the layout settles (test_open_defers_a_re_apply),
        # beside the search index's start.
        apply_mock.assert_called_once_with(wiki_screen)
        assert mock_clock.schedule_once.call_count == 2

    def test_open_defers_a_re_apply(
        self, wiki_screen: WikiReaderScreen, mock_clock: MagicMock
    ) -> None:
        # Not patching _apply_viewer_sizing here, so the real bound method is what
        # gets scheduled — re-pinning the strip against settled fullscreen geometry
        # when the open-time layout was still transient.
        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True):
            wiki_screen.open_wiki(self.BUNDLE)

        mock_clock.schedule_once.assert_any_call(wiki_screen._apply_viewer_sizing)

    def test_open_starts_the_search_index_a_frame_on(
        self, wiki_screen: WikiReaderScreen, mock_clock: MagicMock
    ) -> None:
        """Begun at a tap on the search box, the build was still going when typed into."""
        viewer = MagicMock()
        wiki_screen._viewer = viewer
        wiki_screen._bundle = self.BUNDLE
        wiki_screen.open_wiki(self.BUNDLE)

        viewer.warm_search.assert_not_called()  # not before the landing page draws
        deferred = [call.args[0] for call in mock_clock.schedule_once.call_args_list]
        for callback in deferred:
            if callback != wiki_screen._apply_viewer_sizing:
                callback(0)
        viewer.warm_search.assert_called_once_with()

    def test_close_unbinds_handlers(
        self, wiki_screen: WikiReaderScreen, mock_window: MagicMock
    ) -> None:
        wiki_screen.close()

        mock_window.unbind.assert_called_once_with(
            on_key_down=wiki_screen._on_key_down, on_resize=wiki_screen._apply_viewer_sizing
        )
        wiki_screen._on_close_screen.assert_called_once_with()

    def test_close_does_not_change_window_mode(
        self, wiki_screen: WikiReaderScreen, mock_window_manager: MagicMock
    ) -> None:
        # Decision: the wiki inherits the caller's window mode and never toggles
        # it — close only unbinds handlers and saves the session.
        wiki_screen.close()

        mock_window_manager.goto_fullscreen_mode.assert_not_called()
        mock_window_manager.goto_windowed_mode.assert_not_called()


class TestGotoTitleAction:
    PAGE = Path("/bundle/stories/attic-antics.md")

    def test_a_story_page_offers_goto_title_and_running_it_goes_there(self) -> None:
        goto_title = MagicMock()
        icon = Path("/icons/goto.png")
        provider = wiki_reader._GotoTitleActionProvider(goto_title, icon)
        frontmatter = {"title": "Attic Antics"}

        with patch.object(
            wiki_reader, "tree_navigable_title", return_value=Titles.ATTIC_ANTICS
        ) as gate:
            action = provider.action_for(frontmatter, self.PAGE)

        gate.assert_called_once_with(frontmatter, self.PAGE)
        assert action is not None
        assert (action.label, action.icon_path) == ("Goto Title", icon)
        goto_title.assert_not_called()
        action.run()
        goto_title.assert_called_once_with(Titles.ATTIC_ANTICS)

    def test_a_page_with_no_place_in_the_tree_offers_nothing(self) -> None:
        provider = wiki_reader._GotoTitleActionProvider(MagicMock())

        with patch.object(wiki_reader, "tree_navigable_title", return_value=None):
            assert provider.action_for({}, self.PAGE) is None


class TestWikiReaderScreenBuildViewer:
    BUNDLE = Path("/bundle")

    def test_build_viewer_passes_close_as_on_exit(self, wiki_screen: WikiReaderScreen) -> None:
        with (
            patch.object(wiki_reader, "OKFViewer") as viewer_cls,
            patch.object(wiki_reader, "wiki_top_bar_spec"),
            patch.object(wiki_reader, "wiki_session_path"),
            patch.object(wiki_reader, "BarksPanelsImageProvider"),
            patch.object(wiki_reader, "BarksTableRewriter"),
            patch.object(wiki_screen, "add_widget"),
        ):
            wiki_screen._build_viewer(self.BUNDLE)

        assert viewer_cls.call_args.kwargs["on_exit"] == wiki_screen.close

    def test_the_viewer_searches_with_the_session_s_shared_index(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        """The All search warms and queries the same index, so it is built once."""
        with (
            patch.object(wiki_reader, "OKFViewer") as viewer_cls,
            patch.object(wiki_reader, "wiki_top_bar_spec"),
            patch.object(wiki_reader, "wiki_session_path"),
            patch.object(wiki_reader, "BarksPanelsImageProvider"),
            patch.object(wiki_reader, "BarksTableRewriter"),
            patch.object(wiki_screen, "add_widget"),
        ):
            wiki_screen._build_viewer(self.BUNDLE)

        shared = wiki_screen._wiki_search
        assert isinstance(shared, MagicMock)
        shared.searcher_for.assert_called_once_with(self.BUNDLE)
        assert viewer_cls.call_args.kwargs["search_provider"] is shared.searcher_for.return_value

    @pytest.mark.parametrize(
        ("layout", "contrast"), [(MainLayoutMode.SPREAD, True), (MainLayoutMode.SINGLE, False)]
    )
    def test_the_viewer_starts_with_the_layouts_contrast(
        self, wiki_screen: WikiReaderScreen, layout: MainLayoutMode, contrast: bool
    ) -> None:
        wiki_screen.layout_mode = layout.value
        with (
            patch.object(wiki_reader, "OKFViewer") as viewer_cls,
            patch.object(wiki_reader, "wiki_top_bar_spec"),
            patch.object(wiki_reader, "wiki_session_path"),
            patch.object(wiki_reader, "BarksPanelsImageProvider"),
            patch.object(wiki_reader, "BarksTableRewriter"),
            patch.object(wiki_screen, "add_widget"),
        ):
            wiki_screen._build_viewer(self.BUNDLE)

        viewer_cls.return_value.set_contrast.assert_called_once_with(contrast)

    def test_a_rebuild_saves_the_outgoing_viewers_place_and_replaces_it(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        """Switching bundles keeps the old bundle's resume point, and one viewer on screen."""
        outgoing = MagicMock()
        wiki_screen._viewer = outgoing
        with (
            patch.object(wiki_reader, "OKFViewer") as viewer_cls,
            patch.object(wiki_reader, "wiki_top_bar_spec"),
            patch.object(wiki_reader, "wiki_session_path"),
            patch.object(wiki_reader, "BarksPanelsImageProvider"),
            patch.object(wiki_reader, "BarksTableRewriter"),
            patch.object(wiki_screen, "add_widget") as add_widget,
            patch.object(wiki_screen, "remove_widget") as remove_widget,
        ):
            wiki_screen._build_viewer(self.BUNDLE)

        outgoing.save_session.assert_called_once_with()
        remove_widget.assert_called_once_with(outgoing)
        add_widget.assert_called_once_with(viewer_cls.return_value)
        assert wiki_screen._viewer is viewer_cls.return_value

    def test_a_new_bundle_whose_viewer_fails_to_build_leaves_the_old_one_on_show(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        # Taken off before the new one was built, the old viewer was gone while the
        # screen still held it: opening its bundle again showed nothing.
        outgoing = MagicMock()
        old_bundle = Path("/old-bundle")
        wiki_screen._viewer = outgoing
        wiki_screen._bundle = old_bundle
        with (
            patch.object(wiki_reader, "OKFViewer", side_effect=ValueError("bad bundle")),
            patch.object(wiki_reader, "wiki_top_bar_spec"),
            patch.object(wiki_reader, "wiki_session_path"),
            patch.object(wiki_reader, "BarksPanelsImageProvider"),
            patch.object(wiki_reader, "BarksTableRewriter"),
            patch.object(wiki_screen, "add_widget") as add_widget,
            patch.object(wiki_screen, "remove_widget") as remove_widget,
            pytest.raises(ValueError, match="bad bundle"),
        ):
            wiki_screen._build_viewer(self.BUNDLE)

        remove_widget.assert_not_called()
        add_widget.assert_not_called()
        assert wiki_screen._viewer is outgoing
        assert wiki_screen._bundle == old_bundle


class TestWikiFullscreenViewerSize:
    """The pure fullscreen-strip math (comic aspect, width from height)."""

    def test_height_limited(self) -> None:
        # 1080 tall, 45 top bar -> 1035 content; width = round(1035 / 1.50943) = 686.
        assert wiki_reader.wiki_fullscreen_viewer_size(1080, 5000, 45) == (686, 1080)

    def test_ignores_oversized_multi_monitor_width(self) -> None:
        # A fullscreen Window.width that overshoots the visible monitor (spanning
        # two screens) must not widen the strip: width stays height-derived.
        width, _height = wiki_reader.wiki_fullscreen_viewer_size(1080, 99999, 45)
        assert width == 686
        assert width < 99999

    def test_width_limited(self) -> None:
        # A narrow ceiling caps the width and shrinks the content height to keep
        # the comic aspect: 100 wide -> content height round(100 * 1.50943) = 151.
        assert wiki_reader.wiki_fullscreen_viewer_size(2000, 100, 45) == (100, 196)

    def test_the_pairs_shape_on_the_spread(self) -> None:
        # The spread's content is two pages wide: 1035 / 0.7547 = 1371 at 1080p.
        spread = content_aspect_ratio(MainLayoutMode.SPREAD)
        assert wiki_reader.wiki_fullscreen_viewer_size(1080, 1920, 45, spread) == (1371, 1080)


class TestApplyViewerSizing:
    def test_no_viewer_is_noop(
        self, wiki_screen: WikiReaderScreen, mock_window_manager: MagicMock
    ) -> None:
        wiki_screen._viewer = None

        wiki_screen._apply_viewer_sizing()

        mock_window_manager.is_fullscreen_now.assert_not_called()

    def test_fullscreen_shapes_screen_to_centred_strip(
        self,
        wiki_screen: WikiReaderScreen,
        mock_window: MagicMock,
        mock_window_manager: MagicMock,
    ) -> None:
        wiki_screen._viewer = MagicMock()
        mock_window_manager.is_fullscreen_now.return_value = True
        mock_window.height = 1080
        mock_window.width = 3840

        with patch.object(
            wiki_reader, "wiki_fullscreen_viewer_size", return_value=(686, 1080)
        ) as size_mock:
            wiki_screen._apply_viewer_sizing()

        # The SCREEN itself becomes the centred strip (mirroring <MainScreen>)...
        assert tuple(wiki_screen.size_hint) == (None, None)
        assert wiki_screen.pos_hint == {"center_x": 0.5, "center_y": 0.5}
        assert tuple(wiki_screen.size) == (686, 1080)
        size_mock.assert_called_once_with(
            1080, 3840, wiki_reader.ACTION_BAR_SIZE_Y, COMIC_PAGE_ASPECT_RATIO
        )
        # ...and the viewer just fills the screen (no independent sizing to race).
        assert wiki_screen._viewer.size_hint == (1, 1)
        assert wiki_screen._viewer.pos_hint == {}

    def test_on_the_spread_the_strip_is_the_pairs_shape(
        self,
        wiki_screen: WikiReaderScreen,
        mock_window: MagicMock,
        mock_window_manager: MagicMock,
        loguru_sink: list[str],
    ) -> None:
        wiki_screen._viewer = MagicMock()
        mock_window_manager.is_fullscreen_now.return_value = True
        mock_window.height = 1440
        mock_window.width = 2560
        wiki_screen.layout_mode = MainLayoutMode.SPREAD.value

        wiki_screen._apply_viewer_sizing()

        # The book's footprint (decision 9): the pair, 1848 wide at 1440p.
        assert tuple(wiki_screen.size) == (1848, 1440)
        assert "Wiki strip: (1848, 1440) in fullscreen on the spread layout." in loguru_sink

    @pytest.mark.parametrize(
        ("layout", "cap"),
        [(MainLayoutMode.SPREAD, wiki_reader.BODY_MAX_WIDTH_SPREAD), (MainLayoutMode.SINGLE, 760)],
    )
    def test_the_articles_width_cap_follows_the_layout(
        self,
        wiki_screen: WikiReaderScreen,
        mock_window_manager: MagicMock,
        layout: MainLayoutMode,
        cap: int,
    ) -> None:
        wiki_screen._viewer = MagicMock()
        mock_window_manager.is_fullscreen_now.return_value = False
        wiki_screen.layout_mode = layout.value

        wiki_screen._apply_viewer_sizing()

        wiki_screen._viewer.set_body_max_width.assert_called_once_with(cap)

    @pytest.mark.parametrize(
        ("layout", "padding"),
        [
            (
                MainLayoutMode.SPREAD,
                (
                    wiki_reader.WIKI_SPREAD_OFFSET_LEFT,
                    wiki_reader.WIKI_SPREAD_OFFSET_TOP,
                    wiki_reader.CONTENT_PADDING,
                    wiki_reader.WIKI_SPREAD_OFFSET_BOTTOM,
                ),
            ),
            (MainLayoutMode.SINGLE, (wiki_reader.WIKI_SINGLE_PAGE_OFFSET,) * 4),
        ],
    )
    def test_the_panels_offsets_follow_the_layout(
        self,
        wiki_screen: WikiReaderScreen,
        mock_window_manager: MagicMock,
        layout: MainLayoutMode,
        padding: tuple[int, int, int, int],
    ) -> None:
        wiki_screen._viewer = MagicMock()
        mock_window_manager.is_fullscreen_now.return_value = False
        wiki_screen.layout_mode = layout.value

        wiki_screen._apply_viewer_sizing()

        wiki_screen._viewer.set_content_padding.assert_called_once_with(*padding)
        wiki_screen._viewer.set_centre_block.assert_called_once_with(
            layout == MainLayoutMode.SPREAD
        )

    def test_a_layout_change_re_shapes_the_strip_and_resets_contrast(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        wiki_screen._viewer = MagicMock()
        wiki_screen.layout_mode = MainLayoutMode.SPREAD.value
        with patch.object(WikiReaderScreen, "_apply_viewer_sizing", autospec=True) as apply_mock:
            wiki_screen.on_layout_mode(wiki_screen, MainLayoutMode.SPREAD.value)
        apply_mock.assert_called_once_with(wiki_screen)
        wiki_screen._viewer.set_contrast.assert_called_once_with(True)  # noqa: FBT003

    def test_a_layout_change_before_the_first_open_sets_no_contrast(
        self, wiki_screen: WikiReaderScreen
    ) -> None:
        wiki_screen._viewer = None
        wiki_screen.on_layout_mode(wiki_screen, MainLayoutMode.SPREAD.value)  # No error.

    def test_windowed_fills_manager(
        self, wiki_screen: WikiReaderScreen, mock_window_manager: MagicMock
    ) -> None:
        wiki_screen._viewer = MagicMock()
        mock_window_manager.is_fullscreen_now.return_value = False

        wiki_screen._apply_viewer_sizing()

        assert tuple(wiki_screen.size_hint) == (1, 1)
        assert wiki_screen.pos_hint == {}
        assert wiki_screen._viewer.size_hint == (1, 1)
        assert wiki_screen._viewer.pos_hint == {}


class TestWikiReaderMarkers:
    BUNDLE = Path("/bundle")
    PAGE = Path("/bundle/concept/stories/the-firebug.md")

    def test_open_logs_the_landing_page(
        self, wiki_screen: WikiReaderScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(WikiReaderScreen, "_build_viewer", autospec=True):
            wiki_screen.open_wiki(self.BUNDLE, self.PAGE)
        assert f'Wiki reader opened (page = "{self.PAGE}").' in loguru_sink

    def test_close_and_goto_title_log(
        self, wiki_screen: WikiReaderScreen, loguru_sink: list[str]
    ) -> None:
        wiki_screen._goto_title(Titles.LOST_IN_THE_ANDES)
        assert "Wiki reader closing." in loguru_sink
        assert 'Wiki goto title: "LOST_IN_THE_ANDES".' in loguru_sink

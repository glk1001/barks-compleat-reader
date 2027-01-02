# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast, no_type_check
from unittest.mock import MagicMock, patch

import barks_reader.ui.reader_screens
import pytest
from barks_reader.core import screen_transition
from barks_reader.core.document_chapters import DocumentChapter
from barks_reader.core.screen_transition import SCREEN_TRANSITION_ENV_VAR
from barks_reader.ui.reader_screens import (
    ATLAS_SCREEN,
    CHARACTERS_SCREEN,
    COMIC_BOOK_READER_SCREEN,
    DOCUMENT_READER_SCREEN,
    IRREGULAR_PANELS_SCREEN,
    LEDGER_SCREEN,
    MAIN_READER_SCREEN,
    QUOTES_SCREEN,
    SIGNS_SCREEN,
    SILHOUETTES_SCREEN,
    SOUND_EFFECTS_SCREEN,
    SPLASHES_SCREEN,
    WIKI_READER_SCREEN,
    ReaderScreen,
    ReaderScreenManager,
    ReaderScreens,
)
from kivy.uix.screenmanager import Screen, ShaderTransition, TransitionBase

if TYPE_CHECKING:
    from collections.abc import Callable


@pytest.fixture
def mock_open_settings() -> MagicMock:
    return MagicMock()


@pytest.fixture
def reader_screen_manager(mock_open_settings: MagicMock) -> ReaderScreenManager:
    # Patch ScreenManager to avoid Kivy window creation/interaction
    with patch.object(barks_reader.ui.reader_screens, "ScreenManager"):
        return ReaderScreenManager(mock_open_settings)


@pytest.fixture
def mock_reader_screens() -> ReaderScreens:
    # Create mock screens. We mock ReaderScreen to avoid Kivy init issues.
    main_screen = MagicMock(spec=ReaderScreen)
    main_screen.app_icon_filepath = "icon.png"

    comic_reader_screen = MagicMock(spec=ReaderScreen)
    document_reader_screen = MagicMock()
    wiki_reader_screen = MagicMock()
    corpus_stats_screen = MagicMock()
    atlas_screen = MagicMock()
    ledger_screen = MagicMock()
    quotes_screen = MagicMock()
    sound_effects_screen = MagicMock()
    characters_screen = MagicMock()
    signs_screen = MagicMock()
    splashes_screen = MagicMock()
    silhouettes_screen = MagicMock()
    irregular_panels_screen = MagicMock()

    return ReaderScreens(
        main_screen=main_screen,
        comic_reader_screen=comic_reader_screen,
        document_reader_screen=document_reader_screen,
        wiki_reader_screen=wiki_reader_screen,
        corpus_stats_screen=corpus_stats_screen,
        atlas_screen=atlas_screen,
        ledger_screen=ledger_screen,
        quotes_screen=quotes_screen,
        sound_effects_screen=sound_effects_screen,
        characters_screen=characters_screen,
        signs_screen=signs_screen,
        splashes_screen=splashes_screen,
        silhouettes_screen=silhouettes_screen,
        irregular_panels_screen=irregular_panels_screen,
    )


class TestReaderScreenManager:
    def test_init(self, reader_screen_manager: ReaderScreenManager) -> None:
        assert reader_screen_manager.screen_switchers is not None
        # Check that callbacks are correctly assigned
        assert (
            reader_screen_manager.screen_switchers.switch_to_comic_book_reader
            == reader_screen_manager._switch_to_comic_book_reader
        )

    @no_type_check
    def test_add_screens(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        root = reader_screen_manager.add_screens(mock_reader_screens)

        mock_sm = reader_screen_manager._screen_manager

        assert mock_sm.add_widget.call_count == 14  # noqa: PLR2004
        mock_sm.add_widget.assert_any_call(mock_reader_screens.main_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.comic_reader_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.document_reader_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.wiki_reader_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.corpus_stats_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.atlas_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.ledger_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.quotes_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.sound_effects_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.characters_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.signs_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.splashes_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.silhouettes_screen)
        mock_sm.add_widget.assert_any_call(mock_reader_screens.irregular_panels_screen)

        assert mock_sm.current == MAIN_READER_SCREEN
        assert root == mock_sm

    def test_get_next_main_screen_transition(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        transition = reader_screen_manager._get_next_main_screen_transition()
        assert isinstance(transition, TransitionBase)

    def test_get_next_reader_screen_transition(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        transition = reader_screen_manager._get_next_reader_screen_transition()
        assert isinstance(transition, TransitionBase)

    @pytest.mark.parametrize(
        "name", ["NoTransition", "FadeTransition", "SwapTransition", "CardTransition"]
    )
    def test_the_transition_the_environment_names_is_the_one_used(
        self,
        reader_screen_manager: ReaderScreenManager,
        monkeypatch: pytest.MonkeyPatch,
        name: str,
    ) -> None:
        """A GUI test of what only some transitions do pins one; a wrapped class by its name."""
        monkeypatch.setenv(SCREEN_TRANSITION_ENV_VAR, name)

        for _ in range(8):
            to_main = reader_screen_manager._get_next_main_screen_transition()
            to_reader = reader_screen_manager._get_next_reader_screen_transition()
            assert type(to_main).__name__.lstrip("_") == name
            assert type(to_reader).__name__.lstrip("_") == name
            assert to_main in ReaderScreenManager._MAIN_SCREEN_TRANSITIONS
            assert to_reader in ReaderScreenManager._READER_SCREEN_TRANSITIONS

    @pytest.mark.parametrize("name", ["", "NoSuchTransition"])
    def test_no_transition_named_or_one_not_in_the_pool_leaves_the_pick_random(
        self,
        reader_screen_manager: ReaderScreenManager,
        monkeypatch: pytest.MonkeyPatch,
        name: str,
    ) -> None:
        monkeypatch.setenv(SCREEN_TRANSITION_ENV_VAR, name)
        pool = ReaderScreenManager._MAIN_SCREEN_TRANSITIONS
        with patch.object(screen_transition.random, "choice", return_value=pool[3]) as choice:
            assert reader_screen_manager._get_next_main_screen_transition() is pool[3]

        choice.assert_called_once_with(pool)

    def test_switch_to_comic_book_reader(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_comic_book_reader()

        mock_sm = reader_screen_manager._screen_manager

        assert isinstance(mock_sm.transition, TransitionBase)
        assert mock_sm.current == COMIC_BOOK_READER_SCREEN

        assert mock_reader_screens.comic_reader_screen.app_icon_filepath == "icon.png"

        is_active_mock = cast("MagicMock", mock_reader_screens.comic_reader_screen.is_active)
        is_active_mock.assert_called_with(active=True)

    def test_close_comic_book_reader(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._close_comic_book_reader()

        on_comic_closed_mock = cast("MagicMock", mock_reader_screens.main_screen.on_comic_closed)
        on_comic_closed_mock.assert_called_once()

        mock_sm = reader_screen_manager._screen_manager
        assert isinstance(mock_sm.transition, TransitionBase)
        assert mock_sm.current == MAIN_READER_SCREEN

        is_active_mock = cast("MagicMock", mock_reader_screens.comic_reader_screen.is_active)
        is_active_mock.assert_called_with(active=False)

    @pytest.mark.parametrize("switch", ["_switch_to_comic_book_reader", "_close_comic_book_reader"])
    def test_a_transition_still_running_at_a_switch_is_finished_first(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
        switch: str,
    ) -> None:
        """Kivy would let it run on and remove the new current screen when it ends; stop it."""
        reader_screen_manager.add_screens(mock_reader_screens)
        running = reader_screen_manager._screen_manager.transition
        running.is_active = True
        running.__class__.__name__ = "SwapTransition"

        getattr(reader_screen_manager, switch)()

        running.stop.assert_called_once_with()
        # What a finished animation would have fired, and stop() does not.
        running.screen_in.dispatch.assert_called_once_with("on_enter")
        running.screen_out.dispatch.assert_called_once_with("on_leave")
        assert reader_screen_manager._screen_manager.transition is not running
        assert any(
            "Screen transition 'SwapTransition' still running" in line for line in loguru_sink
        )

    @pytest.mark.parametrize(
        "switch",
        [
            lambda manager: manager._switch_to_document_reader(Path("/doc"), "How To"),
            lambda manager: manager._switch_to_corpus_stats(),
            lambda manager: manager._switch_to_atlas(),
            lambda manager: manager._switch_to_ledger(),
            lambda manager: manager._switch_to_quotes(),
            lambda manager: manager._switch_to_sound_effects(),
            lambda manager: manager._switch_to_characters(),
            lambda manager: manager._switch_to_signs(),
            lambda manager: manager._switch_to_splashes(),
            lambda manager: manager._switch_to_silhouettes(),
            lambda manager: manager._switch_to_irregular_panels(),
        ],
        ids=[
            "document-reader",
            "corpus-stats",
            "atlas",
            "ledger",
            "quotes",
            "sound-effects",
            "characters",
            "signs",
            "splashes",
            "silhouettes",
            "irregular-panels",
        ],
    )
    def test_a_switch_keeping_its_transition_still_finishes_a_running_one(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
        switch: Callable[[ReaderScreenManager], None],
    ) -> None:
        """Reopening the document reader mid-slide left the log one 'left' over."""
        reader_screen_manager.add_screens(mock_reader_screens)
        running = reader_screen_manager._screen_manager.transition
        running.is_active = True

        switch(reader_screen_manager)

        running.stop.assert_called_once_with()
        running.screen_in.dispatch.assert_called_once_with("on_enter")
        running.screen_out.dispatch.assert_called_once_with("on_leave")
        assert reader_screen_manager._screen_manager.transition is running
        assert any("still running" in line for line in loguru_sink)

    @pytest.mark.parametrize(
        ("switch", "first_touch"),
        [
            (
                lambda manager: manager._switch_to_document_reader(Path("/doc"), "How To"),
                lambda screens: screens.document_reader_screen.open_document,
            ),
            (
                lambda manager: manager._switch_to_corpus_stats(),
                lambda screens: screens.corpus_stats_screen.open,
            ),
            (
                lambda manager: manager._switch_to_atlas(),
                lambda screens: screens.atlas_screen.open,
            ),
            (
                lambda manager: manager._switch_to_ledger(),
                lambda screens: screens.ledger_screen.open,
            ),
            (
                lambda manager: manager._switch_to_quotes(),
                lambda screens: screens.quotes_screen.open,
            ),
            (
                lambda manager: manager._switch_to_sound_effects(),
                lambda screens: screens.sound_effects_screen.open,
            ),
            (
                lambda manager: manager._switch_to_characters(),
                lambda screens: screens.characters_screen.open,
            ),
            (
                lambda manager: manager._switch_to_signs(),
                lambda screens: screens.signs_screen.open,
            ),
            (
                lambda manager: manager._switch_to_splashes(),
                lambda screens: screens.splashes_screen.open,
            ),
            (
                lambda manager: manager._switch_to_silhouettes(),
                lambda screens: screens.silhouettes_screen.open,
            ),
            (
                lambda manager: manager._switch_to_irregular_panels(),
                lambda screens: screens.irregular_panels_screen.open,
            ),
            (
                lambda manager: manager._switch_to_wiki_reader(Path("/wiki"), None),
                lambda screens: screens.wiki_reader_screen.open_wiki,
            ),
            (
                lambda manager: manager._close_comic_book_reader(),
                lambda screens: screens.main_screen.on_comic_closed,
            ),
            (
                lambda manager: manager._close_document_reader(),
                lambda screens: screens.main_screen.on_document_reader_closed,
            ),
            (
                lambda manager: manager._close_corpus_stats(),
                lambda screens: screens.main_screen.on_corpus_stats_closed,
            ),
            (
                lambda manager: manager._close_atlas(),
                lambda screens: screens.main_screen.on_atlas_closed,
            ),
            (
                lambda manager: manager._close_ledger(),
                lambda screens: screens.main_screen.on_ledger_closed,
            ),
            (
                lambda manager: manager._close_quotes(),
                lambda screens: screens.main_screen.on_quotes_closed,
            ),
            (
                lambda manager: manager._close_sound_effects(),
                lambda screens: screens.main_screen.on_sound_effects_closed,
            ),
            (
                lambda manager: manager._close_characters(),
                lambda screens: screens.main_screen.on_characters_closed,
            ),
            (
                lambda manager: manager._close_signs(),
                lambda screens: screens.main_screen.on_signs_closed,
            ),
            (
                lambda manager: manager._close_splashes(),
                lambda screens: screens.main_screen.on_splashes_closed,
            ),
            (
                lambda manager: manager._close_silhouettes(),
                lambda screens: screens.main_screen.on_silhouettes_closed,
            ),
            (
                lambda manager: manager._close_irregular_panels(),
                lambda screens: screens.main_screen.on_irregular_panels_closed,
            ),
            (
                lambda manager: manager._close_wiki_reader(),
                lambda screens: screens.main_screen.on_wiki_reader_closed,
            ),
        ],
        ids=[
            "document-reader",
            "corpus-stats",
            "atlas",
            "ledger",
            "quotes",
            "sound-effects",
            "characters",
            "signs",
            "splashes",
            "silhouettes",
            "irregular-panels",
            "wiki-reader",
            "close-comic",
            "close-document",
            "close-corpus-stats",
            "close-atlas",
            "close-ledger",
            "close-quotes",
            "close-sound-effects",
            "close-characters",
            "close-signs",
            "close-splashes",
            "close-silhouettes",
            "close-irregular-panels",
            "close-wiki",
        ],
    )
    def test_a_running_transition_is_finished_before_a_screen_is_opened_or_told(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        switch: Callable[[ReaderScreenManager], None],
        first_touch: Callable[[ReaderScreens], MagicMock],
    ) -> None:
        """Opened first, the screen was the slide's outgoing one, pulled out of the window."""
        reader_screen_manager.add_screens(mock_reader_screens)
        running = reader_screen_manager._screen_manager.transition
        running.is_active = True
        stopped_by_then: list[bool] = []
        first_touch(mock_reader_screens).side_effect = lambda *_a, **_kw: stopped_by_then.append(
            running.stop.called
        )

        switch(reader_screen_manager)

        assert stopped_by_then == [True]
        running.stop.assert_called_once_with()

    def test_a_finished_transition_at_a_switch_is_quiet(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        idle = reader_screen_manager._screen_manager.transition
        idle.is_active = False

        reader_screen_manager._close_comic_book_reader()

        idle.stop.assert_not_called()
        assert not any("still running" in line for line in loguru_sink)

    def test_switch_to_document_reader(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        doc_dir = Path("/test-doc")
        reader_screen_manager._switch_to_document_reader(
            doc_dir, "Test Title", resume=True, single_page=True
        )

        mock_sm = reader_screen_manager._screen_manager
        assert mock_sm.current == DOCUMENT_READER_SCREEN

        open_document_mock = cast(
            "MagicMock", mock_reader_screens.document_reader_screen.open_document
        )
        open_document_mock.assert_called_with(
            doc_dir, "Test Title", resume=True, single_page=True, chapters=()
        )

    def test_a_chapter_is_opened_with_the_chapters_it_is_one_of(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        doc_dir = Path("/history/01")
        chapters = (DocumentChapter(doc_dir, "One"), DocumentChapter(Path("/history/02"), "Two"))

        reader_screen_manager._switch_to_document_reader(doc_dir, "One", chapters=chapters)

        open_document_mock = cast(
            "MagicMock", mock_reader_screens.document_reader_screen.open_document
        )
        open_document_mock.assert_called_with(
            doc_dir, "One", resume=False, single_page=False, chapters=chapters
        )

    def test_close_document_reader(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._close_document_reader()

        on_document_reader_closed_mock = cast(
            "MagicMock", mock_reader_screens.main_screen.on_document_reader_closed
        )
        on_document_reader_closed_mock.assert_called_once()

        mock_sm = reader_screen_manager._screen_manager
        assert isinstance(mock_sm.transition, TransitionBase)
        assert mock_sm.current == MAIN_READER_SCREEN

    def test_switch_to_wiki_reader(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        bundle = Path("/test-bundle")
        reader_screen_manager._switch_to_wiki_reader(bundle, None)

        mock_sm = reader_screen_manager._screen_manager
        assert mock_sm.current == WIKI_READER_SCREEN

        open_wiki_mock = cast("MagicMock", mock_reader_screens.wiki_reader_screen.open_wiki)
        open_wiki_mock.assert_called_with(bundle, None, search_text=None)

    def test_switch_to_wiki_reader_with_page(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        bundle = Path("/test-bundle")
        page = bundle / "concept" / "stories" / "misc" / "test-story.md"
        reader_screen_manager._switch_to_wiki_reader(bundle, page)

        mock_sm = reader_screen_manager._screen_manager
        assert mock_sm.current == WIKI_READER_SCREEN

        open_wiki_mock = cast("MagicMock", mock_reader_screens.wiki_reader_screen.open_wiki)
        open_wiki_mock.assert_called_with(bundle, page, search_text=None)

    def test_switch_to_wiki_reader_searching(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        bundle = Path("/test-bundle")
        reader_screen_manager._switch_to_wiki_reader(bundle, None, search_text="gyro")

        open_wiki_mock = cast("MagicMock", mock_reader_screens.wiki_reader_screen.open_wiki)
        open_wiki_mock.assert_called_with(bundle, None, search_text="gyro")

    def test_each_close_names_where_the_main_screen_came_back_from(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        """Each site logs the same event; a test counting one must tell them apart."""
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._close_comic_book_reader()
        reader_screen_manager._close_document_reader()
        reader_screen_manager._close_corpus_stats()
        reader_screen_manager._close_atlas()
        reader_screen_manager._close_ledger()
        reader_screen_manager._close_quotes()
        reader_screen_manager._close_sound_effects()
        reader_screen_manager._close_characters()
        reader_screen_manager._close_signs()
        reader_screen_manager._close_splashes()
        reader_screen_manager._close_silhouettes()
        reader_screen_manager._close_irregular_panels()
        reader_screen_manager._close_wiki_reader()
        joined = "\n".join(loguru_sink)
        for origin in (
            "comic reader",
            "document reader",
            "By the Numbers",
            "atlas",
            "ledger",
            "Quotable Barks",
            "sound effects",
            "characters",
            "signs and headlines",
            "splash pages",
            "silhouettes",
            "irregular panels",
            "wiki reader",
        ):
            assert f"Main screen is active (from {origin})." in joined

    @pytest.mark.parametrize(
        ("screen_name", "switch", "close"),
        [
            ("comic_reader_screen", "_switch_to_comic_book_reader", "_close_comic_book_reader"),
            ("document_reader_screen", "_switch_to_document_reader", "_close_document_reader"),
            ("corpus_stats_screen", "_switch_to_corpus_stats", "_close_corpus_stats"),
            ("atlas_screen", "_switch_to_atlas", "_close_atlas"),
            ("ledger_screen", "_switch_to_ledger", "_close_ledger"),
            ("quotes_screen", "_switch_to_quotes", "_close_quotes"),
            ("sound_effects_screen", "_switch_to_sound_effects", "_close_sound_effects"),
            ("characters_screen", "_switch_to_characters", "_close_characters"),
            ("signs_screen", "_switch_to_signs", "_close_signs"),
            ("splashes_screen", "_switch_to_splashes", "_close_splashes"),
            ("silhouettes_screen", "_switch_to_silhouettes", "_close_silhouettes"),
            ("irregular_panels_screen", "_switch_to_irregular_panels", "_close_irregular_panels"),
            ("wiki_reader_screen", "_switch_to_wiki_reader", "_close_wiki_reader"),
        ],
    )
    def test_a_full_window_screen_takes_the_window_drag_and_hands_it_back(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        screen_name: str,
        switch: str,
        close: str,
    ) -> None:
        """The OS window-drag hit test follows the bar on show (ReaderScreen.drag_region).

        Each reader's bar is a page wide and centred, so on the two-page spread its
        buttons sit inside the main bar's title area: with the main bar's region still
        registered, a tap on them was a window drag (the comic reader, 2026-10-29).
        """
        reader_screen_manager.add_screens(mock_reader_screens)
        screen = getattr(mock_reader_screens, screen_name)
        main_region = mock_reader_screens.main_screen.ids.action_bar.drag_region
        args = {
            "_switch_to_document_reader": (Path("/doc"), "How To"),
            "_switch_to_wiki_reader": (Path("/bundle"), None),
        }.get(switch, ())

        with patch.object(barks_reader.ui.reader_screens, "set_titlebar_drag_region") as set_region:
            getattr(reader_screen_manager, switch)(*args)
            set_region.assert_called_once_with(screen.drag_region)
            getattr(reader_screen_manager, close)()
            assert set_region.call_args_list[-1].args == (main_region,)

    def test_a_screen_with_no_bar_leaves_the_main_bar_as_the_window_drag(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        cast("MagicMock", mock_reader_screens.wiki_reader_screen).drag_region = None

        with patch.object(barks_reader.ui.reader_screens, "set_titlebar_drag_region") as set_region:
            reader_screen_manager._switch_to_wiki_reader(Path("/bundle"), None)

        set_region.assert_not_called()

    def test_the_base_screen_has_no_drag_region(self) -> None:
        with patch.object(Screen, "__init__", return_value=None):
            assert ReaderScreen().drag_region is None

    def test_switching_to_document_and_corpus_stats_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_document_reader(Path("/doc"), "How To")
        reader_screen_manager._switch_to_corpus_stats()
        assert 'Document reader screen is active: "How To".' in loguru_sink
        assert "By the Numbers screen is active." in loguru_sink

    def test_switching_to_the_atlas_opens_it_and_announces_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_atlas()

        atlas_screen = cast("MagicMock", mock_reader_screens.atlas_screen)
        atlas_screen.open.assert_called_once_with()
        assert atlas_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == ATLAS_SCREEN
        assert "Switching to the atlas..." in loguru_sink
        assert "Atlas screen is active." in loguru_sink

    def test_closing_the_atlas_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_atlas()

        reader_screen_manager._close_atlas()

        cast("MagicMock", mock_reader_screens.main_screen.on_atlas_closed).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_the_screen_switchers_open_and_close_the_atlas(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_atlas == reader_screen_manager._switch_to_atlas
        assert switchers.close_atlas == reader_screen_manager._close_atlas

    def test_switching_to_the_ledger_opens_it_and_announces_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_ledger()

        ledger_screen = cast("MagicMock", mock_reader_screens.ledger_screen)
        ledger_screen.open.assert_called_once_with()
        assert ledger_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == LEDGER_SCREEN
        assert "Switching to the ledger..." in loguru_sink
        assert "Ledger screen is active." in loguru_sink

    def test_closing_the_ledger_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_ledger()

        reader_screen_manager._close_ledger()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_ledger_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_the_screen_switchers_open_and_close_the_ledger(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_ledger == reader_screen_manager._switch_to_ledger
        assert switchers.close_ledger == reader_screen_manager._close_ledger

    def test_switching_to_the_quotes_opens_it_and_announces_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_quotes()

        quotes_screen = cast("MagicMock", mock_reader_screens.quotes_screen)
        quotes_screen.open.assert_called_once_with()
        assert quotes_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == QUOTES_SCREEN
        assert "Switching to Quotable Barks..." in loguru_sink
        assert "Quotable Barks screen is active." in loguru_sink

    def test_closing_the_quotes_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_quotes()

        reader_screen_manager._close_quotes()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_quotes_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_the_screen_switchers_open_and_close_the_quotes(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_quotes == reader_screen_manager._switch_to_quotes
        assert switchers.close_quotes == reader_screen_manager._close_quotes

    def test_switching_to_the_sound_effects_opens_and_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_sound_effects()

        sound_effects_screen = cast("MagicMock", mock_reader_screens.sound_effects_screen)
        sound_effects_screen.open.assert_called_once_with()
        assert sound_effects_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == SOUND_EFFECTS_SCREEN
        assert "Switching to the sound effects..." in loguru_sink
        assert "Sound effects screen is active." in loguru_sink

    def test_closing_the_sound_effects_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_sound_effects()

        reader_screen_manager._close_sound_effects()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_sound_effects_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_the_screen_switchers_open_and_close_the_sound_effects(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_sound_effects == reader_screen_manager._switch_to_sound_effects
        assert switchers.close_sound_effects == reader_screen_manager._close_sound_effects

    def test_switching_to_the_characters_opens_and_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_characters()

        characters_screen = cast("MagicMock", mock_reader_screens.characters_screen)
        characters_screen.open.assert_called_once_with()
        assert characters_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == CHARACTERS_SCREEN
        assert "Switching to the characters..." in loguru_sink
        assert "Characters screen is active." in loguru_sink

    def test_switching_to_the_signs_opens_and_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_signs()

        signs_screen = cast("MagicMock", mock_reader_screens.signs_screen)
        signs_screen.open.assert_called_once_with()
        assert signs_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == SIGNS_SCREEN
        assert "Switching to the signs and headlines..." in loguru_sink
        assert "Signs and headlines screen is active." in loguru_sink

    def test_switching_to_the_splashes_opens_and_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_splashes()

        splashes_screen = cast("MagicMock", mock_reader_screens.splashes_screen)
        splashes_screen.open.assert_called_once_with()
        assert splashes_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == SPLASHES_SCREEN
        assert "Switching to the splash pages..." in loguru_sink
        assert "Splash pages screen is active." in loguru_sink

    def test_switching_to_the_silhouettes_opens_and_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_silhouettes()

        silhouettes_screen = cast("MagicMock", mock_reader_screens.silhouettes_screen)
        silhouettes_screen.open.assert_called_once_with()
        assert silhouettes_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == SILHOUETTES_SCREEN
        assert "Switching to the silhouettes..." in loguru_sink
        assert "Silhouettes screen is active." in loguru_sink

    def test_switching_to_the_irregular_panels_opens_and_announces_them(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
        loguru_sink: list[str],
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._switch_to_irregular_panels()

        irregular_panels_screen = cast("MagicMock", mock_reader_screens.irregular_panels_screen)
        irregular_panels_screen.open.assert_called_once_with()
        assert irregular_panels_screen.app_icon_filepath == "icon.png"
        assert reader_screen_manager._screen_manager.current == IRREGULAR_PANELS_SCREEN
        assert "Switching to the irregular panels..." in loguru_sink
        assert "Irregular panels screen is active." in loguru_sink

    def test_closing_the_characters_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_characters()

        reader_screen_manager._close_characters()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_characters_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_closing_the_signs_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_signs()

        reader_screen_manager._close_signs()

        cast("MagicMock", mock_reader_screens.main_screen.on_signs_closed).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_closing_the_splashes_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_splashes()

        reader_screen_manager._close_splashes()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_splashes_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_closing_the_silhouettes_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_silhouettes()

        reader_screen_manager._close_silhouettes()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_silhouettes_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_closing_the_irregular_panels_tells_the_main_screen_and_shows_it(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)
        reader_screen_manager._switch_to_irregular_panels()

        reader_screen_manager._close_irregular_panels()

        cast(
            "MagicMock", mock_reader_screens.main_screen.on_irregular_panels_closed
        ).assert_called_once_with()
        assert reader_screen_manager._screen_manager.current == MAIN_READER_SCREEN

    def test_the_screen_switchers_open_and_close_the_characters(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_characters == reader_screen_manager._switch_to_characters
        assert switchers.close_characters == reader_screen_manager._close_characters

    def test_the_screen_switchers_open_and_close_the_signs(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_signs == reader_screen_manager._switch_to_signs
        assert switchers.close_signs == reader_screen_manager._close_signs

    def test_the_screen_switchers_open_and_close_the_splashes(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_splashes == reader_screen_manager._switch_to_splashes
        assert switchers.close_splashes == reader_screen_manager._close_splashes

    def test_the_screen_switchers_open_and_close_the_silhouettes(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert switchers.switch_to_silhouettes == reader_screen_manager._switch_to_silhouettes
        assert switchers.close_silhouettes == reader_screen_manager._close_silhouettes

    def test_the_screen_switchers_open_and_close_the_irregular_panels(
        self, reader_screen_manager: ReaderScreenManager
    ) -> None:
        switchers = reader_screen_manager.screen_switchers
        assert (
            switchers.switch_to_irregular_panels
            == reader_screen_manager._switch_to_irregular_panels
        )
        assert switchers.close_irregular_panels == reader_screen_manager._close_irregular_panels

    def test_close_wiki_reader(
        self,
        reader_screen_manager: ReaderScreenManager,
        mock_reader_screens: ReaderScreens,
    ) -> None:
        reader_screen_manager.add_screens(mock_reader_screens)

        reader_screen_manager._close_wiki_reader()

        on_wiki_reader_closed_mock = cast(
            "MagicMock", mock_reader_screens.main_screen.on_wiki_reader_closed
        )
        on_wiki_reader_closed_mock.assert_called_once()

        mock_sm = reader_screen_manager._screen_manager
        assert isinstance(mock_sm.transition, TransitionBase)
        assert mock_sm.current == MAIN_READER_SCREEN


class TestReaderScreen:
    def test_init(self) -> None:
        # We need to patch Screen.__init__ because ReaderScreen inherits from it
        with patch.object(Screen, "__init__", autospec=True, return_value=None) as mock_init:
            screen = ReaderScreen()
            mock_init.assert_called_once()
            assert screen.app_icon_filepath == ""

    @pytest.mark.parametrize(
        "hook",
        [
            "on_comic_closed",
            "on_document_reader_closed",
            "on_wiki_reader_closed",
            "on_corpus_stats_closed",
            "on_atlas_closed",
            "on_ledger_closed",
            "on_quotes_closed",
            "on_sound_effects_closed",
            "on_characters_closed",
            "on_signs_closed",
            "on_splashes_closed",
            "on_silhouettes_closed",
            "on_irregular_panels_closed",
        ],
    )
    def test_a_screen_that_overrides_no_close_hook_does_nothing_on_it(self, hook: str) -> None:
        """The screen manager calls each on whichever screen is shown: all must be there."""
        with patch.object(Screen, "__init__", autospec=True, return_value=None):
            screen = ReaderScreen()
        assert getattr(screen, hook)() is None

    def test_a_screen_that_does_not_care_can_be_told_it_is_active(self) -> None:
        with patch.object(Screen, "__init__", autospec=True, return_value=None):
            screen = ReaderScreen()
        assert screen.is_active(active=True) is None
        assert screen.is_active(active=False) is None

    def test_entering_and_leaving_log_the_screen_name(self, loguru_sink: list[str]) -> None:
        """Kivy fires these when a transition completes: the one marker for that."""
        screen = cast("ReaderScreen", SimpleNamespace(name="wiki_reader"))
        ReaderScreen.on_enter(screen)
        ReaderScreen.on_leave(screen)
        assert "Screen 'wiki_reader' entered." in loguru_sink
        assert "Screen 'wiki_reader' left." in loguru_sink


class TestShaderTransitionsReleaseTheirFrameBuffers:
    """A shader transition drops its window-sized frame buffers once it has finished."""

    def test_kivy_completes_with_them_then_they_are_dropped(self) -> None:
        transition = barks_reader.ui.reader_screens._FadeTransition()
        buffers = (object(), object(), object())
        transition.fbo_in, transition.fbo_out, transition.render_ctx = buffers
        seen: list[tuple[object, object, object]] = []

        def kivy_on_complete(self: ShaderTransition) -> None:
            seen.append((self.fbo_in, self.fbo_out, self.render_ctx))

        with patch.object(ShaderTransition, "on_complete", kivy_on_complete):
            transition.on_complete()
        assert seen == [buffers], "Kivy's own on_complete runs first, with the buffers"
        assert (transition.fbo_in, transition.fbo_out, transition.render_ctx) == (None, None, None)

    def test_the_shader_is_given_its_progress_as_a_float(self) -> None:
        """Kivy starts at an int 0, which its uniform upload sent the shader as an int."""
        transition = barks_reader.ui.reader_screens._FadeTransition()
        given: list[object] = []

        def kivy_on_progress(_self: ShaderTransition, progress: object) -> None:
            given.append(progress)

        with patch.object(ShaderTransition, "on_progress", kivy_on_progress):
            transition.dispatch("on_progress", 0)
        assert given == [0.0]
        assert type(given[0]) is float

    def test_every_shader_transition_in_the_pools_releases(self) -> None:
        pools = (
            ReaderScreenManager._MAIN_SCREEN_TRANSITIONS,
            ReaderScreenManager._READER_SCREEN_TRANSITIONS,
        )
        shaders = [t for pool in pools for t in pool if isinstance(t, ShaderTransition)]
        assert shaders, "the pools hold shader transitions"
        assert all(
            isinstance(t, barks_reader.ui.reader_screens._ReleasesFrameBuffers) for t in shaders
        )

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from kivy.app import App
from kivy.uix.screenmanager import (
    CardTransition,
    FadeTransition,
    FallOutTransition,
    NoTransition,
    RiseInTransition,
    Screen,
    ScreenManager,
    ShaderTransition,
    SlideTransition,
    SwapTransition,
    TransitionBase,
    WipeTransition,
)
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.screen_transition import pick_transition

from .platform_window_utils import set_titlebar_drag_region

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from kivy.uix.widget import Widget

    from barks_reader.core.document_chapters import DocumentChapter
    from barks_reader.core.ports import SwitchToDocumentReader, SwitchToWikiReader

    from .atlas_screen import AtlasScreen
    from .corpus_stats_screen import CorpusStatsScreen
    from .document_reader import DocumentReaderScreen
    from .quote_book_screen import QuoteBookScreen
    from .wall_screen import WallScreen
    from .wiki_reader import WikiReaderScreen

MAIN_READER_SCREEN = "main_screen"
COMIC_BOOK_READER_SCREEN = "comic_book_reader"
DOCUMENT_READER_SCREEN = "document_reader"
WIKI_READER_SCREEN = "wiki_reader"
CORPUS_STATS_SCREEN = "corpus_stats"
ATLAS_SCREEN = "atlas"
LEDGER_SCREEN = "ledger"
QUOTES_SCREEN = "quotes"
SOUND_EFFECTS_SCREEN = "sound_effects"
CHARACTERS_SCREEN = "characters"
SIGNS_SCREEN = "signs"
SPLASHES_SCREEN = "splashes"
SILHOUETTES_SCREEN = "silhouettes"
IRREGULAR_PANELS_SCREEN = "irregular_panels"


class _ReleasesFrameBuffers(ShaderTransition):
    """Drop a shader transition's frame buffers once it has finished.

    Kivy's shader transitions draw both screens into frame buffers the window's
    size and keep them, with their render context, until the same transition
    runs again. The transitions here are a fixed pool, used at random, so each
    would hold two window-sized textures (about 66 MB at 4K) for good.

    It also hands the shader its progress as a float (`on_progress`).
    """

    def on_progress(self, progress: float) -> None:
        # Kivy starts every transition with on_progress(0), an int, and a render
        # context uploads an int with glUniform1i: to the shader's float uniform `t`,
        # a GL_INVALID_OPERATION on every transition. It did not spoil the drawing,
        # but waited in GL until a later shader compile read it, and the clean-log
        # check failed a Windows VM soak on "Shader: GL error 1282" (2026-10-15;
        # Kivy's DEBUG_GL named the glUniform1i).
        super().on_progress(float(progress))

    def on_complete(self) -> None:
        super().on_complete()
        # Kivy's own on_complete has used them; it runs once (it clears _anim).
        self.fbo_in = None
        self.fbo_out = None
        self.render_ctx = None


class _FadeTransition(_ReleasesFrameBuffers, FadeTransition):
    pass


class _WipeTransition(_ReleasesFrameBuffers, WipeTransition):
    pass


class _FallOutTransition(_ReleasesFrameBuffers, FallOutTransition):
    pass


class _RiseInTransition(_ReleasesFrameBuffers, RiseInTransition):
    pass


class ReaderScreen(Screen):
    app_icon_filepath: str = ""

    # Kivy fires these when a screen transition completes, so they mark the
    # moment a screen is really on show - the "... is active" lines above the
    # switches are logged when the (random, animated) transition starts.
    def on_enter(self, *_args: object) -> None:
        logger.debug(log_markers.SCREEN_ENTERED.format(name=self.name))

    def on_leave(self, *_args: object) -> None:
        logger.debug(log_markers.SCREEN_LEFT.format(name=self.name))

    @property
    def drag_region(self) -> Widget | None:
        """The screen's bar's draggable title area, for the OS window-drag hit test.

        With the OS titlebar replaced, SDL keeps asking whichever widget is registered
        (``platform_window_utils.set_titlebar_drag_region``), in that widget's own window
        coordinates, whatever screen is showing. A full-window screen whose bar lays out
        differently from the main bar's must register its own while it is up: the
        readers' bars are a page wide and centred, which on the two-page spread puts
        their buttons inside the main bar's title area, where a tap was a window drag.
        None when the screen has no bar (yet).
        """
        return None

    def is_active(self, active: bool) -> None:
        pass

    def on_comic_closed(self) -> None:
        pass

    def on_document_reader_closed(self) -> None:
        pass

    def on_wiki_reader_closed(self) -> None:
        pass

    def on_corpus_stats_closed(self) -> None:
        pass

    def on_atlas_closed(self) -> None:
        pass

    def on_ledger_closed(self) -> None:
        pass

    def on_quotes_closed(self) -> None:
        pass

    def on_sound_effects_closed(self) -> None:
        pass

    def on_characters_closed(self) -> None:
        pass

    def on_signs_closed(self) -> None:
        pass

    def on_splashes_closed(self) -> None:
        pass

    def on_silhouettes_closed(self) -> None:
        pass

    def on_irregular_panels_closed(self) -> None:
        pass


@dataclass(frozen=True, slots=True)
class ReaderScreens:
    main_screen: ReaderScreen
    comic_reader_screen: ReaderScreen
    document_reader_screen: DocumentReaderScreen
    wiki_reader_screen: WikiReaderScreen
    corpus_stats_screen: CorpusStatsScreen
    atlas_screen: AtlasScreen
    ledger_screen: QuoteBookScreen
    quotes_screen: QuoteBookScreen
    sound_effects_screen: WallScreen
    characters_screen: WallScreen
    signs_screen: WallScreen
    splashes_screen: WallScreen
    silhouettes_screen: WallScreen
    irregular_panels_screen: WallScreen


@dataclass(frozen=True, slots=True)
class ScreenSwitchers:
    switch_to_settings: Callable[[], None]

    switch_to_comic_book_reader: Callable[[], None]
    close_comic_book_reader: Callable[[], None]

    switch_to_document_reader: SwitchToDocumentReader
    close_document_reader: Callable[[], None]

    switch_to_wiki_reader: SwitchToWikiReader
    close_wiki_reader: Callable[[], None]

    switch_to_corpus_stats: Callable[[], None]
    close_corpus_stats: Callable[[], None]

    switch_to_atlas: Callable[[], None]
    close_atlas: Callable[[], None]

    switch_to_ledger: Callable[[], None]
    close_ledger: Callable[[], None]

    switch_to_quotes: Callable[[], None]
    close_quotes: Callable[[], None]

    switch_to_sound_effects: Callable[[], None]
    close_sound_effects: Callable[[], None]

    switch_to_characters: Callable[[], None]
    switch_to_signs: Callable[[], None]
    switch_to_splashes: Callable[[], None]
    switch_to_silhouettes: Callable[[], None]
    switch_to_irregular_panels: Callable[[], None]
    close_characters: Callable[[], None]
    close_signs: Callable[[], None]
    close_splashes: Callable[[], None]
    close_silhouettes: Callable[[], None]
    close_irregular_panels: Callable[[], None]


class ReaderScreenManager:
    _MAIN_SCREEN_TRANSITIONS: ClassVar[list[TransitionBase]] = [
        NoTransition(duration=0),
        _FadeTransition(),
        _FallOutTransition(),
        _RiseInTransition(),
        SwapTransition(),
        _WipeTransition(),
        SlideTransition(direction="left"),
        CardTransition(direction="left", mode="push"),
    ]
    _READER_SCREEN_TRANSITIONS: ClassVar[list[TransitionBase]] = [
        NoTransition(duration=0),
        _FadeTransition(),
        _FallOutTransition(),
        _RiseInTransition(),
        SwapTransition(),
        _WipeTransition(),
        SlideTransition(direction="right"),
        CardTransition(direction="right", mode="pop"),
    ]

    def __init__(self, open_settings: Callable) -> None:
        self._screen_manager = ScreenManager()
        self._reader_screens: ReaderScreens | None = None

        self.screen_switchers = ScreenSwitchers(
            switch_to_settings=open_settings,
            switch_to_comic_book_reader=self._switch_to_comic_book_reader,
            close_comic_book_reader=self._close_comic_book_reader,
            switch_to_document_reader=self._switch_to_document_reader,
            close_document_reader=self._close_document_reader,
            switch_to_wiki_reader=self._switch_to_wiki_reader,
            close_wiki_reader=self._close_wiki_reader,
            switch_to_corpus_stats=self._switch_to_corpus_stats,
            close_corpus_stats=self._close_corpus_stats,
            switch_to_atlas=self._switch_to_atlas,
            close_atlas=self._close_atlas,
            switch_to_ledger=self._switch_to_ledger,
            close_ledger=self._close_ledger,
            switch_to_quotes=self._switch_to_quotes,
            close_quotes=self._close_quotes,
            switch_to_sound_effects=self._switch_to_sound_effects,
            close_sound_effects=self._close_sound_effects,
            switch_to_characters=self._switch_to_characters,
            switch_to_signs=self._switch_to_signs,
            switch_to_splashes=self._switch_to_splashes,
            switch_to_silhouettes=self._switch_to_silhouettes,
            switch_to_irregular_panels=self._switch_to_irregular_panels,
            close_characters=self._close_characters,
            close_signs=self._close_signs,
            close_splashes=self._close_splashes,
            close_silhouettes=self._close_silhouettes,
            close_irregular_panels=self._close_irregular_panels,
        )

    def add_screens(self, reader_screens: ReaderScreens) -> ScreenManager:
        self._reader_screens = reader_screens
        assert self._reader_screens is not None

        root = self._screen_manager

        root.add_widget(self._reader_screens.main_screen)
        root.add_widget(self._reader_screens.comic_reader_screen)
        root.add_widget(self._reader_screens.document_reader_screen)
        root.add_widget(self._reader_screens.wiki_reader_screen)
        root.add_widget(self._reader_screens.corpus_stats_screen)
        root.add_widget(self._reader_screens.atlas_screen)
        root.add_widget(self._reader_screens.ledger_screen)
        root.add_widget(self._reader_screens.quotes_screen)
        root.add_widget(self._reader_screens.sound_effects_screen)
        root.add_widget(self._reader_screens.characters_screen)
        root.add_widget(self._reader_screens.signs_screen)
        root.add_widget(self._reader_screens.splashes_screen)
        root.add_widget(self._reader_screens.silhouettes_screen)
        root.add_widget(self._reader_screens.irregular_panels_screen)

        root.current = MAIN_READER_SCREEN

        return root

    def _get_next_main_screen_transition(self) -> TransitionBase:
        return pick_transition(self._MAIN_SCREEN_TRANSITIONS)

    def _get_next_reader_screen_transition(self) -> TransitionBase:
        return pick_transition(self._READER_SCREEN_TRANSITIONS)

    def _set_transition(self, transition: TransitionBase, switching_to: str) -> None:
        """Make `transition` the next switch's, first finishing one still running."""
        self._finish_running_transition(switching_to)
        self._screen_manager.transition = transition

    def _finish_running_transition(self, switching_to: str) -> None:
        """Finish a transition still running, before a switch replaces or cuts it short.

        Every switch goes through here, before it opens or tells any screen anything
        (a screen opened first was set up as the outgoing screen, then pulled from the
        window by the stop), including those that keep the transition they find (the
        document reader, By the Numbers, the atlas, the quote books, the walls): Kivy's
        own stop() at the switch fires neither screen's enter/leave, and an overnight soak's walk,
        reopening the document reader within its closing slide, left the log with
        one 'main_screen' left more than entered.

        ScreenManager.on_current stops the transition it holds *then*, so a
        transition swapped out while still animating keeps running: its
        completion removes its own outgoing screen, which by then may be the
        screen the new switch just made current (a comic closed and the next
        opened within the closing transition's 0.4s did exactly that, and the
        reader's next goto-page press crashed on a widget with no window).
        Stopping it here completes it in place, so the tree is settled before
        the switch.
        """
        running = self._screen_manager.transition
        if running.is_active:
            logger.warning(
                f"Screen transition '{running.__class__.__name__}' still running while"
                f" switching to the {switching_to}: finishing it first."
            )
            screen_in, screen_out = running.screen_in, running.screen_out
            running.stop()
            # stop() completes the transition but, unlike an animation that ran
            # its course, fires neither screen's enter/leave; the screens (and
            # the harness pairing their log lines) expect both.
            screen_in.dispatch("on_enter")
            screen_out.dispatch("on_leave")

    def _hand_window_drag_to(self, screen: ReaderScreen) -> None:
        """Point the OS window-drag hit test at ``screen``'s bar while it is up.

        The registered region stays live whatever screen shows, so a full-window
        screen's bar takes it over on the way in (`ReaderScreen.drag_region`) and the
        main bar's gets it back on the way out (`_hand_window_drag_back`). A screen
        with no bar leaves the main bar's in place.
        """
        drag_region = screen.drag_region
        if drag_region is not None:
            set_titlebar_drag_region(drag_region)

    def _hand_window_drag_back(self) -> None:
        """Give the OS window-drag hit test back to the main bar's title area."""
        assert self._reader_screens
        set_titlebar_drag_region(self._reader_screens.main_screen.ids.action_bar.drag_region)

    def _switch_to_comic_book_reader(self) -> None:
        logger.debug("Switching to comic book reader...")

        self._set_transition(self._get_next_reader_screen_transition(), "comic book reader")
        self._screen_manager.current = COMIC_BOOK_READER_SCREEN

        logger.debug(
            f"Using screen transition '{self._screen_manager.transition.__class__.__name__}'."
        )

        assert self._reader_screens
        self._reader_screens.comic_reader_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._hand_window_drag_to(self._reader_screens.comic_reader_screen)
        self._reader_screens.comic_reader_screen.is_active(active=True)

        logger.debug("Comic book reader screen is active.")

    def _close_comic_book_reader(self) -> None:
        logger.debug("Closing comic and switching back to main screen...")

        # Suppress aspect ratio corrections during the window restore that follows closing.
        # On Windows, the transition fires spurious resize events (DPI scaling artifacts)
        # that would otherwise trigger a correction feedback loop.
        app = App.get_running_app()
        if hasattr(app, "suppress_aspect_ratio_correction"):
            app.suppress_aspect_ratio_correction()

        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_comic_closed, log_markers.FROM_COMIC_READER
        )
        self._reader_screens.comic_reader_screen.is_active(active=False)

    def _return_to_main(self, on_closed: Callable[[], None], origin: str) -> None:
        """Go back to the main screen from a full-window one: every close's one sequence.

        The running transition finished first (`_set_transition`), then the window drag
        handed back and the main screen told, before it is made current. Four copies of
        this had drifted: one had dropped the transition line.

        Args:
            on_closed: The main screen's handler for the screen closing.
            origin: Where the main screen came back from, for its log line.

        """
        self._set_transition(self._get_next_main_screen_transition(), "main screen")
        self._hand_window_drag_back()
        on_closed()
        self._screen_manager.current = MAIN_READER_SCREEN
        logger.debug(
            f"Using screen transition '{self._screen_manager.transition.__class__.__name__}'."
        )
        logger.info(log_markers.MAIN_SCREEN_ACTIVE.format(origin=origin))

    def _switch_to_document_reader(
        self,
        doc_dir: Path,
        title: str,
        *,
        resume: bool = False,
        single_page: bool = False,
        chapters: Sequence[DocumentChapter] = (),
    ) -> None:
        logger.debug(log_markers.SWITCHING_TO_DOCUMENT_READER.format(title=title))
        assert self._reader_screens
        self._finish_running_transition("document reader")
        self._reader_screens.document_reader_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.document_reader_screen.open_document(
            doc_dir, title, resume=resume, single_page=single_page, chapters=chapters
        )
        self._hand_window_drag_to(self._reader_screens.document_reader_screen)
        self._screen_manager.current = DOCUMENT_READER_SCREEN
        logger.info(log_markers.DOCUMENT_READER_ACTIVE.format(title=title))

    def _close_document_reader(self) -> None:
        logger.debug("Closing document reader and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_document_reader_closed,
            log_markers.FROM_DOCUMENT_READER,
        )

    def _switch_to_corpus_stats(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_BY_THE_NUMBERS)
        assert self._reader_screens
        self._finish_running_transition("By the Numbers page")
        self._reader_screens.corpus_stats_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.corpus_stats_screen.open()
        self._hand_window_drag_to(self._reader_screens.corpus_stats_screen)
        self._screen_manager.current = CORPUS_STATS_SCREEN
        logger.info(log_markers.BY_THE_NUMBERS_ACTIVE)

    def _close_corpus_stats(self) -> None:
        logger.debug("Closing the By the Numbers page and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_corpus_stats_closed,
            log_markers.FROM_BY_THE_NUMBERS,
        )

    def _switch_to_atlas(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_ATLAS)
        assert self._reader_screens
        self._finish_running_transition("atlas")
        self._reader_screens.atlas_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.atlas_screen.open()
        self._hand_window_drag_to(self._reader_screens.atlas_screen)
        self._screen_manager.current = ATLAS_SCREEN
        logger.info(log_markers.ATLAS_ACTIVE)

    def _close_atlas(self) -> None:
        logger.debug("Closing the atlas and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_atlas_closed,
            log_markers.FROM_ATLAS,
        )

    def _switch_to_ledger(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_LEDGER)
        assert self._reader_screens
        self._finish_running_transition("ledger")
        self._reader_screens.ledger_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.ledger_screen.open()
        self._hand_window_drag_to(self._reader_screens.ledger_screen)
        self._screen_manager.current = LEDGER_SCREEN
        logger.info(log_markers.LEDGER_ACTIVE)

    def _close_ledger(self) -> None:
        logger.debug("Closing the Ledger and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_ledger_closed,
            log_markers.FROM_LEDGER,
        )

    def _switch_to_quotes(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_QUOTES)
        assert self._reader_screens
        self._finish_running_transition("Quotable Barks")
        self._reader_screens.quotes_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.quotes_screen.open()
        self._hand_window_drag_to(self._reader_screens.quotes_screen)
        self._screen_manager.current = QUOTES_SCREEN
        logger.info(log_markers.QUOTES_ACTIVE)

    def _close_quotes(self) -> None:
        logger.debug("Closing Quotable Barks and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_quotes_closed,
            log_markers.FROM_QUOTES,
        )

    def _switch_to_sound_effects(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_SOUND_EFFECTS)
        assert self._reader_screens
        self._finish_running_transition("sound effects")
        self._reader_screens.sound_effects_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.sound_effects_screen.open()
        self._hand_window_drag_to(self._reader_screens.sound_effects_screen)
        self._screen_manager.current = SOUND_EFFECTS_SCREEN
        logger.info(log_markers.SOUND_EFFECTS_ACTIVE)

    def _close_sound_effects(self) -> None:
        logger.debug("Closing the wall of sound effects and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_sound_effects_closed,
            log_markers.FROM_SOUND_EFFECTS,
        )

    def _switch_to_characters(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_CHARACTERS)
        assert self._reader_screens
        self._finish_running_transition("characters")
        self._reader_screens.characters_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.characters_screen.open()
        self._hand_window_drag_to(self._reader_screens.characters_screen)
        self._screen_manager.current = CHARACTERS_SCREEN
        logger.info(log_markers.CHARACTERS_ACTIVE)

    def _switch_to_signs(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_SIGNS)
        assert self._reader_screens
        self._finish_running_transition("signs")
        self._reader_screens.signs_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.signs_screen.open()
        self._hand_window_drag_to(self._reader_screens.signs_screen)
        self._screen_manager.current = SIGNS_SCREEN
        logger.info(log_markers.SIGNS_ACTIVE)

    def _switch_to_splashes(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_SPLASHES)
        assert self._reader_screens
        self._finish_running_transition("splashes")
        self._reader_screens.splashes_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.splashes_screen.open()
        self._hand_window_drag_to(self._reader_screens.splashes_screen)
        self._screen_manager.current = SPLASHES_SCREEN
        logger.info(log_markers.SPLASHES_ACTIVE)

    def _switch_to_silhouettes(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_SILHOUETTES)
        assert self._reader_screens
        self._finish_running_transition("silhouettes")
        self._reader_screens.silhouettes_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.silhouettes_screen.open()
        self._hand_window_drag_to(self._reader_screens.silhouettes_screen)
        self._screen_manager.current = SILHOUETTES_SCREEN
        logger.info(log_markers.SILHOUETTES_ACTIVE)

    def _switch_to_irregular_panels(self) -> None:
        logger.debug(log_markers.SWITCHING_TO_IRREGULAR_PANELS)
        assert self._reader_screens
        self._finish_running_transition("irregular panels")
        self._reader_screens.irregular_panels_screen.app_icon_filepath = (
            self._reader_screens.main_screen.app_icon_filepath
        )
        self._reader_screens.irregular_panels_screen.open()
        self._hand_window_drag_to(self._reader_screens.irregular_panels_screen)
        self._screen_manager.current = IRREGULAR_PANELS_SCREEN
        logger.info(log_markers.IRREGULAR_PANELS_ACTIVE)

    def _close_characters(self) -> None:
        logger.debug("Closing the wall of characters and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_characters_closed,
            log_markers.FROM_CHARACTERS,
        )

    def _close_signs(self) -> None:
        logger.debug("Closing the wall of signs and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_signs_closed,
            log_markers.FROM_SIGNS,
        )

    def _close_splashes(self) -> None:
        logger.debug("Closing the wall of splashes and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_splashes_closed,
            log_markers.FROM_SPLASHES,
        )

    def _close_silhouettes(self) -> None:
        logger.debug("Closing the wall of silhouettes and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_silhouettes_closed,
            log_markers.FROM_SILHOUETTES,
        )

    def _close_irregular_panels(self) -> None:
        logger.debug("Closing the wall of irregular panels and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_irregular_panels_closed,
            log_markers.FROM_IRREGULAR_PANELS,
        )

    def _switch_to_wiki_reader(
        self, bundle: Path, page: Path | None, *, search_text: str | None = None
    ) -> None:
        logger.debug(f'Switching to wiki reader on bundle "{bundle}" (page = "{page}")...')
        assert self._reader_screens
        self._set_transition(self._get_next_reader_screen_transition(), "wiki reader")
        self._reader_screens.wiki_reader_screen.open_wiki(bundle, page, search_text=search_text)
        self._hand_window_drag_to(self._reader_screens.wiki_reader_screen)
        self._screen_manager.current = WIKI_READER_SCREEN

        logger.debug(
            f"Using screen transition '{self._screen_manager.transition.__class__.__name__}'."
        )
        logger.info(log_markers.WIKI_READER_ACTIVE)

    def _close_wiki_reader(self) -> None:
        logger.debug("Closing wiki reader and switching back to main screen...")
        assert self._reader_screens
        self._return_to_main(
            self._reader_screens.main_screen.on_wiki_reader_closed, log_markers.FROM_WIKI_READER
        )

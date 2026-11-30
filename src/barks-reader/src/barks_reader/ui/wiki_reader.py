"""The Carl Barks Wiki screen: the OKF viewer embedded as a top-level app screen.

Hosts an ``okf_reader`` ``OKFViewer`` the way scripts/read_okf.py hosts it
standalone: the Barks knowledge comes from ``barks_reader.core.wiki_integration``
(backgrounds, tables, the story-page gate) plus the app's own fonts and icons
here. The viewer is built lazily on first open — the bundle path is a user
setting and may be absent — and its top bar's corner button closes the screen
(``TopBarSpec.on_close``) instead of quitting the app. A story page's
"Goto Title" action closes the wiki and hands the title to the supplied
``goto_title`` callback — the index screens' ``on_goto_title`` behavior:
select the title in the main tree and set the bottom title view.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.properties import StringProperty  # ty: ignore[import-not-found]
from loguru import logger
from okf_reader.core.actions import PageAction
from okf_reader.ui.viewer import BODY_MAX_WIDTH, CONTENT_PADDING, OKFViewer

from barks_reader.core import log_markers
from barks_reader.core.keys import KEY_ESCAPE, KEY_F, KEY_LEFT, is_escape_key
from barks_reader.core.main_layout import MainLayoutMode, content_aspect_ratio, size_under_bar
from barks_reader.core.reader_utils import COMIC_PAGE_ASPECT_RATIO
from barks_reader.core.wiki_integration import (
    BarksPanelsImageProvider,
    BarksTableRewriter,
    tree_navigable_title,
    wiki_session_path,
    wiki_theme_spec,
    wiki_top_bar_spec,
)

from .action_bar_helpers import ACTION_BAR_SIZE_Y
from .platform_window_utils import WindowManager
from .reader_screens import ReaderScreen

# The article's width cap on the two-page spread (dp): the viewer's own cap left it
# floating in a page's worth of art beside the contents (2026-10-30).
BODY_MAX_WIDTH_SPREAD = 880
# The sidebar and article panels' inset below the top bar on the two-page spread (px):
# from the bar above and from the strip's bottom. The pair is centred in the strip
# (2026-10-31), so the left one is only its smallest margin, for a narrow window.
WIKI_SPREAD_OFFSET_LEFT = 40
WIKI_SPREAD_OFFSET_TOP = 0
WIKI_SPREAD_OFFSET_BOTTOM = 0
# The same inset on the single page, on every side (px).
WIKI_SINGLE_PAGE_OFFSET = 0

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles
    from kivy.uix.widget import Widget

    from barks_reader.core.image_selector import ImageSelector
    from barks_reader.core.reader_settings import ReaderSettings
    from barks_reader.core.wiki_search import WikiSearch

    from .font_manager import FontManager


def wiki_fullscreen_viewer_size(
    window_height: int,
    window_width: int,
    top_bar_height: int,
    aspect_ratio: float = COMIC_PAGE_ASPECT_RATIO,
) -> tuple[int, int]:
    """Return the viewer's (width, height) as a monitor-safe fullscreen strip.

    Mirrors the main/comic screens: the width comes from the window *height* (a
    strip of the content's shape via ``get_win_dimensions``), never from
    ``window_width``, so a multi-monitor fullscreen ``Window.width`` that overshoots
    the visible monitor cannot push the viewer off the right edge. The top bar height
    is carried through so the content area keeps its shape while the whole viewer
    (bar + content) still fills the window vertically.

    Args:
        window_height: The fullscreen window height, in pixels.
        window_width: The fullscreen window width, in pixels (the clamp ceiling).
        top_bar_height: The viewer's top action-bar height, in pixels.
        aspect_ratio: The content's height over its width: a page's, or the pair's on
            the two-page spread (the book's footprint, ``core.main_layout``).

    Returns:
        The (width, height) for the viewer, in pixels.

    """
    return size_under_bar(window_height, window_width, top_bar_height, aspect_ratio)


class _GotoTitleActionProvider:
    """Offer "Goto Title" on wiki story pages (an okf_reader PageActionProvider).

    A page qualifies when the gate maps it to a canonical title with a place in
    the main tree (`tree_navigable_title` — Extras articles are excluded; they
    have no chronological position to navigate to). Running the action hands
    the title to ``goto_title`` (the wiki screen's close-and-navigate handler).
    ``icon_path`` renders the bar button as an icon instead of the label.
    """

    def __init__(self, goto_title: Callable[[Titles], None], icon_path: Path | None = None) -> None:
        self._goto_title = goto_title
        self._icon_path = icon_path

    def action_for(self, frontmatter: dict[str, Any], page_path: Path) -> PageAction | None:
        """Return the "Goto Title" action for a navigable story page, else None."""
        title_enum = tree_navigable_title(frontmatter, page_path)
        if title_enum is None:
            return None
        return PageAction(
            "Goto Title", lambda: self._goto_title(title_enum), icon_path=self._icon_path
        )


class WikiReaderScreen(ReaderScreen):
    """Top-level screen wrapping the OKF viewer on the configured wiki bundle.

    The viewer takes the book's footprint: in fullscreen a strip of the main screen's
    content shape (a page's, or the pair's on the two-page spread), centred; windowed,
    the window, which is already that shape. The app sets ``layout_mode``.
    """

    # The main screen's layout ("single" or "spread"), for the fullscreen strip's shape.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)

    def __init__(
        self,
        reader_settings: ReaderSettings,
        font_manager: FontManager,
        image_selector: ImageSelector,
        profile_dir: Path,
        wiki_search: WikiSearch,
        on_goto_title: Callable[[Titles], None],
        on_close_screen: Callable[[], None],
        **kwargs: str,
    ) -> None:
        super().__init__(**kwargs)

        self._reader_settings = reader_settings
        self._font_manager = font_manager
        self._image_selector = image_selector
        self._profile_dir = profile_dir
        # The session's one wiki index, which the All search shares.
        self._wiki_search = wiki_search
        self._on_goto_title = on_goto_title
        self._on_close_screen = on_close_screen

        self._viewer: OKFViewer | None = None
        self._bundle: Path | None = None

    @property
    def drag_region(self) -> Widget | None:
        """The wiki bar's draggable title area, for the custom-titlebar hit test.

        None until the viewer has been built (`open_wiki`). While this screen
        is up the window's drag region must be this widget, not the main bar's
        (see ``set_titlebar_drag_region``): the two bars lay out differently,
        so the main bar's region would swallow clicks on the wiki's buttons.
        """
        return None if self._viewer is None else self._viewer.bar_drag_region

    def open_wiki(
        self, bundle: Path, page: Path | None = None, *, search_text: str | None = None
    ) -> None:
        """Show the wiki, building the viewer on first open (or on a bundle change).

        Lazy so an unconfigured or missing bundle costs the app nothing at
        startup; a changed bundle-path setting swaps the viewer for a fresh one.

        Args:
            bundle: The wiki OKF bundle directory.
            page: A bundle page to land on; None keeps/restores the current page.
            search_text: Text for the search box to take, with the keyboard, as if
                typed (the All search's "more wiki pages").

        """
        if self._viewer is None or bundle != self._bundle:
            self._build_viewer(bundle, start_page=page)
        else:
            # Re-root the history at the landing page so Back from it exits the
            # reader (via on_exit) rather than walking a previous visit's trail.
            self._viewer.reset_to(page)
        # While this screen is up, route the window's back keys here and keep the
        # viewer sized to the window; unbind both on close. Unbind first so a
        # re-open without an intervening close can't double-bind.
        Window.unbind(on_key_down=self._on_key_down, on_resize=self._apply_viewer_sizing)
        Window.bind(on_key_down=self._on_key_down, on_resize=self._apply_viewer_sizing)
        # Size now so a wiki opened while already fullscreen is a strip on frame one,
        # then again on the next frame: at open the host screen's layout may not have
        # settled and no resize event follows to correct a strip centered against a
        # transient geometry, so a deferred re-apply re-pins it once things settle.
        self._apply_viewer_sizing()
        Clock.schedule_once(self._apply_viewer_sizing)
        # Start the search index now, not at the search box's first focus: the build
        # reads every page (over 5 s on the Windows VM), and begun at a tap on the box
        # it was still going when a query had been typed. A frame on, so the landing
        # page draws first; the viewer builds it once, so a re-open costs nothing.
        Clock.schedule_once(self._warm_search)
        if search_text is not None:
            # A frame on too: the box takes the keyboard once the screen is up.
            Clock.schedule_once(partial(self._search_for, search_text))
        logger.info(f'Wiki reader opened (page = "{page}").')

    def _search_for(self, text: str, *_args: object) -> None:
        """Put `text` in the viewer's search box, with the keyboard (see open_wiki)."""
        if self._viewer is not None:
            self._viewer.search_for(text)

    def _warm_search(self, *_args: object) -> None:
        """Start the viewer's search index (see open_wiki); built once per viewer."""
        if self._viewer is not None:
            self._viewer.warm_search()

    def close(self) -> None:
        """Save the reading position and hand control back to the main screen.

        The single exit funnel: the corner Quit button, "Goto Title", and Back at
        the history root all route here, so unbinding the keyboard here covers
        every way out.
        """
        logger.debug("Wiki reader closing.")
        Window.unbind(on_key_down=self._on_key_down, on_resize=self._apply_viewer_sizing)
        self.save_session()
        self._on_close_screen()

    def on_layout_mode(self, _instance: Widget, _mode: str) -> None:
        """Re-shape the strip and reset Contrast for the new layout (nothing before an open)."""
        self._apply_viewer_sizing()
        self._apply_layout_contrast()

    def _apply_viewer_sizing(self, *_args: object) -> None:
        """Shape this screen to a monitor-safe centred strip in fullscreen, else fill.

        Bound to the window's resize while this screen is up (and called once on
        open). This mirrors the main screen exactly (``<MainScreen>`` sets
        ``pos_hint`` centre + a strip size): in fullscreen *this screen* becomes a
        comic-aspect strip whose width is derived from the window height (see
        ``wiki_fullscreen_viewer_size``, immune to a multi-monitor ``Window.width``)
        and is centred via ``pos_hint``; the viewer just fills the screen. Sizing
        and centring the *screen* — not the viewer inside it — is what fixes the
        off-centre bug: previously the viewer was centred within a screen whose own
        size/pos still raced from full-window to strip, landing the viewer off to
        one side. In windowed mode the app already constrains the window, so the
        screen fills the manager. This never touches ``Window.fullscreen``: the
        wiki inherits the caller's window mode.
        """
        if self._viewer is None:
            return
        on_the_spread = self.layout_mode == MainLayoutMode.SPREAD.value
        self._viewer.set_body_max_width(BODY_MAX_WIDTH_SPREAD if on_the_spread else BODY_MAX_WIDTH)
        self._viewer.set_centre_block(on_the_spread)
        if on_the_spread:
            self._viewer.set_content_padding(
                WIKI_SPREAD_OFFSET_LEFT,
                WIKI_SPREAD_OFFSET_TOP,
                CONTENT_PADDING,
                WIKI_SPREAD_OFFSET_BOTTOM,
            )
        else:
            self._viewer.set_content_padding(*(WIKI_SINGLE_PAGE_OFFSET,) * 4)
        if WindowManager.is_fullscreen_now():
            self.size_hint = (None, None)
            self.pos_hint = {"center_x": 0.5, "center_y": 0.5}
            self.size = wiki_fullscreen_viewer_size(
                Window.height,
                Window.width,
                ACTION_BAR_SIZE_Y,
                content_aspect_ratio(MainLayoutMode(self.layout_mode)),
            )
            logger.debug(
                log_markers.WIKI_STRIP.format(size=tuple(self.size), layout=self.layout_mode)
            )
        else:
            # Fill the manager again (clearing any strip shape from a prior open).
            self.size_hint = (1, 1)
            self.pos_hint = {}
        # The viewer fills this screen, whichever shape it has.
        self._viewer.size_hint = (1, 1)
        self._viewer.pos_hint = {}

    def _on_key_down(
        self, _window: object, key: int, _scancode: int, _codepoint: str, modifiers: list[str]
    ) -> bool:
        """Route keys to the viewer: Ctrl+F, its own navigation, then Alt+Left back.

        Escape honors the user-configured alternate Escape via ``is_escape_key``
        and is handled inside the viewer: it unwinds an active search, else
        toggles the keyboard focus up to the viewer's top bar — where Enter on
        the Back button goes back, and at the history root exits the reader
        (the viewer's on_exit). Consuming (returning True) keeps the key from
        leaking to the main screen's handler.

        Most keys go to ``OKFViewer.handle_key`` (page scrolling, link traversal,
        sidebar navigation, footnote-popup dismissal, the Escape ladder); what it
        refuses falls through to the Alt+Left back handling, unchanged.
        """
        if self._viewer is None:
            return False
        if key == KEY_F and "ctrl" in modifiers:
            self._viewer.focus_search()
            return True
        # While the search field owns the keyboard, keystrokes must reach it: only
        # a real Escape acts (backing out of the search). The user-configurable
        # alternate Escape is often an ordinary letter (e.g. "r") and must still
        # type into the field, and Alt+Left must not be stolen mid-typing.
        if self._viewer.search_focused:
            if key == KEY_ESCAPE:
                self._viewer.escape_search()
                return True
            # The viewer takes Down out of the box and refuses the rest, which the
            # field then types.
            return self._viewer.handle_key(key, set(modifiers))
        # Translate the alternate Escape to the real keycode before delegating,
        # so the viewer's own Escape handling (footnote popup, search unwind,
        # the top-bar focus toggle) — which knows nothing of the barks-side
        # configuration — honors it too.
        nav_key = KEY_ESCAPE if is_escape_key(key) else key
        if self._viewer.handle_key(nav_key, set(modifiers)):
            return True
        return self._handle_nav_key(key, modifiers)

    def _handle_nav_key(self, key: int, modifiers: list[str]) -> bool:
        """Handle Alt+Left back-navigation when the search field is not focused."""
        assert self._viewer is not None
        if key == KEY_LEFT and "alt" in modifiers:
            self._viewer.go_back()
            return True
        return False

    def save_session(self) -> None:
        """Persist the reading position (a no-op before the first open).

        Besides `close`, the app calls this from its stop hook, so quitting
        while the wiki screen is open doesn't lose the resume point.
        """
        if self._viewer is not None:
            self._viewer.save_session()

    def _goto_title(self, title: Titles) -> None:
        # Land the user on the main screen with the title selected in the tree
        # and shown in the bottom title view — the reading controls live there.
        self.close()
        logger.info(log_markers.WIKI_GOTO_TITLE.format(name=title.name))
        self._on_goto_title(title)

    def _build_viewer(self, bundle: Path, start_page: Path | None = None) -> None:
        logger.info(f'Building wiki viewer for bundle "{bundle}".')
        outgoing = self._viewer
        if outgoing is not None:
            outgoing.save_session()  # the outgoing bundle's position survives
        # The shared bar builder; on_close leaves this screen instead of
        # stopping the app. The title markup bakes in the current font size
        # (built lazily at first open, when the window height is settled).
        incoming = OKFViewer(
            bundle,
            start_page=start_page,
            image_provider=BarksPanelsImageProvider(self._reader_settings, self._image_selector),
            table_rewriter=BarksTableRewriter(),
            action_provider=_GotoTitleActionProvider(
                self._goto_title,
                self._reader_settings.sys_file_paths.get_barks_reader_goto_title_icon_file(),
            ),
            top_bar=wiki_top_bar_spec(
                self._font_manager, self._reader_settings.sys_file_paths, on_close=self.close
            ),
            theme=wiki_theme_spec(),
            state_path=wiki_session_path(self._profile_dir, bundle),
            search_provider=self._wiki_search.searcher_for(bundle),
            on_exit=self.close,
        )
        # Only now: had the new bundle's viewer failed to build, the old one is still
        # on show, and still the one its bundle opens.
        if outgoing is not None:
            self.remove_widget(outgoing)
        self._viewer = incoming
        self._bundle = bundle
        self.add_widget(incoming)
        self._apply_layout_contrast()

    def _apply_layout_contrast(self) -> None:
        """Start the Contrast toggle down on the two-page spread, up on the single page.

        The spread's wide window puts a page's worth of art beside the article, and
        the darker scrims read better over it (2026-10-30). A press on the toggle
        still overrides it until the viewer is rebuilt or the layout changes.
        """
        if self._viewer is not None:
            self._viewer.set_contrast(self.layout_mode == MainLayoutMode.SPREAD.value)


def get_wiki_reader_screen(
    screen_name: str,
    reader_settings: ReaderSettings,
    font_manager: FontManager,
    image_selector: ImageSelector,
    profile_dir: Path,
    wiki_search: WikiSearch,
    on_goto_title: Callable[[Titles], None],
    on_close_screen: Callable[[], None],
) -> WikiReaderScreen:
    """Build the wiki reader screen (no kv file — the viewer renders itself)."""
    return WikiReaderScreen(
        reader_settings,
        font_manager,
        image_selector,
        profile_dir,
        wiki_search,
        on_goto_title,
        on_close_screen,
        name=screen_name,
    )

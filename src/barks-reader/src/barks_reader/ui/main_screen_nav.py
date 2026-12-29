from __future__ import annotations

import time
from enum import Enum, auto
from typing import TYPE_CHECKING, Final, Protocol

from kivy.clock import Clock
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.focus_cursors import next_index_toward
from barks_reader.core.key_repeat import KeyRepeatDetector
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_UP,
    is_escape_key,
)
from barks_reader.core.navigation import BottomScreen, NavigationModel

from .reader_keyboard_nav import clear_focus_highlight, draw_focus_highlight
from .tree_view_nodes import (
    BaseTreeViewNode,
    ButtonTreeViewNode,
    TitleTreeViewNode,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.uix.screenmanager import Screen

    from .history_screen import HistoryScreen
    from .index_screen import IndexScreen
    from .screen_bundle import ScreenBundle
    from .search_screen import SearchScreen
    from .statistics_screen import StatisticsScreen
    from .tree_view_manager import TreeViewManager

_BOTTOM_FOCUS_HIGHLIGHT_GROUP = "bottom_focus_highlight"

# Successive tree-move key presses closer together than this are treated as rapid
# scrolling: the expensive title-view render is deferred until the presses settle.
_TITLE_RENDER_DEBOUNCE_SECS: Final = 0.2


class TriggerEvent(Protocol):
    """A restartable one-shot timer (matches `kivy.clock.ClockEvent`)."""

    def __call__(self) -> None:
        """Start the timer, or start it again."""

    def cancel(self) -> None:
        """Stop the timer if it is pending."""


type TriggerFactory = Callable[[Callable[[float], None], float], TriggerEvent]


class _FocusRegion(Enum):
    TREE = auto()
    BOTTOM = auto()


class MainScreenNavigation:
    """Handles keyboard/focus navigation for MainScreen (composition helper)."""

    def __init__(
        self,
        screens: ScreenBundle,
        tree_view_manager: TreeViewManager,
        bottom_base_view_screen: Screen,
        enter_menu_mode: Callable[[], None],
        handle_menu_key: Callable[[int], bool],
        is_in_menu_mode: Callable[[], bool],
        *,
        trigger_factory: TriggerFactory | None = None,
        now_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._screens = screens
        self._tree_view_screen = screens.tree_view
        self._tree_view_manager = tree_view_manager
        self._bottom_title_view_screen = screens.bottom_title_view
        self._fun_image_view_screen = screens.fun_image_view
        self._main_index_screen = screens.main_index
        self._speech_index_screen = screens.speech_index
        self._names_index_screen = screens.names_index
        self._locations_index_screen = screens.locations_index
        self._statistics_screen = screens.statistics
        self._history_screen = screens.history
        self._search_screen = screens.search
        # The screens Enter on a tree node moves the keys into, by the model's name for
        # each (`NavigationModel.bottom_screen_on_enter`).
        self._bottom_screens: dict[BottomScreen, HistoryScreen | IndexScreen | StatisticsScreen] = {
            BottomScreen.MAIN_INDEX: self._main_index_screen,
            BottomScreen.SPEECH_INDEX: self._speech_index_screen,
            BottomScreen.NAMES_INDEX: self._names_index_screen,
            BottomScreen.LOCATIONS_INDEX: self._locations_index_screen,
            BottomScreen.STATISTICS: self._statistics_screen,
            BottomScreen.HISTORY: self._history_screen,
        }
        self._search_screen.on_request_nav_focus = self._claim_bottom_focus_for_search
        self._bottom_base_view_screen = bottom_base_view_screen
        self._enter_menu_mode = enter_menu_mode
        self._handle_menu_key = handle_menu_key
        self._is_in_menu_mode = is_in_menu_mode

        self._focus_region = _FocusRegion.TREE
        self._focus_region_before_reader: _FocusRegion | None = None
        self._back_to_last_result = False
        # Sub-stop of the TREE region: focus parked on the top-view goto arrow.
        self._top_goto_focused = False

        factory: TriggerFactory = trigger_factory or Clock.create_trigger
        self._title_render_trigger = factory(
            self._on_title_render_timeout, _TITLE_RENDER_DEBOUNCE_SECS
        )
        self._tree_key_repeat = KeyRepeatDetector(now_fn, _TITLE_RENDER_DEBOUNCE_SECS)
        self._pending_view_node: BaseTreeViewNode | None = None

    @property
    def is_in_bottom_focus(self) -> bool:
        """Whether the keys are with the bottom view rather than the tree."""
        return self._focus_region == _FocusRegion.BOTTOM

    def on_bottom_screen_visibility_changed(self) -> None:
        """Exit bottom focus if the active bottom screen is no longer visible."""
        if self._focus_region != _FocusRegion.BOTTOM:
            return
        if not self._a_bottom_screen_is_visible():
            self.exit_bottom_focus()
            logger.debug("Auto-exited bottom focus: active screen no longer visible.")

    def save_focus_before_reader(self, *, back_to_last_result: bool = False) -> None:
        """Save the focus region before a reader screen (comic or wiki) takes over.

        Args:
            back_to_last_result: Whether the reader's close puts the keys back on the
                search result that opened it (an All search's wiki row), not the box.

        """
        # The top-goto arrow is a TREE sub-mode; clear its ring so it isn't stranded on
        # the hidden tree screen while the reader is open (region restores to the tree).
        if self._top_goto_focused:
            self._exit_top_goto_focus()
        self._back_to_last_result = back_to_last_result
        self._focus_region_before_reader = self._focus_region
        logger.debug(f"Saved focus before reader screen: {self._focus_region_before_reader}.")

    def forget_focus_before_reader(self) -> None:
        """Drop the focus region saved for a reader that did not open after all.

        Its close never comes, so the region stayed saved, and was put back on the
        close of whichever reader opened next without saving one (the wiki from the
        tree): the keys on the bottom view, where they had not been.
        """
        self._focus_region_before_reader = None
        self._back_to_last_result = False

    def restore_focus_after_reader(self) -> None:
        """Restore the focus region saved before a reader screen (comic or wiki) opened."""
        logger.debug(f"Focus after reader screen: {self._focus_region_before_reader}.")
        if self._focus_region_before_reader == _FocusRegion.BOTTOM:
            if self._back_to_last_result and self._search_screen.is_visible:
                self._claim_bottom_focus()
                self._search_screen.enter_nav_focus_at_last_result(self.exit_bottom_focus)
            else:
                self.enter_bottom_focus()
        self._focus_region_before_reader = None
        self._back_to_last_result = False

    def handle_key(self, key: int) -> bool:
        """Send a key to the menu, an open list, the bottom view or the tree, whichever has them.

        Args:
            key: The key's code.

        Returns:
            True if the key was used.

        """
        if self._is_in_menu_mode():
            return self._handle_menu_key(key)
        if self._take_key_onto_an_open_list(key):
            return True
        if self._focus_region == _FocusRegion.BOTTOM:
            return self._handle_bottom_key(key)
        return self._handle_tree_key(key)

    def _handle_tree_key(self, key: int) -> bool:
        if self._top_goto_still_has_the_keys():
            return self._handle_top_goto_key(key)
        if is_escape_key(key):
            self._enter_menu_mode()
        elif key == KEY_UP:
            self._tree_nav_up()
        elif key == KEY_DOWN:
            self._tree_nav_move(1)
        elif key == KEY_LEFT:
            self._tree_nav_collapse_to_parent()
        elif key == KEY_RIGHT:
            # Move focus into the visible bottom screen (e.g. the title panel widgets),
            # shown first if a held key left it waiting: the keys went onto the title
            # before, and Enter on its portal opened that one.
            self._show_pending_view_now()
            self.enter_bottom_focus()
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._tree_nav_activate()
        else:
            return False
        return True

    def _tree_nav_up(self) -> None:
        """Move up the tree, or from its first node onto the top-view goto arrow.

        The arrow takes the keys only when it has a title; otherwise the normal move
        (which selects the last node when nothing is selected) is preserved.
        """
        if not self._at_first_tree_node():
            self._tree_nav_move(-1)
        elif self._tree_view_screen.is_top_goto_active:
            self._enter_top_goto_focus()
        else:
            # Logged so a driver waiting on Up's outcome has a line either way.
            logger.debug(log_markers.TOP_GOTO_ARROW_INACTIVE)
            self._tree_nav_move(-1)

    # --- Top-view goto arrow (a focus sub-stop of the TREE region) ---

    def _top_goto_still_has_the_keys(self) -> bool:
        """Return whether the keys are on the top-view arrow, and it still has a title.

        A mouse can take the title away under the ring (a click on a tree node, Change
        Pics): the ring was stranded there, and Enter fired a goto with no title. The
        ring is dropped then, and the key is the tree's again.
        """
        if not self._top_goto_focused:
            return False
        if self._tree_view_screen.is_top_goto_active:
            return True
        self._exit_top_goto_focus()
        return False

    def _at_first_tree_node(self) -> bool:
        """Return whether a node is selected and it is the first visible tree node."""
        selected = self._tree_view_screen.get_selected_node()
        if selected is None:
            return False
        visible = self._tree_view_screen.get_visible_nodes()
        return bool(visible) and selected is visible[0]

    def _handle_top_goto_key(self, key: int) -> bool:
        """Handle keys while focus is parked on the top-view goto arrow.

        Enter fires it. Down or Escape returns to the tree (Escape here is a
        within-region "back", mirroring the index items->alphabet edge, so it does not
        open the menu). The arrow is a single button, so Up/Left/Right are swallowed.
        """
        if key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._activate_top_goto()
        elif key == KEY_DOWN or is_escape_key(key):
            self._exit_top_goto_focus()
        elif key in (KEY_UP, KEY_LEFT, KEY_RIGHT):
            pass  # Single button: nowhere to move.
        else:
            return False
        return True

    def _enter_top_goto_focus(self) -> None:
        self._top_goto_focused = True
        self._tree_view_screen.enter_top_goto_focus()
        logger.debug(log_markers.ENTERED_TOP_GOTO_ARROW)

    def _exit_top_goto_focus(self) -> None:
        self._top_goto_focused = False
        self._tree_view_screen.exit_top_goto_focus()
        logger.debug("Exited top-view goto arrow focus.")

    def _activate_top_goto(self) -> None:
        # Clear the ring first, then fire. Activation flows through on_goto_title ->
        # _on_goto_top_view_title, which itself lands portal focus, so don't schedule
        # a portal hand-off here (that would double up).
        self._exit_top_goto_focus()
        self._tree_view_screen.activate_top_goto()

    def _handle_bottom_key(self, key: int) -> bool:
        nav_screen = self._get_active_nav_screen()
        if nav_screen is not None:
            handled = nav_screen.handle_key(key)
            # A key that navigated to a title (index/history/search result activation)
            # swaps this nav screen out for the title view; hand keyboard focus to the
            # title portal so it doesn't vanish inside the panel. Only worth scheduling
            # when the key actually did something — an unhandled key never swaps screens.
            if handled:
                self._schedule_title_view_focus_handoff(nav_screen)
            return handled
        # The fun view takes precedence when it and the title view are co-visible.
        if not self._fun_image_view_screen.is_visible and self._bottom_title_view_screen.is_visible:
            if not self._bottom_title_view_screen.is_nav_active:
                # The title view can become the active bottom screen without going through
                # enter_bottom_focus (e.g. the fun view's goto-title): activate lazily.
                self._bottom_title_view_screen.enter_nav_focus(self.exit_bottom_focus)
            return self._bottom_title_view_screen.handle_key(key)
        # The fun view owns its own keyboard nav (arrow, filter button, and the
        # image-type options menu), Escape included: with its options menu open,
        # Escape closes the menu, and only at the top level does it ask to leave
        # (through the exit request it was entered with). It has to see the key
        # BEFORE the bare-Escape fallback below, or the menu could never be closed
        # from the keyboard. A goto from it lands portal focus via
        # _on_goto_fun_view_title, so no hand-off is scheduled here.
        if self._fun_image_view_screen.is_visible and self._fun_image_view_screen.handle_key(key):
            return True
        if is_escape_key(key):
            self.exit_bottom_focus()
            return True
        return False

    def _get_active_nav_screen(
        self,
    ) -> HistoryScreen | IndexScreen | StatisticsScreen | SearchScreen | None:
        """Return the currently visible bottom screen that supports keyboard navigation."""
        return next((s for s in self._screens.keyboard_nav_screens if s.is_visible), None)

    def enter_bottom_focus(self) -> None:
        """Give the keys to the bottom view on show, if there is one."""
        if not self._a_bottom_screen_is_visible():
            return
        self._claim_bottom_focus()
        nav_screen = self._get_active_nav_screen()
        if nav_screen is not None:
            nav_screen.enter_nav_focus(self.exit_bottom_focus)
        elif self._fun_image_view_screen.is_visible:
            # The fun view owns its keyboard nav (and keeps precedence over the title
            # view); entering it shows the focus ring on its first actionable control.
            self._fun_image_view_screen.enter_nav_focus(self.exit_bottom_focus)
        elif self._bottom_title_view_screen.is_visible:
            self._bottom_title_view_screen.enter_nav_focus(self.exit_bottom_focus)
        logger.debug(log_markers.ENTERED_BOTTOM_FOCUS)

    def _claim_bottom_focus_for_search(self) -> None:
        """Move the focus region to the search screen at its own request.

        Fired when Enter in a search input lands with nav inactive (mouse-click flow).
        Mirrors `enter_bottom_focus` but skips `enter_nav_focus`, which would stomp the
        focus state the search screen has just set up.
        """
        if not self._search_screen.is_visible:
            return
        self._claim_bottom_focus()
        self._search_screen.adopt_nav_focus(self.exit_bottom_focus)
        logger.debug(log_markers.ENTERED_BOTTOM_FOCUS_FOR_SEARCH)

    def take_keys_to_a_pressed_search_box(self) -> None:
        """Move the keys to the search screen for a key leaving a box a mouse pressed.

        A box pressed by mouse or touch is focused with the keys still on the tree, so
        the Down that leaves it for the results moved the tree's selection instead.
        The keys already on the bottom screen, or on the menu, stay where they are.
        """
        if self._focus_region == _FocusRegion.BOTTOM or self._is_in_menu_mode():
            return
        self._claim_bottom_focus_for_search()

    def _a_bottom_screen_is_visible(self) -> bool:
        return any(screen.is_visible for screen in self._screens.bottom_screens)

    def _claim_bottom_focus(self) -> None:
        """Make the bottom screen the keys' region, its own focus state left to it."""
        self._focus_region = _FocusRegion.BOTTOM
        self._update_bottom_focus_highlight()

    def _take_key_onto_an_open_list(self, key: int) -> bool:
        """Take the keys onto a list a mouse opened on a bottom screen; Escape closes it.

        The word statistics list and the speaker list open on a mouse press with the
        keys none the wiser: left alone, the keys moved on behind the open list, and
        Enter on its button opened it again (which Kivy refused, before the shared
        dropdown learnt to count one open as opened). The first key only lands the
        ring on the list, as the dots menu does.
        """
        for screen in (self._statistics_screen, self._search_screen):
            if not (screen.is_visible and screen.has_list_open_without_the_keys()):
                continue
            if is_escape_key(key):
                screen.close_open_list()
            else:
                self._claim_bottom_focus()
                screen.take_keys_onto_open_list(self.exit_bottom_focus)
                logger.debug(log_markers.OPEN_LIST_ADOPTED)
            return True
        return False

    def exit_bottom_focus(self) -> None:
        """Take the keys back from the bottom view to the tree."""
        nav_screen = self._get_active_nav_screen()
        if nav_screen is not None:
            nav_screen.exit_nav_focus()
        self._bottom_title_view_screen.exit_nav_focus()
        self._fun_image_view_screen.exit_nav_focus()
        self._focus_region = _FocusRegion.TREE
        self._clear_bottom_focus_highlight()
        logger.debug(log_markers.EXITED_BOTTOM_FOCUS)

    def _update_bottom_focus_highlight(self) -> None:
        draw_focus_highlight(self._bottom_base_view_screen, _BOTTOM_FOCUS_HIGHLIGHT_GROUP)

    def _clear_bottom_focus_highlight(self) -> None:
        clear_focus_highlight(self._bottom_base_view_screen, _BOTTOM_FOCUS_HIGHLIGHT_GROUP)

    def _tree_nav_move(self, delta: int) -> None:
        visible = self._tree_view_screen.get_visible_nodes()
        if not visible:
            return
        selected = self._tree_view_screen.get_selected_node()
        selected_idx = visible.index(selected) if selected in visible else None
        idx = next_index_toward(len(visible), selected_idx, delta)
        rapid = self._tree_key_repeat.is_rapid()

        node = visible[idx]
        # A step: Go Back does not return to a row the arrows walked over.
        with self._tree_view_screen.stepping():
            self._tree_view_screen.select_node(node)
        self._tree_view_manager.scroll_to_node(node)
        if not self._has_view_of_its_own(node):
            return  # a closed node passed on the way changes nothing
        if rapid or self._pending_view_node is not None:
            # Rapid scrolling (held key): defer the expensive view render until the key
            # presses settle.
            self._pending_view_node = node
            self._title_render_trigger.cancel()
            self._title_render_trigger()
        else:
            self._render_view_of(node)

    def _has_view_of_its_own(self, node: BaseTreeViewNode) -> bool:
        return NavigationModel.is_title(node.destination) or self._open_group(node) is not None

    def _render_view_of(self, node: BaseTreeViewNode) -> None:
        """Show the view of `node`, a title or an open group, arrived on by the keys."""
        if isinstance(node, TitleTreeViewNode):
            self._tree_view_manager.render_title_node(node)
        elif (group := self._open_group(node)) is not None:
            # The view follows what is opened, and a click opens; the keys only move.
            # Arriving on an open group node (the tag over the titles just walked, say)
            # shows its view all the same, as booting on it does: it stayed on the last
            # title's otherwise.
            self._tree_view_manager.set_view_state_for_node(group)

    @staticmethod
    def _open_group(node: BaseTreeViewNode) -> ButtonTreeViewNode | None:
        """Return `node` as an open group node with a view of its own, else None."""
        if (
            isinstance(node, ButtonTreeViewNode)  # a title row is not one
            and node.is_open
            and node.nodes
            and node.destination is not None
        ):
            return node
        return None

    def _on_title_render_timeout(self, _dt: float) -> None:
        node, self._pending_view_node = self._pending_view_node, None
        if node is not None and self._tree_view_screen.get_selected_node() is node:
            self._render_view_of(node)

    def _show_pending_view_now(self) -> None:
        """Show the view a held key left waiting, without waiting for its timeout."""
        self._title_render_trigger.cancel()
        self._on_title_render_timeout(0)

    def _cancel_pending_title_render(self) -> None:
        self._title_render_trigger.cancel()
        self._pending_view_node = None

    def _enter_nav_screen_bottom_focus(
        self,
        screen: HistoryScreen | IndexScreen | StatisticsScreen,
        node: BaseTreeViewNode,
    ) -> None:
        if screen.is_visible:
            self.enter_bottom_focus()
        else:
            self._tree_view_manager.activate_node(node, by_enter=True)
            Clock.schedule_once(lambda _dt: self.enter_bottom_focus(), 0)

    def _tree_nav_activate(self) -> None:
        # A still-pending debounced render means the bottom title view has not yet
        # caught up to the selected node. Capture that before cancelling, so the title
        # branch below knows whether the bottom view actually needs a (re-)render.
        title_render_pending = self._pending_view_node is not None
        self._cancel_pending_title_render()

        selected = self._tree_view_screen.get_selected_node()
        if selected is None:
            return

        # A node whose bottom screen has keys of its own: straight into it.
        bottom_screen = NavigationModel.bottom_screen_on_enter(selected.destination)
        if bottom_screen is not None:
            self._enter_nav_screen_bottom_focus(self._bottom_screens[bottom_screen], selected)
            return

        if isinstance(selected, TitleTreeViewNode):
            # The bottom title view already reflects the selected title from tree
            # navigation, so re-rendering it here would needlessly re-roll the top-view
            # image — a jarring flash after Enter. Only render when a debounced render
            # was still pending, i.e. the bottom view is genuinely behind the selection.
            if title_render_pending:
                self._tree_view_manager.render_title_node(selected, scroll_to=True)
            # Enter on a title moves focus into the bottom title panel, landing on the
            # portal (the read action); a second Enter there opens the comic reader.
            # Deferred a frame so any pending panel render settles first.
            Clock.schedule_once(lambda _dt: self._enter_title_view_focus_at_portal(), 0)
            return

        # Same toggle-in-place behavior as a mouse click: selection stays on the
        # node; Down then reaches the first child of a newly opened parent.
        self._tree_view_manager.activate_node(selected, by_enter=True)
        if self._search_screen.is_visible:
            Clock.schedule_once(lambda _dt: self.enter_bottom_focus(), 0)

    def _enter_title_view_focus_at_portal(self) -> None:
        """Enter bottom focus on the title panel with the portal (read action) focused."""
        if not self._bottom_title_view_screen.is_visible:
            logger.debug("Title portal focus skipped: the title view is not visible.")
            return
        self._claim_bottom_focus()
        self._bottom_title_view_screen.enter_nav_focus_at_portal(self.exit_bottom_focus)
        logger.debug(log_markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL)

    def focus_title_view_portal_after_wiki_goto(self) -> None:
        """Land keyboard focus on the title portal after the wiki's "Goto Title" button.

        The wiki reader closes first — restoring bottom focus onto the previous title's
        wiki-page button — and then navigates here. Only when that restore left us in
        bottom focus (a keyboard context) do we override it, forcing focus onto the
        portal (the read action) for the chosen comic once its render settles a frame
        later. A normal wiki close (no goto) never reaches here, so it keeps landing on
        the "Goto wiki page" button as before.

        A wiki opened from an All search row gave the keys back to that row as it
        closed. The title view has taken the search screen's place since, so the
        search screen gives them up here: left believing it had them, it later drew
        a ring on a result while the arrows still moved the tree.
        """
        if self._focus_region != _FocusRegion.BOTTOM:
            return
        if self._search_screen.is_nav_active:
            self._search_screen.exit_nav_focus()
        Clock.schedule_once(lambda _dt: self._enter_title_view_focus_at_portal(), 0)

    def focus_title_portal_after_goto(self, *, keyboard_initiated: bool) -> None:
        """Land keyboard focus on the title portal after a deliberate goto-title.

        Covers the action-bar app icon and the top-view/fun-view goto arrows, each of
        which can be fired by the keyboard or by the mouse.

        A keyboard activation deliberately navigates to the title, so — unlike the
        passive goto hand-offs that only fire when already in bottom (keyboard) focus —
        it always hands focus to the portal (the read action), whatever the prior focus
        region. Deferred a frame so the title view's swap-in settles first.

        A mouse click means mouse mode: the title view is revealed with no keyboard
        focus ring, and any ring a previous keyboard context left behind is dropped.
        """
        if not keyboard_initiated:
            logger.debug("Mouse-initiated goto-title: staying in mouse mode.")
            if self._focus_region == _FocusRegion.BOTTOM:
                # The fun view's arrow lives inside the bottom panel, so the click never
                # reached MainScreen's "touch outside the panel" exit; drop focus here.
                self.exit_bottom_focus()
            if self._top_goto_focused:
                self._exit_top_goto_focus()
            return
        logger.debug("Keyboard-initiated goto-title: handing focus to the title portal.")
        Clock.schedule_once(lambda _dt: self._enter_title_view_focus_at_portal(), 0)

    def focus_title_portal_after_popup_goto(
        self, screen: IndexScreen | SearchScreen, *, keyboard_initiated: bool
    ) -> None:
        """Land keyboard focus on the title portal after a popup-driven goto-title.

        A speech-bubble popup owns the keyboard while open, so selecting a bubble
        navigates to its title without passing through ``_handle_bottom_key`` — the
        path that normally hands keyboard focus to the portal. Re-use that hand-off
        here (exiting the screen's own focus) so a popup goto lands on the read action
        just like a keyboard goto from the index grid or a search result. No-ops unless we were in
        bottom (keyboard) focus, matching every other goto-title hand-off.

        A bubble pressed by the mouse is mouse mode, and drops that focus instead.

        Args:
            screen: The search or index screen whose bubble was pressed.
            keyboard_initiated: Whether Enter pressed the bubble, not the mouse or a touch.

        """
        if keyboard_initiated:
            self._schedule_title_view_focus_handoff(screen)
        else:
            self.drop_focus_after_mouse_goto(screen)

    def drop_focus_after_mouse_goto(self, screen: IndexScreen | SearchScreen) -> None:
        """Leave bottom focus, if in it, for a click on `screen` that shows a title or the wiki.

        The focus may be there with no key ever pressed to move it: opening the search
        puts the keys in its box, and no press inside the bottom panel takes them out.
        The close of the title's comic then drew a ring on the portal, and the wiki's on
        the row clicked.

        Args:
            screen: The search or index screen clicked.

        """
        if self._focus_region == _FocusRegion.BOTTOM:
            # The region's exit asks the screen on show, and would leave this one, hidden
            # by now if a title took its place, believing it had the keys.
            screen.exit_nav_focus()
            self.exit_bottom_focus()

    def _schedule_title_view_focus_handoff(
        self, prev_nav_screen: HistoryScreen | IndexScreen | StatisticsScreen | SearchScreen | None
    ) -> None:
        """Defer a hand-off of keyboard focus to the title portal after a goto-title.

        A bottom nav screen (index/history/search) or the fun view can navigate to a
        title, swapping itself out for the title view. Focus should then land on the
        portal (the read action) rather than vanishing inside the freshly rendered
        panel. Deferred a frame so the screen-swap visibility settles first; the
        hand-off itself no-ops unless the title view is now the sole visible bottom
        screen, so ordinary in-screen navigation keys are unaffected.

        Args:
            prev_nav_screen: The nav screen that handled the key (its focus ring is
                cleared on hand-off), or None when the fun view handled it.

        """
        Clock.schedule_once(lambda _dt: self._handoff_focus_to_title_view(prev_nav_screen), 0)

    def _handoff_focus_to_title_view(
        self, prev_nav_screen: HistoryScreen | IndexScreen | StatisticsScreen | SearchScreen | None
    ) -> None:
        if self._focus_region != _FocusRegion.BOTTOM:
            return
        # Only hand off once the title view is the sole visible bottom screen — i.e. a
        # goto-title actually happened. The fun view keeps key precedence while co-visible.
        if self._fun_image_view_screen.is_visible or not self._bottom_title_view_screen.is_visible:
            return
        if self._bottom_title_view_screen.is_nav_active:
            return  # Already handed off (e.g. an earlier key in a burst got here first).
        if prev_nav_screen is not None:
            prev_nav_screen.exit_nav_focus()
        self._enter_title_view_focus_at_portal()

    def _tree_nav_collapse_to_parent(self) -> None:
        selected = self._tree_view_screen.get_selected_node()
        if selected is None:
            return
        if isinstance(selected, ButtonTreeViewNode) and selected.is_open and selected.nodes:
            self._tree_view_manager.activate_node(selected)
            return
        parent = selected.parent_node
        if not isinstance(parent, ButtonTreeViewNode):
            return
        # A step up, like the steps along: nothing for Go Back to return to.
        with self._tree_view_screen.stepping():
            if parent.is_open:
                self._tree_view_manager.activate_node(parent)  # selects + collapses
                if self._tree_view_screen.is_node_shown(parent):
                    return  # The collapse is pinned: the row stays where it is.
            else:
                self._tree_view_screen.select_node(parent)
        self._tree_view_manager.scroll_to_node(parent)

    def enter_bottom_focus_if_index_visible(self, keyboard_initiated: bool = True) -> None:
        """Give the keys to the bottom screen Go Back has revealed, if the keys drove it.

        Args:
            keyboard_initiated: False for a mouse-driven Go Back, which leaves no focus ring.

        """
        logger.debug(f"Current focus region: {self._focus_region}.")
        if not keyboard_initiated:
            # Mouse-driven Go Back: reveal the bottom screen but leave it without a
            # keyboard focus border, so the ring only appears during keyboard nav.
            return
        if self._search_screen.is_visible:
            self._claim_bottom_focus()
            self._search_screen.enter_nav_focus_at_last_result(self.exit_bottom_focus)
        elif any(screen.is_visible for screen in self._screens.index_screens):
            self.enter_bottom_focus()

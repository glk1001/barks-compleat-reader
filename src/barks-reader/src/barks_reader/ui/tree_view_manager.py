from __future__ import annotations

from contextlib import contextmanager
from functools import partial
from typing import TYPE_CHECKING

from kivy.clock import Clock
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.navigation import (
    ArticleDestination,
    DocumentDestination,
    NavigationModel,
    ReopenKind,
    TitleDestination,
    TitleTarget,
)
from barks_reader.core.navigation.view_states import ViewStates
from barks_reader.core.reader_consts_and_types import (
    APPENDIX_CENSORSHIP_FIXES_NODE_TEXT,
    APPENDIX_WHY_UNCENSORED_NODE_TEXT,
    INTRO_COMPLEAT_BARKS_READER_TEXT,
    INTRO_HOW_TO_TEXT,
)
from barks_reader.core.reader_tree_view_utils import ancestor_paths

from .tree_scroll_pinner import TreeScrollPinner
from .tree_view_nodes import (
    BaseTreeViewNode,
    ButtonTreeViewNode,
    MainTreeViewNode,
    TitleTreeViewNode,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from pathlib import Path

    from barks_fantagraphics.barks_tags import TagGroups, Tags
    from kivy.uix.button import Button

    from barks_reader.core.navigation import Destination, NavigationCoordinator, TreeLocation
    from barks_reader.core.search_focus import SearchScreenMode
    from barks_reader.core.system_file_paths import SystemFilePaths

    from .collapse_parent_overlay import CollapseParentOverlay
    from .screen_bundle import ScreenBundle
    from .tree_view_nodes import ReaderTreeView, TitleTreeViewLabel, TreeViewButton
    from .view_renderer import ViewRenderer


def _open_chapter(nav: NavigationCoordinator, destination: Destination | None) -> None:
    """Open an illustrated-history chapter at the page it was last left on."""
    assert isinstance(destination, DocumentDestination)
    nav.open_document(
        destination.doc_dir,
        destination.title,
        destination.view_state,
        resume=True,
        chapters=destination.chapters,
    )


# How each full-window screen that Go Back opens again is opened; which nodes these
# are, and why, is the model's (`NavigationModel.reopens_on_back`).
_REOPEN_ON_BACK: dict[ReopenKind, Callable[[NavigationCoordinator, Destination | None], None]] = {
    ReopenKind.WIKI: lambda nav, _destination: nav.open_wiki(),
    ReopenKind.CORPUS_STATS: lambda nav, _destination: nav.open_corpus_stats(),
    ReopenKind.DOCUMENT: _open_chapter,
    ReopenKind.ATLAS: lambda nav, _destination: nav.open_atlas(),
    ReopenKind.LEDGER: lambda nav, _destination: nav.open_ledger(),
    ReopenKind.QUOTES: lambda nav, _destination: nav.open_quotes(),
    ReopenKind.SOUND_EFFECTS: lambda nav, _destination: nav.open_sound_effects(),
    ReopenKind.CHARACTERS: lambda nav, _destination: nav.open_characters(),
    ReopenKind.SIGNS: lambda nav, _destination: nav.open_signs(),
    ReopenKind.SPLASHES: lambda nav, _destination: nav.open_splashes(),
    ReopenKind.SILHOUETTES: lambda nav, _destination: nav.open_silhouettes(),
    ReopenKind.IRREGULAR_PANELS: lambda nav, _destination: nav.open_irregular_panels(),
}


class TreeViewManager:
    """Manage all interactions and events related to the TreeView."""

    def __init__(
        self,
        renderer: ViewRenderer,
        screens: ScreenBundle,
        nav_coordinator: NavigationCoordinator,
        sys_file_paths: SystemFilePaths | None = None,
        nav_model: NavigationModel | None = None,
    ) -> None:
        self._renderer = renderer
        self._tree_view_screen = screens.tree_view
        self._main_index_screen = screens.main_index
        self._speech_index_screen = screens.speech_index
        self._names_index_screen = screens.names_index
        self._locations_index_screen = screens.locations_index

        self._tree_view_screen.ids.reader_tree_view.bind(on_node_expand=self.on_node_expanded)
        self._tree_view_screen.ids.reader_tree_view.bind(on_node_collapse=self.on_node_collapsed)

        self._nav = nav_coordinator
        self._sys_file_paths = sys_file_paths
        self._nav_model = nav_model or NavigationModel()

        self._allow_view_state_change = True
        # True while setup_and_select_node re-opens a node on the caller's behalf
        # (Go Back, the saved-node restore at boot): the node is the destination,
        # so its open-on-child rule (Search opening on All) does not apply.
        self._opening_for_caller = False
        # True while setup_and_select_node renders for Go Back: the view comes back
        # under the images it was left with, as a collapse does (2026-10-30).
        self._keep_images_for_caller = False
        self._search_node: MainTreeViewNode | None = None
        # The search last gone to this session: Search opens on it (None: All).
        self._last_search_kind: type[Destination] | None = None

        self._tree_view_screen.setup_collapse_overlay(self._on_collapse_overlay_pressed)

        self._scroll_pinner = TreeScrollPinner(
            get_scroll_view=lambda: self._tree_view_screen.ids.scroll_view,
            on_settled=self._collapse_overlay.end_suppression,
        )

    @property
    def _tree(self) -> ReaderTreeView:
        return self._tree_view_screen.ids.reader_tree_view

    @property
    def _collapse_overlay(self) -> CollapseParentOverlay:
        return self._tree_view_screen.ids.collapse_parent_overlay

    def activate_node(self, node: BaseTreeViewNode, *, by_enter: bool = False) -> None:
        """Activate a node as if pressed, without collapsing the rest of the tree.

        Args:
            node: The node to press.
            by_enter: Whether Enter did it, on a node the arrows had walked to: the
                title last rested on is then one to go back to (`BackHistory.opened`).

        """
        if by_enter:
            self._tree.opened_by_enter(node)
        self._tree_view_screen.select_node(node)
        if isinstance(node, TitleTreeViewNode):
            self._handle_title_node_selection(node)
        elif isinstance(node, ButtonTreeViewNode):
            node.trigger_action()

    def setup_and_select_node(self, node: BaseTreeViewNode, *, keep_images: bool = False) -> None:
        """Put the tree at `node` and show its view: the parents open, the rest closed.

        `keep_images` keeps the top and fun images on show through the renders on the
        way (Go Back: the view comes back as it was left, not under fresh images).
        """
        logger.debug(f'Selecting and setting up node "{node.get_name()}".')

        # noinspection PyArgumentList
        with self.suppress_view_state_changes():
            self._tree_view_screen.deselect_and_close_open_nodes()
            self._tree_view_screen.open_all_parent_nodes(node)

        # Both flags are reset whatever raises: a stuck flag kept the images, or
        # skipped opening on a child, for every expansion after.
        self._keep_images_for_caller = keep_images
        try:
            was_open = bool(node.is_open)
            self._opening_for_caller = True
            try:
                self._tree_view_screen.open_node(node)
            finally:
                self._opening_for_caller = False
            self._tree_view_screen.select_node(node)

            if isinstance(node, TitleTreeViewNode):
                self._handle_title_node_selection(node)
            elif isinstance(node, ButtonTreeViewNode) and was_open:
                # Opening a button node shows its view (on_node_expanded). A node left
                # open had no expansion to show it, so it is shown here. Never by a
                # simulated press: that toggled the node shut again (2026-11-13).
                self._show_view_of_open_node(node)
        finally:
            self._keep_images_for_caller = False
        # The tree shows the node as it was put: no expanding on the way scrolls it.
        self._scroll_pinner.cancel_pending_reveals()

    def _handle_title_node_selection(self, node: TitleTreeViewNode) -> None:
        self.render_title_node(node, scroll_to=True)

    def render_title_node(self, node: TitleTreeViewNode, *, scroll_to: bool = False) -> None:
        """Render the bottom title view for `node` without re-selecting it.

        Titles under a 'Choose for me' node keep the themed top view
        (character/decade backdrop) instead of re-rolling a generic image. A title
        under a tag offers the tag's pages, as a click on its row does: arrow keys
        and the saved-node restore at boot both render titles here.

        Args:
            node: The title node whose view should be rendered.
            scroll_to: Whether to also scroll the tree view to the node.

        """
        self._select_title_under_its_parent(node)
        if scroll_to:
            self.scroll_to_node(node)

    def _show_view_of_open_node(self, node: ButtonTreeViewNode) -> None:
        if node.destination is not None:
            self.set_view_state_for_node(node, keep_images=self._keep_images_for_caller)

    def deselect_and_close_open_nodes(self, *, from_collapse_all: bool = False) -> None:
        """Deselect the selected node and close every open one, back to the first view.

        Args:
            from_collapse_all: Whether the whole tree is being collapsed on purpose: the
                collapse overlay then forgets the node it was tracking.

        """
        # noinspection PyArgumentList
        with self.suppress_view_state_changes():
            num_opened_nodes = self._tree_view_screen.deselect_and_close_open_nodes()

        if num_opened_nodes > 0:
            self._renderer.render_state(ViewStates.INITIAL)

        if from_collapse_all:
            self._collapse_overlay.clear_tracking()
            self._tree.collapsed_by_user()

    def _on_collapse_overlay_pressed(self, node: ButtonTreeViewNode) -> None:
        """Handle a tap on the collapse-parent overlay bar."""
        if node.is_open:
            self._tree.toggle_node(node)
        with self._tree.stepping():
            self._tree_view_screen.select_node(node)
        # The node is scrolled off the top: it is brought back, not pinned there.
        self.scroll_to_node(node)

    def open_node_and_parent_nodes(self, node: ButtonTreeViewNode) -> None:
        """Open `node` and its parents without showing any of their views."""
        # noinspection PyArgumentList
        with self.suppress_view_state_changes():
            self._tree_view_screen.open_node_and_all_parent_nodes(node)
        self._scroll_pinner.cancel_pending_reveals()

    def go_back_to_previous_node(self) -> None:
        """Go back to the last place a jump left, or collapse the tree when there is none.

        A place whose row has gone from the tree gives way to its nearest ancestor
        still there, and failing that to the place before it.
        """
        prev_node = self._pop_back_node()
        if prev_node is None:
            logger.info(log_markers.GOING_BACK_TO_NOWHERE)
            self.deselect_and_close_open_nodes(from_collapse_all=True)
            return

        logger.info(log_markers.GOING_BACK_TO_NODE.format(name=prev_node.get_name()))
        # Every selection made on the way back is a step: Go Back remembers nothing.
        with self._tree.stepping():
            self._show_node_gone_back_to(prev_node)

    def _pop_back_node(self) -> BaseTreeViewNode | None:
        """Pop places off the back history until one has a node still in the tree."""
        history = self._tree.back_history
        # One pop for each place remembered and no more: a loop that waited for the
        # history to say it was empty never ended on a history that did not.
        for _ in range(history.depth):
            location = history.back()
            if location is None:
                break
            if (node := self._node_at(location)) is not None:
                return node
            for ancestor_path in ancestor_paths(list(location)):
                if (ancestor := self._node_at(tuple(ancestor_path))) is not None:
                    gone = log_markers.BACK_NODE_ANCESTOR
                    logger.info(gone.format(name=location[0], ancestor=ancestor.get_name()))
                    return ancestor
            logger.info(log_markers.BACK_NODE_GONE.format(name=location[0]))
        return None

    def _node_at(self, location: TreeLocation) -> BaseTreeViewNode | None:
        """Return the node at `location`, making the rows on the way but opening nothing."""
        nodes = self._tree.root.nodes
        node: BaseTreeViewNode | None = None
        # The path runs leaf to root, and its last name is the root's.
        for name in reversed(location[:-1]):
            if node is not None:
                if isinstance(node, ButtonTreeViewNode):
                    node.ensure_populated()
                nodes = node.nodes
            node = next(
                (n for n in nodes if isinstance(n, BaseTreeViewNode) and n.get_name() == name),
                None,
            )
            if node is None:
                return None
        return node

    def _show_node_gone_back_to(self, prev_node: BaseTreeViewNode) -> None:
        # These nodes' static views exist only so a saved-node restore at startup
        # doesn't auto-launch a full-window screen. When Back returns to one
        # in-session, the user means "take me back in": select the node (mirrors a
        # fresh open's back-history) and re-open the screen.
        reopen_kind = self._nav_model.reopens_on_back(prev_node.destination)
        if reopen_kind is not None:
            # The tree as a fresh open leaves it: the branch left for closed, the
            # node's parents open and the node in view, so closing the screen lands on
            # the node and not on the story it was left for (2026-10-30).
            # noinspection PyArgumentList
            with self.suppress_view_state_changes():
                self._tree_view_screen.deselect_and_close_open_nodes()
                self._tree_view_screen.open_all_parent_nodes(prev_node)
            self._tree_view_screen.select_node(prev_node)
            self.scroll_to_node(prev_node)
            _REOPEN_ON_BACK[reopen_kind](self._nav, prev_node.destination)
            return

        # Under the images the node was left with: Go Back from a fun image's title
        # came back on a fresh image, the one left a step back (2026-10-30).
        self.setup_and_select_node(prev_node, keep_images=True)

    def goto_node(self, node: BaseTreeViewNode, scroll_to: bool = False) -> None:
        """Select `node` on the next frame, and scroll the tree to it if `scroll_to`."""
        self._scroll_pinner.cancel_pending_reveals()

        def show_node(n: BaseTreeViewNode) -> None:
            self._tree_view_screen.select_node(n)
            if scroll_to:
                self.scroll_to_node(n)

        Clock.schedule_once(lambda _dt, item=node: show_node(item), 0)

    def scroll_to_node(self, node: BaseTreeViewNode) -> None:
        """Scroll the tree to show `node`, letting go of any pin under way.

        Every scroll to a node comes through here: the scroll places the tree, and a
        pin's correction would only fight its animation.
        """
        self._scroll_pinner.cancel_pending_pins()
        Clock.schedule_once(lambda _dt: self._tree_view_screen.scroll_to_node(node), 0)

    def allow_view_state_change(self) -> None:
        """Let an expansion or a collapse show its node's view again."""
        self._allow_view_state_change = True

    def disallow_view_state_change(self) -> None:
        """Keep expansions and collapses from showing their nodes' views."""
        self._allow_view_state_change = False

    @contextmanager
    def suppress_view_state_changes(self) -> Generator[None]:
        """Keep expansions and collapses from showing their nodes' views inside the block."""
        self.disallow_view_state_change()
        try:
            yield
        finally:
            self.allow_view_state_change()

    def on_node_collapsed(self, _tree: ReaderTreeView, node: ButtonTreeViewNode) -> None:
        """Show the collapsed node's own view, its row held where it is."""
        # The tracked node may have been collapsed (e.g. via left-arrow key).
        self._collapse_overlay.recheck_visibility()

        # Check allow state change flag or is leaf/title row.
        if not self._allow_view_state_change or self._nav_model.is_title(node.destination):
            logger.info(log_markers.NODE_COLLAPSED_NO_STATE_CHANGE.format(name=node.get_name()))
            return

        logger.info(log_markers.NODE_COLLAPSED.format(name=node.get_name()))

        self._scroll_pinner.pin_while_collapsing(node)
        # Going back up the tree: what shows is the node's view, under the same images.
        self.set_view_state_for_node(node, keep_images=True)

    def set_view_state_for_node(
        self, node: ButtonTreeViewNode, *, keep_images: bool = False
    ) -> None:
        """Render the view for *node*'s destination.

        The single generic handler for nodes whose only behavior is "show my
        view": bound as the ``on_press`` handler for the simple index, search,
        and statistics nodes, and also called from the expand/collapse paths.
        Nodes with extra behavior (the document and article nodes) keep their
        own handlers. `keep_images` keeps the top and fun images on show (a collapse,
        or Go Back). A node put back by Go Back keeps them however it comes here.
        """
        if node.destination is None:
            msg = f"Node has no destination: '{node.get_name()}' ({type(node)})"
            raise RuntimeError(msg)
        keep_images = keep_images or self._keep_images_for_caller
        if (search_kind := self._nav_model.search_kind_of(node.destination)) is not None:
            self._last_search_kind = search_kind
        logger.info(f"Rendering view for node '{node.get_name()}'.")
        if keep_images:
            logger.info(log_markers.NODE_IMAGES_KEPT.format(name=node.get_name()))
        self._renderer.render(
            node.destination, preserve_top_view=keep_images, preserve_fun_view=keep_images
        )

    def on_node_expanded(self, _tree: ReaderTreeView, node: ButtonTreeViewNode) -> None:
        """Populate the expanded node under a pinned row, and show the view it opens on."""
        logger.info(log_markers.NODE_EXPANDED.format(name=node.get_name()))

        # Always track the expanded node for the collapse overlay, even when
        # view-state changes are suppressed (e.g. during goto-title navigation).
        is_title = self._nav_model.is_title(node.destination)
        if not is_title:
            self._collapse_overlay.track_node(node)

        if not self._allow_view_state_change or is_title:
            logger.info(f"Node opened but not allowing state change: '{node.get_name()}'.")
            # No stabilization will run on this path, so lift the suppression
            # that track_node just set — otherwise end_suppression is never called.
            self._collapse_overlay.end_suppression()
            return

        # 1) Collapse any previously-open group (reduces height shocks).
        #    Suppress view-state changes so the sibling collapse doesn't update
        #    the top background image before we get to step 3.
        # noinspection PyArgumentList
        with self.suppress_view_state_changes():
            self._close_siblings(node)

        # 2) Lazy populate ONCE, while pinning the parent's position to avoid a jump.
        #    Repopulate-on-expand nodes (the random-title nodes) instead rebuild
        #    their children on every expansion.
        if node.populate_callback and node.repopulate_on_expand:
            self._scroll_pinner.pin_while_populating(
                node, populate=partial(self._clear_and_repopulate, node)
            )
        elif node.populate_callback and not node.populated:
            self._scroll_pinner.pin_while_populating(node, populate=node.ensure_populated)
        else:
            # If already populated, we still pin during expand so second (and later) expansions
            # keep the parent row stationary.
            self._scroll_pinner.pin_while_populating(node, populate=None)

        # 3) View-state logic.
        if (only_title := self._auto_select_target_node(node)) is not None:
            # Single-child node: skip the intermediate tag view state and go straight
            # to selecting the title.  This avoids a visible flicker where the tag's
            # fun-image briefly appears before the title view replaces it.
            logger.info(f"Single-child node '{node.get_name()}': auto-selecting only title.")
            self._auto_select_single_child(node, only_title)
        elif not self._opening_for_caller and (child := self._child_to_open_on(node)) is not None:
            opened_on = log_markers.NODE_OPENED_ON_CHILD
            logger.info(opened_on.format(name=node.get_name(), child=child.get_name()))
            with self._tree.stepping():
                self._tree_view_screen.select_node(child)
            self.set_view_state_for_node(child)
        else:
            self.set_view_state_for_node(node, keep_images=self._keep_images_for_caller)

        # 4) NOTE: Do not call scroll_to_node() here — that causes the "snap-to-top/bottom" jump.

    def _clear_and_repopulate(self, node: ButtonTreeViewNode) -> None:
        """Remove stale lazily-created children and build a fresh set."""
        tree = self._tree
        for child in list(node.nodes):
            if tree.selected_node is child:
                tree.deselect_node()
        for child in list(node.nodes):
            tree.remove_node(child)
        assert node.populate_callback is not None
        node.populate_callback()
        node.populated = True
        logger.info(
            log_markers.REPOPULATED_NODE.format(name=node.get_name(), count=len(node.nodes))
        )

    def _auto_select_target_node(self, node: ButtonTreeViewNode) -> TitleTreeViewNode | None:
        """Return the title child the navigation model says to select when `node` opens."""
        if node.destination is None:
            return None
        children = [c for c in node.nodes if isinstance(c, BaseTreeViewNode)]
        target = self._nav_model.auto_select_target(
            node.destination, [c.destination for c in children if c.destination is not None]
        )
        if target is None:
            return None
        return next(
            c for c in children if isinstance(c, TitleTreeViewNode) and c.destination is target
        )

    def _child_to_open_on(self, node: ButtonTreeViewNode) -> ButtonTreeViewNode | None:
        """Return the child the navigation model says `node` opens on, if it has one."""
        if node.destination is None:
            return None
        child_type = self._nav_model.child_to_open_on(node.destination, self._last_search_kind)
        if child_type is None:
            return None
        return next(
            (
                c
                for c in node.nodes
                if isinstance(c, ButtonTreeViewNode) and isinstance(c.destination, child_type)
            ),
            None,
        )

    def _auto_select_single_child(
        self, node: ButtonTreeViewNode, only_child: TitleTreeViewNode
    ) -> None:
        """Select `node`'s only title child synchronously.

        Skips the intermediate tag view state and goes directly to the title,
        preserving the top background image.
        """
        with self._tree.stepping():
            self._tree_view_screen.select_node(only_child)
        self._select_title(only_child, node.destination, preserve_top_view=True)
        # Don't call scroll_to_node here — the parent is already being pinned in view
        # by the scroll pinner (pin_while_populating) and the child is right below it.

    def _close_siblings(self, node: ButtonTreeViewNode) -> None:
        parent = node.parent_node
        if not parent:
            return
        for sibling in parent.nodes:
            if sibling != node and sibling.is_open:
                self._tree_view_screen.ids.reader_tree_view.toggle_node(sibling)

    def on_title_row_button_pressed(self, button: TreeViewButton | TitleTreeViewLabel) -> None:
        """Show the title of the pressed title row, as one listed under its parent node."""
        self._select_title_under_its_parent(button.node)

    def _select_title_under_its_parent(self, title_node: TitleTreeViewNode) -> None:
        """Show `title_node`'s title as one listed under its parent: its tag, its top view."""
        parent_destination = getattr(title_node.parent_node, "destination", None)
        self._select_title(
            title_node,
            parent_destination,
            preserve_top_view=self._nav_model.keep_top_view_for_title_under(parent_destination),
        )

    def _select_title(
        self,
        title_node: TitleTreeViewNode,
        parent_destination: Destination | None,
        *,
        preserve_top_view: bool,
    ) -> None:

        assert isinstance(title_node.destination, TitleDestination)
        self._nav.select_title(
            TitleTarget(
                fanta_info=title_node.destination.fanta_info,
                tag=self._tag_context_of(parent_destination),
            ),
            preserve_top_view=preserve_top_view,
        )

    def _tag_context_of(self, parent_destination: Destination | None) -> Tags | TagGroups | None:
        """Return the tag (or tag group) a title is listed under, from its parent node."""
        if parent_destination is None:
            return None
        return self._nav_model.tag_context(parent_destination)

    def on_intro_doc_pressed(self, _button: Button) -> None:
        """Open the introduction to the reader."""
        assert self._sys_file_paths
        self._nav.open_document(
            self._sys_file_paths.get_intro_doc_dir(),
            INTRO_COMPLEAT_BARKS_READER_TEXT,
            ViewStates.ON_INTRO_COMPLEAT_BARKS_READER_NODE,
        )

    def on_how_to_doc_pressed(self, _button: Button) -> None:
        """Open the How To, a page at a time on the two-page spread too (as the dots menu does)."""
        assert self._sys_file_paths
        self._nav.open_document(
            self._sys_file_paths.get_how_to_doc_dir(),
            INTRO_HOW_TO_TEXT,
            ViewStates.ON_INTRO_HOW_TO_NODE,
            single_page=True,
        )

    def on_why_uncensored_doc_pressed(self, _button: Button) -> None:
        """Open the essay on why the reader undoes the censorship."""
        assert self._sys_file_paths
        self._nav.open_document(
            self._sys_file_paths.get_why_uncensored_doc_dir(),
            APPENDIX_WHY_UNCENSORED_NODE_TEXT,
            ViewStates.ON_APPENDIX_WHY_UNCENSORED_NODE,
        )

    def on_censorship_fixes_doc_pressed(self, _button: Button) -> None:
        """Open the appendix on the censorship fixes."""
        assert self._sys_file_paths
        self._nav.open_document(
            self._sys_file_paths.get_censorship_fixes_doc_dir(),
            APPENDIX_CENSORSHIP_FIXES_NODE_TEXT,
            ViewStates.ON_APPENDIX_CENSORSHIP_FIXES_NODE,
        )

    def on_document_node_pressed(self, node: ButtonTreeViewNode) -> None:
        """Open a document node's folder of pages (an illustrated-history chapter)."""
        _open_chapter(self._nav, node.destination)

    def select_chapter_node(self, doc_dir: Path) -> None:
        """Move the selection to the chapter in `doc_dir`, which the document reader turned to.

        The chapter is a sibling of the selected one, the chapter the reader was opened
        on. The move is a step: closing the reader then lands on the chapter read last,
        and Go Back after its Go to Story opens that one again, with no way back to the
        chapters read through on the way.

        Args:
            doc_dir: The folder of the chapter now on show.

        """
        selected = self._tree_view_screen.get_selected_node()
        siblings = (
            [] if selected is None or selected.parent_node is None else (selected.parent_node.nodes)
        )
        node = next(
            (
                n
                for n in siblings
                if isinstance(n, BaseTreeViewNode)
                and isinstance(n.destination, DocumentDestination)
                and n.destination.doc_dir == doc_dir
            ),
            None,
        )
        if node is None:
            logger.warning(log_markers.DOCUMENT_CHAPTER_NODE_MISSING.format(path=doc_dir))
            return
        with self._tree.stepping():
            self._tree_view_screen.select_node(node)
        self.scroll_to_node(node)
        logger.info(log_markers.DOCUMENT_CHAPTER_NODE_SELECTED.format(name=node.get_name()))

    def on_article_node_pressed(self, node: ButtonTreeViewNode) -> None:
        """Consolidate handling of all simple article nodes."""
        assert isinstance(node.destination, ArticleDestination)
        view_state = node.destination.view_state
        article_title = node.destination.article_title

        logger.info(log_markers.ARTICLE_NODE_PRESSED.format(name=article_title.name))

        self._nav.read_article(article_title, view_state)

    def on_main_index_node_created(self, main_index_node: MainTreeViewNode) -> None:
        """Give the main index screen its tree node, where it keeps its place."""
        self._main_index_screen.treeview_index_node = main_index_node

    def on_speech_index_node_created(self, speech_index_node: MainTreeViewNode) -> None:
        """Give the speech index screen its tree node, where it keeps its place."""
        self._speech_index_screen.treeview_index_node = speech_index_node

    def on_wiki_index_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wiki."""
        logger.info("Wiki index node pressed.")
        self._nav.open_wiki()

    def on_corpus_stats_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the "By the Numbers" screen."""
        logger.info('"By the Numbers" node pressed.')
        self._nav.open_corpus_stats()

    def on_atlas_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the atlas."""
        logger.info(log_markers.ATLAS_NODE_PRESSED)
        self._nav.open_atlas()

    def on_ledger_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the Ledger."""
        logger.info(log_markers.LEDGER_NODE_PRESSED)
        self._nav.open_ledger()

    def on_quotes_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open Quotable Barks."""
        logger.info(log_markers.QUOTES_NODE_PRESSED)
        self._nav.open_quotes()

    def on_sound_effects_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wall of sound effects."""
        logger.info(log_markers.SOUND_EFFECTS_NODE_PRESSED)
        self._nav.open_sound_effects()

    def on_characters_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wall of characters."""
        logger.info(log_markers.CHARACTERS_NODE_PRESSED)
        self._nav.open_characters()

    def on_signs_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wall of signs."""
        logger.info(log_markers.SIGNS_NODE_PRESSED)
        self._nav.open_signs()

    def on_splashes_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wall of splashes."""
        logger.info(log_markers.SPLASHES_NODE_PRESSED)
        self._nav.open_splashes()

    def on_silhouettes_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wall of silhouettes."""
        logger.info(log_markers.SILHOUETTES_NODE_PRESSED)
        self._nav.open_silhouettes()

    def on_irregular_panels_node_pressed(self, _node: ButtonTreeViewNode) -> None:
        """Open the wall of irregular panels."""
        logger.info(log_markers.IRREGULAR_PANELS_NODE_PRESSED)
        self._nav.open_irregular_panels()

    def on_names_index_node_created(self, names_index_node: MainTreeViewNode) -> None:
        """Give the names index screen its tree node, where it keeps its place."""
        self._names_index_screen.treeview_index_node = names_index_node

    def on_locations_index_node_created(self, locations_index_node: MainTreeViewNode) -> None:
        """Give the locations index screen its tree node, where it keeps its place."""
        self._locations_index_screen.treeview_index_node = locations_index_node

    def on_search_node_created(self, node: MainTreeViewNode) -> None:
        """Handle creation of the Search tree node."""
        self._search_node = node

    @property
    def search_node(self) -> MainTreeViewNode | None:
        """The Search node, once the tree has built it."""
        return self._search_node

    def open_search(self) -> None:
        """Close every open node, then open Search on the search last used (the bar's Search).

        The tree closes without showing the first view on the way, so the search is
        what shows next, not a flash of the view before it.

        Raises:
            RuntimeError: The tree has not built its Search node yet.

        """
        if self._search_node is None:
            msg = "The tree has no Search node to open."
            raise RuntimeError(msg)
        # noinspection PyArgumentList
        with self.suppress_view_state_changes():
            self._tree_view_screen.deselect_and_close_open_nodes()
        self._collapse_overlay.clear_tracking()
        # A jump, though the node is opened and never selected: Go Back from the
        # search returns to the node the bar's Search was pressed on.
        self._tree.jumped_to(self._search_node)
        # Opening the node shows the search it opens on (on_node_expanded).
        self._tree_view_screen.open_node(self._search_node)

    def open_search_mode(self, mode: SearchScreenMode) -> None:
        """Select the node under the open Search node that shows `mode`, and show it: a jump.

        For the All search's rows, which send the user on to another search: Go Back
        from it returns to All, as left. The Search node is open, All being under it.

        Args:
            mode: The search to show.

        Raises:
            RuntimeError: The tree has no Search node, or none of its rows shows `mode`.

        """
        kind = self._nav_model.search_kind_for_mode(mode)
        node = self._search_node
        child = None
        if node is not None:
            child = next(
                (
                    c
                    for c in node.nodes
                    if isinstance(c, ButtonTreeViewNode) and isinstance(c.destination, kind)
                ),
                None,
            )
        if child is None:
            msg = f"The tree has no {kind.__name__} under Search to open."
            raise RuntimeError(msg)
        self._tree_view_screen.select_node(child)  # not stepping: Go Back returns here
        self.set_view_state_for_node(child)
        self.scroll_to_node(child)

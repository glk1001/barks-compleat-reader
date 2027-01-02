"""Walk the core navigation-tree spec and build the Kivy tree-view widgets.

All tree *structure* (node texts, destinations, press behavior, lazy title
rows) is composed by `core.navigation.build_reader_tree_spec`; this module
only instantiates widgets from the specs, binds press handlers, and calls the
`TreeViewManager` 'node created' registration hooks.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, ClassVar

from comic_utils.timing import Timing
from kivy.metrics import dp
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.navigation import (
    NodeKind,
    NodeRegistration,
    PressAction,
    SeriesDestination,
    TagDestination,
    TagYearRangeDestination,
    YearRangeDestination,
    YearRangeKind,
    build_reader_tree_spec,
)
from barks_reader.core.read_state import ReadState

from .tree_view_nodes import (
    ButtonTreeViewNode,
    IntroTextTreeViewNode,
    MainTreeViewNode,
    StoryGroupTreeViewNode,
    TickBoxTreeViewNode,
    TitleTreeViewNode,
    YearRangeTreeViewNode,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_tags import Tags
    from barks_fantagraphics.fanta_comics_info import FantaComicBookInfo

    from barks_reader.core.navigation import NodeSpec, YearRangeKey
    from barks_reader.core.read_state import ReadStates
    from barks_reader.core.reader_settings import ReaderSettings

    from .tree_view_manager import TreeViewManager
    from .tree_view_nodes import ReaderTreeBuilderEventDispatcher, ReaderTreeView

_YEAR_RANGE_KIND_TO_WIDTH: dict[YearRangeKind, float] = {
    YearRangeKind.CHRONO: dp(150),
    YearRangeKind.CS: dp(250),
    YearRangeKind.US: dp(250),
    YearRangeKind.ONE_PAGER: dp(150),
    YearRangeKind.COVER: dp(150),
    YearRangeKind.TAG: dp(150),
}

_NODE_CLASSES: dict[NodeKind, type[ButtonTreeViewNode]] = {
    NodeKind.MAIN: MainTreeViewNode,
    NodeKind.STORY_GROUP: StoryGroupTreeViewNode,
}


class ReaderTreeBuilder:
    def __init__(
        self,
        reader_settings: ReaderSettings,
        reader_tree_view: ReaderTreeView,
        reader_tree_events: ReaderTreeBuilderEventDispatcher,
        tree_view_manager: TreeViewManager,
        title_lists: dict[str, list[FantaComicBookInfo]],
        *,
        include_one_pagers_in_chrono: bool = False,
        read_states: Callable[[], ReadStates] | None = None,
    ) -> None:
        self._read_states = read_states
        self._reader_settings = reader_settings
        self._reader_tree_view = reader_tree_view
        self._reader_tree_events = reader_tree_events
        self._tree_view_manager = tree_view_manager
        self._title_lists = title_lists
        self._include_one_pagers_in_chrono = include_one_pagers_in_chrono
        self._tree_build_timing = Timing()
        # The year-range nodes title rows sit under, for the goto-title flows
        # (`core.navigation.title_year_range` names a title's).
        self.year_range_nodes: dict[YearRangeKey, ButtonTreeViewNode] = {}
        # Each series' node, by the series' name: a goto to a collection, which has
        # no row of its own, lands on the node of its series.
        self.series_nodes: dict[str, ButtonTreeViewNode] = {}
        # Each tag's node, with its stories under it: the first, of a tag in two groups.
        self._tag_nodes: dict[Tags, ButtonTreeViewNode] = {}
        # The node each tag's own is made under, of the tags whose rows are made lazily.
        self._lazy_tag_parents: dict[Tags, ButtonTreeViewNode] = {}

        self._press_handlers: dict[PressAction, Callable | None] = {
            PressAction.TOGGLE_ONLY: None,
            PressAction.SET_VIEW_STATE: tree_view_manager.set_view_state_for_node,
            PressAction.OPEN_INTRO_DOC: tree_view_manager.on_intro_doc_pressed,
            PressAction.OPEN_HOW_TO_DOC: tree_view_manager.on_how_to_doc_pressed,
            PressAction.OPEN_ARTICLE: tree_view_manager.on_article_node_pressed,
            PressAction.OPEN_WHY_UNCENSORED_DOC: tree_view_manager.on_why_uncensored_doc_pressed,
            PressAction.OPEN_CENSORSHIP_FIXES_DOC: (
                tree_view_manager.on_censorship_fixes_doc_pressed
            ),
            PressAction.OPEN_WIKI_INDEX: tree_view_manager.on_wiki_index_node_pressed,
            PressAction.OPEN_CORPUS_STATS: tree_view_manager.on_corpus_stats_node_pressed,
            PressAction.OPEN_DOCUMENT: tree_view_manager.on_document_node_pressed,
            PressAction.OPEN_ATLAS: tree_view_manager.on_atlas_node_pressed,
            PressAction.OPEN_LEDGER: tree_view_manager.on_ledger_node_pressed,
            PressAction.OPEN_QUOTES: tree_view_manager.on_quotes_node_pressed,
            PressAction.OPEN_SOUND_EFFECTS: tree_view_manager.on_sound_effects_node_pressed,
            PressAction.OPEN_CHARACTERS: tree_view_manager.on_characters_node_pressed,
            PressAction.OPEN_SIGNS: tree_view_manager.on_signs_node_pressed,
            PressAction.OPEN_SPLASHES: tree_view_manager.on_splashes_node_pressed,
            PressAction.OPEN_SILHOUETTES: tree_view_manager.on_silhouettes_node_pressed,
            PressAction.OPEN_IRREGULAR_PANELS: tree_view_manager.on_irregular_panels_node_pressed,
            PressAction.TICK_ONLY_UNREAD: self._on_only_unread_pressed,
        }
        assert set(self._press_handlers) == set(PressAction), (
            "every PressAction needs a press-handler entry (TOGGLE_ONLY maps to None)"
        )
        self._registration_hooks: dict[NodeRegistration, Callable] = {
            NodeRegistration.SEARCH: tree_view_manager.on_search_node_created,
            NodeRegistration.MAIN_INDEX: tree_view_manager.on_main_index_node_created,
            NodeRegistration.SPEECH_INDEX: tree_view_manager.on_speech_index_node_created,
            NodeRegistration.NAMES_INDEX: tree_view_manager.on_names_index_node_created,
            NodeRegistration.LOCATIONS_INDEX: tree_view_manager.on_locations_index_node_created,
        }

    def build_main_screen_tree(self) -> None:
        """Build the whole tree-view widget hierarchy from the core tree spec."""
        self._tree_build_timing.restart()

        logger.debug("Building the reader tree from the navigation tree spec...")
        specs = build_reader_tree_spec(
            self._reader_settings,
            self._title_lists,
            include_one_pagers_in_chrono=self._include_one_pagers_in_chrono,
            read_states=self._read_states,
        )
        for spec in specs:
            self._add_node(spec, parent=None)

        self._reader_tree_view.bind(minimum_height=self._reader_tree_view.setter("height"))

        elapsed_time = self._tree_build_timing.get_elapsed_time_with_unit()
        logger.info(log_markers.TREE_NODES_LOADED.format(elapsed=elapsed_time))

        self._reader_tree_events.finished_building()

    def find_tag_node(self, tag: Tags) -> ButtonTreeViewNode | None:
        """Return the node of `tag`, making the rows of the group it is in if they are not yet.

        Args:
            tag: The tag.

        Returns:
            Its node, the first of a tag in two groups; None if the tree has none.

        """
        if (parent := self._lazy_tag_parents.get(tag)) is not None:
            parent.ensure_populated()
        return self._tag_nodes.get(tag)

    def _add_node(self, spec: NodeSpec, parent: ButtonTreeViewNode | None) -> None:
        if spec.kind is NodeKind.TITLE_ROW:
            assert spec.fanta_info is not None
            title_node = TitleTreeViewNode.create_from_fanta_info(
                spec.fanta_info, self._tree_view_manager.on_title_row_button_pressed, spec.note
            )
            if self._read_states is not None:
                # A row made after the history last changed: no later change marks it.
                title_str = spec.fanta_info.comic_book_info.get_title_str()
                title_node.read_state = self._read_states().state_of(title_str).value
            self._reader_tree_view.add_node(title_node, parent=parent)
            return

        if spec.kind is NodeKind.INTRO_TEXT:
            intro_node = IntroTextTreeViewNode(source_text=spec.text)
            self._reader_tree_view.add_node(intro_node, parent=parent)
            return

        node = self._make_button_node(spec)

        handler = self._press_handlers[spec.press_action]
        if handler is not None:
            node.bind(on_press=handler)

        node = self._reader_tree_view.add_node(node, parent=parent)

        if spec.register_as is not None:
            self._registration_hooks[spec.register_as](node)

        self._collect_lookup_node(spec, node, parent)

        for child_spec in spec.children:
            self._add_node(child_spec, parent=node)

        if spec.lazy_children is not None:
            self._defer_node_population(
                node, spec.lazy_children, repopulate_on_expand=spec.repopulate_on_expand
            )

    def _on_only_unread_pressed(self, node: TickBoxTreeViewNode) -> None:
        """Tick or clear 'Only stories not yet read', and keep it for the next run.

        The 'Choose for me' nodes ask the setting each time one opens, and the press
        that ticks this row shuts any that was open, so none shows an old sample.
        """
        ticked = not self._reader_settings.choose_only_unread
        self._reader_settings.choose_only_unread = ticked
        node.ticked = ticked
        logger.info(log_markers.CHOOSE_ONLY_UNREAD_SET.format(value=ticked))

    def _log_read_marks(self, name: str, specs: tuple[NodeSpec, ...]) -> None:
        """Log how many of a node's new title rows were made with each read mark."""
        if self._read_states is None:
            return
        read_states = self._read_states()
        counts = Counter(
            read_states.state_of(spec.fanta_info.comic_book_info.get_title_str())
            for spec in specs
            if spec.fanta_info is not None
        )
        logger.debug(
            log_markers.POPULATED_READ_MARKS.format(
                name=name,
                finished=counts[ReadState.FINISHED],
                part_read=counts[ReadState.PART_READ],
                unread=counts[ReadState.UNREAD],
            )
        )

    @staticmethod
    def _make_button_node(spec: NodeSpec) -> ButtonTreeViewNode:
        if spec.kind is NodeKind.YEAR_RANGE:
            assert isinstance(spec.destination, YearRangeDestination | TagYearRangeDestination)
            return YearRangeTreeViewNode(
                text=spec.text,
                destination=spec.destination,
                NODE_WIDTH=_YEAR_RANGE_KIND_TO_WIDTH[spec.destination.kind],
            )

        if spec.kind is NodeKind.TICK_BOX:
            assert spec.ticked is not None
            return TickBoxTreeViewNode(
                text=spec.text, destination=spec.destination, ticked=spec.ticked()
            )

        return _NODE_CLASSES[spec.kind](text=spec.text, destination=spec.destination)

    # The sections whose year-range groups hold title rows a goto-title can land on.
    _TITLE_YEAR_RANGE_KINDS: ClassVar[frozenset[YearRangeKind]] = frozenset(
        {YearRangeKind.CHRONO, YearRangeKind.ONE_PAGER, YearRangeKind.COVER}
    )

    def _collect_lookup_node(
        self, spec: NodeSpec, node: ButtonTreeViewNode, parent: ButtonTreeViewNode | None
    ) -> None:
        """Index the nodes the `NavigationCoordinator` needs for its goto flows."""
        destination = spec.destination
        if (
            isinstance(destination, YearRangeDestination)
            and destination.kind in self._TITLE_YEAR_RANGE_KINDS
        ):
            key = (destination.kind, (destination.start, destination.end))
            self.year_range_nodes[key] = node
        elif isinstance(destination, SeriesDestination):
            self.series_nodes[destination.series_name] = node
        elif (
            isinstance(destination, TagDestination)
            # A tag of an earlier group whose rows are made lazily is that group's.
            and self._lazy_tag_parents.get(destination.tag, parent) is parent
        ):
            self._tag_nodes.setdefault(destination.tag, node)

        for tag in spec.lazy_tags:
            if tag not in self._tag_nodes:
                self._lazy_tag_parents.setdefault(tag, node)

    def _defer_node_population(
        self,
        node: ButtonTreeViewNode,
        make_children_specs: Callable[[], tuple[NodeSpec, ...]],
        *,
        repopulate_on_expand: bool,
    ) -> None:
        """Defer creating *node*'s title children until the node is first expanded."""

        def _populate() -> None:
            children_specs = make_children_specs()
            for child_spec in children_specs:
                self._add_node(child_spec, parent=node)
            logger.debug(
                log_markers.POPULATED_NODE.format(name=node.get_name(), count=len(children_specs))
            )
            self._log_read_marks(node.get_name(), children_specs)

        node.populate_callback = _populate
        node.populated = False
        node.repopulate_on_expand = repopulate_on_expand
        node.is_leaf = False

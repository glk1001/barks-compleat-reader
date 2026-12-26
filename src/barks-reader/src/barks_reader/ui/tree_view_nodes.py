from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, override

from kivy.app import App
from kivy.event import EventDispatcher
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    NumericProperty,
    ObjectProperty,
    StringProperty,
)
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.treeview import TreeView, TreeViewNode
from kivy.uix.widget import Widget
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.navigation import BackHistory, TitleDestination, TreeLocation, VisitKind
from barks_reader.core.read_state import ReadState
from barks_reader.core.reader_formatter import (
    ReaderFormatter,
    get_clean_text_without_extra,
)
from barks_reader.core.reader_palette import color_to_markup_hex, theme
from barks_reader.core.reader_tree_view_utils import get_tree_view_node_path
from barks_reader.core.reader_utils import title_needs_footnote

# HyphenatingLabel must be imported (Factory-registered) before reader-tree-view.kv's
# IntroTextTreeViewNode rule instantiates it.
from .hyphen_label import HyphenatingLabel  # noqa: F401

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.fanta_comics_info import FantaComicBookInfo

    from barks_reader.core.navigation import Destination
    from barks_reader.core.read_state import ReadStates

    from .font_manager import FontManager

READER_TREE_VIEW_KV_FILE = Path(__file__).parent / "reader-tree-view.kv"

TREE_VIEW_NODE_TEXT_COLOR = (1, 1, 1, 1)
TREE_VIEW_NODE_BACKGROUND_COLOR = (0.0, 0.0, 0.0, 0.0)


class ReaderTreeView(TreeView):
    """The reader's tree, which also tells the back history of every selection made in it.

    A selection is a jump, and Go Back returns to the place it left, unless it is made
    inside `stepping` (`BackHistory`, `docs/plans/back-history.md`).
    """

    TREE_VIEW_INDENT_LEVEL = dp(30)

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.back_history = BackHistory()
        self._stepping_depth = 0

    @contextmanager
    def stepping(self) -> Generator[None]:
        """Count the selections made inside the block as steps: none is gone back to."""
        self._stepping_depth += 1
        try:
            yield
        finally:
            self._stepping_depth -= 1

    def jumped_to(self, node: BaseTreeViewNode) -> None:
        """Tell the history of a jump to `node` that selects one of its rows, not it."""
        self.back_history.visit(tree_location(node), VisitKind.JUMP, is_title=_is_title_row(node))

    def opened_by_enter(self, node: BaseTreeViewNode) -> None:
        """Tell the history that Enter was pressed on `node`, already selected."""
        self.back_history.opened(tree_location(node))

    def collapsed_by_user(self) -> None:
        """Tell the history of a Collapse: a jump to nowhere, which Go Back undoes."""
        self.back_history.visit(None, VisitKind.JUMP)

    def show_read_states(self, read_states: ReadStates) -> None:
        """Give every title row made so far its read mark.

        Args:
            read_states: The read state of every story in the reading history.

        """
        counts = dict.fromkeys(ReadState, 0)
        for node in self.iterate_all_nodes():
            if isinstance(node, TitleTreeViewNode):
                state = read_states.state_of(node.get_title_str())
                node.read_state = state.value
                counts[state] += 1
        logger.debug(
            log_markers.READ_STATES_SHOWN.format(
                rows=sum(counts.values()),
                finished=counts[ReadState.FINISHED],
                part_read=counts[ReadState.PART_READ],
            )
        )

    def on_selected_node(
        self, _instance: ReaderTreeView, new_node: BaseTreeViewNode | None
    ) -> None:
        """Tell the back history of the node now selected (called as `selected_node` changes).

        A selection cleared is not a place: the tree clears it on the way to the next
        one, and only the user's Collapse goes nowhere (`collapsed_by_user`).
        """
        left = self.back_history.current
        prev_name = left[0] if left else "None"
        if new_node is None:
            logger.info(log_markers.NEW_SELECTED_NODE.format(name="None", previous=prev_name))
            return

        kind = VisitKind.STEP if self._stepping_depth > 0 else VisitKind.JUMP
        self.back_history.visit(tree_location(new_node), kind, is_title=_is_title_row(new_node))
        logger.info(
            log_markers.NEW_SELECTED_NODE.format(name=new_node.get_name(), previous=prev_name)
        )
        logger.debug(
            log_markers.BACK_HISTORY_DEPTH.format(
                kind=kind.name.lower(), depth=self.back_history.depth
            )
        )


def tree_location(node: BaseTreeViewNode) -> TreeLocation:
    """Return where `node` is in the tree, as the back history names it."""
    return tuple(get_tree_view_node_path(node))


def _is_title_row(node: BaseTreeViewNode) -> bool:
    return isinstance(node.destination, TitleDestination)


class ReaderTreeBuilderEventDispatcher(EventDispatcher):
    """Tells whoever is bound that the tree has finished building."""

    def __init__(self, **kwargs: object) -> None:
        self.register_event_type(self.on_finished_building_event.__name__)
        super().__init__(**kwargs)

    def on_finished_building_event(self) -> None:
        """Do nothing by default: the event's handlers are bound from outside."""

    def finished_building(self) -> None:
        """Dispatch the finished-building event."""
        logger.debug(
            f"Finished treeview build: dispatching '{self.on_finished_building_event.__name__}'."
        )
        self.dispatch(self.on_finished_building_event.__name__)


class BaseTreeViewNode(TreeViewNode):
    """A tree node with a navigation destination and state saved between visits."""

    def __init__(self, destination: Destination | None = None, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.saved_state: dict[str, Any] = {}
        self.destination: Destination | None = destination

    def get_name(self) -> str:
        """Return the node's name, as the log and the tests know it."""
        return "<unknown>"


class ButtonTreeViewNode(Button, BaseTreeViewNode):
    """A node that is a button: a press opens or closes it, and its children may be made lazily."""

    TEXT_COLOR = TREE_VIEW_NODE_TEXT_COLOR
    BACKGROUND_COLOR = TREE_VIEW_NODE_BACKGROUND_COLOR

    # Has this node lazily created its children?
    populated = BooleanProperty(defaultvalue=False)
    # A zero-arg function to create children.
    populate_callback = ObjectProperty(defaultvalue=None, allownone=True)
    # Should expansion always rebuild the lazily-created children?
    repopulate_on_expand = BooleanProperty(defaultvalue=False)

    @override
    def get_name(self) -> str:
        return get_clean_text_without_extra(self.text)

    def on_press(self, *_args: object) -> None:
        """Open or close the node in its tree; an open node with no rows to show stays open."""
        # Node press will also toggle expand/collapse.
        nodes_treeview = self._get_nodes_treeview(self)
        if not nodes_treeview:
            return
        # A node with no rows under it has nothing to shut: its press opens it (which
        # closes its siblings and shows its view) and a later press leaves it open.
        # Toggled shut, every second press of a leaf went down the collapse path.
        if self.is_open and not self.has_rows_to_show():
            return
        nodes_treeview.toggle_node(self)

    def has_rows_to_show(self) -> bool:
        """Return whether the node has children, made or still to be made on expansion."""
        return bool(self.nodes) or self.populate_callback is not None

    @staticmethod
    def _get_nodes_treeview(node: ButtonTreeViewNode) -> TreeView | None:
        parent = node.parent
        while parent:
            if isinstance(parent, TreeView):
                return parent
            parent = parent.parent

        return None

    def ensure_populated(self) -> None:
        """Create the node's lazily-made children, once."""
        # Marked here too, not only on expansion: a goto populates the node and then
        # opens it without the expansion path, and every later goto or expansion
        # would add its children again.
        if self.populate_callback and not self.populated:
            self.populate_callback()
            self.populated = True


class MainTreeViewNode(ButtonTreeViewNode):
    """A node of the tree's top levels."""

    NODE_SIZE = (dp(400), dp(30))


class StoryGroupTreeViewNode(ButtonTreeViewNode):
    """A node for a group of stories: a series, a category, a tag."""

    NODE_WIDTH = dp(350)
    NODE_HEIGHT = dp(30)


class TickBoxTreeViewNode(StoryGroupTreeViewNode):
    """A row with a box before its text that a press ticks or clears.

    The box and its tick are drawn, not typed: the app's font has neither glyph.
    The row has nothing under it, so a press opens nothing; what the tick means is
    its press handler's business.
    """

    BOX_SIDE = dp(14)
    # From the row's left edge to its text: the box and the gap after it.
    TEXT_INDENT = BOX_SIDE + dp(10)

    ticked = BooleanProperty(defaultvalue=False)


class YearRangeTreeViewNode(ButtonTreeViewNode):
    """A node for a range of years."""

    # NumericProperty so callers can pass a wider NODE_WIDTH=dp(250) for CS/US ranges.
    NODE_WIDTH = NumericProperty(dp(150))
    NODE_HEIGHT = NumericProperty(dp(30))


class IntroTextTreeViewNode(BoxLayout, BaseTreeViewNode):
    """A non-selectable prose row: a playlist's introductory paragraph.

    Holds a single justified, hyphenated label styled like the bottom title
    view's extra-info text. The node's height tracks the label's texture height;
    Kivy's `TreeView` binds each node's `size` to its layout trigger, so a reflow
    (e.g. a window resize) re-lays out the tree by itself.
    """

    # Matches TitleTreeViewNode's NUM_LABEL_WIDTH + spacer + TITLE_LABEL_WIDTH so
    # the paragraph lines up with the title rows underneath it.
    NODE_WIDTH = dp(450)

    source_text = StringProperty("")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.no_selection = True

    @override
    def get_name(self) -> str:
        return "<playlist-intro>"


class ReadStateDot(Widget):
    """A title row's read mark: a disc for a finished story, half a disc for a part-read one.

    Drawn, not typed: the app's font has no such glyphs.
    """

    DOT_RADIUS = dp(6)

    # One of the `ReadState` values.
    state = StringProperty(ReadState.UNREAD.value)


class TitleTreeViewNode(BoxLayout, BaseTreeViewNode):
    """A story's row: its chronological number, its title, its read mark and its issue."""

    TEXT_COLOR = TREE_VIEW_NODE_TEXT_COLOR
    BACKGROUND_COLOR = TREE_VIEW_NODE_BACKGROUND_COLOR
    ROW_BACKGROUND_COLOR = BACKGROUND_COLOR

    ROW_HEIGHT = dp(30)
    NUM_LABEL_WIDTH = dp(40)
    TITLE_LABEL_WIDTH = dp(400)
    ISSUE_LABEL_WIDTH = TITLE_LABEL_WIDTH
    READ_DOT_WIDTH = dp(20)
    READ_DOT_RIGHT_MARGIN = dp(16)

    # One of the `ReadState` values; `ReaderTreeView.show_read_states` keeps it current.
    read_state = StringProperty(ReadState.UNREAD.value)

    NUM_LABEL_COLOR = (1.0, 1.0, 1.0, 1.0)
    ISSUE_LABEL_COLOR = (1.0, 1.0, 1.0, 1.0)

    def __init__(self, fanta_info: FantaComicBookInfo, **kwargs: object) -> None:
        kwargs.setdefault("destination", TitleDestination(fanta_info=fanta_info))
        super().__init__(**kwargs)
        self.fanta_info = fanta_info

    @override
    def get_name(self) -> str:
        return self.get_title().name

    def get_title(self) -> Titles:
        """Return the story's title."""
        return self.fanta_info.comic_book_info.title

    def get_title_str(self) -> str:
        """Return the story's title as the reading history records it."""
        return self.fanta_info.comic_book_info.get_title_str()

    @classmethod
    def create_from_fanta_info(
        cls, fanta_info: FantaComicBookInfo, on_press_callback: Callable, note: str = ""
    ) -> TitleTreeViewNode:
        """Create and configure a new TitleTreeViewNode.

        Args:
            fanta_info: The title.
            on_press_callback: Called when the row's number, title or issue is pressed.
            note: Said after the issue, in brackets: "heard only", or "" for nothing.

        Returns:
            The node.

        """
        node = cls(fanta_info)

        node.ids.num_label.text = str(fanta_info.fanta_chronological_number)
        node.ids.num_label.bind(on_press=on_press_callback)

        node.ids.title_label.text = fanta_info.comic_book_info.get_display_title()
        node.ids.title_label.bind(on_press=on_press_callback)

        add_footnote = title_needs_footnote(fanta_info)
        if not add_footnote:
            sup_font_size = 0
        else:
            font_manager: FontManager = App.get_running_app().font_manager
            sup_font_size = round(2.0 * font_manager.tree_view_issue_label_font_size)

        node.ids.issue_label.text = ReaderFormatter.get_issue_info(
            fanta_info,
            add_footnote,
            sup_font_size,
            color_to_markup_hex(theme().text_secondary),
        )
        if note:
            node.ids.issue_label.text += f" [i]({note})[/i]"
        node.ids.issue_label.bind(on_press=on_press_callback)

        return node


class TreeViewButton(Button):
    """A title row's number, which picks the title when pressed."""

    # The title node whose row holds it. Not `parent`: the kv set that to the node,
    # over the row Kivy had added it to, and the widget tree no longer matched.
    node = ObjectProperty(None, allownone=True)


class TitleTreeViewLabel(Button):
    """A title row's title, issue or spacer, which picks the title when pressed."""

    # The title node whose row holds it (see TreeViewButton.node).
    node = ObjectProperty(None, allownone=True)

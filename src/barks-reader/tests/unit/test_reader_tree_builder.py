from __future__ import annotations

import re
from unittest.mock import MagicMock, patch

import barks_reader.ui.reader_tree_builder
import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_reader.core import log_markers
from barks_reader.core.hyphen_break_engine import SOFT_HYPHEN
from barks_reader.core.log_markers import pattern
from barks_reader.core.navigation import (
    NodeKind,
    NodeRegistration,
    NodeSpec,
    OnlyUnreadDestination,
    PressAction,
    SeriesDestination,
    TagDestination,
    TagYearRangeDestination,
    YearRangeDestination,
    YearRangeKind,
)
from barks_reader.core.read_state import ReadState, ReadStates
from barks_reader.core.reader_formatter import hyphenate_text
from barks_reader.ui.reader_tree_builder import _YEAR_RANGE_KIND_TO_WIDTH, ReaderTreeBuilder
from barks_reader.ui.tree_view_nodes import (
    IntroTextTreeViewNode,
    MainTreeViewNode,
    StoryGroupTreeViewNode,
    TickBoxTreeViewNode,
    TitleTreeViewNode,
    YearRangeTreeViewNode,
)


@pytest.fixture
def mock_dependencies() -> dict[str, MagicMock]:
    tree_view = MagicMock()
    # add_node returns the node it was given (like the real TreeView).
    tree_view.add_node.side_effect = lambda node, parent=None: node  # noqa: ARG005
    return {
        "reader_settings": MagicMock(),
        "reader_tree_view": tree_view,
        "reader_tree_events": MagicMock(),
        "tree_view_manager": MagicMock(),
        "title_lists": MagicMock(),
    }


@pytest.fixture
def tree_builder(mock_dependencies: dict[str, MagicMock]) -> ReaderTreeBuilder:
    return ReaderTreeBuilder(**mock_dependencies, include_one_pagers_in_chrono=False)


def _build_with_spec(tree_builder: ReaderTreeBuilder, *specs: NodeSpec) -> None:
    with patch.object(
        barks_reader.ui.reader_tree_builder, "build_reader_tree_spec", return_value=specs
    ):
        tree_builder.build_main_screen_tree()


class TestWalking:
    def test_builds_widgets_for_each_spec_kind(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        spec = NodeSpec(
            kind=NodeKind.MAIN,
            text="Root",
            children=(
                NodeSpec(kind=NodeKind.STORY_GROUP, text="Group"),
                NodeSpec(
                    kind=NodeKind.YEAR_RANGE,
                    text="1942-1946",
                    destination=YearRangeDestination(
                        start=1942, end=1946, kind=YearRangeKind.CHRONO
                    ),
                ),
            ),
        )

        _build_with_spec(tree_builder, spec)

        added_nodes = [
            call.args[0] for call in mock_dependencies["reader_tree_view"].add_node.call_args_list
        ]
        assert isinstance(added_nodes[0], MainTreeViewNode)
        assert added_nodes[0].text == "Root"
        assert isinstance(added_nodes[1], StoryGroupTreeViewNode)
        assert isinstance(added_nodes[2], YearRangeTreeViewNode)

        # Children are parented to the root node.
        _, kwargs = mock_dependencies["reader_tree_view"].add_node.call_args_list[1]
        assert kwargs["parent"] is added_nodes[0]

        mock_dependencies["reader_tree_events"].finished_building.assert_called_once()
        mock_dependencies["reader_tree_view"].bind.assert_called()

    def test_intro_text_spec_builds_a_non_selectable_prose_node(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        # The spec carries soft-hyphen-marked prose, exactly as the tree spec builds it.
        intro_text = hyphenate_text("A brave introduction.")
        assert SOFT_HYPHEN in intro_text
        spec = NodeSpec(kind=NodeKind.INTRO_TEXT, text=intro_text)

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        assert isinstance(node, IntroTextTreeViewNode)
        assert node.source_text == intro_text
        assert node.no_selection
        assert node.destination is None

    @pytest.mark.parametrize("ticked", [True, False])
    def test_a_tick_box_spec_builds_a_row_ticked_as_the_spec_says(
        self,
        tree_builder: ReaderTreeBuilder,
        mock_dependencies: dict[str, MagicMock],
        ticked: bool,
    ) -> None:
        spec = NodeSpec(
            kind=NodeKind.TICK_BOX,
            text="Only stories not yet read",
            destination=OnlyUnreadDestination(),
            ticked=lambda: ticked,
        )

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        assert isinstance(node, TickBoxTreeViewNode)
        assert node.text == "Only stories not yet read"
        assert node.destination == OnlyUnreadDestination()
        assert node.ticked is ticked
        assert not node.has_rows_to_show()

    @pytest.mark.parametrize("was_ticked", [True, False])
    def test_a_press_on_the_only_unread_row_turns_the_tick_and_the_setting_over(
        self,
        tree_builder: ReaderTreeBuilder,
        mock_dependencies: dict[str, MagicMock],
        loguru_sink: list[str],
        was_ticked: bool,
    ) -> None:
        settings = mock_dependencies["reader_settings"]
        settings.choose_only_unread = was_ticked
        spec = NodeSpec(
            kind=NodeKind.TICK_BOX,
            text="Only stories not yet read",
            destination=OnlyUnreadDestination(),
            press_action=PressAction.TICK_ONLY_UNREAD,
            ticked=lambda: settings.choose_only_unread,
        )
        _build_with_spec(tree_builder, spec)
        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]

        node.dispatch("on_press")

        assert settings.choose_only_unread is not was_ticked
        assert node.ticked is not was_ticked
        wanted = re.compile(pattern(log_markers.CHOOSE_ONLY_UNREAD_SET, value=not was_ticked))
        assert any(wanted.search(line) for line in loguru_sink)

        node.dispatch("on_press")  # and back again: each press is one turn

        assert settings.choose_only_unread is was_ticked
        assert node.ticked is was_ticked

    def test_press_action_binds_manager_handler(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        spec = NodeSpec(kind=NodeKind.MAIN, text="Leaf", press_action=PressAction.OPEN_ARTICLE)

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        handler = mock_dependencies["tree_view_manager"].on_article_node_pressed
        node.dispatch("on_press")
        handler.assert_called_once_with(node)

    def test_registration_hook_receives_created_node(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        spec = NodeSpec(kind=NodeKind.MAIN, text="Search", register_as=NodeRegistration.SEARCH)

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        mock_dependencies["tree_view_manager"].on_search_node_created.assert_called_once_with(node)


class TestTiming:
    def test_the_build_logs_how_long_it_took(
        self, tree_builder: ReaderTreeBuilder, loguru_sink: list[str]
    ) -> None:
        """The GUI suite holds this duration to a budget (TREE_NODES_LOADED)."""
        _build_with_spec(tree_builder)
        assert any(re.search(pattern(log_markers.TREE_NODES_LOADED), m) for m in loguru_sink)


class TestYearRangeNodeWidth:
    @pytest.mark.parametrize(
        ("destination", "kind"),
        [
            (YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CS), YearRangeKind.CS),
            (
                TagYearRangeDestination(tag=Tags.SPLASH_FULL, start=1947, end=1952),
                YearRangeKind.TAG,
            ),
        ],
    )
    def test_a_year_range_node_is_as_wide_as_its_destination_s_kind_says(
        self,
        tree_builder: ReaderTreeBuilder,
        mock_dependencies: dict[str, MagicMock],
        destination: YearRangeDestination | TagYearRangeDestination,
        kind: YearRangeKind,
    ) -> None:
        spec = NodeSpec(kind=NodeKind.YEAR_RANGE, text="1942-1946", destination=destination)

        _build_with_spec(tree_builder, spec)

        added = [c.args[0] for c in mock_dependencies["reader_tree_view"].add_node.call_args_list]
        node = next(n for n in added if isinstance(n, YearRangeTreeViewNode))
        assert _YEAR_RANGE_KIND_TO_WIDTH[kind] == node.NODE_WIDTH


class TestLookupNodeCollection:
    def test_chrono_year_range_nodes_are_indexed(self, tree_builder: ReaderTreeBuilder) -> None:
        spec = NodeSpec(
            kind=NodeKind.YEAR_RANGE,
            text="1942-1946",
            destination=YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CHRONO),
        )

        _build_with_spec(tree_builder, spec)

        assert set(tree_builder.year_range_nodes) == {(YearRangeKind.CHRONO, (1942, 1946))}

    def test_series_nodes_are_indexed_by_the_series_name(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        specs = [
            NodeSpec(
                kind=NodeKind.STORY_GROUP,
                text=f"[b]{name}[/b]",
                destination=SeriesDestination(series_name=name),
            )
            for name in ("One Pagers", "Covers")
        ]

        _build_with_spec(tree_builder, *specs)

        added = [c.args[0] for c in mock_dependencies["reader_tree_view"].add_node.call_args_list]
        assert set(tree_builder.series_nodes) == {"One Pagers", "Covers"}
        for name, node in tree_builder.series_nodes.items():
            assert node in added
            assert node.destination == SeriesDestination(series_name=name)
        assert tree_builder.year_range_nodes == {}

    def test_tag_nodes_are_indexed_by_the_tag_and_the_first_of_two_is_kept(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        specs = [
            NodeSpec(kind=NodeKind.STORY_GROUP, text=text, destination=TagDestination(tag=tag))
            for text, tag in (
                ("Pete", Tags.BLACK_PETE),
                ("Gus", Tags.GUS_GOOSE),
                ("Pete again", Tags.BLACK_PETE),
            )
        ]

        _build_with_spec(tree_builder, *specs)

        added = [c.args[0] for c in mock_dependencies["reader_tree_view"].add_node.call_args_list]
        assert tree_builder.find_tag_node(Tags.BLACK_PETE) is added[0]
        assert tree_builder.find_tag_node(Tags.GUS_GOOSE) is added[1]
        assert tree_builder.find_tag_node(Tags.AIRPLANES) is None

    @pytest.mark.parametrize("lazy_first", [True, False])
    def test_a_lazy_groups_tag_is_made_when_it_is_looked_for(
        self,
        tree_builder: ReaderTreeBuilder,
        mock_dependencies: dict[str, MagicMock],
        lazy_first: bool,
    ) -> None:
        # The Gneezles are a one-off character and a cultural group: the first is kept.
        def tag_spec(text: str, tag: Tags) -> NodeSpec:
            return NodeSpec(
                kind=NodeKind.STORY_GROUP, text=text, destination=TagDestination(tag=tag)
            )

        group = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="G",
            lazy_children=lambda: (
                tag_spec("lazy Gneezles", Tags.GNEEZLES),
                tag_spec("lazy Gus", Tags.GUS_GOOSE),
            ),
            lazy_tags=(Tags.GNEEZLES, Tags.GUS_GOOSE),
        )
        made_at_once = tag_spec("Gneezles", Tags.GNEEZLES)
        specs = (group, made_at_once) if lazy_first else (made_at_once, group)
        add_node = mock_dependencies["reader_tree_view"].add_node

        _build_with_spec(tree_builder, *specs)
        assert add_node.call_count == len(specs)  # the lazy rows are not made

        gneezles = tree_builder.find_tag_node(Tags.GNEEZLES)
        gus = tree_builder.find_tag_node(Tags.GUS_GOOSE)

        assert gneezles is not None
        assert gneezles.text == ("lazy Gneezles" if lazy_first else "Gneezles")
        assert gus is not None
        assert gus.text == "lazy Gus"
        assert tree_builder.find_tag_node(Tags.GNEEZLES) is gneezles
        # Made once, however often they are looked for.
        assert add_node.call_count == len(specs) + len(group.lazy_tags)

    def test_cs_year_range_nodes_are_not_indexed(self, tree_builder: ReaderTreeBuilder) -> None:
        spec = NodeSpec(
            kind=NodeKind.YEAR_RANGE,
            text="1942-1946",
            destination=YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CS),
        )

        _build_with_spec(tree_builder, spec)

        assert tree_builder.year_range_nodes == {}

    def test_one_pager_year_range_nodes_are_indexed(self, tree_builder: ReaderTreeBuilder) -> None:
        spec = NodeSpec(
            kind=NodeKind.YEAR_RANGE,
            text="1946-1952",
            destination=YearRangeDestination(start=1946, end=1952, kind=YearRangeKind.ONE_PAGER),
        )

        _build_with_spec(tree_builder, spec)

        assert set(tree_builder.year_range_nodes) == {(YearRangeKind.ONE_PAGER, (1946, 1952))}

    def test_cover_year_range_nodes_are_indexed(self, tree_builder: ReaderTreeBuilder) -> None:
        spec = NodeSpec(
            kind=NodeKind.YEAR_RANGE,
            text="1960-1965",
            destination=YearRangeDestination(start=1960, end=1965, kind=YearRangeKind.COVER),
        )

        _build_with_spec(tree_builder, spec)

        assert set(tree_builder.year_range_nodes) == {(YearRangeKind.COVER, (1960, 1965))}


class TestDeferredPopulation:
    def test_lazy_children_defer_until_populate_callback(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        fanta_info = MagicMock()
        lazy_rows = (NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=fanta_info),)
        spec = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="Tag",
            destination=TagDestination(tag=Tags.AIRPLANES),
            lazy_children=lambda: lazy_rows,
        )

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        assert node.populate_callback is not None
        assert node.populated is False
        assert node.is_leaf is False
        # No title row created yet.
        assert mock_dependencies["reader_tree_view"].add_node.call_count == 1

        title_node = MagicMock()
        with patch.object(
            TitleTreeViewNode, "create_from_fanta_info", return_value=title_node
        ) as mock_create:
            node.populate_callback()

        mock_create.assert_called_once_with(
            fanta_info, mock_dependencies["tree_view_manager"].on_title_row_button_pressed, ""
        )
        mock_dependencies["reader_tree_view"].add_node.assert_called_with(title_node, parent=node)

    def test_populating_logs_the_node_and_its_children_count(
        self,
        tree_builder: ReaderTreeBuilder,
        mock_dependencies: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        # A GUI test counts these lines: one per node, however often a goto reaches it.
        lazy_rows = tuple(
            NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=MagicMock()) for _ in range(3)
        )
        spec = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="Tag",
            destination=TagDestination(tag=Tags.AIRPLANES),
            lazy_children=lambda: lazy_rows,
        )
        _build_with_spec(tree_builder, spec)
        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]

        with patch.object(TitleTreeViewNode, "create_from_fanta_info", return_value=MagicMock()):
            node.populate_callback()

        populated = [
            m
            for m in loguru_sink
            if re.search(pattern(log_markers.POPULATED_NODE, name="Tag", count=3), m)
        ]
        assert len(populated) == 1

    def test_populating_logs_the_read_marks_its_rows_were_made_with(
        self, mock_dependencies: dict[str, MagicMock], loguru_sink: list[str]
    ) -> None:
        # A GUI test reads the marks of a list from this line: the dots are only pixels.
        read_states = ReadStates(
            finished=frozenset({"Lost in the Andes!", "Vacation Time"}),
            left_mid_way=("Vacation Time",),
        )
        builder = ReaderTreeBuilder(**mock_dependencies, read_states=lambda: read_states)
        rows = []
        for title_str in ("Lost in the Andes!", "Vacation Time", "Trick or Treat", "Old Castle"):
            fanta_info = MagicMock()
            fanta_info.comic_book_info.get_title_str.return_value = title_str
            rows.append(NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=fanta_info))
        intro = NodeSpec(kind=NodeKind.INTRO_TEXT, text="An intro row has no mark.")
        spec = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="Tag",
            destination=TagDestination(tag=Tags.AIRPLANES),
            lazy_children=lambda: (intro, *rows),
        )
        _build_with_spec(builder, spec)
        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]

        with patch.object(TitleTreeViewNode, "create_from_fanta_info", return_value=MagicMock()):
            node.populate_callback()

        assert (
            log_markers.POPULATED_READ_MARKS.format(name="Tag", finished=1, part_read=1, unread=2)
            in loguru_sink
        )

    def test_with_no_read_states_populating_logs_no_read_marks(
        self,
        tree_builder: ReaderTreeBuilder,
        mock_dependencies: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        spec = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="Tag",
            destination=TagDestination(tag=Tags.AIRPLANES),
            lazy_children=lambda: (NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=MagicMock()),),
        )
        _build_with_spec(tree_builder, spec)
        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]

        with patch.object(TitleTreeViewNode, "create_from_fanta_info", return_value=MagicMock()):
            node.populate_callback()

        assert not any(line.startswith("Read marks under") for line in loguru_sink)

    def test_repopulate_on_expand_flag_defaults_to_false(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        spec = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="Tag",
            destination=TagDestination(tag=Tags.AIRPLANES),
            lazy_children=lambda: (),
        )

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        assert node.repopulate_on_expand is False

    def test_repopulate_on_expand_flag_is_copied_to_node(
        self, tree_builder: ReaderTreeBuilder, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        spec = NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text="Surprise me",
            lazy_children=lambda: (),
            repopulate_on_expand=True,
        )

        _build_with_spec(tree_builder, spec)

        node = mock_dependencies["reader_tree_view"].add_node.call_args.args[0]
        assert node.repopulate_on_expand is True
        assert node.populate_callback is not None
        assert node.is_leaf is False


class TestReadMarks:
    def test_a_title_row_is_made_with_its_story_s_read_state(
        self, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        read_states = ReadStates(finished=frozenset({"Lost in the Andes!"}))
        builder = ReaderTreeBuilder(**mock_dependencies, read_states=lambda: read_states)
        fanta_info = MagicMock()
        fanta_info.comic_book_info.get_title_str.return_value = "Lost in the Andes!"
        title_node = MagicMock()

        with patch.object(TitleTreeViewNode, "create_from_fanta_info", return_value=title_node):
            _build_with_spec(builder, NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=fanta_info))

        assert title_node.read_state == ReadState.FINISHED.value

    def test_the_states_are_asked_for_when_the_row_is_made_not_when_the_builder_is(
        self, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        # A lazy node's rows are made long after boot: they show the history as it is then.
        states = [ReadStates()]
        builder = ReaderTreeBuilder(**mock_dependencies, read_states=lambda: states[0])
        fanta_info = MagicMock()
        fanta_info.comic_book_info.get_title_str.return_value = "Vacation Time"
        title_node = MagicMock()
        states[0] = ReadStates(left_mid_way=("Vacation Time",))

        with patch.object(TitleTreeViewNode, "create_from_fanta_info", return_value=title_node):
            _build_with_spec(builder, NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=fanta_info))

        assert title_node.read_state == ReadState.PART_READ.value

    def test_with_no_states_given_a_row_keeps_the_state_it_was_made_with(
        self, tree_builder: ReaderTreeBuilder
    ) -> None:
        title_node = MagicMock()
        title_node.read_state = "as made"

        with patch.object(TitleTreeViewNode, "create_from_fanta_info", return_value=title_node):
            _build_with_spec(
                tree_builder, NodeSpec(kind=NodeKind.TITLE_ROW, fanta_info=MagicMock())
            )

        assert title_node.read_state == "as made"

    def test_the_spec_is_built_with_the_same_states(
        self, mock_dependencies: dict[str, MagicMock]
    ) -> None:
        def read_states() -> ReadStates:
            return ReadStates()

        builder = ReaderTreeBuilder(**mock_dependencies, read_states=read_states)

        with patch.object(
            barks_reader.ui.reader_tree_builder, "build_reader_tree_spec", return_value=()
        ) as build_spec:
            builder.build_main_screen_tree()

        assert build_spec.call_args.kwargs["read_states"] is read_states

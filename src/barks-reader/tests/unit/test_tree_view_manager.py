# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, call, patch

import barks_reader.ui.tree_view_manager
import pytest
from barks_fantagraphics.barks_tags import TagGroups, Tags
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core import log_markers
from barks_reader.core.document_chapters import DocumentChapter
from barks_reader.core.navigation import (
    AllSearchDestination,
    ArticleDestination,
    AtlasDestination,
    BackHistory,
    CharactersDestination,
    ChronologicalDestination,
    CorpusStatsDestination,
    DocumentDestination,
    IntroDestination,
    IrregularPanelsDestination,
    LedgerDestination,
    MainIndexDestination,
    QuotesDestination,
    RandomTitlesDestination,
    ReopenKind,
    SearchDestination,
    SignsDestination,
    SilhouettesDestination,
    SoundEffectsDestination,
    SpeechIndexDestination,
    SpeechWordsDestination,
    SplashesDestination,
    StoriesDestination,
    TagDestination,
    TagGroupDestination,
    TagSearchDestination,
    TitleDestination,
    TitleSearchDestination,
    TreeLocation,
    VisitKind,
    WikiIndexDestination,
    WordSearchDestination,
)
from barks_reader.core.navigation.view_states import ViewStates
from barks_reader.core.search_focus import SearchScreenMode
from barks_reader.core.testing import fake_fanta_info
from barks_reader.ui.tree_view_manager import TreeViewManager
from barks_reader.ui.tree_view_nodes import (
    BaseTreeViewNode,
    ButtonTreeViewNode,
    IntroTextTreeViewNode,
    ReaderTreeView,
    TitleTreeViewNode,
)
from unit_helpers import run_last_scheduled

if TYPE_CHECKING:
    from collections.abc import Generator

    from barks_reader.core.navigation import Destination

_ELSEWHERE: TreeLocation = ("Elsewhere", "root")


def _location(node: MagicMock) -> TreeLocation:
    return (node.get_name.return_value, "root")


def _remember(mock_tree: MagicMock, *nodes: MagicMock) -> BackHistory:
    """Give `mock_tree` a history of jumps through `nodes`, top-level rows, then elsewhere."""
    history = BackHistory()
    for number, node in enumerate(nodes):
        if not isinstance(node.get_name.return_value, str):
            node.get_name.return_value = f"Node {number}"
        history.visit(_location(node), VisitKind.JUMP)
    history.visit(_ELSEWHERE, VisitKind.JUMP)
    mock_tree.back_history = history
    mock_tree.root.nodes = list(nodes)
    return history


class TestTreeViewManager:
    @pytest.mark.usefixtures("tree_view_manager")
    def test_init(self, screen_mocks: dict[str, MagicMock]) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        assert mock_tree.bind.call_count == 2  # noqa: PLR2004

    def test_setup_and_select_node_title_node(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        fanta = fake_fanta_info()
        node = MagicMock(spec=TitleTreeViewNode)
        node.get_name.return_value = "Title Node"
        node.destination = TitleDestination(fanta_info=fanta)

        with patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock:
            tree_view_manager.setup_and_select_node(node)

            screen_mocks["tree_view"].deselect_and_close_open_nodes.assert_called_once()
            screen_mocks["tree_view"].open_all_parent_nodes.assert_called_with(node)
            screen_mocks["tree_view"].select_node.assert_called_with(node)

            tree_view_manager_deps["nav_coordinator"].select_title.assert_called_once()

            # Check scroll_to_node scheduled
            mock_clock.assert_called()

    @pytest.mark.parametrize("is_open", [True, False])
    def test_setting_up_a_button_node_never_presses_it(
        self, tree_view_manager: TreeViewManager, is_open: bool
    ) -> None:
        """A simulated press toggled the node it had just opened shut again."""
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = is_open
        node.destination = IntroDestination()

        tree_view_manager.setup_and_select_node(node)

        node.trigger_action.assert_not_called()

    def test_setting_up_a_button_node_left_open_shows_its_view(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        """No expansion fires for a node that is open already, so it is shown here."""
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = True
        node.destination = IntroDestination()

        tree_view_manager.setup_and_select_node(node)

        tree_view_manager_deps["renderer"].render.assert_called_with(
            IntroDestination(), preserve_top_view=False, preserve_fun_view=False
        )

    def test_set_view_state_for_node_renders_destination(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        # The generic handler bound as on_press for the simple index/search/statistics
        # nodes: it renders the node's destination (replacing ~7 boilerplate handlers).
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = MainIndexDestination()

        tree_view_manager.set_view_state_for_node(node)

        tree_view_manager_deps["renderer"].render.assert_called_with(
            MainIndexDestination(), preserve_top_view=False, preserve_fun_view=False
        )

    def test_set_view_state_for_node_without_destination_raises(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = None
        node.get_name.return_value = "Bad Node"

        with pytest.raises(RuntimeError, match="no destination"):
            tree_view_manager.set_view_state_for_node(node)

    def test_deselect_and_close_open_nodes(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        screen_mocks["tree_view"].deselect_and_close_open_nodes.return_value = 1

        tree_view_manager.deselect_and_close_open_nodes()

        tree_view_manager_deps["renderer"].render_state.assert_called_with(ViewStates.INITIAL)

    def test_go_back_to_previous_node(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        screen_mocks["tree_view"].deselect_and_close_open_nodes.return_value = 0

        # Case 1: Nothing to go back to: the tree is collapsed.
        mock_tree.back_history = BackHistory()
        tree_view_manager.go_back_to_previous_node()
        screen_mocks["tree_view"].deselect_and_close_open_nodes.assert_called()
        mock_tree.collapsed_by_user.assert_called_once_with()

        # Case 2: Ordinary previous node -> re-select it, don't touch the wiki.
        prev_node = MagicMock(spec=ButtonTreeViewNode)
        prev_node.destination = IntroDestination()
        _remember(mock_tree, prev_node)

        # We need to mock setup_and_select_node to avoid recursion/complexity
        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()
            # Under the images the node was left with, as a collapse keeps them.
            mock_setup.assert_called_with(prev_node, keep_images=True)
        tree_view_manager_deps["nav_coordinator"].open_wiki.assert_not_called()

    def test_setting_up_a_node_for_go_back_keeps_the_images_through_its_renders(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        """The node's view is rendered once, by its expansion, and keeps the images."""
        node = MagicMock(spec=ButtonTreeViewNode)
        node.populate_callback = None
        node.destination = SearchDestination()
        node.get_name.return_value = "Search"
        node.is_open = False
        node.nodes = []
        node.parent_node = MagicMock()
        node.parent_node.nodes = [node]
        tree_view = screen_mocks["tree_view"]
        tree_view.open_node.side_effect = lambda n: tree_view_manager.on_node_expanded(
            MagicMock(), n
        )
        renderer = tree_view_manager_deps["renderer"]

        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating"):
            tree_view_manager.setup_and_select_node(node, keep_images=True)
        assert renderer.render.call_args_list == [
            call(SearchDestination(), preserve_top_view=True, preserve_fun_view=True),
        ]
        assert log_markers.NODE_IMAGES_KEPT.format(name="Search") in loguru_sink
        assert tree_view_manager._keep_images_for_caller is False

        # A plain setup (the saved-node restore at boot) picks fresh images as before.
        renderer.render.reset_mock()
        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating"):
            tree_view_manager.setup_and_select_node(node)
        assert renderer.render.call_args_list == [
            call(SearchDestination(), preserve_top_view=False, preserve_fun_view=False),
        ]

    def test_a_failed_open_on_go_back_leaves_later_renders_fresh(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.get_name.return_value = "Search"
        screen_mocks["tree_view"].open_node.side_effect = RuntimeError("populate failed")

        with pytest.raises(RuntimeError, match="populate failed"):
            tree_view_manager.setup_and_select_node(node, keep_images=True)

        assert tree_view_manager._keep_images_for_caller is False
        assert tree_view_manager._opening_for_caller is False

    def test_go_back_to_a_node_left_open_keeps_the_images(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = True
        node.destination = TitleSearchDestination()
        node.get_name.return_value = "Title Search"
        renderer = tree_view_manager_deps["renderer"]

        tree_view_manager.setup_and_select_node(node, keep_images=True)

        renderer.render.assert_called_once_with(
            TitleSearchDestination(), preserve_top_view=True, preserve_fun_view=True
        )

        # A press of its own, outside Go Back, picks fresh images.
        renderer.render.reset_mock()
        tree_view_manager.set_view_state_for_node(node)
        renderer.render.assert_called_once_with(
            TitleSearchDestination(), preserve_top_view=False, preserve_fun_view=False
        )

    def test_go_back_to_previous_node_reopens_wiki(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        # Back to the 'Carl Barks Wiki' node re-opens the wiki reader (which resumes
        # its last-viewed page) instead of rendering the static index placeholder.
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        wiki_node = MagicMock(spec=ButtonTreeViewNode)
        wiki_node.destination = WikiIndexDestination()
        _remember(mock_tree, wiki_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(wiki_node)
        tree_view_manager_deps["nav_coordinator"].open_wiki.assert_called_once_with()
        mock_setup.assert_not_called()

    def test_go_back_to_by_the_numbers_reopens_it(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        stats_node = MagicMock(spec=ButtonTreeViewNode)
        stats_node.destination = CorpusStatsDestination()
        _remember(mock_tree, stats_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(stats_node)
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_called_once_with()
        mock_setup.assert_not_called()

    def test_go_back_to_the_atlas_reopens_it(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        atlas_node = MagicMock(spec=ButtonTreeViewNode)
        atlas_node.destination = AtlasDestination()
        _remember(mock_tree, atlas_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(atlas_node)
        tree_view_manager_deps["nav_coordinator"].open_atlas.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_ledger_reopens_it(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        ledger_node = MagicMock(spec=ButtonTreeViewNode)
        ledger_node.destination = LedgerDestination()
        _remember(mock_tree, ledger_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(ledger_node)
        tree_view_manager_deps["nav_coordinator"].open_ledger.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_quotes_reopens_it(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        quotes_node = MagicMock(spec=ButtonTreeViewNode)
        quotes_node.destination = QuotesDestination()
        _remember(mock_tree, quotes_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(quotes_node)
        tree_view_manager_deps["nav_coordinator"].open_quotes.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_sound_effects_reopens_them(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        sound_effects_node = MagicMock(spec=ButtonTreeViewNode)
        sound_effects_node.destination = SoundEffectsDestination()
        _remember(mock_tree, sound_effects_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(sound_effects_node)
        tree_view_manager_deps["nav_coordinator"].open_sound_effects.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_characters_reopens_them(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        characters_node = MagicMock(spec=ButtonTreeViewNode)
        characters_node.destination = CharactersDestination()
        _remember(mock_tree, characters_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(characters_node)
        tree_view_manager_deps["nav_coordinator"].open_characters.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_signs_reopens_them(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        signs_node = MagicMock(spec=ButtonTreeViewNode)
        signs_node.destination = SignsDestination()
        _remember(mock_tree, signs_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(signs_node)
        tree_view_manager_deps["nav_coordinator"].open_signs.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_splashes_reopens_them(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        splashes_node = MagicMock(spec=ButtonTreeViewNode)
        splashes_node.destination = SplashesDestination()
        _remember(mock_tree, splashes_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(splashes_node)
        tree_view_manager_deps["nav_coordinator"].open_splashes.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_silhouettes_reopens_them(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        silhouettes_node = MagicMock(spec=ButtonTreeViewNode)
        silhouettes_node.destination = SilhouettesDestination()
        _remember(mock_tree, silhouettes_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(silhouettes_node)
        tree_view_manager_deps["nav_coordinator"].open_silhouettes.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_go_back_to_the_irregular_panels_reopens_them(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        irregular_panels_node = MagicMock(spec=ButtonTreeViewNode)
        irregular_panels_node.destination = IrregularPanelsDestination()
        _remember(mock_tree, irregular_panels_node)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        screen_mocks["tree_view"].select_node.assert_called_with(irregular_panels_node)
        tree_view_manager_deps["nav_coordinator"].open_irregular_panels.assert_called_once_with()
        tree_view_manager_deps["nav_coordinator"].open_corpus_stats.assert_not_called()
        mock_setup.assert_not_called()

    def test_every_screen_go_back_reopens_has_a_way_to_open_it(self) -> None:
        assert set(barks_reader.ui.tree_view_manager._REOPEN_ON_BACK) == set(ReopenKind)

    def test_go_back_to_a_chapter_reopens_it_where_it_was_left(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        # Back after a chapter's Go to Story opens the chapter again, at the page the
        # story was picked from, not the chapter node's static view.
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        chapter_node = MagicMock(spec=ButtonTreeViewNode)
        chapter_node.destination = DocumentDestination(
            view_state=ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            doc_dir=Path("/docs/illustrated-history/04-becoming-himself"),
            title="Becoming Himself",
        )
        _remember(mock_tree, chapter_node)

        with (
            patch.object(tree_view_manager, "setup_and_select_node") as mock_setup,
            patch.object(tree_view_manager, "scroll_to_node") as mock_scroll,
        ):
            tree_view_manager.go_back_to_previous_node()

        # The tree as a fresh open leaves it, so the chapter's close lands on its node
        # and not on the story's branch it was left for.
        screen_mocks["tree_view"].deselect_and_close_open_nodes.assert_called_once_with()
        screen_mocks["tree_view"].open_all_parent_nodes.assert_called_once_with(chapter_node)
        screen_mocks["tree_view"].select_node.assert_called_with(chapter_node)
        mock_scroll.assert_called_once_with(chapter_node)
        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_once_with(
            Path("/docs/illustrated-history/04-becoming-himself"),
            "Becoming Himself",
            ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            resume=True,
            chapters=(),
        )
        mock_setup.assert_not_called()

    def test_on_node_collapsed(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = IntroDestination()
        node.get_name.return_value = "Themes"

        with patch.object(tree_view_manager._scroll_pinner, "pin_while_collapsing") as pin:
            tree_view_manager.on_node_collapsed(MagicMock(), node)

        # The row stays put as its children go.
        pin.assert_called_once_with(node)
        # A collapse renders the node's view under the images already on show.
        tree_view_manager_deps["renderer"].render.assert_called_with(
            IntroDestination(), preserve_top_view=True, preserve_fun_view=True
        )
        assert log_markers.NODE_IMAGES_KEPT.format(name="Themes") in loguru_sink

    def test_a_collapse_with_state_changes_suppressed_is_not_pinned(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = IntroDestination()

        with (
            patch.object(tree_view_manager._scroll_pinner, "pin_while_collapsing") as pin,
            tree_view_manager.suppress_view_state_changes(),
        ):
            tree_view_manager.on_node_collapsed(MagicMock(), node)

        pin.assert_not_called()

    def test_go_back_walks_the_places_newest_first_and_then_collapses(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        screen_mocks["tree_view"].deselect_and_close_open_nodes.return_value = 0
        first, second = (MagicMock(spec=ButtonTreeViewNode) for _ in range(2))
        first.destination = second.destination = IntroDestination()
        _remember(mock_tree, first, second)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()
            tree_view_manager.go_back_to_previous_node()
            mock_tree.collapsed_by_user.assert_not_called()
            tree_view_manager.go_back_to_previous_node()

        assert [c.args[0] for c in mock_setup.call_args_list] == [second, first]
        mock_tree.collapsed_by_user.assert_called_once_with()

    def test_go_back_selects_inside_stepping_so_it_remembers_nothing(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        prev_node = MagicMock(spec=ButtonTreeViewNode)
        prev_node.destination = IntroDestination()
        _remember(mock_tree, prev_node)
        calls = MagicMock()
        calls.attach_mock(mock_tree.stepping.return_value.__enter__, "enter")
        calls.attach_mock(mock_tree.stepping.return_value.__exit__, "exit")

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            calls.attach_mock(mock_setup, "setup")
            tree_view_manager.go_back_to_previous_node()

        assert [c[0] for c in calls.mock_calls] == ["enter", "setup", "exit"]

    def test_go_back_to_a_row_made_lazily_makes_the_rows_on_the_way(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        title = MagicMock(spec=TitleTreeViewNode)
        title.get_name.return_value = "LOST_IN_THE_ANDES"
        title.destination = TitleDestination(fanta_info=fake_fanta_info())
        group = MagicMock(spec=ButtonTreeViewNode)
        group.get_name.return_value = "1942"
        group.nodes = []
        group.ensure_populated.side_effect = lambda: group.nodes.append(title)
        history = BackHistory()
        history.visit(("LOST_IN_THE_ANDES", "1942", "root"), VisitKind.JUMP)
        history.visit(_ELSEWHERE, VisitKind.JUMP)
        mock_tree.back_history = history
        mock_tree.root.nodes = [group]

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        mock_setup.assert_called_once_with(title, keep_images=True)
        group.ensure_populated.assert_called_once_with()
        mock_tree.toggle_node.assert_not_called()

    def test_go_back_to_a_row_gone_from_the_tree_goes_to_its_ancestor(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        group = MagicMock(spec=ButtonTreeViewNode)
        group.get_name.return_value = "Choose for me"
        group.destination = IntroDestination()
        group.nodes = []
        history = BackHistory()
        history.visit(("A_TITLE_SINCE_REPLACED", "Choose for me", "root"), VisitKind.JUMP)
        history.visit(_ELSEWHERE, VisitKind.JUMP)
        mock_tree.back_history = history
        mock_tree.root.nodes = [group]

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        mock_setup.assert_called_once_with(group, keep_images=True)
        gone = log_markers.BACK_NODE_ANCESTOR
        assert gone.format(name="A_TITLE_SINCE_REPLACED", ancestor="Choose for me") in loguru_sink

    def test_go_back_passes_over_a_place_wholly_gone_from_the_tree(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        still_there = MagicMock(spec=ButtonTreeViewNode)
        still_there.destination = IntroDestination()
        history = _remember(mock_tree, still_there)
        history.visit(("A Playlist Since Deleted", "root"), VisitKind.STEP)
        history.visit(_ELSEWHERE, VisitKind.JUMP)

        with patch.object(tree_view_manager, "setup_and_select_node") as mock_setup:
            tree_view_manager.go_back_to_previous_node()

        mock_setup.assert_called_once_with(still_there, keep_images=True)
        assert log_markers.BACK_NODE_GONE.format(name="A Playlist Since Deleted") in loguru_sink

    def test_go_back_with_every_place_gone_collapses_the_tree(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        screen_mocks["tree_view"].deselect_and_close_open_nodes.return_value = 0
        history = BackHistory()
        history.visit(("Gone", "root"), VisitKind.JUMP)
        history.visit(_ELSEWHERE, VisitKind.JUMP)
        mock_tree.back_history = history
        mock_tree.root.nodes = []

        tree_view_manager.go_back_to_previous_node()

        mock_tree.collapsed_by_user.assert_called_once_with()
        assert log_markers.GOING_BACK_TO_NOWHERE in loguru_sink

    def test_go_back_ends_on_a_history_that_never_says_it_is_empty(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        """A loop that waited for None ran until the machine had no memory (2026-11-25)."""
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        screen_mocks["tree_view"].deselect_and_close_open_nodes.return_value = 0
        places = 3
        mock_tree.back_history.depth = places
        mock_tree.back_history.back.return_value = ("Gone", "root")
        mock_tree.root.nodes = []

        tree_view_manager.go_back_to_previous_node()

        assert mock_tree.back_history.back.call_count == places

    def test_enter_on_a_node_tells_the_history_before_the_press(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        node = MagicMock(spec=ButtonTreeViewNode)

        tree_view_manager.activate_node(node, by_enter=True)

        mock_tree.opened_by_enter.assert_called_once_with(node)
        node.trigger_action.assert_called_once()

    def test_a_press_that_is_not_enter_tells_the_history_nothing(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view

        tree_view_manager.activate_node(MagicMock(spec=ButtonTreeViewNode))

        mock_tree.opened_by_enter.assert_not_called()

    def test_only_the_users_collapse_is_a_jump_to_nowhere(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        screen_mocks["tree_view"].deselect_and_close_open_nodes.return_value = 0

        tree_view_manager.deselect_and_close_open_nodes()
        mock_tree.collapsed_by_user.assert_not_called()

        tree_view_manager.deselect_and_close_open_nodes(from_collapse_all=True)
        mock_tree.collapsed_by_user.assert_called_once_with()

    def test_a_title_row_collapsed_or_expanded_changes_no_view(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        """A title row is told by its destination; it has nothing to open or close."""
        row = MagicMock(destination=TitleDestination(fanta_info=fake_fanta_info()))
        overlay = cast("MagicMock", tree_view_manager._collapse_overlay)

        with (
            patch.object(tree_view_manager._scroll_pinner, "pin_while_collapsing") as pin,
            patch.object(tree_view_manager._scroll_pinner, "pin_while_populating") as populate,
        ):
            tree_view_manager.on_node_collapsed(MagicMock(), row)
            tree_view_manager.on_node_expanded(MagicMock(), row)

        pin.assert_not_called()
        populate.assert_not_called()
        overlay.track_node.assert_not_called()
        tree_view_manager_deps["renderer"].render.assert_not_called()

    def test_scrolling_to_a_node_lets_the_pins_under_way_go(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        node = MagicMock()
        with (
            patch.object(tree_view_manager._scroll_pinner, "cancel_pending_pins") as let_go,
            patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock,
        ):
            tree_view_manager.scroll_to_node(node)
            run_last_scheduled(mock_clock)

        let_go.assert_called_once_with()
        screen_mocks["tree_view"].scroll_to_node.assert_called_once_with(node)

    def test_on_node_expanded(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.populate_callback = MagicMock()
        node.populated = False
        node.repopulate_on_expand = False
        node.destination = IntroDestination()
        node.parent_node = MagicMock()
        node.parent_node.nodes = [node]  # No siblings to close

        # Mock the scroll pinner to avoid the complex scroll-stabilization logic.
        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating") as mock_pin:
            tree_view_manager.on_node_expanded(MagicMock(), node)

            # The node populates itself under the pin, and marks itself populated.
            mock_pin.assert_called_with(node, populate=node.ensure_populated)
            tree_view_manager_deps["renderer"].render.assert_called_with(
                IntroDestination(), preserve_top_view=False, preserve_fun_view=False
            )

    def test_a_node_opened_under_suppression_is_tracked_but_shows_no_view(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        # No pin runs on this path to lift the overlay's suppression: it is lifted here.
        node = MagicMock(spec=ButtonTreeViewNode, destination=StoriesDestination())
        overlay = cast("MagicMock", tree_view_manager._collapse_overlay)

        with (
            tree_view_manager.suppress_view_state_changes(),
            patch.object(tree_view_manager._scroll_pinner, "pin_while_populating") as mock_pin,
        ):
            tree_view_manager.on_node_expanded(MagicMock(), node)

        overlay.track_node.assert_called_once_with(node)
        overlay.end_suppression.assert_called_once_with()
        mock_pin.assert_not_called()
        tree_view_manager_deps["renderer"].render.assert_not_called()

    def test_opening_search_selects_and_shows_the_all_search(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        tree_view_manager_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        children = []
        for name, destination in (
            ("Tags", TagSearchDestination()),
            ("All", AllSearchDestination()),
        ):
            child = MagicMock(spec=ButtonTreeViewNode)
            child.destination = destination
            child.get_name.return_value = name
            children.append(child)
        tags, all_search = children
        node = MagicMock(spec=ButtonTreeViewNode)
        node.populate_callback = None
        node.destination = SearchDestination()
        node.get_name.return_value = "Search"
        node.nodes = [tags, all_search]  # found by its destination, not its place
        node.parent_node = MagicMock()
        node.parent_node.nodes = [node]

        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating"):
            tree_view_manager.on_node_expanded(MagicMock(), node)

        screen_mocks["tree_view"].select_node.assert_called_once_with(all_search)
        tree_view_manager_deps["renderer"].render.assert_called_once_with(
            AllSearchDestination(), preserve_top_view=False, preserve_fun_view=False
        )
        assert log_markers.NODE_OPENED_ON_CHILD.format(name="Search", child="All") in loguru_sink

    def test_setup_and_select_search_keeps_search_selected(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        tree_view_manager_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        """Go Back (and the saved-node restore) land on Search itself, not its Titles.

        The open-on-child rule is for the user's own press on Search: a re-open on
        the caller's behalf would select Titles and then Search, leaving Titles as
        the previous node and rendering two views.
        """
        titles = MagicMock(spec=ButtonTreeViewNode)
        titles.destination = TitleSearchDestination()
        titles.get_name.return_value = "Titles"
        node = MagicMock(spec=ButtonTreeViewNode)
        node.populate_callback = None
        node.destination = SearchDestination()
        node.get_name.return_value = "Search"
        node.is_open = False
        node.nodes = [titles]
        node.parent_node = MagicMock()
        node.parent_node.nodes = [node]
        tree_view = screen_mocks["tree_view"]
        # The real tree fires on_node_expand from open_node.
        tree_view.open_node.side_effect = lambda n: tree_view_manager.on_node_expanded(
            MagicMock(), n
        )

        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating"):
            tree_view_manager.setup_and_select_node(node)

        tree_view.select_node.assert_called_once_with(node)
        rendered = [
            call.args[0] for call in tree_view_manager_deps["renderer"].render.call_args_list
        ]
        assert SearchDestination() in rendered
        assert TitleSearchDestination() not in rendered
        assert not any("opened on its child" in line for line in loguru_sink)

    def test_on_node_expanded_repopulates_flagged_node(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        # A repopulate-on-expand node (the random-title nodes) rebuilds its
        # children on every expansion, even when already populated.
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        old_children = [MagicMock(spec=TitleTreeViewNode) for _ in range(2)]
        for child in old_children:
            child.destination = TitleDestination(fanta_info=fake_fanta_info())
        mock_tree.selected_node = None

        node = MagicMock(spec=ButtonTreeViewNode)
        node.populate_callback = MagicMock()
        node.populated = True
        node.repopulate_on_expand = True
        node.destination = IntroDestination()
        node.nodes = old_children
        node.parent_node = MagicMock()
        node.parent_node.nodes = [node]  # No siblings to close

        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating") as mock_pin:
            tree_view_manager.on_node_expanded(MagicMock(), node)

        populate = mock_pin.call_args.kwargs["populate"]
        assert populate is not node.populate_callback
        populate()

        for child in old_children:
            mock_tree.remove_node.assert_any_call(child)
        node.populate_callback.assert_called_once()
        assert any(m.startswith("Repopulated '") for m in loguru_sink)

    def test_clear_and_repopulate_deselects_a_row_about_to_go(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        # The selection is moved off the soon-to-be-removed widget before removal.
        # The back history holds paths and no widgets, so it has nothing to move.
        mock_tree = screen_mocks["tree_view"].ids.reader_tree_view
        selected_child = MagicMock(spec=TitleTreeViewNode)
        other_child = MagicMock(spec=TitleTreeViewNode)
        mock_tree.selected_node = selected_child

        node = MagicMock(spec=ButtonTreeViewNode)
        node.populate_callback = MagicMock()
        node.nodes = [selected_child, other_child]

        tree_view_manager._clear_and_repopulate(node)

        mock_tree.deselect_node.assert_called_once()
        assert mock_tree.remove_node.call_count == len(node.nodes)
        node.populate_callback.assert_called_once()

    def test_close_siblings(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        sibling = MagicMock(spec=ButtonTreeViewNode)
        sibling.is_open = True

        parent = MagicMock()
        parent.nodes = [node, sibling]
        node.parent_node = parent

        tree_view_manager._close_siblings(node)

        screen_mocks["tree_view"].ids.reader_tree_view.toggle_node.assert_called_with(sibling)

    def test_on_title_row_button_pressed(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        fanta = fake_fanta_info()
        button = MagicMock()
        button.parent = MagicMock(name="its row")  # the widget tree's: a row, not the node
        button.node.destination = TitleDestination(fanta_info=fanta)
        button.node.parent_node.destination = None

        tree_view_manager.on_title_row_button_pressed(button)

        tree_view_manager_deps["nav_coordinator"].select_title.assert_called_once()
        kwargs = tree_view_manager_deps["nav_coordinator"].select_title.call_args.kwargs
        assert kwargs["preserve_top_view"] is False

    def test_on_title_row_button_pressed_with_tag(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        fanta = fake_fanta_info()
        button = MagicMock()
        button.node.destination = TitleDestination(fanta_info=fanta)
        button.node.parent_node.destination = TagGroupDestination(tag_group=TagGroups.AFRICA)

        tree_view_manager.on_title_row_button_pressed(button)

        tree_view_manager_deps["nav_coordinator"].select_title.assert_called_once()

    def test_on_title_row_button_pressed_under_random_titles_keeps_top_view(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        # A pick under a 'Choose for me' node keeps the themed top view
        # (character/decade backdrop) instead of re-rolling a generic image.
        fanta = fake_fanta_info()
        button = MagicMock()
        button.node.destination = TitleDestination(fanta_info=fanta)
        button.node.parent_node.destination = RandomTitlesDestination(tag=Tags.SCROOGE_NOT_IN_US)

        tree_view_manager.on_title_row_button_pressed(button)

        kwargs = tree_view_manager_deps["nav_coordinator"].select_title.call_args.kwargs
        assert kwargs["preserve_top_view"] is True

    def test_render_title_node_without_scroll(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        fanta = fake_fanta_info()
        node = MagicMock(spec=TitleTreeViewNode)
        node.destination = TitleDestination(fanta_info=fanta)

        with patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock:
            tree_view_manager.render_title_node(node)

        target = tree_view_manager_deps["nav_coordinator"].select_title.call_args.args[0]
        assert target.fanta_info is fanta
        mock_clock.assert_not_called()

    def test_render_title_node_under_random_titles_keeps_top_view(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        # Arrow-key navigation renders titles through render_title_node: picks
        # under a 'Choose for me' node keep the themed top view there too.
        node = MagicMock(spec=TitleTreeViewNode)
        node.destination = TitleDestination(fanta_info=fake_fanta_info())
        node.parent_node.destination = RandomTitlesDestination(tag=Tags.SCROOGE_NOT_IN_US)

        tree_view_manager.render_title_node(node)

        kwargs = tree_view_manager_deps["nav_coordinator"].select_title.call_args.kwargs
        assert kwargs["preserve_top_view"] is True

    def test_render_title_node_under_a_tag_offers_the_tags_pages(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        # Arrow keys and the saved-node restore at boot render titles here: one under a
        # tag carries the tag, as a click on its row does, so its goto page is offered.
        node = MagicMock(spec=TitleTreeViewNode)
        node.destination = TitleDestination(fanta_info=fake_fanta_info())
        node.parent_node.destination = TagDestination(tag=Tags.AWFULTONIANS)

        tree_view_manager.render_title_node(node)

        target = tree_view_manager_deps["nav_coordinator"].select_title.call_args.args[0]
        assert target.tag is Tags.AWFULTONIANS

    def test_render_title_node_outside_a_tag_carries_none(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        node = MagicMock(spec=TitleTreeViewNode)
        node.destination = TitleDestination(fanta_info=fake_fanta_info())
        node.parent_node = None

        tree_view_manager.render_title_node(node)

        target = tree_view_manager_deps["nav_coordinator"].select_title.call_args.args[0]
        assert target.tag is None

    def test_render_title_node_with_scroll(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        node = MagicMock(spec=TitleTreeViewNode)
        node.destination = TitleDestination(fanta_info=fake_fanta_info())

        with patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock:
            tree_view_manager.render_title_node(node, scroll_to=True)

        tree_view_manager_deps["nav_coordinator"].select_title.assert_called_once()
        mock_clock.assert_called_once()

    def test_activate_node_title_selects_renders_and_scrolls(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        node = MagicMock(spec=TitleTreeViewNode)
        node.destination = TitleDestination(fanta_info=fake_fanta_info())

        with patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock:
            tree_view_manager.activate_node(node)

        screen_mocks["tree_view"].select_node.assert_called_with(node)
        tree_view_manager_deps["nav_coordinator"].select_title.assert_called_once()
        mock_clock.assert_called_once()

    def test_on_article_node_pressed(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = ArticleDestination(
            view_state=ViewStates.ON_INTRO_NODE,
            article_title=Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION,
        )

        tree_view_manager.on_article_node_pressed(node)
        tree_view_manager_deps["nav_coordinator"].read_article.assert_called_with(
            Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION, ViewStates.ON_INTRO_NODE
        )

    def test_on_document_node_pressed(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = DocumentDestination(
            view_state=ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            doc_dir=Path("/docs/illustrated-history/04-becoming-himself"),
            title="Becoming Himself",
        )

        tree_view_manager.on_document_node_pressed(node)
        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_with(
            Path("/docs/illustrated-history/04-becoming-himself"),
            "Becoming Himself",
            ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            resume=True,
            chapters=(),
        )

    def test_a_chapter_node_opens_with_the_chapters_it_is_one_of(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        doc_dir = Path("/docs/illustrated-history/04-becoming-himself")
        chapters = (
            DocumentChapter(Path("/docs/illustrated-history/03-learning"), "Learning"),
            DocumentChapter(doc_dir, "Becoming Himself"),
        )
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = DocumentDestination(
            view_state=ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            doc_dir=doc_dir,
            title="Becoming Himself",
            chapters=chapters,
        )

        tree_view_manager.on_document_node_pressed(node)

        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_with(
            doc_dir,
            "Becoming Himself",
            ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            resume=True,
            chapters=chapters,
        )

    def test_the_intro_node_opens_the_introduction_and_comes_back_to_itself(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
    ) -> None:
        paths = MagicMock()
        tree_view_manager._sys_file_paths = paths

        tree_view_manager.on_intro_doc_pressed(MagicMock())

        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_once_with(
            paths.get_intro_doc_dir.return_value,
            "The Compleat Barks Disney Reader",
            ViewStates.ON_INTRO_COMPLEAT_BARKS_READER_NODE,
        )

    def test_the_how_to_node_opens_the_how_to_a_page_at_a_time(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
    ) -> None:
        """As the dots menu opens it, but closing comes back to the node."""
        paths = MagicMock()
        tree_view_manager._sys_file_paths = paths

        tree_view_manager.on_how_to_doc_pressed(MagicMock())

        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_once_with(
            paths.get_how_to_doc_dir.return_value,
            "How to Use the Barks Reader",
            ViewStates.ON_INTRO_HOW_TO_NODE,
            single_page=True,
        )

    def test_on_node_expanded_with_one_title_child_selects_that_title(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        # A tag holding a single title skips the tag's own view and goes straight
        # to the title, keeping the top view (no fun-image flicker in between).
        fanta = fake_fanta_info()
        only_title = MagicMock(spec=TitleTreeViewNode)
        only_title.destination = TitleDestination(fanta_info=fanta)

        node = MagicMock(spec=ButtonTreeViewNode)
        node.get_name.return_value = "Africa"
        node.populate_callback = None
        node.repopulate_on_expand = False
        node.destination = TagGroupDestination(tag_group=TagGroups.AFRICA)
        node.nodes = [only_title]
        node.parent_node = None

        with patch.object(tree_view_manager._scroll_pinner, "pin_while_populating"):
            tree_view_manager.on_node_expanded(MagicMock(), node)

        screen_mocks["tree_view"].select_node.assert_called_once_with(only_title)
        select_title = tree_view_manager_deps["nav_coordinator"].select_title
        target = select_title.call_args.args[0]
        assert target.fanta_info is fanta
        assert target.tag is TagGroups.AFRICA
        assert select_title.call_args.kwargs["preserve_top_view"] is True
        tree_view_manager_deps["renderer"].render.assert_not_called()
        assert "Single-child node 'Africa': auto-selecting only title." in loguru_sink

    def test_close_siblings_of_a_root_node_toggles_nothing(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.parent_node = None

        tree_view_manager._close_siblings(node)

        screen_mocks["tree_view"].ids.reader_tree_view.toggle_node.assert_not_called()

    @pytest.mark.usefixtures("tree_view_manager")
    def test_collapse_overlay_press_on_open_node_closes_selects_and_scrolls(
        self, screen_mocks: dict[str, MagicMock]
    ) -> None:
        tree_view = screen_mocks["tree_view"]
        on_pressed = tree_view.setup_collapse_overlay.call_args.args[0]
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = True

        with patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock:
            on_pressed(node)
            run_last_scheduled(mock_clock)

        tree_view.ids.reader_tree_view.toggle_node.assert_called_once_with(node)
        tree_view.select_node.assert_called_once_with(node)
        tree_view.scroll_to_node.assert_called_once_with(node)

    def test_collapse_overlay_press_pins_the_collapse_then_lets_it_go(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        """The node is scrolled off the top: the scroll brings it back, no pin holds it."""
        tree_view = screen_mocks["tree_view"]
        on_pressed = tree_view.setup_collapse_overlay.call_args.args[0]
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = True
        node.destination = IntroDestination()
        events: list[str] = []
        tree_view.ids.reader_tree_view.toggle_node.side_effect = lambda n: (
            tree_view_manager.on_node_collapsed(MagicMock(), n)
        )

        with (
            patch.object(
                tree_view_manager._scroll_pinner,
                "pin_while_collapsing",
                side_effect=lambda _n: events.append("pinned"),
            ),
            patch.object(
                tree_view_manager._scroll_pinner,
                "cancel_pending_pins",
                side_effect=lambda: events.append("let go"),
            ),
            patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once"),
        ):
            on_pressed(node)

        assert events == ["pinned", "let go"]

    @pytest.mark.usefixtures("tree_view_manager")
    def test_collapse_overlay_press_on_closed_node_only_selects_and_scrolls(
        self, screen_mocks: dict[str, MagicMock]
    ) -> None:
        tree_view = screen_mocks["tree_view"]
        on_pressed = tree_view.setup_collapse_overlay.call_args.args[0]
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = False

        with patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock:
            on_pressed(node)
            run_last_scheduled(mock_clock)

        tree_view.ids.reader_tree_view.toggle_node.assert_not_called()
        tree_view.select_node.assert_called_once_with(node)
        tree_view.scroll_to_node.assert_called_once_with(node)

    def test_search_node_is_the_one_created(self, tree_view_manager: TreeViewManager) -> None:
        assert tree_view_manager.search_node is None
        node = MagicMock()

        tree_view_manager.on_search_node_created(node)

        assert tree_view_manager.search_node is node


class TestNodesThatDoNothingMore:
    """A node with nothing to do on selection is selected, and that is all."""

    def test_activating_an_intro_text_node_only_selects_it(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        node = MagicMock(spec=IntroTextTreeViewNode)
        tree_view_manager.activate_node(node)
        screen_mocks["tree_view"].select_node.assert_called_once_with(node)
        tree_view_manager_deps["nav_coordinator"].select_title.assert_not_called()
        tree_view_manager_deps["renderer"].render.assert_not_called()

    def test_setting_up_an_intro_text_node_opens_and_selects_it_only(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        node = MagicMock(spec=IntroTextTreeViewNode)
        tree_view_manager.setup_and_select_node(node)
        screen_mocks["tree_view"].open_node.assert_called_once_with(node)
        screen_mocks["tree_view"].select_node.assert_called_once_with(node)
        tree_view_manager_deps["nav_coordinator"].select_title.assert_not_called()
        tree_view_manager_deps["renderer"].render.assert_not_called()

    def test_an_open_button_node_with_no_destination_renders_nothing(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, MagicMock]
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = True
        node.destination = None

        tree_view_manager.setup_and_select_node(node)

        tree_view_manager_deps["renderer"].render.assert_not_called()

    def test_going_to_a_node_without_scrolling_selects_it_next_frame(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        node = MagicMock()
        with (
            patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock,
            patch.object(tree_view_manager, "scroll_to_node") as scroll,
        ):
            tree_view_manager.goto_node(node)
            run_last_scheduled(mock_clock)

        screen_mocks["tree_view"].select_node.assert_called_once_with(node)
        scroll.assert_not_called()


class _TreeScreen:
    """The tree-view screen's node methods over a real tree, as TreeViewScreen has them."""

    def __init__(self, tree: ReaderTreeView) -> None:
        self.ids = MagicMock()
        self.ids.reader_tree_view = tree
        self._tree = tree

    def setup_collapse_overlay(self, _on_pressed: object) -> None:
        pass

    def select_node(self, node: BaseTreeViewNode) -> None:
        self._tree.select_node(node)

    def open_node(self, node: BaseTreeViewNode) -> None:
        if not node.is_open:
            self._tree.toggle_node(node)

    def open_all_parent_nodes(self, node: BaseTreeViewNode) -> None:
        parents = []
        parent = node.parent_node
        while isinstance(parent, BaseTreeViewNode):
            parents.append(parent)
            parent = parent.parent_node
        for parent in reversed(parents):
            self.open_node(parent)

    def deselect_and_close_open_nodes(self) -> int:
        count = 0
        for node in list(self._tree.iterate_all_nodes()):
            if node is not self._tree.root and node.is_open:
                self._tree.toggle_node(node)
                count += 1
        return count

    def scroll_to_node(self, node: BaseTreeViewNode) -> None:
        pass


class TestPressesOnARealTree:
    """Real nodes in a real tree, laid out: a mock node's press toggles nothing.

    Go Back to an open group node passed every mock-node test while the simulated
    press in it shut the node again (2026-11-13).
    """

    @pytest.fixture
    def tree(self) -> ReaderTreeView:
        return ReaderTreeView(hide_root=True)

    @pytest.fixture
    def manager(
        self, tree: ReaderTreeView, tree_view_manager_deps: dict[str, Any]
    ) -> Generator[TreeViewManager]:
        screens = MagicMock()
        screens.tree_view = _TreeScreen(tree)
        manager = TreeViewManager(
            renderer=tree_view_manager_deps["renderer"],
            screens=screens,
            nav_coordinator=tree_view_manager_deps["nav_coordinator"],
        )
        with (
            patch.object(manager._scroll_pinner, "pin_while_populating"),
            patch.object(manager._scroll_pinner, "pin_while_collapsing"),
            patch.object(manager._scroll_pinner, "cancel_pending_reveals"),
        ):
            yield manager

    @staticmethod
    def _add(
        tree: ReaderTreeView,
        text: str,
        destination: Destination,
        parent: ButtonTreeViewNode | None = None,
    ) -> ButtonTreeViewNode:
        node = ButtonTreeViewNode(text=text, destination=destination)
        tree.add_node(node, parent)
        return node

    @staticmethod
    def _lay_out(tree: ReaderTreeView) -> None:
        """Put the visible rows under the tree, as a frame does: a press then finds it."""
        tree._do_layout()

    @pytest.fixture
    def speech(self, tree: ReaderTreeView) -> ButtonTreeViewNode:
        return self._add(tree, "Speech Bubble Index", SpeechIndexDestination())

    @pytest.fixture
    def words(self, tree: ReaderTreeView, speech: ButtonTreeViewNode) -> ButtonTreeViewNode:
        return self._add(tree, "Words", SpeechWordsDestination(), parent=speech)

    def test_go_back_to_a_group_node_leaves_it_open_and_shows_it_once(
        self, tree: ReaderTreeView, manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        stories = self._add(tree, "The Stories", StoriesDestination())
        self._add(tree, "Chronological", ChronologicalDestination(), parent=stories)
        self._lay_out(tree)

        manager.setup_and_select_node(stories, keep_images=True)

        assert stories.is_open
        assert tree.selected_node is stories
        tree_view_manager_deps["renderer"].render.assert_called_once_with(
            StoriesDestination(), preserve_top_view=True, preserve_fun_view=True
        )

    def test_pressing_the_speech_index_opens_it_on_words(
        self,
        tree: ReaderTreeView,
        manager: TreeViewManager,
        speech: ButtonTreeViewNode,
        words: ButtonTreeViewNode,
        tree_view_manager_deps: dict[str, Any],
    ) -> None:
        self._lay_out(tree)

        manager.activate_node(speech)

        assert speech.is_open
        assert tree.selected_node is words
        tree_view_manager_deps["renderer"].render.assert_called_once_with(
            SpeechWordsDestination(), preserve_top_view=False, preserve_fun_view=False
        )

    def test_collapsing_the_speech_index_keeps_it_selected_under_the_same_images(
        self,
        tree: ReaderTreeView,
        manager: TreeViewManager,
        speech: ButtonTreeViewNode,
        words: ButtonTreeViewNode,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        """Its press once selected Words, the row the collapse was about to hide."""
        self._lay_out(tree)
        manager.activate_node(speech)
        self._lay_out(tree)
        renderer = tree_view_manager_deps["renderer"]
        renderer.render.reset_mock()

        manager.activate_node(speech)

        assert not speech.is_open
        assert tree.selected_node is speech
        assert tree.selected_node is not words
        renderer.render.assert_called_once_with(
            SpeechIndexDestination(), preserve_top_view=True, preserve_fun_view=True
        )
        renderer.render_state.assert_not_called()
        assert log_markers.NODE_COLLAPSED.format(name="Speech Bubble Index") in loguru_sink

    def test_a_second_press_of_a_leaf_does_not_collapse_it(
        self,
        tree: ReaderTreeView,
        manager: TreeViewManager,
        speech: ButtonTreeViewNode,
        words: ButtonTreeViewNode,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        words.bind(on_press=manager.set_view_state_for_node)
        with manager.suppress_view_state_changes():
            tree.toggle_node(speech)
        self._lay_out(tree)
        renderer = tree_view_manager_deps["renderer"]

        manager.activate_node(words)
        assert words.is_open
        renderer.render.reset_mock()
        manager.activate_node(words)

        assert words.is_open
        assert log_markers.NODE_COLLAPSED.format(name="Words") not in loguru_sink
        # The press shows the view afresh; a collapse kept the images.
        renderer.render.assert_called_once_with(
            SpeechWordsDestination(), preserve_top_view=False, preserve_fun_view=False
        )


class TestWhatOnlyTheGuiTestsRan:
    """The plain hand-offs: a node made is kept or given to its screen; one pressed opens."""

    @pytest.mark.parametrize(
        ("created", "screen"),
        [
            ("on_main_index_node_created", "main_index"),
            ("on_speech_index_node_created", "speech_index"),
            ("on_names_index_node_created", "names_index"),
            ("on_locations_index_node_created", "locations_index"),
        ],
    )
    def test_an_index_s_node_is_given_to_its_own_screen(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        created: str,
        screen: str,
    ) -> None:
        for mock in screen_mocks.values():
            mock.treeview_index_node = None
        node = MagicMock()

        getattr(tree_view_manager, created)(node)

        holders = [name for name, mock in screen_mocks.items() if mock.treeview_index_node is node]
        assert holders == [screen]

    def test_the_wiki_node_opens_the_wiki(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_wiki_index_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_wiki.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Wiki index node pressed." in loguru_sink

    def test_the_by_the_numbers_node_opens_the_corpus_statistics(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_corpus_stats_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_corpus_stats.assert_called_once_with()
        nav.open_wiki.assert_not_called()
        assert '"By the Numbers" node pressed.' in loguru_sink

    def test_the_atlas_node_opens_the_atlas(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_atlas_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_atlas.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Atlas node pressed." in loguru_sink

    def test_the_ledger_node_opens_the_ledger(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_ledger_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_ledger.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Ledger node pressed." in loguru_sink

    def test_the_quotes_node_opens_the_quotes(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_quotes_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_quotes.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Quotable Barks node pressed." in loguru_sink

    def test_the_sound_effects_node_opens_the_sound_effects(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_sound_effects_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_sound_effects.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Sound effects node pressed." in loguru_sink

    def test_the_characters_node_opens_the_characters(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_characters_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_characters.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Characters node pressed." in loguru_sink

    def test_the_signs_node_opens_the_signs(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_signs_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_signs.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Signs and headlines node pressed." in loguru_sink

    def test_the_essay_s_node_opens_its_pages(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        paths = MagicMock()
        tree_view_manager._sys_file_paths = paths

        tree_view_manager.on_why_uncensored_doc_pressed(MagicMock())

        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_once_with(
            paths.get_why_uncensored_doc_dir.return_value,
            barks_reader.ui.tree_view_manager.APPENDIX_WHY_UNCENSORED_NODE_TEXT,
            ViewStates.ON_APPENDIX_WHY_UNCENSORED_NODE,
        )

    def test_the_splashes_node_opens_the_splashes(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_splashes_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_splashes.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Splash pages node pressed." in loguru_sink

    def test_the_silhouettes_node_opens_the_silhouettes(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_silhouettes_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_silhouettes.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Silhouettes node pressed." in loguru_sink

    def test_the_irregular_panels_node_opens_the_irregular_panels(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        loguru_sink: list[str],
    ) -> None:
        tree_view_manager.on_irregular_panels_node_pressed(MagicMock())

        nav = tree_view_manager_deps["nav_coordinator"]
        nav.open_irregular_panels.assert_called_once_with()
        nav.open_corpus_stats.assert_not_called()
        assert "Irregular panels node pressed." in loguru_sink

    def test_the_censorship_fixes_node_opens_its_appendix(
        self, tree_view_manager: TreeViewManager, tree_view_manager_deps: dict[str, Any]
    ) -> None:
        paths = MagicMock()
        tree_view_manager._sys_file_paths = paths

        tree_view_manager.on_censorship_fixes_doc_pressed(MagicMock())

        tree_view_manager_deps["nav_coordinator"].open_document.assert_called_once_with(
            paths.get_censorship_fixes_doc_dir.return_value,
            barks_reader.ui.tree_view_manager.APPENDIX_CENSORSHIP_FIXES_NODE_TEXT,
            ViewStates.ON_APPENDIX_CENSORSHIP_FIXES_NODE,
        )

    def test_opening_a_node_and_its_parents_shows_none_of_their_views(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        node = MagicMock()
        allowed_while_opening: list[bool] = []
        screen_mocks["tree_view"].open_node_and_all_parent_nodes.side_effect = lambda _node: (
            allowed_while_opening.append(tree_view_manager._allow_view_state_change)
        )
        with patch.object(tree_view_manager._scroll_pinner, "cancel_pending_reveals") as cancel:
            tree_view_manager.open_node_and_parent_nodes(node)

        screen_mocks["tree_view"].open_node_and_all_parent_nodes.assert_called_once_with(node)
        assert allowed_while_opening == [False]
        assert tree_view_manager._allow_view_state_change is True  # and allowed again after
        cancel.assert_called_once_with()

    def test_going_to_a_node_with_scrolling_scrolls_to_it_once_selected(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        node = MagicMock()
        with (
            patch.object(barks_reader.ui.tree_view_manager.Clock, "schedule_once") as mock_clock,
            patch.object(tree_view_manager, "scroll_to_node") as scroll,
        ):
            tree_view_manager.goto_node(node, scroll_to=True)
            scroll.assert_not_called()  # not before the frame
            run_last_scheduled(mock_clock)

        screen_mocks["tree_view"].select_node.assert_called_once_with(node)
        scroll.assert_called_once_with(node)

    def test_a_node_the_model_names_no_child_for_opens_on_none(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = MagicMock()
        node.nodes = [MagicMock(spec=ButtonTreeViewNode)]
        with patch.object(
            tree_view_manager._nav_model, "child_to_open_on", return_value=None
        ) as child_to_open_on:
            assert tree_view_manager._child_to_open_on(node) is None
        child_to_open_on.assert_called_once_with(node.destination, None)

    @staticmethod
    def _search_node() -> MagicMock:
        """Return a Search node with its four searches under it, All first."""
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = SearchDestination()
        node.nodes = []
        for destination in (
            AllSearchDestination(),
            TitleSearchDestination(),
            TagSearchDestination(),
            WordSearchDestination(),
        ):
            child = MagicMock(spec=ButtonTreeViewNode)
            child.destination = destination
            node.nodes.append(child)
        return node

    @staticmethod
    def _shown(tree_view_manager: TreeViewManager, destination: Destination) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = destination
        tree_view_manager.set_view_state_for_node(node)

    def test_search_opens_on_all_before_any_search_is_used(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        search = self._search_node()
        assert tree_view_manager._child_to_open_on(search) is search.nodes[0]

    def test_search_opens_on_the_search_last_shown(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        search = self._search_node()
        self._shown(tree_view_manager, WordSearchDestination())
        assert tree_view_manager._child_to_open_on(search) is search.nodes[3]
        self._shown(tree_view_manager, TagSearchDestination())
        assert tree_view_manager._child_to_open_on(search) is search.nodes[2]
        self._shown(tree_view_manager, AllSearchDestination())
        assert tree_view_manager._child_to_open_on(search) is search.nodes[0]

    def test_a_view_that_is_no_search_leaves_the_last_search_as_it_was(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        search = self._search_node()
        self._shown(tree_view_manager, WordSearchDestination())
        self._shown(tree_view_manager, SearchDestination())
        self._shown(tree_view_manager, StoriesDestination())
        assert tree_view_manager._child_to_open_on(search) is search.nodes[3]

    def test_open_search_closes_the_tree_quietly_then_opens_search(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
    ) -> None:
        """No first view on the way: the search the node opens on is what shows next."""
        search = self._search_node()
        tree_view_manager.on_search_node_created(search)
        tree_screen = screen_mocks["tree_view"]
        allowed_while_closing: list[bool] = []
        tree_screen.deselect_and_close_open_nodes.side_effect = lambda: (
            allowed_while_closing.append(tree_view_manager._allow_view_state_change) or 3
        )

        tree_view_manager.open_search()

        assert allowed_while_closing == [False]
        tree_screen.ids.collapse_parent_overlay.clear_tracking.assert_called_once_with()
        tree_screen.open_node.assert_called_once_with(search)
        assert tree_view_manager._allow_view_state_change is True
        tree_view_manager_deps["renderer"].render_state.assert_not_called()

    def test_open_search_is_a_jump_told_before_the_search_opens_on_its_child(
        self, tree_view_manager: TreeViewManager, screen_mocks: dict[str, MagicMock]
    ) -> None:
        """The node is opened and never selected, and its child is selected as a step."""
        search = self._search_node()
        tree_view_manager.on_search_node_created(search)
        tree_screen = screen_mocks["tree_view"]
        calls = MagicMock()
        calls.attach_mock(tree_screen.deselect_and_close_open_nodes, "close")
        calls.attach_mock(tree_screen.ids.reader_tree_view.jumped_to, "jumped_to")
        calls.attach_mock(tree_screen.open_node, "open")

        tree_view_manager.open_search()

        assert [c[0] for c in calls.mock_calls] == ["close", "jumped_to", "open"]
        tree_screen.ids.reader_tree_view.jumped_to.assert_called_once_with(search)

    def test_open_search_before_the_tree_has_its_search_node_raises(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        with pytest.raises(RuntimeError, match="no Search node"):
            tree_view_manager.open_search()

    @pytest.mark.parametrize(
        ("mode", "index"),
        [(SearchScreenMode.TITLE, 1), (SearchScreenMode.TAG, 2), (SearchScreenMode.WORD, 3)],
    )
    def test_open_search_mode_selects_its_node_as_a_jump_and_shows_it(
        self,
        tree_view_manager: TreeViewManager,
        tree_view_manager_deps: dict[str, Any],
        screen_mocks: dict[str, MagicMock],
        mode: SearchScreenMode,
        index: int,
    ) -> None:
        """Selected outside `stepping`, so Go Back returns to All."""
        search = self._search_node()
        tree_view_manager.on_search_node_created(search)
        tree_screen = screen_mocks["tree_view"]

        tree_view_manager.open_search_mode(mode)

        child = search.nodes[index]
        tree_screen.select_node.assert_called_once_with(child)
        tree_screen.stepping.assert_not_called()
        tree_view_manager_deps["renderer"].render.assert_called_once()
        assert tree_view_manager_deps["renderer"].render.call_args.args[0] is child.destination
        assert tree_view_manager._child_to_open_on(search) is child  # the last search used

    def test_open_search_mode_before_the_tree_has_its_search_node_raises(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        with pytest.raises(RuntimeError, match="no TagSearchDestination under Search"):
            tree_view_manager.open_search_mode(SearchScreenMode.TAG)

    def test_a_node_with_no_destination_opens_on_no_child_and_selects_no_title(
        self, tree_view_manager: TreeViewManager
    ) -> None:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.destination = None
        node.nodes = [MagicMock(spec=ButtonTreeViewNode), MagicMock(spec=TitleTreeViewNode)]

        assert tree_view_manager._child_to_open_on(node) is None
        assert tree_view_manager._auto_select_target_node(node) is None


def _chapter_node(name: str) -> MagicMock:
    node = MagicMock(spec=ButtonTreeViewNode)
    node.get_name.return_value = name
    node.destination = DocumentDestination(
        view_state=ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
        doc_dir=Path("/docs/illustrated-history") / name,
        title=name,
    )
    return node


class TestSelectChapterNode:
    """The tree follows the document reader as it reads on from chapter to chapter."""

    def test_the_selection_steps_to_the_chapter_turned_to(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        first, second = _chapter_node("01-early"), _chapter_node("02-later")
        history_node = MagicMock(spec=ButtonTreeViewNode)
        history_node.nodes = [first, second]
        first.parent_node = second.parent_node = history_node
        tree_screen = screen_mocks["tree_view"]
        tree_screen.get_selected_node.return_value = first
        mock_tree = tree_screen.ids.reader_tree_view
        in_step: list[bool] = []
        stepping = mock_tree.stepping.return_value
        tree_screen.select_node.side_effect = lambda _node: in_step.append(
            stepping.__enter__.called and not stepping.__exit__.called
        )

        with patch.object(tree_view_manager, "scroll_to_node") as mock_scroll:
            tree_view_manager.select_chapter_node(second.destination.doc_dir)

        tree_screen.select_node.assert_called_once_with(second)
        # A step, not a jump: Go Back does not walk back through the chapters read.
        assert in_step == [True]
        mock_scroll.assert_called_once_with(second)
        assert 'Tree follows the document reader to chapter "02-later".' in loguru_sink

    @pytest.mark.parametrize("selected", ["none", "orphan", "stranger"])
    def test_a_chapter_with_no_node_beside_the_selected_one_leaves_the_tree_alone(
        self,
        tree_view_manager: TreeViewManager,
        screen_mocks: dict[str, MagicMock],
        loguru_sink: list[str],
        selected: str,
    ) -> None:
        tree_screen = screen_mocks["tree_view"]
        node = _chapter_node("01-early")
        if selected == "none":
            tree_screen.get_selected_node.return_value = None
        elif selected == "orphan":
            node.parent_node = None
            tree_screen.get_selected_node.return_value = node
        else:
            parent = MagicMock(spec=ButtonTreeViewNode)
            parent.nodes = [node, MagicMock(spec=ButtonTreeViewNode, destination=None)]
            node.parent_node = parent
            tree_screen.get_selected_node.return_value = node
        gone = Path("/docs/illustrated-history/09-gone")

        tree_view_manager.select_chapter_node(gone)

        tree_screen.select_node.assert_not_called()
        assert f'No tree node for the chapter in "{gone}": tree left alone.' in loguru_sink

"""The tree and the main screen's action bar, driven from the keyboard."""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_gui import nodes
from barks_gui.logs import last_field
from barks_gui.steps import ANY_NODE_SELECTED, CHANGE_PICS_TRIES
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot

DOWNS_INTO_THE_RANGE = 3
# From go_back, three Lefts pass the fullscreen and icon buttons and wrap to
# quit; three Rights wrap back. If either wrap failed, Return would land on
# collapse (harmless) or quit (which only asks, since the profile pins
# confirm_quit) - and the go-back line would never be logged.
WRAP_STEPS = 3
ANY_TOP_IMAGE = pattern(markers.TOP_VIEW_IMAGE_PICKED)
ANY_FUN_IMAGE = pattern(markers.FUN_VIEW_IMAGE_PICKED)
# Long enough for a collapse's render, which picks images at once if at all, to be logged.
NO_NEW_IMAGE_SECS = 1.0
# The whole tree closing, from a story under The Stories: its top node shuts.
THE_STORIES_SHUT = "|".join(
    pattern(marker, name="The Stories")
    for marker in (markers.NODE_COLLAPSED, markers.NODE_COLLAPSED_NO_STATE_CHANGE)
)


def test_collapse_and_expand_a_top_level_node(boot: AppBoot) -> None:
    """Left shuts an open node; Return opens it again."""
    d = boot(nodes.THE_STORIES)
    d.key_then_wait(pattern(markers.NODE_COLLAPSED, name="The Stories"), "Left")
    d.key_then_wait(pattern(markers.NODE_EXPANDED, name="The Stories"), "Return")


def test_a_collapse_keeps_the_images_and_an_expand_picks_new_ones(boot: AppBoot) -> None:
    """Shutting a node is going back: its view shows under the images already on show."""
    d = boot(nodes.THEMES)
    top_picks, fun_picks = d.match_count(ANY_TOP_IMAGE), d.match_count(ANY_FUN_IMAGE)

    d.key_then_wait(pattern(markers.NODE_IMAGES_KEPT, name="Themes"), "Left")
    d.expect_no_new(ANY_TOP_IMAGE, NO_NEW_IMAGE_SECS)
    assert d.match_count(ANY_TOP_IMAGE) == top_picks, "the collapse picked a new top image"
    assert d.match_count(ANY_FUN_IMAGE) == fun_picks, "the collapse picked a new fun image"

    with d.expect(ANY_FUN_IMAGE):
        d.key_then_wait(ANY_TOP_IMAGE, "Return")


def test_left_on_a_title_selects_its_parent(boot: AppBoot) -> None:
    """Down walks into a range's titles; Left on a title climbs back to the range."""
    d = boot(nodes.CHRONO_RANGE)
    for _ in range(DOWNS_INTO_THE_RANGE):
        d.key_then_wait(ANY_NODE_SELECTED, "Down")
    assert d.current_node() != nodes.CHRONO_RANGE[0]
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=nodes.CHRONO_RANGE[0]), "Left")


def test_series_covers_expands_into_year_ranges(boot: AppBoot) -> None:
    """The Covers series lists year ranges, not titles."""
    d = boot(nodes.SERIES)
    d.select_node("Covers")
    d.key_then_wait(pattern(markers.NODE_EXPANDED, name="Covers"), "Return")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=nodes.YEAR_RANGE_NODE), "Down")


def test_a_letter_of_one_off_characters_makes_its_rows_as_it_opens(boot: AppBoot) -> None:
    """The letter's characters are made on its opening, once, and one opens on its story."""
    story, character, letter = nodes.GOOD_DEEDS_UNDER_ALVIS_LESSLY[:3]
    made = pattern(markers.POPULATED_NODE, name=letter)
    d = boot(nodes.ONE_OFF_CHARACTERS)
    assert d.match_count(made) == 0
    d.select_node(letter)
    d.key_then_wait(made, "Return")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=character), "Down")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=story), "Return")

    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=character), "Left")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=letter), "Up")
    d.key_then_wait(pattern(markers.NODE_COLLAPSED, name=letter), "Left")
    d.key_then_wait(pattern(markers.NODE_EXPANDED, name=letter), "Return")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=character), "Down")
    assert d.match_count(made) == 1


def test_a_story_left_under_a_one_off_character_is_restored(boot: AppBoot) -> None:
    """The rows down to it are made as the app starts on it, and no other letter's."""
    d = boot(nodes.GOOD_DEEDS_UNDER_ALVIS_LESSLY)
    story, character, letter = nodes.GOOD_DEEDS_UNDER_ALVIS_LESSLY[:3]
    assert d.current_node() == story
    for name in (letter, character):
        assert d.match_count(pattern(markers.POPULATED_NODE, name=name)) == 1
    assert d.match_count(pattern(markers.POPULATED_NODE, name="B")) == 0


def test_menu_mode_wraps_both_ways(boot: AppBoot) -> None:
    """The action-bar menu opens on Go Back and wraps at both ends."""
    d = boot(nodes.GHOST_OF_THE_GROTTO)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.move_focus(*["Left"] * WRAP_STEPS, *["Right"] * WRAP_STEPS)
    d.key_then_wait(markers.GO_BACK_SELECTED, "Return")


def test_go_back_does_not_return_to_a_row_the_arrows_walked_from(boot: AppBoot) -> None:
    """An arrow's move is a step, undone by the arrows: Go Back has nowhere to go."""
    d = boot(nodes.GHOST_OF_THE_GROTTO)
    d.key_then_wait(ANY_NODE_SELECTED, "Down")
    assert d.current_node() != nodes.GHOST_OF_THE_GROTTO[0]
    with d.expect(THE_STORIES_SHUT):
        d.go_back_then_wait(pattern(markers.GOING_BACK_TO_NOWHERE))
    assert d.match_count(pattern(markers.GOING_BACK_TO_NODE)) == 0


def test_go_back_undoes_a_collapse_and_then_the_one_before(boot: AppBoot) -> None:
    """Each Collapse is a jump: Go Back returns to the places left, newest first."""
    ghost = nodes.GHOST_OF_THE_GROTTO[0]
    d = boot(nodes.GHOST_OF_THE_GROTTO)
    with d.expect(THE_STORIES_SHUT):
        d.main_menu_button("collapse")
    # From the closed tree, Down lands on its first node: a step from nowhere.
    d.key_then_wait(ANY_NODE_SELECTED, "Down")
    first_node = d.current_node()
    assert first_node != ghost
    d.key_then_wait(pattern(markers.NODE_EXPANDED, name=first_node), "Return")
    with d.expect(pattern(markers.NODE_COLLAPSED_NO_STATE_CHANGE, name=first_node)):
        d.main_menu_button("collapse")

    # Both waits are NEW lines: each node's selection line is already in the log.
    with d.expect(pattern(markers.GOING_BACK_TO_NODE, name=first_node)):
        d.go_back_then_wait(pattern(markers.NEW_SELECTED_NODE, name=first_node))
    with d.expect(pattern(markers.GOING_BACK_TO_NODE, name=ghost)):
        d.go_back_then_wait(pattern(markers.NEW_SELECTED_NODE, name=ghost))
    assert d.current_node() == ghost
    # Go Back remembered nothing on the way: there is no third place.
    d.go_back_then_wait(pattern(markers.GOING_BACK_TO_NOWHERE))


def test_enter_on_another_node_lets_go_back_return_to_the_story_walked_from(
    boot: AppBoot,
) -> None:
    """The arrows walk off a story in steps; Enter on a node elsewhere remembers it."""
    ghost = nodes.GHOST_OF_THE_GROTTO[0]
    d = boot(nodes.GHOST_OF_THE_GROTTO)
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=nodes.CHRONO_RANGE[0]), "Left")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=nodes.YEAR_RANGE_NODE), "Down")
    next_range = d.current_node()
    assert next_range != nodes.CHRONO_RANGE[0]
    d.key_then_wait(pattern(markers.NODE_EXPANDED, name=next_range), "Return")

    with d.expect(pattern(markers.GOING_BACK_TO_NODE, name=ghost)):
        d.go_back_then_wait(pattern(markers.NEW_SELECTED_NODE, name=ghost))
    assert d.current_node() == ghost
    d.go_back_then_wait(pattern(markers.GOING_BACK_TO_NOWHERE))


def test_collapse_button_shuts_the_whole_tree(boot: AppBoot) -> None:
    """The Collapse button on the action bar closes every open node."""
    d = boot(nodes.GHOST_OF_THE_GROTTO)
    with d.expect(THE_STORIES_SHUT):
        d.main_menu_button("collapse")


def test_on_a_single_page_the_bar_has_no_search(boot: AppBoot) -> None:
    """The bar's Search is the spread's: a single page has no room for it on the bar."""
    d = boot(nodes.THE_STORIES, ini={"main_screen_layout": "Single page"})
    assert last_field(d, markers.SEARCH_BUTTON_ON_BAR, "shown") == "False"
    assert "search" not in d.main_menu_buttons()


# Up on the first node logs one line or the other, depending on the top image.
ARROW_FOCUSED = markers.ENTERED_TOP_GOTO_ARROW
UP_OUTCOME = f"{pattern(ARROW_FOCUSED)}|{pattern(markers.TOP_GOTO_ARROW_INACTIVE)}"


def test_up_on_the_first_node_reaches_the_top_goto_arrow(boot: AppBoot) -> None:
    """Up from the first tree node enters the top view's goto arrow, once it has a story.

    The arrow is live only while the top image comes from a story; Change Pics
    draws new images (seeded, so the draw is finite) until it does.
    """
    d = boot(nodes.INTRODUCTION)
    for _ in range(CHANGE_PICS_TRIES):
        before = d.match_count(ARROW_FOCUSED)
        d.key_then_wait(UP_OUTCOME, "Up")
        if d.match_count(ARROW_FOCUSED) > before:
            break
        d.main_menu_button("change_pics")
        d.settle()
    else:
        msg = f"the top image never came from a story after {CHANGE_PICS_TRIES} Change Pics"
        raise AssertionError(msg)
    with (
        d.expect(pattern(markers.GOTO_TITLE)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
    ):
        d.key("Return")

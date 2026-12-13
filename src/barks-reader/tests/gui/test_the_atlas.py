"""The atlas: The Stories' map of where they go, a full-window screen.

So far the screen shows its maps and no more (``docs/plans/atlas.md``): these open it
from its node, step through the maps with Left and Right (a stand-in until the reader
can move onto a region and into it) and leave by each way there is. Go Back onto its
node opens it again, but no jump leaves that node until a story can be opened from the
map, so that path is tested then.

What a map shows is read from the line the app logs for it; that it was drawn at all,
from the harness's look at each test's last frame. How it looks is for the eye.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import pytest
from barks_gui import nodes, taps
from barks_gui.logs import last_field, last_size
from barks_reader.core import log_markers as markers
from barks_reader.core.atlas import build_pins, pins_in, pins_in_no_region
from barks_reader.core.atlas_map import ATLAS_MAPS, WORLD_NAME
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

ATLAS_ENTERED = pattern(markers.SCREEN_ENTERED, name="atlas")
MAIN_FROM_ATLAS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_ATLAS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
MAP_SHOWN = pattern(markers.ATLAS_MAP_SHOWN)
THE_WORLD_SHOWN = pattern(markers.ATLAS_MAP_SHOWN, name=WORLD_NAME)

# A label with no clear place beside its pin is left off the map. Where the pins
# crowd a few are; more than this of a map's and the placing has gone wrong.
LABELS_LEFT_OFF_AT_MOST = 4

# How much shorter the resize makes the window, and the least that is worth testing.
RESIZE_SHORTER = 120
LEAST_RESIZE_SHORTER = 20


def _open_the_atlas_from_its_node(boot: AppBoot) -> Driver:
    """Boot on The Stories, walk down to the Atlas row and press it."""
    d = boot(nodes.THE_STORIES)
    d.select_node(nodes.ATLAS)
    with (
        d.expect(markers.ATLAS_NODE_PRESSED),
        d.expect(markers.ATLAS_ACTIVE),
        d.expect(THE_WORLD_SHOWN),
        d.expect(markers.ATLAS_OPENED),
        d.expect(ATLAS_ENTERED),
    ):
        d.key("Return")
    return d


def test_the_atlas_opens_and_closes_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_atlas_from_its_node(boot)
    # The arrows are the map's: unlike By the Numbers, none of them leaves the screen.
    # Up and Down do nothing yet; Right goes on to the first region's map.
    d.key("Up", "Down")
    d.key_then_wait(pattern(markers.ATLAS_MAP_SHOWN, name=ATLAS_MAPS[1].name), "Right")
    d.settle()
    assert d.match_count(MAP_SHOWN) == 2  # noqa: PLR2004 - the world's, then that one
    assert d.match_count(markers.ATLAS_CLOSING) == 0
    assert not d.in_menu_mode()

    # MAIN_FROM_ATLAS is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.ATLAS

    # Closed on a region, it opens on the world again.
    with d.expect(THE_WORLD_SHOWN), d.expect(markers.ATLAS_OPENED), d.expect(ATLAS_ENTERED):
        d.key("Return")  # the node is still selected
    with (
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    assert d.match_count(markers.ATLAS_OPENED) == d.match_count(markers.ATLAS_CLOSING)


def test_escape_in_the_bar_goes_back_to_the_atlas(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_atlas_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(markers.ATLAS_CLOSING) == 0

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.ATLAS_CLOSING), d.expect(MAIN_FROM_ATLAS), d.expect(MAIN_ENTERED):
        d.key("Return")


def test_left_and_right_step_through_the_world_and_every_region(boot: AppBoot) -> None:
    """Each map shows the places that are its to show, nearly all of them by name.

    The world names its regions, pins the few places in none of them and marks every
    other place with a dot; a region pins each place its box holds.
    """
    pins = build_pins()
    apart = len(pins_in_no_region(pins))
    d = _open_the_atlas_from_its_node(boot)
    world = {"name": WORLD_NAME, "pins": apart, "dots": len(pins) - apart}
    assert d.match_count(pattern(markers.ATLAS_MAP_SHOWN, **world)) == 1

    for atlas_map in ATLAS_MAPS[1:]:
        assert atlas_map.region is not None
        held = len(pins_in(atlas_map.region, pins))
        d.key_then_wait(
            pattern(markers.ATLAS_MAP_SHOWN, name=atlas_map.name, pins=held, dots=0), "Right"
        )
        named = int(last_field(d, markers.ATLAS_MAP_SHOWN, "labels", name=atlas_map.name))
        assert held - LABELS_LEFT_OFF_AT_MOST <= named <= held, (
            f"{atlas_map.name}: {named} of its {held} pins have their label on the map"
        )

    # Round the end to the world, and back round it to the last region.
    d.key_then_wait(pattern(markers.ATLAS_MAP_SHOWN, **world), "Right")
    d.key_then_wait(pattern(markers.ATLAS_MAP_SHOWN, name=ATLAS_MAPS[-1].name), "Left")
    assert d.match_count(markers.ATLAS_CLOSING) == 0
    assert not d.in_menu_mode()


@pytest.mark.skipif(sys.platform == "darwin", reason="the macOS probe cannot resize a window yet")
def test_a_window_resized_has_its_map_drawn_again_at_the_new_size(boot: AppBoot) -> None:
    """The map is a picture made for one size: a smaller window gets a smaller one.

    And the first size again, the first map again: the harness holds every test to
    leaving the window the size it booted at.
    """
    d = _open_the_atlas_from_its_node(boot)
    width, height = d.window_geometry()[:2]
    room = (height - last_size(d, markers.WINDOW_MINIMUM_SET)[1]) // 2
    if room < LEAST_RESIZE_SHORTER:
        pytest.skip(f"a window {height} high is at its minimum height on this screen")
    first = last_size(d, markers.ATLAS_MAP_SHOWN)

    # The app answers a resize by fitting the window's width to its height, and the
    # map waits for a pause in all of it: once the log is quiet, its last line is
    # the size the map kept.
    with d.expect(THE_WORLD_SHOWN):
        d.resize_window(width, height - min(RESIZE_SHORTER, room))
    d.settle()
    smaller = last_size(d, markers.ATLAS_MAP_SHOWN)
    assert smaller[0] < first[0], f"the map was {first} and in a shorter window is {smaller}"
    assert smaller[1] < first[1], f"the map was {first} and in a shorter window is {smaller}"

    with d.expect(THE_WORLD_SHOWN):
        d.resize_window(d.window_geometry()[0], height)
    d.settle()
    again = last_size(d, markers.ATLAS_MAP_SHOWN)
    assert again == first, f"the map was {first} and at the window's first size is {again}"

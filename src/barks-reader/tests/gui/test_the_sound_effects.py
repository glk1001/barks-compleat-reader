"""The wall of sound effects: the noises Barks lettered, a full-window screen.

The reader moves about it with the remote's six keys (``docs/plans/sound-effects-wall.md``):
the arrows from tile to tile, Return onto the tile's own story, and Escape to the bar. The
first tap on a tile puts the focus on it, and the next opens its story, as does a tap on the
panel it is from or the words that say what it is. A story opened from a tile is left by Go
Back, which opens the wall again on that tile.
"""

from __future__ import annotations

import contextlib
import re
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_gui import expected, harness, memory, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD
from barks_reader.core.sound_effects import A_TO_Z, MOST_USED, SOUND_EFFECTS_WALL

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.sound_effects import SoundEffectTile
    from barks_reader.core.wall import WallOrder
    from gui_driver import Driver

WALL = SOUND_EFFECTS_WALL.log_name
OPENED = pattern(markers.WALL_OPENED, wall=WALL)
CLOSING = pattern(markers.WALL_CLOSING, wall=WALL)
SOUND_EFFECTS_ENTERED = pattern(markers.SCREEN_ENTERED, name="sound_effects")
MAIN_FROM_SOUND_EFFECTS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_SOUND_EFFECTS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
RESUMED = pattern(markers.WALL_RESUMED, wall=WALL)
ANY_SOURCE = re.compile(".*")


def _in_focus(tile: SoundEffectTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'WallTileButton "{tile.word}"')


def _up() -> str:
    return pattern(markers.WALL_UP, wall=WALL, tiles=str(len(expected.sound_effects())))


def _in_the_order(order: WallOrder[SoundEffectTile]) -> str:
    return pattern(markers.WALL_ORDER_CHANGED, wall=WALL, order=order.text)


def _panel_up(tile: SoundEffectTile, source: str | re.Pattern[str]) -> str:
    return pattern(markers.WALL_PANEL_UP, wall=WALL, name=tile.word, source=source)


def _open_the_sound_effects_from_its_node(
    boot: AppBoot, ini: dict[str, str] | None = None
) -> Driver:
    """Boot on Explorations, walk down to its row and press it."""
    first = expected.sound_effects()[0]
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.SOUND_EFFECTS)
    with (
        d.expect(markers.SOUND_EFFECTS_NODE_PRESSED),
        d.expect(markers.SOUND_EFFECTS_ACTIVE),
        d.expect(OPENED),
        d.expect(SOUND_EFFECTS_ENTERED),
        d.expect(_in_focus(first)),
        d.expect(_up()),
    ):
        d.key("Return")
    return d


def test_the_sound_effects_open_and_close_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_sound_effects_from_its_node(boot)
    # The arrows are the wall's: unlike By the Numbers, none of them leaves the screen.
    for arrow in ("Left", "Up", "Right", "Down"):
        d.key(arrow)
    d.settle()
    assert d.match_count(CLOSING) == 0
    assert not d.in_menu_mode()

    # MAIN_FROM_SOUND_EFFECTS is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.SOUND_EFFECTS

    with d.expect(OPENED), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")  # the node is still selected
    with (
        d.expect(CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    assert d.match_count(OPENED) == d.match_count(CLOSING)


def test_escape_in_the_bar_goes_back_to_the_sound_effects(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(CLOSING) == 0

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")


def test_the_arrows_go_from_tile_to_tile_and_down_the_wall(boot: AppBoot) -> None:
    """Right is the next tile, and Down and then Up the one it was, past the foot of the view."""
    tiles = expected.sound_effects()
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(_in_focus(tiles[1]), "Right")
    d.key_then_wait(_in_focus(tiles[2]), "Right")
    d.key_then_wait(_in_focus(tiles[1]), "Left")
    rows = 14  # more than a page has
    for _ in range(rows):
        d.key("Down")
    d.settle()
    _, shown = taps.targets(d)
    words = [each.text for each in shown if each.kind == "WallTileButton"]
    assert tiles[1].word not in words

    before = d.match_count(_in_focus(tiles[1]))
    for _ in range(rows):
        d.key("Up")
    d.settle()
    assert d.match_count(_in_focus(tiles[1])) == before + 1
    _, shown = taps.targets(d)
    assert any(each.text == tiles[1].word and each.whole for each in shown)


def test_a_story_is_opened_from_its_tile_and_go_back_returns_to_it(boot: AppBoot) -> None:
    """Return opens the story of the tile in focus at its page; back is the same tile."""
    tile = expected.sound_effects()[2]
    assert tile.page is not None
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(_in_focus(expected.sound_effects()[1]), "Right")
    d.key_then_wait(_in_focus(tile), "Right")
    with (
        d.expect(
            pattern(
                markers.WALL_STORY_OPENING,
                wall=WALL,
                title=tile.title.name,
                page=tile.page,
                name=tile.word,
            )
        ),
        d.expect(CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=tile.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.SOUND_EFFECTS)),
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.word)),
        d.expect(_in_focus(tile)),
        d.expect(SOUND_EFFECTS_ENTERED),
        d.expect(_up()),
    ):
        d.go_back()

    # Closed by the bar, it opens on its first tile.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(_in_focus(expected.sound_effects()[0])), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")
    assert d.match_count(RESUMED) == 1


def test_a_tap_goes_to_a_tile_and_the_next_opens_its_story(boot: AppBoot) -> None:
    """The first tap says what the tile is; only the second leaves the wall."""
    tile = expected.sound_effects()[7]
    d = _open_the_sound_effects_from_its_node(boot)
    d.settle()
    taps.tap_then_wait(d, _in_focus(tile), kind="WallTileButton", text=tile.word)
    d.settle()
    assert d.match_count(CLOSING) == 0
    with (
        d.expect(
            pattern(markers.WALL_STORY_OPENING, wall=WALL, title=tile.title.name, name=tile.word)
        ),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kind="WallTileButton", text=tile.word)
    # A tap leaves the keys with the tree, so Go Back needs no Escape first.
    with (
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.word)),
        d.expect(_in_focus(tile)),
        d.expect(SOUND_EFFECTS_ENTERED),
    ):
        d.go_back()


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_the_panel_of_the_tile_the_focus_rests_on_is_shown(boot: AppBoot, layout: str) -> None:
    """The first tile's at the open, and the next one's a step later, from the reader's volumes."""
    first, second = expected.sound_effects()[:2]
    d = _open_the_sound_effects_from_its_node(
        boot, {"main_screen_layout": layout, "use_prebuilt_comics": "0"}
    )
    d.wait_for(_panel_up(first, "the whole panel"))
    # Behind it, a picture from the same story.
    d.wait_for(pattern(markers.WALL_WALLPAPER_PICKED, wall=WALL, title=first.title.name))
    d.wait_for(pattern(markers.WALL_WALLPAPER_UP, wall=WALL, name=first.word))
    d.key_then_wait(_panel_up(second, "the whole panel"), "Right")


def test_with_prebuilt_comics_the_tile_stands_in_for_its_panel(boot: AppBoot) -> None:
    """Then the reader has no volumes to cut the panel from."""
    first = expected.sound_effects()[0]
    d = _open_the_sound_effects_from_its_node(
        boot, {"main_screen_layout": TWO_PAGE_SPREAD, "use_prebuilt_comics": "1"}
    )
    d.wait_for(_panel_up(first, "its tile"))


def test_the_bar_puts_the_tiles_in_the_alphabets_order_and_back(boot: AppBoot) -> None:
    """Left of Close, by the remote or a tap; closed, the wall is by use again."""
    by_use = expected.sound_effects()
    by_word = A_TO_Z.arrange(by_use)
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    with (
        d.expect(_in_the_order(A_TO_Z)),
        d.expect(_in_focus(by_word[0])),
        d.expect(_up()),
    ):
        d.key("Return")
    d.key_then_wait(_in_focus(by_word[1]), "Right")

    with (
        d.expect(_in_the_order(MOST_USED)),
        d.expect(_in_focus(by_use[0])),
        d.expect(_up()),
    ):
        taps.tap(d, text=MOST_USED.text)

    with d.expect(_in_the_order(A_TO_Z)), d.expect(_up()):
        taps.tap(d, text=A_TO_Z.text)
    with d.expect(CLOSING), d.expect(MAIN_ENTERED):
        taps.tap(d, text="Close")
    with d.expect(_in_focus(by_use[0])), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")


def _tap_opens_the_story(d: Driver, tile: SoundEffectTile, kv_id: str) -> None:
    with (
        d.expect(
            pattern(markers.WALL_STORY_OPENING, wall=WALL, title=tile.title.name, name=tile.word)
        ),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kv_id=kv_id)


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_a_tap_on_the_panel_or_its_words_opens_the_story(boot: AppBoot, layout: str) -> None:
    """Go Back from either is the wall again, on that tile and its panel."""
    tile = expected.sound_effects()[0]
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": layout})
    d.wait_for(_panel_up(tile, ANY_SOURCE))
    _tap_opens_the_story(d, tile, "wall_panel_words")
    with (
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.word)),
        d.expect(_panel_up(tile, ANY_SOURCE)),
        d.expect(SOUND_EFFECTS_ENTERED),
    ):
        d.go_back()
    _tap_opens_the_story(d, tile, "wall_panel")


READ_THIS_PAGE = "Read this page"


def _reading(tile: SoundEffectTile) -> str:
    return pattern(
        markers.WALL_PAGE_READING,
        wall=WALL,
        title=tile.title.name,
        page=tile.page,
        name=tile.word,
    )


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_a_page_is_read_from_the_wall_and_its_close_is_the_wall_again(
    boot: AppBoot, layout: str
) -> None:
    """The button under the words goes straight into the comic: by the bar's keys, or a tap."""
    _, tile = expected.sound_effects()[:2]
    assert tile.page is not None
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": layout})
    with d.expect(_in_focus(tile)), d.expect(_panel_up(tile, ANY_SOURCE)):
        d.key("Right")  # the button comes with the words, once the panel is loaded

    # Escape is on Close. The order's button is beside it, and this one beside that.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    d.key("Left")
    with d.expect(_reading(tile)), d.expect(CLOSING), d.expect(d.ALL_IMAGES_LOADED, timeout=30):
        d.key("Return")
    title = ENUM_TO_STR_TITLE[tile.title]
    two_up = harness.booted_two_up(boot.scratch)
    assert d.current_page() == expected.page_index_shown(title, tile.page, two_up=two_up)

    back_on_the_wall = (
        pattern(markers.GOING_BACK_TO_NODE, name=nodes.SOUND_EFFECTS),
        pattern(markers.WALL_RESUMED, wall=WALL, name=tile.word),
        _in_focus(tile),
        _panel_up(tile, ANY_SOURCE),
        SOUND_EFFECTS_ENTERED,
    )
    with contextlib.ExitStack() as stack:
        for line in back_on_the_wall:
            stack.enter_context(d.expect(line))
        d.close_reader()
    assert d.current_node() == nodes.SOUND_EFFECTS

    with d.expect(_reading(tile)), d.expect(d.ALL_IMAGES_LOADED, timeout=30):
        taps.tap(d, text=READ_THIS_PAGE)
    with contextlib.ExitStack() as stack:
        for line in back_on_the_wall:
            stack.enter_context(d.expect(line))
        d.close_reader()

    # The wall has the keys, and the tree has them after it.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(pattern(markers.NEW_SELECTED_NODE, previous=nodes.SOUND_EFFECTS)):
        d.key("Up")


def test_round_trips_to_a_page_and_back_leave_nothing_behind(boot: AppBoot) -> None:
    """From the wall into the comic and back to the wall: again and again."""
    panel_up = _panel_up(expected.sound_effects()[0], ANY_SOURCE)
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": SINGLE_PAGE})
    d.wait_for(panel_up)

    def round_trip() -> None:
        with d.expect(d.ALL_IMAGES_LOADED, timeout=30):
            taps.tap(d, text=READ_THIS_PAGE)
        with d.expect(RESUMED), d.expect(panel_up), d.expect(SOUND_EFFECTS_ENTERED):
            d.close_reader()
        d.settle()

    round_trip()
    memory.assert_round_trips_leave_nothing(d, round_trip)


def test_round_trips_to_the_wall_leave_no_tiles_behind(boot: AppBoot) -> None:
    """Scroll, change the order, close: again and again, and the wall keeps no old pictures.

    On the spread, where the panels and the picture behind them are the largest.
    """
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": TWO_PAGE_SPREAD})
    first_by_word = A_TO_Z.arrange(expected.sound_effects())[0]

    def scroll_and_close() -> None:
        for _ in range(6):
            d.key("Down")
        d.settle()
        with d.expect(_up()), d.expect(_panel_up(first_by_word, ANY_SOURCE)):
            taps.tap(d, text=A_TO_Z.text)
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            taps.tap(d, text="Close")

    def round_trip() -> None:
        with d.expect(_up()), d.expect(SOUND_EFFECTS_ENTERED):
            d.key("Return")
        scroll_and_close()

    scroll_and_close()
    memory.assert_round_trips_leave_nothing(d, round_trip)

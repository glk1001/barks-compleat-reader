"""The wall of sound effects: the noises Barks lettered, a full-window screen.

The reader moves about it with the remote's six keys (``docs/plans/sound-effects-wall.md``):
the arrows from tile to tile, Return onto the tile's own story, and Escape to the bar. The
first tap on a tile puts the focus on it, and the next opens its story, as does a tap on the
words that say what it is. A story opened from
a tile is left by Go Back, which opens the wall again on that tile. On the two-page spread the
right page is the panel of the tile the focus rests on.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, memory, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD
from barks_reader.core.sound_effects import TileOrder, in_order

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.sound_effects import SoundEffectTile
    from gui_driver import Driver

SOUND_EFFECTS_ENTERED = pattern(markers.SCREEN_ENTERED, name="sound_effects")
MAIN_FROM_SOUND_EFFECTS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_SOUND_EFFECTS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
RESUMED = pattern(markers.SOUND_EFFECTS_RESUMED)
ANY_SOURCE = re.compile(".*")


def _in_focus(tile: SoundEffectTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'SoundEffectTileButton "{tile.word}"')


def _up() -> str:
    return pattern(markers.SOUND_EFFECTS_WALL_UP, tiles=str(len(expected.sound_effects())))


def _in_the_order(order: TileOrder) -> str:
    return pattern(markers.SOUND_EFFECTS_ORDER_CHANGED, order=order.value)


def _panel_up(tile: SoundEffectTile, source: str | re.Pattern[str]) -> str:
    return pattern(markers.SOUND_EFFECTS_PANEL_UP, word=tile.word, source=source)


def _open_the_sound_effects_from_its_node(
    boot: AppBoot, ini: dict[str, str] | None = None
) -> Driver:
    """Boot on Explorations, walk down to its row and press it."""
    if not expected.sound_effects_file().is_file():
        pytest.skip(f"no sound effects wall here: {expected.sound_effects_file()}")
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.SOUND_EFFECTS)
    with (
        d.expect(markers.SOUND_EFFECTS_NODE_PRESSED),
        d.expect(markers.SOUND_EFFECTS_ACTIVE),
        d.expect(markers.SOUND_EFFECTS_OPENED),
        d.expect(SOUND_EFFECTS_ENTERED),
        d.expect(_in_focus(expected.sound_effects()[0])),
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
    assert d.match_count(markers.SOUND_EFFECTS_CLOSING) == 0
    assert not d.in_menu_mode()

    # MAIN_FROM_SOUND_EFFECTS is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.SOUND_EFFECTS_CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.SOUND_EFFECTS

    with d.expect(markers.SOUND_EFFECTS_OPENED), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")  # the node is still selected
    with (
        d.expect(markers.SOUND_EFFECTS_CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    assert d.match_count(markers.SOUND_EFFECTS_OPENED) == d.match_count(
        markers.SOUND_EFFECTS_CLOSING
    )


def test_escape_in_the_bar_goes_back_to_the_sound_effects(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(markers.SOUND_EFFECTS_CLOSING) == 0

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.SOUND_EFFECTS_CLOSING),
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
    words = [each.text for each in shown if each.kind == "SoundEffectTileButton"]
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
                markers.SOUND_EFFECTS_STORY_OPENING,
                title=tile.title.name,
                page=tile.page,
                word=tile.word,
            )
        ),
        d.expect(markers.SOUND_EFFECTS_CLOSING),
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
        d.expect(pattern(markers.SOUND_EFFECTS_RESUMED, word=tile.word)),
        d.expect(_in_focus(tile)),
        d.expect(SOUND_EFFECTS_ENTERED),
        d.expect(_up()),
    ):
        d.go_back()

    # Closed by the bar, it opens on its first tile.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.SOUND_EFFECTS_CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(_in_focus(expected.sound_effects()[0])), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")
    assert d.match_count(RESUMED) == 1


def test_a_tap_goes_to_a_tile_and_the_next_opens_its_story(boot: AppBoot) -> None:
    """The first tap says what the tile is; only the second leaves the wall."""
    tile = expected.sound_effects()[7]
    d = _open_the_sound_effects_from_its_node(boot)
    d.settle()
    taps.tap_then_wait(d, _in_focus(tile), kind="SoundEffectTileButton", text=tile.word)
    d.settle()
    assert d.match_count(markers.SOUND_EFFECTS_CLOSING) == 0
    with (
        d.expect(
            pattern(markers.SOUND_EFFECTS_STORY_OPENING, title=tile.title.name, word=tile.word)
        ),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kind="SoundEffectTileButton", text=tile.word)
    # A tap leaves the keys with the tree, so Go Back needs no Escape first.
    with (
        d.expect(pattern(markers.SOUND_EFFECTS_RESUMED, word=tile.word)),
        d.expect(_in_focus(tile)),
        d.expect(SOUND_EFFECTS_ENTERED),
    ):
        d.go_back()


def test_on_the_spread_the_panel_of_the_tile_the_focus_rests_on_is_shown(boot: AppBoot) -> None:
    """The first tile's at the open, and the next one's a step later, from the reader's volumes."""
    first, second = expected.sound_effects()[:2]
    d = _open_the_sound_effects_from_its_node(
        boot, {"main_screen_layout": TWO_PAGE_SPREAD, "use_prebuilt_comics": "0"}
    )
    d.wait_for(_panel_up(first, "the whole panel"))
    # Behind it, a picture from the same story.
    d.wait_for(pattern(markers.SOUND_EFFECTS_WALLPAPER_PICKED, title=first.title.name))
    d.wait_for(pattern(markers.SOUND_EFFECTS_WALLPAPER_UP, name=first.word))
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
    by_word = in_order(by_use, TileOrder.A_TO_Z)
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    with (
        d.expect(_in_the_order(TileOrder.A_TO_Z)),
        d.expect(_in_focus(by_word[0])),
        d.expect(_up()),
    ):
        d.key("Return")
    d.key_then_wait(_in_focus(by_word[1]), "Right")

    with (
        d.expect(_in_the_order(TileOrder.MOST_USED)),
        d.expect(_in_focus(by_use[0])),
        d.expect(_up()),
    ):
        taps.tap(d, text=TileOrder.MOST_USED.value)

    with d.expect(_in_the_order(TileOrder.A_TO_Z)), d.expect(_up()):
        taps.tap(d, text=TileOrder.A_TO_Z.value)
    with d.expect(markers.SOUND_EFFECTS_CLOSING), d.expect(MAIN_ENTERED):
        taps.tap(d, text="Close")
    with d.expect(_in_focus(by_use[0])), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")


def _tap_opens_the_story(d: Driver, tile: SoundEffectTile, kv_id: str) -> None:
    with (
        d.expect(
            pattern(markers.SOUND_EFFECTS_STORY_OPENING, title=tile.title.name, word=tile.word)
        ),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kv_id=kv_id)


def test_on_the_spread_a_tap_on_the_panel_or_its_words_opens_the_story(boot: AppBoot) -> None:
    """Go Back from either is the wall again, on that tile and its panel."""
    tile = expected.sound_effects()[0]
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": TWO_PAGE_SPREAD})
    d.wait_for(_panel_up(tile, ANY_SOURCE))
    _tap_opens_the_story(d, tile, "sound_effects_panel_words")
    with (
        d.expect(pattern(markers.SOUND_EFFECTS_RESUMED, word=tile.word)),
        d.expect(_panel_up(tile, ANY_SOURCE)),
        d.expect(SOUND_EFFECTS_ENTERED),
    ):
        d.go_back()
    _tap_opens_the_story(d, tile, "sound_effects_panel")


def test_on_one_page_a_tap_on_the_line_under_the_wall_opens_the_story(boot: AppBoot) -> None:
    """The line says what the tile in focus is, and its story is that tile's."""
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": SINGLE_PAGE})
    _tap_opens_the_story(d, expected.sound_effects()[0], "sound_effects_caption")


def test_round_trips_to_the_wall_leave_no_tiles_behind(boot: AppBoot) -> None:
    """Scroll, change the order, close: again and again, and the wall keeps no old pictures.

    On the spread, so that the panels and the picture behind them are in it too.
    """
    d = _open_the_sound_effects_from_its_node(boot, {"main_screen_layout": TWO_PAGE_SPREAD})
    first_by_word = in_order(expected.sound_effects(), TileOrder.A_TO_Z)[0]

    def scroll_and_close() -> None:
        for _ in range(6):
            d.key("Down")
        d.settle()
        with d.expect(_up()), d.expect(_panel_up(first_by_word, ANY_SOURCE)):
            taps.tap(d, text=TileOrder.A_TO_Z.value)
        with d.expect(markers.SOUND_EFFECTS_CLOSING), d.expect(MAIN_ENTERED):
            taps.tap(d, text="Close")

    def round_trip() -> None:
        with d.expect(_up()), d.expect(SOUND_EFFECTS_ENTERED):
            d.key("Return")
        scroll_and_close()

    scroll_and_close()
    memory.assert_round_trips_leave_nothing(d, round_trip)

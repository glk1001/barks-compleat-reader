"""The atlas: The Stories' map of where they go, a full-window screen.

The reader moves about it with the remote's six keys (``docs/plans/atlas.md``): the
arrows over the world's regions and a region's pins, Return into a region, into a
pin's stories and onto a story's own page, Escape back out a step at a time and at
last to the bar. A tap does the same on what it lands on. A story opened from the
atlas is left by Go Back, which opens the atlas again where it was left. On the
two-page spread the stories are beside the map, or under a wide map, which lies across
both pages.

Which arrow leads where is the app's own rule (``core/atlas.py``'s ``arrow_moves``,
and the cursor's way back by the opposite arrow, each unit-tested): these tests ask a
cursor of their own for the keys and hold the app to saying, in its log, that it went
where that cursor did. What a map shows, and how much of it is marked as read, is
read from the line the app logs for it; that it was drawn at all, from the harness's
look at each test's last frame. How it looks is for the eye.
"""

from __future__ import annotations

import copy
import json
import sys
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.fanta_comics_info import get_fanta_info
from barks_gui import nodes, persisted, taps
from barks_gui.logs import last_field, last_size
from barks_reader.core import log_markers as markers
from barks_reader.core.atlas import (
    ARROW_KEYS,
    OFF_EARTH,
    REGIONS,
    Pin,
    build_pins,
    pins_in,
    pins_in_no_region,
)
from barks_reader.core.atlas_cursor import AtlasCursor, Outcome
from barks_reader.core.atlas_map import WORLD_NAME, within
from barks_reader.core.atlas_place import place_shown
from barks_reader.core.atlas_read import NOTHING_READ
from barks_reader.core.atlas_wallpaper import wallpaper_titles
from barks_reader.core.keys import KEY_DOWN, KEY_ENTER, KEY_ESCAPE, KEY_LEFT, KEY_RIGHT, KEY_UP
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD
from barks_reader.core.nav_focus import logged_text
from barks_reader.core.read_state import ReadStates

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

    from barks_gui.harness import AppBoot
    from barks_reader.core.atlas import Region
    from gui_driver import Driver

ATLAS_ENTERED = pattern(markers.SCREEN_ENTERED, name="atlas")
MAIN_FROM_ATLAS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_ATLAS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
MAP_SHOWN = pattern(markers.ATLAS_MAP_SHOWN)
THE_WORLD_SHOWN = pattern(markers.ATLAS_MAP_SHOWN, name=WORLD_NAME)
RESUMED = pattern(markers.ATLAS_RESUMED)
# The notice for a story in no Fantagraphics volume, by its title.
VOLUME_NOT_AVAILABLE = "Fantagraphics Volume Not Available"
WALLPAPER_PICKED = pattern(markers.ATLAS_WALLPAPER_PICKED)
MAP_WALLPAPER_PICKED = pattern(markers.ATLAS_MAP_WALLPAPER_PICKED)

# The arrows as the app's key codes, and as the names the driver presses them by.
ARROW_CODES = (KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN)
ARROW_NAMES = ("Left", "Right", "Up", "Down")

PINS = build_pins()
NORTH_AMERICA, EUROPE, AFRICA = REGIONS[0], REGIONS[2], REGIONS[3]

# A label with no clear place beside its pin is left off the map. Where the pins
# crowd a few are; more than this of a map's and the placing has gone wrong.
LABELS_LEFT_OFF_AT_MOST = 4

# On the spread the world's map has two pages' width, and a region's with the stories
# beside it about two thirds of that: half as wide again. This much wider at least.
WORLD_TO_REGION_ON_THE_SPREAD = 1.4

# How much shorter the resize makes the window, and the least that is worth testing.
RESIZE_SHORTER = 120
LEAST_RESIZE_SHORTER = 20


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


def _focus_on(thing: Region | Pin | None, read: ReadStates = NOTHING_READ) -> str:
    """Return the line the app logs when the focus lands on a region or a pin.

    Its counts say how many stories are finished, once any is: none is in the canned
    history, so only a test that boots with a history of its own passes one.
    """
    assert thing is not None
    shown = place_shown(thing, PINS, read)
    kind = "pin" if isinstance(thing, Pin) else "region"
    return pattern(markers.ATLAS_FOCUS_ON, kind=kind, name=shown.name, counts=shown.counts)


def _row_in_focus(text: str) -> str:
    """Return the line the app logs when the ring lands on a story's row.

    A focus line cuts a long title short (`logged_text`): the row is waited on as logged.
    """
    return pattern(markers.NAV_FOCUS, widget=f'AtlasStoryRow "{logged_text(text)}"')


def _open_the_atlas_from_its_node(
    boot: AppBoot, read: ReadStates = NOTHING_READ, *, ini: Mapping[str, str] | None = None
) -> Driver:
    """Boot on Explorations, walk down to the Atlas row and press it."""
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.ATLAS)
    with (
        d.expect(markers.ATLAS_NODE_PRESSED),
        d.expect(markers.ATLAS_ACTIVE),
        d.expect(THE_WORLD_SHOWN),
        d.expect(_focus_on(NORTH_AMERICA, read)),
        d.expect(markers.ATLAS_OPENED),
        d.expect(ATLAS_ENTERED),
    ):
        d.key("Return")
    return d


def _move_to(
    d: Driver, model: AtlasCursor, thing: Region | Pin, read: ReadStates = NOTHING_READ
) -> None:
    """Press the arrows that take the focus to a thing on the map, the fewest there are.

    Each press waits on the app naming where the model says the focus now is.
    """
    # Where an arrow goes from a thing depends on the arrow that led there: its
    # opposite goes back. So a thing is seen once for each arrow it is reached by.
    seen: set[tuple[Region | Pin | None, int | None]] = {(model.focus, None)}
    # Nearest first: the list is read from its head while its tail grows.
    waiting: list[tuple[AtlasCursor, tuple[int, ...]]] = [(model, ())]
    for at, keys in waiting:
        if at.focus == thing:
            break
        for key in ARROW_KEYS:
            beyond = copy.deepcopy(at)
            if beyond.press(key) is Outcome.FOCUS and (beyond.focus, key) not in seen:
                seen.add((beyond.focus, key))
                waiting.append((beyond, (*keys, key)))
    else:
        pytest.fail(f"no arrows lead to {thing} on {model.atlas_map.name}")
    for key in keys:
        assert model.press(key) is Outcome.FOCUS
        arrow = ARROW_NAMES[ARROW_CODES.index(key)]
        d.key_then_wait(_focus_on(model.focus, read), arrow)


def _go_into(
    d: Driver, model: AtlasCursor, region: Region, read: ReadStates = NOTHING_READ
) -> None:
    """Move to a region's name on the world and press Return on it."""
    _move_to(d, model, region, read)
    held = len(pins_in(region, PINS))
    assert model.press(KEY_ENTER) is Outcome.INTO_REGION
    with (
        d.expect(pattern(markers.ATLAS_REGION_ENTERED, name=region.name)),
        d.expect(pattern(markers.ATLAS_MAP_SHOWN, name=region.name, pins=held, dots=0)),
        d.expect(_focus_on(model.focus, read)),
    ):
        d.key("Return")


def _close_by_the_bar(d: Driver) -> None:
    """From the world: Escape onto the bar's Close, then Return."""
    # MAIN_FROM_ATLAS is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.ATLAS_CLOSING), d.expect(MAIN_FROM_ATLAS), d.expect(MAIN_ENTERED):
        d.key("Return")


def test_the_atlas_opens_and_closes_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_atlas_from_its_node(boot)
    _close_by_the_bar(d)
    assert d.current_node() == nodes.ATLAS

    with d.expect(THE_WORLD_SHOWN), d.expect(markers.ATLAS_OPENED), d.expect(ATLAS_ENTERED):
        d.key("Return")  # the node is still selected
    # Closed in a region, it opens on the world again.
    _go_into(d, AtlasCursor(PINS), NORTH_AMERICA)
    with (
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    with (
        d.expect(THE_WORLD_SHOWN),
        d.expect(_focus_on(NORTH_AMERICA)),
        d.expect(markers.ATLAS_OPENED),
        d.expect(ATLAS_ENTERED),
    ):
        d.key("Return")
    assert d.match_count(RESUMED) == 0
    _close_by_the_bar(d)
    assert d.match_count(markers.ATLAS_OPENED) == d.match_count(markers.ATLAS_CLOSING)


def test_escape_in_the_bar_goes_back_to_the_atlas(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_atlas_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(markers.ATLAS_CLOSING) == 0

    # The keys are the map's again.
    model = AtlasCursor(PINS)
    _move_to(d, model, EUROPE)
    _move_to(d, model, NORTH_AMERICA)
    _close_by_the_bar(d)


def test_the_arrows_reach_every_region_and_return_goes_into_each(boot: AppBoot) -> None:
    """Each map shows the places that are its to show, nearly all of them by name.

    The world names its regions, pins the few places in none of them and marks every
    other place with a dot; a region pins each place its box holds, and starts on the
    one with the most stories, Duckburg apart. Escape goes back to the world, on the
    region just left.
    """
    apart = pins_in_no_region(PINS)
    off_earth = pins_in(OFF_EARTH, PINS)
    d = _open_the_atlas_from_its_node(boot)
    world = {
        "name": WORLD_NAME,
        "pins": len(apart),
        "dots": len(PINS) - len(apart) - len(off_earth),
    }
    assert d.match_count(pattern(markers.ATLAS_MAP_SHOWN, **world)) == 1
    # The canned history left three stories mid-way. Two are set on the atlas, in
    # three places between them, and none is finished.
    assert d.match_count(pattern(markers.ATLAS_MAP_SHOWN, **world, all_read=0, part_read=3)) == 1

    model = AtlasCursor(PINS)
    for region in REGIONS:
        _go_into(d, model, region)
        held = pins_in(region, PINS)
        assert isinstance(model.focus, Pin)
        assert len(model.focus.stories) == max(
            len(pin.stories) for pin in held if pin != _pin("Duckburg")
        )
        named = int(last_field(d, markers.ATLAS_MAP_SHOWN, "labels", name=region.name))
        assert len(held) - LABELS_LEFT_OFF_AT_MOST <= named <= len(held), (
            f"{region.name}: {named} of its {len(held)} pins have their label on the map"
        )

        assert model.press(KEY_ESCAPE) is Outcome.OUT_OF_REGION
        with (
            d.expect(pattern(markers.ATLAS_REGION_LEFT, name=region.name)),
            d.expect(pattern(markers.ATLAS_MAP_SHOWN, **world)),
            d.expect(_focus_on(region)),
        ):
            d.key("Escape")

    # The places in no region are pins of the world's own, reached as a region is.
    for pin in apart:
        _move_to(d, model, pin)
    assert d.match_count(markers.ATLAS_CLOSING) == 0
    assert not d.in_menu_mode()
    _move_to(d, model, NORTH_AMERICA)
    _close_by_the_bar(d)


def test_an_arrow_goes_along_a_row_of_pins_and_its_opposite_comes_back(boot: AppBoot) -> None:
    """Right from Kakimaw Country is the land of the Peeweegahs, and Left from there is back.

    The pin level with this one, though Idaho is nearer and a little below; and back by
    the way that was come, whatever lies nearest the other way (decided 2026-12-13,
    after the arrows were tried on the app).
    """
    kakimaw, peeweegahs = _pin("Kakimaw Country"), _pin("the land of the Peeweegahs")
    d = _open_the_atlas_from_its_node(boot)
    model = AtlasCursor(PINS)
    _go_into(d, model, NORTH_AMERICA)
    _move_to(d, model, kakimaw)

    for key, lands_on in (
        (KEY_RIGHT, peeweegahs),
        (KEY_RIGHT, _pin("Newfoundland")),
        (KEY_LEFT, peeweegahs),
        (KEY_LEFT, kakimaw),
    ):
        assert model.press(key) is Outcome.FOCUS
        assert model.focus == lands_on
        arrow = ARROW_NAMES[ARROW_CODES.index(key)]
        d.key_then_wait(_focus_on(lands_on), arrow)

    # A turn on the way is gone back round: down from the Peeweegahs and up again.
    d.key_then_wait(_focus_on(peeweegahs), "Right")
    model.press(KEY_RIGHT)
    assert model.press(KEY_DOWN) is Outcome.FOCUS
    below = model.focus
    d.key_then_wait(_focus_on(below), "Down")
    d.key_then_wait(_focus_on(peeweegahs), "Up")
    d.key_then_wait(_focus_on(kakimaw), "Left")

    d.key_then_wait(pattern(markers.ATLAS_REGION_LEFT, name="North America"), "Escape")
    _close_by_the_bar(d)


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_the_stories_are_under_the_map_on_one_page_and_beside_it_on_the_spread(
    boot: AppBoot, layout: str
) -> None:
    """Where the app says a tap reaches the map's pins and the stories' rows.

    On one page the map is in the top half under the bar and the place it shows in
    the bottom half.
    On the two-page spread a region's map that is not a wide one, as Europe's is not,
    has the left of the pair and the place the right, from the top; the map of the
    world lies across both.
    """
    on_the_spread = layout == TWO_PAGE_SPREAD
    d = _open_the_atlas_from_its_node(boot, ini={"main_screen_layout": layout})
    d.settle()

    (width, height), shown = taps.targets(d)
    on_the_map = [each for each in shown if each.kind == "AtlasMapWidget"]
    # Each region twice: its name, and a spot within it.
    assert len(on_the_map) == 2 * len(REGIONS) + len(pins_in_no_region(PINS))
    if on_the_spread:
        # Across both pages: what a tap reaches is well into each half of the window.
        leftmost = min(each.left for each in on_the_map)
        rightmost = max(each.left + each.width for each in on_the_map)
        assert leftmost < width / 4 < 3 * width / 4 < rightmost, (leftmost, rightmost, width)
    else:
        highest = min(each.top for each in on_the_map)
        assert highest < height / 4, (highest, height)
    world_width, _ = last_size(d, markers.ATLAS_MAP_SHOWN, name=WORLD_NAME)

    model = AtlasCursor(PINS)
    _go_into(d, model, EUROPE)
    assert isinstance(model.focus, Pin)
    d.settle()
    if on_the_spread:
        # The world had two pages' width and Europe has about two thirds of that.
        europe_width, _ = last_size(d, markers.ATLAS_MAP_SHOWN, name="Europe")
        assert world_width > WORLD_TO_REGION_ON_THE_SPREAD * europe_width
    (width, _), shown = taps.targets(d)
    pins = [each for each in shown if each.kind == "AtlasMapWidget"]
    rows = [each for each in shown if each.kind == "AtlasStoryRow"]
    assert len(pins) == len(pins_in(EUROPE, PINS))
    assert len(rows) == len(model.focus.stories) > 1

    right_of_the_pins = max(each.left + each.width for each in pins)
    foot_of_the_pins = max(each.top + each.height for each in pins)
    if on_the_spread:
        # Side by side: the pins on the left, the rows right of them all and in the
        # right half of the window, and the first row higher than the lowest pin.
        assert right_of_the_pins <= min(each.left for each in rows)
        assert min(each.left for each in rows) > width / 2
        assert min(each.top for each in rows) < foot_of_the_pins
    else:
        # One above the other, each the page's width.
        assert min(each.top for each in rows) >= foot_of_the_pins
        assert min(each.left for each in rows) < right_of_the_pins
        assert max(each.left + each.width for each in rows) > width / 2

    # Out again, the world is as wide as it was: the layout follows the map both ways.
    with (
        d.expect(pattern(markers.ATLAS_REGION_LEFT, name="Europe")),
        d.expect(pattern(markers.ATLAS_MAP_SHOWN, name=WORLD_NAME, width=world_width)),
    ):
        d.key("Escape")
    _close_by_the_bar(d)


def test_on_the_spread_a_wide_region_lies_across_both_pages_with_its_stories_under_it(
    boot: AppBoot,
) -> None:
    """North America's map is much wider than tall: it is laid out as the world's is."""
    d = _open_the_atlas_from_its_node(boot, ini={"main_screen_layout": TWO_PAGE_SPREAD})
    d.settle()
    world_width, _ = last_size(d, markers.ATLAS_MAP_SHOWN, name=WORLD_NAME)

    model = AtlasCursor(PINS)
    _go_into(d, model, NORTH_AMERICA)
    assert isinstance(model.focus, Pin)
    d.settle()
    (width, _), shown = taps.targets(d)
    pins = [each for each in shown if each.kind == "AtlasMapWidget"]
    rows = [each for each in shown if each.kind == "AtlasStoryRow"]
    assert len(pins) == len(pins_in(NORTH_AMERICA, PINS))
    assert rows

    # The pins are well into each half of the window, and every row is under them all
    # and reaches across the middle.
    leftmost = min(each.left for each in pins)
    rightmost = max(each.left + each.width for each in pins)
    assert leftmost < width / 2 - width / 8 < width / 2 + width / 8 < rightmost
    assert min(each.top for each in rows) >= max(each.top + each.height for each in pins)
    assert all(each.left < width / 2 < each.left + each.width for each in rows)
    # In the room the world's map had: no wider, and more than a page wide.
    region_width, _ = last_size(d, markers.ATLAS_MAP_SHOWN, name="North America")
    assert world_width / 2 < region_width <= world_width

    with (
        d.expect(pattern(markers.ATLAS_REGION_LEFT, name="North America")),
        d.expect(pattern(markers.ATLAS_MAP_SHOWN, name=WORLD_NAME, width=world_width)),
    ):
        d.key("Escape")
    _close_by_the_bar(d)


def _wallpaper_up(name: str) -> str:
    """Return the pattern of the line that says a place's wallpaper is on the screen."""
    return pattern(markers.ATLAS_WALLPAPER_UP, name=name)


def _map_wallpaper_up(name: str) -> str:
    """Return the pattern of the line that says the picture behind the map is on the screen."""
    return pattern(markers.ATLAS_MAP_WALLPAPER_UP, name=name)


def _assert_the_wallpaper_is_from(
    d: Driver, thing: Region | Pin, name: str, *, behind_the_map: bool = False
) -> None:
    """Check the picture now up behind a place is the one picked, from a story of its own.

    With `behind_the_map`, the same of the one behind the map's half of one page.
    """
    picked_line, up_line = (
        (markers.ATLAS_MAP_WALLPAPER_PICKED, markers.ATLAS_MAP_WALLPAPER_UP)
        if behind_the_map
        else (markers.ATLAS_WALLPAPER_PICKED, markers.ATLAS_WALLPAPER_UP)
    )
    picked = last_field(d, picked_line, "title", name=name)
    assert picked in {title.name for title in wallpaper_titles(thing, PINS)}
    image = last_field(d, picked_line, "image", name=name)
    assert last_field(d, up_line, "image", name=name) == image


@contextmanager
def _both_wallpapers_up(d: Driver, name: str, *, one_page: bool) -> Generator[None]:
    """Wait for the place's wallpaper and, on one page, for the one behind the map too."""
    with ExitStack() as waits:
        waits.enter_context(d.expect(_wallpaper_up(name)))
        if one_page:
            waits.enter_context(d.expect(_map_wallpaper_up(name)))
        yield


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_the_wallpaper_behind_a_place_is_a_picture_from_one_of_its_stories(
    boot: AppBoot, layout: str
) -> None:
    """A region's is from any story of the region; a pin's from one of the pin's own.

    It changes when the focus moves to another place, and at no other time: not on
    the way into a pin's stories, along them, or out again.

    On one page the map's half has a picture of its own, another from the same
    stories. On the spread the one picture is behind both pages, and there is no other.
    """
    one_page = layout == SINGLE_PAGE
    d = boot(nodes.EXPLORATIONS, ini={"main_screen_layout": layout})
    d.select_node(nodes.ATLAS)
    with (
        d.expect(_focus_on(NORTH_AMERICA)),
        _both_wallpapers_up(d, "North America", one_page=one_page),
        d.expect(ATLAS_ENTERED),
    ):
        d.key("Return")
    _assert_the_wallpaper_is_from(d, NORTH_AMERICA, "North America")
    assert d.match_count(WALLPAPER_PICKED) == 1
    if one_page:
        _assert_the_wallpaper_is_from(d, NORTH_AMERICA, "North America", behind_the_map=True)
        # With the stories of a whole region to pick from, the two are not the same.
        assert last_field(
            d, markers.ATLAS_MAP_WALLPAPER_PICKED, "image", name="North America"
        ) != last_field(d, markers.ATLAS_WALLPAPER_PICKED, "image", name="North America")
    assert d.match_count(MAP_WALLPAPER_PICKED) == (1 if one_page else 0)

    # Into the region: the focus lands on a pin, and the wallpaper is one of its own.
    model = AtlasCursor(PINS)
    assert model.press(KEY_ENTER) is Outcome.INTO_REGION
    landed = model.focus
    assert isinstance(landed, Pin)
    with d.expect(_focus_on(landed)), _both_wallpapers_up(d, landed.label, one_page=one_page):
        d.key("Return")
    _assert_the_wallpaper_is_from(d, landed, landed.label)
    if one_page:
        _assert_the_wallpaper_is_from(d, landed, landed.label, behind_the_map=True)

    # The Klondike has one story: its wallpaper can be from no other.
    klondike = _pin("Klondike")
    (only,) = klondike.stories
    with _both_wallpapers_up(d, "Klondike", one_page=one_page):
        _move_to(d, model, klondike)
    _assert_the_wallpaper_is_from(d, klondike, "Klondike")
    if one_page:
        _assert_the_wallpaper_is_from(d, klondike, "Klondike", behind_the_map=True)
    assert last_field(d, markers.ATLAS_WALLPAPER_PICKED, "title", name="Klondike") == (
        only.title.name
    )

    # Into its stories and out again, the focus has not moved: nor has the wallpaper.
    picked = d.match_count(WALLPAPER_PICKED)
    behind_the_map = d.match_count(MAP_WALLPAPER_PICKED)
    d.key_then_wait(pattern(markers.ATLAS_STORIES_ENTERED, name="Klondike"), "Return")
    d.key_then_wait(pattern(markers.ATLAS_STORIES_LEFT, name="Klondike"), "Escape")
    assert d.match_count(WALLPAPER_PICKED) == picked
    assert d.match_count(MAP_WALLPAPER_PICKED) == behind_the_map

    # Out to the world: the region's name has the focus again, with one of its own.
    up = d.match_count(_wallpaper_up("North America"))
    with (
        d.expect(_focus_on(NORTH_AMERICA)),
        _both_wallpapers_up(d, "North America", one_page=one_page),
    ):
        d.key("Escape")
    assert d.match_count(_wallpaper_up("North America")) == up + 1
    _assert_the_wallpaper_is_from(d, NORTH_AMERICA, "North America")
    # A picture behind the map for each place the focus came to, on one page only.
    assert d.match_count(MAP_WALLPAPER_PICKED) == (
        d.match_count(WALLPAPER_PICKED) if one_page else 0
    )
    _close_by_the_bar(d)


def _read_session(event_id: str, title: str, *, finished: bool) -> dict[str, object]:
    """Return a half-hour reading session as the history file keeps one.

    Under a canned event's id: the end-of-test check counts every other event as a
    read the app made in this run, and looks for its open in the log.
    """
    return {
        "id": event_id,
        "title": title,
        "opened_at": "2026-12-01T10:00:00",
        "closed_at": "2026-12-01T10:30:00",
        "last_display_page": "0" if finished else "7",
        "last_body_page": "32",
        "finished": finished,
    }


def test_what_has_been_read_is_marked_on_the_pins_the_counts_and_the_rows(boot: AppBoot) -> None:
    """Two stories finished and one left mid-way, by a reading history of the test's own.

    The Prize of Pizarro is set in the Andes and in Peru, Volcano Valley in Volcanovia,
    and Lost in the Andes!, left mid-way, in Peru and in Plain Awful. So the Andes and
    Volcanovia are all read, Peru and Plain Awful part read, and the other 88 places
    unread. How a pin looks for each is for the eye; that it was drawn so is logged.
    """
    finished, mid_way = ("The Prize of Pizarro", "Volcano Valley"), "Lost in the Andes!"
    first_id, second_id, third_id, *_ = sorted(persisted.canned_history_ids())
    sessions = [
        _read_session(first_id, finished[0], finished=True),
        _read_session(second_id, finished[1], finished=True),
        _read_session(third_id, mid_way, finished=False),
    ]
    (boot.scratch / "barks-reader-history.json").write_text(
        json.dumps({"version": 1, "events": sessions}), encoding="utf-8"
    )
    read = ReadStates(finished=frozenset(finished), left_mid_way=(mid_way,))
    south_america = REGIONS[1]

    d = _open_the_atlas_from_its_node(boot, read)
    marked = {"all_read": 2, "part_read": 2}
    assert d.match_count(pattern(markers.ATLAS_MAP_SHOWN, name=WORLD_NAME, **marked)) == 1

    # The world's line for South America counts both finished stories once.
    model = AtlasCursor(PINS)
    _move_to(d, model, south_america, read)
    assert place_shown(south_america, PINS, read).counts.endswith(", 2 read")

    _go_into(d, model, south_america, read)
    assert d.match_count(pattern(markers.ATLAS_MAP_SHOWN, name=south_america.name, **marked)) == 1

    peru = _pin("Peru")
    assert place_shown(peru, PINS, read).counts == "2 stories, 1 read"
    _move_to(d, model, peru, read)
    assert model.press(KEY_ENTER) is Outcome.INTO_STORIES
    d.key_then_wait(pattern(markers.ATLAS_STORIES_ENTERED, name="Peru"), "Return")
    # Logged with the focus line, before the list was gone into.
    assert d.match_count(
        pattern(markers.ATLAS_STORY_MARKS, name="Peru", finished=1, part_read=1, unread=0)
    )

    # A place with nothing read says so of its rows, and nothing of it in its count.
    d.key_then_wait(pattern(markers.ATLAS_STORIES_LEFT, name="Peru"), "Escape")
    model.press(KEY_ESCAPE)
    tropicania = _pin("Tropicania")
    assert place_shown(tropicania, PINS, read).counts == "1 story"
    _move_to(d, model, tropicania, read)
    d.key_then_wait(pattern(markers.ATLAS_REGION_LEFT, name=south_america.name), "Escape")
    assert d.match_count(
        pattern(markers.ATLAS_STORY_MARKS, name="Tropicania", finished=0, part_read=0, unread=1)
    )
    _close_by_the_bar(d)


def test_a_story_is_opened_from_its_place_and_go_back_returns_to_it(boot: AppBoot) -> None:
    """Return on a pin goes into its stories and on a story opens it; back is the same row.

    Then Escape goes out a step at a time: the stories, the region, and from the world
    onto the bar. An atlas closed from there opens next on the world.
    """
    greece = _pin("Greece")
    first, second, *_ = place_shown(greece, PINS).stories
    d = _open_the_atlas_from_its_node(boot)
    model = AtlasCursor(PINS)
    _go_into(d, model, EUROPE)
    _move_to(d, model, greece)

    with (
        d.expect(pattern(markers.ATLAS_STORIES_ENTERED, name="Greece")),
        d.expect(_row_in_focus(first.text)),
    ):
        d.key("Return")
    # Left and Right are nobody's in the list: the ring stays where it is.
    d.key("Left", "Right")
    d.key_then_wait(_row_in_focus(second.text), "Down")
    assert d.match_count(_row_in_focus(first.text)) == 1

    with (
        d.expect(pattern(markers.ATLAS_STORY_OPENING, title=second.title.name, place="Greece")),
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=second.title.name, previous="Atlas")),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == second.title.name

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.ATLAS)),
        d.expect(markers.ATLAS_OPENED),
        d.expect(pattern(markers.ATLAS_RESUMED, name="Europe", place="Greece")),
        d.expect(pattern(markers.ATLAS_MAP_SHOWN, name="Europe")),
        d.expect(_focus_on(greece)),
        d.expect(_row_in_focus(second.text)),
        d.expect(ATLAS_ENTERED),
    ):
        d.go_back()
    assert d.match_count(THE_WORLD_SHOWN) == 1  # the first open's: not on the way back

    # The keys are where they were: Up is the row above.
    d.key_then_wait(_row_in_focus(first.text), "Up")
    d.key_then_wait(pattern(markers.ATLAS_STORIES_LEFT, name="Greece"), "Escape")
    with (
        d.expect(pattern(markers.ATLAS_REGION_LEFT, name="Europe")),
        d.expect(THE_WORLD_SHOWN),
        d.expect(_focus_on(EUROPE)),
    ):
        d.key("Escape")
    _close_by_the_bar(d)
    assert d.current_node() == nodes.ATLAS

    with d.expect(THE_WORLD_SHOWN), d.expect(_focus_on(NORTH_AMERICA)), d.expect(ATLAS_ENTERED):
        d.key("Return")
    assert d.match_count(RESUMED) == 1
    _close_by_the_bar(d)


def test_a_story_in_no_volume_gets_the_notice_and_the_atlas_opens_on_it_again(
    boot: AppBoot,
) -> None:
    """Return on a story in no Fantagraphics volume gives the volume notice.

    The atlas pins every story set in a place, and the tree lists only those in a
    volume: going to one of the others ended the app. The atlas has closed for the
    story by then, so it opens next on that row.
    """
    switzerland = _pin("Switzerland")
    (story,) = place_shown(switzerland, PINS).stories
    assert get_fanta_info(story.title) is None, "the story is in a volume now: pick another"
    d = _open_the_atlas_from_its_node(boot)
    model = AtlasCursor(PINS)
    _go_into(d, model, EUROPE)
    _move_to(d, model, switzerland)
    with (
        d.expect(pattern(markers.ATLAS_STORIES_ENTERED, name="Switzerland")),
        d.expect(_row_in_focus(story.text)),
    ):
        d.key("Return")

    opened = pattern(markers.MESSAGE_POPUP_OPENED, title=VOLUME_NOT_AVAILABLE)
    with (
        d.expect(pattern(markers.ATLAS_STORY_OPENING, title=story.title.name, place="Switzerland")),
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(opened),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.ATLAS
    d.key_then_wait(pattern(markers.MESSAGE_POPUP_CLOSED, title=VOLUME_NOT_AVAILABLE), "Escape")

    with (
        d.expect(markers.ATLAS_OPENED),
        d.expect(pattern(markers.ATLAS_RESUMED, name="Europe", place="Switzerland")),
        d.expect(_row_in_focus(story.text)),
        d.expect(ATLAS_ENTERED),
    ):
        d.key("Return")
    d.key_then_wait(pattern(markers.ATLAS_STORIES_LEFT, name="Switzerland"), "Escape")
    with d.expect(pattern(markers.ATLAS_REGION_LEFT, name="Europe")), d.expect(THE_WORLD_SHOWN):
        d.key("Escape")
    _close_by_the_bar(d)
    assert d.match_count(opened) == 1


def test_a_long_list_of_stories_scrolls_to_keep_the_ring_in_view(boot: AppBoot) -> None:
    """Duckburg has more stories than the page under the map has rows for."""
    duckburg = _pin("Duckburg")
    stories = place_shown(duckburg, PINS).stories
    d = _open_the_atlas_from_its_node(boot)
    model = AtlasCursor(PINS)
    _go_into(d, model, NORTH_AMERICA)
    _move_to(d, model, duckburg)

    with (
        d.expect(pattern(markers.ATLAS_STORIES_ENTERED, name="Duckburg")),
        d.expect(_row_in_focus(stories[0].text)),
    ):
        d.key("Return")
    for story in stories[1:]:
        d.key_then_wait(_row_in_focus(story.text), "Down")
    d.settle()
    _, shown = taps.targets(d)
    last = taps.find(shown, kind="AtlasStoryRow", text=stories[-1].text)
    assert last.whole, f"the last story's row is cut off: {last.describe()}"

    # Down at the foot of the list goes nowhere, and Up at its head neither.
    d.key("Down")
    for story in reversed(stories[:-1]):
        d.key_then_wait(_row_in_focus(story.text), "Up")
    d.key("Up")
    d.settle()
    assert d.match_count(_row_in_focus(stories[-1].text)) == 1
    _, shown = taps.targets(d)
    first = taps.find(shown, kind="AtlasStoryRow", text=stories[0].text)
    assert first.whole, f"the first story's row is cut off: {first.describe()}"

    d.key_then_wait(pattern(markers.ATLAS_STORIES_LEFT, name="Duckburg"), "Escape")
    d.key_then_wait(pattern(markers.ATLAS_REGION_LEFT, name="North America"), "Escape")
    _close_by_the_bar(d)


def test_taps_go_into_a_region_onto_a_pin_and_open_a_story_at_its_marked_page(
    boot: AppBoot,
) -> None:
    """A tap on a region's name, a pin and a story's row; Back and Close on the bar.

    The story is one with a page marked for the place: its title view offers that page.
    """
    timbuktu = _pin("Timbuktu")
    story = next(
        line for line in place_shown(timbuktu, PINS).stories if line.title is Titles.CANDY_KID_THE
    )
    (page,) = story.pages
    d = _open_the_atlas_from_its_node(boot)

    # Back has nothing to go back out of on the world: a tap on it does nothing.
    taps.tap(d, text="Back")
    with (
        d.expect(pattern(markers.ATLAS_REGION_ENTERED, name="Africa")),
        d.expect(pattern(markers.ATLAS_MAP_SHOWN, name="Africa")),
    ):
        taps.tap(d, kind="AtlasMapWidget", text="Africa")
    d.settle()
    with d.expect(_focus_on(timbuktu)):
        taps.tap(d, kind="AtlasMapWidget", text="Timbuktu")
    d.settle()

    with (
        d.expect(pattern(markers.ATLAS_STORY_OPENING, title=story.title.name, place="Timbuktu")),
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=story.title.name, previous="Atlas")),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=page)),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kind="AtlasStoryRow", text=story.text)
    assert d.match_count(pattern(markers.ATLAS_STORIES_ENTERED)) == 0

    # A tap leaves the keys with the tree, so Go Back needs no Escape first. And it
    # put no key on the story's row: the atlas is back on the pin, with no row ringed.
    with (
        d.expect(pattern(markers.ATLAS_RESUMED, name="Africa", place="Timbuktu")),
        d.expect(pattern(markers.ATLAS_MAP_SHOWN, name="Africa")),
        d.expect(_focus_on(timbuktu)),
        d.expect(ATLAS_ENTERED),
    ):
        d.go_back()
    d.settle()
    assert d.match_count(_row_in_focus(story.text)) == 0
    # The keys are on the pin: Return goes into its stories, at the first.
    first, *_ = place_shown(timbuktu, PINS).stories
    assert first.text != story.text
    with (
        d.expect(pattern(markers.ATLAS_STORIES_ENTERED, name="Timbuktu")),
        d.expect(_row_in_focus(first.text)),
    ):
        d.key("Return")

    # Back goes out a step at a time, as Escape does, but never onto the bar.
    taps.tap_then_wait(d, pattern(markers.ATLAS_STORIES_LEFT, name="Timbuktu"), text="Back")
    with (
        d.expect(pattern(markers.ATLAS_REGION_LEFT, name="Africa")),
        d.expect(THE_WORLD_SHOWN),
        d.expect(_focus_on(AFRICA)),
    ):
        taps.tap(d, text="Back")
    d.settle()
    taps.tap(d, text="Back")
    d.settle()
    assert d.match_count(pattern(markers.ATLAS_REGION_LEFT)) == 1
    assert not d.in_menu_mode()

    # A lone pin of the world takes a tap as a region's pin does.
    atlantis = _pin("Atlantis")
    with d.expect(_focus_on(atlantis)):
        taps.tap(d, kind="AtlasMapWidget", text="Atlantis")
    with d.expect(markers.ATLAS_CLOSING), d.expect(MAIN_FROM_ATLAS), d.expect(MAIN_ENTERED):
        taps.tap(d, text="Close")


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_a_tap_anywhere_within_a_region_of_the_world_goes_into_the_region(
    boot: AppBoot, layout: str
) -> None:
    """Not on the region's name: on a spot within it that the app names, a place's dot.

    Off the Earth, that is the moon in the corner of the map. Every region in turn, and
    the bar's Back out of each to the world again.
    """
    d = _open_the_atlas_from_its_node(boot, ini={"main_screen_layout": layout})
    d.settle()
    for region in REGIONS:
        # The spot is not the name's: a tap on the name was a way in already.
        _, shown = taps.targets(d)
        name = taps.find(shown, kind="AtlasMapWidget", text=region.name)
        spot = taps.find(shown, kind="AtlasMapWidget", text=within(region))
        across, down = spot.center
        assert not (
            name.left <= across <= name.left + name.width
            and name.top <= down <= name.top + name.height
        ), (region.name, spot.describe(), name.describe())

        held = len(pins_in(region, PINS))
        with (
            d.expect(pattern(markers.ATLAS_REGION_ENTERED, name=region.name)),
            d.expect(pattern(markers.ATLAS_MAP_SHOWN, name=region.name, pins=held, dots=0)),
        ):
            taps.tap(d, kind="AtlasMapWidget", text=within(region))
        d.settle()
        with (
            d.expect(pattern(markers.ATLAS_REGION_LEFT, name=region.name)),
            d.expect(THE_WORLD_SHOWN),
            d.expect(_focus_on(region)),
        ):
            taps.tap(d, text="Back")
        d.settle()
    assert d.match_count(pattern(markers.ATLAS_REGION_ENTERED)) == len(REGIONS)
    _close_by_the_bar(d)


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

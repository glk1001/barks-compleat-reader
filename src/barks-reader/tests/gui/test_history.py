"""The reading history screen, on the canned six-event, three-title history."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from barks_gui import nodes
from barks_gui.logs import last_field
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

CANNED_EVENTS = 6
CANNED_TITLES = 3
NEWEST_EVENT_ID = "a0000000000000000000000000000006"
CLEAR_TITLE = "Clear Reading History"


def _events(boot: AppBoot) -> list[dict[str, str]]:
    return json.loads((boot.scratch / "barks-reader-history.json").read_text(encoding="utf-8"))[
        "events"
    ]


def _enter(boot: AppBoot) -> Driver:
    d = boot(nodes.HISTORY)
    d.wait_for(pattern(markers.HISTORY_BUILT_VIEW, view="journal", rows=CANNED_EVENTS))
    d.key_then_wait(markers.HISTORY_ENTERED_NAV, "Right")
    return d


def _to_bar(d: Driver) -> None:
    """Up from the first row lands on the bar, on the tab of the view showing."""
    d.move_focus("Up")


def test_journal_builds_at_boot_and_the_titles_tab_rebuilds(boot: AppBoot) -> None:
    d = _enter(boot)
    _to_bar(d)
    d.move_focus("Right")  # Journal -> Titles
    with (
        d.expect(pattern(markers.HISTORY_SELECTED_VIEW, view="titles")),
        d.expect(pattern(markers.HISTORY_BUILT_VIEW, view="titles", rows=CANNED_TITLES)),
    ):
        d.key("Return")
    d.move_focus("Left")  # back to Journal, already built: mounted from the cache
    with d.expect(pattern(markers.HISTORY_MOUNTED_CACHED_VIEW, view="journal", rows=CANNED_EVENTS)):
        d.key("Return")


def test_return_on_a_row_goes_to_its_title(boot: AppBoot) -> None:
    """The first row is the newest event; Return goes to its title and selects it."""
    d = _enter(boot)
    newest = next(e for e in _events(boot) if e["id"] == NEWEST_EVENT_ID)
    with (
        d.expect(pattern(markers.GOTO_TITLE)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        # The row names the page that reading reached: the title view offers it.
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=newest["last_display_page"])),
    ):
        d.key("Return")
    assert newest["title"] == nodes.GHOST_OF_THE_GROTTO_TITLE, "the canned history moved"
    assert last_field(d, markers.GOTO_TITLE, "name") == nodes.GHOST_OF_THE_GROTTO[0]
    assert d.current_node() == nodes.GHOST_OF_THE_GROTTO[0]


def test_a_rows_page_keeps_the_page_last_read_a_step_away(boot: AppBoot) -> None:
    """The row names page 29; the story was left on 5 since: Right on the page row offers it."""
    last_read: nodes.Cue = {
        "page_index": 10,
        "display_page_num": "5",
        "page_type": "BODY",
        "last_body_page": "32",
    }
    d = boot(nodes.HISTORY, cues={nodes.LOST_IN_THE_ANDES_TITLE: last_read})
    d.wait_for(pattern(markers.HISTORY_BUILT_VIEW, view="journal", rows=CANNED_EVENTS))
    d.key_then_wait(markers.HISTORY_ENTERED_NAV, "Right")
    newest_first = [e["title"] for e in reversed(_events(boot))]
    d.move_focus(*["Down"] * newest_first.index(nodes.LOST_IN_THE_ANDES_TITLE))
    with (
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page="29", text="Goto page 29 (2 of 2):")),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
    ):
        d.key("Return")
    d.wait_title_fade()
    d.move_focus("Up")  # from the portal to the goto-page row
    d.key_then_wait(pattern(markers.GOTO_PAGE_STEPPED, page="5", index=1, count=2), "Right")


def test_delete_removes_the_focused_event(boot: AppBoot) -> None:
    """Delete on a journal row removes that event, with no confirmation, and persists."""
    d = _enter(boot)
    before = [e["id"] for e in _events(boot)]
    d.key_then_wait(
        pattern(markers.HISTORY_DELETED_EVENT, event_id=NEWEST_EVENT_ID),
        "Delete",  # desktop key: a row's delete is its button or Delete; the remote has neither
    )
    remaining = _events(boot)  # the marker is logged after the file is written
    assert len(remaining) == CANNED_EVENTS - 1
    assert [e["id"] for e in remaining] == [i for i in before if i != NEWEST_EVENT_ID], (
        "only the focused event goes, and the rest keep their order"
    )


def test_clear_asks_first_and_then_empties_the_history(boot: AppBoot) -> None:
    d = _enter(boot)
    _to_bar(d)
    d.move_focus("Right", "Right")  # Journal -> Titles -> Clear
    d.key_then_wait(pattern(markers.CONFIRM_POPUP_OPENED, title=CLEAR_TITLE), "Return")
    # Closed too, so the popup opened next is not opened over this one's fade.
    with (
        d.expect(pattern(markers.CONFIRM_POPUP_CANCELLED, title=CLEAR_TITLE)),
        d.expect(pattern(markers.CONFIRM_POPUP_CLOSED, title=CLEAR_TITLE)),
    ):
        d.key("Escape")
    assert len(_events(boot)) == CANNED_EVENTS, "cancel must not clear"
    d.key_then_wait(pattern(markers.CONFIRM_POPUP_OPENED, title=CLEAR_TITLE), "Return")
    with (
        d.expect(pattern(markers.CONFIRM_POPUP_CONFIRMED, title=CLEAR_TITLE)),
        d.expect(markers.HISTORY_CLEARED),
        d.expect(pattern(markers.HISTORY_BUILT_VIEW, view="journal", rows=0)),
    ):
        d.key("Return")
    d.settle()
    assert _events(boot) == []


def test_left_on_a_row_asks_and_return_deletes_it(boot: AppBoot) -> None:
    """A row's delete by remote: Left asks, with Delete focused, and Return removes the event."""
    d = _enter(boot)
    d.key_then_wait(pattern(markers.CONFIRM_POPUP_OPENED), "Left")
    d.key_then_wait(pattern(markers.HISTORY_DELETED_EVENT, event_id=NEWEST_EVENT_ID), "Return")
    assert len(_events(boot)) == CANNED_EVENTS - 1

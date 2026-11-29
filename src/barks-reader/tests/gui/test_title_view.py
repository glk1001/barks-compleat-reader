"""The bottom title view: its keyboard ring, the overrides row and the goto-page row.

The ring runs eye, wiki chip, overrides row, goto-page row, read portal, top to
bottom, and the middle three appear only when they have something to show.
Return from the tree enters at the portal; Up climbs; Escape or Left goes back to the tree.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from barks_gui import nodes
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot

ANDES_WITH_CUE = {nodes.LOST_IN_THE_ANDES_TITLE: nodes.LOST_IN_THE_ANDES_CUE}


def test_return_enters_at_the_portal_and_escape_leaves(boot: AppBoot) -> None:
    d = boot(nodes.GHOST_OF_THE_GROTTO, cues=nodes.NO_CUES)
    d.focus_portal()
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")


def test_left_leaves_as_escape_does_and_right_comes_back(boot: AppBoot) -> None:
    """Right from the tree moves onto the title view, so Left there moves back."""
    d = boot(nodes.GHOST_OF_THE_GROTTO, cues=nodes.NO_CUES)
    d.focus_portal()
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Left")
    d.key_then_wait(markers.ENTERED_BOTTOM_FOCUS, "Right")
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Left")


def test_overrides_row_toggles(boot: AppBoot) -> None:
    """On a story with an override, the overrides checkbox sits above the goto-page row.

    The row exists only when the comics come from the Fantagraphics volumes: a
    prebuilt comic has its override baked in, and the coordinator hides the row
    (navigation_coordinator._set_use_overrides_checkbox). No cue, but the story is
    under the censored-but-fixed tag, whose page 13 the goto-page row offers between
    the portal and it.
    """
    d = boot(nodes.THE_FIREBUG, cues=nodes.NO_CUES, ini={"use_prebuilt_comics": "0"})
    d.focus_portal()
    d.move_focus("Up", "Up")
    d.key_then_wait(pattern(markers.USE_OVERRIDES_CHANGED, value=False), "Return")
    d.key_then_wait(pattern(markers.USE_OVERRIDES_CHANGED, value=True), "Return")


def test_a_cued_story_opens_at_its_cued_page(boot: AppBoot) -> None:
    """With the goto-page row ticked, the reader opens on the cue, not the front."""
    d = boot(nodes.LOST_IN_THE_ANDES, cues=ANDES_WITH_CUE)
    d.open_selected_story()
    d.wait_for(pattern(markers.SHOWED_PAGE, index=nodes.LOST_IN_THE_ANDES_PAGE))
    d.close_reader()


def test_unchecking_the_goto_page_row_opens_at_the_front(boot: AppBoot) -> None:
    """Up from the portal is the goto-page row; unchecked, the story opens at the front."""
    d = boot(nodes.LOST_IN_THE_ANDES, cues=ANDES_WITH_CUE)
    d.focus_portal()
    d.move_focus("Up")  # the goto-page row sits right above the portal
    d.key_then_wait(pattern(markers.GOTO_PAGE_CHECKBOX_TOGGLED, value=False), "Return")
    d.move_focus("Down")  # back to the portal
    d.key_then_wait(pattern(markers.ALL_IMAGES_LOADED), "Return", timeout=30)
    d.wait_for(pattern(markers.SHOWED_PAGE))
    assert d.current_page() < nodes.LOST_IN_THE_ANDES_PAGE
    d.close_reader()


def test_a_story_restored_under_a_tag_steps_through_the_tags_pages(boot: AppBoot) -> None:
    """Booted onto a story under a tag, the goto-page row offers the tag's pages.

    The restore renders the story without a click, as the arrow keys do; the row
    must still know the tag, not fall back to the (here, absent) last-read page.
    """
    d = boot(nodes.LOST_IN_THE_ANDES_UNDER_AWFULTONIANS, cues=nodes.NO_CUES)
    d.focus_portal()
    d.move_focus("Up")  # the goto-page row sits right above the portal
    d.key_then_wait(pattern(markers.GOTO_PAGE_STEPPED, page="26", index=2, count=3), "Right")


def test_a_run_of_a_tags_pages_reads_as_one_on_the_goto_page_row(boot: AppBoot) -> None:
    """Each run of the tag's pages is one stop, and the row names the whole run.

    Awfultonians tags Lost in the Andes on 19-24, 26-29 and 31: the row reads
    "Goto pages 19-24", steps to "Goto pages 26-29", then to the lone page 31.
    """
    d = boot(nodes.LOST_IN_THE_ANDES_UNDER_AWFULTONIANS, cues=nodes.NO_CUES)
    offered = pattern(markers.GOTO_PAGE_OFFERED, page="19", text="Goto pages 19-24 (1 of 3):")
    assert d.match_count(offered) >= 1
    d.focus_portal()
    d.move_focus("Up")  # the goto-page row sits right above the portal
    for page, index, text in (
        ("26", 2, "Goto pages 26-29 (2 of 3):"),
        ("31", 3, "Goto page 31 (3 of 3):"),
    ):
        stepped = pattern(markers.GOTO_PAGE_STEPPED, page=page, index=index, count=3, text=text)
        d.key_then_wait(stepped, "Right")


def test_a_story_under_a_tag_split_into_parts_offers_the_parts_page(boot: AppBoot) -> None:
    """Gyro Gearloose tags no page itself; its part "Gyro not in GG" does, and it shows."""
    d = boot(nodes.GLADSTONES_STORY_UNDER_GYRO, cues=nodes.NO_CUES)
    page = nodes.GLADSTONES_STORY_GYRO_PAGE
    offered = pattern(markers.GOTO_PAGE_OFFERED, page=page, text=f"Goto page {page}:")
    assert d.match_count(offered) >= 1


def test_a_story_restored_under_a_tags_year_group_offers_the_tags_page(boot: AppBoot) -> None:
    """A tag split into year groups still hands its page to a story in one of them."""
    d = boot(nodes.LOST_IN_THE_ANDES_UNDER_SPLASH, cues=nodes.NO_CUES)
    d.focus_portal()
    offered = pattern(markers.GOTO_PAGE_OFFERED, page=nodes.LOST_IN_THE_ANDES_SPLASH_PAGE)
    assert d.match_count(offered) >= 1


def test_the_fade_is_logged_from_start_to_finish(boot: AppBoot) -> None:
    """Both ends of the random-length fade are logged, so nothing waits on the clock."""
    d = boot(nodes.GHOST_OF_THE_GROTTO, cues=nodes.NO_CUES)
    d.wait_title_fade()
    assert d.match_count(pattern(markers.TITLE_FADE_STARTED, duration=re.compile(r"[\d.]+"))) >= 1
    assert d.match_count(markers.TITLE_FADE_FINISHED) >= 1


def test_up_from_a_title_onto_its_open_tag_shows_the_tags_view(boot: AppBoot) -> None:
    """The keys only move, yet an open tag arrived on shows its view, as booting on it does."""
    d = boot(nodes.GLADSTONES_STORY_UNDER_GYRO, cues=nodes.NO_CUES)
    tag = nodes.GLADSTONES_STORY_UNDER_GYRO[1]
    with d.expect(pattern(markers.UPDATING_BACKGROUND_VIEW_STATE, state="ON_TAG_NODE")):
        d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=tag), "Up")

"""The index screens: main, speech-bubble (with its prefix bar), and the entity indexes."""

from __future__ import annotations

import re
import string
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.entity_types import EntityType
from barks_gui import expected, harness, memory, nodes, taps
from barks_gui.logs import last_field
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern
from barks_reader.core.nav_focus import logged_text

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

# Down from the first item to a title on the A page ("Adventure Down Under"): above it
# is only "abduction stories", a tag, which would open rather than go to a title.
ITEMS_DOWN = 1
INDEX_LETTERS = 3
LETTERS = 26
EMPTY_LETTER = pattern(markers.INDEX_LETTER_EMPTY)
POPULATED_OR_EMPTY = f"{pattern(markers.INDEX_LETTER_POPULATED)}|{EMPTY_LETTER}"
ITEM_PRESSED = pattern(markers.INDEX_ITEM_PRESSED)
BACKGROUND_SHOWN = pattern(markers.INDEX_BACKGROUND_SHOWN)


def _letter(letter: str) -> str:
    return pattern(markers.INDEX_LETTER_POPULATED, letter=letter)


def _letters_shown(d: Driver) -> list[str]:
    """Every letter the index showed, populated or empty, in the order it did."""
    return re.findall(
        r"Populated index page for letter '([A-Z])'",
        d.log_path.read_text(encoding="utf-8", errors="replace"),
    )


def _item_display_text(d: Driver) -> str:
    """Return the display text of the item last pressed (the app logs the whole IndexItem)."""
    item = last_field(d, markers.INDEX_ITEM_PRESSED, "item")
    found = re.search(r"display_text='([^']*)'", item)
    assert found, item
    return found[1]


def test_main_index_builds_and_opens_an_item(boot: AppBoot) -> None:
    """Booting onto Main Index builds it and shows 'A'; Right enters items, Enter presses one."""
    d = boot(nodes.MAIN_INDEX)
    d.wait_for(pattern(markers.INDEX_BUILD_COMPLETE))
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")  # index nodes take focus straight in
    d.move_focus("Right")  # alphabet panel -> items
    d.move_focus(*["Down"] * ITEMS_DOWN)
    with d.expect(pattern(markers.GOTO_TITLE)), d.expect(pattern(markers.NEW_SELECTED_NODE)):
        d.key_then_wait(ITEM_PRESSED, "Return")
    # An item under 'A' is a title starting with A, and pressing it selects that title.
    assert _item_display_text(d).upper().startswith("A")
    assert d.current_node() == last_field(d, markers.GOTO_TITLE, "name")
    assert expected.is_title(d.current_node())


@pytest.mark.parametrize(
    "index_node",
    [nodes.MAIN_INDEX, nodes.SPEECH_INDEX, nodes.NAMES_INDEX, nodes.LOCATIONS_INDEX],
    ids=["main", "speech", "names", "locations"],
)
def test_change_pics_changes_the_background_of_an_index(
    boot: AppBoot, index_node: list[str]
) -> None:
    """An index picks its own background, so the bar's Change Pics must reach it too."""
    d = boot(index_node)
    d.wait_for(BACKGROUND_SHOWN)
    # The rotation shows a new background every few seconds unasked, so a new image
    # alone proves nothing: the press must be what asked for the one that follows.
    with d.expect(markers.INDEX_BACKGROUND_CHANGE_ASKED):
        d.main_menu_button("change_pics")
    # Nor does one shown while the bar was walked to the button: only an image shown
    # after the request counts, however long after (a slow machine takes its time).
    lines = d.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    asked = max(i for i, s in enumerate(lines) if markers.INDEX_BACKGROUND_CHANGE_ASKED in s)
    shown_before = sum(1 for line in lines[:asked] if re.search(BACKGROUND_SHOWN, line))
    d.await_new(BACKGROUND_SHOWN, timeout=15, before=shown_before)


def test_main_index_letters_repopulate(boot: AppBoot) -> None:
    d = boot(nodes.MAIN_INDEX)
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.key_then_wait(_letter("B"), "Down")
    d.key_then_wait(_letter("C"), "Down")
    assert _letters_shown(d) == ["A", "B", "C"]


def test_speech_index_letters_repopulate(boot: AppBoot) -> None:
    """Indexes > Speech Bubble Index opens, and each Down repopulates the grid."""
    d = boot(nodes.SPEECH_INDEX)
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    for _ in range(INDEX_LETTERS):
        d.key_then_wait(POPULATED_OR_EMPTY, "Down")
    assert _letters_shown(d) == list(string.ascii_uppercase[: INDEX_LETTERS + 1])


def test_a_letter_with_no_items_says_so(boot: AppBoot) -> None:
    """Walking the alphabet finds a letter with nothing under it, logged as such; Right stays."""
    d = boot(nodes.MAIN_INDEX)
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    for _ in range(LETTERS):
        d.key_then_wait(POPULATED_OR_EMPTY, "Down")
        if d.match_count(EMPTY_LETTER):
            shown = _letters_shown(d)
            assert shown == list(string.ascii_uppercase[: len(shown)]), "Down walks the alphabet"
            assert last_field(d, markers.INDEX_LETTER_EMPTY, "letter") == shown[-1]
            # Right has no item to go to (the row saying so is none): the letters keep
            # the keys, and Down goes on to the next.
            d.key("Right")
            d.key_then_wait(POPULATED_OR_EMPTY, "Down")
            assert len(_letters_shown(d)) == len(shown) + 1
            return
    msg = "every letter of the main index has items"
    raise AssertionError(msg)


def _assert_speech_buttons_keep_to_their_rows(d: Driver) -> None:
    """Each speech button on show is no taller than the title row it is beside.

    Taller, it runs over into the next row, and a tap there shows the wrong story's bubbles.
    """
    _, shown = taps.targets(d)
    rows = {t.top: t for t in shown if t.kind == "IndexTitleItemButton" and t.whole}
    buttons = [t for t in shown if t.kind == "TitleShowSpeechButton" and t.whole]
    assert buttons, "no speech button is on show"
    for button in buttons:
        row = rows.get(button.top)
        assert row is not None, f"no title row starts level with the speech button at {button}"
        assert button.height == row.height, (button, row)


def test_speech_index_prefix_bar_and_bubbles(boot: AppBoot) -> None:
    """Right from the letters is the prefix bar; Enter picks a prefix, a term, then bubbles.

    Escape closes the bubbles; Return on one opens its story's comic at its page.
    """
    d = boot(nodes.SPEECH_INDEX)
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.move_focus("Right")  # alphabet -> prefix bar
    # Return selects the prefix and, a frame later, lands focus in its items.
    with d.expect(pattern(markers.INDEX_PREFIX_PRESSED)), d.expect(d.FOCUS_MOVED):
        d.key("Return")
    # Return expands the term's titles and re-lands focus once they are in.
    with d.expect(pattern(markers.INDEX_TERM_HANDLED)), d.expect(d.FOCUS_MOVED):
        d.key("Return")
    # The term pressed is the item pressed, and it falls under the prefix picked.
    prefix = last_field(d, markers.INDEX_PREFIX_PRESSED, "prefix")
    term = last_field(d, markers.INDEX_TERM_HANDLED, "term")
    assert term == _item_display_text(d)
    assert term.lower().startswith(prefix[0].lower()), (prefix, term)
    d.move_focus("Down")  # first title under the term
    _assert_speech_buttons_keep_to_their_rows(d)
    d.move_focus("Right")  # its speech button
    d.key_then_wait(pattern(markers.SHOW_BUBBLES_FOR_INDEX_TERMS), "Return")
    d.key_then_wait(markers.BUBBLES_POPUP_DISMISSED, "Escape")

    with d.expect(markers.BUBBLES_POPUP_OPENED), d.expect(d.FOCUS_MOVED):
        d.key("Return")
    with (
        d.expect(pattern(markers.TITLE_FROM_BUBBLE_BROWSER)),
        d.expect(d.ENTERED_AT_PORTAL),
        d.expect(d.ALL_IMAGES_LOADED, timeout=30),
    ):
        d.key("Return")
    title = last_field(d, markers.TITLE_FROM_BUBBLE_BROWSER, "title")
    page = last_field(d, markers.TITLE_FROM_BUBBLE_BROWSER, "page")
    two_up = harness.booted_two_up(boot.scratch)
    assert d.current_page() == expected.page_index_shown(title, page, two_up=two_up)
    d.close_reader()
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # the title view had the keys
    d.go_back_then_wait(markers.INDEX_ENTERED_NAV)  # back on the index, on the story's row


def test_names_and_locations_indexes_open_items(boot: AppBoot) -> None:
    """The entity indexes share the base index's letters and items."""
    d = boot(nodes.NAMES_INDEX)
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.key_then_wait(POPULATED_OR_EMPTY, "Down")
    d.move_focus("Right")
    d.key_then_wait(ITEM_PRESSED, "Return")
    assert _item_display_text(d), "an entity item names its entity"
    # Over to Locations through the tree. In the items panel Escape only goes back
    # to the letters; the second Escape leaves the index, and Down is the sibling.
    d.move_focus("Escape")
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Locations"), "Down")
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.key_then_wait(POPULATED_OR_EMPTY, "Down")


TAG_GROUP = "Africa"
MAX_ITEM_STEPS = 80


def _down_to_item(d: Driver, text: str) -> None:
    """Step Down the index items until the focus is on the row showing `text`.

    A focus line cuts a long text short (`logged_text`): a row is looked for as logged.
    """
    logged = logged_text(text)
    for _ in range(MAX_ITEM_STEPS):
        if f'"{logged}"' in d.last_line(d.FOCUS_MOVED):
            return
        d.move_focus("Down")
    msg = f"no index row {text!r} within {MAX_ITEM_STEPS} steps"
    raise AssertionError(msg)


def test_a_tag_group_opens_its_tags_a_tag_its_titles_and_a_title_goes_there(
    boot: AppBoot,
) -> None:
    """Return on a group lists its tags beneath it; on a tag, its titles; on a title, goes."""
    d = boot(nodes.MAIN_INDEX)
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.move_focus("Right")  # alphabet panel -> items
    _down_to_item(d, TAG_GROUP)
    group_opened = pattern(markers.INDEX_SUB_ITEMS_ADDED, name=TAG_GROUP.upper())
    # Opening moves the focus onto the first member as the members go in.
    with (
        d.expect(pattern(markers.INDEX_HANDLING_TAG_GROUP, name=TAG_GROUP.upper())),
        d.expect(d.FOCUS_MOVED),
    ):
        d.key_then_wait(group_opened, "Return")
    tags = int(last_field(d, markers.INDEX_SUB_ITEMS_ADDED, "count"))
    assert tags >= 1, f"{TAG_GROUP} listed no tags"
    assert f'"{TAG_GROUP}"' not in d.last_line(d.FOCUS_MOVED), "the focus stayed on the group"

    # Return on the group's first tag.
    with d.expect(pattern(markers.INDEX_HANDLING_TAG)), d.expect(d.FOCUS_MOVED):
        d.key_then_wait(pattern(markers.INDEX_SUB_ITEMS_ADDED), "Return")
    assert int(last_field(d, markers.INDEX_SUB_ITEMS_ADDED, "count")) >= 1

    # Return on the tag's first title.
    with d.expect(pattern(markers.GOTO_TITLE)), d.expect(pattern(markers.NEW_SELECTED_NODE)):
        d.key_then_wait(ITEM_PRESSED, "Return")
    assert expected.is_title(d.current_node())


# The first name on the Names index's D page, in one story, on several of its pages (which
# ones is the index's to say: a rebuild added page 22 to 1, 5, 10 and 32).
NAME_TERM = "Dagga"
NAME_STORY = "Donald Duck and the Mummy's Ring"


def test_a_names_index_title_offers_every_page_its_row_lists(boot: AppBoot) -> None:
    """A term's title row hands on all its pages, not just the first: Right steps to the next."""
    pages = expected.entity_story_pages(EntityType.PERSON, NAME_TERM, NAME_STORY)
    assert len(pages) > 1, f"{NAME_TERM!r} is on one page of {NAME_STORY!r}: {pages}"
    d = boot(nodes.NAMES_INDEX, cues={NAME_STORY: None})
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    for letter in "BCD":
        d.key_then_wait(_letter(letter), "Down")
    d.move_focus("Right")  # the letters -> the first item, the term
    # Return lists the term's titles beneath it and lands the focus on the first.
    with d.expect(pattern(markers.INDEX_TERM_HANDLED, term=NAME_TERM)), d.expect(d.FOCUS_MOVED):
        d.key("Return")
    assert f'"{NAME_STORY},' in d.last_line(d.FOCUS_MOVED), "the focus is not on the story"

    count = len(pages)
    first = pattern(
        markers.GOTO_PAGE_OFFERED,
        page=pages[0],
        active=True,
        text=f"Goto page {pages[0]} (1 of {count}):",
    )
    with d.expect(first), d.expect(d.ENTERED_AT_PORTAL):
        d.key("Return")
    d.move_focus("Up")  # from the portal to the goto-page row
    second = pattern(
        markers.GOTO_PAGE_STEPPED,
        page=pages[1],
        index=2,
        count=count,
        text=f"Goto page {pages[1]} (2 of {count}):",
    )
    d.key_then_wait(second, "Right")


# Below the minimum window, so the app raises the window to it: a 1080-tall screen's
# window (`minimum_window_size`), or the screen's largest when that is shorter. That is
# short enough that a letter page is taller than its view on any screen. So the window
# comes up at that minimum, not 800 high.
SHORT_WINDOW_HEIGHT = "800"

# A cross-reference on the D page whose target entry is on the M page.
SEE_ROW = "De Spell. [i]See[/i] Magica De Spell"


def test_a_cross_reference_shows_its_targets_page_and_opens_it(boot: AppBoot) -> None:
    """Return on "De Spell. See Magica De Spell" shows M, with Magica's titles opened."""
    d = boot(nodes.MAIN_INDEX)
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    for letter in "BCD":
        d.key_then_wait(_letter(letter), "Down")
    d.move_focus("Right")  # alphabet panel -> items
    _down_to_item(d, SEE_ROW)
    followed = pattern(markers.INDEX_SEE_FOLLOWED, name="De Spell", see="Magica De Spell")
    opened = pattern(markers.INDEX_SUB_ITEMS_ADDED, name=Tags.MAGICA_DE_SPELL.name)
    with d.expect(followed), d.expect(_letter("M")):
        d.key_then_wait(opened, "Return")
    assert int(last_field(d, markers.INDEX_SUB_ITEMS_ADDED, "count")) >= 1


@pytest.mark.parametrize(
    ("letter", "see_row", "heading"),
    [
        ("P", "Pete. [i]See[/i] Black Pete", "Black Pete"),
        ("H", "Helper. [i]See[/i] Little Helper", "Little Helper"),
        ("Z", "Zombie. [i]See[/i] Bombie the Zombie", "Bombie the Zombie"),
        # A row longer than a focus line logs whole, to a page that fits the view.
        (
            "S",
            "Scrooge. [i]See[/i] Uncle Scrooge: outside the Uncle Scrooge series",
            "Uncle Scrooge: outside the Uncle Scrooge series",
        ),
    ],
)
def test_a_cross_reference_to_another_page_opens_its_target_in_view(
    boot: AppBoot, letter: str, see_row: str, heading: str
) -> None:
    """The target's heading and the first title under it, where the focus lands, both show.

    The target's page is taller than the view, and the target well down it: opened in
    the frame the page was built, its heading and first titles ended above the view.
    The window is booted at the minimum, a 1920x1080 screen's window: the default
    screen's taller view hid it.
    """
    d = boot(nodes.MAIN_INDEX, ini={"main_window_height": SHORT_WINDOW_HEIGHT})
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    for ch in string.ascii_uppercase[1 : string.ascii_uppercase.index(letter) + 1]:
        d.key_then_wait(POPULATED_OR_EMPTY, "Down")
        assert ch in _letters_shown(d)
    d.move_focus("Right")  # alphabet panel -> items
    _down_to_item(d, see_row)
    # The focus goes to the target as its page shows, then to its first title as it opens.
    # That second move is logged after the sub-items line, so it is the one to wait for:
    # any focus line is met by the first, and the focus read then is still the heading.
    with d.expect(f"{d.FOCUS_MOVED} IndexTitleItemButton"):
        d.key_then_wait(pattern(markers.INDEX_SUB_ITEMS_ADDED), "Return")
    first_title = _focused(d)
    assert first_title != heading, "the focus is still on the target's heading"
    _, shown = taps.targets(d)  # answered once the rows have settled
    whole = {target.text for target in shown if target.whole}
    assert heading in whole, f"{heading!r} is not wholly in view"
    assert first_title in whole, f"the focused {first_title!r} is not wholly in view"


def _focused(d: Driver) -> str:
    """Return the text of the row the last focus line names."""
    found = re.search(r'Nav focus on \w+ "([^"]*)"\.', d.last_line(d.FOCUS_MOVED))
    return found[1] if found else ""


def test_items_wrap_between_columns_both_ways(boot: AppBoot) -> None:
    """Right, Left, and Up or Down off a column's end cross columns; Left at the edge leaves.

    Up off the second column's top reaches the first's bottom, and Down off that
    bottom wraps back to the second's top.
    """
    d = boot(nodes.MAIN_INDEX)
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.move_focus("Right")  # alphabet panel -> the first item
    first = _focused(d)
    d.move_focus("Right")  # the second column's first item
    second_top = _focused(d)
    assert second_top != first
    d.move_focus("Up")  # off its top: the first column's last item
    first_bottom = _focused(d)
    assert first_bottom not in {first, second_top}
    d.move_focus("Down")  # off that bottom: wraps to the second column's top
    assert _focused(d) == second_top
    d.move_focus("Left")
    assert _focused(d) != second_top
    d.move_focus("Left")  # the first column's left edge: back to the alphabet
    assert _focused(d) == "A"


def test_back_to_the_index_puts_the_focus_on_the_item_left(boot: AppBoot) -> None:
    """Go to a title from the index, Go Back: the focus is back on the item left."""
    d = boot(nodes.MAIN_INDEX)
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.move_focus("Right")
    d.move_focus(*["Down"] * ITEMS_DOWN)
    left_on = _focused(d)
    with d.expect(pattern(markers.GOTO_TITLE)):
        d.key_then_wait(ITEM_PRESSED, "Return")
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # the title view had the focus
    # A keyboard Go Back re-enters the index on the next frame by itself; a Return
    # here would race it, and press the item when it lost.
    with d.expect(markers.INDEX_ENTERED_NAV):
        d.go_back_then_wait(pattern(markers.NEW_SELECTED_NODE, name=nodes.MAIN_INDEX[0]))
    assert _focused(d) == left_on


def test_main_index_round_trips_leave_no_items_behind(boot: AppBoot) -> None:
    """Walk the letters down and back up, again and again: each is rebuilt, none kept."""
    d = boot(nodes.MAIN_INDEX)
    d.wait_for(_letter("A"))
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")

    def round_trip() -> None:
        d.key_then_wait(_letter("B"), "Down")
        d.key_then_wait(_letter("C"), "Down")
        d.key_then_wait(_letter("B"), "Up")
        d.key_then_wait(_letter("A"), "Up")

    memory.assert_round_trips_leave_nothing(d, round_trip)


def test_up_from_the_first_item_goes_to_its_letter(boot: AppBoot) -> None:
    """Up on a page's top item lands on the letter column, in every index alike."""
    d = boot(nodes.MAIN_INDEX)
    d.key_then_wait(markers.INDEX_ENTERED_NAV, "Return")
    d.key_then_wait(f"{d.FOCUS_MOVED} IndexItemButton", "Right")
    d.key_then_wait(f'{d.FOCUS_MOVED} IndexMenuButton "A"', "Up")

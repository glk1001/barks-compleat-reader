"""The search screens: title search and word search, each as a whole round trip."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, harness, memory, nodes, search
from barks_gui.logs import fields_of, last_field, messages
from barks_gui.steps import READ
from barks_reader.core import log_markers as markers
from barks_reader.core.all_search import MAX_TAGS, MAX_TITLES
from barks_reader.core.log_markers import pattern
from gui_driver import Pick

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

TITLE_QUERY = "vacation"
TITLE_RESULT_ROW = 2
TITLE_RESULT = "VACATION_TIME"
TITLE_RESULT_NAME = "Vacation Time"

# An issue's number as far as it is typed: CS 10 and CS 100 to 109.
ISSUE_QUERY = "CS 10"
COVER_RESULT = "COMICS_AND_STORIES_104_COVER"
COVER_RESULT_NAME = "(Comics and Stories #104 Cover)"
COVER_ROW = '_SearchResultButton "[Cover]"'

WORD_QUERY = "airline"
WORD_RESULT_ROW = 1
WORD_RESULT_NAME = "Adventure Down Under"

CUES: dict[str, nodes.Cue] = {TITLE_RESULT_NAME: None, WORD_RESULT_NAME: None}
ALL_IMAGES_LOADED = pattern(markers.ALL_IMAGES_LOADED)


def test_title_search_finds_and_opens_a_story(boot: AppBoot) -> None:
    """Type a title, pick a result, read it, close, and Go Back to the search."""
    d = boot(nodes.TITLE_SEARCH, cues=CUES)
    search.type_query(d, TITLE_QUERY)
    # The full query's result count, as logged, must reach the row about to be picked.
    count = int(last_field(d, markers.SEARCH_TITLE_RESULTS, "count", text=TITLE_QUERY))
    assert count == expected.title_search_count(TITLE_QUERY), "the count the search facade gives"
    assert count >= TITLE_RESULT_ROW, f"only {count} results for {TITLE_QUERY!r}"
    assert expected.is_title(TITLE_RESULT)
    with d.expect(pattern(markers.SEARCH_SELECTED_TITLE, title=TITLE_RESULT_NAME)):
        search.pick_title_result(d, TITLE_RESULT_ROW, TITLE_RESULT)
    assert d.current_node() == TITLE_RESULT
    d.wait_title_fade()  # the Enter that opens the comic is lost mid-fade

    d.key_then_wait(ALL_IMAGES_LOADED, "Return", timeout=30)
    assert d.current_page() == 0, "no cue, so the story opens at its front page"
    d.read_pages(READ)
    assert d.current_page() >= 1
    d.close_reader()
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # focus back to the tree
    d.go_back_then_wait(pattern(markers.SEARCH_MODE_SET, mode="Title"))


def test_an_issue_lists_its_cover_among_its_stories_and_opens_it(boot: AppBoot) -> None:
    """Type an issue's number as far as it goes, pick the "[Cover]" row, land on the cover."""
    d = boot(nodes.TITLE_SEARCH)
    search.type_query(d, ISSUE_QUERY)
    count = int(last_field(d, markers.SEARCH_TITLE_RESULTS, "count", text=ISSUE_QUERY))
    listed = expected.title_search_titles(ISSUE_QUERY)
    assert count == len(listed), "the count the search facade gives"
    assert COVER_RESULT in listed, f"{COVER_RESULT} is not listed for {ISSUE_QUERY!r}"
    row = listed.index(COVER_RESULT) + 1
    assert row > 1, "the cover sits among its issue's stories, not first"
    with d.expect(pattern(markers.SEARCH_SELECTED_TITLE, title=COVER_RESULT_NAME)):
        search.pick_title_result(d, row, COVER_RESULT)
    picked = d.last_line(pattern(markers.NAV_FOCUS, widget=re.compile(r"_SearchResultButton .*")))
    assert re.search(pattern(markers.NAV_FOCUS, widget=COVER_ROW), picked), "the row reads [Cover]"
    assert d.current_node() == COVER_RESULT
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # focus back to the tree
    d.go_back_then_wait(pattern(markers.SEARCH_MODE_SET, mode="Title"))


def test_word_search_bubble_opens_the_story_at_its_page(boot: AppBoot) -> None:
    """Type a word, pick its chip, open one story's bubbles, jump in from a bubble."""
    d = boot(nodes.WORD_SEARCH, cues=CUES)
    search.type_query(d, WORD_QUERY)
    # Return in the box picks the first matching chip
    # and lands focus on it; the next Return from there enters the result rows.
    # The rows are logged after the chip: on a slow machine, well after.
    with d.expect(pattern(markers.SEARCH_WORD_RESULTS)):
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=WORD_QUERY), "Return")
    matched = int(last_field(d, markers.WORD_SEARCH_MATCHED, "count", text=WORD_QUERY))
    rows = int(last_field(d, markers.SEARCH_WORD_RESULTS, "count"))
    assert matched >= 1, f"{WORD_QUERY!r} matched no words"
    assert rows >= WORD_RESULT_ROW, f"only {rows} result rows for {WORD_QUERY!r}"

    search.open_word_balloon(d, WORD_RESULT_ROW, WORD_RESULT_NAME)
    search.press_first_bubble(d, WORD_RESULT_NAME)
    d.wait_title_fade()  # the story's title view fades in; a Return mid-fade is lost
    d.key_then_wait(ALL_IMAGES_LOADED, "Return", timeout=30)
    assert d.current_page() > 0, "a bubble opens the story at its own page, not the front"
    d.close_reader()
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    d.go_back_then_wait(pattern(markers.SEARCH_MODE_SET, mode="Word"))


# The first story the word "ghost" lists, on pages 9, 10 and 54: a run, then a lone page.
GHOST_QUERY = "ghost"
GHOST_RESULT = "DONALD_DUCK_FINDS_PIRATE_GOLD"
GHOST_RESULT_NAME = "Donald Duck Finds Pirate Gold"
GHOST_PAGES = ("9", "10", "54")


def test_a_word_result_offers_every_page_its_row_lists(boot: AppBoot) -> None:
    """Picked by its row, a story steps through all its pages, a run as one stop.

    Not just the first page: the row's pages go with it, as a tag's do.
    """
    assert expected.word_story_pages(GHOST_QUERY, GHOST_RESULT_NAME) == GHOST_PAGES
    d = boot(nodes.WORD_SEARCH, cues={GHOST_RESULT_NAME: None})
    search.type_query(d, GHOST_QUERY)
    with d.expect(pattern(markers.SEARCH_WORD_RESULTS)):
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=GHOST_QUERY), "Return")

    first = pattern(markers.GOTO_PAGE_OFFERED, page="9", text="Goto pages 9-10 (1 of 2):")
    with d.expect(first):
        search.pick_title_result(d, 1, GHOST_RESULT)
    d.move_focus("Up")  # from the portal to the goto-page row
    second = pattern(
        markers.GOTO_PAGE_STEPPED, page="54", index=2, count=2, text="Goto page 54 (2 of 2):"
    )
    d.key_then_wait(second, "Right")


# Inside words only: no word starts with it (airline, airliner, airlines).
INSIDE_QUERY = "irline"  # cspell:disable-line


def test_word_search_matches_inside_a_word(boot: AppBoot) -> None:
    """From three letters the box also lists words with the text inside; Return picks the first."""
    d = boot(nodes.WORD_SEARCH)
    search.type_query(d, INSIDE_QUERY)
    words = expected.words_matching(INSIDE_QUERY)
    assert words, f"no word in the index has {INSIDE_QUERY!r} inside it"
    assert not any(w.lower().startswith(INSIDE_QUERY) for w in words), "inside, not at the start"
    count = int(last_field(d, markers.WORD_SEARCH_MATCHED, "count", text=INSIDE_QUERY))
    assert count == len(words), "the count the search facade gives"
    with d.expect(pattern(markers.SEARCH_WORD_RESULTS)):  # logged after the chip
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=words[0]), "Return")
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) >= 1


AND_QUERY = "gold and mine"


def test_a_typed_and_query_lists_stories_with_both_words(boot: AppBoot) -> None:
    """Return runs a typed query: AND is the same story, and a balloon opens its bubbles."""
    found = expected.word_query(AND_QUERY).title_dict
    assert found, f"no story has both words of {AND_QUERY!r}"
    d = boot(nodes.WORD_SEARCH)
    search.run_typed_query(d, AND_QUERY)  # the keyboard is on the first story
    assert int(last_field(d, markers.WORD_QUERY_RUN, "count", text=AND_QUERY)) == len(found)
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) == len(found)

    d.move_focus("Right")  # the story's title -> its balloon
    with (
        d.expect(pattern(markers.SHOW_BUBBLES_FOR_SEARCH, text=AND_QUERY)),
        d.expect(markers.BUBBLES_POPUP_OPENED),
    ):
        d.key("Return")
    assert last_field(d, markers.SHOW_BUBBLES_FOR_SEARCH, "title", text=AND_QUERY) in found
    d.key_then_wait(markers.BUBBLES_POPUP_DISMISSED, "Escape")


BAD_QUERY = "(gold"


def test_text_that_does_not_parse_is_searched_as_it_stands(boot: AppBoot) -> None:
    literal = expected.word_query(BAD_QUERY)
    assert literal.used_literal_fallback
    assert literal.title_dict, f"the literal search for {BAD_QUERY!r} finds nothing"
    d = boot(nodes.WORD_SEARCH)
    with d.expect(pattern(markers.WORD_QUERY_FALLBACK, text=BAD_QUERY)):
        search.run_typed_query(d, BAD_QUERY)
    count = int(last_field(d, markers.WORD_QUERY_RUN, "count", text=BAD_QUERY))
    assert count == len(literal.title_dict)


MISSPELT = "scroge"  # cspell:disable-line


def test_a_misspelling_offers_suggestions_and_return_runs_one(boot: AppBoot) -> None:
    """A word in no story brings close spellings; Return on one puts it in and runs again."""
    offered = [s.spelling for s in expected.word_query(MISSPELT).suggestions]
    assert offered, f"no spelling is offered for {MISSPELT!r}"
    fixed = offered[0]
    stories = len(expected.word_query(fixed).title_dict)
    assert stories, f"{fixed!r} is in no story"

    d = boot(nodes.WORD_SEARCH)
    with d.expect(pattern(markers.WORD_SUGGESTIONS, word=MISSPELT)):
        search.run_typed_query(d, MISSPELT)  # nothing found: the keyboard is on a suggestion
    assert int(last_field(d, markers.WORD_QUERY_RUN, "count", text=MISSPELT)) == 0

    with d.expect(d.FOCUS_MOVED):  # the first story the spelling finds
        d.key_then_wait(pattern(markers.WORD_QUERY_RUN, text=fixed), "Return")
    assert int(last_field(d, markers.WORD_QUERY_RUN, "count", text=fixed)) == stories


SPEAKER_WORD = "money"
SPEAKER = "Scrooge"  # not the first in the list, so the walk down it is tested


def _said_by_focused(speaker: str) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'_SaidByChipButton "Said by: {speaker}"')


def _speaker_item_focused(speaker: str) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'_SaidByItem "{speaker}"')


def test_the_speaker_list_filters_the_word_results_by_keyboard(boot: AppBoot) -> None:
    """Right past a word's + is the speaker chip; Enter lists who says it; Enter picks one."""
    word = expected.words_matching(SPEAKER_WORD)[0]
    everyone = expected.word_stories(word)
    by_speaker = expected.word_stories(word, speaker=SPEAKER)
    assert 0 < by_speaker < everyone, "the filter must narrow the stories, not empty them"
    speakers = expected.speaker_list(word)
    assert speakers.index(SPEAKER) > 0, "the speaker must be down the list, to walk to"

    d = boot(nodes.WORD_SEARCH)
    search.type_query(d, SPEAKER_WORD)
    with d.expect(d.FOCUS_MOVED):  # Return picks the first word and lands on it
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=word), "Return")
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) == everyone

    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))  # the word's +, then the era
    d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
    d.move_focus("Down", pattern=_said_by_focused("anyone"))  # the chip under the era
    with d.expect(pattern(markers.SPEAKER_LIST_OPENED, count=len(speakers))):
        d.key_then_wait(_speaker_item_focused("anyone"), "Return")  # on the one picked
    for speaker in speakers[: speakers.index(SPEAKER) + 1]:  # most stories first
        d.move_focus("Down", pattern=_speaker_item_focused(speaker))
    with d.expect(pattern(markers.SPEAKER_FILTER_SET, speaker=SPEAKER)):
        d.key_then_wait(_said_by_focused(SPEAKER), "Return")  # applied; back on the chip
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) == by_speaker

    d.move_focus("Down")  # the results under the chip


BASKET_QUERY = "gold"


def _focus_on(widget_class: str, text: str) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'{widget_class} "{text}"')


def _basket_runs(d: Driver, text: str, **changed: object) -> int:
    """Return on a basket's + or chip: wait for the change and its run; return its count."""
    marker = (
        markers.WORD_BASKET_MODE
        if "mode" in changed and len(changed) == 1
        else (markers.WORD_BASKET_CHANGED)
    )
    with d.expect(pattern(marker, **changed)):
        d.key_then_wait(pattern(markers.WORD_QUERY_RUN, text=text), "Return")
    return int(last_field(d, markers.WORD_QUERY_RUN, "count", text=text))


def test_two_words_are_combined_by_keyboard(boot: AppBoot) -> None:
    """A word's + picks it; two picked search the same story; the ALL chip flips to ANY."""
    first, second = expected.words_matching(BASKET_QUERY)[:2]
    both, either = f'"{first}" "{second}"', f'"{first}" | "{second}"'
    d = boot(nodes.WORD_SEARCH)
    search.type_query(d, BASKET_QUERY)
    with d.expect(d.FOCUS_MOVED):  # Return picks the first word and lands on it
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=first), "Return")

    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    count = _basket_runs(d, f'"{first}"', count=1)
    assert count == len(expected.word_query(f'"{first}"').title_dict)

    d.move_focus("Down", pattern=_focus_on("_PlusButton", "+"))  # the second word's +
    count_all = _basket_runs(d, both, count=2, mode="ALL")
    assert count_all == len(expected.word_query(both).title_dict)

    d.move_focus("Up", "Up", pattern=d.FOCUS_MOVED)  # the first word's +, then the basket row
    count_any = _basket_runs(d, either, mode="ANY")
    assert count_any == len(expected.word_query(either).title_dict)
    assert count_any >= count_all


NO_MATCH_QUERY = "zzzz"
CLEAR_QUERY = "vac"
# The wiki index builds in about a second here, far longer on a slow VM.
WIKI_INDEX_TIMEOUT = 60
ALL_QUERY = "gyro"


def test_opening_search_lands_in_the_all_search_box(boot: AppBoot) -> None:
    """Return on Search opens it on All, before any search is used, ready to type.

    As Return on All itself does. Only opening it jumps: moving onto Search
    leaves it selected.
    """
    d = boot(nodes.READING)
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Search"), "Up")
    assert d.current_node() == "Search"
    with (
        d.expect(pattern(markers.NODE_OPENED_ON_CHILD, name="Search", child="All")),
        d.expect(pattern(markers.SEARCH_MODE_SET, mode="All")),
    ):
        d.key_then_wait(pattern(markers.SEARCH_BOX_FOCUS, mode="All", state="focused"), "Return")
    assert d.current_node() == "All"
    search.type_into_box(d, ALL_QUERY)


def test_once_titles_is_used_opening_search_lands_in_its_box(boot: AppBoot) -> None:
    """All is only where Search opens before a search is used: after Titles, Titles."""
    d = boot(nodes.TITLE_SEARCH)
    with d.expect(pattern(markers.NEW_SELECTED_NODE, name="Search")):  # Left: its parent, shut
        d.key_then_wait(pattern(markers.NODE_COLLAPSED, name="Search"), "Left")
    with (
        d.expect(pattern(markers.NODE_OPENED_ON_CHILD, name="Search", child="Titles")),
        d.expect(pattern(markers.SEARCH_MODE_SET, mode="Title")),
    ):
        d.key_then_wait(pattern(markers.SEARCH_BOX_FOCUS, mode="Title", state="focused"), "Return")
    assert d.current_node() == "Titles"
    search.type_into_box(d, CLEAR_QUERY)


def test_the_all_node_opens_with_its_box_ready_to_type(boot: AppBoot) -> None:
    """All shows its own box: Return gives it the keys, Right is its x, Escape the tree."""
    d = boot(nodes.ALL_SEARCH)
    assert d.current_node() == "All"
    assert d.last_line(pattern(markers.SEARCH_MODE_SET, mode="All")), "All shows its own mode"
    d.key_then_wait(pattern(markers.SEARCH_BOX_FOCUS, mode="All", state="focused"), "Return")
    d.move_focus("Right")  # the box is empty, so its end: the x
    with d.expect(pattern(markers.SEARCH_BOX_FOCUS, mode="All", state="focused")):
        d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode="all"), "Return")
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # from the box to the tree
    assert d.current_node() == "All"


# Matches no title, tag or word: an All list of nothing but the query to run in Words.
ALL_NO_MATCH_QUERY = "qxzq"  # cspell:disable-line


def _all_counts(d: Driver, text: str) -> dict[str, int]:
    """Return what the All box last logged each search found for `text`."""
    return {
        field: int(last_field(d, markers.ALL_SEARCH_RESULTS, field, text=text))
        for field in ("titles", "tags", "words")
    }


def test_all_lists_titles_tags_and_words_for_one_text(boot: AppBoot) -> None:
    """Each search's count is what that search finds; the walk passes the headings by.

    Down from the last story row is the first tag: the Tags heading between is no stop.
    """
    d = boot(nodes.ALL_SEARCH)
    search.type_query(d, ALL_QUERY)
    titles = expected.title_search_count(ALL_QUERY)
    tags = expected.tags_matching(ALL_QUERY)
    assert _all_counts(d, ALL_QUERY) == {
        "titles": titles,
        "tags": len(tags),
        "words": len(expected.words_matching(ALL_QUERY)),
    }
    assert titles, f"no title has {ALL_QUERY!r}"
    assert tags, f"no tag has {ALL_QUERY!r}"

    title_rows = min(titles, MAX_TITLES) + (titles > MAX_TITLES)  # and its "more" row
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first story
    d.move_focus(*["Down"] * (title_rows - 1))
    d.move_focus("Down", pattern=_focus_on("_SearchResultButton", tags[0].label))


def test_a_title_is_opened_from_all_and_go_back_returns_to_its_row(boot: AppBoot) -> None:
    """A story row opens the story, as the title search's does; Go Back is that row again."""
    d = boot(nodes.ALL_SEARCH)
    search.type_query(d, TITLE_QUERY)
    listed = expected.title_search_titles(TITLE_QUERY)
    assert TITLE_RESULT_ROW <= MAX_TITLES, "the row is one All shows"
    assert listed[TITLE_RESULT_ROW - 1] == TITLE_RESULT
    with d.expect(pattern(markers.SEARCH_SELECTED_TITLE, title=TITLE_RESULT_NAME)):
        search.pick_title_result(d, TITLE_RESULT_ROW, TITLE_RESULT)
    assert d.current_node() == TITLE_RESULT
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # focus back to the tree
    with (
        d.expect(pattern(markers.SEARCH_MODE_SET, mode="All")),
        d.expect(_focus_on("_SearchResultButton", TITLE_RESULT_NAME)),
    ):
        d.go_back_then_wait(pattern(markers.SEARCH_ENTERED_NAV_AT_LAST_RESULT))
    assert d.current_node() == "All"


def _rows_before(text: str, section: str) -> int:
    """Return how many rows All lists for `text` above `section`'s first ("tags" or "words")."""
    titles = expected.title_search_count(text)
    rows = min(titles, MAX_TITLES) + (titles > MAX_TITLES)  # and its "more" row
    if section == "words":
        tags = len(expected.tags_matching(text))
        rows += min(tags, MAX_TAGS) + (tags > MAX_TAGS)
    return rows


def _press_all_row(d: Driver, text: str, section: str, mode: str, handed: str) -> None:
    """Type `text` in All, go to `section`'s first row, and Return: handed on to `mode`."""
    search.type_query(d, text)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first row
    d.move_focus(*["Down"] * _rows_before(text, section))
    with (
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=f"{mode}s")),
        d.expect(pattern(markers.SEARCH_MODE_SET, mode=mode)),
    ):
        d.key_then_wait(pattern(markers.ALL_SEARCH_HANDED_OFF, text=handed, mode=mode), "Return")


def test_a_tag_picked_in_all_lists_its_stories_in_tags(boot: AppBoot) -> None:
    """The tag goes in the Tags box, is picked, and its stories take the keys."""
    tag = expected.tags_matching(ALL_QUERY)[0].label
    count = expected.tag_stories_in_years(tag)
    d = boot(nodes.ALL_SEARCH)
    with (
        d.expect(pattern(markers.TAG_TITLES_LISTED, tag=tag, count=count)),
        d.expect(d.FOCUS_MOVED),
    ):
        _press_all_row(d, ALL_QUERY, "tags", "Tag", tag)
    assert d.current_node() == "Tags"
    assert last_field(d, markers.TAG_SELECTED_TAG, "tag") == tag


def test_a_word_picked_in_all_lists_its_stories_in_words(boot: AppBoot) -> None:
    word = expected.words_matching(ALL_QUERY)[0]
    d = boot(nodes.ALL_SEARCH)
    with (
        d.expect(pattern(markers.WORD_SELECTED_CHIP, word=word)),
        d.expect(d.FOCUS_MOVED),
    ):
        _press_all_row(d, ALL_QUERY, "words", "Word", word)
    assert d.current_node() == "Words"
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) == expected.word_stories(word)


def test_a_typed_query_in_all_is_run_in_words(boot: AppBoot) -> None:
    """Query syntax is offered as one row, the Words section's first: it runs there."""
    found = expected.word_query(AND_QUERY).title_dict
    assert found, f"no story has both words of {AND_QUERY!r}"
    d = boot(nodes.ALL_SEARCH)
    with d.expect(pattern(markers.WORD_QUERY_RUN, text=AND_QUERY, count=len(found))):
        _press_all_row(d, AND_QUERY, "words", "Word", AND_QUERY)
    assert d.current_node() == "Words"


def test_go_back_from_a_hand_off_returns_to_all_as_it_was(boot: AppBoot) -> None:
    """The hand-off is a jump: Go Back is All, its list as left, the keys on the row pressed."""
    tag = expected.tags_matching(ALL_QUERY)[0].label
    d = boot(nodes.ALL_SEARCH)
    _press_all_row(d, ALL_QUERY, "tags", "Tag", tag)
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # focus back to the tree
    # A wiki index built while away lists its section again, and logs it: no search.
    if d.match_count(pattern(markers.ALL_SEARCH_WIKI_INDEX, state="building")):
        d.wait_for(pattern(markers.ALL_SEARCH_WIKI_INDEX, state="ready"), WIKI_INDEX_TIMEOUT)
    listed = len(fields_of(d, markers.ALL_SEARCH_RESULTS, "text"))
    with (
        d.expect(pattern(markers.SEARCH_MODE_SET, mode="All")),
        d.expect(_focus_on("_SearchResultButton", tag)),
    ):
        d.go_back_then_wait(pattern(markers.SEARCH_ENTERED_NAV_AT_LAST_RESULT))
    assert d.current_node() == "All"
    assert len(fields_of(d, markers.ALL_SEARCH_RESULTS, "text")) == listed, "the list as left"


def test_all_reports_zero_for_text_nothing_matches(boot: AppBoot) -> None:
    d = boot(nodes.ALL_SEARCH)
    assert not expected.title_search_count(ALL_NO_MATCH_QUERY)
    assert not expected.tags_matching(ALL_NO_MATCH_QUERY)
    assert not expected.words_matching(ALL_NO_MATCH_QUERY)
    search.type_query(d, ALL_NO_MATCH_QUERY)
    assert _all_counts(d, ALL_NO_MATCH_QUERY) == {"titles": 0, "tags": 0, "words": 0}


ON_THE_SPREAD = {"main_screen_layout": "Two-page spread"}


def test_on_the_spread_the_bar_search_opens_the_search_last_used_ready_to_type(
    boot: AppBoot,
) -> None:
    """The bar's Search closes the tree and opens Search on the search last used, keys in its box.

    Words is used, the tree is closed, and Search comes back to Words, not Titles.
    """
    d = boot(nodes.TAG_SEARCH, ini=ON_THE_SPREAD)
    assert last_field(d, markers.SEARCH_BUTTON_ON_BAR, "shown") == "True"
    assert "search" in d.main_menu_buttons()
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Words"), "Down")
    with d.expect(pattern(markers.SEARCH_MODE_SET, mode="Word")):  # Return opens it
        d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Return")
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # from the box to the tree
    d.main_menu_button_then_wait("collapse", pattern(markers.NODE_COLLAPSED_NO_STATE_CHANGE))

    with (
        d.expect(markers.SEARCH_SELECTED),
        d.expect(pattern(markers.NODE_OPENED_ON_CHILD, name="Search", child="Words")),
        d.expect(pattern(markers.SEARCH_MODE_SET, mode="Word")),
    ):
        d.main_menu_button_then_wait("search", search.SEARCH_BOX_FOCUSED)
    assert d.current_node() == "Words"
    search.type_into_box(d, WORD_QUERY)


def test_go_back_from_the_bar_s_search_returns_to_the_node_it_was_pressed_on(
    boot: AppBoot,
) -> None:
    """The bar's Search closes the tree on the way; Go Back still knows where it came from."""
    d = boot(nodes.SERIES, ini=ON_THE_SPREAD)
    d.main_menu_button_then_wait("search", search.SEARCH_BOX_FOCUSED)
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # from the box to the tree

    with d.expect(pattern(markers.GOING_BACK_TO_NODE, name="Series")):
        d.go_back_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Series"))
    assert d.current_node() == "Series"


RANGE_QUERY = "some"
RANGE_RESULT = "SOMETHIN_FISHY_HERE"
RANGE_RESULT_NAME = "Somethin' Fishy Here"
RANGE_YEARS = (1951, 1954)
RANGE_NODE = "1951-1954"


def test_a_goto_then_reopening_its_year_range_lists_the_titles_once(boot: AppBoot) -> None:
    """Pick a story into its year range, then close the range and open it again.

    The goto makes the range's title rows; reopening must not make them a second
    time, which listed 1951-1954 as 136 to 209 and then 136 to 209 again.
    """
    d = boot(nodes.TITLE_SEARCH, cues={RANGE_RESULT_NAME: None})
    search.type_query(d, RANGE_QUERY)
    assert expected.title_search_titles(RANGE_QUERY)[0] == RANGE_RESULT
    assert RANGE_RESULT in expected.chrono_range_titles(*RANGE_YEARS)
    with d.expect(pattern(markers.SEARCH_SELECTED_TITLE, title=RANGE_RESULT_NAME)):
        search.pick_title_result(d, 1, RANGE_RESULT)
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # focus back to the tree

    # Left from a title selects its range and closes it; Return opens it again.
    d.key_then_wait(pattern(markers.NODE_COLLAPSED, name=RANGE_NODE), "Left")
    d.key_then_wait(pattern(markers.NODE_EXPANDED, name=RANGE_NODE), "Return")
    # Its first title, a key later: the rows are made by then.
    first = expected.chrono_range_titles(*RANGE_YEARS)[0]
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=first), "Down")

    counts = fields_of(d, markers.POPULATED_NODE, "count", name=RANGE_NODE)
    assert counts == [str(len(expected.chrono_range_titles(*RANGE_YEARS)))]


def test_a_query_with_no_matches_reports_zero_results(boot: AppBoot) -> None:
    d = boot(nodes.TITLE_SEARCH)
    with d.expect(pattern(markers.SEARCH_TITLE_RESULTS, count=0, text=NO_MATCH_QUERY)):
        search.type_query(d, NO_MATCH_QUERY)


def test_the_clear_button_empties_the_search(boot: AppBoot) -> None:
    """Return in the box focuses the first result; from there Left is the clear button.

    Return is the box's own validate; Down, or Right at the text's end, also
    leave it (test_the_box_clear_button_and_results_are_walked_by_keyboard).
    """
    d = boot(nodes.TITLE_SEARCH)
    search.type_query(d, CLEAR_QUERY)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first result row
    d.move_focus("Left")  # the clear (x) button
    d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode="title"), "Return")


TAG_QUERY = "scrooge"
TAG_OR_MEMBER_SELECTED = (
    f"{pattern(markers.TAG_SELECTED_TAG)}|{pattern(markers.TAG_SELECTED_MEMBER)}"
)


def test_tag_search_by_keyboard_picks_a_tag_then_a_member(boot: AppBoot) -> None:
    """Return in the box lands on the first chip; Return there selects it and shows its members."""
    d = boot(nodes.TAG_SEARCH)
    search.type_query(d, TAG_QUERY)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the chips
    d.key_then_wait(TAG_OR_MEMBER_SELECTED, "Return")
    # Whatever Return selected, the tag on offer was one the query matched.
    assert TAG_QUERY in last_field(d, markers.TAG_SELECTED_TAG, "tag").lower()


# A query whose one chip is a tag group: selected as typed, its members listed under it.
GROUP_QUERY = "africa"
GROUP = "Africa"
GROUP_MEMBERS = ("Algeria", "Arabian Peninsula")
# A query whose third chip is a group; Return on it selects its first member.
MULTI_QUERY = "south"
MULTI_GROUP = "South America"
MULTI_GROUP_STEPS = 2
MULTI_FIRST_MEMBER = "Andes"


def _chip_focused(text: str) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'_TagChipButton "{text}"')


# Only inside names: Africa, Central Africa, South Africa - none typed whole, so no chip
# is picked as it is typed.
INSIDE_TAG_QUERY = "frica"  # cspell:disable-line


def test_tag_chips_match_inside_a_name_and_show_counts(boot: AppBoot) -> None:
    """From three letters a tag is found inside its name; its chip's count is what it lists."""
    d = boot(nodes.TAG_SEARCH)
    search.type_query(d, INSIDE_TAG_QUERY)
    matches = expected.tags_matching(INSIDE_TAG_QUERY)
    assert matches, f"no tag has {INSIDE_TAG_QUERY!r} inside its name"
    assert not any(m.exact for m in matches)
    count = int(last_field(d, markers.SEARCH_TAG_RESULTS, "count", text=INSIDE_TAG_QUERY))
    assert count == len(matches)
    # "fr" alone finds only France and picks it; the whole text must pick nothing.
    log = messages(d.log_path.read_text(encoding="utf-8", errors="replace"))
    after_results = log[log.rindex(f"tags for '{INSIDE_TAG_QUERY}'") :]
    assert not re.search(pattern(markers.TAG_SELECTED_TAG), after_results), "none picked as typed"

    # The box's Return picks the first chip, lists its stories and lands the focus on it:
    # France, picked on the way, went when the text changed.
    first = matches[0]
    with (
        d.expect(pattern(markers.TAG_SELECTED_TAG, tag=first.label)),
        d.expect(pattern(markers.TAG_TITLES_LISTED, tag=first.label, count=first.title_count)),
    ):
        d.key_then_wait(_chip_focused(first.label), "Return")


def test_a_tag_groups_members_are_walked_and_picked_by_keyboard(boot: AppBoot) -> None:
    """Down walks from the group into its members; Return picks one; Left comes back to it."""
    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_SELECTED_TAG, tag=GROUP)):  # the only chip: picked as typed
        search.type_query(d, GROUP_QUERY)
    d.key_then_wait(_chip_focused(GROUP), "Return")
    for member in GROUP_MEMBERS:
        d.key_then_wait(_chip_focused(member), "Down")
    picked = GROUP_MEMBERS[-1]
    with d.expect(pattern(markers.TAG_SELECTED_MEMBER, member=picked)):
        d.key_then_wait(d.FOCUS_MOVED, "Return")  # the member's titles, focused
    d.key_then_wait(_chip_focused(picked), "Left")  # back to the picked member, not the top
    for chip in (*reversed(GROUP_MEMBERS[:-1]), GROUP):
        d.key_then_wait(_chip_focused(chip), "Up")
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")  # off the top chip: back in the box


# A group among whose members is a subgroup, which opens in place.
NESTING_GROUP = "chemistry"
SUBGROUP = "chemical names"


def test_a_subgroup_opens_in_place_and_closes_by_keyboard(boot: AppBoot) -> None:
    """Return on a subgroup among the members lists its own under it; Return again closes them."""
    members = expected.group_members(NESTING_GROUP)
    sub_members = expected.group_members(SUBGROUP)
    after = members[members.index(SUBGROUP) + 1]  # the member after the subgroup

    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_SELECTED_TAG, tag=NESTING_GROUP)):  # picked as typed
        search.type_query(d, NESTING_GROUP)
    d.key_then_wait(_chip_focused(NESTING_GROUP), "Return")
    for member in members[: members.index(SUBGROUP) + 1]:
        d.key_then_wait(_chip_focused(member), "Down")
    with d.expect(pattern(markers.TAG_GROUP_OPENED, group=SUBGROUP)):
        d.key_then_wait(_chip_focused(SUBGROUP), "Return")  # opened; the focus stays on it
    d.key_then_wait(_chip_focused(sub_members[0]), "Down")  # into its members
    d.key_then_wait(_chip_focused(SUBGROUP), "Up")
    with d.expect(pattern(markers.TAG_GROUP_CLOSED, group=SUBGROUP)):
        d.key_then_wait(_chip_focused(SUBGROUP), "Return")
    d.key_then_wait(_chip_focused(after), "Down")  # its members gone: the next member


def test_return_on_a_group_opens_its_members_and_again_closes_them(boot: AppBoot) -> None:
    d = boot(nodes.TAG_SEARCH)
    search.type_query(d, MULTI_QUERY)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first chip
    d.move_focus(*["Down"] * MULTI_GROUP_STEPS)
    with (
        d.expect(pattern(markers.TAG_SELECTED_TAG, tag=MULTI_GROUP)),
        d.expect(pattern(markers.TAG_SELECTED_MEMBER, member=MULTI_FIRST_MEMBER)),
    ):
        d.key_then_wait(_chip_focused(MULTI_FIRST_MEMBER), "Return")
    d.key_then_wait(_chip_focused(MULTI_GROUP), "Up")
    # Return on the open group folds it: its own titles, the focus left on it.
    d.key_then_wait(_chip_focused(MULTI_GROUP), "Return")
    d.key_then_wait(d.FOCUS_MOVED, "Right")  # the group's + (it picks tags to combine)
    d.key_then_wait(d.FOCUS_MOVED, "Right")  # the era row, above the group's titles
    d.key_then_wait(d.FOCUS_MOVED, "Down")  # the titles
    d.key_then_wait(d.FOCUS_MOVED, "Up")  # the era row again
    d.key_then_wait(_chip_focused(MULTI_GROUP), "Left")  # back to the selected chip


COMBINE_QUERY = "gyro"


def _combined(d: Driver, **fields: object) -> int:
    """Return on a tag's + or chip, or in the box: wait for the stories; return their count."""
    d.key_then_wait(pattern(markers.TAG_COMBINED_RESULTS, **fields), "Return")
    return int(last_field(d, markers.TAG_COMBINED_RESULTS, "count"))


def test_tags_are_combined_and_excluded_by_keyboard(boot: AppBoot) -> None:
    """A tag's + picks it; two picked list the stories both tag; a picked tag steps to 'not'."""
    first, second = (m.label for m in expected.tags_matching(COMBINE_QUERY)[:2])
    d = boot(nodes.TAG_SEARCH)
    search.type_query(d, COMBINE_QUERY)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first chip

    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    with d.expect(pattern(markers.TAG_BASKET_CHANGED, count=1)):
        assert _combined(d, tags=first) == expected.tag_selection_count((first,))

    d.move_focus("Down", pattern=_focus_on("_PlusButton", "+"))  # the second tag's +
    both = f"{first} + {second}"
    with d.expect(pattern(markers.TAG_BASKET_CHANGED, count=2, mode="ALL")):
        count = _combined(d, tags=both)
    assert count == expected.tag_selection_count((first, second))

    d.move_focus("Up", "Up")  # the first tag's +, then the picked-tags row (on ALL)
    d.move_focus("Right", pattern=_focus_on("_BasketChipButton", first))
    d.move_focus("Right", pattern=_focus_on("_BasketChipButton", second))
    count = _combined(d, tags=f"{first} -{second}")  # the second, left out
    assert count == expected.tag_selection_count((first,), (second,))


ERA_TAG_QUERY = "gyro"  # Gyro Gearloose, typed whole: picked as typed
ERA = (1951, 1954)
ERA_LABEL = "1951-54"
ERA_STEPS = 3  # All years, 1942-46, 1947-50, then 1951-54


def test_the_era_filter_narrows_tag_results(boot: AppBoot) -> None:
    """Right from a tag is the era row; Enter on an era lists only that tag's stories then."""
    tag = expected.tags_matching(ERA_TAG_QUERY)[0].label
    everyone = expected.tag_stories_in_years(tag)
    in_era = expected.tag_stories_in_years(tag, ERA)
    assert 0 < in_era < everyone, "the era must narrow the stories, not empty them"

    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_TITLES_LISTED, tag=tag, count=everyone)):
        search.type_query(d, ERA_TAG_QUERY)
    d.key_then_wait(_chip_focused(tag), "Return")
    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
    d.move_focus(*["Right"] * ERA_STEPS)
    with d.expect(pattern(markers.ERA_FILTER_SET, era=ERA_LABEL)):
        d.key_then_wait(pattern(markers.TAG_TITLES_LISTED, tag=tag, count=in_era), "Return")
    d.move_focus("Down")  # the tag's stories in the era


SCOPE_TAG_QUERY = "gyro"  # Gyro Gearloose, typed whole: listed as typed
SCOPE_WORD_QUERY = "gold"


def test_a_word_search_is_restricted_to_a_tag(boot: AppBoot) -> None:
    """The tag listed in the tag search is offered to the word search: 'Only in: <tag>'."""
    tag = expected.tags_matching(SCOPE_TAG_QUERY)[0].label
    word = expected.words_matching(SCOPE_WORD_QUERY)[0]
    everywhere = expected.word_stories(word)
    in_tag = expected.word_stories_in_tag(word, tag)
    assert 0 < in_tag < everywhere, "the tag must narrow the stories, not empty them"

    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_TITLES_LISTED, tag=tag)):
        search.type_query(d, SCOPE_TAG_QUERY)
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # from the box to the tree
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Words"), "Down")
    with d.expect(pattern(markers.SEARCH_MODE_SET, mode="Word")):  # Return opens it
        search.type_query(d, SCOPE_WORD_QUERY)
    with d.expect(d.FOCUS_MOVED):  # Return picks the first word and lands on it
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=word), "Return")
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) == everywhere

    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
    d.move_focus("Down", pattern=_said_by_focused("anyone"))
    d.move_focus("Down", pattern=_focus_on("_ScopeChipButton", "Everywhere"))
    d.move_focus("Right", pattern=_focus_on("_ScopeChipButton", f"Only in: {tag}"))
    with d.expect(pattern(markers.WORD_TAG_FILTER_SET, tags=tag)):
        d.key_then_wait(pattern(markers.SEARCH_WORD_RESULTS, count=in_tag), "Return")


NO_SCOPE_TAG = "Flintheart Glomgold"  # typed whole: picked as typed
NO_SCOPE_WORD = "d-daisy"  # in one story, which is not his


def test_the_only_in_row_is_not_offered_when_it_cannot_narrow(boot: AppBoot) -> None:
    """A word none of the tag's stories hold: no 'Only in' row; Down from the chip is the list."""
    word = expected.words_matching(NO_SCOPE_WORD)[0]
    assert expected.word_stories_in_tag(word, NO_SCOPE_TAG) == 0 < expected.word_stories(word)

    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_SELECTED_TAG, tag=NO_SCOPE_TAG)):
        search.type_query(d, NO_SCOPE_TAG.lower())
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # from the box to the tree
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Words"), "Down")
    with d.expect(pattern(markers.SEARCH_MODE_SET, mode="Word")):  # Return opens it
        search.type_query(d, NO_SCOPE_WORD)
    with d.expect(d.FOCUS_MOVED):  # Return picks the first word and lands on it
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=word), "Return")

    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
    d.move_focus("Down", pattern=_said_by_focused("anyone"))
    d.move_focus("Down")  # no scope row to stop at: the stories
    focused = last_field(d, markers.NAV_FOCUS, "widget")
    assert not focused.startswith("_ScopeChipButton"), f"Down from the chip went to {focused}"


FIRST_DAISY = "first Daisy appearance"  # typed whole: picked as typed
FIRST_DAISY_PAGE = "2"  # The Mighty Trapper's, her first appearance


def test_a_story_picked_from_a_tag_offers_the_tag_s_page(boot: AppBoot) -> None:
    """As from the tree's Themes: the title view offers to go to the page the tag marks."""
    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_SELECTED_TAG, tag=FIRST_DAISY)):
        search.type_query(d, FIRST_DAISY.lower())
    d.key_then_wait(_chip_focused(FIRST_DAISY), "Return")  # the box's Return: the chip
    with d.expect(d.FOCUS_MOVED):  # its one story, focused
        d.key_then_wait(pattern(markers.TAG_SELECTED_TAG, tag=FIRST_DAISY), "Return")
    with d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=FIRST_DAISY_PAGE, active=True)):
        d.key_then_wait(pattern(markers.SEARCH_SELECTED_TITLE), "Return")


AWFULTONIANS = "Awfultonians"  # one story: Lost in the Andes, pages 19-24, 26-29 and 31
AWFULTONIANS_STOPS = ("19", "26", "31")


def _offer_the_awfultonians_story(boot: AppBoot) -> Driver:
    """Search the Awfultonians tag and pick its one story: the portal, offering the first stop."""
    d = boot(nodes.TAG_SEARCH)
    with d.expect(pattern(markers.TAG_SELECTED_TAG, tag=AWFULTONIANS)):
        search.type_query(d, AWFULTONIANS.lower())
    d.key_then_wait(_chip_focused(AWFULTONIANS), "Return")  # the box's Return: the chip
    with d.expect(d.FOCUS_MOVED):  # its one story, focused
        d.key_then_wait(pattern(markers.TAG_SELECTED_TAG, tag=AWFULTONIANS), "Return")
    with (
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=AWFULTONIANS_STOPS[0], active=True)),
        d.expect(pattern(markers.TITLE_VIEW_ENTERED_AT_PORTAL)),
    ):
        d.key_then_wait(pattern(markers.SEARCH_SELECTED_TITLE), "Return")
    return d


def test_a_tag_on_several_runs_of_pages_steps_through_them(boot: AppBoot) -> None:
    """Right on the goto-page row offers the next run's first page; the story opens there."""
    d = _offer_the_awfultonians_story(boot)
    second = AWFULTONIANS_STOPS[1]

    d.move_focus("Up")  # from the portal to the goto-page row
    d.key_then_wait(
        pattern(markers.GOTO_PAGE_STEPPED, page=second, index=2, count=len(AWFULTONIANS_STOPS)),
        "Right",
    )
    d.move_focus("Down")  # back to the portal
    d.key_then_wait(d.ALL_IMAGES_LOADED, "Return", timeout=30)

    layout = expected.comic_layout(nodes.LOST_IN_THE_ANDES_TITLE)
    page_index = layout.page_map[second].page_index
    two_up = harness.booted_two_up(boot.scratch)
    shows = expected.unit_start(nodes.LOST_IN_THE_ANDES_TITLE, page_index) if two_up else page_index
    assert d.current_page() == shows


def test_a_tags_pages_are_still_a_step_away_after_reading(boot: AppBoot) -> None:
    """Closed on none of the tag's pages, the row offers that page, among the tag's stops."""
    d = _offer_the_awfultonians_story(boot)
    d.key_then_wait(d.ALL_IMAGES_LOADED, "Return", timeout=30)  # opens at the first stop
    d.read_pages(Pick(pages=2, dwell=0.0))  # one page on: none of the tag's
    with d.expect(pattern(markers.GOTO_PAGE_OFFERED, active=True)):
        d.close_reader()

    last_read = last_field(d, markers.GOTO_PAGE_OFFERED, "page")
    assert last_read == last_field(d, markers.LAST_READ_PAGE_SAVED, "page")
    assert last_read not in AWFULTONIANS_STOPS
    stops = sorted([*AWFULTONIANS_STOPS, last_read], key=int)
    after = stops.index(last_read) + 1

    d.move_focus("Up")  # from the portal to the goto-page row
    d.key_then_wait(
        pattern(markers.GOTO_PAGE_STEPPED, page=stops[after], index=after + 1, count=len(stops)),
        "Right",
    )


LIFT_QUERY = "daisy"
LIFT_SPEAKER = "Gladstone"
LIFT_WORD = "bumps-a-daisy"  # in one story, which Gladstone says it in nowhere


def test_a_new_word_the_speaker_never_says_lifts_the_filter(boot: AppBoot) -> None:
    """With Gladstone picked, a word only others say lists their stories, not nothing."""
    words = expected.words_matching(LIFT_QUERY)
    first = words[0]
    speakers = expected.speaker_list(first)
    assert expected.word_stories(LIFT_WORD, speaker=LIFT_SPEAKER) == 0
    stories = expected.word_stories(LIFT_WORD)
    assert stories > 0

    d = boot(nodes.WORD_SEARCH)
    search.type_query(d, LIFT_QUERY)
    with d.expect(d.FOCUS_MOVED):  # Return picks the first word and lands on it
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=first), "Return")
    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
    d.move_focus("Down", pattern=_said_by_focused("anyone"))
    d.key_then_wait(_speaker_item_focused("anyone"), "Return")
    for speaker in speakers[: speakers.index(LIFT_SPEAKER) + 1]:
        d.move_focus("Down", pattern=_speaker_item_focused(speaker))
    with d.expect(pattern(markers.SPEAKER_FILTER_SET, speaker=LIFT_SPEAKER)):
        d.key_then_wait(_said_by_focused(LIFT_SPEAKER), "Return")

    d.move_focus("Left", pattern=_focus_on("_SearchResultButton", first))  # back to the words
    for word in words[1 : words.index(LIFT_WORD) + 1]:
        d.move_focus("Down", pattern=_focus_on("_SearchResultButton", word))
    with d.expect(pattern(markers.SPEAKER_FILTER_LIFTED, speaker=LIFT_SPEAKER, text=LIFT_WORD)):
        d.key_then_wait(pattern(markers.WORD_SELECTED_CHIP, word=LIFT_WORD), "Return")
    assert int(last_field(d, markers.SEARCH_WORD_RESULTS, "count")) == stories


def test_typed_tags_are_combined_on_return(boot: AppBoot) -> None:
    """Tags typed with + , | or - make one chip; Return combines them and lists their stories."""
    first, second = (m.label for m in expected.tags_matching(COMBINE_QUERY)[:2])
    typed = f"{first.lower()} -{second.lower()}"
    d = boot(nodes.TAG_SEARCH)
    search.type_query(d, typed)
    with d.expect(d.FOCUS_MOVED):  # on the first story they list
        count = _combined(d, tags=f"{first} -{second}")
    assert count == expected.tag_selection_count((first,), (second,))


def test_typed_tags_with_a_year_range_list_only_those_years(boot: AppBoot) -> None:
    """A typed year: range joins the typed tags as a chip; the stories are only those years'."""
    tag = expected.tags_matching(ERA_TAG_QUERY)[0].label
    first, last = ERA
    typed = f"{tag.lower()} year:{first}-{last % 100}"
    d = boot(nodes.TAG_SEARCH)
    search.type_query(d, typed)
    with d.expect(pattern(markers.TAG_BASKET_CHANGED, count=2)):  # the tag and the years
        count = _combined(d, tags=f"{tag} year:{first}-{last % 100}")
    assert count == expected.tag_stories_in_years(tag, ERA)


def test_the_box_clear_button_and_results_are_walked_by_keyboard(boot: AppBoot) -> None:
    """Down leaves the box for the results, Right at the text's end for the clear button.

    Up from the first result is the box: the title search has no chip rows above it.
    """
    d = boot(nodes.TITLE_SEARCH)
    search.type_query(d, CLEAR_QUERY)
    d.key_then_wait(d.FOCUS_MOVED, "Down")  # the first result row
    d.key_then_wait(d.FOCUS_MOVED, "Left")  # no chips in title search: the clear button
    d.key_then_wait(d.FOCUS_MOVED, "Right")  # back to the results
    d.key_then_wait(d.FOCUS_MOVED, "Left")
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Left")  # from the clear button, the box
    d.key_then_wait(CLEAR_FOCUSED, "Right")  # the cursor is at the end: the clear button
    d.key_then_wait(d.FOCUS_MOVED, "Right")  # and on to the results
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")  # nothing above the first: the box
    d.key_then_wait(d.FOCUS_MOVED, "Down")  # and down into the results again
    d.key_then_wait(markers.SEARCH_EXITED_NAV, "Escape")


CLEAR_FOCUSED = pattern(markers.NAV_FOCUS, widget=re.compile(r"SearchClearButton.*"))
CLEAR_WORD_QUERY = "gold"


def test_the_clear_button_is_reached_by_keyboard_with_chips_listed(boot: AppBoot) -> None:
    """Back in the box, Right at the text's end is the clear button: it clears words and era."""
    d = boot(nodes.WORD_SEARCH)
    search.type_query(d, CLEAR_WORD_QUERY)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first word
    d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
    d.key_then_wait(pattern(markers.WORD_BASKET_CHANGED, count=1), "Return")
    d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
    d.move_focus("Right")
    d.key_then_wait(pattern(markers.ERA_FILTER_SET, era="1942-46"), "Return")

    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")  # the era is the panel's top row
    d.key_then_wait(CLEAR_FOCUSED, "Right")
    with (
        d.expect(pattern(markers.ERA_FILTER_SET, era="All years")),
        d.expect(search.SEARCH_BOX_FOCUSED),
    ):
        d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode="word"), "Return")


# ----------------------------------------------------------------- memory --

LEAK_ROUNDS_QUERY = {"Word": "gold", "Tag": "gyro"}
PICKED = {"Word": markers.WORD_BASKET_CHANGED, "Tag": markers.TAG_BASKET_CHANGED}


@pytest.mark.parametrize(("mode", "node"), [("Word", nodes.WORD_SEARCH), ("Tag", nodes.TAG_SEARCH)])
def test_search_round_trips_leave_no_chips_behind(
    boot: AppBoot, mode: str, node: list[str]
) -> None:
    """Fill the list, pick two with their +, clear: again and again, and no chip is kept.

    All by the remote's keys: back up to the box, Right to the clear button, Return.
    """
    d = boot(node)
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Return")
    query = LEAK_ROUNDS_QUERY[mode]

    def round_trip() -> None:
        search.type_into_box(d, query)
        d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first word or tag
        d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
        d.key_then_wait(pattern(PICKED[mode], count=1), "Return")
        d.move_focus("Down", pattern=_focus_on("_PlusButton", "+"))
        d.key_then_wait(pattern(PICKED[mode], count=2), "Return")
        d.move_focus("Up", "Up")  # the first row's +, then the picked row
        d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")
        d.key_then_wait(CLEAR_FOCUSED, "Right")
        d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode=mode.lower()), "Return")

    memory.assert_round_trips_leave_nothing(d, round_trip)


def test_all_search_round_trips_leave_no_rows_behind(boot: AppBoot) -> None:
    """Type in All, step onto its list and back, clear: again and again, and no row is kept.

    Every keystroke lists All afresh, each section's heading and rows made anew.
    """
    d = boot(nodes.ALL_SEARCH)
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Return")
    # The wiki's index lists its section again once built: not a round's leftover.
    if d.match_count(pattern(markers.ALL_SEARCH_WIKI_INDEX, state="building")):
        d.wait_for(pattern(markers.ALL_SEARCH_WIKI_INDEX, state="ready"), WIKI_INDEX_TIMEOUT)

    def round_trip() -> None:
        search.type_into_box(d, ALL_QUERY)
        d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first row
        d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")
        d.key_then_wait(CLEAR_FOCUSED, "Right")
        d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode="all"), "Return")

    memory.assert_round_trips_leave_nothing(d, round_trip)


def test_speaker_list_and_subgroup_round_trips_leave_nothing(boot: AppBoot) -> None:
    """Open and close the Said by list, then a subgroup in place, and clear: no widget kept."""
    members = expected.group_members(NESTING_GROUP)
    d = boot(nodes.WORD_SEARCH)
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Return")

    def round_trip() -> None:
        search.type_into_box(d, SPEAKER_WORD)
        d.key_then_wait(d.FOCUS_MOVED, "Return")  # the first word, picked
        d.move_focus("Right", pattern=_focus_on("_PlusButton", "+"))
        d.move_focus("Right", pattern=_focus_on("_EraChipButton", "All years"))
        d.move_focus("Down", pattern=_said_by_focused("anyone"))
        d.key_then_wait(pattern(markers.SPEAKER_LIST_OPENED), "Return")
        d.key_then_wait(_said_by_focused("anyone"), "Escape")  # closed: back on the chip
        d.move_focus("Up", pattern=_focus_on("_EraChipButton", "All years"))
        d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")
        d.key_then_wait(CLEAR_FOCUSED, "Right")
        d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode="word"), "Return")

    memory.assert_round_trips_leave_nothing(d, round_trip)

    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")  # from the box to the tree
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name="Tags"), "Up")
    d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Return")

    def group_round_trip() -> None:
        search.type_into_box(d, NESTING_GROUP)
        d.key_then_wait(_chip_focused(NESTING_GROUP), "Return")
        for member in members[: members.index(SUBGROUP) + 1]:
            d.key_then_wait(_chip_focused(member), "Down")
        d.key_then_wait(pattern(markers.TAG_GROUP_OPENED, group=SUBGROUP), "Return")
        d.key_then_wait(pattern(markers.TAG_GROUP_CLOSED, group=SUBGROUP), "Return")
        for chip in (*reversed(members[: members.index(SUBGROUP)]), NESTING_GROUP):
            d.key_then_wait(_chip_focused(chip), "Up")
        d.key_then_wait(search.SEARCH_BOX_FOCUSED, "Up")
        d.key_then_wait(CLEAR_FOCUSED, "Right")
        d.key_then_wait(pattern(markers.SEARCH_CLEARED, mode="tag"), "Return")

    memory.assert_round_trips_leave_nothing(d, group_round_trip)

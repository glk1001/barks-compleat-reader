"""What the data says the app should show, derived the way the app derives it.

A GUI test that pins a number seen in one run ("7 pages", "2 results") is right
until the data changes. These ask the same core code the app uses - the title
lists, the comic layout builder, the search facade, the wiki join, the Reader
Files directories - so the expectation moves with the corpus. Each needs the
real data on this machine, which a GUI test needs to boot the app at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_tags import TagGroups
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_fantagraphics.comic_search import ComicSearch, SearchMode
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.search_query import Combine
from barks_fantagraphics.speech_speakers import (
    CHARACTER_SPEAKER_OPTIONS,
    NARRATOR,
    speaker_display_name,
)
from barks_fantagraphics.tag_query import TagSelection
from barks_fantagraphics.title_search import BarksTitleSearch
from barks_gui import harness
from barks_reader.core.character_wall import read_characters
from barks_reader.core.comic_book_page_info import ComicLayoutBuilder
from barks_reader.core.display_unit import DisplayUnit, build_document_units
from barks_reader.core.document_chapters import (
    PAGE_IMAGE_EXTENSIONS,
    DocumentChapter,
    find_document_chapters,
)
from barks_reader.core.document_links import StoryLink, load_story_links
from barks_reader.core.filtered_title_lists import FilteredTitleLists
from barks_reader.core.irregular_wall import read_irregular_wall
from barks_reader.core.page_info_adapters import FantagraphicsPanelSegmentsAdapter
from barks_reader.core.sign_wall import read_sign_wall
from barks_reader.core.silhouette_wall import read_silhouette_wall
from barks_reader.core.sound_effects import read_wall
from barks_reader.core.speech_hits import MAX_WORD_SEARCH_TITLE_AND_PAGES_LEN, speech_hit_rows
from barks_reader.core.splash_wall import read_splash_wall
from barks_reader.core.system_file_paths import SystemFilePaths
from barks_reader.core.wiki_integration import wiki_page_for_title

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.entity_types import EntityType
    from barks_fantagraphics.search_evaluate import WordQueryResult
    from barks_fantagraphics.tag_query import TagMatch
    from barks_reader.core.character_wall import CharacterTile
    from barks_reader.core.comic_book_page_info import ComicLayout
    from barks_reader.core.irregular_wall import IrregularTile
    from barks_reader.core.sign_wall import SignTile
    from barks_reader.core.silhouette_wall import SilhouetteTile
    from barks_reader.core.sound_effects import SoundEffectTile
    from barks_reader.core.splash_wall import SplashTile

# The page image types the document reader shows.
DOCUMENT_IMAGE_SUFFIXES = PAGE_IMAGE_EXTENSIONS


def is_title(name: str) -> bool:
    """Return whether `name` is a ``Titles`` member name, as the tree and goto lines log."""
    return name in Titles.__members__


@cache
def chrono_range_titles(start: int, end: int) -> list[str]:
    """Return the ``Titles`` names of a chronological year-range node, in tree order.

    The tree spec concatenates the year lists of the range (tree_spec
    ``_year_range_titles``), and a title row logs its ``Titles`` name.
    """
    lists = FilteredTitleLists().get_title_lists()
    return [
        info.comic_book_info.title.name
        for year in range(start, end + 1)
        for info in lists[str(year)]
    ]


@cache
def system_paths() -> SystemFilePaths:
    """Return the app's Reader Files paths, rooted where a dev run roots them."""
    data_dir = harness.app_data_dir()
    if data_dir is None:
        msg = "no app data directory: BARKS_READER_DATA_DIR is not set and .env.runtime has none"
        raise RuntimeError(msg)
    paths = SystemFilePaths()
    paths.set_barks_reader_files_dir(data_dir / "Reader Files", check_files=False)
    return paths


@cache
def comics_database() -> ComicsDatabase:
    """Return the comics database, as the app builds it."""
    return ComicsDatabase(for_building_comics=False)


@cache
def comic_layout(title: str) -> ComicLayout:
    """Return the page layout the reader builds for `title` (its display title).

    Built with the same builder and adapter as the app, so the page map (and
    with it the last page index and the last body page) is the app's own.
    """
    database = comics_database()
    adapter = FantagraphicsPanelSegmentsAdapter(
        database, system_paths().get_barks_reader_fantagraphics_panel_segments_root_dir()
    )
    return ComicLayoutBuilder(sorted_pages_port=adapter).build(database.get_comic_book(title))


def last_page_index(title: str, *, two_up: bool = False) -> int:
    """Return the index the reader's goto-end lands on for `title`.

    Two-up, the reader shows units (a solo page or a pair) and stands on a
    unit's left page, so the end is the last unit's left page.
    """
    layout = comic_layout(title)
    if two_up:
        return layout.display_units[-1].left_page_index
    return len(layout.page_map) - 1


def unit_starts(title: str) -> list[int]:
    """Return the left page index of each unit the reader shows two-up, in order."""
    return [unit.left_page_index for unit in comic_layout(title).display_units]


def page_index_shown(title: str, page: str, *, two_up: bool = False) -> int:
    """Return the page index the reader logs when it opens `title` at its page `page`."""
    page_index = comic_layout(title).page_map[page].page_index
    return unit_start(title, page_index) if two_up else page_index


def unit_start(title: str, page_index: int) -> int:
    """Return the page the reader shows two-up when asked for `page_index`: its unit's left."""
    layout = comic_layout(title)
    unit_idx = layout.unit_idx_for(page_index)
    if unit_idx is None:
        msg = f"no page index {page_index} in {title!r}"
        raise ValueError(msg)
    return layout.display_units[unit_idx].left_page_index


def document_page_count(doc_dir: Path) -> int:
    """Return how many pages the document reader opens `doc_dir` with."""
    return sum(1 for p in doc_dir.iterdir() if p.suffix.lower() in DOCUMENT_IMAGE_SUFFIXES)


def intro_document_dir() -> Path:
    """Return the directory of the reader's introduction document."""
    return system_paths().get_intro_doc_dir()


def how_to_document_dir() -> Path:
    """Return the directory of the How To document."""
    return system_paths().get_how_to_doc_dir()


def why_uncensored_document_dir() -> Path:
    """Return the directory of the essay on censorship, which an older data pack has not got."""
    return system_paths().get_why_uncensored_doc_dir()


def censorship_document_dir() -> Path:
    """Return the directory of the censorship fixes document."""
    return system_paths().get_censorship_fixes_doc_dir()


def illustrated_history_dir() -> Path:
    """Return the folder of the illustrated history's chapters."""
    return system_paths().get_illustrated_history_doc_dir()


def illustrated_history_chapters() -> list[DocumentChapter]:
    """Return the history's chapters, in the order and with the titles the tree shows."""
    return find_document_chapters(illustrated_history_dir())


def sound_effects_file() -> Path:
    """Return the file of the sound effects wall, which an older data pack has not got."""
    return system_paths().get_sound_effects_file()


def sound_effects() -> tuple[SoundEffectTile, ...]:
    """Return the wall's tiles, in the order it shows them; skip the test if there is no wall."""
    _skip_without(sound_effects_file())
    return read_wall(sound_effects_file())


def characters_file() -> Path:
    """Return the file of the characters' wall, which an older data pack has not got."""
    return system_paths().get_characters_file()


def characters() -> tuple[CharacterTile, ...]:
    """Return the wall's tiles, in the order it shows them; skip the test if there is no wall."""
    _skip_without(characters_file())
    return read_characters(characters_file())


def signs_file() -> Path:
    """Return the file of the signs' wall, which an older data pack has not got."""
    return system_paths().get_signs_file()


def signs() -> tuple[SignTile, ...]:
    """Return the wall's tiles, in the order it shows them; skip the test if there is no wall."""
    _skip_without(signs_file())
    return read_sign_wall(signs_file())


def splashes_file() -> Path:
    """Return the file of the splashes' wall, which an older data pack has not got."""
    return system_paths().get_splashes_file()


def splashes() -> tuple[SplashTile, ...]:
    """Return the wall's tiles, in the order it shows them; skip the test if there is no wall."""
    _skip_without(splashes_file())
    return read_splash_wall(splashes_file())


def silhouettes_file() -> Path:
    """Return the file of the silhouettes' wall, which an older data pack has not got."""
    return system_paths().get_silhouettes_file()


def silhouettes() -> tuple[SilhouetteTile, ...]:
    """Return the wall's tiles, in the order it shows them; skip the test if there is no wall."""
    _skip_without(silhouettes_file())
    return read_silhouette_wall(silhouettes_file())


def irregular_panels_file() -> Path:
    """Return the file of the irregular panels' wall, which an older data pack has not got."""
    return system_paths().get_irregular_panels_file()


def irregular_panels() -> tuple[IrregularTile, ...]:
    """Return the wall's tiles, in the order it shows them; skip the test if there is no wall."""
    _skip_without(irregular_panels_file())
    return read_irregular_wall(irregular_panels_file())


def _skip_without(wall_file: Path) -> None:
    """Skip the running test if its wall's file is not here: the tree then has no row for it.

    Only a missing file. One that cannot be read fails the test, and the overnight
    validator reports either.
    """
    if not wall_file.is_file():
        pytest.skip(f"no wall here: {wall_file}")


@dataclass(frozen=True, slots=True)
class LinkedPage:
    """A chapter page whose figures link to stories, as the document reader shows it.

    On the two-page spread the reader shows pairs from the first page, and Go to Story
    offers both pages' links: `page` is then the pair's first, the one the reader logs
    (``DOCUMENT_PAGE``), and `links` the pair's. `turns` are the pages each Right logs
    on the way there from the first.
    """

    chapter: DocumentChapter
    page: int  # as the document reader logs it, from 1
    links: list[StoryLink]
    turns: tuple[int, ...]


def first_linked_page(*, several: bool, paired: bool = False) -> LinkedPage | None:
    """Return the first chapter page with one story link, or with `several`, two or more.

    Pages come in the order the document reader turns them (sorted by name), and the
    links in the order its Go to Story list shows them. With `paired`, as the two-page
    spread shows them: pairs from the first page, each counted by both pages' links
    (``core.display_unit.build_document_units``).
    """
    for chapter in illustrated_history_chapters():
        pages = sorted(
            p for p in chapter.doc_dir.iterdir() if p.suffix.lower() in DOCUMENT_IMAGE_SUFFIXES
        )
        if paired:
            units, _ = build_document_units(len(pages))
        else:
            units = [DisplayUnit(i, None) for i in range(len(pages))]
        turns: list[int] = []
        for unit in units:
            number = unit.left_page_index + 1
            if unit.left_page_index > 0:
                turns.append(number)
            links = load_story_links(pages[unit.left_page_index])
            if unit.right_page_index is not None:
                links += load_story_links(pages[unit.right_page_index])
            if (len(links) > 1) if several else (len(links) == 1):
                return LinkedPage(chapter, number, links, tuple(turns))
    return None


@cache
def title_search_count(query: str) -> int:
    """Return how many titles the search screen lists for `query`."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    return len(search.search(query, SearchMode.TITLE).title_strings)


@cache
def title_search_titles(query: str) -> tuple[str, ...]:
    """Return the titles the search screen lists for `query`, in its order, by enum name."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    return tuple(t.name for t in search.search(query, SearchMode.TITLE).titles)


def tag_selection_count(
    included: tuple[str, ...], excluded: tuple[str, ...] = (), *, any_of: bool = False
) -> int:
    """Return how many stories tags picked together list: all (or any) included, less excluded."""
    combine = Combine.ANY if any_of else Combine.ALL
    return len(BarksTitleSearch.get_titles_for_selection(TagSelection(included, excluded, combine)))


def tag_stories_in_years(label: str, years: tuple[int, int] | None = None) -> int:
    """Return how many stories a tag lists, or of those, how many were submitted in `years`."""
    _, titles = BarksTitleSearch.get_titles_from_alias_tag(label.lower())
    if years is None:
        return len(titles)
    return sum(years[0] <= BARKS_TITLE_INFO[t].submitted_year <= years[1] for t in titles)


def tags_matching(query: str) -> list[TagMatch]:
    """Return the tag chips the tag search box shows for `query`, in its order, with counts."""
    return BarksTitleSearch.get_tags_matching(query)


@cache
def group_members(label: str) -> tuple[str, ...]:
    """Return a tag group's member chips, as the tag search lists them under it."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    group, _ = search.resolve_tag(label.lower())
    assert isinstance(group, TagGroups), f"{label!r} is no tag group"
    return tuple(str(member.value) for member in search.get_tag_group_members(group))


@cache
def words_matching(query: str) -> tuple[str, ...]:
    """Return every word the word search box lists for `query`, in its order, uncapped."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    return tuple(search.get_words_matching(query, limit=None).words)


@cache
def word_stories(word: str, speaker: str | None = None) -> int:
    """Return how many stories the word search lists for a word picked from the list."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    return len(search.find_words(word, speaker=speaker))


@cache
def word_story_pages(word: str, title: str) -> tuple[str, ...]:
    """Return the pages a word picked from the list is on in one story, as its row lists them."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    found = search.find_words(word)
    assert title in found, f"{word!r} is not in {title!r}"
    return tuple(page.comic_page for page in found[title].fanta_pages.values())


@cache
def entity_story_pages(entity_type: EntityType, term: str, title: str) -> tuple[str, ...]:
    """Return the pages an entity index term is on in one story, as its title row lists them."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    found = search.find_entities(entity_type, term)
    assert title in found, f"{term!r} is not in {title!r}"
    return tuple(page.comic_page for page in found[title].fanta_pages.values())


@cache
def word_result_row(word: str, title: str) -> int:
    """Return the row, counting from 1, a story is on in the results of a word picked from the list.

    The rows are in the order of their text, so a story's row moves when the index
    takes in a story that sorts before it: a rebuild with one more volume once put
    another story on the row a test had pinned.
    """
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    rows = speech_hit_rows(search.find_words(word), max_len=MAX_WORD_SEARCH_TITLE_AND_PAGES_LEN)
    titles = [row.title_str for row in rows]
    assert title in titles, f"{word!r} is not in {title!r}"
    return titles.index(title) + 1


@cache
def _speakers_saying(word: str) -> tuple[tuple[str, str], ...]:
    """Return who says a picked word, each as stored and as shown, in the list's order."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    indexed = search.get_speakers()
    roster = [s for s in (*CHARACTER_SPEAKER_OPTIONS, NARRATOR) if s in indexed]
    counts = [(s, len(search.find_words(word, speaker=s))) for s in roster]
    saying = sorted((sc for sc in counts if sc[1]), key=lambda sc: -sc[1])
    return tuple((s, speaker_display_name(s) or s) for s, _ in saying)


def speaker_list(word: str) -> tuple[str, ...]:
    """Return the speakers the speaker filter's list offers for a picked word, as it names them.

    Below anyone: the roster speakers the index has who say the word, most stories
    first, the roster's order among equals.
    """
    return tuple(shown for _stored, shown in _speakers_saying(word))


def speaker_down_the_list(word: str) -> str:
    """Return a speaker of a picked word who is not the first in the speaker filter's list.

    The nearest to the top whose stored name is the name shown, so the one name
    serves the search and the screen. Who that is moves with the index: a rebuild
    with one more volume once put a test's named speaker at the top of the list,
    with no walk down it left to test.
    """
    below_the_first = [stored for stored, shown in _speakers_saying(word)[1:] if stored == shown]
    assert below_the_first, f"no speaker below the first says {word!r} under the name shown"
    return below_the_first[0]


@cache
def word_stories_in_tag(word: str, tag: str) -> int:
    """Return how many of the stories the word search lists for `word` a tag tags."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    _, titles = BarksTitleSearch.get_titles_from_alias_tag(tag.lower())
    tagged = {ENUM_TO_STR_TITLE[t] for t in titles}
    return len(set(search.find_words(word)) & tagged)


@cache
def word_query(text: str) -> WordQueryResult:
    """Return what the word box's typed query `text` finds, with no speaker filter."""
    search = ComicSearch(system_paths().get_barks_reader_indexes_dir())
    return search.run_word_query(text)


def wiki_page(bundle: Path, title: Titles) -> Path | None:
    """Return the wiki story page a title's chip opens, or None if the bundle lacks it."""
    return wiki_page_for_title(bundle, title)

# Plan: an "All" search over titles, tags, words and the wiki

> Status: **planned 2026-11-30; built, but for the how-to.** The defaults below were
> confirmed on 2026-11-30. What is left is in `docs/BACKLOG.md`, "Search": the how-to's
> Searching section. All's tap and leak tests and its run through the settings matrix
> were done 2026-12-01.
>
> - Phase 0 the All node, empty: done 2026-11-30 (d9b05150)
> - Phase 1 `core/all_search.py` (titles, tags, words): done 2026-11-30 (bb5e89eb); one
>   keystroke about 2 ms (`tests/benchmarks/test_all_search_benchmark.py`)
> - Phase 2 the All panel, titles opened from it: done 2026-11-30. Tag, word, query and
>   "more" rows are listed but do nothing until phase 3.
> - Phase 3 hand-off to Titles, Tags and Words: done 2026-11-30 (798c0495)
> - Phase 4 the wiki section: done 2026-11-30, in two commits (the shared index 9c52a83b,
>   then the section). On this PC the index builds in 0.94 s and adds about 25 MiB; a
>   search takes about 5 ms a keystroke, so the section does not wait for a pause.
> - Phase 5 All as the search Search opens on; docs: done 2026-11-30, but for
>   `docs/how-to-use.md`, which still says Search opens on *Titles* at first. Editing it
>   stales the app's how-to pages, which must then be regenerated, recorded and copied to
>   every overnight machine; left for a session that can do all of that. The demo video's
>   search beats boot straight onto Titles and Words (`scripts/record_demo.py`), so do not
>   show Search opening; the website's screenshots are not checked yet. The `groma/` map's
>   `search-screen` file list is the maintainer's to update.

## Context

The Reader has four searches, and the user must pick one before typing:

- **Titles**, **Tags** and **Words**, three modes of one screen (`ui/search_screen.py`,
  `SearchScreenMode`), each a child of the tree's Search node with a box of its own. All three
  go through `barks_fantagraphics.comic_search.ComicSearch`.
- **The wiki's search box**, which exists only inside the Wiki Reader (`okf_reader`'s
  `Sidebar`, over `okf_reader.core.search.BundleSearcher`).

"gyro" could be a title, a tag, a spoken word or a wiki page. A wrong guess means moving to
another node and typing again, and typing is the costly act on a remote. The wiki search is
the hardest to find: nothing outside the Wiki Reader says it is there.

Goal: one box that shows what each search would find, and sends the user on to the right one.
**A router, not a fourth search.** The four kinds of result are different things (a story, a
set of stories, stories with pages and bubbles, a wiki page) with no common score, and almost
any text matches some word, so one ranked list would be mostly words. The chips, the era,
speaker and "Only in" rows, and the typed query language belong to one mode each and stay
there.

### Defaults (confirmed 2026-11-30)

- **Name and place:** a tree node **All**, first under Search: *All, Titles, Tags, Words*.
- **Search opens on All** until a search has been used this session, then on the one last
  used, as now (`NavigationModel.child_to_open_on`; today the first is Titles). The bar's Search
  button on the spread follows, since it calls `TreeViewManager.open_search`. This lands last
  (phase 5), so every commit before it leaves today's behaviour alone.
- **Sections in a fixed order:** Titles, Tags, Words, Wiki. A section with nothing is left
  out. Fixed, not "best section first": a remote user learns where things are, and the GUI
  tests get a stable walk.
- **Caps:** 5 titles, 4 tags, 5 words, 4 wiki pages, each followed by a "more" row when there
  are more. Constants in `core/all_search.py`; tune by screenshot at the pinned window size.
- **Nothing is picked as it is typed.** Tags and Words pick a lone match while typing; All
  never acts without Enter or a press, because acting here means leaving the list.
- **Two characters** before anything is listed, as Titles and Tags have now.
- **A story's wiki page is not listed twice:** a wiki hit that is the story page of a title
  the Titles section found is dropped (the title view already offers *Goto wiki page*).
- **Left out of the first version:** the Names and Locations indexes, story counts beside
  words, the era row, a memory of past searches, and keeping the last search between sessions.

## Design

### What the user sees

```
[ gyro                         ] [×]

Titles (2)
  Gyro's Manager
  Gyro Goes for a Dip
Tags (1)
  Gyro Gearloose                    47 stories
Words (12)
  gyro
  gyros
  gyroscope
  ...
  more words: search Words for "gyro"
Wiki (7)
  Gyro Gearloose                    Characters
  Little Helper                     Characters
  The Cat Box                       ...Gyro builds a machine that...
  more wiki pages: search the wiki for "gyro"
```

One list, in one column, laid out as Titles is now (box over the list on the spread, beside
it on a single page). The background rotates through the stories the Titles section lists,
as each mode's does (`_update_background_from_results`).

| Row | Enter or a press |
|---|---|
| a title | opens the story's title view (`on_goto_title`, as a Titles row does) |
| a tag | goes to **Tags** with the tag's name in the box, its stories listed, focus on them |
| a word | goes to **Words** with the word picked, its stories listed, focus on them |
| `search Words for "…"` | goes to **Words** and runs the text as a query |
| a wiki page | opens the Wiki Reader at that page |
| `more titles / tags / words` | goes to that mode with the text in its box |
| `more wiki pages` | opens the Wiki Reader with the text in its search box |

The `search Words for "…"` row is offered by the rule Words uses for its *Search for:* row:
`has_query_syntax(text)`, or no word matches. So `gold NEAR mine` and `tag:scrooge` show that
one row in the Words section, and *lost in the andes* shows its title, then the row.

**Keys** (the six only): Down from the box is the first row, Up from the first row the box,
Right at the end of the box's text the ×. Section headings and counts are not focusable (the
walk passes them, as it passes Words' disabled "… N more" row now). Escape and Left leave as
they do in the other modes.

**Coming back.** A hand-off is a jump in the back history (`docs/plans/back-history.md`), so
Go Back from Tags or Words returns to All with its text and list as left, the focus on the
row that was pressed. A story or a wiki page closed returns the same way
(`enter_nav_focus_at_last_result`, `MainScreenNavigation.restore_focus_after_reader`).

### Where the code goes

All of the routing is Kivy-free and in `barks_reader.core`. It cannot go lower:
`okf_reader` may not import the Barks packages (import-linter contract 6), and
`barks_fantagraphics` is shared with the sibling repos, which have no wiki. `barks_reader.core`
may import `okf_reader.core` (contract 1 forbids only `okf_reader.ui` and `kivy`), as
`core/wiki_integration.py` already does. **No public API of `barks_fantagraphics` or
`comic_utils` changes**, so ../barks-ocr and ../barks-comic-building are untouched.

The screen is 2,405 lines. The All panel goes in a class of its own beside it,
`ui/search_all_panel.AllSearchPanel`: given its layout and callbacks, it owns its rows and
what a press on one does. Its keys are the title search's (walk, Enter, Up to the box, Left
to the x, Escape), so the screen's own results walk takes them, over the rows the panel
hands it (`rows`, which leaves out the headings); decided 2026-11-30 in place of a second
copy of that walk.

### New modules

- `barks_reader/core/all_search.py`
  - `SectionKind` (`TITLES`, `TAGS`, `WORDS`, `WIKI`).
  - Row types, one per thing a row does: `TitleRow(title, display)`, `TagRow(match:
    TagMatch)`, `WordRow(word)`, `WordQueryRow(text)`, `WikiRow(hit: SearchHit, display)`,
    `WikiNoteRow(state)` (building or failed, which the keys pass), `MoreRow(kind, text)`.
  - `Section(kind, rows, total, at_least=False)`, `at_least` when the wiki search stopped
    at its limit ("Wiki (45+)"); `AllSearchResult(text, sections, wiki_state)` with
    `counts()` for the log line.
  - `AllSearch(comic_search, wiki=None)`: `search(text) -> AllSearchResult`. Titles from
    `ComicSearch.search(text, SearchMode.TITLE)` (so an issue such as *FC 178* still lists its
    stories), tags from `get_tags_matching`, words from `get_words_matching(text, limit=…)`,
    wiki from the session's `core/wiki_search.WikiSearch`. `wiki_state` says where its index
    is; `build_wiki_index` builds it, for a worker thread.
  - Display titles follow `.claude/skills/wiki-title-convention/SKILL.md`: ours through
    `get_title_display_strings`; a wiki story page's title through
    `wiki_page_display_title` (its parentheses from our data), any other page's as the wiki
    gives it.
- `barks_reader/core/wiki_search.py`: `WikiSearch`, the session's one `BundleSearcher` for
  the bundle the settings name, which the Wiki Reader and All share.
- `barks_reader/ui/search_all_panel.py`: `AllSearchPanel`, described above.

### Changes to existing files

Navigation (a new target is a `Destination` plus its registration):
- `core/navigation/destinations.py`: `AllSearchDestination`.
- `core/navigation/view_states.py`: `ViewStates.ON_ALL_SEARCH_NODE`.
- `core/navigation/navigation_model.py`: its view state, `_SEARCH_KINDS`, and (phase 5)
  `child_to_open_on`'s default.
- `core/navigation/tree_spec.py`: the child in `search_spec`;
  `core/reader_consts_and_types.py`: `ALL_SEARCH_NODE_TEXT = "All"`.
- `core/search_focus.py`: `SearchScreenMode.ALL`; `core/view_pipeline.py`: `_SEARCH_MODE_MAP`.
- `core/navigation/navigation_coordinator.py`: `open_wiki_page(page, search_text=None)`,
  beside `open_wiki_page_for_title`.
- `ui/tree_view_manager.py`: `open_search_mode(mode)`, which selects the child of the open
  Search node that shows `mode` (`NavigationModel.search_kind_for_mode`), outside
  `stepping`, so the selection is a jump.

The screen:
- `ui/search_screen.py` and `.kv`: an `all_search_content` panel in `_MODE_CONTENT` and
  `_MODE_WIDGETS`; `set_mode` and `handle_key` pass All to the panel. A row's
  `HandOff` (`core/all_search.py`, `hand_off_for`) waits on the screen until `set_mode`
  shows its mode; `_show_handed_off` then fills that mode's box and picks or runs.
  `AllSearchPanel.last_pressed` is where Go Back to All puts the keys.
- `ui/main_screen.py`: wires the screen's `on_open_wiki` (`open_wiki_from_search`, which saves
  the focus with `back_to_last_result`, so the wiki's close gives the keys back to the row)
  and `on_hand_off`.
- `core/log_markers.py`, each with a `loguru_sink` unit test:
  - `ALL_SEARCH_RESULTS`: `"Search results: all for '{text}': {titles} titles, {tags} tags,
    {words} words, {wiki} wiki pages."`, on every keystroke, matches or none, so the GUI
    tests' `type_slowly` always has its line.
  - `ALL_SEARCH_HANDED_OFF`: `'All search: "{text}" handed to {mode}.'`
  - `ALL_SEARCH_WIKI_OPENED`: `'All search: opened wiki page "{title}".'`, and
    `ALL_SEARCH_WIKI_SEARCHED`: `'All search: searched the wiki for "{text}".'`
  - `ALL_SEARCH_WIKI_INDEX`: `"All search: wiki index {state}."` (building, ready, failed).
    Until the index is built the results line's `{wiki}` is its state, and "no" with no
    wiki.
- `core/tap_targets`: the new rows, for `test_taps.py`.

The wiki (phase 4):
- **One index, not two.** Today each `Sidebar` makes its own `BundleSearcher`. The app makes
  one for the bundle in use and gives it to both: to `AllSearch`, and to `OKFViewer` through
  its `search_provider` argument (`ui/wiki_reader.py`, `_build_viewer`), the seam
  `SearchProvider`'s docstring describes. It is remade when `ReaderSettings.wiki_bundle_dir`
  changes, and absent when that is None (no Wiki section, no error).
- **The build is slow and off the UI thread.** It reads every page: over 5 s on the Windows
  VM (the comment in `WikiReaderScreen.open_wiki`). It starts when All is first shown, on a
  worker thread. Until it is done the Wiki section is one row, *Wiki: searching…*; when it
  is, the wiki section alone is listed again, so the rows above it, the row last pressed
  and the keys stay where they are. A failed build leaves a *Wiki search unavailable* row
  and the rest of the list working. `BARKS_ALL_SEARCH_WIKI_DELAY` holds the build back
  that many seconds, for the GUI test of the *searching* row.
- `okf_reader/core/search.py`: `BundleSearcher.warm` takes a lock. With one searcher shared,
  the sidebar's warm thread and the app's can both find `_index` None and build twice.
- `okf_reader/ui/viewer.py`: `OKFViewer.search_for(text)`, which puts text in the sidebar's
  box and shows its results, for the *more wiki pages* row. Generic; no Barks knowledge.
  The screen switcher's `SwitchToWikiReader` takes the text as `search_text`.
- `core/wiki_integration.py`: `story_pages_of(bundle, titles)`, over the existing
  `wiki_page_for_title`, for dropping the story pages the Titles section already covers.

## Phases (each its own commit, full gate green at each)

0. **The All node, empty.** Destination, view state, mode, tree node, an empty panel with its
   box and ×. Search still opens on Titles. Unit tests: the navigation model, the tree spec,
   the view pipeline's mode map. GUI: the node opens and its box takes the keyboard.
1. **`core/all_search.py`** with the titles, tags and words sections. Unit tests over
   `barks_fantagraphics.testing.fake_search`: caps and totals, the fixed order, empty sections
   left out, the Words query row's rule, one character lists nothing. A benchmark in
   `src/barks-reader/tests/benchmarks/`: one keystroke's `search` under 15 ms.
2. **The panel.** Sections, rows, keys, the × and the background; a title row opens its
   story; Go Back returns to the row. Marker `ALL_SEARCH_RESULTS`.
3. **Hand-off.** Tag, word, query and "more" rows; `open_search_mode`; `_show_handed_off`;
   the jump in the back history. Marker `ALL_SEARCH_HANDED_OFF`.
4. **The wiki section**, in two commits: first the shared searcher, the lock and
   `search_for` (no behaviour change; the wiki GUI tests pass before and after), then the
   section, its rows and the wiki opened from them. Markers `ALL_SEARCH_WIKI_INDEX`,
   `ALL_SEARCH_WIKI_OPENED`. Measure the wiki scan per keystroke against the shipped bundle;
   if it is over a frame or two, the wiki section alone waits for a pause in typing.
5. **All is what Search opens on**, and the docs:
   - `docs/how-to-use.md` (the tree's Search entry, *Searching*), then the app's how-to pages
     regenerated, recorded and copied.
   - `docs/code-walkthrough.md` §7; `docs/BACKLOG.md`, "Search"; `cspell-words.txt` as needed.
   - The website's search screenshots and the demo video, if they show Search opening.
   - `groma/`: the `search-screen` component gains a file; its description is the
     maintainer's to write (`docs/plans/architecture-map.md`).

## GUI tests (`src/barks-reader/tests/gui/`)

Existing tests that change, all in phase 5 and all because of the new default:
- `test_opening_search_lands_in_the_title_search_box` becomes "lands in the All box", and
  gains a twin for "after Titles is used, Search opens on Titles".
- `test_on_the_spread_the_bar_search_opens_the_search_last_used_ready_to_type` and
  `test_go_back_from_the_bar_s_search_returns_to_the_node_it_was_pressed_on`: check which
  search each expects first.
- Any test that reaches Titles by opening Search alone must now go Down to it. Find them by
  running `-k search` at phase 5, not by reading: `barks_gui/tree.py` and `nodes.py` hold the
  walk.

New, in `test_search.py`, six keys plus typed text:
- Phase 0: `test_the_all_node_opens_with_its_box_ready_to_type`
- Phase 2: `test_all_lists_titles_tags_and_words_for_one_text` (counts from
  `barks_gui/expected.py`, read from the real data, not "at least 1");
  `test_a_title_is_opened_from_all_and_go_back_returns_to_its_row`;
  `test_all_reports_zero_for_text_nothing_matches`
- Phase 3: `test_a_tag_picked_in_all_lists_its_stories_in_tags`;
  `test_a_word_picked_in_all_lists_its_stories_in_words`;
  `test_a_typed_query_in_all_is_run_in_words`;
  `test_go_back_from_a_hand_off_returns_to_all_as_it_was`
- Phase 4 (in `test_wiki.py`): `test_a_wiki_page_is_opened_from_all_and_closing_returns_to_its_row`;
  `test_all_shows_the_wiki_as_searching_until_its_index_is_built`;
  `test_more_wiki_pages_opens_the_wiki_with_the_text_searched`

Helpers in `barks_gui/search.py`: `results_line` learns the All line; `pick_all_row(d, kind,
row)`.

Other suites: a tap test for the rows (`test_taps.py`, clicks and `--touch`); an All round
trip in the leak tests (`-k leave_no`), so its rows are counted; one soak after phase 4; the
search tests under `scripts/run_gui_matrix.sh` once the panel exists (themes, and the docked
virtual keyboard over the box).

## Risks to watch

- **Memory.** One wiki index held for the session, where today it lives only once the Wiki
  Reader has been opened. Measure RSS before and after phase 4.
- **A second route into the Wiki Reader.** Today's routes save and restore the focus through
  `save_focus_before_reader`; the All route must too, or the close lands nowhere.
- **Widgets per keystroke.** At most about 25 rows are built, well under Words' 300.
- **The hand-off is two moves** (the tree, then the screen). Done in the wrong order, the
  other mode's box is filled while All is still on show. `_show_handed_off` runs from the
  view state change (`set_mode`), not before it.
- **The default landing touches many GUI tests at once.** That is why it is the last phase,
  on its own.
- **The first Wiki rows appear late** on a slow machine. The *searching…* row says so; do
  not block typing on it.

## Verification (per phase)

- `uv run pytest`, `bash scripts/full-lint.sh` and `uv run lint-imports`.
- UI phases: probe-boot first, then `bash scripts/run_gui_tests.sh --headless -k search`
  (and `-k wiki` in phase 4), then the full headless suite; `scripts/check_gui_keys.py`;
  screenshots through the `verify` skill, single page and spread.
- After each push, watch the whole CI run, the Windows leg above all for phase 4's thread.

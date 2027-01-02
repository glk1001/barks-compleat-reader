# Backlog — Future Improvements

Enhancement ideas grouped by area. Checkboxes track status. This is a living
document; add items as they surface and tick them off as they land.

Last updated: 2026-12-31.

**Other to-do lists** (counts as of 2026-11-12; each list is the source of truth):

- `docs/pyrefly-annotation-debt.md` — 13 open: type findings grandfathered in
  `pyrefly-baseline.json`, fixed when you are in the file.
- `docs/design-review-2026-07.md`, "Still open" — 4 design leftovers: the wiki's fixed
  focus colours, colours that are not theme roles, the tree view's caption contrast, the
  Material glyphs not yet redrawn.
- `docs/mutation-equivalents.toml`, `[[untriaged]]` — empty: the last runs' survivors were
  each killed by a test or listed as harmless (`docs/mutation-testing.md`); new ones land here.
- `src/barks-fantagraphics/data/fixes-todo.txt` — about 160 page-image fixes (indicia,
  lettering glitches, colour), made in the image pipeline, not in this app.

---

## Search

Advanced word and tag search landed 2026-09-29/30 (typed queries, word forms, wildcards,
suggestions, picked words and tags, era and tag filters; `docs/plans/advanced-search.md`).
Found along the way, not yet done:

- [x] **The clear button by remote** — in Word and Tag search, once the list had chips, no
      arrow key reached the × beside the box, and clearing is also how the picked words/tags
      and the era are reset. Now Right at the end of the box's text is the ×, in every mode
      (Right again, the results).
- [x] **Narrow tag panel** — in the app's tall desktop window (the GUI tests' too) the + beside
      each tag chip made 44 of the 220 tag names wrap, up from 24. The tag list's column is now
      40% of the panel (35% in the other modes): 22 wrap. At 1920x1080 and 4K none wraps either
      way. Trimming the count margin instead was measured too, but a 3-digit count would then
      touch the name.
- [x] **Typed tags with years** — typed tags take `year:` and `vol:` ranges too
      (`scrooge + gyro year:1950-55 vol:7`); each shows as a chip in the picked-tags row
      ("years 1950-55", "vol 7") that Enter takes out, and narrows the stories along with
      the era row.
- [x] **Word-query speed** — an AND's later parts search only the stories found so far,
      and Whoosh built that filter from an OR of title terms by walking it document by
      document: `duck money` took ~1s. The engine now reads each title's documents from its
      postings, once, and filters by that set: `duck money` 66ms, `gold mine` 32ms, a
      four-part query ~130-180ms (the rest is reading the bubbles found). Guarded by
      `tests/benchmarks/test_find_bubbles_benchmark.py` (50ms budget; ~21ms now).
- [x] **One box that searches everything** — the All search, first under Search and what it
      opens on, lists what Titles, Tags, Words and the wiki find for one text and hands the
      user on to the one that found it (`docs/plans/search-everything.md`, 2026-11-30).
- [x] **All in the other GUI suites** — its story, tag and word rows tapped, by click and
      by touch (`test_taps.py`); an All round trip in the leak tests (`-k leave_no`); and the
      settings matrix, which the overnight run of 2026-12-01 put it through: the docked
      on-screen keyboard there found the wiki's search box taking Escape for itself.
- [x] **All in the how-to** — `docs/how-to-use.md` names All and gives it a section; its
      pages regenerated, recorded and copied to the overnight machines (944887d3).
- [x] **All on the website** — the `search_all` beat in `search_story`'s place, the All
      screenshots and the page's words, with v1.0.0-alpha.17: `docs/plans/website-all-search.md`.

## Wiki reader (OKF integration)

The wiki is integrated as a top-level app screen. Remaining polish:

- [x] **In-wiki search** (commits 1540f77, ad28850, 1ac48bf) — wiki page search
      (title + heading) in the OKF reader, with result-list persistence and
      index-build failure recovery (`okf_reader/core/search.py`).
- [x] **Escape-back inside the wiki screen** (commits fe1d7bc, 601dcb4) —
      `WikiReaderScreen._on_key_down` routes window keys to the viewer and falls
      through to back handling: Escape (and the user-configured alternate
      Escape) backs out of an active search, then navigates back, and at the
      history root exits to the Barks Reader; Alt+Left backs too. Pinned by the
      escape/go-back tests in `test_wiki_reader.py`.
- [ ] **Async panel textures** — still open (checked 2026-07-20): the wiki
      reuses the app's image *selection* (`BarksPanelsImageProvider` wraps
      `ImageSelector`) but not its async *loading* — `PanelTextureLoader`
      serves five barks screens while `OKFViewer._update_background` runs
      fully on the UI thread, worst on encrypted zips (decrypt + PIL decode +
      PNG re-encode in `background_for`, then CoreImage decodes it *again*).
      Blocker is the synchronous okf `ImageProvider` contract (okf-reader
      can't import barks code): the viewer needs an async-friendly background
      API (texture-via-callback), after which the app-side provider can go
      off-thread via `PanelImageLoader` and drop the double decode.
      **Priority: low** — no perceptible lag on the dev machine (Greg,
      2026-07-20); a latent hazard for slower disks/CPUs, not a felt problem.
      Revisit only if a real stall is observed.
- [x] **Shared kv action-bar extraction** (2026-07-10) — one `ReaderActionBar`
      skeleton (`ui/action_bar.py` + `ui/action_bar.kv`, content-redirect
      pattern) now serves the main, comic, *and* document screens (the document
      bar dropped its stock-Kivy `ActionBar` idiom); screens declare only their
      own `BarButton`s. Style constants single-sourced in
      `core/reader_consts_and_types.py`. The wiki bar (generic okf-reader,
      Python-built) can't consume barks kv — instead its mirrored constants
      moved onto `TopBarSpec` style fields and `wiki_top_bar_spec` passes the
      shared values in, with tests pinning both ends against drift.

Known limitation (intentional, not a reader fix): links under the bundle's
`source/web` tier (inducks) don't navigate — they are raw scraped `.html`, not
`.md`. That's bundle curation, owned by the read-only `../barks-wiki` repo.

## Data completeness (`barks_fantagraphics`)

- [ ] **Locate the unlocated one-pagers** — 14 `_TODO = (0, 0, 0)` placeholder
      entries in `ONE_PAGER_LOCATIONS` (`comic_book_info.py`) mark one-pagers with no
      Fantagraphics volume and page yet, so they are skipped everywhere. The count:
      103 before the 2026-07-17 INDUCKS backfill (`b1dde680`), 27 after it, 22 with
      volume 30 (`6e8431d5`), 28 with six new one-pagers (`7517bf97`), 14 since
      `b3e391fa` (2026-10-26) located 14 in volumes 23, 27 and 28.
- [ ] **Reconcile date discrepancies** — 2 dates differ from Barrier's
      bibliography as of 2026-11-01 (The Victory Garden, Fishing Mystery: the
      report `uv run python parse_bibliography.py` prints them); 27 when
      `barks_bibliography.py` was generated, 15 until 2026-10-27, when 13 turned
      out to be covers matched to gag entries (`3090b37b`). `e1b31917` (2026-10-28,
      US #61's winter gag) did not change the count. Status in
      `experiments/bibliography/PLAN-one-to-one.md`.
- [x] **Tag data validation** — the last `NEED TO CHECK THESE` marker in
      `barks_tags_data.py` went with the Gyro split (`579da591`, 2026-10-08).

### Found while designing the data export (2026-12-31)

Counted from the modules at `4a7dc1c5`. The export (`docs/plans/barks-data-and-tools.md`, stage
2) works round the misleading values; the modules still hold them.

To check, by a person:

- [ ] **Two page counts** — "Let Sleeping Bones Lie" was paid for as 4 pages ($46) and Barrier
      has 14; "Whale of a Good Deed" as 14 ($161) and Barrier has 17.
- [ ] **Two issues with two dates** — FC 1095 is March 1960 for its cover and April for its
      stories, FC 1184 May 1961 and June. Barrier prints "Apr.-June 1960 ([March] 1960)" and
      "May-July 1961". The export uses the cover's.
- [ ] **Two issue dates that differ from Barrier's** — CID 1 is October 1957 here and
      "(December) 1957" there, FC 1150 is December 1960 here and "[(November) 1960]" there.
- [ ] **The year of 11 issues in `barks_bibliography.py`** — a range over the new year took the
      later year for its first month: US 4, "Dec.-Feb. 1954", is December 1954, and should be
      December 1953. So are US 8 to 36, every fourth, and FC 1047 and 1055. The fix is in
      `experiments/bibliography/parse_bibliography.py`, which writes the module.
- [ ] **Eighteen stories with no known payment** — six are explained in the plan. The other 12
      are late scripts, "A Day in a Duck's Life" (1970) to "Captains Outrageous" (1973). The saved
      pages of cbarks.dk stop at 1969: see whether the site has any for later years.

Values in the modules that would mislead someone who took them as they are:

- [ ] **Accepted dates that are not a record** — of the 281 payments with no amount, 270 have the
      submission date for the accepted date. `b1dde680` filled 102 rows in that way.
      Ten more have no date. The last, "Somethin' Fishy Here", has a real one, but only its month,
      September 1952, is known: the 1st is a stand-in. The export leaves out all 281.
- [ ] **Submission dates of the Pied Piper story** — both versions have January 1, 1959, and it
      was never submitted (`UNLISTED_ROLES`).
- [ ] **The issues of "Silent Night" and "The Milkman"** — WDCS 64 and 215, though Western
      rejected both and Barrier lists neither there.
- [ ] **Six covers with the issue "EX"** — they have a real one, but no member of `Issues`:
      Merry Christmas 39, Donald Duck Album 1 (two), Gyro Gearloose 1, Daisy and Donald 25,
      and Uncle Donald and His Nephews Family Fun 1.
- [ ] **"Uncle Scrooge and Donald Duck" 1 is `Issues.USA` in the bibliography** — that is
      Uncle Scrooge Adventures, another comic.
- [ ] **`FantaBook.title` and `num_pages`** — the title ends in the name of whoever made the
      scan, and the count may be of scans and not of the book's pages.

To decide before anything is released; the export marks each private until then:

- [ ] **Payments** — ask the owner of cbarks.dk.
- [ ] **Which stories and pages have a tag** — some came from INDUCKS, whose license is to be
      read (<https://inducks.org/bolderbast/xxlicence.html>: it is said to ask for credit, and
      for derived data to be shared alike), some from lists of cbarks.dk, everygeek.net and
      Peter Schilling's book.
- [ ] **The descriptions of the covers** — Barrier's own sentences, in a table the plan would
      release.
- [ ] **The words in `censorship-fixes.csv`** — 107 of the 274 rows quote the lettering.
- [ ] **Barrier's headings** in the bibliography, as he printed them.
- [ ] **The reasons for the corrected roles** in the bibliography — our own words, but they cite
      INDUCKS.

For a barks-wiki session:

- [ ] **`lint_quote_fidelity.py` reads the notes out of `barks_extra_info.py` as source text**,
      and stops with an error when it finds fewer than 50. The notes are now in
      `src/barks-fantagraphics/data/extra-info.md`, so it has to import `BARKS_EXTRA_INFO`
      instead, as `lint_db_note_drift.py` does.

## Speakers (cross-repo follow-ups in `../barks-ocr`)

The reader now carries the vision pass's speaker call (`SpeechText.speaker`,
`speech_speakers.py`, a `speaker` field + `speakers.json` sidecar in the Whoosh
index) and shows it on bubbles and as a word-search filter. What is left lives
in the OCR repo, which is read-only from here:

- [x] **Rebuild the shipped Whoosh index** (2026-09-19, `barks-ocr-whoosh-index
      main --volume 1-27 --ocr-index 1 --skip-missing-pages`): the index now
      carries the `speaker` field and `speakers.json`; the word-search GUI
      tests' row coordinate moved down 95px for the speaker chip stack.
      Skipped for having no prelim OCR at all: *Camp Counselor* (vol 9,
      pages 110-117), *Donald's Grandma Duck* (vol 9, 096-109), *Letter to
      Santa* page 078, *The Mines of King Solomon* page 035.
- [ ] **OCR the four gaps above** so they can join the index.
- [x] **`FRAGMENTS_TO_SUPPRESS` drift** -- `castoria`, `treatem` and
      `swelldorf` no longer occurred in the index (only `swelldorf-castoria` does),
      so barks-ocr's `--do-checks` failed before reaching the newer checks. Pruned
      2026-10-13. The list lives in this repo (`barks_fantagraphics/whoosh_barks_terms.py`);
      barks-ocr only imports it. Against the shipped index (2026-09-19) the fragment
      check now passes, and the run goes on to the next item's failure.
- [ ] **More term-list drift** -- the same run: `check_all_caps` fails on `u-235`, and
      `check_barksian_terms` logs `Treatem Nyce` as not found (it logs rather than
      fails). Neither is in the index as a term; find how the story spells them
      (a tokenizer split, or OCR text) before choosing between fixing the list and
      fixing the index. Also in `whoosh_barks_terms.py`.
- [x] **`vision_schema.py` imports the vocabulary** (barks-ocr `c79f181`) (roster, sentinels,
      `other:` prefix, key names, cap-colour and identified-by options) from
      `barks_fantagraphics.speech_speakers` instead of defining its own copy.
- [x] **`tools/speech_script.py` reads `speech.speaker`** (barks-ocr `396b383`) and drops its
      raw-JSON workaround for the speaker.
- [ ] **Filter on `other:` speakers** — the long tail (1,000+ values) is not
      offered as chips; the top N by count could be.

## Naming consistency (cross-repo — deferred)

> ⚠️ **Not low-risk.** These names are public API consumed by the sibling repos
> `../barks-ocr` and `../barks-comic-building` (~36 files). A rename is a
> coordinated, breaking, 3-repo change — do it deliberately, all at once, not
> piecemeal.

- [ ] **`srce` → `source`** — about 1,200 in-repo occurrences, baked into public
      `ComicsDatabase` / file-path resolver method names.
- [ ] **Normalize `upscayl` spelling** — `upscayl` / `upscayled` / `upscaled`
      used inconsistently. Note: "Upscayl" is a real tool, so `upscayled`
      ("processed by Upscayl") may be a deliberate coinage — confirm intent
      before flattening to `upscaled`.

## Fullscreen / window management (robustness — deferred)

> Surfaced while adding monitor-safe fullscreen sizing to the wiki reader
> (`WikiReaderScreen._apply_viewer_sizing`). The wiki fix deliberately avoids
> these patterns (no second `WindowManager`, no cross-object state reach); the
> pre-existing hazards below remain in the main/comic screens and want a
> separate consolidation pass.

- [x] **Two `WindowManager` instances over one global `Window`** (2026-07-09) —
      unified onto a single shared `WindowManager` instance, constructed in
      `barks_reader_app._build_screens` and injected into both `MainScreen` and
      `ComicBookReaderScreen`. Per-transition completion callbacks moved from the
      constructor to a `WindowModeCallbacks` bundle passed on each `goto_*` call,
      so one manager can serve both screens. With one shared geometry store, the
      cross-object seeding coupling is **gone**: `seed_`/`clear_windowed_restore_geometry`
      (screen + `ComicReaderManager` passthroughs + `MainScreenWindowHelper` calls)
      were deleted. See the design in `docs/plans/windowmanager-unification.md`.
      Remaining: the "Duplicated / drifted toggle policy" item below (Fragility #4).
- [x] **Cross-object window-state coupling** (2026-07-09) — investigated: it is
      *load-bearing*, not a bug. `MainScreenWindowHelper` seeds the comic reader's
      `WindowManager` with the current windowed geometry before the main screen
      goes fullscreen, so a comic opened while the window is already fullscreen can
      still restore the window on a comic→windowed toggle. Renamed the methods to
      `seed_`/`clear_windowed_restore_geometry`, documented the contract at both
      ends, and pinned it with tests. True decoupling (a single shared geometry
      source) is folded into the WindowManager-unification item below.
- [x] **Restore assertions can crash** (2026-07-09) — `restore_saved_size_and_position`
      asserted non-sentinel size/pos; reached without a prior save (app started
      already fullscreen) it raised, and silently restored garbage under `-O`.
      Now guards via `WindowState.is_unsaved()`: skips the geometry restore and
      just finishes the windowed transition. Tested in `test_window_manager.py`.
- [x] **Duplicated / drifted toggle policy** (2026-07-09) — the toggle scaffolding
      (`toggle_screen_mode`, the goto + scheduling logic) is extracted into a shared
      `WindowModeController` (`platform_window_utils.py`); both `MainScreenWindowHelper`
      and `ComicBookReaderScreen` construct one and delegate, keeping only their own
      completion callbacks. The `"Fullscreen"`/`"Windowed"` button label + icon swap is
      centralized in `set_fullscreen_button` (`action_bar_helpers.py`). Note: the
      remaining `"Fullscreen"` literals in the `.kv` files are static initial values;
      `FullscreenEnum` (the geometry-state enum) is a distinct concern, left as-is.
      Covered by `TestWindowModeController` + `TestSetFullscreenButton`.
- [x] **Double-press toggle resolves both presses the same way** (2026-07-20) —
      fixed via the scoped in-flight target-mode tracking: `WindowManager`
      records each transition's heading (`_begin_transition`/`_end_transition`,
      sequence-guarded so an older overlapped transition can't erase a newer
      command's target) and exposes `is_fullscreen_target()`; `toggle()` reads
      that instead of `is_fullscreen_now()`, and the `goto_*` guards use it too
      (a duplicate same-direction command defers its finish callback behind the
      pending flip rather than starting a second transition). Race pinned by
      `TestDoublePressToggle` in `test_window_manager.py` with a queued fake
      Clock modelling the one-frame flip delay.
- [x] **Stale backend restore still resizes the window** (2026-07-21) —
      `WindowBackend.schedule_restore` now returns a cancel handle (both
      backends; Win32's covers whichever of its two stages is pending), and
      `goto_fullscreen_mode` cancels every scheduled restore it supersedes,
      retiring their transitions so no phantom pending-restore blocks later
      geometry saves. A windowed transition the fullscreen command outruns
      *before* backend scheduling retires itself via an `is_fullscreen_target`
      check in `restore_saved_size_and_position` (which also stops the
      no-saved-state branch firing windowed callbacks at a fullscreen window).
      `_finish_restore`'s fullscreen guard stays as belt-and-braces for an
      event that fired before its cancel landed. Covered in
      `TestInterleavedTransitions`.

## Windows distribution (end-user friction)

> Surfaced by the first tester download (2026-07-21): Defender flagged the
> v1.0.0-alpha.2 exe mid-download as `Program:Win32/Wacapew.C!ml` — the
> classic low-confidence ML false positive on Nuitka onefile binaries. The
> website Troubleshooting tab documents the user-side workaround (Protection
> history → Allow); these are the producer-side fixes.

- [ ] **Submit each release exe to Microsoft as a false positive** —
      https://www.microsoft.com/en-us/wdsi/filesubmission ("Software
      developer"), attaching `barks-reader-win.exe` and citing: Nuitka-compiled
      open-source Python app, repo link. Cleared verdicts ship to all Defender
      users via cloud updates within days. Per-file-hash, so this is a
      **per-release chore** until the exe is code-signed — candidate for a
      step in the README Deployment checklist once it proves routine.
      Optional aid: check/upload the exe on VirusTotal first and cite the
      result in the submission.
- [ ] **Windows code signing** — the real fix, same shape as the macOS item
      below: an OV certificate still has to accrue SmartScreen reputation,
      an EV certificate (a few hundred US$/yr) largely bypasses it
      immediately. Would also unlock signing in CI. Decide alongside the
      macOS signing item if the tester pool grows.

## macOS distribution (end-user friction — investigation)

> Surfaced by the Nuitka migration (2026-07-14). The macOS build ships a zipped
> `.app` (Nuitka `--mode=app`; onefile is impossible with pyobjc in the tree,
> and the bundle is correct for a GUI app anyway). The current install flow
> mirrors the Linux one — `.app` in its own folder, data zips beside it,
> Gatekeeper "Open Anyway" — which works but is un-Mac-like. See the
> "Installing the Standalone App on macOS" section of README.md for what users
> currently endure. Priority order if smoothing this for strangers:

- [ ] **Code-signing + notarization** — the single biggest friction remover:
      kills the Gatekeeper "Open Anyway"/`xattr` step. Needs an Apple Developer
      ID (~US$99/yr) plus `codesign` + `notarytool` steps in `scripts/build.sh`
      / CI. Independent of everything else.
- [ ] **Mac-native data locations + prompting installer** — anchor compiled-mode
      config/data in `~/Library/Application Support/barks-reader` instead of
      beside the `.app` (macOS branch of `get_app_exe_dir()` /
      `ConfigInfo._get_user_app_config_dir`), and have the first-run installer
      *prompt* for the data zips (or check `~/Downloads`) rather than requiring
      them pre-placed. Lets the `.app` live in `/Applications` like a normal
      app. The only item that touches app code; keep Linux/Windows behavior
      unchanged.
- [ ] **DMG packaging** — `hdiutil` in build.sh to produce the familiar
      drag-to-Applications disk image instead of a bare zip. Cosmetic; a few
      lines in CI; lowest priority.

## Title view layout

- [ ] **Title over the info lines on a narrow, tall window** — seen 2026-10-11 while
      checking the goto-page row (4f640223): at 700x1300 on the nested probe display,
      the story title (`main_title_label`) is drawn over the "1st Issue / Submitted /
      Payslip / Source" lines (`title_info_label`), for both Lost in the Andes! and The
      Firebug. At 900x1300 and 900x1000 they do not touch. The font sizes are chosen by
      window height alone (`font_manager.update_font_sizes`: the large group above
      1090 px), not width, so a narrow window over that height gets the large fonts in
      too little width; that is the likely cause, not yet confirmed. To reproduce: boot
      the probe with `BARKS_PROBE_SCREEN=700x1300` onto any story. No GUI test runs that
      size.

- [ ] **Pictures and pages that show the old title view** — since 2026-11-10 an untitled
      story's title view has its assigned name under the issue heading, the reader's top
      bar shows the same two lines, and on the two-page spread the picture sits a fixed gap
      under the heading (centred, and larger, for a title without notes) with the notes
      level with the portal's top. What was made before then still shows the old view:
  - [ ] **The in-app How To pages** — `docs/how-to-use.md` gained two passages on untitled
        stories, and its peek-toggle entry says the eye is on the single page only (the
        spread lost it the same day). Regenerate the pages into
        `Various/documents/how-to` (`uv run scripts/generate_how_to_pages.py --output-dir`,
        which lays the text over the backgrounds listed in `scripts/page_backgrounds.py`),
        record them (`uv run scripts/generated_files.py --record how-to`), and ship them in
        the next data pack. The text fills its seven pages (the last is three-quarters
        full at a line height of 1.38): an eighth needs an eighth background listed. Since 2026-11-19
        the pages are restyled (`scripts/how-to-style.css`: coloured section bands, boxes,
        the two things a new reader cannot guess alone on page 1 with marked-up
        screenshots). The three `docs/how-to-*.jpg` screenshots are
        cut from `website/screenshot-title-view-single-page.jpg` and
        `website/screenshot-reading-a-story.jpg`: remake them when those are re-shot.
  - [ ] **The README screenshots** — `website/screenshot-selecting-a-title.jpg` and
        `website/screenshot-reading-a-story.jpg` if they show an untitled story or the
        spread's title page; `website/screenshot-main-window.jpg` if a title is selected.
  - [ ] **The website screenshots and videos** — the title-view and reader pictures on
        `website/app.html`, and any demo clip that passes through a title view on the
        spread (`record_demo.py`).

## Tree view

- [x] **A full history behind Go Back** — Go Back kept one node and so swapped between the
      last two. Built 2026-11-25: a capped stack of tree paths that records jumps and not
      arrow steps, undoes a Collapse, and remembers the story an Enter elsewhere walked
      from. Plan: `docs/plans/back-history.md`. Still to judge on the TV: whether the
      stops it makes are the ones wanted.

- [ ] **Revisit: should a closed sibling forget its open sub-branches?** — from a talk on
      2026-11-05; the user is to judge this from using the app on the TV. Opening a node
      collapses its open siblings and nothing else (`TreeViewManager._close_siblings`), which
      looks right for a six-key remote and is to stay. But only the sibling itself closes:
      what was open under it stays marked open, so reopening the sibling should bring its old
      sub-branch back, and a remote then steps through those rows to get past it. Collapse,
      go-to-title and Go Back instead close everything underneath
      (`TreeViewScreen.deselect_and_close_open_nodes`), so a group can reopen long or clean
      depending on how it was last closed. For keeping it: you return to where you were, which
      helps when moving between a few years or series. Read from the code, not yet seen in the
      running app. If it is to go, the change is small: `_close_siblings` also closes each
      sibling's open descendants. The rule itself has mock-only unit tests, and any change
      should come with a GUI test.

## Reading features (suggested 2026-11-19)

Six features were suggested on 2026-11-19. Two are done: read and unread state (a dot on
each story's row, *Continue reading*, *From not yet read*, the count on *By the Numbers*;
a visit of under a minute counts for nothing) and *November in Barks* (the current month's
stories under *Reading*). The rest, and what those two left behind:

- [ ] **Offer the next story at the last page** — at a comic's last page, offer the story
      that follows it (in the list it was opened from, or chronologically), so a reader with
      a remote need not go back to the tree. The smallest of these. The read state
      (`core/read_state.py`) lets it skip stories already finished.
- [ ] **Panel-by-panel reading** — step through a page one panel at a time in the comic
      reader, each panel filling the screen, for a TV seen from across the room. The biggest
      job. Not yet checked: how well the panel-segment data orders the panels of an
      irregular page (splash panels, insets, panels that span rows).
- [ ] **Your own lists** — a "My list" node under *Reading*, with add and remove on the
      title view, beside the curated *Playlists*. Needs a stored list, and a way to add
      with the remote's six keys.
- [ ] **Idle picture show** — after a time with no key pressed, show a slow run of panels
      and splash pictures full screen, for a TV left on; any key returns. The 69 splashes of
      *Splashes* (`scripts/splash_choices.txt`) are the ones to start with.
- [ ] **Browse by original issue** — the tree groups stories by series, then year range,
      then title; it never shows one comic book as it was sold. A node per issue would
      matter most for *Uncle Scrooge*, the *Donald Duck* issues and the giants, where an
      issue holds several stories. Not yet checked: whether the data records the printed
      order of the stories within an issue.
- [x] **Does a word-search hit open at the bubble's page?** — it did, one press short: the
      title view offered the page, ticked. Since 2026-12-24 a pressed *bubble* (word search
      and the speech indexes) opens the comic there at once; a story's row, which may list
      several pages, still stops at the title view.
- [ ] **The tour's word-search clip, at the next release** — filmed again on 2026-12-24 with
      a bubble opening the comic at once, but not put on the website, which shows
      v1.0.0-alpha.17. With the release that has it: `uv run scripts/record_demo.py
      --stitch`, commit the poster and chapters it writes, then
      `bash scripts/upload-website-videos.sh`. Or film the whole tour again: the Atlas,
      *Dollars and Cents* and *Sound Effects* are in no clip.
- [ ] **A picture's arrow could offer the picture's page** — looked at 2026-12-24 and not
      taken up. The arrow on a top-view or fun-view picture goes to the story, but some
      2,400 of the 3,900 picture files are named by volume page and panel (`031-5.jpg`;
      the *Censorship* folder and some silhouettes by comic page, `22-8.jpg`), and all but
      one of those is a page of its comic. `scripts/find-splash-pages.py` has the mapping.

Left over from the read marks and *November in Barks*:

- [ ] **See the "submitted today" line in the running app** — the line that names a story
      submitted on today's date ("Submitted 69 years ago today: The Golden River") has only
      been run by unit tests: a GUI test would meet it on some days only, unless the app
      can be told the date. Open the node's *Submitted in* group on a day a story was
      submitted (in November: the 21st, 23rd, 24th, 26th, 27th and 30th, among others) and
      look. The *On sale in* group has had a GUI test since 030780a1.
- [ ] **What the GUI tests of these still leave out** — the dot's drawing and its place at
      the right edge (pixels: for the eye, or a screenshot check), the month node's top
      picture, and the order of the nodes under *Reading*. The marks themselves, the read
      count and the one-minute rule are tested through two log lines (030780a1).
- [ ] **The read mark on the two-page spread** — the dot sits at the tree's right edge,
      inside the scrollbar (9a8acce0); seen only on the single page. Look at it on the
      spread and at 4K.
- [ ] **A list that is open goes stale** — a story read from *Continue reading* or a
      *Choose for me* node keeps its row, with its new dot, until the node is closed and reopened.
      Left on purpose: rebuilding the list would move or re-roll the rows just looked at.
      Revisit if it reads as a fault on the TV.
- [ ] **The month node over a month's end** — it is named and filled when the tree is
      built, so an app left running into the next month shows the old one until restarted.
- [x] **The in-app How To pages** — regenerated from `docs/how-to-use.md` on 2026-12-24,
      with its passages on the read marks, *Continue reading*, *Only stories not yet read*,
      the one-minute rule and the month node, and that a pressed bubble opens the comic.
- [ ] **The website** — `website/app.html` mentions none of these.

## Fan features (ideas, 2026-12-12)

A "think big" list made on 2026-12-12: what a Barks fan might want that the Reader does
not have. These are ideas, not plans: none has been sized or checked against the data, and
each needs a plan under `docs/plans/` before any work. Most lean on data the Reader already
holds: speech bubbles with their speakers, panel segments, the Locations index, submission
and on-sale dates, the censorship overrides, the wiki and the reading history.

Suggested order to look at them: *Subscribe in real time* (the most original, and it builds
on the month node's dates), the quizzes and merit badges (the cheapest fun for the TV), then
the atlas (the biggest visual addition).

Living in Barks's time:

- [ ] **Subscribe in real time** — pick a start date, say January 1948, and the Reader
      "delivers" each issue on its on-sale date, at real pace or sped up ("Your copy of
      *Walt Disney's Comics and Stories* #140 has arrived"). The library becomes a serial
      again, as its first readers met it. Builds on the dates behind `core/this_month.py`.
- [ ] **The newsstand** — "Browse by original issue" (under *Reading features* above) taken
      further: a rack for any month, with its covers, the 10 cent price in today's money and
      what Barks was drawing at the time.
- [ ] **Barks at the drawing board** — a year-by-year view of his life beside the work:
      what he submitted, what he was paid, where he lived, which stories were on his desk
      together.

The world as a place:

- [x] **An atlas** — a world map with pins for Tralla La, Plain Awful, the Klondike and
      Cibola, from the *Places* tags (where a story is set), not the Locations index (places
      spoken of). Arrow keys step between pins and Enter lists the pin's stories. Needs a
      place on the map for each tag, set by hand. The build plan is `docs/plans/atlas.md`;
      the place tags it stands on were reviewed and applied in
      `docs/plans/atlas-place-tags.md`, 2026-12-12. *Built 2026-12-14: The Stories → Atlas;
      the plan records each stage, and what is left for later.*
- [ ] **Scrooge's life, as Barks told it** — a timeline inside the stories' world, each
      fact (the Klondike, the Number One Dime, the first bin) linked to the panel that
      established it.
- [x] **The ledger** — every sum of money spoken in a bubble, in today's dollars, and a
      chart of how Scrooge's stated fortune grows. Planned 2026-12-23 as a curated
      screen without the chart, since the fortune does not grow: `docs/plans/ledger.md`.
      *Built 2026-12-24: The Stories → Dollars and Cents; the plan records each stage, and
      what is left for later.*

New ways to read:

- [ ] **Radio play** — "Panel-by-panel reading" (under *Reading features* above) with each
      bubble read aloud in a voice per character, since the speaker of each bubble is known.
      A bedtime mode for children. The wildest of these: it rests on the reading order of
      panels and of bubbles within a panel, neither yet checked.
- [ ] **Commentary track** — a toggle that puts margin notes beside a page: real-world
      sources, reused gags, later sequels, what the censors changed. The wiki holds much of
      this; it would need anchoring to pages.
- [ ] **Before and after** — a slider over a restored panel, the Fantagraphics version
      against the original.
- [ ] **Artist's edition** — a filter that strips the color and leaves the line art.

Play:

- [ ] **Quizzes with the remote's six keys** — "Who said it?", "Which story is this panel
      from?", "Guess the year from the drawing", and a panel puzzle of the day.
- [ ] **Junior Woodchuck merit badges** — awards, with the Woodchucks' absurd titles, for
      reading every Gyro story, every ten-pager of 1952, a whole volume. The read state
      (`core/read_state.py`) makes this cheap.

Looking across the whole corpus:

- [ ] **A character through time** — Donald or Scrooge, one panel a year, with a scrubber
      from 1942 to 1963, the last year the volumes have a story he drew. Planned 2027-01-02,
      as any two years side by side: `docs/plans/through-the-years.md`.
- [x] **A wall of sound effects** — a screen packed edge to edge with Barks's lettering, one
      tile for each of some 670 sound words, the most used first; Return opens the story.
      Layout agreed 2026-12-24: `docs/plans/sound-effects-wall.md`.
      *Built 2026-12-25: The Stories → Sound Effects; the plan records each stage, and what is
      left for later.*
- [x] **A wall of characters** — the same screen, with a face for each of some 400 characters,
      from Donald to those with one line. The tiles are cut round the character, and any can be
      fixed by hand. Planned 2026-12-27, after a trial of 30: `docs/plans/character-wall.md`.
      *Built 2026-12-28: The Stories → Explorations → Characters.*
- [x] **A wall of signs** — the same screen, for the signs, labels and newspapers in the
      scene. It needs choosing by hand: most of the 5,162 are a word or two, and about 570
      have five words or more. The 495 chosen: `docs/plans/sign-wall.md`.
      *Built 2026-12-28: The Stories → Explorations → Signs and Headlines.*
- [x] **Donald's insults** — quotes and not pictures ("you chili-fed crook"), so a curated
      list built as *Dollars and Cents* is. Finding them is the work: a rough pattern gets
      about 50 of Donald's, some of them false, and misses many. Planned 2026-12-28 as one
      chapter of a list of the best lines of all the stories: `docs/plans/quotable-ducks.md`.
      *Built 2026-12-29: The Stories → Explorations → Quotable Barks, whose chapter "Insults
      and Threats" has them.*
- [ ] **A story's score** — a strip for each story: panels a page, who speaks when, how
      dense the talk is, so the rhythm of a ten-pager can be seen.
- [ ] **Lineage** — for each story, what it led to: Don Rosa's sequels, the *DuckTales*
      episodes made from it, the boulder in *Raiders of the Lost Ark*.
- [ ] **The world behind the stories** — the real places, people, legends and books Barks drew
      on: the Klondike, Cibola, Hiram Bingham, *The Rime of the Ancient Mariner*. Each has a
      few lines, a panel and its stories. The wiki's glossary has well over a hundred entries
      to start from.
- [ ] **More walls** — ideas of 2027-01-02, each to be picked by hand as the others were. A model
      has scored every panel for 25 things that may be in it (the panel tags); the scores are
      unchecked, and the terms of the model are still to be read, so they are only for finding
      panels to pick from. The counts are of panels scored 0.8 or more.
    - [ ] **Pictures on the wall** — the paintings and portraits hanging in Barks's rooms, which
          most readers go straight past: about 360 panels. The one to do first.
    - [ ] **Boats** — from rowboats to galleons: about 2,700 panels, so it needs hard choosing.
    - [ ] **Landscapes** — mountains, rivers and lost valleys, with little or no talk over them.
          Some are already on *Splashes* or *Silhouettes*.
    - [ ] **Inventions** — Gyro's machines and everyone else's. Nothing marks them yet, so
          finding them is slower.
- [ ] **Ask in plain words** — "the one where Donald is a night watchman", answered by a
      search on meaning over the bubbles and the wiki, and "more like this" on a title view.

## Architecture / testability

- [ ] **`ViewPipeline` never removes its panels-source listener** — from the code review
      of 2026-11-08; left as a note on 2026-11-09. The constructor registers
      `_rebuild_fun_titles` with `file_paths.add_panels_source_listener` and nothing
      removes it, so a pipeline stays alive as long as the shared `ReaderFilePaths` and
      rebuilds its pool on every source change. Harmless today: the app builds one
      pipeline (`ui/main_screen_components.py`). It matters if a pipeline is ever rebuilt
      over the same settings, or tests share real settings: then give the pipeline a
      `close()` that removes it (the file paths need a remover). The listener also
      rebuilds only the fun pool, so the top, fun, title and search images already picked
      still point into the old source until the next render picks again.
- [ ] **Architecture deep-dive** — run the `improve-codebase-architecture`
      exploration to find shallow modules to deepen and untested seams to
      surface across the codebase. A first survey (2026-10-21: file size, radon
      complexity, distinct `self` attributes per class, `noqa` and pyrefly-baseline
      density, 12-month churn) produced the five items below (one of them, the `OKFViewer` split, since done) and the
      `render.py` round in Done. The generated data modules (`barks_bibliography.py`,
      `barks_tags_data.py`, `whoosh_barks_terms.py`, the title tables) are big but
      are tables, not logic, and were left out. The `python-architecture` skill's
      proposal step (issues, then a strategy table, then confirmation) is the way
      to start each one; a golden dump of real output before and after, as the
      `render.py` round used, is the proof where the code is pure.
- [ ] **`barks_reader/ui/search_screen.py` — a class per search pane** — begun
      2026-11-21, three steps of six done. `SearchScreen` was one class of 2,314
      lines and 169 methods: the title, tag and word searches, the said-by, era and
      scope filters, and 676 lines of key handling, the largest part and the most
      tangled (20 references into the tag code, 18 back). Done: the nineteen small
      widget classes are `ui/search_widgets.py`, with their kv rules; where the
      keyboard is is one `SearchFocus` (`core/search_focus.py`) that a part of the
      screen can be handed; and the speaker filter is `SaidByFilter`
      (`ui/search_said_by.py`), which showed the pattern holds: a class the screen
      owns, given the focus and four callbacks. `search_screen.py` is about 2,400 lines,
      from 2,695. Left, each to take its own key handling with it, or it gains
      nothing: the era and scope rows (with the panel-row keys); the word pane
      (list, basket, suggestions, results); the tag pane, last and hardest, where
      `_handle_tags_enter_by_key` should be split by the kind of chip focused. The
      screen would keep the mode switch, the title search, the result rows' focus
      and the background image. The cost is the tests: `test_search_screen.py`
      builds the screen without its constructor and sets its fields by name, so
      each step renames some and `_make_bare_screen` must build each new class.
      Nets: that file, `test_search_state.py`, the search and tap GUI tests.
- [ ] **`scripts/validate_barks_reader_core.py` — a package of phases** — 2,772
      lines, 13 phases, 78 top-level defs, one 172-line title-files check
      (`_validate_title_files`), 64 `noqa` of which 43 are SLF001 reaching into
      `SystemFilePaths`' private path attributes. One module per phase in a package
      under `scripts/`, sharing a context object; the SLF001 count says
      `SystemFilePaths` wants a public iterator over its files so the validator stops
      reaching in. `scripts/tests/` covers it, and it runs nightly rather than as a
      gate, so it is the lowest-risk of the five.
- [ ] **`barks_reader/ui/comic_book_reader.py` — lift the page-ready state
      machine** — `ComicBookReader` (64 distinct attributes) and
      `ComicBookReaderScreen` (66) mix page loading, the pending-page poll
      (`_start_pending_poll`, `_poll_pending_page`, `_arm_reveal`,
      `_reveal_on_timeout`) and the fullscreen and windowed choreography
      (`_goto_fullscreen_on_comic_read`, `_exit_fullscreen`,
      `_finish_closing_once_laid_out`). The poll-and-reveal state machine is a core
      module with a `loguru_sink` test; the window transitions can join
      `app_window_geometry.py`.
- [ ] **Smaller, mechanical** — `core/filtered_title_lists.py` `get_title_lists`
      (radon 23) is 100 lines of near-identical lambdas: one series-and-year filter
      helper with a fold-years parameter collapses it. `core/view_pipeline.py`'s 52
      methods are two concerns, the top-view image and the bottom fun image, and
      could be two classes behind the one facade.
- [ ] **Make wide signatures keyword-only** — 62 functions take more than 5
      positional params (PLR0917, surfaced when ruff 0.16.0 stabilized the rule;
      now ignored in `.ruff.toml` alongside PLR0913). The rule's implied fix —
      bundling params into config objects — is the *wrong* one here: the hits are
      overwhelmingly dependency-injection constructors, and many collaborators is
      the pattern we chose. The right fix is a bare `*` in the signature, making
      them keyword-only at zero design cost. Do it incrementally, worst first:
      the 15 signatures with 8+ positional params, i.e. `NavigationCoordinator`
      (10), `show_error_popup` (10), `OKFViewer` (10, okf-reader; done 2026-11-21),
      `MainScreen` (9), `MainScreenWindowHelper` (9),
      `scripts/make_one_pager_mosaic.py` (9). Then fix any positional call sites
      the `*` breaks. Most already pass by keyword (`NavigationCoordinator` is
      all-keyword in both prod and tests), but `MainScreen` is constructed
      positionally with 9 args in `BarksReaderApp._build_screens` — the concrete
      transposition hazard, and the best place to start.
      Re-list current hits with `uv run ruff check . --select PLR0917`.
- [x] **GUI acceptance harness + deterministic dev mode** — built 2026-09-15 as
      the GUI suite (`tests/gui/`, `scripts/gui_driver.py`, `run_gui_tests.sh`):
      seeded RNG (`BARKS_READER_RANDOM_SEED`), a pinned nested screen, a scratch
      profile per test and the app's log markers as the oracle; only the
      in-process autopilot rung was dropped as unneeded. Plan and what was built:
      `docs/plans/gui-testing-deterministic-mode.md`.

## Testing (property-based & mutation)

> Infra landed: Hypothesis dev/ci settings profiles (root `conftest.py`), a
> `test_properties.py` in each of the reader (comic layout, saved page, year ranges,
> hyphen engine, log markers, the Kivy escapers, the Statistics and history JSON,
> the goto offer, image history, the search baskets, scroll reveal, index text),
> barks-fantagraphics (speech markup, tag queries, alpha split, panel geometry, the
> tokenizer) and comic-utils (panel reading order, inflation) packages, as of
> 2026-10-21, plus `test_wiki_integration.py` (`story_slug`) and
> `test_search_query.py`, and mutmut mutation testing (`scripts/mutmut.sh`,
> backlog in `docs/mutation-testing.md`).
> Every item below is done (2026-10-21); what remains is keeping the properties
> and the mutmut survivors moving together: properties assert *behaviour*, so
> they kill far more mutants than example tests.

- [x] **GUI and window coverage on Windows and macOS** — the GUI suite was X11-only and
      the Win32 window code tested only with mocks, so the window-shrink class was
      invisible where most of that code runs. Four steps, each useful alone, all done
      2026-09-23: geometry markers, real Win32 calls in Windows CI, the GUI suite on the
      Windows VM with real `SendInput` injection, and a data-pack-free key-and-window
      check on every CI build leg (macOS's only regular coverage). Plan and what remains:
      `docs/plans/cross-platform-gui-tests.md`. The GUI suite on macOS (a `gui_probe.py`
      backend, run on the VirtualBox guest with software OpenGL; whole suite clean
      2026-10-01, a real Mac untried): `docs/plans/macos-gui-tests.md`.

- [x] **Shared Hypothesis strategies** — **DONE (2026-10-21)**:
      `src/barks-reader/tests/unit/strategies.py`, reached through the unit tests'
      `conftest.py` putting their directory on `sys.path`: `titles()`,
      `comic_titles()`, `article_titles()`, `fanta_infos()` (the real table), `tags()`,
      `tag_groups()`, `tag_categories()`, `year_ranges()` (ordered pairs in the Barks
      span), `page_maps()` (the one copy; `test_properties.py` and the tracker machine
      draw on it) and `destinations()`, one of every `Destination` kind.
      `test_navigation_properties.py` fails when a kind is added and not built there.
      Not done, nothing needs them yet: `comic_book_info()` and `intspan` page ranges.
- [x] **Burn down the mutmut survivor backlog** — **DONE (2026-07-26)**: ~1523 →
      363 survivors across all 37 modules, every remainder triaged as not worth
      killing (log/message wording, recorded equivalents, dead code, and
      `comic_book_loader`'s timing-only scheduling mutants). No known killable gap
      is left in `core/`. Ten modules are at zero. Full write-up, per-pass tables and
      equivalence tables in `docs/mutation-testing.md`.
      **The 363 was derived** — a sum of seven separately-scoped runs, not one
      measurement; the full sweep below measured 361. The no-test mutants (436 then)
      are untouched by this and are the GUI suite's ground (`BARKS_PROBE_COVERAGE`).
      Five real bugs came out of it: a `dedent` that silently did nothing once the
      interpolated path wrapped, a dead `SettingsNotifier._on_change` field, an
      unreachable `story_page_title` branch, and two swallowed-error bugs in
      `comic_book_loader` (archive-open errors escaping the loader thread, and the
      *unexpected* `IndexError` never reported).
      The passes, all triaged down to equivalents-only:
      - **Pure-logic pass** (2026-07-26, two rounds): `collection_page_groups`
        (53→0), `reader_utils` (50→4), `filtered_title_lists` (22→1),
        `hyphen_break_engine` (19→6), `reader_formatter` (56→9) — **200→20**.
      - **Big-cluster pass** (2026-07-26): `navigation.tree_spec` (184→1),
        `system_file_paths` (131→41), `comic_book_loader_platform_settings`
        (110→26), `image_selector` (104→35), `fantagraphics_volumes` (69→14) —
        **598→117** over 1851 mutants (93.6% of checked mutants killed). Of the
        117, 40 are one equivalence class in `system_file_paths.__init__` and 23
        are log wording; the rest are itemised as equivalents in the doc.
      - **Plumbing pass** (2026-07-26): `reader_settings` (41→6),
        `archive_page_image_source` (59→11), `screen_metrics` (27→8),
        `comic_reader_manager` (22→9), `reading_history` (17→10),
        `reader_file_paths` (37→21) — those six are **done** (203→65, the usual
        equivalents-and-log-wording floor). `comic_book_loader` (184→155) and
        `view_pipeline` (148→112) were only **partially** burned down.
      - **Never-swept pass** (2026-07-26): `platform_info` (45→3) and
        `wiki_integration` (44→10) — the two largest modules no round had
        touched, both now **done** with all 13 remaining triaged as equivalent.
        `platform_info`'s 45 were **entirely fake**: its tests used
        `patch.dict(os.environ, ..., clear=True)`, which strips mutmut's own
        `MUTANT_UNDER_TEST` so the trampoline always ran the original body —
        and also killed the pre-flight check, aborting any run scoped to that
        module. Recorded as trap 3 in the doc; **check it before believing any
        survivor count from a module whose tests touch `os.environ`.**
      - **Small-module tail pass** (2026-07-26): the last 17 backlog modules
        swept together — **99→28** over 1129 mutants (97.1% of checked mutants
        killed). Nine went to zero (`user_error_messages`,
        `reader_file_paths_resolver`, `image_pipeline`,
        `special_overrides_handler`, `reader_palette`, `config_info`,
        `comic_book_info`, `settings_notifier`, `navigation.navigation_model`);
        all 28 remaining are triaged in the doc. **This finishes the backlog
        table** — no module on it is unswept. Two source fixes came out of it: a
        `dedent` that silently did nothing once the interpolated path wrapped (so
        long Fantagraphics directories rendered every dialog line indented), and
        a dead `SettingsNotifier._on_change` field. The transferable trap:
        `pytest.raises(match=...)` is a *search*, so mutmut's `XX…XX` string
        mutants pass tests that look like exact matches — anchor with `^…$`.
      - **`view_pipeline` pass** (2026-07-26): **111→23** over 429 mutants
        (94.6% of checked mutants killed) — **done**, all 23 triaged (20 log
        wording, 2 `__init__` values overwritten within `__init__`, 1 argument
        that duplicates the dataclass default). The plumbing pass called this one
        "spread thin across ~20 methods with no single lever"; the shape was right
        but the lever existed. All those methods hang off **one ordered
        `(predicate, handler)` dispatch**, and an ordered dispatch is invisible to
        per-handler tests: flip a predicate's `==` to `!=` and an earlier entry
        matches instead, so the handler still runs and every existing test still
        passes. Stubbing each image source to a distinguishable filename and
        comparing all 47 `ViewStates` against a literal state→image table killed 30
        at once. **Generalise: when control flow is an ordered table, test the
        table, not its rows.** No source changes were needed, but it found several
        untested behaviours — the whole covers→"All Covers" redirect, the
        `ON_HISTORY_NODE` visibility flag, both of `render`'s flags
        (`preserve_top_view`, `force_fresh_fun_image`), and the search screen's
        anti-repeat reroll loop.
      - **`comic_book_loader` pass** (2026-07-26): **156→97** over 407 mutants
        (75.8% of checked mutants killed) — **done**, all 97 triaged. The lowest
        score of any finished module, and honestly so: **78 of the 97 are log or
        exception-message wording**, because this module narrates a whole background
        load. Of the rest, 14 are prefetch-scheduling mutants that are *timing-only*
        — the shared `load_iter` resumes where it left off and `submitted` enforces
        exactly-once, so `continue`→`break` costs one submission slot for one round
        and self-heals; pinning them would mean asserting a thread schedule. **Two
        real bugs came out of it, both "the error never reaches the user":**
        `image_source.open()` sat outside the guarded block, so a missing or
        truncated volume raised straight out of the loader thread — no
        `on_load_error`, no dialog, just a comic stuck loading; and the `IndexError`
        handler set `load_error` only in its `else`, so the *unexpected* index error
        (the one worth surfacing) was logged and silently swallowed. The second was
        found by a new test failing against the first fix. Also extracted
        `_retained_image_stats()` out of the `[mem]` log line, taking that cluster
        15→1 without pinning any wording.
      **The mutmut backlog is finished.** Every module has been swept and every
      remaining survivor triaged. Worth noting for future rounds: *neither* of the
      two modules predicted to "need a test-harness build" actually did.
      `view_pipeline`'s lever was its ordered dispatch and `comic_book_loader`'s was
      its untested error matrix; in both cases the predicted blocker (threading,
      scheduling) turned out to be the part that genuinely cannot be asserted
      without brittleness, while the real gaps sat in plain sequential code beside
      it. The patterns that do the work — structural snapshots (of constructed
      initial state and of an ordered dispatch), exact tables for literal tables,
      scripted clocks for benchmarks, error matrices parametrised over
      exception × state, moving arithmetic out of log lines, and
      `assert_called_once_with` wherever the return value is a mock — are written up
      in the doc.
- [x] **Run a full `core/` mutmut sweep** — **DONE**: the overnight mutation stage
      has mutated all of `core/` every night since 2026-10-07 (`run_overnight.sh`,
      `mutation_core`, a fresh `mutants/` each run). The 2026-10-13 run measured
      6995 mutants in 6m30s: 6464 killed, 361 survived, 166 with no covering test,
      4 timeouts, so ≈94.7% of checked mutants killed against the ~94% the derived
      363 predicted: the burn-down held. Of the 361, 249 are equivalent and 112
      untriaged (`docs/mutation-equivalents.toml`). The outcome and per-module
      survivor tables are in `docs/mutation-testing.md`, "Where things stand".

> Gotchas when writing more property tests: `@given` doesn't compose with
> function-scoped pytest fixtures (build inputs in-test or via `st.data()`);
> slow tests need `@settings(deadline=None)`; keep property tests in the
> Kivy-free `core` / `barks_fantagraphics` layer (same reason mutmut avoids the
> UI). **Keep `@given` tests at module level, never as test-class methods** — a
> class-scoped one trips Hypothesis's `differing_executors` health check under
> mutmut and aborts the entire mutation run.
>
> Gotcha when reading mutmut output: `functools.cache` makes mutants look like
> survivors (the memoised value outlives the mutant that produced it), so any
> test covering a cached entry point needs a `cache_clear()` autouse fixture
> before its survivor count means anything.

---

## GUI suite on other platforms (open items from `docs/plans/`)

> The plans under `docs/plans/` are done (2026-10-16); these are the items they left
> open, gathered here so one list holds them. Each names the plan with the detail.

- [ ] **Touch on Windows** (`touch-gui-tests.md`) — the Windows probe's `tap` clicks
      and refuses `BARKS_PROBE_TOUCH`. Wanted: `InitializeTouchInjection` /
      `InjectTouchInput` behind it, after the tap tests have run on the Windows
      touchscreen laptop by click. A Windows touch also reaches Kivy as a touch
      (`wm_touch`), not only as a pointer press, so it can double a tap there.
- [ ] **A real Mac** (`macos-gui-tests.md`, "Open questions") — the VirtualBox guest
      proves the harness on software OpenGL only. Untried: GPU drawing without
      `with-soft-gl.sh`, and a Retina display's points against pixels in the probe's
      `client_geometry`. Also not yet: CI's macOS app in `run_overnight_desktop.py`
      (`fetch-build` and `built-app` skip on the guest, which has no GPU driver).
- [ ] **The wiki round trip test leans on the wiki copy's layout**
      (`macos-gui-tests.md`, milestone B) — the sidebar stays on the last page while
      the home page shows, so each round's two Downs walk to a new page and can open a
      branch, whose rows then count. Undecided: an `okf-reader` viewer bug (the
      sidebar should follow the page shown), or the test should go to the same page
      each round. It passes today because the current copy meets no branch in six
      rounds.
- [ ] **The wiki viewer's cost per row of a linked table** (`windows-overnight.md`,
      "Open") — about 1 GB per 1,000-1,700 rows (`cbl-contents`, `bibliography`);
      62a3dd08 made tables without links lazy. The linked tables' per-row cost is what
      is left, and it sets the soak's 6 GB ceiling.
- [ ] **A free-memory guard mid-run, maybe** (`windows-overnight.md`, "Open") — the
      desktop runner has a 6 GB free-at-start check and holds the app to a fixed 6 GB
      ceiling. Whether to also stop the app when the machine's free memory drops below
      a reserve (2.5-4 GB) is to be decided from the soak's peak on a full run started
      by hand, outside Claude Code.
- [ ] **The full settings matrix overnight on Windows** (`windows-overnight.md`,
      "Later") — the desktop runner runs no settings variant yet: one of
      `run_gui_matrix.sh`'s variants a night first, then the full matrix.
- [ ] **Kivy 3.0: recheck the fullscreen frame step on Windows**
      (`cross-platform-gui-tests.md`, "What is left" 3; SDL3, expected January 2027) —
      run `--keep-logs -k fullscreen` and read the first "Main window resize event"
      after "Exiting fullscreen mode". At the saved size, delete `move_now` (the Win32
      backend's, the Kivy backend's no-op and its call in
      `WindowManager.goto_windowed_mode`); still 16x39 bigger, keep it.
- [ ] **Kivy 3.0: recheck the justified-line repair** (`core/justified_lines.py`,
      `_keep_justified_lines_inside` in `ui/hyphen_label.py`; Kivy 2.3.1's `MarkupLabel`
      measures a pushed line end in another run's font, so it could run past the edge).
      It leans on Kivy's privates: `_pre_render`, `_cached_lines`, `Label`'s exact class
      check, and a split's halves sharing one options object.
      `TestJustifiedLinesInTheRealFont` in `test_hyphen_label.py` says which way it went:
      if Kivy alone keeps its lines inside, delete the repair and those tests; if the
      label overruns, the repair no longer finds the split runs, so fix that.

---

## Continuous integration

- [ ] **Put the Mac test job back on Apple silicon: look again from 2027-01-25.** Since
      2026-12-28 `ci.yml`'s test job runs on `macos-15-intel`, not `macos-latest`, so no
      unit test runs on Apple silicon until it is put back. GitHub had too few of those
      machines: a job that gets none in 15 minutes is cancelled, and the run fails with
      "The job was not acquired by Runner of type hosted". GitHub said on 2026-12-13 that
      more would come in January and that public projects should be back to normal over
      January and February
      (https://github.com/orgs/community/discussions/211885; the issue is
      https://github.com/actions/runner-images/issues/15291).
      - **Is it over?** `build.yml` still builds on `macos-latest`, so its last runs say:

        ```bash
        gh run list --workflow build.yml -L 20 --json databaseId -q '.[].databaseId' |
          xargs -I{} gh api 'repos/{owner}/{repo}/actions/runs/{}/jobs?filter=all' \
            -q '.jobs[] | select(.name == "Build (macos-latest)") | "\(.created_at) \(.conclusion)"'
        ```

        `cancelled` is a job that got no machine. With none, or one, in the twenty runs,
        change the line in `ci.yml` back to `macos-latest`, take its comment out, and
        watch that run to its end. Otherwise move the date here and there on by a month.

---

## Website

- [x] **One layout story on the page** — `website/app.html` mixed spread captures with
      the old portrait single-page captures and never said which was which. Done
      2026-11-01: every whole-window picture is the spread, every close-up a page cut from
      one, a Layout section shows the same view both ways, and the page and README name the
      layouts as the app does (`docs/plans/website-spread-consistency.md`). The demo videos
      were re-recorded the same day without the gutter the spread lost (954f6e1e).

---

## Done (recent)

- [x] **Round-trip property tests** (2026-10-21) — the easy, high-value wins after strategies
      exist. Done in `test_properties.py`: `hyphen_break_engine` (markup with no
      hyphens unchanged; gaps are exactly the breaks), comic-layout math and the
      saved page's JSON; and since 2026-10-21 `reader_formatter` (the three escapers
      agree), `cpi_calculator` (there and back, monotonic), `statistics_series` and
      `reading_history` (their JSON), `tag_query` (described then parsed) and
      `speech_markup` (escape, spans). The year-range `get_range_str` has no parser
      to round-trip against; nothing is left here.
- [x] **Stateful testing pilot** (2026-10-21) — a Hypothesis `RuleBasedStateMachine` that
      generates *sequences* of operations and checks invariants after each.
      Done for `reading_history` (2026-10-21): `test_reading_history_stateful.py`, a
      `RuleBasedStateMachine` over the tracker, the store and its file, run from a
      module-level function by `run_state_machine_as_test` (the generated `TestCase`
      is class-scoped, the mutmut trap below; three `pytest.main` runs in one process
      pass). The same for `last_read_page_tracker` (2026-10-21):
      `test_last_read_page_tracker_stateful.py`, comics opened on drawn layouts and
      closed on drawn pages in either page mode, the page saved always one of the
      layout's and in the pair shown, offered back normalised, on disk as saved.
      `image_history` has a generated operation list in `test_properties.py`.
      `NavigationModel` turned out stateless (four static methods), so it got
      properties instead (2026-10-21): `test_navigation_properties.py`, every
      destination resolving to a view state, the tag context the request carries, a
      year range in the one field its kind uses, auto-select and the kept top view.
      `reader_settings` / `json_settings_manager` (2026-10-21):
      `test_settings_properties.py`, a value of every field's kind written as the
      panel writes it reading back typed, here and through the ini file, the three
      setters too; and the JSON store as a machine, pages per title, the selected
      node with its state (the History path migrating), the sizes warned about, a
      manager loaded from the file answering as the live one. Nothing is left here.
- [x] **`okf_reader/ui/viewer.py` — `OKFViewer` split** (2026-11-21) — the one class
      of 1,860 lines is now the viewer and four classes it owns, each in a module
      beside it and each given what it may ask of the viewer as callbacks: `TopBar`
      (`ui/bar.py`), `Sidebar` (`ui/sidebar.py`) round a `TreePanel`
      (`ui/tree_panel.py`), and `PageLinks` (`ui/page_links.py`); fifteen widgets
      and helpers that knew nothing of the viewer are `ui/widgets.py`. The viewer
      keeps the layout, the page's rendering, the history and the focus regions
      (`viewer.py` is 1,130 lines, from 2,500). Its 29 untyped handlers are typed
      (a folder node, a page node and a page's label are classes), its constructor,
      `OKFApp`'s and `run`'s are keyword-only after the bundle, and the pyrefly
      baseline holds 2 entries for the viewer, from 11. The tests moved to
      `src/okf-reader/tests/ui/`, a file per class, at 100% of lines and branches;
      the wiki GUI tests ran after each step.
- [x] **`okf_reader/core/render.py` deep refactor** (2026-10-21) — the page renderer
      as `_PageBuilder` (a handler per token type, dispatched from a dict), the table
      in six pure phases, `_inline`'s fixed tags as data, one MarkdownIt parser built
      once (`parse_markdown`), and the file-level complexity `noqa` gone. The bundle
      tree and link resolution moved to `core/bundle.py` (with `test_bundle.py`);
      `escape_markup` is public and `escape_kivy_markup` delegates to it. Proven by
      a golden dump of every barks-wiki page rendered before and after (1,689 pages,
      byte-identical) plus the full GUI suite. Left: the "Footnotes" section heading
      uses the standalone `HEADING_COLOR`, not the themed one `render_page` is passed
      (pre-existing, kept as is).
- [x] **Strengthen weak generic type annotations** (2026-07-08, commit 430e04c) —
      all 37 bare `dict`/`list`/`tuple` annotations parameterized; also fixed 3
      latent type issues the stronger types exposed.
- [x] **Search consolidation RFC** — `comic_search.py` facade + `search_ports.py`
      protocols isolating Whoosh; screens migrated; `fake_search.py` test adapter.
- [x] **`barks_fantagraphics` high/medium-impact refactors** — god-module splits,
      panel geometry extraction, `ComicsDatabase` slimming, broad test coverage.

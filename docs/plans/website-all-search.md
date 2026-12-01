# Plan: the All search on the website, screenshots and video

> Status: **done 2026-12-01, with v1.0.0-alpha.17** (and data pack 13), the first release
> with All. The plan as written, but for three things learnt on the way:
>
> - **The whole tour was re-shot** (`--clean`), not `search_all` alone: the cached clips
>   were from 2026-11-25, before the icons were redrawn, and `search_words` showed Search
>   without All.
> - **The beat runs 48 s**, not about 35: the holds on the list, the tag's stories and the
>   wiki page add up. The tour is 351 s.
> - **The wiki filmed is the Reader Files copy** (`use_live_wiki_bundle = 0` in the scratch
>   profile), refreshed for data pack 13, so the video shows the wiki users get.
>
> The step 4 walk (Go Back, then on to the wiki row) starts on the tag's row, and both rows
> read "Gyro Gearloose", so `_walk_rows_to` always moves before it looks.

## What is out of date

- **Two screenshots** show Search with three children, no All:
  `website/screenshot-search-titles.jpg` (the spread, in the Screenshots grid and the <!-- docs-refs: ok -->
  README) and its right-page crop `website/screenshot-search-titles-page.jpg` (the Features <!-- docs-refs: ok -->
  close-up). Both are a title search for "lost", shot 2026-11-01.
- **The walkthrough video.** `search_story` and `search_words` boot straight onto the
  Titles and Words nodes, so no beat shows Search opening, but every beat with the tree
  on screen shows Search without All. The hero (`demo.mp4`: `browse_tree`, `open_comic`)
  opens the tree under The Stories only, and needs no re-shoot: check its frames once.
- **The words.** The intro's bullet ("Title, tag, and speech bubble indexes and searches")
  and the Features paragraph ("corresponding Search functions for Titles/Tags and speech
  bubbles") name the three searches, not the one box over them and the wiki.

The how-to, which the app shows as pages, already describes All (944887d3).

## The new beat: `search_all`

**Replace `search_story` with it** (recommended). Finding a story by name is now one of
the things All does, and reading a story's pages is already filmed by `read_story`; two
search-by-name beats would make the tour longer for nothing. The chapter button "Search by
name" becomes "Search everything". The other choice, keeping `search_story` after the new
beat, costs about 30 s of tour and a button.

The beat, keyboard only as every beat is:

1. Boot onto `["All", "Search", "root"]`. Its `setup`, off camera, waits for
   `All search: wiki index ready.`: the build starts when All is first shown and takes
   about a second here, and the beat must not film the *Wiki: searching…* row.
2. Return to the box; type `gyro` slowly. The list fills in four sections: five titles,
   four tags (Gyro Gearloose first, 86 stories), three words, four wiki pages. Hold.
3. Return to the first row, then Down to the Gyro Gearloose tag row, walking by name (wait
   on each `Nav focus on _SearchResultButton "…"` line until the tag's), not a counted run
   of Downs, so a title added to the data moves the walk instead of breaking it. Return:
   the tree jumps to Tags, the tag is picked and its 86 stories listed. Hold.
4. Go Back: All as left, the keys on the tag row (`SEARCH_ENTERED_NAV_AT_LAST_RESULT`).
5. Down to the Wiki section's first page (Gyro Gearloose, *Characters*), by name again.
   Return: the Wiki Reader opens on that page. Hold, scroll a little.
6. Leave the wiki (Escape to its bar, Return on Back at the history root), back on All
   with the keys on that wiki row. Hold; end.

About 35 s, close to `search_story`'s 27 s. Its chapter title: "One box searches
everything, the wiki too".

What it needs:

- The recorder is stdlib-only, so the new markers are copies, with re.escape'd fields,
  of `ALL_SEARCH_WIKI_INDEX`, `ALL_SEARCH_RESULTS`, `ALL_SEARCH_HANDED_OFF`,
  `ALL_SEARCH_WIKI_OPENED` and `NAV_FOCUS`. `scripts/tests/test_record_demo.py` already
  checks each copy against the line the app writes; add the new ones there.
- The wiki is the profile's, as for `wiki_jump`: the recorder sets no wiki setting, so
  the app reads the copy in Reader Files unless the profile names a live bundle.
- `NAV_FOCUS` cuts a long row's text with "…" (`nav_focus.logged_text`): the walk
  compares against the cut form, as the GUI tests' `_row_focused` does.
- `OUTPUTS["walkthrough.mp4"]`: `search_all` in `search_story`'s place.
  `walkthrough-chapters.json` is rewritten by the run.
- In `website/app.html`, the chapter button `data-chapter="search_story"` becomes
  `search_all`.

## The screenshots

Re-shoot the spread as All searching `gyro`, every section showing, keys in the box (no
ring on a row), from a scratch profile copy at `log_level = DEBUG` and the two-page spread,
headless at `BARKS_PROBE_SCREEN=2560x1440` (the window 1749x1365), as stage 1 of
`docs/plans/website-spread-consistency.md` did. Crop the right page, the 874x1320 strip at
x 875, y 45, for the close-up.

Rename them for what they show: `screenshot-search-all.jpg` and
`screenshot-search-all-page.jpg`; `git mv` the old files so the history follows, and
update `app.html` (grid heading "Searching Everything", alt texts, the Features figure's
caption "The All search") and the README's row. Keep the stated `width`/`height`.

## The words

- Intro bullet: "One search box over every title, tag, spoken word and wiki page, linked
  straight into the stories", in place of the indexes-and-searches bullet; the indexes get
  their own bullet if they lose their mention.
- Features paragraph: keep the two indexes' sentences; replace the last with what All
  does: one box lists what the title, tag and word searches and the wiki find, and a row
  opens the story or page or carries the text on to that search.

## Order, at release time

1. The release itself (the data pack first: data-v12 is behind this PC, Various included,
   since the how-to's pages changed).
2. Re-shoot `search_all` alone with `--only search_all` (the other beats' clips persist in
   `build/demo-beats/`; a full `--clean` run is about 8 minutes if the tree's look has
   changed elsewhere). Watch the new clip and the stitched tour once.
3. The two screenshots, then `app.html` and the README.
4. `bash scripts/upload-website-videos.sh --yes`, then commit the posters, chapters,
   screenshots and page together, and push: the site is GitHub Pages from `main`, so it
   goes live on the push.

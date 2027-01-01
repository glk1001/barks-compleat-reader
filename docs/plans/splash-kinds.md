# Plan: kinds of splash

> Status: **built.** 69 splashes of 46 stories are on it.
> Its file goes out in the next data pack; with an older one the tree has no row for the wall.
>
> - [x] Stage 1, the three kinds, as tags with their pages
> - [x] Stage 2, the nightly check
> - [x] Stage 3, the wall, under *Explorations*
> - [x] Stage 4, finish

The Reader's *splash pages* list (The Stories → Categories → Themes) has 95 stories and 169 pages
in it, and treats them all alike. This sorts them into kinds, best first, and adds a mark for the
ones worth hanging on a wall.

## The kinds

| Kind | What it is | Pages | Stories |
|---|---|---|---|
| Full splashes | A panel of half the page or more, uncut, after page 1; and a full-page title panel | 47 | 41 |
| Cut splashes | A panel of half the page or more that gives up corners to the panels beside it | 56 | 41 |
| Title splashes | A title panel on page 1 that is less than the full page | 66 | 66 |

Decided on 2026-12-31:

- The full-page title panels are full splashes: *Letter to Santa*, *Vacation Time* and
  *You Can't Guess!*.
- The six title panels of about two-thirds of a page are still titles.
- Cut splashes rank above titles.
- A cut splash is a cut one however big it is. Four are so big that they still cover about
  half the page or more: *No Such Varmint* page 15, *The Black Pearls of Tabu Yama* pages 10 and
  18, and *Christmas in Duckburg* page 20.

*The Magic Hourglass* page 1 is both a title and cut. It is counted as a title.

**The panel data gives the kind**, so nobody has to judge it. A cut splash covers at most 0.851 of
the box round it, and a full one at least 0.993. The line is at 0.9.

**On the wall** is not a kind but a mark, picked by eye. A splash of any kind can have it, so the
rocket of *The Forbidium Money Bin* can, corners or no.

## How it shows

*splash pages* becomes a group with three lists in it, as *firsts* is a group now:

1. *full splashes*
2. *cut splashes*
3. *title splashes*

A story is in each list it has a page for, and offers only that list's pages. They keep
the year ranges *splash pages* has now.

The app's tag groups already do this in the tree, the search and the Main Index, so no new screen
is needed. Two things change with it: a group shows no count beside its name, and a search for
"splash" finds the group, whose lists are then one press further.

### The wall

The wall was to be a fourth list in that group. Tried, it hid the pictures it was picked for, so on
2026-12-31 it became a wall of pictures instead, under *Explorations* after *Signs and Headlines*
(`docs/plans/sign-wall.md`). It was *On the Wall* until 2027-01-01, and is *Splashes* since; its file
in Reader Files kept the old name. It works as the other walls do, except:

- **The tiles are the largest of any wall**, some four or five to a page: `rows_across` is 2.4. The
  size was the maintainer's choice of three in a mock-up.
- **A tile is the whole splash panel.** The corners a cut one gave up are as dark as the wall.
  A strip of bare paper along its edge is cut off, as it is from every wall's panel in the app.
- **It opens by year**, and the button in the bar puts the splashes by kind: full, cut, title.
- **What is said of a tile** is its story, its kind, its page and the year.

The kind is not in the wall's file: it is the tag of the page. The picks are
`scripts/splash_choices.txt`, and `scripts/generate_splash_tiles.py` makes the file from them.

## Stages

1. **The kinds.** Three new tags, in a new group in `TagGroups`, with the pages of each in
   `BARKS_TAGGED_PAGES`. The kind of a page is worked out in
   `barks_fantagraphics/splash_pages.py`, and `scripts/find-splash-pages.py` prints the three
   lists. `TAG_YEAR_RANGES` and the "splash" and "splashes" search words follow.
   `Tags.SPLASH` stays, made from the three in `barks_tags_data` and no longer listed, because
   `../barks-wiki` reads its pages for the history. A saved place in the old list must open
   somewhere sensible.
2. **The check.** Phase 12 of `scripts/validate-barks-reader-files.py` holds each list to the panel
   data, as it does the one list now, so a page that changes kind is reported.
3. **The wall.** Picture sheets of all 169 pages, numbered, with a suggested pick, and a list to
   mark in Obsidian (`docs/plans/splash-wall-entries.md`), and then the wall. The nightly check
   fails on a pick that is no longer a splash, or whose panel is numbered anew.
4. **Finish.** The wall in the how-to with its pages, GUI tests of the group and the wall, and the
   backlog's *Idle picture show* told that the wall's pages are there to use.

Stages 1 and 2 go in one commit, as the check would fail between them.

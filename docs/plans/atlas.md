# Plan: the atlas

<!-- cspell:ignore Calisota antimeridian equirectangular -->

> Status: **proposed 2026-12-12; nothing built.** The place tags it stands on are done
> (`docs/plans/atlas-place-tags.md`). Tick a stage off here, with its commit, as it lands.
>
> - [x] Stage 1, positions: done 2026-12-13 (`b9ed266e`). The review is `docs/plans/atlas-positions.md`;
>   the tables and their validation are in the tag data.

A world map with a pin for each place a story is set in. With the remote, the reader moves
to a region, then to a pin, sees the stories set there, and opens one.

## Decided (2026-12-12)

- **A pin is a place tag**, with the stories for which that place is the most specific one
  they carry. The parent table and the captions are in the code already
  (`BARKS_PLACE_PARENTS`, `BARKS_PLACE_CAPTIONS`).
- **Home in the tree: The Stories > Atlas**, a fourth way to browse the stories after
  Chronological, Series and Categories. It opens as a full-window screen, as By the Numbers
  does.
- **The look is a comic-book map**: black ink coastlines, flat colours, a dotted blue sea,
  red pins and boxed labels, like the maps Barks drew inside his own panels. Chosen from
  three rendered samples.
- **The map is drawn live from outlines**, not shown as ready-made images. A file of
  Natural Earth outlines (public domain) ships inside the app and the screen draws it. It
  is sharp at any size, one file serves every view, and no new data pack is needed.
- **Duckburg is a pin in Calisota**, on the northern California coast, with Old Demon Tooth
  beside it.
- **Places off the Earth** are tagged and left off the first atlas. So is Barnacle Bay,
  whose region is not known.
- **Two levels for the remote**: the world, then a region.

## How it works for the reader

The window is the shape of a comic page, so the map cannot fill it: a world map is twice
as wide as it is tall. The page is split in two.

- **Above, the map.** The world fills the width and about a third of the height. A region
  is closer to square and gets about half the height.
- **Below, the place.** The name of the focused pin, and its stories: title, year, the
  story's own name for the place where it has one ("Tralla La"), and whether it has been
  read. The list follows the focus, so moving between pins is enough to browse.

The six keys:

| Where | Arrows | Return | Escape |
|---|---|---|---|
| The world | move between the regions, and the few pins that lie in no region | enter the region; on a pin, go into its stories | leave the atlas |
| A region | move from pin to pin, towards the arrow | go into the pin's stories | back to the world |
| A pin's stories | Up and Down through the list | open the story, at its marked page where it has one | back to the pins |

Opening a story closes the atlas and selects the story in the tree, as the indexes and the
search do. Go Back from there reopens the atlas at the same region and pin.

**The regions** are six views, each a box of longitude and latitude: North America, South
America, Europe, Africa, Asia, and Australasia with the South Seas (Australasia alone has
two pins). A pin shows in every view whose box holds it, so no table says which view a
place belongs to. The pins in no box (the Arctic Ocean, Antarctica, the Indian Ocean,
Atlantis) are reached on the world map itself.

## How it is built

Kivy-free logic in `barks_reader.core`, a thin screen in `barks_reader.ui`, as the other
screens are.

**Positions** (data, in `src/barks-fantagraphics/src/barks_fantagraphics/barks_tags_data.py`).
A table of latitude and longitude for each place tag, and a second one keyed by tag and
story for a story that sits somewhere of its own within a wide place: the island of *The
Mysterious Stone Ray* at 130 W, 20 S, and *Isle of Golden Geese* in the far east of the
South Pacific. A story with its own position gets its own pin. The tag validation holds
every place that some story is pinned to either to a position or to a short list of places
left off the atlas, so no story drops off the map unnoticed.

**Pins** (a new `core/atlas.py`). For each story, its place tags less any that contain
another of its tags; grouped by tag and position into pins, each with its stories and their
captions. Also here: the region boxes, and the function that picks the next pin towards an
arrow. Nothing in the app moves the focus by geometry yet (`core/focus_cursors.py` moves
it through lists and grids), so that function is new.

**Projection** (a new `core/atlas_projection.py`). Equal Earth for the world; for a region,
a plain grid of longitude and latitude, narrowed for the region's middle latitude. The
South Seas view runs across the antimeridian.

**Outlines** (a new script, `scripts/generate_atlas_outlines.py`, and the file it writes <!-- docs-refs: ok -->
into the `barks_reader` package). It reads Natural Earth's land, lakes and country
borders, cuts the land into triangles, and writes the triangles and the coast and border
lines in a compact form. The triangles are cut by the script so that the app only draws
them: the cutting uses a part of Kivy the app has never needed in its packaged builds. The
file is recorded with `scripts/generated_files.py`, like the how-to pages.

**The screen** (`ui/atlas_screen.py` and its `.kv`), modelled on `ui/corpus_stats_screen.py`:
a full-window screen that takes the keys itself through `ActionBarNavMixin`
(`ui/reader_keyboard_nav.py`), is given the read states and a call that opens a story, and
redraws after a resize. The map is one widget that draws the sea, the land, the lines, the
pins and the labels on its canvas.

**Navigation**, by the recipe By the Numbers followed: a destination in
`core/navigation/destinations.py`, its view state and reopen kind in
`core/navigation/navigation_model.py`, a node under The Stories in
`core/navigation/tree_spec.py`, the press action through `ui/tree_view_manager.py`, the
switch in `core/navigation/navigation_coordinator.py` and `ui/reader_screens.py`, and the
screen built in `ui/barks_reader_app.py`, which also hands it the layout mode.

**Log lines** in `core/log_markers.py` for each change the reader sees: the atlas opened and
closed, a region entered and left, a pin's stories listed. The focus ring logs through
`core/nav_focus.py` as elsewhere.

## Stages

Each stage is its own change, green on its own.

1. **Positions.** A review file like the place-tag one: every place with a proposed
   position, and a rendered map to check them by eye. The maintainer marks it; the
   accepted rows go into the tables with their validation. *Needs the maintainer.*
2. **A trial of the drawing.** A throwaway probe that draws the comic-book world live from
   the cut triangles, to settle the outlines' detail and file format and to time the
   drawing. Not committed.
3. **Outlines and projection.** The script, the outlines file, the projection, their tests.
4. **Pins.** `core/atlas.py`: the pins, the regions, the next pin towards an arrow; tests.
5. **A screen that opens and closes.** The navigation, an empty atlas reached from the
   tree, its log lines, a GUI test that opens it and closes it both ways.
6. **The map.** The world and the regions drawn, with pins and labels.
7. **Moving about.** The focus on regions and pins, the stories below, opening a story,
   coming back to the same place.
8. **Read state.** A pin shows whether its stories are unread, part read or all read; so
   does each story row.
9. **The two-page spread.** On a single page the map is above and the stories below. On
   the spread the map takes the left page and the stories the right. Until this stage the
   atlas keeps a page-shaped box on the spread, as By the Numbers does.
10. **Finish.** GUI tests for the paths above, with their timing budgets and a run of the
    spread matrix (`scripts/run_gui_matrix.sh`); `docs/how-to-use.md` and its generated
    pages; `docs/code-walkthrough.md`; the backlog item ticked; a line of credit for
    Natural Earth.

Before stage 3 changes any file, run `groma agent-instructions` and read the guide it
names, as `CLAUDE.md` asks for a Backlog task.

## Open points

- **Places with no natural spot.** Latin America has seven stories, most in invented
  countries; Atlantis is on a sea bed. Stage 1 proposes a spot for each.
- **Covers and one-pagers** that carry a place tag: on the atlas with the stories, or left
  out? Proposed: on it, since the tag search lists them.
- **How fine the outlines are.** The samples used Natural Earth's coarse set for the world
  and its middle set for the regions. Stage 2 settles it.

## Later, if at all

- **Marked pages** for the place tags added on 2026-12-12, so that a story opens where the
  ducks arrive.
- **An inset for places off the Earth**: the Moon and outer space in a corner of the world.
- A map of Duckburg, journeys drawn as lines, a year scrubber, and a layer for places only
  spoken of (the Locations index).

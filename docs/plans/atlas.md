# Plan: the atlas

<!-- cspell:ignore Calisota antimeridian equirectangular Tesselator -->

> Status: **proposed 2026-12-12; stages 1 to 9 built.** The place tags it stands on are done
> (`docs/plans/atlas-place-tags.md`). Tick a stage off here, with its commit, as it lands.
>
> - [x] Stage 1, positions: done 2026-12-13 (`b9ed266e`). The review is `docs/plans/atlas-positions.md`;
>   the tables and their validation are in the tag data.
> - [x] Stage 2, a trial of the drawing: done 2026-12-13; nothing committed but this note.
>   See "What the drawing trial settled" below.
> - [x] Stage 3, outlines and projection: done 2026-12-13 (`18e9d929`). The script, the file it makes
>   (`core/atlas_outlines.dat`, read by `core/atlas_outlines.py`) and
>   `core/atlas_projection.py`. See "What stage 3 built" below.
> - [x] Stage 4, pins: done 2026-12-13 (`cd4972df`). `core/atlas.py`: the pins, the six regions and
>   where an arrow goes. See "What stage 4 built" below.
> - [x] Stage 5, a screen that opens and closes: done 2026-12-13 (`85e953f0`). The Atlas row under The
>   Stories and `ui/atlas_screen.py`, an empty page under its bar. See "What stage 5 built"
>   below.
> - [x] Stage 6, the map: done 2026-12-13 (`825029d9`). `core/atlas_map.py` and `ui/atlas_map_widget.py`: the
>   world and the six regions drawn, with their pins, dots and labels. See "What stage 6
>   built" below.
> - [x] Stage 7, moving about: done 2026-12-13 (`45a6a26b`). `core/atlas_cursor.py`, `core/atlas_place.py` and
>   `ui/atlas_place_panel.py`: the focus on regions and pins, the stories below, opening a
>   story, coming back to the same place. See "What stage 7 built" below.
> - [x] Stage 8, read state: done 2026-12-13 (`3f7fee97`). `core/atlas_read.py`: a pin, the counts under the
>   map and each story's row say what has been read. See "What stage 8 built" below.
> - [x] Stage 9, the two-page spread: done 2026-12-13 (`4268bda4`). The map has the left page, in the middle
>   of it, and the stories the right. See "What stage 9 built" below. Since 2026-12-14 the map of the
>   world lies across both pages: "The world across the spread" below.

> - [x] The places off the Earth: built 2026-12-23. A small moon in the corner of the world,
>   "Off Earth", leads to a chart of the night sky. See "Off the Earth" below.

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
  whose region is not known. *(Since 2026-12-23 the Moon and outer space have a chart of
  their own: "Off the Earth" below. Barnacle Bay is still left off.)*
- **Two levels for the remote**: the world, then a region.

## How it works for the reader

The window is the shape of a comic page, so the map cannot fill it: a world map is twice
as wide as it is tall. The page is split in two.

- **Above, the map.** The world fills the width and about a third of the height. A region
  is closer to square and gets about half the height.
- **Below, the place.** The name of the focused pin, and its stories: title, year, the
  story's own name for the place where it has one ("the Matterhorn" at Disneyland), and
  whether it has been read. The list follows the focus, so moving between pins is enough
  to browse. While a region's name has the focus on the world, the region is below
  instead: its name, how many places and stories it has, and the names of its places.

The six keys:

| Where | Arrows | Return | Escape |
|---|---|---|---|
| The world | move between the regions, and the few pins that lie in no region | enter the region; on a pin, go into its stories | to the bar's Close button, where Return leaves the atlas |
| A region | move from pin to pin: along the row or column first, then to the nearest pin that way | go into the pin's stories | back to the world |
| A pin's stories | Up and Down through the list | open the story, at its marked page where it has one | back to the pins |

On every map the arrow opposite to the one just pressed goes back to where the focus came
from, and pressed again, to where it was before that: the way back is the way that was
come (decided 2026-12-13, see "The arrows, after trying them").

Escape on the world lands on Close, and does not leave at once, because that is the one
rule of every screen with a Close button (decided 2026-12-13, with stage 5); a second
Escape there goes back to the map. A tap or a click on Close leaves too.

Return on a pin always goes into its list, with one story as with fourteen, and a second
Return opens the story (decided 2026-12-13, with stage 7). A region opens on its pin with
the most stories; a region gone back into, on the pin it was left on.

A tap does what the keys do, on what it lands on: a region's name enters the region, a
pin takes the focus and lists its stories, a story's row opens the story. The bar has a
**Back** button beside Close for a reader with no Escape key: it leaves the stories, and
then the region, and is greyed on the world. The keys do not reach it, since Escape does
its work.

Opening a story closes the atlas and selects the story in the tree, as the indexes and the
search do. Go Back from there reopens the atlas at the same region, pin and story.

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

**Outlines** (a new script, `scripts/generate_atlas_outlines.py`, and the file it writes
into the `barks_reader` package). It reads Natural Earth's land, lakes and country
borders, cuts the land into triangles, and writes the triangles and the coast and border
lines in a compact form (the form is in "What the drawing trial settled" below). The
triangles are cut by the script so that the app only draws them: the cutting uses a part of
Kivy the app has never needed in its packaged builds. The
file is recorded with `scripts/generated_files.py`, like the how-to pages.

**The screen** (`ui/atlas_screen.py` and its `.kv`), modelled on `ui/corpus_stats_screen.py`:
a full-window screen that takes the keys itself through `ActionBarNavMixin`
(`ui/reader_keyboard_nav.py`), is given the read states and a call that opens a story, and
redraws after a resize. The map is one widget: it draws the sea, the land and the lines
once into a texture, and the pins and the labels over it.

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

## What the drawing trial settled (2026-12-13)

A throwaway probe cut Natural Earth's land into triangles with Kivy's `Tesselator`, packed
it, and drew the comic-book map live in a Kivy window: the world and three regions, with
the real pins and labels. It ran on an invisible display, where the drawing is done in
software as it is for the GUI tests and the virtual machines, and on this PC's graphics
card. The probe is deleted.

**Detail.** The coarse set (1:110 million) for the world and the middle set (1:50 million)
for the regions, as in the samples. The middle set at world size is speckled with islands
and its ink line clots. The coarse set at region size is crude: the Baltic is a blob, and
the pins for Crete and the Aeolian Islands sit in open sea.

| | Coarse | Middle |
|---|---|---|
| Triangles | 4,749 | 56,373 |
| Vertices, shared | 5,001 | 59,210 |
| Coast and lake-shore points | 5,601 | 69,045 |
| Border points | 3,108 | 19,859 |
| Time to cut into triangles | 15 ms | 240 ms |
| Packed | 86 KiB | 993 KiB |

The middle set keeps only lakes of half a square degree or more (46 of 412).

**The file.** One binary file with both sets, read with the standard library alone (the
app does not ship numpy): longitude and latitude as 16-bit hundredths of a degree, about a
kilometer and under a third of a pixel at any size the app draws; triangles as 16-bit
indices into shared vertices, in runs of at most 65,535 vertices; coasts and borders as a
count for each line and then its points. It is 1.1 MiB, or 0.8 MiB through zlib, which
costs 4 ms to open. The same data as JSON is 5 MiB and takes 75 ms to read. Use zlib.

The triangles are cut once, in longitude and latitude, and serve both projections: no gap
showed between them in the Equal Earth world or in a region.

**Drawing.** Draw the map once into a texture twice the size of its box, then show the
texture. The pins, labels and focus ring go on top.

| 900 pixels wide | Graphics card | Software |
|---|---|---|
| Redraw, straight onto the window: world | 0.8 ms | 22 to 30 ms |
| Redraw, straight onto the window: region | 1.6 ms | 64 ms |
| Redraw, from the texture | 0.3 ms | 1 to 5 ms |
| Build the world, once | 50 ms | 90 ms |
| Build a region, once | 240 ms | 300 to 350 ms |

Kivy redraws the whole window whenever anything in it changes, so straight onto the window
every move of the focus would pay the redraw: fine on a graphics card, slow in software.
From the texture it is cheap everywhere. The double-size texture is also the only route
that gave smooth edges: the window's own smoothing and a same-size texture both left the
coast jagged. Its cost is memory, 27 MB for a map 1,300 pixels square.

Of a region's build, about 110 ms is projecting 150,000 points in plain Python and the
rest is Kivy cutting the wide ink lines and filling. Two levers if that proves slow on a
weak machine: skip the polygons outside the region's box (keep a box for each polygon in
the file), and keep the texture of a region already visited.

**The ink line** is Kivy's wide `Line`, 1.3 wide with round joints. The one-pixel line is
too thin for the comic look and `SmoothLine` looked no better.

**Traps found, for stages 3 and 6:**

- `Tesselator` gives every triangle its own three vertices; the script must merge them
  (5 triangles of the coarse set and 44 of the middle one collapse at hundredths of a
  degree and are dropped).
- A wide `Line` is cut into triangles with 16-bit indices: a coast of some thousands of
  points overflows them and draws stray lines across the map. Draw each coast in runs of
  1,000 points.
- A repeating texture, as the dotted sea is, must have sides that are powers of two, or it
  draws black. A tile 32 by 64 drawn over 9 by 18 pixels works.
- Dashes work only on a one-pixel `Line`, which fades to half strength in the double-size
  texture. The dashed borders need drawing as short wide lines.
- The clipping box (`ScissorPush`) is in the texture's own pixels: a scale on the canvas
  does not move it.
- The view across the antimeridian works by adding 360 to every longitude west of 30 W,
  where no land in that view's latitudes is cut.

The software times are from this PC's processor; the older machines will be slower.
Comparison images from the trial are in the ignored `build/atlas-trial` folder on the main PC. <!-- docs-refs: ok -->

## What stage 3 built (2026-12-13)

`scripts/generate_atlas_outlines.py` makes `core/atlas_outlines.dat`, 795 KiB, in under a
second. Its six sources are fetched once from Natural Earth's release 5.1.2 into the
ignored `build` folder and each is held to a hash in the script, so the same outlines come
out on any machine. The file's bytes do not: Windows' zlib packs them otherwise, which CI
found, so `--check` makes the outlines again and compares them with what the file holds.
The file is a generated set
(`atlas-outlines` in `scripts/generated_files.py`), and because it and its sources are all
in the repo a unit test holds it to its record: a change to the script or to the file's
form fails the tests until the file is made and recorded again.

Three things differ from the trial:

- **A lake is a hole in the land**, not sea-colored triangles drawn over it, so the dotted
  sea shows through with nothing more to draw. The cutter is given the land turning one
  way and the lakes the other, and fills where the turns leave more land than water: a
  lake whose shore strays past the coast takes no more than the land it lies in. The
  script checks the triangles' area against the polygons' and stops if they differ by more
  than a part in a thousand.
- **The counts**, with the lakes cut out: 5,220 triangles on 5,426 points for the world;
  63,964 on 67,123 for the regions, in two runs.
- **Projecting is fast**: 13 ms for a region's 155,000 points and 5 ms for the world's
  14,000, against the trial's 110 ms. Reading the file takes 25 ms.

`core/atlas_projection.py` gives a `MapView` for the world (Equal Earth) or for a region's
`MapBox`: where a position falls, where a whole list of the outlines' positions falls, and
the map's own edge, which is the sea's shape. The file's name ends `.dat` because the
standalone build leaves a `.bin` out of a package's data.

A box across the antimeridian names its seam, and the South Seas' is
`MapBox(108, -50, 262, 25, seam=-30)`. A test of stage 4 holds each seam to the outlines: no
land crosses it within the box's latitudes.

## What stage 4 built (2026-12-13)

`core/atlas.py`, used by nothing in the app yet.

**Pins.** `build_pins` gives 92 pins for 120 stories: 78 places, and the 14 stories with a
spot of their own. A pin has its place, its label, its spot and its stories, earliest
first, each with the story's own name for the place where it has one. No cover or
one-pager carries a place tag today, so the open point about them has nothing to decide
yet; one that gains a tag will be on its pin like a story.

**Regions.** The six boxes of the positions review, as `REGIONS`. A pin shows in every
region whose box holds it (17 pins show in two) and the four in no box are
`pins_in_no_region`. Each region is marked on the map of the world at the middle of its
box, but for the South Seas: the middle of that box is in the open Pacific at the very left
edge of the world, so it is marked on Australia, at the right.

**Arrows.** `arrow_moves` takes the spots of the things on a map, in pixels, and gives
where each arrow key moves from each. An arrow went to the nearest thing within a right
angle about it; if there was none, to whatever lay that way at all, where a step to the
side counted for two ahead. (That rule was changed after it was tried: see "The arrows,
after trying them" below. The fallback that follows stands.) On the real pins every one
can be reached from every other in all seven maps, and a test holds that.

That rule alone cannot promise it for pins not yet added: four spots are enough to strand
one (three on a slant and one in the corner they turn about). So when the rule would
strand anything, that whole map falls back to plain order: Left and Right step through
everything from side to side, Up and Down from bottom to top. It moves less well and
always reaches everything. A second test says when a map has had to fall back, which no
map does today.

For stage 7: the screen asks for the moves once it has laid a map out
(`MapView.spot` gives each pin's spot), and looks the key up. Which thing has the focus
when a map opens is not decided here. (Stage 7 asks for them once for each map, laid
out in a square of 1,000: the moves depend on the map's shape, which a window does not
change.)

## What stage 5 built (2026-12-13)

**The row.** The Stories has a fourth row, Atlas, after Categories. It has nothing under
it: Return or a press opens the atlas, as By the Numbers' row opens its page. While the
row is selected the main screen shows what the other rows of The Stories show.

**The screen.** `ui/atlas_screen.py` and its `.kv`: a bar with the title and a Close
button over an empty page, the shape of a comic page on either layout. On the two-page
spread the bar is the window's width and the page stays a page, until stage 9 (since
built: see "What stage 9 built"). It takes
nothing yet but the font manager and the call that closes it; the read states and the
call that opens a story come with the stages that use them.

**The keys.** Escape lands on Close and Return there closes; Escape again goes back to
the page. The arrows and Return do nothing yet and are left for the map: unlike By the
Numbers, Left does not close and Up does not reach the bar.

**Go Back.** Back onto the Atlas row opens the atlas again (`ReopenKind.ATLAS`), with a
unit test. No GUI test reaches it yet: Go Back only returns to a row that was left by a
jump, and nothing jumps from the atlas until a story can be opened from it (stage 7).

**Log lines.** `ATLAS_NODE_PRESSED`, `SWITCHING_TO_ATLAS`, `ATLAS_ACTIVE`, `ATLAS_OPENED`
and `ATLAS_CLOSING` in `core/log_markers.py`, and `FROM_ATLAS` for the main screen's
line on the way back. The GUI tests are `tests/gui/test_the_atlas.py`: open from the
row, close by Escape and Return, close by a tap on Close, and Escape twice staying in.

The app now shows the Atlas row to every reader, with an empty page behind it. A release
cut before stage 7 would ship it that way.

## What stage 6 built (2026-12-13)

**What a map shows** (`core/atlas_map.py`, Kivy-free). The seven maps in order
(`ATLAS_MAPS`: the world, then the six regions) and, for one of them at a given size,
everything there is to draw: the sea as one fan of triangles over a repeating tile, the
land as meshes of no more than 65,535 corners with the triangles off the map left out,
the coasts as lines of no more than 1,000 points, the borders as dashes that keep their
beat along a line, the marks, and where each label goes.

**The marks.** A region's map has a pin for each place its box holds. The world has the
six regions' names in boxes, a full pin and label for each of the four places in no
region, and a small dot with no label for every other place (decided 2026-12-13).

**The labels.** A label goes to the right of its pin; where that is taken or off the
map it tries the left, above, below and then the four corners, and takes the first
place that is on the map and clear of every other pin and label. The pins with the most
stories choose first. A label with no clear place then takes one that other labels are
over, if each of those has another clear place to move to (added 2026-12-15: Pakistan's
label had left Itsa Faka's no place on the map of Asia, though it had others itself). A
label that still has none is left off, and its pin still shows;
from stage 7 a pin shows its label whenever it has the focus (decided 2026-12-13). At
the usual window North America leaves off 2 of its 33, Africa 1 of its 18 and the others
none. A region's name on the world is set on the region's middle and moved to where it
covers the fewest places.

**The drawing** (`ui/atlas_map_widget.py`). The sea, the land and the lines are drawn once
into a texture twice the map's size, and the texture is shown; the pins and labels are
drawn over it, on whole pixels so that the type is sharp. Every size is for a map box
780 pixels wide and grows and shrinks with the box, the type down to a least size. The
colours are the picture's own and do not follow the theme. The world's borders are
drawn lighter than a region's. The picture is let go once the screen has left the
window.

**The screen.** The map's box is the top half of the page under the bar: a region's map
fills it one way or the other, the world's fills its width and leaves the box's foot to
the page. The outlines are read and the pins built at the first open, not at boot. The
atlas opens on the world each time. A resize draws the map again after a pause of a
tenth of a second.

**The keys.** Left and Right stepped through the seven maps, the world and then each
region, going round at either end: a stand-in, so that every map could be seen before it
could be entered (decided 2026-12-13). Up, Down and Return still did nothing; Escape
still landed on Close. Stage 7 took the two keys back for the focus.

**Log lines.** `ATLAS_MAP_SHOWN` in `core/log_markers.py`, for each map drawn: its name,
its size, its pins, how many have their label, its dots, and the time the drawing took.
On an invisible display, drawn in software, a map takes 50 to 100 milliseconds; its
budget comes with stage 10. The GUI tests step through every map and check each line's
counts against `core/atlas.py`, close on a region and open on the world again, and
resize the window to see the map drawn smaller and then at its first size.

A release cut before stage 7 would ship the maps to look at, with the stand-in keys and
nothing to open.

## What stage 7 built (2026-12-13)

Four choices were the user's, asked before the work: taps as well as keys; a region's
name, counts and places below the world; a region opening on its pin with the most
stories; Return on a pin always going into its list.

**Where the reader is** (`core/atlas_cursor.py`, no Kivy). `AtlasCursor` holds the map,
the thing in focus on each map and the story in focus in a list, and answers a key
(`press`), a tap (`choose`, `choose_story`) and the Back button (`back`) with an
`Outcome` that says what changed. The screen draws what the outcome names and decides
nothing itself. The world opens with the focus on North America. Each map remembers its
own focus while the atlas is open; leaving a region puts the world's focus on that
region. In a list Up and Down stop at the ends, and Left and Right do nothing.

**What is below the map** (`core/atlas_place.py`, `ui/atlas_place_panel.py`).
`place_shown` makes the text for a pin or a region: a story's title as the app shows it
everywhere (in parentheses when the title is not Barks's own), the year it was
submitted, its own name for the place unless that is the pin's label already, and the
pages marked for the place. A region's story count is of different stories: one set in
two of its places is counted once. The panel starts at the foot of the map's paper,
higher for the world's wide map than for a region's. Its rows scroll, keep clear of the
scroll bar, and take the app's focus ring; a region's place names wrap as one run of
text that never breaks inside a name.

**The focus on the map.** The theme's ring is close to the land's colour, so the map
shows its focus in the picture's own style: the label light on dark, and a pin larger
with a ring about it. A label left off the map for want of room shows while its pin has
the focus, in whichever of its eight places covers the least. Moving the focus draws the
pins and labels again and keeps the picture under them. `mark_at` in `core/atlas_map.py`
says which mark a tap is on: a label first, else the nearest pin within a finger's
reach; a dot on the world takes no tap.

**Opening a story.** The atlas closes and then hands the story to
`MainScreen.goto_title_from_atlas`, as the document reader hands on a figure's story:
the title view offers the first marked page, with the rest to step through, where the
story has pages marked for the place (19 of the 155 do), and the title otherwise. After
a pick by key the keys are on the title view; after a tap they stay with the tree.

**Coming back.** An atlas left for a story opens next where it was left (the region, the
pin, the row), whether by Go Back or by the Atlas row itself; an atlas closed by Close
opens next on the world (decided in the work, 2026-12-13). The bar's title has the
region's name under it while the reader is in one.

**Log lines.** `ATLAS_FOCUS_ON`, `ATLAS_REGION_ENTERED`, `ATLAS_REGION_LEFT`,
`ATLAS_STORIES_ENTERED`, `ATLAS_STORIES_LEFT`, `ATLAS_STORY_OPENING` and `ATLAS_RESUMED`
in `core/log_markers.py`; a story's row logs its ring as every ring does. The GUI tests
reach every region and every lone pin with the arrows, go into each region and out, open
a story by key and come back to its row by Go Back, walk Duckburg's fourteen rows to
see the list scroll, and do the same round by taps, with a story opened at its marked
page. They ask a cursor of their own which arrow leads where.

Not built yet: the map beside the stories on the two-page spread (stage 9, which still
shows one page), and timing budgets for the map's lines (stage 10). A release cut now
would ship an atlas that works, without those.

## The arrows, after trying them (2026-12-13)

With stage 7 on the app the user found the arrows in a region hard to predict, and gave
one case: Right from Kakimaw Country went to Idaho, the nearest pin but a little below,
where the eye reads the land of the Peeweegahs as the next along; and Left from there
came back by another way. Three rules were drawn on North America, each move as an
arrow, and the user chose from the pictures.

**Level first.** An arrow goes along its own row or column first: to the nearest pin
ahead that is level, however far. A pin is level when it is less than three hundredths
of the map's fitted square to the side (`ROW_SHARE`), about a label and a half's
height. With no level pin, the arrow goes to the nearest pin that way, where a step to
the side counts for two ahead and a pin more than twice as far to the side as ahead
does not lie that way at all. With nothing that way the arrow does nothing: the old
rule's leap to whatever lay that way at all (Down from Hawaii landing across the Gulf
of Mexico) is gone. In North America Left and Right now run in rows the eye can see:
Puget Sound, Kakimaw Country,
the land of the Peeweegahs, Newfoundland.

The cost is known and was accepted: a row reaches past nearer pins that are a little
off it (Left from Idaho goes to North Pacific, past Kakimaw Country beside it), and
more presses do nothing, about ten on a region's map where there were four.

**The world has no rows.** Its ten things are too few and too far apart: with rows,
Right from South America leaps to Australasia over Africa. The world's map uses the
same rule with no row, so its moves are as they were but for the leaps to the side
(nothing is above Europe or Asia now).

**The way back.** No rule of nearest things leads back the way it came: about forty of
North America's moves are one-way under any of the three. So the cursor keeps the
moves the arrows have made (`AtlasCursor`, a hundred of them), and the arrow opposite
to the last one undoes it, then the one before, a turn in the path included. A tap, or
a move on another map, starts afresh. Going into a pin's stories and out keeps the way
back.

**Reaching everything.** Since the opposite arrow now goes back whatever the moves say,
a move that could only be made by turning straight back can no longer be counted on.
`arrow_moves` checks for that: from every thing, every other must be reached without
ever pressing the arrow opposite to the one just pressed, or the whole map falls back
to plain order as before. No map does today, with or without rows.

## What stage 8 built (2026-12-13)

The atlas now says what the reader has read. The user chose how from three looks put in
words, and took the recommended answer to each of three questions.

**A pin.** Red while nothing set at its place is read, as every pin was before; its left
half in ink once something is; ink throughout when everything is. The left half, because
the tree's mark for a part-read story is the left half of a disc. A place is all read
when every one of its stories is finished, unread when none has been begun, and part
read between: one of several finished, or its one story left mid-way
(`core/atlas_read.py`, `pin_read_state`). The dots on the map of the world are marked
the same way, so the world shows at a glance where the reader has been. A region's
name is not marked.

The ink is the map's own. Four darks were tried against the red with the palette
checker of the charts' guidelines, for a reader who sees red poorly, and the ink keeps
furthest from the red for one. A pin with any ink in it has a grey glint for the red
pin's pink one.

**The counts.** Under the map the count says how many stories are finished, once any
is: "2 stories, 1 read" for a pin, "10 places, 11 stories, 2 read" for a region, where
a story set in two of the region's places is one story read. A story left mid-way is
not counted. With nothing finished the count is as it was.

**A story's row** ends in the tree's own read mark (`ReadStateDot` of
`ui/tree_view_nodes.py`): a disc for a story finished, half a disc for one part read,
nothing for one unread. Its drawing is the rule in the tree's kv file, which the app
loads at its start.

**One rule for a story's state**, the tree's: a finished story being read again is part
read for as long as it is (`ReadStates.state_of`). So a pin, its count and its rows
never disagree, and a place all read goes back to half while one of its stories is
being read again.

**Where the states come from.** The screen is given the main screen's `read_states`,
as By the Numbers is, and asks it at every open and not between: nothing is read while
the atlas is open. A story opened from the atlas and read is marked when Go Back
opens the atlas again. With no reading history, or with one that is not recorded,
every pin is red and no count says anything of reading: the atlas as stage 7 left it.

**In the log.** The line for a map drawn (`ATLAS_MAP_SHOWN`) now says how many of its
pins and dots are all read and how many part read. A pin's focus line is followed by
one for its rows' marks (`ATLAS_STORY_MARKS`). The focus line's counts say what the
page's do.

**Tests.** Unit tests for each part. A GUI test boots with a reading history of its
own (two stories finished, one left mid-way) and holds the world, South America, Peru's
count and Peru's rows to what that history gives; another holds the canned history to
three places part read. How a pin looks is for the eye: screenshots of a made-up
history were looked at before this was offered.

Not built yet: the map beside the stories on the two-page spread (stage 9), and timing
budgets for the map's lines (stage 10).

## What stage 9 built (2026-12-13)

On the two-page spread the atlas is two pages under one bar: the map on the left page
and the place that has the focus on the right, where on one page the place is under the
map. Until now the atlas kept one page in the middle of the spread's window.

**The map's page.** A map is smaller than a page: the world is a third of a page's
height, and a region about two thirds. The user chose, of three placements put in
words, the map in the middle of a page that is cream paper throughout, as a plate lies
in a printed atlas. So the map's middle stays where it is from the world to a region
and back. A tall region (South America) has the page's height to grow into and is
drawn larger than under the bar of a single page. No spine is drawn between the pages:
the paper's edge is one.

**The stories' page.** The right page whole: the place's name and its count at the top,
and the rows from there down. A long list (Duckburg's) has twice the room it has
under the map.

**How.** The kv file works out how many pages the screen is laid out across and a
page's width (`pages_across` and `page_width` of `AtlasScreen`), and sizes the page
box, the map's box and the place's box from those two. The map widget is told when its
box is a page of its own (`fills_its_box`), and then lays its paper over the whole box
and the map in the middle; its `map_foot` is the box's foot. The screen draws the map
again when that changes, as it does for a change of size, so a layout changed with the
atlas open is followed.

**Tests.** The kv file's sums are worked out in a unit test as Kivy would work them
out, for one page, for the spread, and for a window too narrow for either. A GUI test
boots on each layout and asks the app where a tap reaches the pins and the stories'
rows: under the map on one page; on the spread, the pins on the left half of the window
and the rows on the right, with the world's map clear of the top and the foot of its
page. The atlas's GUI tests pass on the matrix's spread variant (`scripts/run_gui_matrix.sh
--only spread`), on its landscape screen. Screenshots of the spread were looked at
before this was offered.

## The wallpaper behind the place (2026-12-13)

Asked for after the atlas was tried in the reader: the place's panel had a flat dark
ground, where the tree has a picture behind it. Now the place has one too, as the tree
has when a tag is pressed in Categories.

**Which picture.** Behind a pin's stories, one from one of those stories. Behind a
region's places, on the map of the world, one from any story set anywhere in the region
(chosen by the user: the other way was no picture there). `core/atlas_wallpaper.py`
picks it with the app's one image selector, shared so that what it has shown lately is
remembered across the app, and from the kinds of picture the tree's wallpaper uses
(`TOP_VIEW_IMAGE_TYPES` of `core/view_pipeline.py`, no longer private to it). A story in
none of the volumes is left out.

**When it changes.** When the focus comes to another place, and at no other time
(chosen by the user: the tree's changes on a timer too). Going into a pin's stories,
along them and out again keeps it; so does a redraw. An atlas opened again picks afresh.

**How it looks.** Under the place's own box, whatever that is: below the map on one
page, the whole right page on the spread. Dimmed as the tree's is, by the same grey at
the same strength (`WALLPAPER_COLOR` and `WALLPAPER_OPACITY` of `AtlasScreen`), and
fitted to cover the box. The rows' stripes were see-through already.

**How.** The picture is read and decoded off the UI thread by a `PanelTextureLoader`,
as the tree's is; the one already up stays until the next is ready, and a load overtaken
by a later move of the focus is never put up. The picture is let go when the screen has
left the window. Two lines are logged, `ATLAS_WALLPAPER_PICKED` and
`ATLAS_WALLPAPER_UP`: the GUI test waits on the second, and checks the story named by
the first is one of the place's own.

## The world across the spread (2026-12-14)

Asked for after the spread was tried in the reader: on a page of its own the map of
the world, twice as wide as tall, was a third of the page's height and looked too
small. It now lies across both pages, at the top under the bar, and the region that has
the focus (its name, its counts, its places and its wallpaper) is in a band across both
pages under it (chosen by the user), as on one page but wider. A region's map is as
stage 9 left it: the left page, with the stories on the right.

**How.** The screen says which map is shown (`shows_the_world` of `AtlasScreen`), set
before the map is drawn, and the kv file lays the spread out by it: the map's box is a
page of its own (`fills_its_box`) only for a region. For the world the box is both
pages' width and up to `WORLD_SHARE_OF_THE_SPREAD` of their height; the map wants two
thirds of it at that width, and the place has the rest, from the foot of the map's
paper down. The property is not named "on_...": Kivy takes such a name for an event,
and a kv rule that reads it is then never worked out again when it changes. The first
try had that name, and a region kept the world's layout.

**Tests.** The kv file's sums are worked out for the world and for a region on each
layout. The GUI test of the two layouts asks the app where a tap reaches the world's
marks (well into each half of the window on the spread), checks the world's map is
drawn about twice as wide as Europe's there, and that it is as wide again once Europe
is left. Screenshots were looked at before this was offered.

## A tap anywhere within a region (2026-12-14)

Asked for after the world was tried by touch: on the map of the world a tap went into a
region only on the region's name. Now a tap anywhere within the region does, land or
sea.

**What a region is, for a tap.** The part of the globe its own map shows: its box of
longitude and latitude, the sea in it too (chosen by the user: the South Seas' islands
are too small for a finger, and the region's map shows that sea anyway). Sea in no
box, the middle of the Atlantic or the far south, takes no tap, as before.

**Where two overlap.** The boxes overlap in five places: Central America, the Middle
East (three deep), south-east Asia. A tap there is in the region whose name is drawn
nearest it (chosen by the user); a name with no room to be drawn counts from its
region's own spot.

**What still comes first.** A tap on a pin, within a finger's reach, or on any label
is that pin's or that region's, as it was: only a tap on neither is looked up by
where it is. A place's dot takes no tap of its own, so a tap on one goes into its
region.

**How.** A map can now be read backwards: `position` of a `MapView`
(`core/atlas_projection.py`) gives the longitude and latitude at a spot, by Newton's
method on the Equal Earth polynomial for the world. `region_at` of
`core/atlas_map.py` finds the region from it, and the map widget asks it when
`mark_at` finds no mark. The cursor's `choose` does the rest, as for a tap on the name.

**Tests.** The way back is checked against the way there, on both kinds of map and
at the world's edges. The GUI suite taps only what the app names, so the map names a
spot within each region (`within` of `core/atlas_map.py`): a dot of the region's own
that no name is drawn over and no pin is near. The GUI test taps it for every region,
on one page and on the spread, and goes out by the bar's Back each time.

## Half a page for the map (2026-12-14)

Asked for after the single page was looked at again: the map's paper went no lower
than the map did, so the place under it started higher for the world's wide map than
for a region's, and never where the main screen's two views meet. On one page the
map's paper is now the top half under the bar, exactly, as the tree's half is on the
main screen, and the place has the bottom half. The map is in the middle of its
paper: the world's has cream above it and below (accepted by the user), a region's
all but fills it.

The spread is as it was: a region's map on the left page, all paper; the world's
across the top of both, on paper that goes no lower than the map does.

**How.** The kv file works out one more thing of the screen's own, `stories_beside`
(a region on the spread), and the map's box is all paper (`fills_its_box`) everywhere
but for the world across the spread. Paper that fills its box ends at the box's foot,
so the place starts there: `MAP_SHARE` of the page, a half.

**Tests.** The kv file's sums say the map and the place have half the page each on
one page, for the world as for a region. Screenshots of both, and of the spread, were
looked at before this was offered.

## No ring on a story opened by a tap (2026-12-14)

Found by the user with the mouse: a story clicked in a region's list opened, and Go
Back came back to the region with the focus ring on that story's row. A ring says
where the keys are, and no key was ever on the row. Now an atlas left for a story by a
tap opens next on the story's pin, its stories listed and none ringed; Return there
goes into them at the first, as from any pin. Left by Return on a story, it opens next
on that story with its ring, as stage 7 built it ("Coming back" above).

**How.** `_open_the_story` of `AtlasScreen` takes the cursor out of the pin's stories
(`back` of `AtlasCursor`) before it closes, when the story was not opened by the keys.

**Tests.** Unit tests for a tap on a story from the pin and from another row the keys
were on. The GUI test of taps goes back from a tapped story and checks no row was ever
ringed, then that Return goes into the stories at the first.

## A picture behind the map too (2026-12-14)

The cream paper the map lay on is gone: the map is drawn on nothing of its own, and its
texture is cleared to nothing, so whatever is behind its box shows about it and in the
corners the world's oval leaves (`ui/atlas_map_widget.py`). The ink line about the map
is its edge.

What is behind it is the wallpaper (`ui/atlas_screen.kv`):

- **On the two-page spread** the place's picture is behind both pages under the bar,
  the map and the stories alike. One picture, as before.
- **On one page** the one picture over the whole page would be cut to a tall strip, so
  the map's half has a picture of its own (`atlas_map_wallpaper`): another from the same
  place's stories, picked by `pick_another_wallpaper` in `core/atlas_wallpaper.py`,
  which passes over the first picture if a few picks find another. A place whose stories
  have one picture has it behind both halves.

Both change together, when the focus moves to another place and at no other time. The
second has its own loader and its own two log lines (`ATLAS_MAP_WALLPAPER_PICKED`,
`ATLAS_MAP_WALLPAPER_UP`), logged on one page only. A layout changed with the atlas open
picks again for the new layout.

The map's picture is drawn at four fifths of its strength (`_MAP_OPACITY` in
`ui/atlas_map_widget.py`), so a little of the wallpaper shows through the sea and the
land. The pins and the labels are drawn at full strength. 85% and 75% were tried first.

*Changed 2026-12-22: only the sea lets the wallpaper through now. See "The wallpaper
through the sea alone" below.*

## Larger maps of the regions (2026-12-14)

On the two-page spread every region's map had the left page, a tall one: South America
and Africa all but filled it, and the wide regions were small in it (Asia two fifths of
it, Australasia a third). Three things changed.

- **A wide region lies across both pages**, with its stories in a strip under it, as the
  map of the world does. A map is a wide one at `WIDE_MAP_SHAPE` times as wide as tall
  (`is_wide` in `core/atlas_map.py`): North America, Asia, and Australasia and the South
  Seas. The screen keeps `map_lies_across` true for the world and for those, and the kv
  file lays the spread out by it.
- **The others have the stories beside them, in less room**: the map has
  `MAP_SHARE_BESIDE_THE_STORIES` of the pair's width, two thirds or so, and the stories
  the rest. The words quoted beside a story's title are cut shorter there.
- **A region's map is stretched a little to fill its space**: by up to a fifth, one way
  (`MOST_STRETCH`, `region_view` in `core/atlas_projection.py`). On one page too, where
  Australasia, twice as wide as tall, was two thirds of the height of its half and is
  now four fifths. An ordinary flat map of the world widens North America by more than
  this does. The map of the world is not stretched.

Across the spread North America's map is narrower than its box, and with its pins and
labels sized for the box five of its thirty-three labels found no room. They are sized
for the map there (`show` in `ui/atlas_map_widget.py`): a sixth smaller, and all but a
few are on the map again.

## The Russia tag is gone (2026-12-14)

*City of Golden Roofs* was the one story tagged Russia, and so the one story at the pin
on Moscow. The story never goes there: all that is Russian in it is a line of Scrooge's
on its second page, in Duckburg, "Things are different than when I sold concertinas to
the Czar's cavalry!". The tag is older than the atlas, which took it over as it was
(`atlas-place-tags.md` and `atlas-positions.md` record it as it stood). It is removed
from `barks_tags_enums.py` and `barks_tags_data.py`, and the pin with it; the story
keeps Indo-China and Tangkor Wat. The wiki's table of tags still lists it until that
repo's own session regenerates it.

## What stage 10 built (2026-12-14)

The finish.

- **Timing budgets.** The three atlas lines that carry a duration are held to a budget at
  each GUI test's teardown (`tests/gui/barks_gui/timings.py`): a map drawn
  (`ATLAS_MAP_SHOWN`, 0.3 seconds at the slowest over the atlas's tests, one page and
  the spread, so a budget of one second), and a wallpaper loaded behind the place and
  behind the map (`ATLAS_WALLPAPER_UP`, `ATLAS_MAP_WALLPAPER_UP`: 0.6 seconds at the
  slowest, two seconds each).
- **The how-to.** `docs/how-to-use.md` has a section, The Atlas, a line under The Stories
  in its account of the tree and a paragraph on the keys. With it the how-to takes eight
  pages where it took seven, so `scripts/page_backgrounds.py` lists an eighth background,
  the maintainer's choice: the painting of the ducks under sail, among volume 8's extra
  art. The app's pages were made again and recorded.
- **The walkthrough.** `docs/code-walkthrough.md` counts six top-level screens and has a
  section on the atlas, module by module.
- **Credit.** Natural Earth is named in the how-to's section and beside the licence in the
  README.
- **The backlog.** The atlas is ticked.

## The wallpaper through the sea alone (2026-12-22)

With the whole map at four fifths of its strength, the wallpaper was too faint to be seen
as a panel and strong enough to look like stains on the sea and shading on the land. A
solid map was considered and turned down: on one page a region's map all but fills its
half, and the app has Barks from wall to wall.

Now the land, the coasts and the borders are solid, and the sea alone lets the wallpaper
through, more of it than before: the sea is drawn at 65% (`_SEA_OPACITY` in
`ui/atlas_map_widget.py`). The panel can be made out in the water, and the coasts and pins
stand clear of it. A region that is mostly land, as Asia is, shows less of the panel than
it did (accepted by the user, after trying it). The land is a brighter yellow, with no
dimmed picture mixed into it.

**How.** The sea is given its strength as it is drawn into the map's texture, and the
texture is then shown at full strength. The texture is cleared to the sea's own colour at
no strength: cleared to black, the sea would blend with that and come out darker.

## Small things, after a review (2026-12-22)

- **North America opens on Alaska**, not on Duckburg (chosen by the user). A region still
  opens on its pin with the most stories, but never on Duckburg while it has another pin:
  "14 stories" there read as if no more were set at home, and they are only the ones tagged
  with it.
- **Narrow lakes are gone from the regions' maps.** The ink of their two shores met, and
  the black blob looked like a read pin. The script keeps a lake only if it is wide enough
  as well as large enough (`lake_width` and `least_lake_width` in
  `scripts/generate_atlas_outlines.py`). Most of those dropped are reservoirs, several of
  them later than the stories.
- **North America's map ends at 6.5 north**, not at 5. Emeraldville and British Guiana sat
  on its bottom edge, the second with no room for its label. Both are on South America's.
- **A story's own name for the place** goes under its title where the stories are beside
  the map (`captions_below` in `ui/atlas_place_panel.py`): on the title's line it was cut
  short. It is left out where it is the story's title, as with *Forbidden Valley*.
- **The how-to** says that the arrows go along a row or a column first.

## Off the Earth (2026-12-23)

The eight stories set on the Moon and beyond it are on a chart of the sky, a seventh region
named "Off Earth" (the user's choice of name, and of a night sky over a chart on paper, both
from pictures).

- **The way in** is a small moon in the top right corner of the world, which the globe's
  oval leaves empty, with the region's name under it. The arrows reach it from Asia, and a
  tap on the moon or on its name goes in.
- **The chart follows Barks's own**: the wall chart in *Island in the Sky* has Earth, Mars,
  the asteroids and Jupiter in a row; Gus's diagram in *On the Dream Planet* has his green
  and white planet beyond an orange Pluto; the golden moon of *The Twenty-four Carat Moon*
  hides behind the Moon; Valhalla of *Mythtic Mystery* is a dark body near the Earth.
- **Two stories gained the Outer Space tag** for it: *Gyro's Imagination Invention*, with the
  caption "Jupiter, as Donald imagines it", and *On the Dream Planet*.
- **Left out**, since what comes from space comes to the Earth: *Micro-Ducks from Outer
  Space*, *Lost Beneath the Sea* and *Officer of the Day*. *Interplanetary Postman* belongs
  there, and waits for its volume.
- **Where things are** is `core/atlas_sky.py`, in the chart's own measure of 100 by 50, and
  not `BARKS_PLACE_POSITIONS`, which is latitude and longitude: a place in
  `BARKS_PLACES_OFF_THE_EARTH` may have none. The chart takes the shape of its space; the
  globes keep theirs. The Earth on it is the world map's own outlines, seen from space.
- **The asteroids' pin** is high on their belt, level with Valhalla and the dream planet, so
  that Right goes along the three; lower, the dream planet was reached from Valhalla alone.

## Open points

- **Places with no natural spot.** Latin America has seven stories, most in invented
  countries; Atlantis is on a sea bed. Stage 1 proposes a spot for each.
- **Covers and one-pagers** that carry a place tag: on the atlas with the stories, or left
  out? Proposed: on it, since the tag search lists them.
- **How fine the outlines are.** Settled by the trial: the coarse set for the world, the
  middle set for the regions.

## Later, if at all

- **Marked pages** for the place tags added on 2026-12-12, so that a story opens where the
  ducks arrive.
- A map of Duckburg, journeys drawn as lines, a year scrubber, and a layer for places only
  spoken of (the Locations index).

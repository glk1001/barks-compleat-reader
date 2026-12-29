# Plan: the wall of sound effects

<!-- cspell:ignore CLIK CLUK YEOW -->

> Status: **built 2026-12-25**, the day after it was proposed. The layout was agreed from a
> mock-up. The maintainer has looked through the tiles, and the choices made are in
> `scripts/sound_effect_choices.txt`. The wall's file and the new how-to pages go out in the
> next data pack; with an older one the tree has no row for the wall.
>
> - [x] Stage 1, the tiles, and the maintainer's look through them (`a2eb95cf`, `fb3f8c4e`)
> - [x] Stage 2, the table and its checks (`e64e52d6`)
> - [x] Stage 3, a screen that opens and closes (`9c8e3032`)
> - [x] Stage 4, the wall, and opening a story (`9f05c5b6`)
> - [x] Stage 5, the two-page spread, with the whole panel (`efde3112`), a picture behind it
>       (`8d46ea5c`) and the second order (`f9883578`)
> - [x] Stage 6, finish

A screen packed edge to edge with the noises Barks lettered, one tile for each sound word, to
wander around with the arrow keys. Choosing a tile opens the story at its page.

It is the first half of the backlog's *Walls of small things* (`docs/BACKLOG.md`, "Fan
features"). The signs may be a second wall later. Donald's insults are words and not pictures,
so they are now an item of their own there.

## Decided (2026-12-24)

- **Sound effects first**, and alone.
- **One tile for each word**, not one for each time it is lettered.
- **The most used first**, so the wall runs from the famous noises to those lettered once.
- **The layout** of the mock-up, described below.

On 2026-12-25:

- **The name** is *Sound Effects*.
- **In the tree** it is under *The Stories*, after *Dollars and Cents*.
- **The tiles are encrypted**, as the panels zip's pictures are: they are pieces of the comics.
- **A second order**, by the alphabet, from a button in the bar. The wall still opens on the
  most used.

Everything else is proposed.

## What the data says

Counted on 2026-12-25, from the OCR files and an index built from them that morning. In that
index the noises a voice makes (GULP, SNORT, YEOW) are no longer sound effects.

- 4,551 of the index's 77,564 speech groups are sound effects, in 461 titles.
- They hold 735 different words, once a letter drawn out three times or more is cut to
  two. The maintainer dropped 24 of them. That leaves 666 tiles: 42 words are lettered only in
  a picture another word has, and three are on pages with no restored image, in two
  one-pagers. 305 of the tiles are of a word lettered once.
- A picture that is dropped can come back as the tile of another word in it: with BOO dropped,
  WOO! SOO! BOO! went to SOO. So the other words of such a picture are dropped as well.
- A word's count is the number of effects it is in, as in the Sound Effects cloud
  (`sound_effect_counts` in `scripts/word_cloud_weights.py`): BANG! BANG! BANG! is one. By
  that count the commonest are CRASH, with 170, ZOW, BAM, CLICK and THUD.
- The index says what is a sound effect, and in which panel, but not where in the panel. The
  preliminary OCR files have a box for every one. The app does not have those files, so the
  tiles are cut on the main PC.
- 25 effects cropped at random were all clean: the right lettering, whole, and readable.
- Some are verbs more than noises (FUMBLE, SHAKE, POUR). They stay: they are funny.

## How it works for the reader

**The wall** is rows of tiles, like courses of brick. The tiles of a row are one height and of
different widths, and the row exactly fills the page. There is no white space: a tile takes in
the drawing around its lettering, and never crosses its panel's border. About 38 tiles fill a
page, so the whole wall is some 18 pages of scrolling.

**The tile in focus** has a yellow frame. What is said of it is the word, how many times Barks
lettered it, and the story and year the tile is from.

| Layout | The wall | The tile in focus |
|---|---|---|
| Two-page spread | the left page | the right page: its whole panel, with the words under it |
| Single page | the top two thirds of the page | the foot of the page: its whole panel, with the words beside it |

**The six keys:**

| Key | What it does |
|---|---|
| Left, Right | the tile before or after, running on from the end of one row to the next |
| Up, Down | the tile above or below, the one most nearly over or under; the wall scrolls |
| Return | opens the story, with the tile's page offered |
| Escape | the bar's Close button, with the order's to the left of it |

A tap on a tile puts the focus there, and a tap on the tile in focus opens its story. Opening a
story closes the wall and selects the story in the tree. Go Back reopens the wall at the same
tile.

**The order's button** is named by the order it gives: *A to Z*, and then *Most used*. A press
puts the focus on the first tile of the new order. By the alphabet a word is easy to find, and
the families are together, as SPLASH and SPLAT are; a hyphen counts for nothing. Go Back from a story keeps the order; Close goes back to the most used.

## How it is built

Logic free of Kivy in `barks_reader.core` and a thin screen in `barks_reader.ui`, as the Ledger
is.

**The tiles** are cut by a script, `scripts/generate_sound_effect_tiles.py`, from the restored
pages, the OCR boxes and the panel-segments files. It writes a page to open in a browser: the
wall, where pressing a tile shows the word's other letterings to choose from. For each word it:

- takes the biggest lettering of it where the word is alone and lettered once, if there is one;
- widens the box to a shape between square and about twice as wide as tall, and holds it
  inside the panel;
- never uses one picture for two words. The mock-up's TICK also has CLIK and CLUK in it. The
  word with the fewest letterings picks first, and one with none left is named with the tile
  that has its picture;
- lets a small hand-kept list, `scripts/sound_effect_choices.txt`, overrule its choice, or leave
  a word out.

The mock-up shows why the list is needed: ZOW, one of the two most used words, got a faint
see-through one.

**In the data pack** they are one file, `Reader Files/Sound Effects.zip`: the table, plain, and
the tiles, encrypted. It is 18 MB, against 1.3 GB for the panels zip. Cutting them in the app
instead would mean decoding a whole page for each tile. The file is a generated set, recorded in
`scripts/generated-files.json`, and one of the entries of `scripts/data_manifest.py`. A reader
with an older data pack has no such file, so the app must do without it.

**The table** is written by the same script, in the form `core/sound_effects.py` gives it: the
word, its count, the title, the page, the panel, and the tile's picture and shape. The shapes let
the rows be worked out before any picture is loaded.

**The whole panel** is cut from the page in the reader's own volume, by the
panel-segments file the app already has. That is one page decoded, about 45 ms on the main PC,
off the UI thread, and only once the focus has rested. With the volume missing, the tile is
shown enlarged instead.

Checked on 2026-12-25 for all 666 tiles: the boxes fit the volumes' own pages exactly, the 12
on a bundled override page among them. A scan of another size has its boxes scaled to it. The
panel and its words change together, once the focus has rested for 0.15 seconds, so the
page never says one word and shows another. A reader with prebuilt comics has no
volumes, and gets the tile. A tap on the panel or its words opens the story. Behind the panel
is a faint picture from its story, as behind the Ledger's sums; the wall leaves no room for one
on its own part.

On one page there was at first only a line under the wall, with no panel. The foot of the page
was given to the panel on 2026-12-28, for this wall and the characters' alike: a third of it,
as half would leave the characters' wall two rows and part of a third.

**The rows and the focus** (new, in `core`): the packing of the tiles into rows for a width,
and where each arrow goes. Pure functions, tested without Kivy.

**The screen** (new, in `ui`), modelled on the Ledger's, now `ui/quote_book_screen.py`. Only
the rows in view and a few either side have their pictures loaded.

**Opening a story** is `MainScreen.goto_title_with_pages`, as for the Atlas and the Ledger.

**Navigation**, by the Ledger's recipe: a destination, its view state and reopen kind, a node
in the tree, the press action and the screen switch.

**Log lines** in `core/log_markers.py`: opened and closed, the wall up with its count of tiles,
the tile in focus, its panel up, a story opening, and back on the tile that was left.

**The nightly check** (`scripts/validate-barks-reader-files.py`): each tile has its picture, which
decrypts, decodes and is the shape the table says. The index has a sound effect with that word on
that page of that story. The counts agree with the index, so a rebuilt index shows up as a stale
wall.

## Stages

Each stage is its own change, green on its own.

1. **The tiles.** The script, and the wall drawn whole as pictures. *Needs the maintainer:* one
   look through, naming the tiles to swap or drop.
2. **The table and its checks.** The table, the tiles' file, the validator's check.
3. **A screen that opens and closes.** The navigation, an empty page reached from the tree, its
   log lines, and a GUI test that closes it both ways.
4. **The wall, and opening a story.** Rows, focus, scrolling, taps, the line at the foot, and Go
   Back to the same tile.
5. **The two-page spread.** The wall on the left page and the panel on the right.
6. **Finish.** *Done 2026-12-25.* GUI timing budgets, a leak test and the spread matrix
   (`scripts/run_gui_matrix.sh`), `docs/how-to-use.md` with its generated pages, which then go
   in the next data pack, `docs/code-walkthrough.md`, the README, the backlog item ticked.

## Left for later

- **A wall of signs.** 5,162 groups and 2,815 different texts, but most are a word or two:
  over 400 are Beagle Boys' jerseys, and 95 are the car's 313. The good ones are long, such as
  "Potts Pottery: Pot Your Petunias in a Potts Pot". About 570 have five words or more, repeats
  included, and that is the list to choose from.
- **Every lettering of a word**, behind its tile. All 4,551 crops would be about 90 MB.

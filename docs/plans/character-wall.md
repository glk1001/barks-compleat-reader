# Plan: the wall of characters

> Status: **built 2026-12-28**, the day after it was proposed. The tiles are cropped to the
> character, as was agreed from a trial of 30, and any of them can be fixed or moved to another
> panel by hand (`scripts/character_tile_choices.txt`). The wall's file and the new how-to pages
> go out in the next data pack; with an older one the tree has no row for the wall.
>
> - [x] Stage 1, the list of characters
> - [x] Stage 2, the tiles, and the maintainer's look through them
> - [x] Stage 3, the wall's file and its checks
> - [x] Stage 4, the screen, with the two-page spread
> - [x] Stage 5, the second order, and a look through the spread's panels
> - [x] Stage 6, the button for a character's stories
> - [x] Stage 7, finish

A screen packed edge to edge with the characters Barks drew, one tile for each, to wander
around with the arrow keys. Choosing a tile opens the story its picture is from. It is the
wall of sound effects (`docs/plans/sound-effects-wall.md`) with faces for noises, and stands on the character tags (`docs/plans/character-tags.md`).

## Decided (2026-12-27)

- **Nothing is censored.** The reader's rule holds here: a drawing that is a racial caricature
  is a tile as any other, Bombie the Zombie among them. No character is left off for it, and
  no panel is chosen or passed over for it.
- **The order**: those in the most stories first, from Donald, then the one-offs by the year of their story,
  with a button for *A to Z*.
- **Return opens the story of the picture**, whoever it is of. The list of a character's stories
  is behind a button, and Donald, Scrooge and the nephews have none.
- **The tiles are cropped to the character**, and any of them can be fixed by hand.
- **The tiles are cut from the big pages**: the restored pages at four times their size, which
  the library has of every one.
- **The maintainer can supply a picture** in place of any tile, whenever one is wanted.
- **The wall's name** is *Characters*, as proposed, and in use since stage 4.

## What the data says

Counted on 2026-12-27, from the tag tables, the OCR files and the search index, and again
after stage 1.

- **371 one-off characters**, each in one story, after stage 1 took 20 tags off. Five are
  heard only, and get no tile: Alvis Lessly, Clipski, Jeems, Miss Twidley and Shoeless Pashly.
- **27 more** are under Secondary Characters, the six pig villains among them.
- **Primary Characters** has five that are characters: the Beagle Boys, Daisy, Gladstone, Gyro
  and the Junior Woodchucks. Its other three tags sort stories (*Gyro in GG series*).
- **Donald, Scrooge and the nephews have no tag**, so the wall names them itself. The nephews
  are one tile.
- That is **some 400 tiles at most**.
- **Where a character is on a page is not recorded anywhere.** The OCR says who speaks in
  which panel, which finds the panel, and the box round the character has to be made.
- 344 of the one-offs speak in a panel they are not said to be outside of; 65 of them in
  only one such panel, so there is no other to choose without looking for silent ones.
- The other 27 have no line, or are only heard from outside the panel, or speak on a page with
  no panel records. Stage 1 looked each of them up.
- The vision pass's page records list who is drawn on a page, silent or not. They prove a
  character is there but not that one is absent: Siwash and Roscoe the robot are drawn,
  and not listed.

## What the trial showed

30 tiles were cut on 2026-12-27: 9 regulars, 12 one-offs and 9 awkward ones. Panels were
proposed from the speaker calls, and the boxes placed by eye on a grid over each.

- **All 30 can be recognized**, and make a better wall than the same 30 as whole panels, which
  are mostly balloons at that size.
- **One-offs are easy**: all 12 had a good tile among the first four panels proposed.
- **Donald and Scrooge are not.** "Alone, in a big panel" finds long shots, silhouettes and
  funny hats. They needed a second search, among more panels.
- **A character with one line** can still have a good tile (Pedro, S. McPooch). In a crowd,
  who is who comes from the words and the balloon tails, and needs checking (Cloakan Dagger).
- **The edge of a balloon** is in some tiles (Zippo, Harpie Agnes). The OCR has each text's
  box, so a proposed crop can be steered away from it.
- **The sizes are enough.** The crops are 245 to 575 pixels tall on the restored page, most
  of them over 350.

## Fixing tiles by hand

Every tile can be overruled, one at a time and at any time, by a line in
`scripts/character_tile_choices.txt`: the sound effects' choices file, with a box added.

<!-- cspell:disable -->
| Line | What it does |
|---|---|
| `Zippo = 9/152/8` | another panel, as volume/page/panel; the proposed box if there is one, else the whole panel |
| `Zippo = 9/152/8 @ 8 5 58 76` | that panel, and this box: left, top, right and foot, in hundredths of the panel |
| `Zippo = zippo.png` | a picture of the maintainer's own, whole; the story it opens is still that of the proposed panel |
| `Zippo = 9/152/8 with zippo.png` | the same, and the panel it opens; a box may be given too |
| `Zippo = drop` | no tile |
<!-- cspell:enable -->

- **Any panel of any volume will do**, not only one proposed. The script checks that the panel
  exists and the box is in it. It does not check that the character is there.
- **A box is in hundredths of its panel**, so it holds for a page scanned at another size.
- **A fix is never lost.** The proposed boxes are in a file of their own,
  `scripts/character_tile_boxes.txt`, written alike, which the vision pass fills. Proposing again
  changes that file alone, and a choice always wins over it.
- **A picture of your own** is a PNG, JPEG or WebP in the library's `Character Tiles` folder
  (`~/Books/Carl Barks/Character Tiles`), which is outside the repo as all the art is. It is
  made as tall as the other tiles, 400 pixels, and one that is smaller is left as it is. What
  is transparent in it becomes white. The line can be added at any time, before the wall is
  out or after.
- **A doubt** about a proposed picture is a note at the end of its line, after a `#`. The review
  page has those tiles' names in red, and can show them alone.

**The review page** is where the lines are made, as for the sound effects. Pressing a tile
opens it, and there:

- its other panels are shown, to press the one wanted: up to eight for a one-off, and two
  dozen, one from each of as many stories, for a regular;
- **the crop can be moved and resized** by dragging a frame over the whole panel, with the tile
  drawn beside it as it will be;
- **a panel that is not shown** can be asked for by volume, page and panel. The page has no
  picture of it, so it appears when the script is next run, to be cropped then;
- a tile can be dropped, or put back as proposed.

The page keeps the changes in the browser until they are copied out, as lines for the choices
file. **Its pictures are inside the page**, as one file: a Firefox kept in a sandbox opens a
page in a temporary directory without the pictures beside it, as the trial found. It is about
100 MB, and opens in a second or two. The wall on it is of the tiles as the app has them. The
panels to choose from are half their size, so a tile that has just been changed looks fuzzy until
the script is next run.

After the wall is out, a fix is a line in the file, a run of the script, and the next data pack.

## How it works for the reader

As the wall of sound effects does, in keys, taps, focus frame, Close and Go Back, except:

- **What is said of a tile** is the name, the story its picture is from, and the year. For a
  character in several stories it is how many as well: "Magica De Spell. In 10 stories; this
  is from *The Many Faces of Magica De Spell*". Donald's says "in nearly every story". A
  picture from a story where the character plays a role says so: "Black Pete, as Blacksnake
  McQuirt".
- **Return opens the story the picture is from**, at the tile's page, on every tile.
- **A button under the words**, *Read this page*, has been on every wall since 2027-01-01. It opens the
  comic at the tile's page with no stop at the title view, as a speech bubble does, and the comic's
  close comes back to the tile. A press of the tile still goes to the title view.
- **A button beside the name**, *All stories*, opens the character's list in the tree. It is there
  only while the tile in focus is of a character tagged in more than one story: 25 of them, from
  two stories to Daisy's 90. It is the first screen that goes to a tag's row in the tree.
- **Donald, Scrooge and the nephews have no such button.** They speak in 390, 162 and 397 of the
  index's 467 titles, so for Donald and the nephews a list would be nearly the whole library,
  which the tree's years and series give better. Scrooge has his own series there, and the tag
  *Uncle Scrooge not in US series*.
- **The order**: it opens on Donald, Scrooge and the nephews, and then those in the most
  stories. Nearly all the rest are in one, and those go by the year of the story, so the wall then runs from
  1942 to the end. The bar's button gives *A to Z*, filed as the Main Index files names.
- **In the tree** it is under *Explorations*, beside *Sound Effects*.

## How it is built

- **What is shared with the sound effects** is made general first, in a change of its own that
  alters nothing on the screen: the laying of rows and the cursor (`core/wall_layout.py`),
  the scroll pane (`ui/wall_view.py`), the pictures' loader (`core/wall_pictures.py`), the whole
  panel (`core/wall_panels.py`) and the screen they are on (`ui/wall_screen.py`). None of them
  cares what a tile is of: what a wall has of its own is its `Wall` (`core/wall.py`). The rows'
  height is one of its settings: faces want larger tiles, about 20 to a page and not 38.
- **The candidates.** For each character, the panels where they speak, best first: a balloon
  tail or a lone figure to go by, few other speakers, little text, and never a voice from
  outside the panel. The silent ones start from their marked page and the page records.
- **The boxes** are proposed by a vision pass: contact sheets of candidates with a grid over
  each, read for the best panel and the box, as in the trial. The answers are checked for shape
  (from about 0.7 to 1.5 times as wide as tall) and for lying inside the panel, and moved clear
  of the texts' boxes where that does not cut the character.
- **The script**, `scripts/generate_character_tiles.py`,
  with its choosing in a module of its own as the sound effects' is, cuts the tiles, and writes
  the review page and the wall's file.
- **In the data pack** the file is `Reader Files/Characters.zip`: a plain table, and encrypted
  tiles. The 666 tiles of sound effects are 18 MB, and these 398 are 16. A reader with an
  older pack has no such file, and no row in the tree.
- **The nightly check** has the sound effects' checks of the tiles, and that each tile's
  character is tagged in its story. A tag that has no tile, and is neither dropped nor heard
  only, is reported: that is how a tag added later is noticed.

## Stages

Each is its own change, green on its own.

1. **The list of characters.** *Done on 2026-12-27.* The 47 with no line, or heard only from
   outside the panel, were looked up, and 20 tags taken off with the maintainer's yes:
   - *Not characters:* Ajax (both of that name), Andy, Talltree and Snorf.
   - *Only mentioned:* Bruto (*Dangerous Disguise*), Mr. Bumblehead, King Nutmost the Rash,
     Olaf the Blue, Rimfire Remington, Susiebelle Swan, Trigger Trueshot, Professor Utterbunk
     and Yonson. Senator Snoggin is only a carving.
   - *Another name of someone tagged:* Gnossy (Gnostradamus), Squattie (Siwash) and Wild Bill
     Hiccup (Wild Bill Trueshot), which the search still finds; and two parts that are played,
     Mrs. Cootley and Lord Fatwallet.

   Eight marked pages and four heard-only marks were put right too. For stage 2: Donner and
   Blitzen are in Santa's team (`8/076`), and nothing says which is which; Swamphole McDuck is
   the skeleton in his armor (`6/020/5`).
2. **The tiles.** The candidates, the boxes, the script, the review page with its crop frame,
   and the choices file. *Needs the maintainer:* the look through, and the fix-ups.
   *Done on 2026-12-27:* 398 of 401 characters have a tile, 30 of them the trial's. The
   maintainer looked through them, the doubtful ones too, and kept them all.
   - *None yet:* Hassan Ben Jaild and Soapy Slick, whose stories are in volumes not published yet;
     and Captain Seabug, of whom only the boat is drawn, far off.
   - *In doubt:* 32 have a note. Some are only ever small, dark, turned away or in disguise. Which
     reindeer is Donner, and which whale is Samson, cannot be told. Cornelius Coot is a snow
     statue, being drawn only as statues.
   - *One-pagers* are found by `ONE_PAGER_LOCATIONS`, as the index has one under the story it is
     printed beside. Those of no story, as Ludwig von Drake's, have their restored page in the
     collection of one-pagers.
3. **The wall's file and its checks.** *Done on 2026-12-27.* The file has a row for each of the
   398, in the order the wall opens in, and is one of the data pack's entries and of the
   recorded generated files. Reading and writing it is shared with the sound effects
   (`core/wall_file.py`, `scripts/wall_zip.py`).
   - *Cut from the big pages*, all but Montmorency are the full 400 pixels tall, and he is 364.
     From the normal pages some were 80 to 150 pixels, and fuzzy.
   - *The nightly check* reads every tile as the app will, and holds each to the index and the
     tags. A character tagged later, with no tile and not dropped, is reported.
   - *For stage 5:* the readers' files have no panels for the pages of Joe (*Mechanized Mess*,
     `28/145`) and Ludwig von Drake (`28/083`), so the right page shows their tiles enlarged.
4. **The screen, on one page.** The shared parts made general, then the wall, opening a story,
   and Go Back to the same tile. *Done on 2026-12-28.* It is the sound effects' own screen with
   another wall on it, and not a second one made like it, so **the two-page spread came with
   it**: the whole panel on the right page, over a picture from its story.
   - *The caption* is laid as the sound effects' is, the name and the number of stories at the
     left and the story at the right, so it says "in 10 stories" and leaves out "this is from".
     Scrooge's says "in all his own stories, and many of Donald's", as 162 titles are not nearly
     every story.
   - *A name that carries its story*, to tell it from another alike, as "Butch (Pool Sharks)",
     is cut to "Butch", with the story beside it.
5. **The second order**, *A to Z*, and a look through the panels on the spread. *Done on
   2026-12-28.*
   - *Filed as the Main Index files names*, by its own headings: Professor Batty is under B, the Mad
     Scientist under M, and Magica De Spell under M. The caption still says the name as it is.
     Donald, Scrooge and the nephews, who have no heading there, are under D, U and H.
   - *The panels:* all 398 were looked at as the right page cuts them, and each has its character
     in it. The two with no panel records, Joe and Ludwig von Drake, are their tiles enlarged.
6. **The button for a character's stories**, and the way to a tag's row in the tree. *Built on
   2026-12-28.*
   - *It has no number.* It was to say *All 10 stories*, but the wall counts every story, and the
     tree lists those in the volumes published so far: Daisy is in 90 and her list has 84. The
     two differ for 10 of the 25 characters.
   - *It is beside the character's name*, and not in the bar, by the maintainer's wish: under the
     words. The arrows are all the wall's, so the remote reaches it from the bar: Escape is on
     Close, and it is two to the left.
   - *The list opens in the tree* at the character's row, with the keys on it, and Go Back returns
     to the tile. A story chosen from it is offered at the pages marked for the character, as from
     that row always.
   - *On one page the panel is shown too*, since 2026-12-28, in the bottom third of the page with
     the words beside it, where there was only a line under the wall. The sound effects' wall has
     it as well (`docs/plans/sound-effects-wall.md`).
7. **Finish.** *Done on 2026-12-28.* GUI timing budgets, a leak test and the spread matrix
   (`scripts/run_gui_matrix.sh`), `docs/how-to-use.md` with its generated pages, now ten,
   `docs/code-walkthrough.md`, the README, the backlog item ticked.

## Left for later

- **More of Donald.** The backlog's *A character through time*, a panel a year, could open from
  his tile and Scrooge's, by a button where the others have *All stories*.
- **A list for Scrooge**, should he be given a tag for all his stories.

## The trial's tiles

The 30, as lines for the choices file, to start it with once the maintainer has been through
them. Siwash's is new: the trial's was of his breed, in a dog book.

<!-- cspell:disable -->
```text
Donald = 10/058/5 @ 26 16 79 92
Scrooge = 22/033/2 @ 20 19 78 86
Daisy = 13/105/5 @ 36 15 80 74
Gladstone = 11/163/3 @ 36 8 81 80
Gyro = 20/150/3 @ 22 27 70 100
Magica De Spell = 30/190/7 @ 24 21 68 72
Flintheart Glomgold = 16/079/8 @ 20 18 74 100
Black Pete = 6/170/5 @ 18 16 64 84
Gus Goose = 24/129/7 @ 36 23 88 76
Yellow Beak = 1/031/2 @ 24 24 82 86
Professor Mollicule = 4/160/3 @ 24 25 98 82
Pablo Mañana = 5/051/2 @ 32 32 99 96
Madame Triple-X = 10/042/4 @ 30 1 80 80
King Nevvawaza = 9/053/5 @ 7 0 60 90
Philo T. Ellic = 11/192/6 @ 28 17 88 74
Sharky = 11/128/4 @ 16 20 73 100
Sir Gnatbugg-Mothley = 6/082/6 @ 34 25 84 82
Herman the Hermit = 8/171/6 @ 35 3 88 80
Angina Arthritis = 6/066/1 @ 17 5 70 64
Zippo = 9/152/8 @ 8 5 58 76
Mickey Mouse = 3/213/3 @ 14 33 100 92
Cloakan Dagger = 10/019/7 @ 19 28 43 82
Pedro (The Gilded Man) = 11/171/8 @ 57 44 98 82
S. McPooch = 1/120/6 @ 11 12 38 56
Bombie the Zombie = 7/119/3 @ 28 9 66 82
Little Helper = 30/208/7 @ 8 32 48 86
Terries = 16/048/6 @ 9 28 73 92
Harpie Agnes = 14/204/1 @ 25 15 84 82
Roscoe (Roscoe the Robot) = 20/175/4 @ 40 4 72 64
Siwash = 4/086/5 @ 12 19 70 95
```
<!-- cspell:enable -->

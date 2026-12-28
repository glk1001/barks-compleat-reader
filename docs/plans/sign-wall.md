# Plan: the wall of signs and headlines

<!-- cspell:ignore GNEEZLES Olde -->

> Status: **built 2026-12-28**. The size of the tiles was agreed from a mock-up of 57 signs, and
> the signs on them were chosen by the maintainer (`scripts/sign_choices.txt`). The wall's file
> and the new how-to pages go out in the next data pack; with an older one the tree has no row
> for the wall. It was made while the balloons' text was still being corrected: make it again
> after the next index build.
>
> - [x] Stage 1, the list of signs
> - [x] Stage 2, the tiles, and the maintainer's look through them
> - [x] Stage 3, the wall's file and its checks
> - [x] Stage 4, the wall, in its two orders
> - [x] Stage 5, finish

A screen packed edge to edge with the lettering in Barks's scenes: signs, posters, headlines,
book covers, notes and labels. One tile for each, to wander around with the arrow keys, and
choosing one opens its story. It is the third wall, after the sound effects
(`docs/plans/sound-effects-wall.md`) and the characters (`docs/plans/character-wall.md`), and
the last of the backlog's *Walls of small things*.

## Decided (2026-12-28)

- **The signs are chosen by hand**, some 400 to 500 of them. Claude reads every text and proposes
  the list, and the maintainer drops, adds and crops again.
- **One tile for each sign.** The same sign seen again, or seen in part, is not another. One
  Beagle Boys' jersey and one 313 plate stand for all the rest.
- **It opens by the year of the story**, and the bar's button gives *By kind*. There is no A to Z:
  too many begin "For sale".
- **The tiles are about 22 to a page.** `rows_across` is 4.8, between the sound effects' 6.1 and
  the characters' 3.6.
- **In the tree** it is under *Explorations*, beside the other two.
- **The wall's name** is *Signs and Headlines*: *Signs* alone does not say that the newspapers,
  books and notes are there. The code name is "signs".

Everything else is proposed.

## What the data says

Counted on 2026-12-28, from the search index and the preliminary OCR.

- 5,161 of the index's speech groups are lettering in the scene (`BACKGROUND` in
  `speech_types.py`), in 470 titles. They have 2,839 different texts, once capitals and
  punctuation are set aside.
- 3,478 of the groups have two words or more. All but 54 can be placed on their page: 52 are on a
  page with no restored image, panels or OCR file, one has other words in the OCR than in the
  index, and one is outside its panel.
- **Length is no guide.** 552 texts have five words or more, but that leaves out GHOUL DROOL,
  OGRE BALM and BEWARE OF THE GNEEZLES, and lets in depth gauges and price sums.
- The same few are lettered most: a dollar sign, the 313, and the Beagle Boys' numbers. So *most
  used first*, the sound effects' order, would open on the dullest.

## What the mock-up showed

57 signs were cut with the sound effects' own `crop_box`, from the big pages, and laid by
`lay_the_wall` at two sizes.

- **They can be read** at 4.8 rows across, small print and all. At the characters' 3.6 only about
  ten are on a page, and nothing more can be read for it.
- **Most crops are good as they fall.** Some need a hand: a head is over half of a painters' notice,
  and the balloons under the Raw Deal Laundry are in its tile.
- **A sign can need another.** "And darn well going to stay that way!" is the second of a pair, so
  its box has to take in both.

## How it works for the reader

As the other walls do, in keys, taps, focus frame, the whole panel, Close and Go Back, except:

- **What is said of a tile** is the sign's words, its kind, and the story and year. The longest
  signs are over 30 words, so the words are cut short in the caption: the panel has them all.
- **By kind** goes through the kinds in turn, each by year: shops and sales; warnings and notices;
  newspapers; books; letters and notes; labels and prices; and the rest. The kinds are settled in
  stage 1, by what is there.

## How it is built

- **The list** is a file kept by hand, `scripts/sign_choices.txt`,
  under a heading for each kind. A line is the sign's words and its place as
  volume/page/panel, with a box in hundredths of the panel where the proposed crop will not do. It
  is the characters' choices file in form, and shares its reading of a box. Unlike the other
  walls' files it is the whole wall, and not the exceptions to a rule.
- **The script**, `scripts/generate_sign_tiles.py`,
  finds each line's sign in the index and the OCR, cuts it from the big page, and writes the
  review page and the wall's file. A line whose sign is not found is an error that names it.
  What the two scripts before it have that this one needs is moved to where all three can use it,
  in a change of its own.
- **The review page** has the characters' crop frame. It can also show the signs that were left
  off, as words, so that one can be asked for.
- **In the data pack** it is one zip in `Reader Files`, a plain table and encrypted tiles, as the
  others are. A reader with an older pack has no row in the tree.
- **In the app** it is a `Wall` in a module of its own in `barks_reader.core`, with its file's
  path, its node in the tree and its log lines. The screen is the one there is.
- **The nightly check** has the other walls' checks of the tiles, and that the index still has each
  sign's words on its page.

## Stages

Each is its own change, green on its own.

1. **The list of signs.** *Done on 2026-12-28:* 497 signs from 238 stories, and the maintainer
   content with them drawn as a wall, to be looked at closely in stage 2.
   - *Ten kinds:* shops and businesses, for sale, warnings and notices, newspapers, books and
     diplomas, posters and shows, letters and notes, labels and patents, places and signposts,
     and the McDucks and the Beagle Boys.
   - *14 lines have a note* that the crop wants a hand.
   - *For stage 3:* the index is of 2026-12-25, and has two signs of `22/184` in panel 2. The OCR
     was put right on 2026-12-28, and has them in panel 1, as the list does.
2. **The tiles.** The script and the review page. *Needs the maintainer:* the look through.
   - *The script* is `scripts/generate_sign_tiles.py`, run as `docs/commands.md` says. It writes
     the review page. The wall's file is for stage 3, with the module that reads it.
   - *A one-pager's page* may be in the volume of the one-pagers, so its signs are looked for
     there too.
   - *500 signs:* that found three more, the Olde Swami (`20/125`), *Give an old pin* (`28/035`)
     and *The Secret of My Billions* (`16/158`).
   - *The 14 noted crops* have boxes of their own, *313* and the *S.S. Malaria* from better
     panels. Six keep a note, as the sign is cut off or covered in the drawing itself.
   - *Looked through on 2026-12-28:* six dropped and *Baby kills mother* added, which leaves 495
     signs from 237 stories.
3. **The wall's file and its checks.** *Done on 2026-12-28.* `Signs and Headlines.zip` has a row
   for each of the 495, by the year of its story, and 23 MB of tiles. It is one of the data pack's
   entries and of the recorded generated files.
   - *The nightly check* reads every tile as the app will, and that the index has each sign's
     words on its page. It does not hold the panel to the index's: see the next point.
   - *The index was not rebuilt*, as the OCR was still being corrected. A correction to another
     balloon of a page renumbers its signs, so the script knows a sign by its words. One whose own
     words are corrected is an error that names it, until the index is next rebuilt.
   - *The kinds* are `SIGN_KINDS` in `core/sign_wall.py`, in the wall's order.
4. **The wall** *(done 2026-12-28)*, in its two orders, with a GUI test that opens a story from
   it and goes back. A long sign's words are cut at 60 letters beside its panel, and the two
   ornaments the app's font has not got are left out of them.
5. **Finish.** *Done on 2026-12-28.* GUI timing budgets, a leak test (by kind, to a story and
   back) and the spread matrix (`scripts/run_gui_matrix.sh`); `docs/how-to-use.md` with its
   generated pages, still ten, where Characters now comes first and has what is said of all
   three walls; `docs/code-walkthrough.md`, `docs/commands.md`, the README, and the backlog
   item ticked.

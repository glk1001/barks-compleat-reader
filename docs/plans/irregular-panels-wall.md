# Plan: the wall of irregular panels

> Status: **built, 2027-01-02.** It has 193 panels, picked in
> `docs/plans/irregular-panels-entries.md`. What is left is stage 5.

The sixth wall of pictures, under *Explorations*: the panels Barks drew in some other shape than a
rectangle, one tile for each. It works as the others do (`docs/plans/silhouette-wall.md`), but for
what is below.

## What there is

Counted from the outlines in the panel-segments files, over the stories' body pages, 2027-01-02.
A panel is counted when it fills less than 98% of the box round it.

- **1,453 panels, on 588 pages of 188 stories.** 678 of them fill less than 90% of their box.
- **805 are from 1949 and 1950**, and 206 from 1957 and 1958. Barrier has the irregular shapes
  starting in 1949 and lasting a few years.
- *Vacation Time* has the most, 102, then *Letter to Santa* with 85 and *Big-Top Bedlam* with 77.
- **The round panels are mostly not among them.** Another 426 pages are labelled irregular in the
  panel tags while all their panels are stored as rectangles: some have a round panel, and some a
  borderless one. A search for blank corners found about 80 round ones there, counted by eye. In most of them a
  balloon, a hand or a foot is outside the circle.
- 25 of the 69 splashes on their wall are irregular, and 8 of the 236 silhouettes.

## Decided

- **Its name is *Irregular Panels*,** unless a better one comes up.
- **The tiles hang in ragged rows:** rows of one height, as on every wall, with the ground showing
  where a panel gave up a corner. Sliding the panels together was tried, and hardly differed.
- **The tiles are large:** `rows_across` is 3.0 for now. 4.0 was liked as well.
- **The ground is slate,** `#3c4a56`, and not the near-black of the other walls, into which a panel
  with black art at its edge melts.
- **A button in the bar fades the neighbors in.** Each gap then shows what is there on the page, dimmed
  toward the slate. No tile moves, and the focus stays where it is. The wall opens without them, and
  keeps the choice on coming back from a story, as it does its order.
- **The frame of the tile in focus follows the panel's shape.**
- **Beside the wall is the whole page, with the panel lit,** and not the panel alone: the shape makes
  sense only among its neighbors. On the one-page layout, where the page is small, the panel is
  beside it.
- **It opens by year,** and the other order is by kind. The kind is the shape:

  | Kind | What it is |
  | :-- | :-- |
  | Slanted | Four sides, one or more of them at a slant |
  | Zigzag | More than four sides, some at a slant |
  | Inset | A large panel with a smaller one set into a corner of it, whether the cut is square or slanted |
  | Stepped | Square corners, but more than four, and no panel set into it |
  | Round | A circle, or near it |

- **The panels are picked by hand.** One may be on another wall too.
- **Inset is the maintainer's kind,** from the trial. There are 70 in 51 stories, which had been split between Stepped
  and Zigzag. Without them, 24 of the Stepped ones fill less than 90% of their box. Stepped stays a kind.
- **A slight slant counts as irregular.** The shortlist still keeps to panels that fill less than 90% of their box, but
  for one that was starred.
- **The rocket bomb of *Donald Mines His Own Business* is on it, and is marked out:** page 9, panel 6
  (volume 5, page 046), sent in on 1947-01-28. The maintainer holds it to be the first truly irregular
  panel. There are round, stepped and slanted ones before it, from 1942 on, so what is said
  of it must be true beside those. Three things mark it out:
  - a line of its own among the words beside the wall: *The first panel to break right out of the grid*.
    Agreed, after all 83 irregular panels before it were looked at, and the 36 earlier pages labelled irregular that
    have no outline. Nearly all keep to their row. In three pairs two panels trade a corner across the line between
    two rows (*Frozen Gold* page 19, and *The Terror of the River!!* pages 11 and 21), but none drives a point
    down between the panels below;
  - a thin cream line round its tile, along its shape. Yellow is for the focus. Against
    the panel's own pale edge the line was lost. In the mock-up it stands a little way off, with slate between,
    and the panel is that much smaller in its place. In focus the line itself turns yellow;
  - the same words on the wall, in the lower right corner of its box, which the panel leaves empty. They are in
    cream, in 14-point italics (Open Sans, which the app has), on two lines that run along the panel's slanted edge,
    about 6 points from the line. While the neighbors are shown they are hidden, as the next panel is in that
    corner. Turned by the graphics card the letters were rough, so they are turned at four times their size.
- **Stepped has 15 panels at most,** the best of them. Inset has no limit: the maintainer picked 18.
- **A busy story keeps what was picked.** *Vacation Time* has 18, and the maintainer saw that it had the most.
- **Round panels are in, and their shapes are kept with the wall's own choices:** all 38, in
  `scripts/irregular_round_shapes.json`. 25 had no outline, and those of the other 13 have few points, so that
  their sides look flat. They were found from the paper round the circle, with the balloons, feet and words that
  reach outside it. In the shared panel segments each of 25 pages would need its tags moved, its comic built
  again and the wiki's index of pages made again, for a shape that only the wall uses.
- **Borderless panels wait:** they have no edge to cut along.

## How it is made

- `scripts/generate_irregular_tiles.py` makes the wall's file from `scripts/irregular_choices.txt`. A tile is the
  whole rectangle round the panel, 560 pixels tall, neighbors and all, and its shape is in the file's table. So
  the neighbors need no second picture.
- The app cuts the tile to its shape as it loads it (`src/barks-reader/src/barks_reader/core/wall_shapes.py`). A wall says
  that its tiles have shapes, and the button, the lit page and the frame come with that.

## Stages

1. **The trial,** marked by the maintainer: `docs/plans/irregular-panels-trial.md`.
2. **The shortlist** from the 678 and the round ones, marked the same way, and the picks:
   `docs/plans/irregular-panels-entries.md`.
3. **The outlines** the picks need. Done.
4. **The wall:** its file and the script that makes it, the slate ground, the frame, the page beside
   it and the button, with their tests. Done.
5. **Finish:** the how-to and its pages, GUI tests, the nightly check, the release note, and the copies
   and the next data pack.

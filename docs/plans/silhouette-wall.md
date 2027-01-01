# Plan: the wall of silhouettes

> Status: **built, 2027-01-01.** 236 panels of 126 stories are on it. The wall's file and the new
> how-to pages go out in the next data pack; with an older one the tree has no row for the wall.

The fifth wall of pictures, last under *Explorations*: the panels Barks drew in silhouette, one tile
for each. It works as the others do, and choosing a tile opens its story at that page.

## Decided

- **Its name is *Silhouettes*.** On the same day *On the Wall* became *Splashes*, so that each wall
  is named for what is on it. The splashes' file in Reader Files is still `On the Wall.zip`, as
  nobody sees its name.
- **The panels were chosen by hand**, from the panel tags: of the 2,886 looked at, 407 went to the
  maintainer with some ticked, and 236 came back (`docs/plans/silhouette-wall-entries.md`).
- **Each has a kind**, which a trial of 60 settled (`docs/plans/silhouette-wall-trial.md`):

  | Kind | What it is | Panels |
  | :-- | :-- | --: |
  | Classic | The silhouette is the point of the picture: the highest grade | 152 |
  | Light and dark | Black shapes are set against what is lit or coloured | 48 |
  | Far off | Small figures in the distance | 19 |
  | Scenery | Ships, skylines and trees, with nobody the picture is about | 17 |

  *Far off* and *Scenery* are few, but are two kinds and not one. A fifth, *Background*, is a
  silhouette behind a picture of something else: none is on the wall.
- **A tile is the whole panel.** Cropped, a silhouette loses the light it is set against.
- **The tiles are about four across a page**: `rows_across` is 5.6, which makes some 19 screens of
  them. It was the smallest of five sizes in a mock-up.
- **It opens by year**, and the button in the bar puts the tiles by kind, the classics first.
- **What is said of a tile** is its story, its kind, its page and the year. Two are one-pagers,
  which have no page to say and open as themselves.

## Where things are

The picks are `scripts/silhouette_choices.txt`, and `scripts/generate_silhouette_tiles.py` makes the
wall's file from them (`docs/commands.md`). The app reads it with `core/silhouette_wall.py`.

The kind of every silhouette there is, on the wall or not, is in the panel tags beside the
restored pages, which say of each kind whether the maintainer or Claude gave it.

A page whose panels are found again may number them anew, and a tile would then open another panel
than its picture. So where each panel is on its page is one of the wall's sources in
`scripts/generated-files.json`, and the nightly check says when one has moved.

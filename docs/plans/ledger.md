# Plan: the Ledger

<!-- cspell:ignore centrifugilillion fantasticatillion triplicatillion multipludillion -->
<!-- cspell:ignore quadruplicatillion centrifugalillion umptillion fabulatillion umtuplatillion -->
<!-- cspell:ignore quadruplatillion quintuplatillion multiplujillion obsquatumatillion -->
<!-- cspell:ignore uncountabijillion skydillion impossibitrillion amplifatillion umptuplatillion -->

> Status: **built 2026-12-24; proposed the day before.** The new how-to pages go out in the
> next data pack.
>
> - [x] Stage 1, the entries (`4e8392b8`)
> - [x] Stage 2, the table and its checks (`cf448927`)
> - [x] Stage 3, the chapters (`ca18febc`)
> - [x] Stage 4, a screen that opens and closes (`274609e7`)
> - [x] Stage 5, the rows, and opening a story (`46abb354`)
> - [x] Stage 6, the two-page spread (`2c77bc7a`)
> - [x] Stage 7, finish

A screen of the money in Barks's stories: what Scrooge says he is worth, what he pays, what
a hamburger costs in Duckburg, each in the words of the balloon, with the sum in today's
dollars where that means something. Choosing a row opens the story at its page.

It is the backlog's *The ledger* (`docs/BACKLOG.md`, "Fan features"), with two changes that
came from looking at the data: a chosen few hundred sums in place of every one, and no chart
of a growing fortune, because it does not grow.

## Decided (2026-12-23)

- **Curated, not complete.** The good sums, picked by hand.
- **A screen of its own**, as the Atlas is, and not a page of Statistics.

Everything else below is proposed. The questions still open are at the end.

## What the data says

From the search index on 2026-12-23: 77,547 bubbles under 503 titles. The counts are from a
rough pattern and are for sizing only.

- 1,338 bubbles in 252 titles match a sum of money. 166 of those only name a coin ("a dime").
  About 1,150 name dollars or cents. Scrooge and Donald say 334 each, and 167 are signs.
- The pattern misses "two-bits", bare bids ("A hundred?") and "those 500 millions", and it
  cannot tell a price from a bribe or a figure of speech. So it can find candidates and cannot
  choose entries.
- Every bubble has its story, page, panel, speaker and type of lettering. The speaker is the
  vision pass's call, and wants checking for any entry that is kept.

### The fortune

The years are when each story was submitted; the pages are the story's own.

| Year | Story | Page | What is stated |
|---|---|---|---|
| 1949 | Letter to Santa | 6 | eleven octillion dollars |
| 1951 | Only a Poor Old Man | 1 | umpteen-centrifugilillion dollars (the narrator) |
| 1951 | Only a Poor Old Man | 16 | umpteen-fantasticatillion dollars |
| 1951 | The Big Bin on Killmotor Hill | 6 | five hundred triplicatillion multipludillion quadruplicatillion centrifugalillion dollars and sixteen cents |
| 1952 | Some Heir Over the Rainbow | 5 | nine fantasticatillion, four billion-jillion, centrifugalillion dollars, and sixteen cents |
| 1954 | The Lemming with the Locket | 1 | "my remaining 250 umptillion fabulatillion dollars" |
| 1954 | The Mysterious Stone Ray | 1 | five billion quadruplatillion umtuplatillion multuplatillion fantasticatillion centrifugalillion dollars and sixteen cents |
| 1955 | Land Beneath the Ground! | 1 | five billion quintuplatillion umptuplatillion multuplatillion impossibidillion fantasticatrillion dollars |
| 1956 | The Second-Richest Duck | 4 | one multiplujillion, nine obsquatumatillion, six hundred and twenty-three dollars and sixty-two cents |
| 1958 | The Paul Bunyan Machine | 4 | ten umptillion, uncountabijillion dollars |
| 1961 | Gift Lion | 1 | twelve skydillion impossibitrillion dollars |
| 1962 | Tricky Experiment | 8 | "my quadrillion amplifatillion dollars" |

- **It cannot be charted.** The figures have no order, so the height of every bar would be ours
  and not Barks's.
- **The pile never changes.** It is "three cubic acres" from *A Financial Fable* (1950) to *The
  Second-Richest Duck* (1956), in thirteen stories. After that the index has no more of it.
- **The sixteen cents stay**, in three of the statements above. They are also on the end of the
  $788,423,000,017.16 that Donald owes in *Billions to Sneeze At* (1950, page 10), having
  loaned out the money in the barn and collected none of it. That is the nearest thing to a
  fortune in real numbers that today's dollars could be put to.
- **It is written out once**, by Donald in *The Menehune Mystery* (1953, page 3): a dollar sign, a
  5, 77 noughts by the index's count, and sixteen cents. The noughts want counting on the page.

### The wage

**Thirty cents an hour** is the pay in at least eight stories, from *Only a Poor Old Man*
(1951) to *The Twenty-four Carat Moon* (1958). In today's money that is $3.83 falling to
$3.45: he gave them a pay cut every year. This is the best thing the today's-dollars idea
turned up, and no single row shows it, so a chapter needs a line of its own to say it.

## How it works for the reader

The Ledger is in chapters, and a chapter is a list of rows in the order of the years.

| Chapter | What is in it |
|---|---|
| Scrooge's Fortune | the table above, and the three cubic acres |
| Wages | what a duck is paid, by the hour, the day or the job |
| Prices | what things cost: hamburgers, newspapers, a ticket to the South Seas |
| Rewards and Prizes | what is offered, and sometimes paid |
| Debts, Fines and Bills | what is owed |
| Big Deals | the millions and billions: bids, sales, treasures |
| Small Economies | Scrooge saving a nickel: half a cup of coffee, a newspaper from the park |

Each chapter opens with a sentence or two: the pay cut, the pile that stays the same.

**A row** has the quote, as lettered and cut to the part with the sum; who says it; the
story and its year; and the sum then and now, "7¢ → 85¢". The fortune's rows have no "now".

**The six keys**, by the Atlas's rules:

| Where | Arrows | Return | Escape |
|---|---|---|---|
| The chapters | Up and Down between them; the rows shown follow the focus | go into the chapter's rows | to the bar's Close button |
| A chapter's rows | Up and Down through the rows | open the story, with the row's page offered | back to the chapters |

A tap does what the keys do on what it lands on, and the bar has a Back button for a reader
with no Escape key. Opening a story closes the Ledger and selects the story in the tree. Go
Back reopens the Ledger at the same row.

On a single page the chapters are above and the rows below. On the two-page spread the
chapters have the left page and the rows the right.
The chapters leave most of their page empty, so a dimmed picture is behind both pages, as
behind the atlas: from one of the chapter's stories, or from the story of the sum in focus.
Behind the sums a veil lets only a little of it through.

## Today's dollars

`get_adjusted_usd` in `comic_utils.cpi_calculator` does the sum, from the year the story was
submitted, as By the Numbers does. It is worked out as the row is drawn and never stored, so
the figures move with the price table.

A row is converted only where that is honest. Each entry says which it is:

- **Convert:** a sum in dollars, spoken in the story's own present.
- **Not converted, the past:** a flashback or an old debt. The price table starts in 1913, so
  the Klondike is out of its reach in any case.
- **Not converted, a share:** ten cents of each dollar collected is the same share in any
  year.
- **Not converted, not dollars:** rupees, pesos, bottle caps.
- **Not converted, not a number:** the fortune.

Large sums are rounded: "$12.4 million", not "$12,392,986".

## How it is built

Logic free of Kivy in `barks_reader.core` and a thin screen in `barks_reader.ui`, as the Atlas
is.

**The table** (new, `barks_ledger.py` in `barks_fantagraphics`, beside the other hand-kept
tables). One entry a row: the title, the page in the story, the speaker, the quote, the
chapter, a short name for the thing ("a newspaper"), the amount, what it is per ("an hour"),
and the kind of conversion. A one-pager has no page to open at, since the index numbers its
bubbles by the issue or the volume.

*A trap in the name:* the code and By the Numbers already say "the payment ledger" for
`BARKS_PAYMENTS`, the money Barks was paid. Leave that wording alone, and never write plain
"ledger" for it in new code.

**The check that the table is true.** The nightly validator
(`scripts/validate-barks-reader-files.py`) already reads every bubble of the index. It gains a
check that each entry's quote is said on that page of that story, by that speaker. An OCR
correction that changes a quote then shows up overnight. The comparison ignores line breaks,
soft hyphens and emphasis, and a quote may be a part of its bubble. It goes by the words, not by the
index's group ids, which change when a page is grouped again.

A one-pager's bubbles are looked up by its volume and page, since the index has most of them under
the story they are printed with. Until 2026-12-29 they passed as that story's, and 14 rows gave a
story's title to a one-pager's quote. Such a row is now an error that names the one-pager.

**The chapters** (new, `core/ledger.py`): the rows in order, the sums then and now as text,
and the chapter's opening lines. Where the focus is, and where it returns to, is a second small
module.

**The screen** (new; since 2026-12-29 every quote book's, `ui/quote_book_screen.py` and its `.kv`,
with the Ledger's own rows in `ui/ledger_rows.py`), modelled on `ui/atlas_screen.py`.
Rows are built as `ui/atlas_place_panel.py` builds its story rows, but two lines tall or more,
since a quote wraps.

**Opening a story** is `MainScreen.goto_title_with_pages`, the Atlas's own: the page offered.
It also gives the volume notice for a story in no volume; none of the table's stories is one.

**Navigation**, by the Atlas's recipe: a destination, its view state and reopen kind, a node
in the tree, the press action, the screen switch, and the screen built in
`ui/barks_reader_app.py`.

**Log lines** in `core/log_markers.py`: opened and closed, a chapter shown with its count of
rows, into and out of the rows, a story opening, and back where it was left.

## Stages

Each stage is its own change, green on its own.

1. **The entries.** *Done 2026-12-23: 317 of 410 kept, in seven chapters.* A review file, `docs/plans/ledger-entries.md`, as the place tags had:
   some 400 candidates picked from the 1,150, by chapter, with the quote, story, page and
   proposed sum, and a column to mark. The finder is a throwaway and is deleted. *Needs the
   maintainer:* the choice of entries is the whole character of this screen. Aim for 150 to
   300 kept.
2. **The table and its checks.** *Done 2026-12-23: every quote is said where the table says, in
   the index as shipped.* The marked rows become `barks_ledger.py`, with a dry-run diff
   first; unit tests of its shape; the validator's check, run once on the real index.
3. **The chapters.** *Done 2026-12-24.*
   `core/ledger.py`: rows, order, sums, opening lines; tests. The sum then and the sum now are
   two texts, since the app's font has no arrow to put between them.
4. **A screen that opens and closes.** *Done 2026-12-24.* The navigation, an
   empty page reached from the tree, its log lines, a GUI test that closes it both ways.
5. **The rows, and opening a story.** *Done 2026-12-24.* Chapters, rows, focus, taps, Go Back
   to the same row. The maintainer chose a balloon for the quote, the color of old newsprint,
   over italics or plain text, and left Left and Right doing nothing for now.
6. **The two-page spread.** *Done 2026-12-24.* The chapters on the left page and the sums on
   the right. The maintainer asked for the picture behind both, and chose how much of it
   comes through behind the sums.
7. **Finish.** *Done 2026-12-24.* GUI tests with their timing budgets and the spread matrix
   (`scripts/run_gui_matrix.sh`); `docs/how-to-use.md` with its generated pages, which then go
   in the next data pack; `docs/code-walkthrough.md`; the README; the backlog item ticked.

Stage 1 decides whether the rest is worth building. If the marked list does not read well as a
plain file, the screen will not save it.

## Left for later

- **The panel beside the quote.** On the two-page spread a story picture is behind the pages.
- **The read mark** on each row, as the Atlas's rows have.
- **A joke chart of the fortune:** a flat line at three cubic acres.
- **Left and Right to jump** ten rows of a long chapter: the prices are 107.
- **Sorting a chapter by size**, dearest first, as well as by year.

## Open questions

1. **Where in the tree?** Settled 2026-12-24: *The Stories*, after the Atlas, as another way
   into the stories.
2. **The name.** Settled 2026-12-24: readers see *Dollars and Cents*. *The Ledger* said nothing
   of money and could be taken for what Barks was paid. The code and this plan keep "ledger".
3. **The chapters.** Settled by stage 1: the seven stand. The thinnest, *Rewards and Prizes*,
   kept 22 of its 24 rows.

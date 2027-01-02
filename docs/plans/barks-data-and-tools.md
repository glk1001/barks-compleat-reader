# Plan: the Barks data export, and fewer tools

<!-- cspell:ignore cbarks Datasette -->

> Status: **under way, 2027-01-01**. The export is whole, `barks-speech`, `barks` and the
> status report are built, and the speech track has begun. The maintainer's answers so far are
> under *Decided*, and what is still open is at the end, under *To decide*.
>
> - [x] Stage 1, clean-up (2026-12-31)
> - [x] Stage 2, the export: the core tables, and extra info moved to a text file (2026-12-31)
> - [x] Stage 3, the export: speech and panels, and the speech tools (2026-12-31)
> - [x] Stage 4, `barks`, the lookup command (2027-01-01)
> - [x] Stage 5, `barks-status`, one status report (2027-01-01)
> - [ ] Stage 6, the Workbench
> - [ ] Stage 7, a public release of the data
>
> The speech has its own track, which waits for none of these:
>
> - [x] Speech 1, a review of the audits (2026-12-30; most of what it found is fixed)
> - [x] Speech 2, the grid of checks and volumes (2026-12-30; a list of what is accepted is to come)
> - [ ] Speech 3, each volume to *finished*

The three repos hold some 200 scripts and commands, many of them a different way of asking the
same data a question. The data itself is in Python modules, ini files, a CSV and hundreds of
thousands of JSON files. This plan puts the data in one file first, then builds a few tools on it.

## Decided (2026-12-30)

- **The data is for researchers and developers.** The first to gain is the maintainer: the tools
  must help to finish the project, not only to publish it.
- **Speakers, balloon types and counts for each panel can be released.** The aim is to release the
  speech itself in the end, once there is advice on it.
- **The new tools must help manage the speech**, not only read it.
- **A payment of zero is a thing to look into**: not reached yet, or really nothing.
- **Settled facts stay in Python.** Barks's work is done and known, so that data only had to be got
  right once. What is still being written, extra info above all, is another matter.
- **The audits get a code review**, before what they say decides that a volume is finished.
- **Some of the tags came from INDUCKS**, so it needs credit, and its terms need reading.

## What there is

Counted on 2026-12-30 by importing the modules, unless it says otherwise.

| Data | Where | Records |
|---|---|---|
| Titles | `barks_titles.py`, `comic_book_info.py` | 954, of which 161 one-pagers and 264 covers |
| Bibliography | `barks_bibliography.py` | 994 entries in 514 issues |
| Payments | `barks_payments.py` | 947 rows, 666 of them with an amount |
| Volumes and colorists | `fanta_series_data.py`, `fanta_comics_info.py` | 813 titles in 31 volumes |
| Tags | `barks_tags_enums.py`, `barks_tags_data.py` | 587 tags, 1,701 title and tag pairs |
| Places | `barks_tags_data.py` | 80 positions, 89 parents |
| Quotes | `barks_quotes.py` | 984 in 11 chapters |
| Ledger | `barks_ledger.py` | 317 sums in 7 chapters |
| Extra info | `barks_extra_info.py` | 101 notes |
| Censorship fixes | `censorship-fixes.csv` | 274 |
| Page layouts | `data/story-titles/*.ini` | about 470 files |
| Panel boxes | `Fantagraphics-restored-panel-segments` | 5,845 JSON files, one a page |
| Panel tags | `Fantagraphics-restored-panel-tags` | 5,707 JSON files, one a page |
| Speech and speakers | `Fantagraphics-restored-ocr/Prelim` | 77,567 speech groups on 5,714 pages |

The last three are under `~/Books/Carl Barks`. The speech is a git repo of its own, and private.
Its live files are the `easyocr` ones, which the search index is built from (`INDEX_ENGINE` in
barks-ocr); `Prelim-wt` and the two lanes beside it are old worktrees. Every group has a reviewed
speaker, 46 of them "unknown". 81 are marked as having wrong text, and 749 have no mark.

The nearest thing to an export today is barks-wiki's `generate_tables.py`, which imports the
modules and writes Markdown tables. It shows that importing them works, and it already takes a
position on rights: Barrier's facts go in, and his descriptions and notes stay out.

## Proposed

- **The export is generated**, never edited, and is not in git. The Reader does not read it: this
  is not a move to a database.
- **The data stays in Python, but for extra info**, which moves to a text file (below).
- **SQLite first, then JSON and CSV made from it.** SQLite can be browsed at once in Datasette, so
  there is a GUI for the data before one is written.
- **The code goes in `barks-fantagraphics`**, which both sibling repos already use. It must not
  import `barks_reader` or Kivy; import-linter holds it to that.
- **Every table says where it came from and whether it may be released**, in a `sources` table.
  The export makes a private file with everything, and a public one with only what is cleared.
- **An unknown is empty**, not a marker value. 281 payments are recorded as less than zero, which
  means unknown (263 are covers), and would spoil any sum.

### What happens to the data in Python

What decides it is whether the data is settled. The commits are those since 2026-07-20.

| Kind | Modules | What the history says | What happens |
|---|---|---|---|
| Settled facts | titles, issues, covers, bibliography, payments, volumes | None or one each in December | Stay |
| Being curated | tags, places, quotes, ledger | Tags had 26 in December | Stay, and look again once they settle |
| Being written | `barks_extra_info.py` | 78, of which 66 in November | Moves |

- **Settled facts stay** because a move would risk them and gain nothing: the export is how anyone
  else reads them. The names among them (`Titles`, `Tags`, `Issues`) would stay in any case. The
  Reader's own code names 136 titles and 223 tags, and the type checkers catch a misspelt one.
- **Payments are put right where they are.** Done on 2026-12-31: of the 106 zeros, the saved
  cbarks.dk pages had an amount for 100, all one-pagers. The other six are unknown, not nothing, so
  they are -1.0 like the covers, and a test keeps zeros out. With 12 more that had -1.0 before,
  18 stories and one-pagers have no known payment.
- **Extra info has moved to one text file** (`src/barks-fantagraphics/data/extra-info.md`), a
  heading for each story and its note below. It is prose, and in Python it was cut into quoted
  strings, with the quotation marks escaped and dropped sentences left as comments. The module
  keeps `BARKS_EXTRA_INFO` and loads the file, so nothing that imports it changes. A heading that
  is not a title is an error that names the line.

### The keys

- **A title's key is its plain canonical title**, as `.claude/skills/wiki-title-convention/SKILL.md`
  has it. All 954 are different. `Titles` is an `IntEnum` in chronological order, so its numbers
  move when a title is added: they must not get out.
- **A page has three numbers**, and the export carries all three by name: the scan's image number,
  the page printed in the book (`printed_pages.py`), and the page of the story.
- **A panel is a page and its number on the page.** A speech group is a panel and its order. The
  group ids in the OCR files change when groups are renumbered, so they are not keys either.

### The tables

| Table | One row for each | Stage |
|---|---|---|
| `titles` | title: kind, issue, published and submitted dates | 2 |
| `issues` | comic book issue | 2 |
| `covers` | cover, with the story it illustrates | 2 |
| `bibliography` | Barrier entry, with its title or why it has none | 2 |
| `payments` | title: pages, date accepted, amount, and its state: paid, nothing, unknown or to check | 2 |
| `volumes`, `volume_titles` | Fantagraphics volume, and title in it, with its colorist | 2 |
| `tags`, `title_tags`, `page_tags` | tag, and where it is used | 2 |
| `places` | place tag: its position, parent and caption | 2 |
| `quotes`, `quote_balloons` | quotation, and balloon in it | 2 |
| `ledger` | sum of money | 2 |
| `extra_info` | note | 2 |
| `censorship_fixes` | fix | 2 |
| `sources` | table: its source, its rights, whether it may be released | 2 |
| `pages` | page: its three numbers and its type | 3 |
| `panels` | panel: its box | 3 |
| `panel_tags` | thing a panel was looked at for: yes or no, and whether a person or a model said so | 3 |
| `panel_scores` | thing a model scored a panel for: the score, and which model | 3 |
| `speech` | speech group: text, type, speaker, how sure and by what, and whether reviewed | 3 |

Panel boxes are pixels on one set of scans, so the export gives them **as fractions of the page**
as well. Someone with another copy of the book can then use them, as far as its margins agree.

### Managing the speech

The first reading is done. What is left is audits, then fixes, round and round until the text is
what the art has. Querying and analysis is the other side, and grows as the text settles. The JSON
in the prelim repo stays the source, with its history and its pre-commit checks.

**What a pass means now.** `volume_audit.py` has 25 checks: 8 that fail a volume and 17 that only
warn. The eight say that a volume is *complete* and agrees with itself: every page read, no
correction outstanding, every speaker reviewed, no lettering missed. None says that the words are
right. Volumes 4, 8 and 29 all pass today, and volume 4 does so with 83 warnings. Reading volumes
28 to 31 against the art on 2026-12-29 found 17 wrong wordings, and reading order and speakers too.

**When a volume is finished.** Agreed 2026-12-30, all three (the italics added 2026-12-31):

1. **Nothing fails.**
2. **No warning is left unanswered.** Each is fixed or accepted, and an accepted one stays accepted
   until that text changes. So the count for a finished volume is zero, and a new one stands out.
3. **Every balloon has been read against the art** since its text last changed, for its words,
   bold, italics, order and speaker. No program can stand in for this: a misread that makes a real
   word looks right to all of them.

**Speech 1, the review of the audits.** `volume_audit.py`, `ocr_check.py`, `bold_check.py`,
`audit_missed_text.py`, `audit_groups.py`, `audit_drift.py`, `bubble_trails.py`,
`caption_sweep.py`, `cap_mismatch.py`, `end_logo_check.py`, `title_census.py`,
`vision_corrections.py`, `speaker_census.py`, `check_prelim_staged.py` and `closeout.sh`, with what
they import. Only `ocr_check` and `bubble_trails` are named by any test. For each:

- Does it do what its description says, and what can it not see?
- **Can it pass by looking at nothing?** A wrong file name or an old folder gives no findings, and
  that reads as clean. Every audit should say how many pages and groups it looked at, and fail at
  none.
- Is it still true with one OCR engine? Some descriptions still speak of two.
- Does it overlap another, and should what it finds fail a volume, not warn?
- **Does it catch real mistakes?** The git history holds thousands of corrections. Put a few
  hundred of the old mistakes back in a scratch copy (`BARKS_OCR_PRELIM_DIR`), run the audits, and
  count which kinds they find. It is mutation testing, for the audits.

It ends with tests for each audit kept, a list of the kinds of mistake that none of them catches,
and the audits that can go.

**What the review found (2026-12-30)**, as it was before anything was changed. For the last question, 989
old mistakes that had got past a speaker review were put back in a scratch copy, one a page at
most, and `volume_audit` was run over all 31 volumes with and without them.

| Kind of mistake | Put back | Fails the volume | Warns | Not noticed |
|---|---|---|---|---|
| Groups out of order | 100 | 100 | 0 | 0 |
| Wrong panel number | 100 | 93 | 7 | 0 |
| Punctuation | 150 | 0 | 115 | 35 |
| Speaker | 150 | 0 | 107 | 43 |
| Group missing | 125 | 67 | 8 | 50 |
| Wording | 64 | 13 | 9 | 42 |
| Balloon type | 150 | 5 | 21 | 124 |
| Bold | 150 | 0 | 0 | 150 |

Some rows flatter the audits, since many of these mistakes were found by an audit or a sweep in
the first place. 104 of the speakers caught are only a name written the wrong way, so of 46 that
were the wrong speaker it noticed 3. Of the 50 missing groups not noticed, 31 are a balloon that
had been split in two, with none of its words lost.

1. **`volume_audit` can pass by looking at nothing.** On an empty folder it says PASS. It does not
   say how many pages each check read, and its exit status is 0 even for a FAIL.
2. **The missed-text check passes over pages without a word.** It skips 56 pages of Sheriff of
   Bullet Valley, Plenty of Pets, Billions to Sneeze At and Roscoe the Robot because their captures
   do not name the model that made them, though 47 of them do list the lettering. Let in, they give
   10 findings, such as the REWARD posters on 6/145 and 6/146. The Victory Garden, 10 pages, has no
   captures. Another 781 captures have no list of lettering at all, which looks the same as a page
   with none; on 113 of those pages there are signs or sounds among the groups.
3. **Wrong words are mostly not noticed**, and the two spelling checks, `near typo` and `split
   word`, caught none of the 64. They leave out signs, titles and sound effects: 10,362 groups.
4. **A volume passes without its bold or its balloon types being checked.** `bold_check` and
   `bubble_trails` do that well, but they are apart from the audit, and the only record of a run is
   in commit messages and a session's notes. By those, bold is done for volumes 1 to 11 and 21 to
   31.
   They found 146 of 148 and 109 of 110, nearly all of which they had found the first time, so how
   much they miss is not known.
5. **"Mark OK" outlives the text.** It is a name on the group, so if the words change afterwards
   the new ones are passed as well.
6. **All 31 volumes pass today with 1,300 warnings between them**: 435 near typos, 404 end logos,
   213 speakers who name themselves, 134 speakers' names to rewrite, and 114 others. `end logo`
   cannot be marked OK at all, so its count can never come down to nothing.
7. **`audit_groups --fail-on-findings` fails when there are no findings**, if any speaker in the
   story is an `other:`. It tests the list of all of them, not of the ones that clash.
8. **`title_census` would miss 26 titles** if they dropped out: its list is from 2026-09-02.
9. **Some text is out of date.** `speaker_census` says that both engines are counted, and
   `audit_groups` that a repeated note was compared, which it does not do.

**What has been done about it (2026-12-30, all in barks-ocr).**

| Finding | Now |
|---|---|
| 1, 7, 8 | Fixed |
| 2 | Fixed. The ten findings are dealt with. 791 pages still cannot be judged, and the audit says which |
| 3 | Partly. The raw OCR check is in, and lists 40 pages. The brief for the text-only read is a file, `docs/script-read-brief.md`. Wrong words still need a reader |
| 4 | The grid records which volumes have had each check |
| 5 | Fixed. "Mark OK" remembers what it was given for, and lapses when that changes. The 3,358 older marks have nothing recorded and hold as before, until it is filled in |
| 6 | 936 warnings now. `end logo` is down to none: the last panels of the 401 stories without the logo were looked at, and no group is missing |
| 9 | `audit_groups` is put right, `speaker_census` is not |

The test with old mistakes is a script now, `audit_mutation_test.py`. Run again with the new
checks, it took out 79 groups, and 25 of them were not noticed.

**A page capture is not proof that something is absent.** A pass that misses a piece of lettering
leaves it out of the capture as well, so only the art can say.

**Not covered.** `caption_sweep` needs the working files of a vision pass and was only read, as
were `cap_mismatch`, `audit_drift` and `closeout.sh`. About half of `ocr_check.py` was read.

**The order they were to be fixed in.** First 1, 7, 8 and 9, which are small, with tests. Then 2: let
the skipped captures in, have the check say which pages it could not judge, and add the raw OCR
check below. Then 5 and 6, which the grid needs. Then 4, as columns of the grid. For 3, and for who
is speaking, it takes a reader: the text-only read finds some, and the reading against the art is
for the rest. The test above is worth keeping as a script, to run again when an audit changes.

**What earlier sessions had tried (looked up 2026-12-30).** The barks-ocr sessions wrote checks of
their own. Most were run once and deleted, and only their lists are left, in `~/barks-vision/audit`.

- **The text-only read** is the best of them: a reader with no pictures goes through each story as a
  script. All 31 volumes have had one. Of 798 flags in the lists for volumes 1 to 25, 458 of the
  groups have changed since. What to flag, and what not to, was improved from volume to volume, but
  that brief is only in the session logs. It should be a file in barks-ocr.
- **Raw OCR text in no group's box.** It does not depend on the captures. Of 135 once-missing groups
  with four letters or more, the raw OCR had seen 74. Today it lists 107 pages, 68 of them in
  volumes 1 to 3, and hardly any of the December list was changed. Worth adding to the audit.
- **Two speaker checks not worth bringing back**: a speaker the page capture does not list, and a
  form of address the speaker would not use. Of 331 old changes from one speaker to another they
  would have caught 2, though many of the 331 may be a change of name only.
- **Lists with no sign of having been worked**: 28 lines by a main character who has only one or two
  in a long story, and 74 suspected slips by the colorist. Group numbers have moved since.
- **A blind second read** of 15 random pages of volume 27, 211 groups: no wrong speaker, one wrong
  type, one car plate with no group. The reader was the same model with the same rules, so it can
  repeat the first one's mistakes, and did so twice.

**Speech 2, the grid.** A row for each volume and a column for each check: clean, open, never run,
or out of date because the text has changed since. A new rule then shows at once which volumes it
has not reached. The quick checks are run again each time and need no record. The slow ones are
recorded: the text-only read, the bold, the balloon types and the reading against the art. What is
accepted is in several places now (`printed-slips.txt`,
`rare-word-allow.txt`, `missed-text-ignore.txt`, and marks on the groups), and one command should
list it all.

It is `speech_grid.py` in barks-ocr, and takes half a minute for all 31 volumes. A reading is
recorded in `speech-reads.txt` by the commit of the speech repo that it left behind, not by a
fingerprint of each page. Git has the page as it was then, so a reading is due again only when what
it looked at has changed. The first grid, 2026-12-30:

- Nothing fails, and 936 warnings are open: 435 near typos, 213 speakers who name themselves, 134
  names to rewrite, 69 odd characters, 42 of layout, 40 of raw text and 3 others.
- The text-only read is due again on 72 pages of 21 volumes, the balloon types on 10 pages, and the
  bold on 3, besides volumes 14 to 20, which it had not reached.
- **No volume has been read against the art** in the full sense agreed above. The vision pass is
  not counted: it did not compare the bold, and thousands of groups have changed since.

One command to list all that has been accepted is still to be written.

*2026-12-31.* 443 warnings are open. The near typos are answered: all 435 were compared with the
art, one was a misread, and the rest are accepted each in its one place (`near-typos-ok.txt`). The
bold is up to date in all 31 volumes, and the text-only read in all but 18 pages of two, where
speakers have changed since. The Harpies of *The Golden Fleecing* are a troop now, like the Beagle
Boys, which with the Bey of El Dagga took the names to rewrite from 134 to 76. All 76 were looked
at and are right as they are.

*2027-01-01.* 236 warnings are open: 76 of hidden cast, 69 odd characters, 42 of layout, 40 of raw
text, 6 speakers who name themselves and 3 others. The other 206 who name themselves were checked by
the maintainer and are marked OK. The six are nephews whose caps are the wrong color in the art, and
wait for the maintainer's list of those. The text-only read is due again on 19 pages (17 in volume
14, and one each in 9 and 23), where only speakers have changed, and the balloon types on 14 pages
of 12 volumes.

*Later on 2027-01-01.* **Volumes 17, 21 and 22 are finished**, the first three. Each was read blind
against the art with `art_read.py` in barks-ocr, compared with what is stored, and changed only as the
maintainer ticked. Volumes 21 and 22 needed 57 changes in 4,724 balloons and signs. The other 28
volumes are still to be read against the art.

*2027-01-02.* **Volumes 1 and 2 are finished too**, which makes five of the 31. They needed 132
changes in 4,487 balloons and signs, 50 of them boxes that held two or three boys' balloons and now
hold one each. As a further step, 205 balloons stored as the nephews' have a name, worked out from
the order of the caps where the tails run in that order. Where no color shows on the caps, they stay
the nephews'. The other 26 volumes are still to be read.

**Italics are settled (2026-12-31).** `[i]` marks a different typeface only, never the forward lean
of the standard capitals. 349 groups in 18 volumes lost it. What is left is the joined script of
Daisy's Diary and the like, 78 groups in volume 23 and 125 in volume 27. No audit looks at them, so a
new slip shows only in the reading against the art.

**Speech 3, the volumes**, brought to *finished* one at a time.

**A sample, to test the audits.** Not agreed, and still to discuss. It would not set a number of
mistakes to put up with. The blind read above was a first try at one. Take some balloons at random
from finished volumes and compare them with the art. Every mistake found is fixed, and asks which
audit should have caught it. If none could, that is the next audit to write. If the sample
finds nothing, *finished* means what it says.

**Querying and analysis** is `barks-speech` in barks-ocr, on the `speech` table of the export. The
table is a copy to search, made again in one command. Results that look odd are often mistakes, so
any search can write a queue for `kivy_editor`.

| Command | Takes the place of |
|---|---|
| `barks-speech find`, by words, speaker, type, title or year | `whoosh_find`, `speaker_queue` |
| `barks-speech stats` | `speaker_census`, `vision_status` |
| `barks-speech replace`, a dry run unless told | `string_replacer` |
| `barks-speech script` | `speech_script` |

It was built on 2026-12-31, and each part compared with the older tool over all 31 volumes:

- `find` has every balloon the old queue of `other:` speakers had, and 63 more, on one-pagers that
  `speaker_queue` never looks at.
- `stats` has the counts of `speaker_census`. Its checks of the names (spellings, near duplicates,
  names in no cast) are not in it: they are for `barks-speech check`. Nor is the list of unread
  titles of `vision_status`, as all are read.
- `replace` makes the same changes, and names those it leaves because the words run over a line
  break, which `string_replacer` passes over without a word. It does not do that tool's other job,
  of giving a panel to a group that has none.
- `script` gives the same script for 420 of 467 stories. In the other 47 the old one has pages of
  the one-pagers beside them. The 147 one-pagers have scripts too.

It keeps a table of its own in `~/.cache/barks-ocr`, made again when a prelim file has changed (5
seconds; a search is 1), so there is no export to run first.

The maintainer said on 2027-01-01 that the older commands could go. The word search, the speaker
queue, the replacer and the script are deleted, and what used them uses `barks-speech`.
`speaker_census` and `vision_status` stay, for the checks above that `barks-speech` does not have.

A `barks-speech check` waits for the review to say which audits it should run. Once every volume is
finished, the version of the speech is tagged, so that an analysis can say which one it used.

## What may be released

**Some of what is marked private below is public already**, since this repo is: the 984 quotations
of `barks_quotes.py`, the Ledger's, and about 218,000 characters of Barrier's descriptions and
notes in `barks_bibliography.py`. Whether that is right is a question for now, not for stage 7.
Taking a file out leaves it in the git history.

A first sort, to be argued with. It is not legal advice, and the last two rows need some.
`NOTICE` now leaves "story text, and story data" out of the open license altogether, so even the
first row needs a decision and a license of its own.

| Group | Tables | Proposed |
|---|---|---|
| Our own work | `tags`, `places`, `panels`, `panel_tags`, `censorship_fixes`, the speakers and types in `speech` | Release |
| Facts from others' research | `titles`, `issues`, `covers`, `payments`, `volumes`, the facts of `bibliography` | Release with credit, once each source is checked |
| Others' prose | descriptions and notes in `bibliography`, quotations in `extra_info` | Keep private |
| Barks's words | the text in `speech`, `quotes`, `ledger` | Not yet: release once there is advice |

The export is stricter, until someone decides otherwise. It keeps private as well:

- `payments`, until the owner of cbarks.dk has been asked;
- `title_tags`, `page_tags` and the printed page in `pages`, until the terms of INDUCKS have been
  read;
- `panel_scores`, until the terms of the model that gave them, TypeSafe's Jev, have been read;
- the descriptions of the covers, which are Barrier's sentences, and his headings;
- the words in `censorship_fixes`, which quote the lettering;
- the reasons for the corrected roles in `bibliography`, which cite INDUCKS.

Gaps in what we know of the sources:

- **Payments** come from cbarks.dk: the pages `bs-the-payments.py` in barks-comic-building reads
  are saved in `Misc/Pay Slips/html-source` and carry its address. `barks_payments.py` says
  so. The site's owner should be asked before a release, and credited in it.
- **Eighteen stories and one-pagers have no known payment.** Twelve are late scripts, from "A Day
  in a Duck's Life" (1970) to "Captains Outrageous" (1973): the saved pages of cbarks.dk stop at
  1969. The other six are "Somethin' Fishy Here", "The Sleepies" and "The Nose Knows", which
  cbarks.dk lists as not registered, and "No Noise is Good Noise" and the two titles of the Pied
  Piper story, which it does not list. Barks was paid $31.50 on February 28, 1958 for a page he
  called "Counts Piggy Banks", said never to be published, which may be "The Sleepies".
- **Tags.** Some came from INDUCKS. `barks_tags_data.py` names the four that are certain, by the
  history of the script that read them.
- **Printed page numbers** began as INDUCKS data, as `printed_pages.py` says.

## The stages

**1. Clean-up.** Small, and independent of the rest. Each deletion is confirmed first.

- [x] Deleted: the INDUCKS tag reader, the title lengths, the list of Gemini models, the emphasis
  migration, the comparison of the panel PNGs with their zip, and the random title images.
- [x] Kept: `copy-reader-pngs-to-jpgs.py` and `fantagraphics-write-mods-to-overrides-dir.py`, each
  the only maker of a file the Reader needs, and `fantagraphics-rsync-panel-segments-to-reader.py`,
  which `barks-outline-page` runs.
- [x] The two width scripts are one, `image_width.sh`, and the four `compare_*` scripts of
  barks-comic-building are one command, `barks-compare`.
- [x] The yearly page count and payments graphs of barks-comic-building are gone. They were not
  quite what `generate_stats_images.py` draws: pay was by the year submitted, not accepted, and
  pages were those of the built comics, not those paid for. The export can answer the first
  (`titles` and `payments`), and in stage 3 the second.

**2. The core tables.** `barks-data export`, from the repo alone, so it runs in CI and on any
machine. Extra info moves to its text file here. Tests hold each table's row count to its
source's, and every key to a title. *Done when* Datasette opens the file and can
answer: which stories set in South America were submitted before 1950, and what was Barks paid for
them?

- [x] Done on 2026-12-31: 18 tables in the private file and 11 in the public one. How to run it is
  in `docs/commands.md`. The answer is "Volcano Valley", $690, and "Lost in the Andes!", $800.
- [ ] What it turned up in the data, for a person to check, is in `docs/BACKLOG.md`, "Found while
  designing the data export".

**3. Speech, then panels.** From the JSON on the main PC, with `barks-speech` built on the `speech`
table. In the panel tags, what a person said is kept apart from what a model scored, so that a
guess is never taken for a fact.

- [x] **The tables**, 2026-12-31. `barks-data export --with-speech` adds 43,124 panels, 15,494
  tags, 316,353 scores and 77,572 speech groups to the export. `pages` comes from the repo alone,
  so it is in every export: 5,926 pages.
- [x] **`barks-speech`**, 2026-12-31, in barks-ocr: *Querying and analysis* above.
- **A label and a score are in two tables**, not in one with a column to tell them apart. Nobody
  can then take a guess for a fact by forgetting to look at the column. Of the labels for
  silhouettes, 278 are a model's, and say so.
- **A score under 0.1 is left out.** There are over a million, and nearly all of the low ones are
  for things that are not there.
- **What is wrong stops the export**, and it names the file: a speech group in no panel, a tag on a
  panel that has moved since, a file for a page that no title has. None is so today.
- **Left out**: the outlines of the panels that are not rectangles (`share_of_box` says which they
  are), the boxes of the balloons, and the tag for a page of irregular panels.
- Each page is one title's. A one-pager that the Reader shows with a story is the one-pager's.
- A table is added as a `Table` (`data_export/schema.py`), put in `_REPO_TABLES` in `tables.py`
  after those it refers to, or in `_SPEECH_TABLES` if it needs files from outside the repo.
  `sources`, the public file, JSON and CSV follow from its rights. `test_data_export.py` fails
  until it has the row count, and the list of what is private.
- The export runs from the repo alone unless it is asked for the speech, and a test holds it to
  that.

**4. `barks`.** One lookup command, reading the modules directly, with `--json` on every answer.

| Command | Takes the place of |
|---|---|
| `barks find TEXT` | `find_title`, `verify_title` |
| `barks title TITLE` | parts of `fantagraphics_info`, `cover_info`, `one_pager_info` |
| `barks page VOLUME PAGE` | `find_title_from_volume`, `show_volume_page`, `show_title_page` |
| `barks list` by year, volume or tag | `barks_chronological_titles`, `fantagraphics_stories_page_count` |
| `barks splashes` | `fantagraphics_story_splashes` |

The `just` recipes keep their names and call the new command.

- [x] **The command**, 2027-01-01: `barks_fantagraphics.lookup`, with its examples in
  `docs/commands.md`. It reads the tables of the export, made from the modules on each call, so the
  two cannot say different things.
- [x] **The older scripts are gone**, 2027-01-01: the eight that `barks` replaces whole. The recipes
  `show-volume`, `show-title`, `verify-title` and `page-count` call it. `fantagraphics_info`,
  `cover_info` and `one_pager_info` stay for stage 5, as they say what is built.
- **Checked against the older scripts**: the scan of each of the 5,579 story pages is the same, and
  so are the splash pages, 169 in 95 stories.
- **Splashes are by their tags**, which the nightly check holds to the panels. So `barks splashes`
  needs nothing from outside the repo, and has no rule of its own.
- **Pages are those of the title.** `fantagraphics_stories_page_count` counted the built comic's,
  with its title page and blanks, and it stops with an error on Volume 1.
- **Not carried over** from `barks_chronological_titles`: the numbering without one-pagers, and the
  mark on a payment accepted before the title was submitted or over six months after. A test of the
  payments checks for the first, and for over thirteen months.

**5. One status report.** One row a volume: upscaled, restored, panels, OCR, vision pass, built.
**Done, 2027-01-01**: `barks-status`, or `just status`, in `barks-comic-building`.

- **It counts what is left**, not what is done: a dot is a finished stage. Each page or title that
  is left is named under the table with why, and the one-pagers are counted by reason. All 31
  volumes take about five seconds, and `--json` has everything.
- **It has no rule of its own.** It asks the functions behind the older reports, and told of a new
  recipe it counts the same pages as `restore_status` and `upscale_status` do in six volumes.
- **The OCR and the vision pass are read from the speech files**, as `barks-comic-building` does
  not depend on `barks-ocr`. The state of the speech itself stays with the grid there.
- **The six older reports stay**: they have the rows for each title, the estimates, the failures
  and the list of pages for the vision pass.

**6. The Workbench.** A separate app around one page: the original, restored and fixed images, with
panel boxes, speech, speakers and tags over them, each correctable in place. It would take in
`kivy_editor`, `annotate`, `show_panel_bounds`, `show_fixes_diffs`, `edit_page` and
`panels-info`. It would grow from `kivy_editor.py`, which must first be split up: it is 2,929
lines. **Not to be started until the export has been used for a while in Datasette**, which may
show that less is needed. It gets its own plan.

**7. A public release**, as its own versioned download with a description of every column, the
credits and a license.

## Left alone

The restore, upscale and vision pipelines, the page and wall generators, the build and release
scripts, and everything for tests and the overnight runs. They are many, but each does one job.

## To decide

1. **Whether to sample at all**, and if so how many balloons, and who compares them. After the
   review of the audits.
2. **What to do about the quotations and Barrier's prose** that are in this public repo now.
3. **Where do the tools live?** Proposed: the export and `barks` here, `barks-speech` and later the
   Workbench in barks-ocr, beside the editor.

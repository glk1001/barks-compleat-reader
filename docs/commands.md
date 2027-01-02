# Commands

The scripts a session reaches for only on a particular task. The everyday ones (the lint
gates, pyrefly's baseline) are in `CLAUDE.md`, and a clean machine's whole setup, in order, is in
`docs/setup.md`, the git hooks and the two gitignored modules included.

**What the hooks need** (after `uv run prek install`):
The hooks run on [prek](https://github.com/j178/prek), as in the two sibling repos; it comes from
the `dev` dependency group (`uv sync`) and reads `.pre-commit-config.yaml`. The cspell hooks also
need [bun](https://bun.sh) on the PATH (on Windows it also needs a `bunx.cmd`: `docs/setup.md`).
The pre-commit stage also runs [gitleaks](https://github.com/gitleaks/gitleaks) (secrets in what is
staged), the one hook not from the uv venv: prek builds its pinned release once per machine, about
30 s on the first commit, fetching Go itself.

**Run benchmarks** (excluded from the default test run; `--quiet` for just the tables):
```bash
bash scripts/run_benchmark.sh
```

**Work in a session folder** (a git worktree in `.claude/worktrees/NAME`, on a branch of its own,
ready to run the app and every check in about a second), so that unfinished code stays out of the
main folder, where other sessions commit and the nightly run tests whatever is there:
```bash
bash scripts/session-worktree.sh start NAME    # prints the folder; work and commit there
bash scripts/session-worktree.sh list          # each one: its commits and unfinished work
bash scripts/session-worktree.sh land NAME     # its commits go on local main; never pushes
bash scripts/session-worktree.sh remove NAME   # refuses while anything would be lost
```
If main has moved, `land` stops, and says how to rebase and which tests to run again. The hooks
work in a session folder as they are: never run `prek install` there. A sibling repo's own tests
use the main folder's shared packages, so for a change to those, run them after landing.

<!-- cspell:ignore datasette -->
**Export the Barks data** for others to use, as SQLite, JSON and CSV (about a second, from the repo
alone; made from the modules each time, and never put in git). There is a public file, and a
private one with everything. What each table came from, and whether it may be released, is in the
`sources` table:
```bash
uv run barks-data export                # to build/barks-data; --output DIR for another folder
uv run barks-data export --with-speech  # the panels and speech too; some 20 seconds
uvx datasette build/barks-data/private/barks-data-private.sqlite    # look through it
```
`--with-speech` reads the panel, panel tag and speech files under `~/Books/Carl Barks`, which are
in no repo of ours that is public, so it works only on a machine that has them.
The private folder holds text we may not release: keep it to yourself. The design is in
`docs/plans/barks-data-and-tools.md`.

**Look up a title or a page** (`just barks ...` does the same from any folder under the repo). Each
answer is made from the modules, in under a second, and each command takes `--json`:
```bash
uv run barks find "gold fleece"        # as the Reader's title search: words, "CS 104" or covers
uv run barks title "Lost in the Andes" # all that is known of it: dates, pay, pages, tags, notes
uv run barks page 7 30                 # which page of which title it is; --open shows it
uv run barks page "Lost in the Andes" 17
uv run barks list --year 1949-1951 --tag Peru       # also --volume 7-9 and --kind story
uv run barks splashes --volume 7
```
A title can be any words that only it has. When nothing is found, it says what comes near, and
the exit code is 1. Splash pages are by their tags, which `scripts/find-splash-pages.py` prints
from the panels.

**See whose turn it is.** GUI test runs and benchmarks take turns on a machine, whichever folder
each starts from: one that finds another going waits for it, and says whose it is. So start one
when you need it, without looking for other runs first. `--no-wait` gives up instead (exit code
75), and `BARKS_GUI_LOCK_WAIT` is the longest wait in seconds, an hour for the overnight runs.
An app opened by hand with `scripts/gui-probe.sh start` is refused while a run is going
(`--wait`, `--beside`). How it works: `scripts/_gui_lock.sh`. This lists the runs:
```bash
bash scripts/gui-queue.sh
```

**Run the whole repo overnight** (results in `build/overnight/<stamp>/summary.txt`; on Windows
or macOS, `uv run python scripts/run_overnight_desktop.py`). Setting up another machine, the
desktop runner, the nightly schedule, macOS permissions and cross-platform coverage: the
`overnight-runs` skill (`.claude/skills/overnight-runs/SKILL.md`).
```bash
bash scripts/run_overnight.sh
```

**Run every GUI test overnight** (stages and options: the `overnight-runs` skill):
```bash
bash scripts/run_gui_overnight.sh
```
Ctrl-C or `kill` of any GUI runner stops everything it started. After a `kill -9`
the next run clears the leftovers, or `bash scripts/gui-probe.sh cleanup` does (`--all`
also stops a display started by hand).

**Look over every popup** (PNGs and contact sheets in `build/popup-gallery/<stamp>/`; `--live`
steps through them in the real app; plan: `docs/plans/popup-consistency.md`):
```bash
uv run scripts/popup_gallery.py
```

**Run the GUI path tests** (excluded from the default test run; boots the real app on
the nested Xephyr display via `scripts/gui-probe.sh`, driven by `scripts/gui_driver.py`):
```bash
bash scripts/run_gui_tests.sh
```

**Spell-check (cspell):**
```bash
bunx cspell
```

**Check whether a new data pack is due** (this PC's Reader Files folders, but for the wiki
copy, against the published pack's version file, `scripts/data-pack-manifest.json`; the overnight `data`
stage asks the same on the main PC; `--write-pack-manifest` is how `build-data-zips.sh`
stamps the packs):
```bash
uv run scripts/data_manifest.py --pack
```

**Scan a file on VirusTotal** (what `build.yml` does to each release's Windows executable; needs
`VT_API_KEY` in `.env.runtime`, a free VirusTotal key; exits 1 if three engines or Microsoft flag
it, 2 if there is no result. VirusTotal shares what it is given, so scan only what is public):
```bash
uv run --env-file .env.runtime scripts/virustotal_scan.py barks-reader-win.exe
```

**Render the app's icons from their SVG sources** (`assets/reader-icon-sources`, with
Inkscape, into Reader Files and, in black, into `docs/` for the how-to; `--list` says where
each goes; then `--record icons` below and regenerate the how-to's pages):
```bash
uv run scripts/render_reader_icons.py
```

**Cut the tiles of the sound effects wall** (`docs/plans/sound-effects-wall.md`; the main PC only:
it reads the search index, the OCR's boxes and the restored pages; open the `index.html` it writes
in a browser, press a tile to change or drop it, put the lines the page gives in
`scripts/sound_effect_choices.txt`, and run it again). With `--wall-file` it also writes the file
the app reads, encrypted with `BARKS_ZIPS_KEY`. A new index makes that file stale, and so does a
new choice; `--record sound-effects` afterwards, below:
```bash
uv run scripts/generate_sound_effect_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --output-dir build/sound-effects-wall
uv run scripts/generate_sound_effect_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --output-dir build/sound-effects-wall --wall-file "~/opt/barks-reader/Reader Files/Sound Effects.zip"
```

**Choose the tiles of the wall of characters** (`docs/plans/character-wall.md`; the main PC only,
as above): open the file it writes in a browser, press a tile to change its panel, drag the frame
to change its crop, or drop it, put the lines the page gives in
`scripts/character_tile_choices.txt`, and run it again. A character tagged since has no picture:
`--sheets-dir` writes sheets of the panels of those, to read a line for each off, for
`scripts/character_tile_boxes.txt`. A picture of your own goes in `~/Books/Carl Barks/Character Tiles`,
with a line for it in the choices file. `--wall-file` writes the file the app reads, encrypted with
`BARKS_ZIPS_KEY`: a new index, box, choice or picture makes that stale, and `--record characters`
goes after it, below. It takes a minute and a half:
```bash
uv run scripts/generate_character_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --review-file build/character-wall.html
uv run scripts/generate_character_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --review-file build/character-wall.html --wall-file "~/opt/barks-reader/Reader Files/Characters.zip"
uv run scripts/generate_character_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --sheets-dir build/character-sheets
```

**Choose the tiles of the wall of signs** (`docs/plans/sign-wall.md`; the main PC only, as above):
open the file it writes in a browser, press a tile to change its crop or its panel, or to drop it,
or press "Those left off" to add another sign. Put the lines the page gives in
`scripts/sign_choices.txt`, under its header, and run it again. A line whose sign the index and the
OCR do not have there is an error that names it. `--wall-file` writes the file the app reads,
encrypted with `BARKS_ZIPS_KEY`: a new index or list makes that stale, and `--record signs` goes
after it, below. It takes a minute and a half:
```bash
uv run scripts/generate_sign_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --review-file build/sign-wall.html
uv run scripts/generate_sign_tiles.py --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" --review-file build/sign-wall.html --wall-file "~/opt/barks-reader/Reader Files/Signs and Headlines.zip"
```

**Make the wall of splash pages** (`docs/plans/splash-kinds.md`; the main PC only, as above): it cuts
the splash panel of each page in `scripts/splash_choices.txt`, and a page there with no splash is an
error that names it. Without `--wall-file` it only checks the picks. After a change to the list,
`--record splashes` goes after it, below. It takes a minute:
```bash
uv run scripts/generate_splash_tiles.py --segments-dir "~/opt/barks-reader/Reader Files/Fantagraphics-panel-segments" --wall-file "~/opt/barks-reader/Reader Files/On the Wall.zip"
```

**Make the wall of silhouettes** (`docs/plans/silhouette-wall.md`; the main PC only, as above): it
cuts each panel in `scripts/silhouette_choices.txt`, whole, and a pick with no such page or panel is
an error that names it. Without `--wall-file` it only checks the picks. After a change to the list,
or to the panels of a page on it, `--record silhouettes` goes after it, below. It takes two minutes:
```bash
uv run scripts/generate_silhouette_tiles.py --segments-dir "~/opt/barks-reader/Reader Files/Fantagraphics-panel-segments" --wall-file "~/opt/barks-reader/Reader Files/Silhouettes.zip"
```

**Make the wall of irregular panels** (`docs/plans/irregular-panels-wall.md`; the main PC only, as
above): it cuts the rectangle round each panel in `scripts/irregular_choices.txt`, with what its
neighbors have there, and puts the panel's shape in the wall's table. The shape is the outline in the
panel segments, or for a round panel the one in `scripts/irregular_round_shapes.json`, which a new round
pick needs as well. Without `--wall-file` it only checks the picks and the shapes. After a change to
either, or to the panels of a page on it, `--record "irregular panels"` goes after it, below. It takes
just over a minute:
```bash
uv run scripts/generate_irregular_tiles.py --segments-dir "~/opt/barks-reader/Reader Files/Fantagraphics-panel-segments" --wall-file "~/opt/barks-reader/Reader Files/Irregular Panels.zip"
```

**Make the atlas's outlines** (the land in triangles, the coasts and the borders, from six
files of Natural Earth that are fetched once into the ignored `build` folder and held to
hashes in the script; the file is `core/atlas_outlines.dat` in the app's package; `--check`
makes the outlines again and exits 1 unless the file holds them; then `--record atlas-outlines` below):
```bash
uv run scripts/generate_atlas_outlines.py
```

**Smooth the panel PNGs' jagged edges** (in place, with G'MIC; says what it would do unless
given `--apply`, copies each original to `--backup-dir` first, and `--restore` puts them
back; `--include` names top-level folders, `--exclude` takes globs such as `AI/*`):
```bash
uv run scripts/antialias_panels.py --root DIR --backup-dir DIR
```

**Generate the censorship fixes' pages** (the two tables of
`src/barks-fantagraphics/data/censorship-fixes.csv`, laid over the hand-made backgrounds in
`docs/censorship-backgrounds`, `page-1.jpg` onwards, one per page, or over `--background FILE`,
once per page; a longer document needs the next file added; styling in
`scripts/censorship-style.css`; with no `--output-dir` the pages go to `docs/censorship-pages`,
gitignored, to look at; name the Reader's `Various/documents/censorship-fixes` to replace the
pages the app shows, then record the set, below; it lays the document out once per page, so
it takes about half a minute):
```bash
uv run scripts/generate_censorship_pages.py
uv run scripts/generate_censorship_pages.py --output-dir DIR
```

**Generate the pages of the essay on censorship** (`docs/why-uncensored.md`, laid over the
backgrounds listed for it in `scripts/page_backgrounds.py`, or over `--background FILE`, once
per page; styling in `scripts/why-uncensored-style.css`; with no `--output-dir` the pages go to
`docs/why-uncensored-pages`, gitignored, to look at; name the Reader's
`Various/documents/why-uncensored` to replace the pages there, then record the set, below):
```bash
uv run scripts/generate_why_uncensored_pages.py
uv run scripts/generate_why_uncensored_pages.py --output-dir DIR
```

**Generate an appendix article's pages** (from its markdown and pictures in `docs/articles`
and its stylesheet in `scripts`; the pages are named as the article's ini file in
`data/story-titles` lists them, and a text of more or fewer pages is refused; the articles
there are: `scripts/article_pages.py`; with no option the pages go to `docs/article-pages`,
gitignored, to look at; `--install` writes over the ones in the volume's Fantagraphics fixes
directory, after which rebuild the article's comic and record the set, below):
```bash
uv run scripts/generate_article_pages.py rich-tommaso
uv run scripts/generate_article_pages.py rich-tommaso --install
```

**Check the generated files are current** (the how-to's pages, the introduction's page,
the censorship fixes' pages, the essay's, the app's icons, the Statistics screen's speech charts and word clouds,
the walls of sound effects, characters, signs, splashes, silhouettes and irregular panels,
each generated article's pages and the atlas's outlines, each held to the hashes of its sources
and of its files in `scripts/generated-files.json`; `validate` runs the same check;
`--list`; after regenerating a set, `--record NAME` or `--record all`, then commit the record;
the backgrounds of the how-to, and the articles' pages, are in the Fantagraphics fixes
directories, so a machine without them leaves those out of the check and cannot record
those sets):
```bash
uv run scripts/generated_files.py
uv run scripts/generated_files.py --record how-to
```

**Check the docs name things that exist** (paths, modules, script flags, links, `BARKS_*`
variables; no line numbers in the evergreen docs; `--only RULE`, `--quiet`):
```bash
uv run scripts/check_docs_refs.py
```
Docs name paths and symbols, never line numbers (`core/image_selector.py` and
`ImageSelector`, not the file with a colon and a line): `scripts/check_docs_refs.py` holds the
README, `CLAUDE.md` and `docs/*.md` to that and to naming files, modules, flags, links
and `BARKS_*` variables that exist (warn-only in `full-lint.sh` and the overnight run;
the pre-commit hook gates the line numbers). A dated note under `docs/plans/` keeps its
record. A line that must name something gone carries `<!-- docs-refs: ok -->`.

**Check the whole corpus against the real data pack:**
```bash
uv run scripts/validate-barks-reader-files.py
```
Corpus consistency (every title's panel files, prebuilt comic, layout, panel-segments
JSONs, wiki joins, splash tags, the search index and the Statistics charts' sidecar) is `scripts/validate-barks-reader-files.py`, run against the real
data pack, nightly rather than in a gate; its tests are in `scripts/tests/`. The GUI tests
assert one sample title each and leave the whole corpus to it.

**Bump the pinned toolchain (monthly):**
`ruff` and `ty` are `==`-pinned in `pyproject.toml` (a `select = ["ALL"]` ruff release
changes our lint policy; ty has no baseline and once shipped a flaky panic). This moves
them forward on a branch, re-locks, and runs every gate — it never commits or pushes.
Full rationale and triage steps in `docs/toolchain-bump.md`.
```bash
bash scripts/bump-toolchain.sh
```

**Build standalone executable:**
```bash
bash scripts/build.sh
```

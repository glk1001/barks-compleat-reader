# The Compleat Barks Disney Reader

The Compleat Barks Disney Reader is a desktop application designed for browsing, searching, and reading the complete
collection of Carl Barks' Disney comics, specifically tailored for the Fantagraphics book series.

Built with the Kivy framework in Python, it provides a rich, cross-platform user experience with a focus on intuitive
navigation and a visually engaging interface.

> **Just want the app?** Download the standalone executable for Windows, macOS, or Linux from
> [the project website](https://glk1001.github.io/barks-compleat-reader/website/app.html) — no
> Python setup needed. The rest of this README is for running or building from source.

## Features

- **Comprehensive Browsing**: Navigate the entire collection in multiple ways:
    - **Chronological**: View stories in order based on their original submission date.
    - **Series**: Browse by comic book series (e.g., *Walt Disney's Comics and Stories*, *Donald Duck*, *Uncle Scrooge*).
    - **Categories**: Explore stories grouped by tags, such as characters, themes, or story types.
    - **Explorations**: Screens that look across all the stories at one thing:
        - **Atlas**: A map of the world and of its regions, and a chart of the sky for the stories that leave the
          Earth, with a pin on every place the stories go; a pin lists its stories and shows how many of them you
          have read.
        - **Dollars and Cents**: What a fishing rod, a fur coat or an hour's work costs in Duckburg: some three hundred
          sums of money spoken in the stories, in the words of the speech bubble, with what most of them come to in
          today's dollars. Each opens its story, with its page offered.
        - **Quotable Barks**: The best lines of the stories, on money, work, rogues and much else: nearly a thousand
          quotes in eleven chapters, spoken, thought or narrated, each with what is going on and who says it. Each opens
          its story, with its page offered.
        - **Characters**: A wall of everyone Barks drew, from Donald to those in a single story: some four hundred
          characters, each a picture cut from a page, those in the most stories first or from A to Z. Each opens the
          story its picture is from, and a button lists the others the character is in.
        - **Sound Effects**: A wall of the noises Barks lettered, from CRASH and ZOW to those he used only once: more
          than six hundred words, each a picture cut from a page, the most used first or from A to Z. Each opens its
          story, with its page offered.
        - **Signs and Headlines**: A wall of what Barks lettered in his scenes for the ducks to read: nearly five
          hundred shop signs, headlines, warnings, price lists and letters, by the year of their stories or by kind.
          Each opens its story, with its page offered.
        - **Splashes**: The splash pages most worth hanging on a wall: sixty-nine of the big pictures Barks stopped a
          story for, by the year of their stories or by kind. Each opens its story, with its page offered.
        - **Silhouettes**: A wall of the panels Barks drew in silhouette: more than two hundred, by the year of their
          stories or by kind. Each opens its story, with its page offered.
        - **Irregular Panels**: A wall of the panels Barks drew in some other shape than a rectangle: nearly two hundred,
          each in its own shape, by the year of their stories or by kind, with its whole page beside the wall. Each
          opens its story, with its page offered.
- **Search**: Quickly find titles by name, stories by specific tags, or stories by the words in their speech
  bubbles (the *Words* search) using the integrated search boxes.
- **Rich User Interface**: A dynamic 'TreeView' provides easy navigation, while the main view displays context-aware
  background art and information related to the selected comic or category.
- **Two-Page Spread or Single Page**: On a landscape screen, such as a large monitor or a 4K TV, the main screen is
  a two-page spread — the navigation tree on the left page, the current view on the right. On a portrait screen,
  such as a 2-in-1 held upright, it is a single page, the tree above the view. The *Layout* setting's default,
  *Match the screen*, picks whichever fits; *Single page* and *Two-page spread* fix one or the other.
- **Full Keyboard & Remote Navigation**: Browse, open, and read comics using just the arrow keys, Enter, and Escape —
  designed to work from the couch with a TV remote as well as with a mouse or touchscreen.
- **Integrated Comic Reader**: A touch/click-friendly reader, windowed or fullscreen, with intuitive page navigation
  (click left/right side of the screen) and a "go to page" dropdown for jumping directly to a specific page. On the
  two-page spread a comic opens two pages at a time, as it was printed, and on the single page one at a time; the
  reader's *Double Page* button switches the comic at hand between the two.
- **No Censorship**: Every attempt has been made to remove Disney and Fantagraphics censorship. This has been done
  using an override mechanism where censored pages in the original are overridden by fixed pages in the reader.
- **Smart Loading**: Asynchronously loads comic images in the background for a smooth, non-blocking user experience.
- **Customizable Viewing**: Supports optional override images for controversially restored or fixed pages, which can
  be toggled via a checkbox for specific titles.
- **Persistent State**: Remembers the last-read page for each comic and the last selected node on startup, allowing you
  to pick up right where you left off.
- **This Month in Barks**: Under *Reading*, a node named for the current month lists the stories Barks submitted in
  that month and those on sale in it, across all his working years.
- **Read Marks**: A dot beside each story shows whether you have finished it or left it part-way through. *Continue
  reading* lists the stories left part-way, the *Only stories not yet read* tick under *Choose for me* keeps its
  picks to stories you have not started, and
  *By the Numbers* counts how many of the stories you have read.

## Screenshots

All four are taken on a landscape screen, where the main screen is a two-page spread and a comic opens two pages
at a time.

|                          Main Window                           |
|:--------------------------------------------------------------:|
|       ![Main Window](website/screenshot-main-window.jpg)       |
|                     **Selecting a Title**                      |
| ![Selecting a Title](website/screenshot-selecting-a-title.jpg) |
|                      **Reading a Story**                       |
|   ![Reading a Story](website/screenshot-reading-a-story.jpg)   |
|                     **Search Everything**                      |
|    ![Search Everything](website/screenshot-search-all.jpg)     |

More screenshots (including the full index and speech bubble index) are on
[the project website](https://glk1001.github.io/barks-compleat-reader/website/app.html).

---

## Requirements

- **Python**: 3.14 (`uv` installs the pinned 3.14.x from `.python-version`). 3.13 is
  still allowed, for the sibling repositories that share packages with this one.
- **Fantagraphics Comic Archives**: You must have access to the digital versions of the Fantagraphics Carl Barks
  Library, typically as `.zip` or `.cbz` files.
- **Python Dependencies**: The required Python packages can be installed via `uv.`

## Installation and Setup

Follow these steps to get the application running on your local machine. To develop it
(the tests, the gates, the standalone build) or run the overnight suite, set the machine
up with [docs/setup.md](docs/setup.md) instead: system packages, tools, the sibling
repositories, git hooks, secrets and data.

**1. Clone the required repository**

```bash
git clone https://github.com/glk1001/barks-compleat-reader.git
cd barks-compleat-reader
```
The comic-building recipes are reachable from here as `just comics <recipe>` (for
example `just comics build 9`) once https://github.com/glk1001/barks-comic-building.git
is cloned beside this repo; the reader's own recipes work without it. Without `just`,
`uv run main.py` runs the reader.

**2. Install Dependencies**

You need to use *uv* for package management and a Python virtual environment.

```uv
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install the required packages
uv sync
```

And install *just* to conveniently run commands.

```just
curl --proto '=https' --tlsv1.2 -sSf https://just.systems/install.sh | bash -s -- --to ~/.local/bin
```

**3. Generate the Two Gitignored Modules**

Every workspace boot imports two modules that are not in the repository. Generate them once:

```bash
bash scripts/generate-panel-module.sh   # comic_utils/get_panel_bytes.py; needs BARKS_ZIPS_KEY in .env.runtime
bash scripts/build.sh                   # barks_reader/_version.py (its first step writes it)
```

Without them the app dies on an import at boot. Running the app does not create either.
The reader's own data (the `Reader Files` folder: panel zips, indexes, fonts, the shipped
wiki copy) must also be in place under `$BARKS_READER_DATA_DIR`; see "Secrets and the
generated modules" and "The data" in [docs/setup.md](docs/setup.md).

**4. Initial Run and Configuration**

The first time you run the application, it will create a configuration file. You will then need to configure the path to
your comic archives.

```
just reader
```
1. When the application opens, open the **Menu** (**⋮**) in the action bar and choose **Settings**.
1. In the settings panel, under *Folders*, locate the setting for the **"Fantagraphics Directory"**.
1. Set this to the absolute path of the folder containing your Fantagraphics comic book archive files (the `.zip` or
   `.cbz` files).
1. Close the settings panel and **restart the application**.

The application will now load the titles from your specified directory.

## Usage

- **Run the application**:
```
just reader
```
- **Navigation**: Use the navigation tree to browse the collection: the top half of the main screen on a single
  page, or the left page on the two-page spread.
- **View Info**: Click on a title in the tree to see its related comic art, publication details, and other information
  in the current view: below the tree on a single page, or the right page on the two-page spread.
- **Read a Comic**: In the bottom right corner of that view, click the highlighted comic inset image to open
  the comic book reader.

---

## Testing

- **Unit tests** (about 7,400, mocked Kivy, run in CI on Linux, macOS and Windows):
    ```
    uv run pytest
    ```
- **GUI path tests** (about 170; on Linux through a nested X display, on Windows and macOS
  on the real desktop, below): boot the real app from a scratch profile and drive it with the keyboard or by tapping, waiting only on lines the app logs. They need the
  reader's data directories and a few X tools; `bash scripts/gui-probe.sh doctor` says what
  is missing. Each passing test is also held to a set of teardown checks: the window is the
  size it booted at, the log holds no error or stray key, what a read persisted matches what
  it logged, the final frame is drawn, and every duration the app logged (tree build, image
  loads, a comic's pages, the volumes, the index) is within a loose budget. Run
  `bash scripts/run_gui_tests.sh --calibrate` once on a new machine: it records the suite's
  durations and writes this machine's budgets to `.benchmarks/gui-timings.json` (not
  committed); until then the committed budgets, from the desktop, apply. The check is
  skipped with a warning when the load exceeds what the cores and the run's own workers
  account for, and turned off by `BARKS_GUI_NO_BUDGETS=1`. Five tests (six cases) look for
  leaks: each goes round the same trip (a wiki page, a comic, the main index, the search
  chips, the speaker list) six times and
  asks the app, after a full garbage collection, how many widgets and textures it holds
  (`barks_reader.core.memory_census`); the count may not climb after the first two rounds.
    ```
    bash scripts/run_gui_tests.sh                # visible, on a Xephyr window on the second monitor
    bash scripts/run_gui_tests.sh --headless     # on Xvfb, four workers, about three minutes
    ```
  Options (each may be combined; anything else goes to `pytest`, e.g. `-k search` or `-x`):

  | Option | What it does |
  |---|---|
  | `--headless` | Run on Xvfb with no window; no desktop session needed |
  | `--workers N` | Parallel workers, one nested display each (headless default 4) |
  | `--screen WxH` | Nested screen size, e.g. `--screen 1920x1080` (default `900x1300`) |
  | `--prebuilt 0\|1` | Read comics from the Fantagraphics volumes or the prebuilt archives |
  | `--png-images 0\|1` | View images from the PNG panels or the JPG panels zip |
  | `--ini key=value` | Any other Barks Reader setting for the run (repeatable) |
  | `--app PATH` | Run the suite against a built executable instead of the workspace |
  | `--soak` | Run only the random walk (200 keys from four screens; `BARKS_GUI_WALK_STEPS`, `BARKS_GUI_WALK_SEED`) |
  | `--calibrate` | Record the durations and write this machine's timing budgets |
  | `--touch` | Tap by real touch as well as by click, on a virtual touchscreen (one worker; needs the udev rule below) |
  | `--keep-logs` | Keep every passing test's artifacts too, as a failure's |
  | `--quiet` | Print only failures and the summary |
  | `--progress` | As `--quiet`, plus a line per test as it finishes; the full output goes to `pytest.log` |

  A failure leaves a screenshot, the app log, the keys sent and the scratch profile under
  `build/gui-tests/<run>/`. In a visible run the test window takes the keyboard when it
  appears; click back to your own window and do not type into it.
  The tests may press only the remote's six keys (Escape, Enter and the arrows); a check
  in the lint gates, `scripts/check_gui_keys.py`, reads them and fails on any other key
  unless the call carries `# desktop key: <why>`.
- **Tap tests** (34, in `test_taps.py`, part of the GUI suite): drive the reader as a
  touchscreen laptop's user does. They tap the page margins, the fullscreen top margin,
  tree nodes, the fun view's margins and, on the two-page spread, its middle to zoom a
  panel and back, a document's halves to turn its pages, a Statistics image's halves to
  step through the charts, menu buttons and popups (About,
  Quit, the speaker and statistics lists), the main and speech-bubble index items,
  the search box, tag groups and the search chips. A test never taps a pixel it worked out itself. It asks the app where its
  tappable widgets are and taps the one it names, so a layout or theme change moves the
  tap with the widget. By default a tap is a click, which is what a touch reaches the app
  as on Linux, so the tap tests run headless and in parallel with the rest.

  `--touch` makes each tap a real touch too, on a virtual touchscreen created before each
  boot (`scripts/gui_touch.py`). With it, the tap tests turn the virtual keyboard setting
  on, so the app reads the touchscreen itself: the search box must then show the virtual
  keyboard, and a margin tap must still turn exactly one page. Touch mode needs a udev
  rule, installed once with sudo. It lets the `input` group create the device, and it
  hides the device from the desktop so no tap lands on your real screen:
    ```
    sudo cp scripts/udev/70-barks-gui-touch.rules /etc/udev/rules.d/
    sudo udevadm control --reload
    sudo udevadm trigger --action=change --sysname-match=uinput
    ```
  You must be in the `input` group (`sudo usermod -aG input $USER`, then log in again).
  `BARKS_PROBE_TOUCH=1 bash scripts/gui-probe.sh doctor` checks all three. Then:
    ```
    bash scripts/run_gui_tests.sh --headless --touch -k test_taps   # about three minutes
    ```
  Select the tap tests with `-k`: a test file given as a path is added to the suite, so
  it runs the whole suite on one worker. Touch mode is Linux only for now; on Windows a
  tap is a click. The design is in `docs/plans/touch-gui-tests.md`.
- **The settings matrix** runs the GUI suite on the settings the default run never sees
  (the other two colour themes, the virtual keyboard, the title-info switches off, the
  censorship fixes on, each comic and panel source, the two-page spread, a 1920x1080
  screen), several at once in each of three variants, headless, every variant even after
  one fails, with a pass/fail table at the end. When a variant fails, run the failing test
  on one setting at a time to see which it was (`run_gui_tests.sh --ini key=value -k TEST`).
  About thirty-five minutes; for a nightly or a release.
    ```
    bash scripts/run_gui_matrix.sh                     # every variant
    bash scripts/run_gui_matrix.sh --list              # the variants and their settings
    bash scripts/run_gui_matrix.sh --only spread-keyboard  # one of them (comma-separated for more)
    bash scripts/run_gui_matrix.sh --app ./barks-reader-linux  # every variant against a build
    ```
- **The GUI overnight run** runs every GUI test there is, every way it can run: the suite as
  configured, the settings matrix, every story's notes on six screens, the tap tests by
  real touch (skipped when the udev rule is missing), the random-walk soak from three
  seeds, and that walk on the two-page spread from one. With `--app PATH` it also runs the
  suite, the settings matrix and one soak seed against a built executable: a setting that
  loads files only it needs (the virtual keyboard's layouts) and a walk's deep paths (lazy
  imports) test the packaging, which the workspace run cannot. It keeps going after a failure, prints a pass/fail
  table with timings, and exits non-zero if anything failed. It holds off sleep while it
  runs and warns when on battery. Each stage shows its number and start time, then a line
  per test as it finishes, and `summary.txt` is rewritten after every stage. Well over an
  hour. The whole-repo overnight run below runs it as one of its stages.
    ```
    bash scripts/run_gui_overnight.sh                        # every stage
    bash scripts/run_gui_overnight.sh --list                 # the stages
    bash scripts/run_gui_overnight.sh --only touch,soak      # some of them (or --skip)
    bash scripts/run_gui_overnight.sh --app ./barks-reader   # add a built executable
    ```
  Each stage's output, and the summary, go to `build/gui-tests/overnight-<stamp>/`.
- **Stopping a run.** Ctrl-C, closing the terminal, or `kill` of the runner (the
  overnight runs print their pid) stops `run_gui_tests.sh`, the matrix, either overnight
  run, and everything they started: pytest, and each display's app, X server and
  touchscreen, which the probe runs in sessions of their own that no signal reaches.
  Only `kill -9` leaves anything behind, and the next run clears that before it starts.
  To clear it by hand:
    ```
    bash scripts/gui-probe.sh cleanup          # what dead runs left; a live run is left alone
    bash scripts/gui-probe.sh cleanup --all    # every display, including one started by hand
    ```
- **The GUI suite on Windows**: the same tests through `scripts/gui_probe.py`, which sends
  real keys with `SendInput` to the reader on the real desktop. One visible worker, about
  15 minutes; leave the machine alone while it runs. Needs `.env.runtime` pointing at a
  reader profile and data pack (`uv run python scripts/gui_probe.py doctor` checks).
    ```
    uv run python scripts/run_gui_tests.py              # the suite (-k, -x: pytest args)
    uv run python scripts/run_gui_tests.py --angle      # on a VirtualBox VM: draw through Direct3D
    uv run python scripts/run_gui_tests.py --calibrate  # record this machine's timing budgets
    ```
  pytest's whole output goes to `build/gui-tests/<run>/pytest.log` as it runs. For a
  VirtualBox VM, turn 3D acceleration off and discard off on its disk; why is in
  `docs/plans/cross-platform-gui-tests.md`.
  To run the reader itself on such a VM (a workspace run or the Windows exe, which
  bundles Kivy's ANGLE DLLs for this), set the user environment variable
  `KIVY_GL_BACKEND=angle_sdl2`: with 3D acceleration off there is no OpenGL 2.0, and
  ANGLE draws through Direct3D instead. Real Windows machines need nothing set.
- **The GUI suite on macOS**: the same runner and probe, with Quartz events for input:
  keys go to the reader's process alone, clicks land on its window. One visible worker,
  about 45 minutes on a 2-core VirtualBox guest; leave the desktop alone while it runs.
  The terminal it runs from needs Accessibility and Screen Recording (System
  Preferences, Security & Privacy, Privacy), and the reader runs through
  `scripts/macos/with-soft-gl.sh`, so a guest with no GPU draws on Apple's software
  OpenGL. `uv run python scripts/gui_probe.py doctor` checks the machine; the whole
  setup is `docs/setup.md`, "A macOS overnight machine" (under "Windows and macOS").
    ```
    uv run python scripts/run_gui_tests.py              # the suite (-k, -x: pytest args)
    uv run python scripts/run_gui_tests.py --calibrate  # once: this machine's timing budgets
    ```
- **A built executable**: `bash scripts/smoke-test-build.sh ./barks-reader-linux` (or the
  Windows `.exe`, or the macOS `.zip`) launches a build in an empty directory as far as
  its first-run installer's "data pack missing" message, which proves the packaged program
  runs at all; every CI build leg does the same to what it built.
- **The data pack**: `uv run scripts/validate-barks-reader-files.py` checks what the reader
  consumes, title by title: the config, the Reader Files, the Fantagraphics volumes, the
  prebuilt comics in the configured directory, every title's panel files, the layout the
  reader builds for each comic (with the panel-segments JSONs it reads, present and no
  older than their pages), and the wiki: every story page joins its title and back again.
  Needs the data directories and `.env.runtime`. Run it nightly beside the settings matrix.
  `uv run scripts/data_manifest.py --pack` says whether the published data pack is behind
  this PC's Reader Files, naming the folders that changed (`--write` and the plain check
  are the overnight machines' comparison with this PC; see "Deployment").
    ```
    uv run scripts/validate-barks-reader-files.py                        # everything (about a minute and a half)
    uv run scripts/validate-barks-reader-files.py --titles-only          # only the per-title phases
    uv run scripts/validate-barks-reader-files.py --title "Lost in the Andes!"   # or --volume 1-5
    uv run scripts/validate-barks-reader-files.py --full-load-check      # also decode every source page
    uv run scripts/validate-barks-reader-files.py --strict-wiki          # fail on stories with no page yet
    uv run scripts/validate-barks-reader-files.py --wiki-bundle PATH     # check another wiki bundle
    ```
  A story with no wiki page yet is counted and warned about, not failed, unless
  `--strict-wiki`. So is a title listed in `scripts/known-missing-insets.txt`, whose
  inset is not made yet; a listed title that has its inset fails, so the list is pruned
  as they land. The wiki checked is the one the reader's settings select (the live
  bundle when `use_live_wiki_bundle` is on, else the copy in Reader Files). The build tree
  under `~/Books/Carl Barks` is not checked here: that is the build gate's job, in
  `barks-comic-building`. Title search needs no data, so it is a unit test that CI runs
  (`src/barks-fantagraphics/tests/test_title_search.py`).
- **Everything else** (lint, type checks, spelling, benchmarks): `bash scripts/full-lint.sh`,
  or with `--with-gui-test` to include the GUI suite. CI also runs a `diff-coverage` job:
  the lines a push changes must be at least 80% covered (`diff-cover`), and each package's
  unit-suite coverage must stay at or above its own floor (`scripts/package_coverage.py`:
  97.8% to 99%, a point below what each reached). `scripts/diff-cover.sh` runs both
  checks locally.
- **The whole-repo overnight run** runs everything worth a night that the gates
  (pre-commit, pre-push, CI) leave out, because it is slow or needs local data: the
  checks on the real data pack and the sibling repos, the full lint and test suite from a
  synced venv, the tests in random order and against upgraded dependencies, a Nuitka
  build and its smoke test, the GUI overnight run against that build, GUI timing drift,
  a slice of mutation testing, and last a tidy of what the runs leave behind. The data
  checks come first: when the data is broken,
  what fails later is only a symptom. Like the GUI overnight run, it runs every stage
  even after one fails, holds off sleep, warns when on battery, and exits non-zero if
  any stage failed (a warning does not count). Linux only.
    ```
    bash scripts/run_overnight.sh                              # every stage
    bash scripts/run_overnight.sh --list                       # the stages
    bash scripts/run_overnight.sh --only validate,pytest       # some of them (or --skip)
    bash scripts/run_overnight.sh --app ./barks-reader-linux   # use this build, skip building
    ```

  | Stage | What it runs |
  |---|---|
  | `data` | `data_manifest.py`: this machine's data (the Reader Files folders but for the wiki copy, prebuilt comics, PNG panels) against the manifest the main PC wrote, naming each folder that differs; on the main PC, also its Reader Files against the published data pack (`scripts/data-pack-manifest.json`), for when a new one is due; warns only |
  | `validate` | `validate-barks-reader-files.py` on the real data pack (above), with `--full-load-check --strict-wiki` |
  | `panel-sources` | `check-barks-panel-sources.py`: every PNG panel belongs to a title |
  | `build-check` | The `../barks-comic-building` integrity checker on the whole build tree: every check, with `--check-panel-segment-image-size` |
  | `wiki-order` | `check_wiki_story_order.py` on the sibling barks-wiki bundle; warns only |
  | `wiki-copy` | The wiki copy shipped in Reader Files, which `validate` does not see while the settings use the live bundle: a broken join fails; a copy that differs from a fresh export of the live bundle (barks-wiki's `export_reader_wiki.py`, into a temp dir) is only a note |
  | `lint` | `full-lint.sh`, with the benchmarks against their baseline |
  | `audit` | `uv audit`, known CVEs in the locked dependencies; warns only |
  | `pytest` | `uv sync --locked`, then the whole suite with coverage, kept for the `coverage` stage |
  | `random-order` | The suite shuffled by `pytest-randomly`; the log's first line gives the seed and the command that replays it |
  | `dep-drift` | The suite against every dependency upgraded as far as `pyproject.toml` allows, in a venv of its own; `uv.lock` is put back |
  | `siblings` | The sibling repos that use `barks-fantagraphics` and `comic-utils`, against this checkout: their own `ty` and `pyrefly`, then their tests where they have any |
  | `build` | `build.sh`, the Nuitka executable; skipped with `--app` |
  | `smoke` | `smoke-test-build.sh --press-escape` on that build (or on `--app PATH`), as CI does |
  | `gui` | `run_gui_overnight.sh`, the built app's stages too (the suite, the matrix, one soak seed), with a longer soak on new seeds each night; its `suite` stage's coverage is measured (`BARKS_PROBE_COVERAGE`, about 20% slower) |
  | `gui-timings` | The GUI suite once more, then each timing's third-slowest test against `.benchmarks/gui-timings.json` (one slow sample is not a drift); warns on drift well before a budget would fail |
  | `coverage` | The unit suite's and the GUI tests' coverage, each and combined, and an HTML report of what nothing tests. Fails when the combined total falls more than a point below its best (`coverage_floor.py`, `.benchmarks/coverage.json`); judged only when `pytest` and `gui` both passed |
  | `dead-code` | `dead_code_report.py`: vulture's unused functions, methods and classes (at 60%, below the gate's 80) that the `coverage` stage's data never ran and no `.kv` file, script or sibling repo names; warns only |
  | `docs-refs` | `check_docs_refs.py`: a doc naming a path, module, script flag, link or `BARKS_*` variable the repo does not have, or a line number in an evergreen doc; warns only |
  | `mutation` | `mutmut.sh` on all of `core/` and on the `barks_fantagraphics` search modules, or on the share `BARKS_OVERNIGHT_MUTATION_SCOPE` (`core`, `fantagraphics`; default `all`) names; warns on a survivor that is neither a known equivalent (`docs/mutation-equivalents.toml`) nor in the backlog (`mutation_survivors.py`) |
  | `tidy` | What the runs leave behind: the built app's old unpack folders, one of about 360 MB a build (`prune_onefile_cache.py`, keeping the newest three and any a running app uses), and uv's dangling cache entries and cached environments (`uv cache prune`, given ten minutes while another uv process holds the cache); warns only. The Windows and macOS runner has the same last stage |

  `BARKS_OVERNIGHT_SOAK_STEPS` (default 1000) and `BARKS_OVERNIGHT_SOAK_SEEDS` (default
  three seeds from the day of the year) set the soak; `BARKS_OVERNIGHT_MUTATION_SCOPE`
  picks the mutation share; `BARKS_OVERNIGHT_GUI_STAGES` (names from
  `run_gui_overnight.sh --list`; default all) limits the `gui` stage to those. A machine
  keeps its own in the gitignored `.env.overnight`
  (one `BARKS_OVERNIGHT_*=value` per line; the environment wins). Each stage's output goes to
  `build/overnight/<stamp>/<stage>.log`, and `summary.txt` there, rewritten after every
  stage, holds each one's result (passed, FAILED, WARNED, skipped or stopped) and time.

  **On another machine.** `copy-to-overnight-host.sh HOST` sets one up over ssh: it clones
  the four repos beside each other, writes `.env.runtime` there with only its `BARKS_`
  lines, and copies (rsync) the data the run reads (the prebuilt comics, the PNG panels, the
  Fantagraphics volumes, the reader's files and the profile, about 36 GB) to the same
  paths under that machine's home, then runs `check-overnight-host.sh` there, which says
  what is still missing. The comic build tree (about 330 GB) is left behind: run there
  with `--skip build-check`. It installs no system packages or tools: those, the polkit
  rule that keeps the machine awake without a password over ssh, and the rest of a clean
  machine's setup are in [docs/setup.md](docs/setup.md). Once there, record a benchmark
  baseline (the lint stage compares against it) and calibrate the GUI timings; over ssh
  there is no display, so both run on Xvfb.
    ```
    bash scripts/copy-to-overnight-host.sh --dry-run user@host   # what it would do
    bash scripts/copy-to-overnight-host.sh user@host             # do it (reruns copy only changes)
    bash scripts/copy-to-overnight-host.sh --no-data user@host   # the repos and .env.runtime only (--no-repos: the data only)
    bash scripts/check-overnight-host.sh                            # on the other machine
    xvfb-run -a bash scripts/record_benchmark_baseline.sh           # once, there
    bash scripts/run_gui_tests.sh --headless --calibrate            # once, there
    bash scripts/run_overnight.sh --skip build-check                # there
    ```
  Started over ssh without the polkit rule in [docs/setup.md](docs/setup.md), the run asks
  for a password ("Authentication is required for an application to inhibit system
  sleep"); the stages go on meanwhile, but the machine may sleep.

The GUI suite's design, its log-marker contract and its history are in
`docs/plans/gui-test-suite.md`; the runner's options are also described at the top of
`scripts/run_gui_tests.sh`.

---

## Building a Standalone Executable Using Nuitka
1. Install the dependencies (Nuitka is a dev dependency):
    ```
    uv sync
    ```
1. Run the build command:
    ```
    bash scripts/build.sh
    ```
1. This will create a standalone executable in the repo root: a single-file binary on Linux
   ('barks-reader-linux') and Windows ('barks-reader-win.exe'), and a zipped `.app` bundle on
   macOS ('barks-reader-macos.zip' or 'barks-reader-macos-x64.zip', depending on architecture).

## Installing the Standalone App on Windows

Use 'barks-reader-win.exe'.

1. Windows will probably block the download. The app is unsigned and every release is a
   brand-new file with no download reputation, so this is a false positive — but it can
   stop you at two separate points, and they need different fixes:
    - **While downloading** — either the browser refuses the file as "unsafe", or Defender
      reports a virus (typically `Program:Win32/Wacapew.C!ml`). If it was Defender, the
      browser's **"Keep anyway"** appears to do nothing, because the file is already
      quarantined and there is nothing left to keep. Clear it in **Windows Security →
      Virus & threat protection → Protection history** → find the entry → **Actions →
      Allow**, then download again. To skip the browser's own check entirely:
      ```
      curl.exe -L -o barks-reader-win.exe <link>
      ```
    - **On first run** — SmartScreen shows "Windows protected your PC". Click
      **"More info"**, then **"Run anyway"**.
1. Put the `.exe` in **its own folder** that you can write to (e.g.
   `C:\Users\<you>\BarksReader`), **not** `C:\Program Files`. The app writes its
   `config/` directory, install log and unpacked data *beside the executable*, so it needs
   write access there.
1. Place `barks-reader-data-1.barkspack` and `barks-reader-data-2.barkspack` in that same folder, next
   to the `.exe`. They are zip archives under another name; don't unzip them — the app does
   that itself.
1. Launch the app. The first run writes the config and unpacks the data packs behind a
   window that shows its progress (about half a minute), then shows a success message in
   that window; subsequent launches go straight to the reader.

## Installing the Standalone App on macOS

Use 'barks-reader-macos.zip' on Apple Silicon Macs and 'barks-reader-macos-x64.zip' on Intel
Macs.

1. Get the app bundle `barks-reader-macos.app` (`barks-reader-macos-x64.app` on an Intel
   Mac). Safari unzips downloads automatically by
   default, so it is probably already in your Downloads folder beside the zip. If you only
   have the zip (other browsers, or Safari with "Open safe files" turned off), double-click
   it in Finder. (Note: a zip downloaded from a GitHub Actions run's artifacts page is
   wrapped in an extra zip layer, so you may need to unzip twice; a file attached to a
   GitHub Release comes as-is.)
1. Put the `.app` in **its own folder** (e.g. `~/BarksReader/`), not straight into
   `/Applications`. The first-run installer looks for the data packs *beside the bundle*, and
   also writes its `config/` directory, install log, and data there.
1. Place `barks-reader-data-1.barkspack` and `barks-reader-data-2.barkspack` in that same folder, next to
   the `.app`. Don't unzip them. (The `.barkspack` extension exists so Safari's "Open safe
   files" setting leaves them alone; a `.zip` would be auto-expanded into a folder the
   installer can't use.)
1. Clear Gatekeeper — the app is unsigned, so a downloaded copy is quarantined and macOS will
   refuse to open it. Either:
    - try to open it once, then go to **System Settings → Privacy & Security**, scroll down
      and click **"Open Anyway"** (required on macOS 15+, where right-click → Open no longer
      works for unsigned apps); or
    - remove the quarantine flag in Terminal:
      ```
      xattr -dr com.apple.quarantine ~/BarksReader/barks-reader-macos.app
      ```
1. Launch the app. The first run writes the config and unpacks the data packs behind a
   window that shows its progress (about half a minute), then shows a success message in
   that window; subsequent launches go straight to the reader. If the install fails, the
   log is written beside the `.app` as `barks-reader-installer-<timestamp>.log`.

**On a macOS VM** (an Intel VirtualBox guest, with no GPU driver), launching the `.app` from
Finder fails: its first window stops with "Failed creating OpenGL pixel format", as Kivy's
SDL2 asks for a hardware renderer and the guest has only Apple's software one. To test the
installer and app there, start the bundle from Terminal on the VM's own screen, from a
checkout of this repo:
```
bash scripts/macos/run-app-soft-gl.sh ~/BarksReader/barks-reader-macos-x64.app
```
It builds the repo's soft-GL shim (beside the script) against the bundle's own SDL2 and
starts the app with it loaded, so the installer's success popup and the reader both draw.
For a true first run, move any `config/` and `Reader Files/` beside the `.app` out of the
way first: the installer only runs when `config/barks-reader.ini` is missing. Why it works
this way is in the script's header.

**Updating the data packs** on an installed reader: put both new packs beside the
executable (or the `.app`) and start the reader. It sees they are newer than the installed
data (each pack carries `Reader Files/data-pack.json`; the About box names the installed
one) and offers to install them; Menu > Update Data asks again later. On Install the
reader closes, a separate process extracts the packs into `Reader Files.new`, swaps the
folders, and starts the reader again. The `config` folder is never touched. A failed
update leaves the installed data as it was and writes
`barks-reader-data-pack-update-<timestamp>.log` beside the executable.

## Deployment

Releases are assembled by CI — don't upload executables by hand.

1. Tag a commit on `main` that is pushed and green in CI, and push the tag:
   ```
   git tag v1.2.3-alpha.2   # or plain v1.2.3 for a full release
   git push origin main v1.2.3-alpha.2
   ```
1. The `Build Verification` workflow builds all four executables, then its
   `Assemble draft release` job creates a **draft** release for the tag: pre-release flag set
   automatically (any tag with a `-` suffix, e.g. `-alpha.2`, is a pre-release), release
   notes auto-generated from commits, and links to the data packs included. Watch it with
   `gh run watch` or on the Actions tab.
1. Read the result of the workflow's `VirusTotal scan` job, on the run's summary page: which
   antivirus engines flag the Windows executable. Each release is a new file, so it is scored
   afresh. The job fails, leaving the draft as it is, if three or more engines flag it or if
   Microsoft does, or if it could not scan at all (*Re-run failed jobs* tries again). Do not
   publish until you know why. One or two vague machine-learning flags are the usual false
   positives and pass (v1.0.0-alpha.17 had one, `Malicious.moderate.ml.score`), but read the
   names: one that is specific malware needs looking into. If Microsoft flags it, report a
   [false positive](https://www.microsoft.com/en-us/wdsi/filesubmission) first, as Defender
   will probably block the download for users. The job needs the `VT_API_KEY` repository
   secret, a free VirusTotal key; to scan a file by hand see [docs/commands.md](docs/commands.md).
1. Review the draft on ['Releases' on GitHub](https://github.com/glk1001/barks-compleat-reader/releases):
   check all four executables are attached and "Set as a pre-release" is ticked as expected,
   edit the notes if needed, and click **"Publish release"**. Nothing is public until then.
   (If something is wrong, delete the draft — `gh release delete <tag> --cleanup-tag` also
   removes the tag — fix, and re-tag.)
1. Publishing starts the `Sync website release tag` workflow, which points `FALLBACK_TAG` in
   `website/app.html` (the website's download links when the GitHub API does not answer) at
   the new tag and commits that to `main`. Nothing sets it by hand; `git pull` afterwards.
1. Verify the published result: the release page shows its "Pre-release" badge, and on
   https://glk1001.github.io/barks-compleat-reader/website/app.html the masthead badge shows
   the new tag and the executable buttons download from it — the website tracks the newest
   app release via the GitHub API (pre-releases included). Old releases can stay as history.

The ~1GB data packs (`barks-reader-data-1.barkspack`, `barks-reader-data-2.barkspack`) live on their own
dedicated `data-vN` release, not on app releases, because they rarely change — the current
tag is whatever `DATA_TAG` in `website/app.html` names. The overnight `data` stage on the
main PC (or `uv run scripts/data_manifest.py --pack`) says when the published pack is
behind the data here. The wiki copy does not count: it changes most days, so it is held to
neither that check nor the data manifest, and `build-data-zips.sh` refuses to pack a stale
one instead (`scripts/check_wiki_copy.py --strict`). Then rebuild them (`bash scripts/build-data-zips.sh` — no exe build
needed; it packs the folders `data_manifest.py --list-entries` names, backups beside them
excluded, and writes `Reader Files/data-pack.json` into both: data pack N, the newest
`data-vN` on GitHub plus one or `--version N`, with the build date and each folder's
fingerprint) and run:
```
bash scripts/upload-data-zips.sh
```
The script (options: `--zips-dir <dir>`, `--dry-run`, `--yes`):

1. Reads the tag from the packs' version file (both must agree) and refuses a number no
   higher than the newest published `data-vN`: a stale build is rebuilt, not renumbered.
1. Warns if both zips are byte-for-byte the same size as the previous data release's — a
   sign the data didn't actually change.
1. Uploads both zips to a **draft** release first, so a failed or partial ~2GB upload is
   never publicly visible, and verifies the uploaded byte sizes match the local files.
1. Publishes the release, marked pre-release so it can never become GitHub's "Latest" (the
   website's version resolver depends on that).
1. Points `DATA_TAG` in `website/app.html` and the data-pack links in
   `.github/workflows/build.yml` at the new tag, copies the pack's version file to
   `scripts/data-pack-manifest.json` (the record `--pack` compares against), and prints
   the exact commit and push commands. **Push them straight away**: until that lands, the
   live website's data-pack buttons name the new pack files under the old tag and 404.

It refuses to start with uncommitted changes to tracked files, so the tag bump is always
its own commit.

Publishing a data release creates its `data-vN` tag, but that push doesn't waste CI: the
build workflow skips app builds for `data-*` tags (they'd build four executables and attach
nothing).

The website's two videos (`website/demo.mp4` ~3MB, `website/walkthrough.mp4` ~29MB) are not
in the repository either, but for the opposite reason to the data packs: both are re-recorded
whenever the app changes, and none of that history is ever wanted back. The hero is the
smaller file but it autoplays on the landing tab, which makes it the heaviest thing most
visitors ever fetch — so serving it from the release keeps that off Pages as well. They live
on a `website-assets` release under a **fixed** tag, re-uploaded in place, so the URLs on the
page never change and a re-recording needs no commit at all:
```
bash scripts/upload-website-videos.sh
```
The script (options: `--only <file>`, `--dry-run`, `--yes`) creates the release on first use,
refuses to upload if `VIDEO_TAG` in `website/app.html` names a different tag or if a chapter
manifest has drifted from its video's length (which would put every chapter button out of
step), and verifies the uploaded byte sizes afterwards.

The posters and the walkthrough's chapter manifest *do* stay in git — a few KB each, and the page needs the
posters immediately for layout. A release asset plays inline despite GitHub serving it as
`application/octet-stream; Content-Disposition: attachment`: that header governs navigations
and downloads, not media subresources, and Range requests are honoured so chapter seeking
works.

## License

Licensed under the [Apache License, Version 2.0](LICENCE).

The licence covers this project's own source code. The Carl Barks comics themselves — the
artwork, characters and story text — are the copyright of their respective owners and are
not covered by it; see [NOTICE](NOTICE). Intended for personal, non-commercial use with a
legally owned collection.

The atlas's maps are drawn from the coasts and borders of [Natural Earth](https://www.naturalearthdata.com),
which are in the public domain.

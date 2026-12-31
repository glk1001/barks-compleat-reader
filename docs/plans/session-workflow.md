# Plan: see a change before it is committed, and take turns at the GUI tests

> Status: **agreed 2026-12-31**, with its three proposals taken as they stood: see
> [Decided](#decided).
>
> - [x] Stage 1, the queue for GUI tests and benchmarks
> - [x] Stage 2, a folder of its own for each session
> - [ ] Stage 3, the command that shows a change
> - [ ] Stage 4, the workflow in `CLAUDE.md`

## What is wrong now

Several Claude sessions work on this repo at once, on one PC and in one folder.

1. **The maintainer sees a change late, or in the way of others.** A change can be tried only once it
   is in the main folder. So either it waits for the tests, or it sits there uncommitted, where
   another session's commit stashes it for a moment, and where the nightly run at 01:00 tests it as if
   it were finished.
2. **GUI runs collide.** Two runs both start at display `:2`: the second fails with "already running",
   or, on 2026-10-01, sent its keys to the first one's app. The only guard is each session looking for
   the other's processes first, and on 2026-12-31 one did not look,
   and the maintainer had to stop it.
3. **Benchmarks are spoiled by any of it.** They compare times, and nothing stops a GUI run from
   starting in the middle.

## The workflow it should give

| Step | Who | What happens | How long |
|---|---|---|---|
| 1. Discuss and plan | both | As now | |
| 2. Change the code | Claude | In the session's own folder, not in the main one | |
| 3. Quick checks | Claude | Lint, types, and the unit tests of what changed; new GUI tests if there are any | a minute or two |
| **Look** | **maintainer** | **One command opens the app with the change, at the page that changed** | |
| Adjust | both | Steps 2 and 3 again, until it is right | |
| 4. Full checks, commit | Claude | All unit tests, the GUI tests it touches, benchmarks; then the commit goes on main | 5 to 15 minutes |
| 5. Push | Claude | Only when asked. The hook runs the full suite again | |

The look comes before the long checks, so a change of mind costs a minute and not a quarter of an
hour. The main folder has only finished work in it, so the maintainer's own app, the other sessions
and the nightly run never meet half a change.

A change with nothing to see skips the look, and Claude says so.

## Stage 1: the queue

One lock for the machine, `~/.cache/barks-gui/lock`, taken with `flock`. It is in the home folder and
not in `$XDG_RUNTIME_DIR`, which the nightly job may not have.

- **Who takes it:** `scripts/run_gui_tests.sh`, `scripts/run_benchmark.sh` and
  `scripts/record_benchmark_baseline.sh`, for as long as each runs. The matrix, the overnight run and
  `full-lint.sh` all go through those, so they need nothing of their own, and a day's work can slip in
  between two stages of a long run.
- **What a waiting run says:** who has it, since when, and from which folder:

  ```text
  run_gui_tests: waiting for a GUI run started 15:02 in worktrees/splash-wall (pid 38512)
  ```

- **How long it waits:** until its turn. `--no-wait` gives up at once with exit code 75, and
  `BARKS_GUI_LOCK_WAIT` sets a limit in seconds, which the overnight runs set to an hour.
- **Who is in it:** `bash scripts/gui-queue.sh` lists the run that has the lock and those waiting.
- **A killed run frees it.** The kernel drops the lock with the process. One trap: a child that
  inherits the lock keeps it (tried 2026-12-31: it does), so a leftover Xvfb would block every later
  run. As built, pytest keeps it and what pytest starts does not: pytest outlives a runner killed
  with `-9` and goes on driving its displays, so the next run has to wait for it. Tests prove both.

An app opened by hand with `scripts/gui-probe.sh` does not take the lock: one forgotten overnight
would block everything. Instead:

- `start` refuses while a run has the lock, and says whose it is. `--wait` waits; `--beside` starts
  anyway.
- It stops using `:2`, the runs' first display. Its default comes from the folder it is run in, from
  `:100` to `:999`, so every command of one folder finds the same app and another folder has its
  own. Two sessions in the same folder still share one, which stage 2 ends.
  `BARKS_PROBE_DISPLAY` still beats it. The `verify` skill and `gui_driver.py`, which the demo
  recorder and the popup gallery go through, change with it.

Linux only. The Windows and Mac machines have one desktop and one run a night.

**Tests:** in `scripts/tests/`, with a stand-in for pytest: two runs take turns, `--no-wait` exits
75, the time limit holds, a killed holder frees the lock with its child still alive, the holder is
named. None of them boots the app.

## Stage 2: a folder for each session

`bash scripts/session-worktree.sh start NAME` makes a git worktree in `.claude/worktrees/NAME`, at
local main, and makes it ready: `.env.runtime`, the two generated modules, `.benchmarks/`, and
`uv sync --locked`. Timed on 2026-12-31: under a second in all, and about 550 MB on
disk, nearly all of it the Python packages.

- `list` shows each one with its branch point and whether it has uncommitted work.
- `land` puts its commits on local main. If main has moved, it stops and says how to rebase and what
  to run again (decision 3, below). It never pushes. Unfinished work in the main folder does not stop
  it, as documents and lists being ticked live there; git refuses if a commit changes the same file.
- `remove` refuses while anything in it is uncommitted or not on main, while a process is working in
  it, or while the git hooks run from it.

It never runs `prek install`: the hooks are shared, and installing from a worktree once broke every
commit after the worktree had gone.

The docs check used to report paths in `../barks-wiki`, which is not beside a worktree. A link to each
sibling repo in the worktrees folder cures that. Two gaps stay. A sibling's own tests use the main
folder's shared packages, so a change to those meets them only once it has landed. And data that a
change makes, such as a wall's zip, is not in git: see stage 3.

## Stage 3: the command that shows a change

- `bash scripts/try-changes.sh` opens what this folder has, where the app last was. <!-- docs-refs: ok -->
- `bash scripts/try-changes.sh splash-wall "on the wall"` opens that session's change, at that page. <!-- docs-refs: ok -->

It is the real app on the real desktop, from the session's folder.

- **On a copy of the settings.** The config folder is 30 MB and is copied each time, so nothing done
  while trying a change touches the maintainer's reading history, last page or settings. The window's
  title says which session it is, as the usual app may be open beside it: a small change to the app,
  which reads it from the environment.
- **At the page that changed.** The name is looked up in the tree, ignoring case. If two nodes have it,
  the command lists them. This needs the spec of the tree (`tree_spec.py`), not the app.
- **With the data the change made, if any.** `BARKS_READER_DATA_DIR` points at a folder of links to the
  real Reader Files, and a file in the session's `build/try-data/` takes the place of the real one. A <!-- docs-refs: ok -->
  new wall can then be seen before its zip is in Reader Files, and a picture be remade without
  replacing the one in use.
- **Beside a GUI run it still opens.** The maintainer should not have to wait for a test. It prints
  that one is running, whose times may suffer.

When Claude finishes step 3 it ends with that command, ready to paste, and with what to look at. While
the maintainer is looking, it starts no long run in that folder: a small change would alter the code
under the tests.

## Stage 4: writing it down

- `CLAUDE.md`: a short "Workflow" section: the table above in five lines, "work in a session folder",
  "end step 3 with the try command", "GUI runs queue: do not look for processes by hand".
- `docs/commands.md`: the three scripts. `src/barks-reader/tests/gui/CLAUDE.md` and the `verify` skill:
  the queue and the new display.
- The memory notes on worktrees, on showing changes first and on checking for other runs shrink to a
  pointer, since the scripts then do what they ask for.

## Order and size

| Stage | Worth on its own | Claude's time, with checks |
|---|---|---|
| 1. The queue | Ends the collisions, whatever folder a session works in | about 30 minutes, a third of it one full GUI run |
| 2. The folders | Keeps the main folder clean | about 15 minutes |
| 3. The look | The early look | about 30 minutes |
| 4. The words | Makes every session do it | minutes |

One commit a stage, each useful if the next is never built. Stage 1 first: it is the one that goes
wrong without anyone noticing.

## Left out

- **Queueing the unit tests.** They take under two minutes and have no display to fight over. A heavy
  one beside a GUI run slows it, and the time budgets already step aside when the machine is busy.
- **A lock across machines.** Each has its own copy of the repo and its own display.
- **A branch and a pull request for each change.** One maintainer, and small changes go straight to
  main.

## Decided

By the maintainer, 2026-12-31:

1. **Claude only gives the command that shows a change, and does not open the app itself.** A window
   that opens by itself takes the keyboard from whatever is being typed.
2. **Every change to code is made in a session folder**, not only when another session is busy. Plans,
   lists to tick in Obsidian and other documents stay in the main folder, where the maintainer's
   editor has them open.
3. **When main has moved under a finished change, the unit tests and static checks are always run
   again**, and the GUI tests only if both changes touch the same package's `ui/` or
   `core/navigation/`. The nightly run catches the rest.

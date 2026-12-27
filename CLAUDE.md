# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

You are the owner and long-term maintainer of this codebase, and its design is up to you.

The Compleat Barks Disney Reader is a Kivy-based Python desktop application for browsing and
reading the Fantagraphics Carl Barks comic library. It is packaged as a standalone executable
via Nuitka (`--mode=app`): a single-file onefile binary on Linux/Windows, a zipped `.app`
bundle on macOS.

## Commands

A clean machine's whole setup, in order (system packages, tools, sibling repos, hooks,
secrets, data, the one-off calibrations and the checks that say what is missing), is in
`docs/setup.md`; keep it current when a new tool or package becomes necessary. Every other
script (benchmarks, the overnight and GUI runners, the popup gallery, the GUI path tests, the
data-pack and docs-refs checks, the toolchain bump, the standalone build) is in
`docs/commands.md`.

**A fresh clone** needs its git hooks and two generated modules first: `docs/setup.md`, steps 4
and 5. Without the hooks the pre-push and commit-msg gates are silently absent; without the modules
the app dies on an import at boot, and ty, pyrefly and full-lint refuse to run.

**Type-check (pyrefly):**
A second type checker gated alongside `ty`. Findings in `pyrefly-baseline.json` are
grandfathered, so only new ones fail; refresh it after an intended change (rationale: `pyrefly.toml`).
```bash
bash scripts/pyrefly.sh                    # or: uv run pyrefly check
bash scripts/pyrefly.sh --update-baseline  # refresh grandfathered findings
```

**Run every lint/static gate plus benchmarks** (a few checks only warn; `--with-gui-test` adds the GUI path tests, headless):
```bash
bash scripts/full-lint.sh
bash scripts/full-lint.sh --with-gui-test
```

**Check only uncommitted files (ruff/ty/cspell/.kv imports):**
```bash
bash scripts/git-ruff.sh
bash scripts/git-ty.sh
bash scripts/git-cspell.sh
bash scripts/git-kv.sh
```

## Architecture

### Cross-Repository Dependencies

`src/barks-fantagraphics/` and `src/comic-utils/` are also consumed by sibling repositories:
- `../barks-ocr/` — OCR pipeline
- `../barks-comic-building/` — comic image build pipeline

Breaking changes to the public API of either package require coordinated updates in those repos.

### barks-wiki (read-only)

The sibling `../barks-wiki` repo (the OKF knowledge bundle and its generators, e.g.
`okf/reference/data/generate_tables.py`) is maintained by its own Claude sessions.
**Treat it as read-only from this repo** — never edit, regenerate, or commit there, even when
a change here seems to call for it. Raise the need instead.

Joining stories to wiki pages and displaying story titles follow one convention (identity is the
plain canonical title; parentheses are presentation). Before doing either, read
`.claude/skills/wiki-title-convention/SKILL.md`.

### Source Packages

The standalone build needs no special workspace handling: Nuitka compiles `main.py` from the synced workspace `.venv`, with each app package and its data pulled in explicitly via the `--include-package`/`--include-package-data`/`--include-data-dir` flags in `scripts/build.sh` (a new package or data dir must be added there).

### Import Layering

Enforced by `import-linter` (`.importlinter`).

Always run `uv run lint-imports` after any code changes — not just when imports change.

### Navigation model

`barks_reader.core.navigation` owns tree-view navigation policy independent of Kivy — a
`Destination` hierarchy plus `NavigationModel`. Payloads live on destinations, not on widget
subclasses, and widgets/coordinators route through the model rather than switching on widget
subclass. Adding a new navigable target = add a `Destination` subclass + register it in the model.

### Kivy Initialization Order (Critical)

`barks_reader.core.config_info` **must be imported before any Kivy imports** to redirect `KIVY_HOME` to the app's config directory. `main.py` enforces this at the top with a comment.

### Testing

- Unit tests are in each package's `tests/` and in `scripts/tests/` (`testpaths` in
  `pyproject.toml`); the benchmarks in `src/barks-reader/tests/benchmarks/` are left out of the
  default run.
  CI holds changed lines to 80% coverage and each package to its own floor;
  `scripts/diff-cover.sh` runs both.
- Use `pytest` fixtures and `patch.object(module, ClassName)` style mocking — **not** string-path patching like `patch("barks_reader.core.module.ClassName")`. <!-- docs-refs: ok -->
- Docs name paths and symbols that exist, never line numbers (`scripts/check_docs_refs.py`).
  A line that must name something gone carries `<!-- docs-refs: ok -->`.
- GUI path tests are in `src/barks-reader/tests/gui/` (outside `testpaths`; run with
  `bash scripts/run_gui_tests.sh`; runners, options, taps, leak tests and timing budgets:
  `src/barks-reader/tests/gui/CLAUDE.md`). They boot the real app from a scratch profile and
  wait only on lines the app logs, so a screen's log markers are part of its contract: when a
  user-visible transition gets no log line, add one (with a `loguru_sink` unit test) rather
  than a sleep.

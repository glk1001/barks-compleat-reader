# Barks bibliography → `barks_bibliography.py`

One-off tooling that converts Michael Barrier's *A Carl Barks Comic-Book
Bibliography* into the committed data module
`src/barks-fantagraphics/src/barks_fantagraphics/barks_bibliography.py`, and
reconciles it against `comic_book_info.BARKS_TITLE_INFO` (primarily to
**validate submission dates** and attach descriptions/notes to each title).

## Files

| File | Role |
|---|---|
| `source.xhtml` | The input — a copy of the EPUB bibliography chapter. **Edit this** to fix the source. |
| `parse_bibliography.py` | Parser + matcher + reconciliation report + module emitter. |
| `overrides.py` | Manual tables for ambiguous / absent matches and exclusions (see caveat below). |
| `appendix-a.md` | OCR copy of the book's Appendix A, pages 207–215 — the *chronological* listing of the same data. Editable, like `source.xhtml`; Barrier's published corrections (michaelbarrier.com) are applied to it. |
| `chrono_check.py` | Independent cross-check: verifies, in both directions, that Appendix A's (submission date, issue) pairs agree with the generated `barks_bibliography` module. Run `uv run python chrono_check.py`; the page scans for adjudicating OCR doubts are at `~/Books/Carl Barks/Books/Carl Barks and the Art of the Comic Book/jpg-pages/`. |
| *(generated)* `…/barks_fantagraphics/barks_bibliography.py` | The committed output. **Never hand-edit.** |
| *(bootstrapped)* `…/barks_fantagraphics/barks_covers.py` | The cover registry. Bootstrap-generated once with `--emit-covers`, **hand-maintained thereafter** (like `comic_book_info.py`); the report verifies it against the bibliography instead of regenerating. |

`experiments/` is excluded from ruff/ty/cspell; the generated module is excluded
from cspell only (`ignorePaths` in `cspell.config.yaml`).

## Running

```bash
cd experiments/bibliography

# Report only (preview coverage + date discrepancies, no file changes):
uv run python parse_bibliography.py

# Report + regenerate the committed module (also runs `ruff format` on it):
uv run python parse_bibliography.py --emit

# Re-bootstrap the cover registry (only for a deliberate reset — it is
# hand-maintained after the first generation):
uv run python parse_bibliography.py --emit-covers
```

Cover titles (`Titles` members since 2a7ec0f0, 2026-07-23) are left out of the
story matcher: they link to their entries through the cover registry, and
matched by keyword they would claim story and gag entries. `--emit` refuses to
write while any entry is undisposed.

The report sections: **COVERAGE** (match counts), **ISSUE HEADERS NOT IN
&lt;h2&gt;** (headers the EPUB tagged `<strong>`/`<h3>`/`<p>` instead of `<h2>` —
worth fixing in source), **NOT IN BARRIER** / **NO BARRIER ENTRY** (titles with
no counterpart — expected), **UNMATCHED** (needs an override; normally 0),
**MATCHED BY KEYWORD / ORDER ALIGNMENT** (heuristic matches to spot-check),
**DATE DISCREPANCIES** (`cbi=` is the reader's date, `bib=` is Barrier's), and
**DISPOSITIONS / UNDISPOSED** (see below).

### Dispositions (the one-to-one invariant)

Every bibliography entry must carry exactly one disposition (see
`PLAN-one-to-one.md`): `MATCHED_TITLE` (linked to a `Titles` member), `COVER`
(linked to the Phase 3 cover registry), `REPRINT` (originals carry the link),
`EXCLUDED_SECTION` (non-duck series, `EXCLUDED_SERIES` in the parser),
or `EXCLUDED_ENTRY` (individually excluded with a reason — `ENTRY_EXCLUSIONS`
in `overrides.py`, each pinned by a positional locator *plus* a guard snippet so
shifted indices are reported, not silently misapplied). Whatever remains is
listed under **UNDISPOSED** — the outstanding work queue; the end state is
`UNDISPOSED: 0`, enforced by the bijection tests in
`src/barks-fantagraphics/tests/test_barks_bibliography.py`.

`COVER` dispositions are earned by verification against `barks_covers.py`: each
in-scope cover entry is keyed by `(series, issue_number, issue_year, kind, seq)`
and must match exactly one `BarksCover` record (date, qualifier, description and
`illustrates` are compared; the registry's date stands where Barrier gives no
single one, "(Not listed.)" or two alternatives; mismatches and orphans land in
**DISPOSITION WARNINGS**). `(Illustrating "X.")` parentheticals resolve X to a `Titles` member,
with `ILLUSTRATES_OVERRIDES` in `overrides.py` covering the covers Barks drew for
other artists' interior stories (resolved to `None`).

Barrier's role marks ("art only", "script only", "art and rewriting of script")
are kept exactly as printed, in `qualifier`. Where one is missing or, on other
evidence, wrong, `ROLE_CORRECTIONS` in `overrides.py` adds `corrected_qualifier`
and `correction_note` (the evidence) beside it; `BibEntry.effective_qualifier`
gives the corrected role when there is one, else Barrier's.

A story the bibliography does not list (pinned `None` in `OVERRIDES`, or first
printed after the book) has no entry to correct. Its role goes in `UNLISTED_ROLES`
in `overrides.py`, with the evidence, and is emitted as the module's
`UNLISTED_ROLES`. `get_barks_role(title)` gives a title's role from either place.

Text fields (descriptions, notes, titles) preserve inline formatting tags
(`<em>`, `<i>`, `<strong>`, ...); structural tags are stripped. Dates are parsed
on a tag-stripped copy, so a wrapped date like `<em>(Mar. 14, 1957)</em>` still
works.

## Fixing an error in the source

1. Edit `source.xhtml` (this copy — not anything under `/tmp`).
2. Re-run without `--emit` and read the report to confirm the change took.
3. Re-run with `--emit` to rewrite the module, and check `git diff` changes only
   what you meant to.

What an edit does — and doesn't:

- It changes the **`bib=`** side of the report and the corresponding field in the
  generated module.
- It does **not** touch `comic_book_info.py` (the **`cbi=`** side). If Barrier is
  right and the reader's data is wrong, fix `comic_book_info.py` instead; if
  Barrier's book has the typo, fix `source.xhtml`.

Keep the formats the parser expects, or an entry can silently drop (the report's
COVERAGE / UNMATCHED sections are the safety net — a broken line shows up there):

- Submission date = a plain parenthetical at the end of the paragraph, e.g.
  `… <em>(Mar. 14, 1957)</em>`. Month abbreviated or full; `?` for an unknown day
  is fine (`(May 14?, 1959)`, or `(August ?, 1956)` with day -1);
  `(Date not available)` and `(Not listed.)` set `date_unavailable`; two
  alternatives, `(May 10, 1951, or Sept. 27, 1951)`, stay in `raw_date` only. A
  heading alone in its paragraph takes its description and date from the next.
  A matched entry Barrier prints with no date at all goes in `NO_DATE_GIVEN` in
  `overrides.py`.
- Issue headers must end in `- <N> pages`.
- Story lines keep the `TITLE - <pages> - description` shape.

## Caveat: overrides use positional indices

`overrides.py` pins a few titles by their **position within an issue**, e.g.
`Titles.IMMOVABLE_MISER: (Issues.US, 25, 1959, 1)` — the `1` is the 0-based
entry index printed by the report. Pure text/date edits are safe. But if you
**add or remove an entry** inside an overridden issue, the indices shift and the
override points at the wrong entry — re-check it (the report flags a mismatch).
A `None` value means "this title has no Barrier counterpart" (a recorded
finding), not an error.

## How matching works (for reference)

Issue identity is keyed on `(issue_name, issue_number)` — Barrier's cover-date
*years* often differ from `comic_book_info` by a year, so the issue **number** is
the reliable join key, not the year. Within an issue, each `ComicBookInfo` record
is matched to one entry by, in order: full-title substring → description keyword →
sole-remaining-candidate → conservative exact-date alignment → manual override.
Front covers were never matched when this was written (they were not reader
titles); since 2a7ec0f0 they are, which is what the 261 UNMATCHED rows are.

The order pass is deliberately conservative: it pairs a record to an entry only
when they are each other's *unique same-date partner*. It never guesses across a
date tie or a date discrepancy — validating the dates means we can't lean on them
to break ambiguity. Same-issue gag clusters whose pun titles appear in neither the
text nor the date therefore land in `overrides.py`, pinned by reading the
description.

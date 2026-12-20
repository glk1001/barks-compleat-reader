#!/usr/bin/env python
# ruff: noqa: T201

"""Generate statistics PNG images for the Barks Reader Statistics screen.

Usage:
    uv run scripts/generate_stats_images.py --output-dir <path>

Optional:
    --indexes-dir <path>   Path to the Barks Reader indexes directory, required
                           only for the most-frequent-words table.

The script writes eight PNG files to the output directory:
    stories_per_year.png, pages_per_year.png, payments_per_year.png,
    payment_rate.png, stories_per_series.png, top_characters.png,
    top_locations.png, most_frequent.png (the Word Statistics menu's table)

and ``chart-data.json`` beside them: the numbers each chart was drawn from. The
numbers come from ``barks_reader.core.statistics_series``, where the unit tests
check them; the corpus validator recomputes them against the JSON, so a data edit
without a rerun of this script is reported as a stale chart. This file only draws.

The seven charts are one set for every theme: coin gold and newsprint cream, which
each theme has, on the neutral ground the screen paints around them
(``CHART_GROUND``). Each says what it shows in a line under its title, marks its
peak, and the per-year ones carry the few events of ``EVENTS``. The four per-year
charts share one span of years, so a year stays put from one tab to the next and a
year with no figure shows as a gap. The word table is drawn as it was.
"""

from __future__ import annotations

# The plotting library's own names.
# cspell:ignore addfont LINETO CLOSEPOLY fontfamily linespacing fontproperties labelsize
# cspell:ignore labelfontfamily xlim ylim nbins axvspan capstyle joinstyle
import json
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path  # noqa: TC003  (typer resolves annotations at runtime)
from typing import TYPE_CHECKING, Annotated, Final

# -- matplotlib must be imported before any barks_fantagraphics module that
# might trigger a Kivy import (there are none, but be safe). ----------------
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import typer
from barks_fantagraphics.comics_consts import CARL_BARKS_FONT_FILE, FONT_DIR
from comic_utils.cpi_calculator import get_latest_year
from matplotlib import font_manager, ticker
from matplotlib.colors import to_hex
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
from matplotlib.transforms import Bbox

mpl.use("Agg")  # headless backend - no display required

from barks_reader.core.reader_palette import MASTHEAD
from barks_reader.core.statistics_series import (
    CHART_DATA_FILE,
    CHART_FILES,
    CHART_GROUND,
    MOST_FREQUENT_FILE,
    Series,
    all_series,
    dump_series,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

# -- Constants ---------------------------------------------------------------
FIG_WIDTH = 14.0
FIG_HEIGHT = 9.0
CHART_DPI = 150  # 2100 x 1350: the screen scales it down, and a television does not blur it
DPI = 100  # the word table's

# The charts' few colours. Text is cream or muted, never the gold of the marks.
GROUND: Final = to_hex(CHART_GROUND[:3])
GOLD: Final = to_hex(MASTHEAD.focus_ring[:3])  # coin gold: every theme's focus ring
CREAM: Final = to_hex(MASTHEAD.text_secondary[:3])  # newsprint cream
ACCENT: Final = "#D9523F"  # Scrooge-coat red, lifted to read on the dark ground: a peak
MUTED: Final = "#A39A86"  # axis figures and leader lines
GRID: Final = "#2C2C2C"

# The app's own faces: the hand-lettered one for a chart's title, Open Sans for the rest.
for _font_file in ("OpenSans-Regular.ttf", "OpenSans-SemiBold.ttf"):
    font_manager.fontManager.addfont(str(FONT_DIR / _font_file))
TEXT_FONT: Final = "Open Sans"
SEMIBOLD: Final = 600
TITLE_FONT_SIZE = 40
SUBTITLE_FONT_SIZE = 17
AXIS_FONT_SIZE = 15
NOTE_FONT_SIZE = 14
VALUE_FONT_SIZE = 17
ROW_LABEL_FONT_SIZE = 19
ROW_VALUE_FONT_SIZE = 18

# The page, in fractions of the figure: a margin, the title, the line under it, the plot.
MARGIN_LEFT = 0.06
MARGIN_RIGHT = 0.04
TITLE_Y = 0.925
SUBTITLE_Y = 0.855
PLOT_TOP = 0.79
YEAR_PLOT_BOTTOM = 0.09
ROW_PLOT_BOTTOM = 0.05

COLUMN_WIDTH = 0.72  # of a year
ROW_HEIGHT = 0.56  # of a row
ROUND_END_PT = 4.0  # the radius of a bar's far end, in points
YEAR_TICK_STEP = 5
HEADROOM = 1.22  # the plot's height over its tallest mark: room for the notes above
ROW_LABEL_GAP_PT = 10.0
ROW_VALUE_GAP_PT = 8.0


@dataclass(frozen=True, slots=True)
class Event:
    """A year worth a note on the per-year charts, and the note."""

    year: int
    note: str


# The notes are the charts' only prose, so they are few: what a reader needs to make
# sense of the shape. Scrooge's year is his first story's (the "first Uncle Scrooge
# appearance" tag); every story after 1966 was a script for another artist to draw,
# and all but one from 1969 on were for the Junior Woodchucks' own comic.
EVENTS: Final = (Event(1947, "Scrooge arrives"), Event(1966, "Barks retires"))
SCRIPT_YEARS: Final = (1969, 1973)
SCRIPT_YEARS_NOTE: Final = "mostly Junior\nWoodchucks scripts"
EVENT_CLEARANCE_YEARS = 2  # a note is about this many years wide each side of its own

# --- Word Stats Pixel Configuration ---
# Adjusted widths: Make Count slightly wider for the gray background to look good
WORD_STATS_WORD_COL_PX = 100
WORD_STATS_COUNT_COL_PX = 80
WORD_STATS_ROW_HEIGHT_PX = 30
WORD_STATS_HEADER_HEIGHT_PX = 40
WORD_STATS_TITLE_HEIGHT_PX = 30  # Estimated height of the title (used for axes positioning)
WORD_STATS_TITLE_FONT_SIZE = 12
WORD_STATS_TITLE_TABLE_GAP_PX = 0  # Gap between title bottom and top of table
WORD_STATS_TOP_MARGIN_PX = 0  # Whitespace above the title in the saved image
WORD_STATS_MARGIN_PX = 20  # Whitespace left, right, and below the table in the saved image

WORD_STATS_TOP_N_ITEMS = 80


# -- Helpers: pure, so the unit tests reach them -------------------------------


def consecutive_runs(years: Sequence[int]) -> list[list[int]]:
    """Split ascending years into runs with no year missing, as lists of indexes.

    A line drawn through a run joins only years that follow one another: the pay
    rate once ran straight from 1966 to 1969, a steady fall through two years the
    ledger has no amount for.

    Args:
        years: The years, ascending.

    Returns:
        The indexes of ``years``, a list for each unbroken run.

    """
    runs: list[list[int]] = []
    for index, year in enumerate(years):
        if runs and year == years[index - 1] + 1:
            runs[-1].append(index)
        else:
            runs.append([index])
    return runs


def year_list(years: Sequence[int]) -> str:
    """Write years as a list in a sentence: "1967, 1968, 1972 or 1973".

    Args:
        years: The years to name.

    Returns:
        The years joined by commas, the last by "or"; nothing for no years.

    """
    names = [str(year) for year in years]
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} or {names[-1]}"


def years_without(series: Series, span: tuple[int, int]) -> list[int]:
    """Return the years of `span` (both ends included) that `series` has no value for."""
    return [year for year in range(span[0], span[1] + 1) if year not in series.labels]


def round_ended_bar(
    low: float, high: float, tip: float, radius_across: float, radius_along: float
) -> np.ndarray:
    """Outline a column standing on zero whose top corners are rounded.

    A bar shorter than the radius keeps its corners in proportion, so a count of one
    is a low dome and never taller than its value.

    Args:
        low: The column's left side.
        high: Its right side.
        tip: Its height.
        radius_across: The corner's radius in the units the sides are in.
        radius_along: The corner's radius in the units of the height.

    Returns:
        Nine (across, along) points: lines up to and between the corners, a
        quadratic curve round each (see ``_ROUND_ENDED_CODES``).

    """
    fit = min(1.0, tip / radius_along, (high - low) / (2 * radius_across))
    across, along = radius_across * fit, radius_along * fit
    return np.array(
        [
            (low, 0.0),
            (low, tip - along),
            (low, tip),
            (low + across, tip),
            (high - across, tip),
            (high, tip),
            (high, tip - along),
            (high, 0.0),
            (low, 0.0),
        ]
    )


_ROUND_ENDED_CODES: Final = [
    MplPath.MOVETO,
    MplPath.LINETO,
    MplPath.CURVE3,
    MplPath.CURVE3,
    MplPath.LINETO,
    MplPath.CURVE3,
    MplPath.CURVE3,
    MplPath.LINETO,
    MplPath.CLOSEPOLY,
]


def peak_of(series: Series) -> tuple[int | str, int | float]:
    """Return the label and value of the series' largest value, the first if several."""
    value = max(series.values)
    return series.labels[series.values.index(value)], value


# -- Helpers: drawing ----------------------------------------------------------


def _save(fig: plt.Figure, output_dir: Path, filename: str) -> None:
    path = output_dir / filename
    fig.savefig(path, dpi=CHART_DPI, facecolor=GROUND)
    plt.close(fig)
    print(f"  Wrote {path}")


def _text(
    ax: plt.Axes,
    x: float,
    y: float,
    text: str,
    size: float,
    *,
    ha: str = "center",
    va: str = "bottom",
    weight: int | str = "normal",
    transform: object = None,
) -> None:
    """Write a note or a value on the plot, in cream."""
    ax.text(
        x,
        y,
        text,
        fontsize=size,
        fontfamily=TEXT_FONT,
        fontweight=weight,
        color=CREAM,
        ha=ha,
        va=va,
        linespacing=1.25,
        transform=transform or ax.transData,
        zorder=5,
    )


def _figure(title: str, subtitle: str, bottom: float) -> tuple[plt.Figure, plt.Axes]:
    """Make the page every chart shares: the ground, the title, the line under it, the plot."""
    fig = plt.figure(figsize=(FIG_WIDTH, FIG_HEIGHT), dpi=CHART_DPI, facecolor=GROUND)
    ax = fig.add_axes(
        (MARGIN_LEFT, bottom, 1 - MARGIN_LEFT - MARGIN_RIGHT, PLOT_TOP - bottom),
        facecolor=GROUND,
    )
    fig.text(
        MARGIN_LEFT,
        TITLE_Y,
        title,
        fontproperties=font_manager.FontProperties(fname=str(CARL_BARKS_FONT_FILE)),
        fontsize=TITLE_FONT_SIZE,
        color=GOLD,
        va="center",
    )
    fig.text(
        MARGIN_LEFT,
        SUBTITLE_Y,
        subtitle,
        fontsize=SUBTITLE_FONT_SIZE,
        fontfamily=TEXT_FONT,
        color=CREAM,
        va="center",
    )
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=AXIS_FONT_SIZE, length=0, labelfontfamily=TEXT_FONT)
    return fig, ax


def _points(ax: plt.Axes, points: float) -> tuple[float, float]:
    """Give a length in points as data units across and up the plot, as it now stands."""
    box = ax.get_window_extent()
    pixels = points * ax.figure.dpi / 72
    x_low, x_high = ax.get_xlim()
    y_low, y_high = ax.get_ylim()
    return pixels * abs(x_high - x_low) / box.width, pixels * abs(y_high - y_low) / box.height


def _bar(ax: plt.Axes, outline: np.ndarray, color: str) -> None:
    ax.add_patch(PathPatch(MplPath(outline, _ROUND_ENDED_CODES), fc=color, ec="none", zorder=3))


# The figures up the side of a per-year chart. A year's pay is in thousands, so the
# widest figure is "$200K" and stays inside the page's margin.
COUNTS: Final = ticker.StrMethodFormatter("{x:,.0f}")
DOLLARS: Final = ticker.StrMethodFormatter("${x:,.0f}")
THOUSANDS_OF_DOLLARS: Final = ticker.FuncFormatter(
    lambda amount, _position: f"${amount / 1000:,.0f}K" if amount else "$0"
)


def _year_figure(
    title: str, subtitle: str, span: tuple[int, int], top: float, y_format: ticker.Formatter
) -> tuple[plt.Figure, plt.Axes]:
    """Make a per-year chart's page: the shared span of years and a light grid."""
    fig, ax = _figure(title, subtitle, YEAR_PLOT_BOTTOM)
    ax.set_xlim(span[0] - 0.8, span[1] + 0.8)
    ax.set_ylim(0, top * HEADROOM)
    ax.set_xticks([y for y in range(span[0], span[1] + 1) if y % YEAR_TICK_STEP == 0])
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=6, integer=True))
    ax.yaxis.set_major_formatter(y_format)
    ax.yaxis.grid(visible=True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    return fig, ax


def _mark_events(ax: plt.Axes, series: Series) -> None:
    """Note the events over their years and shade the years of scripts.

    A note sits clear of every mark within its own width, a leader down to its year.
    """
    top = ax.get_ylim()[1]
    values = dict(zip(series.labels, series.values, strict=True))
    for event in EVENTS:
        if event.year not in values:
            continue
        near = [
            values[year]
            for year in range(
                event.year - EVENT_CLEARANCE_YEARS, event.year + EVENT_CLEARANCE_YEARS + 1
            )
            if year in values
        ]
        note_y = max(near) + 0.045 * top
        ax.plot(
            [event.year, event.year],
            [values[event.year] + 0.02 * top, note_y - 0.012 * top],
            color=MUTED,
            linewidth=1,
            zorder=2,
        )
        _text(ax, event.year, note_y, f"{event.year}\n{event.note}", NOTE_FONT_SIZE)

    first, last = SCRIPT_YEARS
    ax.axvspan(first - 0.5, last + 0.5, color=GOLD, alpha=0.07, linewidth=0, zorder=1)
    _text(
        ax,
        (first + last) / 2,
        0.97,
        f"{first} to {last}\n{SCRIPT_YEARS_NOTE}",
        NOTE_FONT_SIZE,
        va="top",
        transform=ax.get_xaxis_transform(),
    )


def _columns_per_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    title: str,
    subtitle: str,
    *,
    y_format: ticker.Formatter = COUNTS,
    peak_format: str = "{:,.0f}",
) -> None:
    """Draw a column a year, the tallest in the accent colour with its value over it."""
    peak_year, peak = peak_of(series)
    fig, ax = _year_figure(title, subtitle, span, peak, y_format)
    radius_x, radius_y = _points(ax, ROUND_END_PT)
    for year, value in zip(series.labels, series.values, strict=True):
        outline = round_ended_bar(
            int(year) - COLUMN_WIDTH / 2, int(year) + COLUMN_WIDTH / 2, value, radius_x, radius_y
        )
        _bar(ax, outline, ACCENT if year == peak_year else GOLD)
    _text(
        ax,
        int(peak_year),
        peak + _points(ax, 6)[1],
        peak_format.format(peak),
        VALUE_FONT_SIZE,
        weight=SEMIBOLD,
    )
    _mark_events(ax, series)
    _save(fig, output_dir, CHART_FILES[series.name])


def _missing_amounts(series: Series, span: tuple[int, int]) -> str:
    missing = years_without(series, span)
    return f" No amount is recorded for {year_list(missing)}." if missing else ""


# -- Chart plotters: each draws one Series into its PNG --------------------


def plot_stories_per_year(series: Series, output_dir: Path, span: tuple[int, int]) -> None:
    """Columns: the stories Barks submitted each year."""
    peak_year, peak = peak_of(series)
    subtitle = (
        f"{series.total:,} stories, by the year Barks submitted each; {peak} of them in {peak_year}"
    )
    _columns_per_year(series, output_dir, span, "Stories per Year", subtitle)


def plot_pages_per_year(series: Series, output_dir: Path, span: tuple[int, int]) -> None:
    """Columns: the stories' pages each year, from the payment ledger."""
    peak_year, peak = peak_of(series)
    subtitle = (
        f"{series.total:,} pages, by the year each story was accepted;"
        f" {peak} of them in {peak_year}"
    )
    _columns_per_year(series, output_dir, span, "Pages per Year", subtitle)


def plot_payments_per_year(series: Series, output_dir: Path, span: tuple[int, int]) -> None:
    """Columns: what Barks was paid each year, in the latest CPI year's dollars."""
    subtitle = (
        f"${series.total:,.0f} in all, in {get_latest_year()} dollars."
        f"{_missing_amounts(series, span)}"
    )
    _columns_per_year(
        series,
        output_dir,
        span,
        "Paid per Year",
        subtitle,
        y_format=THOUSANDS_OF_DOLLARS,
        peak_format="${:,.0f}",
    )


def plot_payment_rate(series: Series, output_dir: Path, span: tuple[int, int]) -> None:
    """Line: the pay per page each year, broken where a year has no amount."""
    peak_year, peak = peak_of(series)
    subtitle = f"In {get_latest_year()} dollars.{_missing_amounts(series, span)}"
    fig, ax = _year_figure("Pay per Page", subtitle, span, peak, DOLLARS)
    years = [int(year) for year in series.labels]
    for run in consecutive_runs(years):
        xs = [years[i] for i in run]
        ys = [series.values[i] for i in run]
        ax.fill_between(xs, ys, color=GOLD, alpha=0.10, linewidth=0, zorder=2)
        ax.plot(
            xs,
            ys,
            color=GOLD,
            linewidth=2.5,
            solid_capstyle="round",
            solid_joinstyle="round",
            marker="o" if len(run) == 1 else None,
            zorder=3,
        )
    gap = _points(ax, 9)[1]
    for year, value in ((int(peak_year), peak), (years[-1], series.values[-1])):
        ax.plot([year], [value], "o", ms=9, color=GOLD, mec=GROUND, mew=2, zorder=4)
        _text(ax, year, value + gap, f"${value:,.0f}", VALUE_FONT_SIZE, weight=SEMIBOLD)
    _mark_events(ax, series)
    _save(fig, output_dir, CHART_FILES[series.name])


def _rows(series: Series, output_dir: Path, title: str, subtitle: str) -> None:
    """Draw a row for each label, largest first: its name, its bar, its value at the tip."""
    fig, ax = _figure(title, subtitle, ROW_PLOT_BOTTOM)
    count = len(series.labels)
    ax.set_ylim(count - 0.5, -0.5)
    ax.set_xlim(0, max(series.values) * 1.08)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_yticks(range(count))
    ax.set_yticklabels(
        [str(label) for label in series.labels],
        fontsize=ROW_LABEL_FONT_SIZE,
        fontfamily=TEXT_FONT,
        color=CREAM,
    )
    ax.tick_params(axis="y", pad=ROW_LABEL_GAP_PT)

    # The names are as wide as they are: the bars start where the longest ends.
    fig.canvas.draw()
    widest = max(label.get_window_extent().width for label in ax.get_yticklabels())
    gap = ROW_LABEL_GAP_PT * fig.dpi / 72
    left = MARGIN_LEFT + (widest + gap) / fig.bbox.width
    ax.set_position((left, ROW_PLOT_BOTTOM, 1 - MARGIN_RIGHT - left, PLOT_TOP - ROW_PLOT_BOTTOM))

    radius_x, radius_y = _points(ax, ROUND_END_PT)
    value_gap = _points(ax, ROW_VALUE_GAP_PT)[0]
    for row, value in enumerate(series.values):
        outline = round_ended_bar(
            row - ROW_HEIGHT / 2, row + ROW_HEIGHT / 2, value, radius_y, radius_x
        )
        _bar(ax, outline[:, ::-1], GOLD)
        _text(
            ax,
            value + value_gap,
            row,
            f"{value:,}",
            ROW_VALUE_FONT_SIZE,
            ha="left",
            va="center",
            weight=SEMIBOLD,
        )
    _save(fig, output_dir, CHART_FILES[series.name])


def plot_stories_per_series(series: Series, output_dir: Path, _span: tuple[int, int]) -> None:
    """Rows: the titles in each Fantagraphics series."""
    subtitle = "The titles in each Fantagraphics series, covers and one-pagers among them"
    _rows(series, output_dir, "Titles per Series", subtitle)


def plot_top_characters(series: Series, output_dir: Path, _span: tuple[int, int]) -> None:
    """Rows: the characters tagged in the most stories."""
    subtitle = "The stories each appears in, leaving out Donald, Scrooge and the nephews"
    _rows(series, output_dir, "The Supporting Cast", subtitle)


def plot_top_locations(series: Series, output_dir: Path, _span: tuple[int, int]) -> None:
    """Rows: the places the most stories are set in, each with those within it."""
    subtitle = "The stories set in each place, counting those set in the places within it"
    _rows(series, output_dir, "Where the Stories Go", subtitle)


PLOTTERS: dict[str, Callable[[Series, Path, tuple[int, int]], None]] = {
    "stories_per_year": plot_stories_per_year,
    "pages_per_year": plot_pages_per_year,
    "payments_per_year": plot_payments_per_year,
    "payment_rate": plot_payment_rate,
    "stories_per_series": plot_stories_per_series,
    "top_characters": plot_top_characters,
    "top_locations": plot_top_locations,
}
assert PLOTTERS.keys() == CHART_FILES.keys()


def year_span(series: Sequence[Series]) -> tuple[int, int]:
    """Return the first and last year any per-year series has a value for.

    Args:
        series: Every chart's series; those labelled by name are passed over.

    Returns:
        The earliest and the latest year.

    """
    years = [label for chart in series for label in chart.labels if isinstance(label, int)]
    return min(years), max(years)


def gen_word_statistics(output_dir: Path, indexes_dir: Path | None) -> None:  # noqa: PLR0915
    """Table image: top words from the search engine term list.

    Args:
        output_dir: Directory to write the output PNG.
        indexes_dir: Path to the Barks Reader Indexes directory that contains
                     ``most-common-terms.json``. If None this chart is skipped.

    """
    # --- LOAD DATA ---
    if indexes_dir is None:
        return
    most_common_terms_file = indexes_dir / "most-common-unstemmed-terms.json"
    if not most_common_terms_file.is_file():
        return
    terms: list[tuple[str, int]] = json.loads(most_common_terms_file.read_text())

    top = terms[:WORD_STATS_TOP_N_ITEMS]
    if not top:
        return

    # --- 3. PREPARE COLUMNS ---
    n = len(top)
    chunk_size = (n + 3) // 4

    s1 = top[0:chunk_size]
    s2 = top[chunk_size : chunk_size * 2]
    s3 = top[chunk_size * 2 : chunk_size * 3]
    s4 = top[chunk_size * 3 :]

    table_data = []
    for c1, c2, c3, c4 in zip_longest(s1, s2, s3, s4, fillvalue=("", "")):
        table_data.append([c1[0], c1[1], c2[0], c2[1], c3[0], c3[1], c4[0], c4[1]])

    col_labels = ["Word", "Count", "Word", "Count", "Word", "Count", "Word", "Count"]

    # --- 4. CALCULATE EXACT DIMENSIONS ---
    total_width_px = (WORD_STATS_WORD_COL_PX + WORD_STATS_COUNT_COL_PX) * 4

    # Figure height only needs to be large enough to hold the content; the actual
    # saved image dimensions are determined by measuring rendered bboxes (section 9).
    total_height_px = (
        WORD_STATS_TITLE_HEIGHT_PX
        + WORD_STATS_TITLE_TABLE_GAP_PX
        + WORD_STATS_HEADER_HEIGHT_PX
        + (len(table_data) * WORD_STATS_ROW_HEIGHT_PX)
    )

    fig_width_inch = total_width_px / DPI
    fig_height_inch = total_height_px / DPI

    rel_w_word = WORD_STATS_WORD_COL_PX / total_width_px
    rel_w_count = WORD_STATS_COUNT_COL_PX / total_width_px
    column_widths = [rel_w_word, rel_w_count] * 4

    # --- SETUP PLOT ---
    fig, ax = plt.subplots(figsize=(fig_width_inch, fig_height_inch), dpi=DPI)
    ax.axis("off")
    fig.set_facecolor("white")

    # --- POSITIONING ---

    # Title sits at the figure top; WORD_STATS_TOP_MARGIN_PX is applied only when computing the
    # saved-image bbox (section 9) and does not affect the table position.
    title_y_pos = 1.0

    # Axes starts below the title text + gap; WORD_STATS_TOP_MARGIN_PX is intentionally excluded
    # so that TITLE_TABLE_GAP_PX is the sole control for that spacing.
    header_start_px = WORD_STATS_TITLE_HEIGHT_PX + WORD_STATS_TITLE_TABLE_GAP_PX
    axes_top_pos = 1.0 - (header_start_px / total_height_px)

    # Manually constrain the Axes to the bottom section
    plt.subplots_adjust(left=0, right=1, bottom=0, top=axes_top_pos)

    # --- CONTENT ---

    # Title (Anchor to top); save reference for bbox measurement below.
    title_text = fig.text(
        x=0.5,
        y=title_y_pos,
        s="Most Frequently Used Barksian Words",
        fontsize=WORD_STATS_TITLE_FONT_SIZE,
        fontweight="bold",
        ha="center",
        va="top",  # Text grows downwards from the y-point
    )

    # Table (Anchor to the top of the Axes area we defined)
    # noinspection PyArgumentList
    tbl = ax.table(
        cellText=table_data,
        colLabels=col_labels,
        loc="upper center",
        cellLoc="left",
        colWidths=column_widths,
    )

    # --- 8. STYLING ---
    tbl.auto_set_font_size(value=False)
    tbl.set_fontsize(8)
    tbl.scale(1, 1.2)

    # Style Header
    for col_idx in range(8):
        cell = tbl[0, col_idx]
        cell.set_facecolor("#4477AA")
        cell.set_text_props(color="white", fontweight="bold")
        cell.set_edgecolor("white")
        cell.set_linewidth(1)

    # Style Rows
    for row_idx in range(1, len(table_data) + 1):
        for col_idx in range(8):
            cell = tbl[row_idx, col_idx]
            if col_idx % 2 != 0:
                cell.set_facecolor("#EAEAEA")
                cell.set_text_props(ha="center")
            else:
                cell.set_facecolor("white")
                cell.set_text_props(ha="left", fontweight="bold")
            cell.set_edgecolor("#cccccc")

    # --- SAVE ---
    # bbox_inches='tight' does not reliably detect ax.table() extents (the axes extent
    # is used instead of the table cells). Measure the actual rendered positions directly.
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()  # ty:ignore[missing-attribute]

    tbl_px = tbl.get_window_extent(renderer=renderer)
    title_px = title_text.get_window_extent(renderer=renderer)

    # Union bounding box of title + table in display pixels (origin = figure bottom-left).
    # Apply margins independently: WORD_STATS_TOP_MARGIN_PX above the title, WORD_STATS_MARGIN_PX on
    # the other three sides.  TITLE_TABLE_GAP_PX controls the gap between them (via
    # axes positioning in section 6) and is not involved here.
    x0 = min(tbl_px.x0, title_px.x0)
    y0 = min(tbl_px.y0, title_px.y0)
    x1 = max(tbl_px.x1, title_px.x1)
    y1 = max(tbl_px.y1, title_px.y1)

    m = WORD_STATS_MARGIN_PX
    bbox_inch = Bbox(
        [
            [(x0 - m) / DPI, (y0 - m) / DPI],
            [(x1 + m) / DPI, (y1 + WORD_STATS_TOP_MARGIN_PX) / DPI],
        ]
    )

    path = output_dir / MOST_FREQUENT_FILE
    fig.savefig(path, dpi=DPI, bbox_inches=bbox_inch, facecolor="white")
    plt.close(fig)
    print(f"  Wrote {path}")


# -- CLI entry point ---------------------------------------------------------


def main(
    output_dir: Annotated[
        Path,
        typer.Option(help="Directory to write the PNG files (will be created if absent)."),
    ],
    indexes_dir: Annotated[
        Path | None,
        typer.Option(
            help=(
                "Path to the Barks Reader Indexes directory containing"
                " cleaned-unstemmed-terms.json. Required only for the Word Statistics chart."
            )
        ),
    ] = None,
) -> None:
    """Generate pre-rendered statistics PNG images for the Barks Reader."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    output_dir = output_dir.expanduser()
    indexes_dir = indexes_dir.expanduser() if indexes_dir is not None else None
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Generating statistics PNGs in: {output_dir}")

    series = all_series()
    span = year_span(series)
    for chart in series:
        PLOTTERS[chart.name](chart, output_dir, span)
    sidecar = output_dir / CHART_DATA_FILE
    sidecar.write_text(dump_series(series) + "\n", encoding="utf-8")
    print(f"  Wrote {sidecar}")

    gen_word_statistics(output_dir, indexes_dir)

    print("Done.")


if __name__ == "__main__":
    typer.run(main)

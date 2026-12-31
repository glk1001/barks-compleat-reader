#!/usr/bin/env python
# ruff: noqa: T201

"""Generate the PNG images of the Barks Reader's Statistics screen.

Usage:
    uv run scripts/generate_stats_images.py --output-dir <path> --indexes-dir <path>

``--indexes-dir`` is the Barks Reader's Indexes folder: the speech charts and the word
clouds are made from the speech groups of the search index in it, which must store
each group's type (an index built before 2026-12-22 does not, and is refused).

The script writes to the output directory:
    the nine corpus charts (stories_per_year.png, pages_per_year.png,
    payments_per_year.png, payment_rate.png, payment_rate_then.png,
    stories_per_series.png, top_characters.png, cast_by_year.png, top_locations.png);
    the eight speech charts (talk_by_year.png, words_by_speaker.png,
    thought_by_year.png, thought_by_speaker.png, dialogue_and_thought_by_year.png,
    words_per_page.png, words_per_balloon.png, talkiest_stories.png);
    the two circulation charts (copies_an_issue.png,
    copies_after_the_price_rise.png);
    a word cloud for each voice, one for the sound effects, one for the signs, one for
    the slang, two for the slang of some years, one for the exclamations, one for the
    made-up words and one for each era the index has a story of (cloud_donald.png,
    cloud_sound_effects.png, cloud_slang.png, cloud_1942-46.png and so on);
    and each of those again in the shape of a page (stories_per_year-page.png)

and ``chart-data.json`` beside them: the numbers each chart was drawn from. The
numbers come from ``barks_reader.core.statistics_series`` and
``barks_reader.core.speech_statistics``, where the unit tests check them; the corpus
validator recomputes them against the JSON, so a data edit or an index rebuild
without a rerun of this script is reported as a stale chart. A cloud's weights are
from ``word_cloud_weights.py``, beside this file. This file only draws.

The charts and the clouds are one set for every theme: coin gold and newsprint cream,
which each theme has, on a midnight blue. The blue is ``CHART_GROUND`` at a sheet's
sides, where the screen paints on round it, and lighter toward its middle
(``sheet_ground``). Each says what it shows in a line under its title, a chart marks
its peak, and the per-year ones carry the few events of ``EVENTS``. The per-year
charts share one span of years, so a year stays put from one tab to the next and a
year with no figure shows as a gap. A cloud is lettered in the hand-lettered face.

Each chart and cloud is drawn in two shapes (``WIDE`` and ``PAGE``): wide for the panel under
the tree, and page-shaped for the right-hand page of the two-page spread, where a
wide chart filled two fifths of the page and its type was small. A ``Shape`` holds
what differs: the size, where the parts sit, the type sizes, and whether a row's
name is beside its bar or over it. Notes and the line under the title are fitted to
the width they have, by measuring them, so one drawing routine serves both.
"""

from __future__ import annotations

# The plotting library's own names.
# cspell:ignore addfont LINETO CLOSEPOLY fontfamily linespacing fontproperties labelsize
# cspell:ignore labelfontfamily xlim ylim nbins axvspan capstyle joinstyle imshow
# cspell:ignore figimage rint labelcolor axvline xycoords xytext textcoords
import math
import random
from calendar import month_name
from collections import Counter
from dataclasses import dataclass, field
from functools import partial
from itertools import pairwise
from pathlib import Path  # noqa: TC003  (typer resolves annotations at runtime)
from typing import TYPE_CHECKING, Annotated, Final

# -- matplotlib must be imported before any barks_fantagraphics module that
# might trigger a Kivy import (there are none, but be safe). ----------------
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import typer
from barks_fantagraphics.comics_consts import CARL_BARKS_FONT_FILE, FONT_DIR
from barks_fantagraphics.whoosh_search_engine import SearchEngine
from comic_utils.cpi_calculator import get_latest_year
from matplotlib import font_manager, ticker
from matplotlib.colors import to_hex, to_rgb
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MplPath
from wordcloud import WordCloud

mpl.use("Agg")  # headless backend - no display required

from barks_reader.core.circulation_statistics import (
    CIRCULATION_CHART_FILES,
    CIRCULATION_CHARTS,
    CIRCULATION_SPANS,
    DONALD_DUCK_PRINTED,
    PAGE_CIRCULATION_CHART_FILES,
    PRICE_RISE,
    SOURCES,
    UNCLE_SCROOGE_PRINTED,
    UNCLE_SCROOGE_SOLD,
    WDCS_PRINTED,
    WDCS_SOLD,
    Figure,
    Line,
    circulation_series,
)
from barks_reader.core.corpus_stats import get_stories
from barks_reader.core.reader_palette import MASTHEAD
from barks_reader.core.speech_statistics import (
    ALL_THREE,
    DIALOGUE_WORDS,
    DONALD,
    ERAS,
    EXCLAMATIONS_KEY,
    EXCLAMATIONS_LABEL,
    GYRO,
    MADE_UP_WORDS_KEY,
    MADE_UP_WORDS_LABEL,
    MIN_STORY_PAGES,
    MIN_THOUGHT_WORDS,
    NEPHEWS,
    PAGE_SPEECH_CHART_FILES,
    SCROOGE,
    SIGNS_KEY,
    SIGNS_LABEL,
    SLANG_ERAS,
    SLANG_KEY,
    SLANG_LABEL,
    SOUND_EFFECTS_KEY,
    SPEECH_CHART_FILES,
    THOUGHT_WORDS,
    VOICES,
    Bubble,
    bubbles_from_stored_fields,
    charted_years,
    cloud_file,
    signs,
    slang_era_key,
    sound_effects,
    speech_series,
    spoken_words_in_all,
    stories_not_indexed,
    thought_words_in_all,
    years_left_out,
)
from barks_reader.core.statistics_series import (
    ART_ONLY,
    CHART_DATA_FILE,
    CHART_FILES,
    CHART_GROUND,
    MIN_RATE_PAGES,
    ONE_PAGE,
    PAGE_CHART_FILES,
    ROLES,
    SCRIPT_AND_ART,
    SCRIPT_ONLY,
    Part,
    Series,
    all_series,
    dump_series,
    locations_tied_with_the_last,
    num_stories_away,
    num_stories_with_pay,
    page_chart_file,
    years_partly_paid,
)
from slang_words import (
    EXCLAMATIONS_SECTION,
    MADE_UP_SECTION,
    SLANG_SECTION,
    WordList,
    read_slang_words,
)
from word_cloud_weights import (
    MAX_CLOUD_WORDS,
    balloon_counts,
    era_cloud,
    sign_counts,
    slang_era_cloud,
    sound_effect_counts,
    story_counts,
    voice_cloud,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

# -- Constants ---------------------------------------------------------------
CHART_DPI = 150  # the screen scales a chart down, and a television does not blur it

# The charts' few colours. Words are in the cream, the axis grey or the muted one,
# never a mark's colour. The three marks hold apart for colour-blind readers and
# stand off the ground by 3 to 1 or more, at the sheet's sides and in its middle
# (checked with a palette validator); the gold is lighter than its band allows, and
# is kept: it is the app's own, and the part it marks is the main one. The cream is
# 10 to 1 or more on the ground and the axis figures 8.
GROUND: Final = to_hex(CHART_GROUND[:3])  # the sheet's sides: midnight blue
GLOW: Final = "#1C2F52"  # its middle, a little lighter
GOLD: Final = to_hex(MASTHEAD.focus_ring[:3])  # coin gold: every theme's focus ring
TEXT: Final = to_hex(MASTHEAD.text_secondary[:3])  # newsprint cream
ACCENT: Final = "#D9523F"  # Scrooge-coat red, lifted to read on the dark ground
BLUE: Final = "#6C9BD9"  # a sailor-suit blue, lifted likewise
# A line of its own for Gyro, where he is charted beside Donald and Scrooge: it holds
# apart from their blue and red for colour-blind readers (the same validator), and
# like the gold is lighter than its band allows. It holds apart from the gold too, by
# less: the one-pagers of a year have it, and the copies sold of Walt Disney's Comics.
GREEN: Final = "#8BC34A"
PALE_RED: Final = "#F2B5AA"  # a tint of the red, for a second measure of the red's title
AXIS: Final = "#C4C8CE"  # the figures along a chart's axes: light grey, and semibold
MUTED: Final = "#A39A86"  # the axis line and the leader lines
GRID: Final = "#2B4068"

# The app's own faces: the hand-lettered one for a chart's title, Open Sans for the rest.
for _font_file in ("OpenSans-Regular.ttf", "OpenSans-SemiBold.ttf"):
    font_manager.fontManager.addfont(str(FONT_DIR / _font_file))
TEXT_FONT: Final = "Open Sans"
SEMIBOLD: Final = 600
LINE_SPACING = 1.25


@dataclass(frozen=True, slots=True)
class Shape:
    """The sheet a chart is drawn on: its size, where its parts sit, its type sizes.

    Lengths are inches; places are fractions of the sheet, from its bottom left; type
    is in points. A page-shaped sheet is narrower, so on screen its type is larger at
    the same size in points, and it is set a little smaller.
    """

    name: str
    files: dict[str, str] = field(repr=False)  # series name -> the PNG of this shape
    width: float
    height: float
    margin_left: float
    margin_right: float
    cloud_margin: float  # a cloud's margin on both sides: it has the sheet's width, nearly
    title_y: float  # the title's middle
    subtitle_top: float
    plot_top: float
    year_plot_bottom: float
    row_plot_bottom: float
    title_size: float
    subtitle_size: float
    axis_size: float
    note_size: float
    value_size: float
    row_name_size: float
    row_value_size: float
    names_over_rows: bool  # a row's name over its bar, not beside it: the bars get the width

    @property
    def plot_width(self) -> float:
        """Return the width between the margins, as a fraction of the sheet."""
        return 1 - self.margin_left - self.margin_right


WIDE: Final = Shape(
    name="wide",
    files={**CHART_FILES, **SPEECH_CHART_FILES, **CIRCULATION_CHART_FILES},
    width=14.0,
    height=9.0,
    margin_left=0.06,
    margin_right=0.04,
    cloud_margin=0.045,
    title_y=0.925,
    subtitle_top=0.875,
    plot_top=0.79,
    year_plot_bottom=0.09,
    row_plot_bottom=0.05,
    title_size=40,
    subtitle_size=17,
    axis_size=15,
    note_size=14,
    value_size=17,
    row_name_size=19,
    row_value_size=18,
    names_over_rows=False,
)
# A comic page's shape, near enough: the spread's right-hand page under the tab row.
PAGE: Final = Shape(
    name="page",
    files={**PAGE_CHART_FILES, **PAGE_SPEECH_CHART_FILES, **PAGE_CIRCULATION_CHART_FILES},
    width=9.0,
    height=13.6,
    margin_left=0.095,
    margin_right=0.05,
    cloud_margin=0.07,
    title_y=0.96,
    subtitle_top=0.927,
    plot_top=0.85,
    year_plot_bottom=0.055,
    row_plot_bottom=0.035,
    title_size=33,
    subtitle_size=16,
    axis_size=14,
    note_size=13,
    value_size=16,
    row_name_size=19,
    row_value_size=18,
    names_over_rows=True,
)
SHAPES: Final = (WIDE, PAGE)

COLUMN_WIDTH = 0.72  # of a year
ROW_HEIGHT = 0.56  # of a row, its name beside it
ROW_UNDER_NAME = (-0.02, 0.38)  # a bar's sides about its row, its name over it
ROW_NAME_OVER = -0.10  # where that name stands, on its foot
ROUND_END_PT = 4.0  # the radius of a bar's far end, in points
YEAR_TICK_STEP = 5
HEADROOM = 1.22  # the plot's height over its tallest mark: room for the notes above
ROW_NAME_GAP_PT = 10.0
CAST_SQUARE = (0.84, 0.62)  # of a year, and of a row at the most
CAST_SQUARE_TALL = 1.5  # times its width: on a page the rows are far apart
PEAK_WORTH_A_FIGURE = 0.02  # of a line's peak: how far under it the line must end
CAST_NAME_SIZE = 0.85  # of a row's name: the years need the width
ROW_VALUE_GAP_PT = 8.0
NOTE_GAP_YEARS = 0.3  # the least between a note and the shaded years, or the plot's side
NOTE_OVER_NOTE_PT = 7.0  # between a note and the one it stands over
PART_GAP_PT = 1.5  # the ground showing between a column's parts
LEGEND_GAP_EM = 0.75  # between the line under the title and the legend, in its type's size
LEGEND_SWATCH_EM = 0.78  # a legend swatch's side
LEGEND_ENTRY_GAP_EM = 1.7  # between one legend entry and the next
LEGEND_ROW_EM = 1.5  # from one row of a legend to the row under it
PLOT_UNDER_LEGEND = 0.014  # of the sheet: the least between the legend and the plot
END_VALUE_GAP_PT = 9.0  # between a line's last point and its value
END_VALUE_LEADING = 1.35  # from one such value to the next over it, in its type's size
CREDIT_FOOT = 0.012  # of the sheet: where a chart's line of sources stands
PRICE_RISE_NOTE: Final = "December 1960\nten cents to fifteen"
BAND_INSET_PT = 2.0  # the least between the shaded years' sides and their note
STRAY_SHARE: Final = 0.05  # of the stories not indexed: the earliest, if so few, are strays
_EVEN_WRAP_STEPS: Final = 20  # the widths an even wrap tries, as twentieths of the widest


@dataclass(frozen=True, slots=True)
class Event:
    """A year worth a note on the per-year charts, the note, and the date it is headed with."""

    year: int
    note: str
    when: str = ""  # where the note is of more years than the one it stands over

    @property
    def text(self) -> str:
        """Return the note as it is written: its date, and what happened."""
        return f"{self.when or self.year}\n{self.note}"


# The notes are the charts' only prose, so they are few: what a reader needs to make
# sense of the shape. Scrooge's year is his first story's (the "first Uncle Scrooge
# appearance" tag); every story after 1966 was a script for another artist to draw,
# and all but one from 1969 on were for the Junior Woodchucks' own comic.
EVENTS: Final = (Event(1947, "Scrooge arrives"), Event(1966, "Barks retires"))
# A note for one chart alone, by its series' name: what explains a step in that
# chart's columns. In 1946 the wartime paper ration ended and the pages rose by two
# thirds; in 1950 Barks left the monthly ten-pagers for a while, so the stories were
# few and long. In 1959 and 1960 he drew 44 stories from other writers' scripts, most
# of them for the one-shots; the note stands beside the chart's peak, not over it.
_OTHERS_SCRIPTS: Final = "Drawing others' scripts"
_OTHERS_SCRIPTS_YEARS: Final = "1959 and 1960"
CHART_EVENTS: Final[dict[str, tuple[Event, ...]]] = {
    "stories_per_year": (
        Event(1950, "Ten-pagers paused"),
        Event(1960, _OTHERS_SCRIPTS, _OTHERS_SCRIPTS_YEARS),
    ),
    "pages_per_year": (
        Event(1946, "Paper shortage eases"),
        Event(1959, _OTHERS_SCRIPTS, _OTHERS_SCRIPTS_YEARS),
    ),
    # The first two of Gyro's 45 four-page stories were submitted in 1955: alone in
    # his workshop he has nobody to talk to, and thinks.
    "thought_by_year": (Event(1955, "Gyro's own stories begin"),),
}
SCRIPT_YEARS: Final = (1969, 1973)
SCRIPT_YEARS_NOTE: Final = "mostly for the Junior Woodchucks"  # scripts: the colour says so

# Barks's part in a story, by its colour in a column or a line: the gold of the marks
# for what he wrote and drew, which is nearly all of it, and a colour apart for each
# half he did alone.
ROLE_COLORS: Final[dict[str, str]] = {SCRIPT_AND_ART: GOLD, ART_ONLY: BLUE, SCRIPT_ONLY: ACCENT}
assert tuple(ROLE_COLORS) == ROLES

# A voice's colour on a year-by-year chart of the talk or the thought: Donald's
# sailor-suit blue, the red of Scrooge's coat, the gold for the nephews, the green
# for Gyro, and the cream of the text for a chart's three together, whose line is
# drawn broken as well.
VOICE_COLORS: Final[dict[str, str]] = {
    DONALD.name: BLUE,
    NEPHEWS.name: GOLD,
    SCROOGE.name: ACCENT,
    GYRO.name: GREEN,
    ALL_THREE: TEXT,
}
# The one-page gags of a year, at the top of the column of its stories.
ONE_PAGE_COLOR: Final = GREEN
# The stories of a year a character is in, by how many: one hue, the more the brighter.
# Each step is the least it is for, its name in the legend and its colour.
CAST_STEPS: Final[tuple[tuple[int, str, str], ...]] = (
    (1, "1 story", "#5F6162"),
    (2, "2 or 3", "#92866C"),
    (4, "4 to 7", "#C5AC75"),
    (8, "8 or more", GOLD),
)
# A year's words by their kind, in a column: the gold for the dialogue, which is
# nearly all of it, and the blue for the thought stacked on it.
KIND_COLORS: Final[dict[str, str]] = {DIALOGUE_WORDS: GOLD, THOUGHT_WORDS: BLUE}
# A line of the circulation charts: the gold for the copies printed of Walt Disney's
# Comics, which is most of what there is, and the green for the copies sold of it;
# Donald's blue for the Donald Duck one-shots and Scrooge's red for his own title.
# The copies printed of Uncle Scrooge are a tint of his red, a broken line, and named
# where the line ends: one title's other measure, and no third title.
COPIES_COLORS: Final[dict[str, str]] = {
    WDCS_PRINTED.name: GOLD,
    WDCS_SOLD.name: GREEN,
    DONALD_DUCK_PRINTED.name: BLUE,
    UNCLE_SCROOGE_SOLD.name: ACCENT,
    UNCLE_SCROOGE_PRINTED.name: PALE_RED,
}
# Every name a legend can show, with its swatch's colour.
SWATCH_COLORS: Final[dict[str, str]] = {
    **ROLE_COLORS,
    ONE_PAGE: ONE_PAGE_COLOR,
    **{name: color for _least, name, color in CAST_STEPS},
    **VOICE_COLORS,
    **KIND_COLORS,
    **COPIES_COLORS,
}

# A cloud's words are coloured by chance from these: mostly the gold and the cream.
CLOUD_PALETTE: Final = (GOLD, GOLD, TEXT, TEXT, BLUE, ACCENT)
CLOUD_SEED: Final = 7  # the same cloud from the same weights, run to run
CLOUD_WORD_MARGIN_PX: Final = 6
CLOUD_HORIZONTAL: Final = 0.92  # of the words: a few stand on end, to fill the gaps
CLOUD_RELATIVE_SCALING: Final = 0.45  # how far a word's size follows its weight, not its rank
# A sound word's size goes by its count to this power: ZOW is lettered in 160 effects
# and most words in one, and by the counts themselves a dozen words were the cloud. A
# sign's word, counted by its stories, goes by the same.
COUNT_DAMPING: Final = 0.6


# -- Helpers: pure, so the unit tests reach them -------------------------------


def consecutive_runs(years: Sequence[int]) -> list[list[int]]:
    """Split ascending years into runs with no year missing, as lists of indexes.

    A line drawn through a run joins only years that follow one another: the pay
    rate once ran straight from 1966 to 1969, a steady fall through two years the
    ledger then had no amount for.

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


def year_runs(years: Sequence[int]) -> str:
    """Write years as runs in a sentence: "1951, 1962 to 1968 and 1970 to 1973".

    Args:
        years: The years to name, ascending.

    Returns:
        Each year that stands alone, and the first and last of each unbroken run,
        the last after "and"; nothing for no years.

    """
    runs = [(years[run[0]], years[run[-1]]) for run in consecutive_runs(years)]
    names = [str(first) if first == last else f"{first} to {last}" for first, last in runs]
    return _in_a_list(names)


def _in_a_list(names: Sequence[str]) -> str:
    """Write names as a sentence does: "Greece, Italy and Spain"; nothing for none."""
    return " and ".join(filter(None, [", ".join(names[:-1]), *names[-1:]]))


def with_years_left_out(subtitle: str, series: Series, left_out: Sequence[int]) -> str:
    """Add to the line under a title the years its chart leaves out, and why.

    A gap in a chart of words reads as years Barks wrote nothing, and a chart that
    stops as the year he did.

    Args:
        subtitle: The line, with no full stop.
        series: The chart's series, by year.
        left_out: The years the index has too few of the stories of, ascending.

    Returns:
        The line, with a sentence for the years if there are any.

    """
    if not left_out:
        return subtitle
    if series.labels and int(series.labels[-1]) < left_out[0]:
        return (
            f"{subtitle}. It stops at {series.labels[-1]}, as the later stories are not"
            " all in the search index yet"
        )
    return (
        f"{subtitle}. Left out, as their stories are not all in the search index yet:"
        f" {year_runs(left_out)}"
    )


def with_stories_not_counted(subtitle: str, years: Sequence[int]) -> str:
    """Add to the line under a title how many stories its counts are without, and why.

    Args:
        subtitle: The line, with no full stop.
        years: The year of each story that is not in the index, ascending.

    Returns:
        The line, with a sentence for the stories if there are any.

    """
    if not years:
        return subtitle
    stories = "1 story" if len(years) == 1 else f"{len(years)} stories"
    # The year nearly all are from: the first of all may be of one story, long before.
    from_year = years[int(len(years) * STRAY_SHARE)]
    if from_year != years[0]:
        which = f", nearly all from {from_year} on,"
    else:
        which = f" of {years[0]}" + ("" if years[0] == years[-1] else f" to {years[-1]}")
    return f"{subtitle}. Not counted: {stories}{which} not in the search index yet"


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


def wrap_evenly(text: str, width_of: Callable[[str], float], max_width: float) -> str:
    """Break a text into the fewest lines that fit max_width, of about one length.

    Filling each line in turn left the last with a word or two: "... one-pagers
    among" over "them". The lines here are the same number, broken at the narrowest
    width that needs no more of them.

    Args:
        text: The text, of one line or several.
        width_of: Measures a line of the text.
        max_width: The most a line may measure, in the same units.

    Returns:
        The text, with line breaks if it was too wide for one line.

    """
    wrapped = wrap_to_width(text, width_of, max_width)
    lines = wrapped.count("\n")
    for step in range(_EVEN_WRAP_STEPS - 1, 0, -1):
        narrower = wrap_to_width(text, width_of, max_width * step / _EVEN_WRAP_STEPS)
        if narrower.count("\n") > lines:
            break
        wrapped = narrower
    return wrapped


def wrap_to_width(text: str, width_of: Callable[[str], float], max_width: float) -> str:
    """Break a text's lines between words so that none is wider than max_width.

    The breaks the text already has are kept. A single word wider than max_width
    has a line to itself: it is not cut.

    Args:
        text: The text, of one line or several.
        width_of: Measures a line of the text.
        max_width: The most a line may measure, in the same units.

    Returns:
        The text with a line break wherever a line would have been too wide.

    """
    lines: list[str] = []
    for given in text.split("\n"):
        line = ""
        for word in given.split():
            longer = f"{line} {word}" if line else word
            if line and width_of(longer) > max_width:
                lines.append(line)
                line = word
            else:
                line = longer
        lines.append(line)
    return "\n".join(lines)


def title_fit(width: float, room: float) -> float:
    """Return what a title's type is multiplied by to fit its room: 1 if it fits as it is.

    Args:
        width: The title's width as set.
        room: The width it has, in the same units.

    Returns:
        The factor, never more than 1: a title is made smaller, and never larger.

    """
    return min(1.0, room / width) if width > 0 else 1.0


def note_middle(year: float, half_width: float, left_limit: float, right_limit: float) -> float:
    """Place a note over its year, moved aside as far as it must be to stay in bounds.

    Args:
        year: The year the note is about, where it would be centered.
        half_width: Half the note's width, in years.
        left_limit: The least its left side may be.
        right_limit: The most its right side may be.

    Returns:
        The year to center the note on. The right limit wins where both cannot be kept.

    """
    return min(max(year, left_limit + half_width), right_limit - half_width)


def stacked_spans(values: Sequence[float | None], gap: float) -> list[tuple[float, float]]:
    """Stand the parts of a column one on another, a little ground between them.

    The gap is taken from the foot of the upper part, so the column's top is its
    total. A part too thin to give it up (under twice the gap) gives none: at a
    page a pixel, a single one-pager would otherwise vanish.

    Args:
        values: Each part's amount, the lowest part first; None counts as nothing.
        gap: The ground to show between two parts, in the amounts' units.

    Returns:
        Each part's foot and top. A part of nothing has the two equal.

    """
    spans: list[tuple[float, float]] = []
    top = 0.0
    for value in values:
        amount = value or 0.0
        foot = top
        top += amount
        spans.append((foot + gap if foot and amount >= 2 * gap else foot, top))
    return spans


def events_for(chart: str) -> tuple[Event, ...]:
    """Return a per-year chart's notes: those of every chart and its own, by year.

    Args:
        chart: The chart's series name, such as "pages_per_year".

    Returns:
        The events to note on that chart, the earliest first.

    """
    return tuple(sorted((*EVENTS, *CHART_EVENTS.get(chart, ())), key=lambda event: event.year))


def note_bottoms(
    sides: Sequence[tuple[float, float]],
    floors: Sequence[float],
    heights: Sequence[float],
    gap: float,
) -> list[float]:
    """Stand each note on its floor, or over the later notes it would run into.

    The notes are in the order of their years. Where two share some width the
    earlier is the upper one: a later note is kept to the right of the earlier
    one's leader (see _mark_events), so the leader comes down beside it.

    Args:
        sides: Each note's left and right side.
        floors: The lowest each note's foot may be: clear of the marks under it.
        heights: Each note's height, in the floors' units.
        gap: The least between a note and the one it stands over.

    Returns:
        Each note's foot.

    """
    bottoms = list(floors)
    for upper in range(len(bottoms) - 1, -1, -1):
        for lower in range(upper + 1, len(bottoms)):
            if sides[upper][0] < sides[lower][1] and sides[lower][0] < sides[upper][1]:
                bottoms[upper] = max(bottoms[upper], bottoms[lower] + heights[lower] + gap)
    return bottoms


# -- Helpers: drawing ----------------------------------------------------------


def sheet_ground(width: int, height: int) -> np.ndarray:
    """Return a sheet's ground a pixel at a time: ``GROUND`` at its sides, ``GLOW`` in its middle.

    The sides are the ground's colour exactly, so the bands the screen paints beside
    an image join it without a seam. The change is smooth and has no grain added: a
    grained ground made each image several times the size.

    Args:
        width: The sheet's width in pixels.
        height: Its height in pixels.

    Returns:
        The colours, as rows of red, green and blue bytes.

    """
    across = 1 - np.linspace(-1, 1, width) ** 2
    down = 1 - np.linspace(-1, 1, height) ** 2
    nearness = np.outer(down, across)  # 1 in the middle, 0 along every side
    eased = nearness**2 * (3 - 2 * nearness)
    side = np.array(to_rgb(GROUND))
    middle = np.array(to_rgb(GLOW))
    return np.rint((side + (middle - side) * eased[..., None]) * 255).astype(np.uint8)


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
    """Write a note, a name or a value on the plot, in cream."""
    ax.text(
        x,
        y,
        text,
        fontsize=size,
        fontfamily=TEXT_FONT,
        fontweight=weight,
        color=TEXT,
        ha=ha,
        va=va,
        linespacing=LINE_SPACING,
        transform=transform or ax.transData,
        zorder=5,
    )


def _size_of(
    fig: plt.Figure, size: float, weight: int | str = "normal"
) -> Callable[[str], tuple[float, float]]:
    """Return a measure of a text at this size: its width and height in the sheet's pixels."""
    renderer = fig.canvas.get_renderer()  # ty:ignore[missing-attribute]

    def size_of(text: str) -> tuple[float, float]:
        probe = fig.text(
            0,
            0,
            text,
            fontsize=size,
            fontfamily=TEXT_FONT,
            fontweight=weight,
            linespacing=LINE_SPACING,
        )
        extent = probe.get_window_extent(renderer)
        probe.remove()
        return extent.width, extent.height

    return size_of


def _width_of(fig: plt.Figure, size: float, weight: int | str = "normal") -> Callable[[str], float]:
    """Return a measure of a line of text at this size, in the sheet's pixels."""
    size_of = _size_of(fig, size, weight)
    return lambda text: size_of(text)[0]


def _figure(
    shape: Shape,
    title: str,
    subtitle: str,
    bottom: float,
    legend: Sequence[str] = (),
    *,
    margin: float | None = None,
) -> tuple[plt.Figure, plt.Axes]:
    """Make the sheet every chart shares: the ground, the title, the line under it, the plot.

    A legend, where there is one, is a row of names under that line (the roles, or
    the voices), each with a swatch of its colour; the plot starts lower if it must
    to clear it.

    The left margin is the wider one, for the figures up a per-year chart's side. A
    cloud or a chart of rows has nothing there, and between the two margins it sat
    to the right of the sheet's middle: it gives the one margin it has on both
    sides, and its title starts at that margin.
    """
    left = shape.margin_left if margin is None else margin
    plot_width = shape.plot_width if margin is None else 1 - 2 * margin
    fig = plt.figure(figsize=(shape.width, shape.height), dpi=CHART_DPI, facecolor=GROUND)
    width, height = (round(side) for side in fig.bbox.size)
    # Placed a pixel to a pixel and not as an image in axes, which would resample it.
    fig.figimage(sheet_ground(width, height), zorder=-1)
    ax = fig.add_axes(
        (left, bottom, plot_width, shape.plot_top - bottom),
        facecolor="none",  # the sheet's ground shows through the plot
    )
    width_of = _width_of(fig, shape.subtitle_size)
    over_plot = fig.text(
        left,
        shape.title_y,
        title,
        fontproperties=font_manager.FontProperties(fname=str(CARL_BARKS_FONT_FILE)),
        fontsize=shape.title_size,
        color=GOLD,
        va="center",
    )
    # A title wider than the plot is set smaller, to its width: on a page-shaped
    # sheet "Gladstone Gander's Words" ran off the side.
    title_width = over_plot.get_window_extent(fig.canvas.get_renderer()).width  # ty:ignore[missing-attribute]
    over_plot.set_fontsize(shape.title_size * title_fit(title_width, plot_width * fig.bbox.width))
    under_title = fig.text(
        left,
        shape.subtitle_top,
        wrap_evenly(subtitle, width_of, plot_width * fig.bbox.width),
        fontsize=shape.subtitle_size,
        fontfamily=TEXT_FONT,
        color=TEXT,
        va="top",
        linespacing=LINE_SPACING,
    )
    if legend:
        renderer = fig.canvas.get_renderer()  # ty:ignore[missing-attribute]
        legend_foot = _legend(fig, shape, legend, under_title.get_window_extent(renderer).y0)
        plot_top = min(shape.plot_top, legend_foot / fig.bbox.height - PLOT_UNDER_LEGEND)
        ax.set_position((left, bottom, plot_width, plot_top - bottom))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(labelcolor=AXIS, labelsize=shape.axis_size, length=0, labelfontfamily=TEXT_FONT)
    return fig, ax


def semibold_axis_figures(ax: plt.Axes) -> None:
    """Set the figures along a plot's axes in semibold, once the plot is drawn.

    They were in the regular weight and a muted grey, and hard to read from the
    sofa. A tick's label takes a size, a colour and a face from the axes, and not a
    weight, so each is given its own; a tick made after this call has none.

    Args:
        ax: The plot.

    """
    for figure in (*ax.get_xticklabels(), *ax.get_yticklabels()):
        figure.set_fontweight(SEMIBOLD)


def row_scale(
    values: Sequence[float], figure_widths: Sequence[float], plot_width: float, gap: float
) -> float:
    """Return the value at the right side of a plot of rows, so the widest row ends there.

    A row is its bar, a gap, and its value in figures at the bar's tip. The scale was
    a tenth over the longest bar, and the figures ran as far past the plot as they
    were long: nearly to the sheet's side on a page.

    Args:
        values: Each row's value, which its bar's length is in proportion to.
        figure_widths: The width of each value as it is written, in pixels.
        plot_width: The plot's width in pixels.
        gap: The pixels between a bar's tip and its value.

    Returns:
        The value a bar the plot's whole width would have.

    """
    return max(
        value * plot_width / (plot_width - gap - width)
        for value, width in zip(values, figure_widths, strict=True)
    )


def _legend(fig: plt.Figure, shape: Shape, names: Sequence[str], under: float) -> float:
    """Draw a row of names, each after a swatch of its colour, and return its foot.

    The names are in cream like every other word: the swatch carries the colour.

    Args:
        fig: The sheet.
        shape: Its shape, for the margin and the type's size.
        names: The names to show, in order: each one of SWATCH_COLORS.
        under: The foot of what the row goes under, in the sheet's pixels.

    Returns:
        The row's foot, in the sheet's pixels.

    """
    em = shape.axis_size * fig.dpi / 72
    width_of = _width_of(fig, shape.axis_size)
    swatch = LEGEND_SWATCH_EM * em
    middle = under - LEGEND_GAP_EM * em - em / 2
    left = shape.margin_left * fig.bbox.width
    right = (1 - shape.margin_right) * fig.bbox.width
    x = left
    for name in names:
        # A name that would pass the plot's side starts a row of its own: three long
        # ones are wider than a page-shaped sheet.
        if x > left and x + swatch + 0.45 * em + width_of(name) > right:
            x = left
            middle -= LEGEND_ROW_EM * em
        fig.add_artist(
            Rectangle(
                (x / fig.bbox.width, (middle - swatch / 2) / fig.bbox.height),
                swatch / fig.bbox.width,
                swatch / fig.bbox.height,
                fc=SWATCH_COLORS[name],
                ec="none",
                transform=fig.transFigure,
            )
        )
        x += swatch + 0.45 * em
        fig.text(
            x / fig.bbox.width,
            middle / fig.bbox.height,
            name,
            fontsize=shape.axis_size,
            fontfamily=TEXT_FONT,
            color=TEXT,
            va="center_baseline",
        )
        x += width_of(name) + LEGEND_ENTRY_GAP_EM * em
    return middle - em / 2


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
# widest figure is "$200K" and stays inside the sheet's margin.
COUNTS: Final = ticker.StrMethodFormatter("{x:,.0f}")
DOLLARS: Final = ticker.StrMethodFormatter("${x:,.0f}")
PERCENT: Final = ticker.StrMethodFormatter("{x:.0f}%")
THOUSANDS_OF_DOLLARS: Final = ticker.FuncFormatter(
    lambda amount, _position: f"${amount / 1000:,.0f}K" if amount else "$0"
)


def _year_figure(
    shape: Shape,
    title: str,
    subtitle: str,
    span: tuple[int, int],
    top: float,
    y_format: ticker.Formatter,
    legend: Sequence[str] = (),
) -> tuple[plt.Figure, plt.Axes]:
    """Make a per-year chart's sheet: the shared span of years and a light grid."""
    fig, ax = _figure(shape, title, subtitle, shape.year_plot_bottom, legend)
    ax.set_xlim(span[0] - 0.8, span[1] + 0.8)
    ax.set_ylim(0, top * HEADROOM)
    ax.set_xticks([y for y in range(span[0], span[1] + 1) if y % YEAR_TICK_STEP == 0])
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=6, integer=True))
    ax.yaxis.set_major_formatter(y_format)
    ax.yaxis.grid(visible=True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    return fig, ax


def _mark_events(
    fig: plt.Figure, ax: plt.Axes, series: Series, shape: Shape, *, over_peak: float = 0
) -> None:
    """Note the events over their years, and shade the years of scripts if the chart has them.

    A note is as wide as it is, measured: it sits clear of every mark under its own
    width, a leader down to its year, and is moved aside sooner than run into the
    shaded years or off the plot. Where two notes would share some width, the later
    one starts to the right of the earlier one's leader and the earlier one stands
    over it. The shaded years' note is broken to their width. Where the peak has its
    figure over it, over_peak is how far up that comes, and a note is clear of it too.
    """
    top = ax.get_ylim()[1]
    left = ax.get_xlim()[0]
    values = dict(zip(series.labels, series.values, strict=True))
    marks = dict(values)
    if over_peak and marks:
        marks[peak_of(series)[0]] += over_peak
    size_of = _size_of(fig, shape.note_size)
    width_of = _width_of(fig, shape.note_size)
    years_per_pixel, units_per_pixel = _points(ax, 72 / fig.dpi)
    first, last = SCRIPT_YEARS
    band = (first - 0.5, last + 0.5)
    has_band = ax.get_xlim()[1] > last
    right = (band[0] if has_band else ax.get_xlim()[1]) - NOTE_GAP_YEARS

    events = [event for event in events_for(series.name) if event.year in values]
    notes = [event.text for event in events]
    sizes = [size_of(note) for note in notes]
    sides: list[tuple[float, float]] = []
    floors: list[float] = []
    after = left + NOTE_GAP_YEARS  # the plot's side, then the leader of the note before
    for event, (width, _height) in zip(events, sizes, strict=True):
        half_width = width * years_per_pixel / 2
        middle = note_middle(event.year, half_width, after, right)
        after = event.year + NOTE_GAP_YEARS
        sides.append((middle - half_width, middle + half_width))
        reach = half_width + COLUMN_WIDTH / 2
        under = [mark for year, mark in marks.items() if abs(int(year) - middle) <= reach]
        floors.append(max([*under, values[event.year]]) + 0.045 * top)
    bottoms = note_bottoms(
        [(low - NOTE_GAP_YEARS / 2, high + NOTE_GAP_YEARS / 2) for low, high in sides],
        floors,
        [height * units_per_pixel for _width, height in sizes],
        _points(ax, NOTE_OVER_NOTE_PT)[1],
    )

    for event, note, (low, high), note_y in zip(events, notes, sides, bottoms, strict=True):
        ax.plot(
            [event.year, event.year],
            [values[event.year] + 0.02 * top, note_y - 0.012 * top],
            color=MUTED,
            linewidth=1,
            zorder=2,
        )
        _text(ax, (low + high) / 2, note_y, note, shape.note_size)

    if not has_band:
        return
    ax.axvspan(*band, color=GOLD, alpha=0.07, linewidth=0, zorder=1)
    room = (band[1] - band[0]) / years_per_pixel - 2 * BAND_INSET_PT * fig.dpi / 72
    _text(
        ax,
        (first + last) / 2,
        0.975,
        wrap_to_width(f"{first} to {last}\n{SCRIPT_YEARS_NOTE}", width_of, room),
        shape.note_size,
        va="top",
        transform=ax.get_xaxis_transform(),
    )


def _columns_per_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    title: str,
    subtitle: str,
    *,
    y_format: ticker.Formatter = COUNTS,
    peak_format: str = "{:,.0f}",
) -> None:
    """Draw a column a year, in its parts, the tallest with its value over it.

    A column's parts stand one on another, each in its name's colour (Barks's role,
    or the kind of words), the top one with the column's round end. A series with
    no parts is drawn whole, in the gold. One of no years (a small index has none
    whole) is an empty plot.
    """
    peak = max(series.values, default=1)  # of no years, the plot is empty
    parts = series.parts or (Part(SCRIPT_AND_ART, series.values),)
    legend = [part.name for part in series.parts]
    fig, ax = _year_figure(shape, title, subtitle, span, peak, y_format, legend)
    radius_x, radius_y = _points(ax, ROUND_END_PT)
    gap = _points(ax, PART_GAP_PT)[1]
    for index, year in enumerate(series.labels):
        low, high = int(year) - COLUMN_WIDTH / 2, int(year) + COLUMN_WIDTH / 2
        spans = stacked_spans([part.values[index] for part in parts], gap)
        drawn = [i for i, (foot, top) in enumerate(spans) if top > foot]
        for i in drawn:
            foot, top = spans[i]
            color = SWATCH_COLORS[parts[i].name]
            if i == drawn[-1]:
                outline = round_ended_bar(low, high, top - foot, radius_x, radius_y)
                outline[:, 1] += foot
                _bar(ax, outline, color)
            else:
                ax.add_patch(
                    Rectangle((low, foot), high - low, top - foot, fc=color, ec="none", zorder=3)
                )
    if series.labels:
        _text(
            ax,
            int(peak_of(series)[0]),
            peak + _points(ax, 6)[1],
            peak_format.format(peak),
            shape.value_size,
            weight=SEMIBOLD,
        )
    _mark_events(fig, ax, series, shape, over_peak=_points(ax, 6 + shape.value_size / 2)[1])
    semibold_axis_figures(ax)
    _save(fig, output_dir, shape.files[series.name])


def spread_apart(heights: Sequence[float], least: float, floor: float = -math.inf) -> list[float]:
    """Move apart the heights that are nearer one another than a line of figures is tall.

    Two lines that end close together had their last counts written one on the
    other. Heights too near are set `least` apart about their middle, and so are
    any that this crowds in turn; the rest stay where they are, and all keep
    their order. None is under the floor: the figures of a line that ends on the
    axis (Donald says nothing in 1969) hung below it, across the year under them.

    Args:
        heights: Where each count would be written, in the plot's units.
        least: The least between two of them.
        floor: The least height to write one at.

    Returns:
        Where to write each, in the order given.

    """
    order = sorted(range(len(heights)), key=lambda index: heights[index])
    groups: list[list[float]] = []  # heights written as one stack, the lowest group first

    def ends(group: list[float]) -> tuple[float, float]:
        middle, tall = sum(group) / len(group), (len(group) - 1) * least
        foot = max(floor, middle - tall / 2)
        return foot, foot + tall

    for index in order:
        groups.append([heights[index]])
        while len(groups) > 1 and ends(groups[-1])[0] - ends(groups[-2])[1] < least:
            groups[-2].extend(groups.pop())
    placed = [ends(group)[0] + step * least for group in groups for step in range(len(group))]
    spread = [0.0] * len(heights)
    for rank, index in enumerate(order):
        spread[index] = placed[rank]
    return spread


@dataclass(frozen=True, slots=True)
class LineEnd:
    """A line's last point: where it is, its value in figures, and the line's colour."""

    when: float
    value: float
    figures: str
    color: str


def _write_beside(ax: plt.Axes, shape: Shape, ends: Sequence[LineEnd]) -> None:
    """Write the lines' last values to the right of their points, none on another."""
    heights = spread_apart(
        [end.value for end in ends],
        _points(ax, shape.value_size * END_VALUE_LEADING)[1],
        floor=_points(ax, shape.value_size / 2)[1],
    )
    for end, height in zip(ends, heights, strict=True):
        _text(
            ax,
            end.when + _points(ax, END_VALUE_GAP_PT)[0],
            height,
            end.figures,
            shape.value_size,
            ha="left",
            va="center",
            weight=SEMIBOLD,
        )


def _make_room_beside(fig: plt.Figure, ax: plt.Axes, shape: Shape, ends: Sequence[LineEnd]) -> None:
    """Widen the years so that what is written beside the lines' last points fits the plot."""
    if not ends:
        return
    width_of = _width_of(fig, shape.value_size, SEMIBOLD)
    plot_px = ax.get_window_extent().width
    beside = max(width_of(end.figures) for end in ends) + 2 * END_VALUE_GAP_PT * fig.dpi / 72
    first, last = ax.get_xlim()
    latest = max(end.when for end in ends)
    ax.set_xlim(first, max(last, first + (latest - first) * plot_px / (plot_px - beside)))


def _ends_of_lines(fig: plt.Figure, ax: plt.Axes, shape: Shape, ends: Sequence[LineEnd]) -> None:
    """Mark each line's last point and write its value: beside it, or over it at the plot's side.

    The values of the lines that end in one year are kept from being written one on
    another; they are all beside their points, or all over them.
    """
    for end in ends:
        ax.plot([end.when], [end.value], "o", ms=9, color=end.color, mec=GROUND, mew=2, zorder=4)
    years_per_pixel = _points(ax, 72 / fig.dpi)[0]
    gap_x, gap_y = _points(ax, END_VALUE_GAP_PT)
    width_of = _width_of(fig, shape.value_size)
    for when in sorted({end.when for end in ends}):
        together = [end for end in ends if end.when == when]
        widest = max(width_of(end.figures) for end in together) * years_per_pixel
        if when + gap_x + widest <= ax.get_xlim()[1]:
            _write_beside(ax, shape, together)
            continue
        heights = spread_apart(
            [end.value + gap_y for end in together],
            _points(ax, shape.value_size * END_VALUE_LEADING)[1],
        )
        for end, height in zip(together, heights, strict=True):
            _text(ax, when, height, end.figures, shape.value_size, weight=SEMIBOLD)


def _missing_amounts(series: Series, span: tuple[int, int], partly: Sequence[int] = ()) -> str:
    missing = years_without(series, span)
    if not missing:
        return ""
    only_part = f", and only part of {' and '.join(map(str, partly))}" if partly else ""
    return f" No amount is recorded for {year_list(missing)}{only_part}."


# -- Chart plotters: each draws one Series into its PNG, in one shape ---------


def plot_stories_per_year(
    series: Series, output_dir: Path, span: tuple[int, int], shape: Shape
) -> None:
    """Columns: the stories Barks submitted each year."""
    one_pagers = sum(sum(v or 0 for v in p.values) for p in series.parts if p.name == ONE_PAGE)
    subtitle = f"{series.total:,} stories, by the year Barks submitted each"
    if one_pagers:
        subtitle += f"; {one_pagers} of them are one-pagers, whatever his part in them"
    _columns_per_year(series, output_dir, span, shape, "Stories per Year", subtitle)


def plot_pages_per_year(
    series: Series, output_dir: Path, span: tuple[int, int], shape: Shape
) -> None:
    """Columns: the pages of the stories Barks submitted each year."""
    peak_year, peak = peak_of(series)
    subtitle = (
        f"{series.total:,} pages, by the year Barks submitted each story;"
        f" {peak} of them in {peak_year}"
    )
    _columns_per_year(series, output_dir, span, shape, "Pages per Year", subtitle)


def plot_payments_per_year(
    series: Series, output_dir: Path, span: tuple[int, int], shape: Shape
) -> None:
    """Columns: what Barks was paid each year, in the latest CPI year's dollars."""
    subtitle = (
        f"${series.total:,.0f} in all, in {get_latest_year()} dollars, for the"
        f" {num_stories_with_pay()} of {len(get_stories())} stories with an amount on record."
        f"{_missing_amounts(series, span, years_partly_paid())}"
    )
    _columns_per_year(
        series,
        output_dir,
        span,
        shape,
        "Paid per Year",
        subtitle,
        y_format=THOUSANDS_OF_DOLLARS,
        peak_format="${:,.0f}",
    )


def plot_payment_rate(
    series: Series, output_dir: Path, span: tuple[int, int], shape: Shape
) -> None:
    """Lines: the pay per page each year, in the latest CPI year's dollars."""
    in_dollars = f"What his pay was worth, in {get_latest_year()} dollars"
    _rates_per_year(series, output_dir, span, shape, "Pay per Page", in_dollars)


def plot_payment_rate_then(
    series: Series, output_dir: Path, span: tuple[int, int], shape: Shape
) -> None:
    """Lines: the pay per page each year, in the dollars of the day."""
    in_dollars = "What the publisher paid him, in the dollars of the day"
    _rates_per_year(
        series, output_dir, span, shape, "Pay per Page, Then", in_dollars, figures="${:,.2f}"
    )


def _rates_per_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    title: str,
    in_dollars: str,
    *,
    figures: str = "${:,.0f}",
) -> None:
    """Draw the pay per page for each of Barks's roles, broken where it has none.

    Each role's line ends in its value, and the first role's best year has its value
    too, unless the line ends near enough as high. A series with no parts is one line,
    of its own values.
    """
    parts = series.parts or (Part(SCRIPT_AND_ART, series.values),)
    years = [int(year) for year in series.labels]
    ceiling = Series(
        series.name,
        series.labels,
        tuple(
            max(
                (value for part in parts if (value := part.values[i]) is not None),
                default=series.values[i],
            )
            for i in range(len(years))
        ),
    )
    subtitle = (
        f"{in_dollars}, for work of {MIN_RATE_PAGES} pages a year or more."
        f"{_missing_amounts(series, span)}"
    )
    legend = [part.name for part in series.parts]
    fig, ax = _year_figure(shape, title, subtitle, span, max(ceiling.values), DOLLARS, legend)
    gap_y = _points(ax, END_VALUE_GAP_PT)[1]
    ends = []
    for part in parts:
        color = ROLE_COLORS[part.name]
        known = [(year, value) for year, value in zip(years, part.values, strict=True) if value]
        if not known:
            continue
        for run in consecutive_runs([year for year, _value in known]):
            ax.plot(
                [known[i][0] for i in run],
                [known[i][1] for i in run],
                color=color,
                linewidth=2.5,
                solid_capstyle="round",
                solid_joinstyle="round",
                marker="o" if len(run) == 1 else None,
                ms=6,
                zorder=3,
            )
        last_year, last = known[-1]
        ends.append(LineEnd(last_year, last, figures.format(last), color))
        if part is parts[0]:
            peak_year, peak = max(known, key=lambda point: point[1])
            if peak_year != last_year and peak - last > PEAK_WORTH_A_FIGURE * peak:
                ax.plot([peak_year], [peak], "o", ms=9, color=color, mec=GROUND, mew=2, zorder=4)
                _text(
                    ax,
                    peak_year,
                    peak + gap_y,
                    figures.format(peak),
                    shape.value_size,
                    weight=SEMIBOLD,
                )
    _ends_of_lines(fig, ax, shape, ends)
    _mark_events(fig, ax, ceiling, shape)
    semibold_axis_figures(ax)
    _save(fig, output_dir, shape.files[series.name])


def _rows(series: Series, output_dir: Path, shape: Shape, title: str, subtitle: str) -> None:
    """Draw a row for each label, largest first: its name, its bar, its value at the tip.

    On a wide sheet a name is beside its bar, and the bars start where the longest
    name ends. On a page that would leave the bars two thirds of a narrow sheet, so
    there a name stands over its bar and the bars have the sheet's width.
    """
    fig, ax = _figure(shape, title, subtitle, shape.row_plot_bottom, margin=shape.margin_left)
    names = [str(label) for label in series.labels]
    values = [f"{value:,}" for value in series.values]
    ax.set_ylim(len(names) - 0.5, -0.5)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)

    if shape.names_over_rows:
        ax.set_yticks([])
        sides = ROW_UNDER_NAME
        for row, name in enumerate(names):
            _text(ax, 0, row + ROW_NAME_OVER, name, shape.row_name_size, ha="left")
    else:
        sides = (-ROW_HEIGHT / 2, ROW_HEIGHT / 2)
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels(names, fontsize=shape.row_name_size, fontfamily=TEXT_FONT, color=TEXT)
        ax.tick_params(axis="y", pad=ROW_NAME_GAP_PT)
        fig.canvas.draw()
        widest = max(label.get_window_extent().width for label in ax.get_yticklabels())
        gap = ROW_NAME_GAP_PT * fig.dpi / 72
        left = shape.margin_left + (widest + gap) / fig.bbox.width
        bottom = shape.row_plot_bottom
        ax.set_position((left, bottom, 1 - shape.margin_left - left, shape.plot_top - bottom))

    # The widest row, its value's figures and all, ends at the plot's right side.
    width_of = _width_of(fig, shape.row_value_size, SEMIBOLD)
    gap_px = ROW_VALUE_GAP_PT * fig.dpi / 72
    plot_px = ax.get_window_extent().width
    ax.set_xlim(0, row_scale(series.values, [width_of(v) for v in values], plot_px, gap_px))

    radius_x, radius_y = _points(ax, ROUND_END_PT)
    value_gap = _points(ax, ROW_VALUE_GAP_PT)[0]
    for row, value in enumerate(series.values):
        outline = round_ended_bar(row + sides[0], row + sides[1], value, radius_y, radius_x)
        _bar(ax, outline[:, ::-1], GOLD)
        _text(
            ax,
            value + value_gap,
            row + (sides[0] + sides[1]) / 2,
            values[row],
            shape.row_value_size,
            ha="left",
            va="center",
            weight=SEMIBOLD,
        )
    _save(fig, output_dir, shape.files[series.name])


def plot_stories_per_series(
    series: Series, output_dir: Path, _span: tuple[int, int], shape: Shape
) -> None:
    """Rows: the titles in each Fantagraphics series."""
    subtitle = "The titles in each Fantagraphics series, covers and one-pagers among them"
    _rows(series, output_dir, shape, "Titles per Series", subtitle)


def plot_top_characters(
    series: Series, output_dir: Path, _span: tuple[int, int], shape: Shape
) -> None:
    """Rows: the characters tagged in the most stories."""
    subtitle = "The stories each appears in, leaving out Donald, Scrooge and the nephews"
    _rows(series, output_dir, shape, "The Supporting Cast", subtitle)


def cast_step(count: int) -> str:
    """Return the colour of a year a character is in this many stories of.

    Args:
        count: The stories: one or more.

    Returns:
        The colour of the last of CAST_STEPS the count comes up to.

    """
    return next(color for least, _name, color in reversed(CAST_STEPS) if count >= least)


def plot_cast_by_year(
    series: Series, output_dir: Path, span: tuple[int, int], shape: Shape
) -> None:
    """Draw a row for each character and a square for each year they are in a story of.

    The more stories, the brighter the square; the row ends in how many there are in
    all. Lines or columns to one scale had Magica's three a year under Gyro's 24.
    """
    subtitle = (
        "The stories each is in, by the year Barks submitted them, in the order the cast"
        " arrives; each row ends in its total"
    )
    legend = [name for _least, name, _color in CAST_STEPS]
    fig, ax = _figure(shape, "The Cast, by Year", subtitle, shape.year_plot_bottom, legend)
    names = [part.name for part in series.parts]
    totals = [sum(int(value or 0) for value in part.values) for part in series.parts]
    size = shape.row_name_size * CAST_NAME_SIZE

    # The names have their width at the left, and the totals theirs at the right.
    name_width = max(map(_width_of(fig, size), names))
    total_width = max(map(_width_of(fig, size, SEMIBOLD), map(str, totals)))
    gap = ROW_NAME_GAP_PT * fig.dpi / 72
    box = ax.get_position()
    sheet = fig.bbox.width
    left = shape.margin_left + (name_width + gap) / sheet
    right = 1 - shape.margin_right - (total_width + gap) / sheet
    ax.set_position((left, box.y0, right - left, box.height))

    ax.set_xlim(span[0] - 0.5, span[1] + 0.5)
    ax.set_ylim(len(names) - 0.5, -0.5)
    ax.set_xticks([y for y in range(span[0], span[1] + 1) if y % YEAR_TICK_STEP == 0])
    ax.set_yticks([])
    across, down = CAST_SQUARE
    years_a_point, rows_a_point = _points(ax, 1)
    down = min(down, across / years_a_point * CAST_SQUARE_TALL * rows_a_point)
    for row, part in enumerate(series.parts):
        ax.plot(ax.get_xlim(), [row, row], color=GRID, linewidth=1, zorder=1)
        for year, count in zip(series.labels, part.values, strict=True):
            if count:
                ax.add_patch(
                    Rectangle(
                        (int(year) - across / 2, row - down / 2),
                        across,
                        down,
                        fc=cast_step(int(count)),
                        ec="none",
                        zorder=3,
                    )
                )
        gap_years = _points(ax, ROW_NAME_GAP_PT)[0]
        _text(ax, ax.get_xlim()[0] - gap_years, row, part.name, size, ha="right", va="center")
        _text(
            ax,
            ax.get_xlim()[1] + gap_years,
            row,
            str(totals[row]),
            size,
            ha="left",
            va="center",
            weight=SEMIBOLD,
        )
    semibold_axis_figures(ax)
    _save(fig, output_dir, shape.files[series.name])


def plot_top_locations(
    series: Series, output_dir: Path, _span: tuple[int, int], shape: Shape
) -> None:
    """Rows: the places away from Duckburg the most stories are set in, each with those in it."""
    subtitle = (
        f"Of the {num_stories_away()} stories tagged with a place outside Duckburg; a place"
        " counts those set in the places within it"
    )
    if tied := locations_tied_with_the_last():
        verb = "has" if len(tied) == 1 else "have"
        subtitle += f". {_in_a_list(tied)} {verb} {series.values[-1]} too"
    _rows(series, output_dir, shape, "Where the Stories Go", subtitle)


PLOTTERS: dict[str, Callable[[Series, Path, tuple[int, int], Shape], None]] = {
    "stories_per_year": plot_stories_per_year,
    "pages_per_year": plot_pages_per_year,
    "payments_per_year": plot_payments_per_year,
    "payment_rate": plot_payment_rate,
    "payment_rate_then": plot_payment_rate_then,
    "stories_per_series": plot_stories_per_series,
    "top_characters": plot_top_characters,
    "cast_by_year": plot_cast_by_year,
    "top_locations": plot_top_locations,
}
assert PLOTTERS.keys() == CHART_FILES.keys()


# -- The speech charts: each draws one Series of speech_statistics ------------


def best_year(part: Part, years: Sequence[int | str]) -> tuple[int | str, float] | None:
    """Return the year a part's value is largest in, and the value; the first if several.

    Args:
        part: One voice's values, a year each; None where it has none.
        years: The years, as the part's series labels them.

    Returns:
        The year and the value, or None for a voice with no words in any year.

    """
    known = [(year, value) for year, value in zip(years, part.values, strict=True) if value]
    return max(known, key=lambda point: point[1]) if known else None


def best_years_in_words(series: Series, voices: Sequence[str]) -> str:
    """Say each voice's best year, for the line under the year-by-year chart's title.

    Args:
        series: The talk_by_year series.
        voices: The names of the voices to say it of, in order.

    Returns:
        "Donald has 51% of them in 1944, Uncle Scrooge 34% in 1963": the first
        voice with the verb, and a voice with no words left out. "" if none has any.

    """
    best = {part.name: best_year(part, series.labels) for part in series.parts}
    said = [(name, top) for name in voices if (top := best.get(name)) is not None]
    if not said:
        return ""
    (first, (first_year, first_share)), others = said[0], said[1:]
    return ", ".join(
        [
            f"{first} has {first_share:.0f}% of them in {first_year}",
            *(f"{name} {share:.0f}% in {year}" for name, (year, share) in others),
        ]
    )


def _shares_per_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    title: str,
    subtitle: str,
) -> None:
    """Lines: some voices' shares of each year's words, and their share together.

    A voice's line starts at its first word and ends in its name and last value, with
    room made for them to the right of the last year. The voices together are a broken
    line in the text's cream: a sum, and no voice more. A series of no years (a small
    index has none with thought enough) is an empty plot of the whole hundred.
    """
    years = [int(year) for year in series.labels]
    lines = [*series.parts, Part(ALL_THREE, series.values)]
    top = max(series.values, default=100.0)
    fig, ax = _year_figure(
        shape, title, subtitle, span, top, PERCENT, [line.name for line in lines]
    )
    ends = []
    for line in lines:
        color = VOICE_COLORS[line.name]
        together = line.name == ALL_THREE
        known = [
            (year, value)
            for year, value in zip(years, line.values, strict=True)
            if value is not None
        ]
        for run in consecutive_runs([year for year, _value in known]):
            ax.plot(
                [known[i][0] for i in run],
                [known[i][1] for i in run],
                color=color,
                linewidth=1.8 if together else 2.5,
                linestyle=(0, (2, 2.5)) if together else "solid",
                solid_capstyle="round",
                solid_joinstyle="round",
                dash_capstyle="round",
                marker="o" if len(run) == 1 else None,
                ms=6,
                zorder=2 if together else 3,
            )
        if known:  # a voice with no word in the index has no line, and no end to mark
            last_year, last = known[-1]
            ends.append(LineEnd(last_year, last, f"{line.name} {last:.0f}%", color))
    _make_room_beside(fig, ax, shape, ends)
    _ends_of_lines(fig, ax, shape, ends)
    _mark_events(fig, ax, series, shape)
    semibold_axis_figures(ax)
    _save(fig, output_dir, shape.files[series.name])


def plot_talk_by_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    *,
    left_out: Sequence[int],
) -> None:
    """Lines: the three main voices' shares of each year's words, and the three's together."""
    best_years = best_years_in_words(series, (DONALD.name, SCROOGE.name))
    subtitle = "Each one's share of the words of the year's stories" + (
        f"; {best_years}" if best_years else ""
    )
    subtitle = with_years_left_out(subtitle, series, left_out)
    _shares_per_year(series, output_dir, span, shape, "Who Talks, by Year", subtitle)


def plot_thought_by_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    *,
    left_out: Sequence[int],
) -> None:
    """Lines: the three main thinkers' shares of each year's words of thought."""
    best_years = best_years_in_words(series, (SCROOGE.name, GYRO.name))
    subtitle = (
        "Each one's share of the words in the year's thought bubbles, in the years with"
        f" {MIN_THOUGHT_WORDS} of them or more" + (f"; {best_years}" if best_years else "")
    )
    subtitle = with_years_left_out(subtitle, series, left_out)
    _shares_per_year(series, output_dir, span, shape, "Who Thinks, by Year", subtitle)


def plot_words_by_speaker(
    series: Series,
    output_dir: Path,
    _span: tuple[int, int],
    shape: Shape,
    *,
    words_in_all: int,
    not_indexed: Sequence[int] = (),
) -> None:
    """Rows: the words each voice says, of all the words of talk in the index."""
    leader, most = peak_of(series)
    subtitle = (
        f"The words each says, of the {words_in_all:,} in the balloons and captions;"
        f" {leader} says {100 * most / words_in_all:.0f} of every hundred"
    )
    subtitle = with_stories_not_counted(subtitle, not_indexed)
    _rows(series, output_dir, shape, "Who Does the Talking", subtitle)


def plot_thought_by_speaker(
    series: Series,
    output_dir: Path,
    _span: tuple[int, int],
    shape: Shape,
    *,
    thought_in_all: int,
    not_indexed: Sequence[int] = (),
) -> None:
    """Rows: the words each voice thinks, of all the words of thought in the index."""
    leader, most = peak_of(series)
    subtitle = (
        f"The words each thinks, of the {thought_in_all:,} in the thought bubbles;"
        f" {leader} thinks {100 * most / thought_in_all:.0f} of every hundred"
    )
    subtitle = with_stories_not_counted(subtitle, not_indexed)
    _rows(series, output_dir, shape, "Who Does the Thinking", subtitle)


def plot_dialogue_and_thought_by_year(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    *,
    left_out: Sequence[int],
) -> None:
    """Columns: each year's words of dialogue, and its words of thought on them."""
    dialogue, thought = (round(sum(v or 0 for v in part.values)) for part in series.parts)
    subtitle = (
        f"{dialogue:,} words in the speech balloons and {thought:,} in the thought bubbles,"
        " by the year Barks submitted each story"
    )
    subtitle = with_years_left_out(subtitle, series, left_out)
    _columns_per_year(series, output_dir, span, shape, "Dialogue and Thought, by Year", subtitle)


def plot_words_per_page(
    series: Series,
    output_dir: Path,
    span: tuple[int, int],
    shape: Shape,
    *,
    left_out: Sequence[int],
) -> None:
    """Columns: the words of talk on an average page of each year's stories."""
    subtitle = (
        "The words in the balloons and captions of an average page, by the year Barks"
        " submitted the story"
    )
    if series.labels:
        peak_year, peak = peak_of(series)
        subtitle += f"; {peak} of them in {peak_year}"
    subtitle = with_years_left_out(subtitle, series, left_out)
    _columns_per_year(series, output_dir, span, shape, "Words per Page", subtitle)


def plot_words_per_balloon(
    series: Series,
    output_dir: Path,
    _span: tuple[int, int],
    shape: Shape,
    *,
    not_indexed: Sequence[int] = (),
) -> None:
    """Rows: the words in each voice's average balloon."""
    subtitle = "The words in each one's average balloon, or caption, for the ten who say the most"
    subtitle = with_stories_not_counted(subtitle, not_indexed)
    _rows(series, output_dir, shape, "Words to the Balloon", subtitle)


def plot_talkiest_stories(
    series: Series,
    output_dir: Path,
    _span: tuple[int, int],
    shape: Shape,
    *,
    not_indexed: Sequence[int] = (),
) -> None:
    """Rows: the stories with the most words of talk to the page."""
    subtitle = (
        "The words in the balloons and captions of an average page, in the stories of"
        f" {MIN_STORY_PAGES} pages or more"
    )
    subtitle = with_stories_not_counted(subtitle, not_indexed)
    _rows(series, output_dir, shape, "The Talkiest Stories", subtitle)


def speech_plotters(
    words_in_all: int,
    thought_in_all: int,
    left_out: Sequence[int],
    not_indexed: Sequence[int] = (),
) -> dict[str, Callable[[Series, Path, tuple[int, int], Shape], None]]:
    """Return the speech charts' plotters by their series' names.

    Args:
        words_in_all: Every word of talk in the index, which one chart's line under
            its title gives the counts as part of.
        thought_in_all: Every word of thought in it, likewise.
        left_out: The years the by-year charts leave out, which each says under its
            title.
        not_indexed: The year of each story the index does not have, which each
            ranking says under its title.

    Returns:
        A plotter for each of SPEECH_CHART_FILES.

    """
    plotters = {
        "talk_by_year": partial(plot_talk_by_year, left_out=left_out),
        "words_by_speaker": partial(
            plot_words_by_speaker, words_in_all=words_in_all, not_indexed=not_indexed
        ),
        "thought_by_year": partial(plot_thought_by_year, left_out=left_out),
        "thought_by_speaker": partial(
            plot_thought_by_speaker, thought_in_all=thought_in_all, not_indexed=not_indexed
        ),
        "dialogue_and_thought_by_year": partial(
            plot_dialogue_and_thought_by_year, left_out=left_out
        ),
        "words_per_page": partial(plot_words_per_page, left_out=left_out),
        "words_per_balloon": partial(plot_words_per_balloon, not_indexed=not_indexed),
        "talkiest_stories": partial(plot_talkiest_stories, not_indexed=not_indexed),
    }
    assert plotters.keys() == SPEECH_CHART_FILES.keys()
    return plotters


# -- The circulation charts ----------------------------------------------------

# Two points of a line are joined where there is no long gap between them, and by a
# broken stretch where a year or two has no figure. Across a longer gap (the six
# years after 1953) nothing is drawn: a line there would be a decline nobody counted.
SOLID_WITHIN_YEARS: Final = 1.5
BROKEN_WITHIN_YEARS: Final = 4.0
# The lines drawn as their points alone, and those drawn broken from end to end.
DOTS_ALONE: Final = frozenset({DONALD_DUCK_PRINTED.name})
BROKEN_LINES: Final = frozenset({UNCLE_SCROOGE_PRINTED.name})
_A_MILLION: Final = 1_000_000
_YEAR_TICKS_EVERY_YEAR_UP_TO: Final = 10  # a span of more years has a tick every fifth


def joins(
    whens: Sequence[float], solid_within: float, broken_within: float
) -> list[tuple[int, bool]]:
    """Say which of a line's points are joined to the next, and how.

    Args:
        whens: Where each point is along the years, in order.
        solid_within: The most years between two points joined by a solid stretch.
        broken_within: The most between two joined at all; over the first, by a
            broken stretch.

    Returns:
        The index of each point that is joined to the one after it, and whether
        the stretch is solid.

    """
    joined = []
    for index, (here, there) in enumerate(pairwise(whens)):
        if there - here <= solid_within:
            joined.append((index, True))
        elif there - here <= broken_within:
            joined.append((index, False))
    return joined


def copies_in_short(copies: float) -> str:
    """Write a count of copies as the figures up a chart's side: "500K", "1.5M".

    Args:
        copies: The count.

    Returns:
        The count in thousands, or in millions from a million up; "0" for none.

    """
    if not copies:
        return "0"
    if copies >= _A_MILLION:
        return f"{copies / _A_MILLION:g}M"
    return f"{copies / 1000:g}K"


COPIES: Final = ticker.FuncFormatter(lambda copies, _position: copies_in_short(copies))


def credit_line(lines: Sequence[Line]) -> str:
    """Name where a chart's figures are from, in the order of SOURCES.

    Args:
        lines: The lines of the chart.

    Returns:
        "Sources: ..." naming each source a figure of the lines has, once.

    """
    used = {figure.source for line in lines for figure in line.figures}
    return "Sources: " + "; ".join(source for source in SOURCES if source in used) + "."


@dataclass(frozen=True, slots=True)
class CopiesNote:
    """A few words by a point of a circulation chart.

    The note is placed from the point by an offset in points, so it sits the same
    on a sheet of either shape.
    """

    when: float
    copies: float
    text: str
    dx: float = 0.0
    dy: float = 0.0
    ha: str = "center"
    va: str = "bottom"
    muted: bool = False
    bold: bool = False


def _draw_copies_line(ax: plt.Axes, line: Line) -> None:
    """Draw a line's points, and the stretches between those near enough to join.

    A point is a dot; one the source gives as a round figure is a ring.
    """
    color = COPIES_COLORS[line.name]
    broken_line = line.name in BROKEN_LINES
    whens = [figure.when for figure in line.figures]
    copies = [figure.copies for figure in line.figures]
    if line.name not in DOTS_ALONE:
        for index, solid in joins(whens, SOLID_WITHIN_YEARS, BROKEN_WITHIN_YEARS):
            whole = solid and not broken_line
            ax.plot(
                whens[index : index + 2],
                copies[index : index + 2],
                color=color,
                linewidth=2.5 if whole else 1.8,
                linestyle="solid" if whole else (0, (2, 2.5)),
                solid_capstyle="round",
                dash_capstyle="round",
                zorder=3,
            )
    for figure in line.figures:
        ax.plot(
            [figure.when],
            [figure.copies],
            "o",
            ms=7 if broken_line else 9,
            mfc=GROUND if figure.about else color,
            mec=color if figure.about else GROUND,
            mew=2,
            zorder=4,
        )


def _copies_chart(
    lines: Sequence[Line],
    span: tuple[int, int],
    output_dir: Path,
    filename: str,
    shape: Shape,
    *,
    title: str,
    subtitle: str,
    legend: Sequence[str],
    notes: Sequence[CopiesNote] = (),
    ends: Sequence[str] = (),
    room_at_start: float = 0.3,
    room_at_end: float = 0.3,
) -> None:
    """Draw a circulation chart: each line's points along the years, the price rise, the notes.

    A year is the width between two of the grid's years, with its name under its
    middle: an issue is at its month, and a year's figure at the year's middle.

    Args:
        lines: The lines to draw, each of COPIES_COLORS.
        span: The first and last year the chart shows.
        output_dir: The folder to write to.
        filename: The PNG's name.
        shape: The sheet's shape.
        title: The chart's title.
        subtitle: The line under it.
        legend: The names of the lines the legend lists.
        notes: The words to write by some of the points.
        ends: The names of the lines whose last point has its count written by it.
        room_at_start: The years of plot to leave before the first year, for a note
            beside a first point.
        room_at_end: The years to leave after the last year, for the last counts.

    """
    fig, ax = _figure(shape, title, subtitle, shape.year_plot_bottom, legend)
    # The credit goes under the years, and the plot's foot is raised to make room.
    width_of = _width_of(fig, shape.note_size)
    size_of = _size_of(fig, shape.note_size)
    credit = wrap_to_width(credit_line(lines), width_of, shape.plot_width * fig.bbox.width)
    credit_height = size_of(credit)[1] / fig.bbox.height
    fig.text(
        shape.margin_left,
        CREDIT_FOOT,
        credit,
        fontsize=shape.note_size,
        fontfamily=TEXT_FONT,
        color=MUTED,
        va="bottom",
        linespacing=LINE_SPACING,
    )
    left, bottom, width, height = ax.get_position().bounds
    ax.set_position((left, bottom + credit_height, width, height - credit_height))

    first, last = span
    top = max(figure.copies for line in lines for figure in line.figures)
    ax.set_xlim(first - room_at_start, last + 1 + room_at_end)
    ax.set_ylim(0, top * HEADROOM)
    step = 1 if last - first < _YEAR_TICKS_EVERY_YEAR_UP_TO else YEAR_TICK_STEP
    years = [year for year in range(first, last + 1) if year % step == 0]
    ax.set_xticks([year + 0.5 for year in years])
    ax.set_xticklabels([str(year) for year in years])
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=7, steps=[1, 2, 2.5, 5, 10]))
    ax.yaxis.set_major_formatter(COPIES)
    ax.yaxis.grid(visible=True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)

    price_rise = Figure(*PRICE_RISE, 0, "").when
    ax.axvline(price_rise, color=MUTED, linewidth=1, linestyle=(0, (1, 3)), zorder=2)
    ax.annotate(
        PRICE_RISE_NOTE,
        (price_rise, 0.985),
        xycoords=ax.get_xaxis_transform(),
        xytext=(7, 0),
        textcoords="offset points",
        fontsize=shape.note_size,
        fontfamily=TEXT_FONT,
        color=TEXT,
        ha="left",
        va="top",
        linespacing=LINE_SPACING,
        zorder=5,
    )
    for line in lines:
        _draw_copies_line(ax, line)
    for note in notes:
        ax.annotate(
            note.text,
            (note.when, note.copies),
            xytext=(note.dx, note.dy),
            textcoords="offset points",
            fontsize=shape.note_size,
            fontfamily=TEXT_FONT,
            fontweight=SEMIBOLD if note.bold else "normal",
            color=MUTED if note.muted else TEXT,
            ha=note.ha,
            va=note.va,
            linespacing=LINE_SPACING,
            zorder=5,
        )
    last_figures = [(line, line.figures[-1]) for line in lines if line.name in ends]
    _write_beside(
        ax,
        shape,
        [
            LineEnd(last.when, last.copies, f"{last.copies:,}", COPIES_COLORS[line.name])
            for line, last in last_figures
        ],
    )
    semibold_axis_figures(ax)
    _save(fig, output_dir, filename)


def dated_count(figure: Figure) -> str:
    """Write an issue's date over its count, for a note: "September 1953" and "3,038,000".

    Args:
        figure: A figure; one of a year and of no issue is dated by its year.

    Returns:
        The two lines.

    """
    date = f"{month_name[figure.month]} {figure.year}" if figure.month else f"{figure.year}"
    return f"{date}\n{figure.copies:,}"


def plot_copies_an_issue(
    series: Series, output_dir: Path, _span: tuple[int, int], shape: Shape
) -> None:
    """Points: the copies printed of Walt Disney's Comics, then sold, and the one-shots'."""
    lines = CIRCULATION_CHARTS[series.name]
    peak = max(WDCS_PRINTED.figures, key=lambda figure: figure.copies)
    fall = next(figure for figure in WDCS_PRINTED.figures if figure.year == PRICE_RISE[0])
    sold = WDCS_SOLD.figures[-1]
    first, *_others, after_the_war, in_1951 = DONALD_DUCK_PRINTED.figures
    subtitle = (
        "The copies printed of single issues of Walt Disney's Comics and Stories, and from"
        " 1960 the average sold of an issue. A ring is a round figure; a broken stretch"
        " crosses years that have none"
    )
    notes = (
        CopiesNote(peak.when, peak.copies, dated_count(peak), dy=9),
        CopiesNote(fall.when, fall.copies, dated_count(fall), dx=-10, ha="right", va="center"),
        CopiesNote(
            sold.when,
            sold.copies,
            f"{sold.copies:,}",
            dx=6,
            dy=-10,
            ha="right",
            va="top",
            bold=True,
        ),
        # In the six years with nothing to draw, over where a line would have run.
        CopiesNote(1957.0, peak.copies * 0.85, "1954 to 1959\nno figures", va="center", muted=True),
        CopiesNote(
            first.when,
            first.copies,
            "Donald Duck one-shots\nabout a million each",
            dx=-5,
            dy=-11,
            ha="left",
            va="top",
        ),
        CopiesNote(
            after_the_war.when,
            after_the_war.copies,
            "over 1.2 million",
            dx=10,
            dy=-4,
            ha="left",
            va="top",
        ),
        CopiesNote(
            in_1951.when,
            in_1951.copies,
            "Donald Duck, 1951\nwell over 2 million",
            dx=10,
            ha="left",
            va="center",
        ),
    )
    _copies_chart(
        lines,
        CIRCULATION_SPANS[series.name],
        output_dir,
        shape.files[series.name],
        shape,
        title="Copies an Issue",
        subtitle=subtitle,
        legend=[line.name for line in lines],
        notes=notes,
    )


def plot_copies_after_the_price_rise(
    series: Series, output_dir: Path, _span: tuple[int, int], shape: Shape
) -> None:
    """Lines: the copies sold of the two titles from 1960, and Uncle Scrooge's printed."""
    lines = CIRCULATION_CHARTS[series.name]
    scrooge, wdcs = UNCLE_SCROOGE_SOLD.figures[0], WDCS_SOLD.figures[0]
    most_printed = max(UNCLE_SCROOGE_PRINTED.figures, key=lambda figure: figure.copies)
    subtitle = (
        "The average copies sold of an issue, by the year of the publisher's statement. A"
        " broken stretch crosses the years with no figure"
    )
    notes = (
        CopiesNote(scrooge.when, scrooge.copies, f"{scrooge.copies:,}", dy=9),
        CopiesNote(wdcs.when, wdcs.copies, f"{wdcs.copies:,}", dx=-9, dy=-5, ha="right", va="top"),
        CopiesNote(most_printed.when, most_printed.copies, "Uncle Scrooge, copies printed", dy=9),
    )
    _copies_chart(
        lines,
        CIRCULATION_SPANS[series.name],
        output_dir,
        shape.files[series.name],
        shape,
        title="After the Price Rise",
        subtitle=subtitle,
        legend=[UNCLE_SCROOGE_SOLD.name, WDCS_SOLD.name],
        notes=notes,
        ends=[line.name for line in lines],
        room_at_start=0.85,
        room_at_end=0.75,
    )


CIRCULATION_PLOTTERS: dict[str, Callable[[Series, Path, tuple[int, int], Shape], None]] = {
    "copies_an_issue": plot_copies_an_issue,
    "copies_after_the_price_rise": plot_copies_after_the_price_rise,
}
assert CIRCULATION_PLOTTERS.keys() == CIRCULATION_CHART_FILES.keys()


# -- The word clouds ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Cloud:
    """A word cloud to draw: its file's key, what it says of itself, its words and weights."""

    key: str
    title: str
    subtitle: str
    weights: Mapping[str, float]


VOICE_CLOUD_SUBTITLE: Final = (
    "What this voice says more than the others do: the bigger a word, the more it is its own"
)
ERA_CLOUD_SUBTITLE: Final = (
    "What is said more in these years than in the others: the bigger a word, the more it is theirs"
)
SLANG_ERA_CLOUD_SUBTITLE: Final = (
    "The slang and exclamations said more in these years than in the others: the bigger a word,"
    " the more it is theirs"
)


def slang_clouds(bubbles: Sequence[Bubble], not_indexed: Sequence[int]) -> list[Cloud]:
    """Work out the clouds of the slang, the exclamations and the made-up words.

    Args:
        bubbles: The index's speech groups.
        not_indexed: The year of each story that is not in the index, ascending.

    Returns:
        The clouds in menu order, those of no words among them.

    """
    sections = read_slang_words()
    # The slang and the exclamations are looked for together, so that the DOGGONED of
    # "I'LL BE DOGGONED!" is one of them and not both.
    said = WordList(sections[SLANG_SECTION] | sections[EXCLAMATIONS_SECTION])
    in_stories = story_counts(bubbles, said)
    made_up = balloon_counts(bubbles, WordList(sections[MADE_UP_SECTION]))

    def of_section(key: str, label: str, what: str, section: str) -> Cloud:
        counts = Counter(
            {word: count for word, count in in_stories.items() if word in sections[section]}
        )
        leader = "".join(f": {word.upper()} is in {count}" for word, count in counts.most_common(1))
        subtitle = f"{what}, by how many stories each is in{leader}"
        return Cloud(
            key,
            label,
            with_stories_not_counted(subtitle, not_indexed),
            {word: count**COUNT_DAMPING for word, count in counts.items()},
        )

    return [
        of_section(SLANG_KEY, SLANG_LABEL, "The words and phrases of slang", SLANG_SECTION),
        *(
            Cloud(
                slang_era_key(era),
                f"The Slang of {era.label}",
                with_stories_not_counted(
                    SLANG_ERA_CLOUD_SUBTITLE, [year for year in not_indexed if era.holds(year)]
                ),
                slang_era_cloud(bubbles, said, era),
            )
            for era in SLANG_ERAS
        ),
        of_section(
            EXCLAMATIONS_KEY,
            EXCLAMATIONS_LABEL,
            "What they cry out",
            EXCLAMATIONS_SECTION,
        ),
        Cloud(
            MADE_UP_WORDS_KEY,
            MADE_UP_WORDS_LABEL,
            with_stories_not_counted(
                "Words and places of Duckburg's own, by how many balloons each is in", not_indexed
            ),
            {word: count**COUNT_DAMPING for word, count in made_up.items()},
        ),
    ]


def clouds_of(bubbles: Sequence[Bubble]) -> list[Cloud]:
    """Work out every word cloud there is something to draw of, in menu order.

    Args:
        bubbles: The index's speech groups.

    Returns:
        A cloud for each voice, one for the sound effects, one for the signs, those
        of the slang and one for each era, leaving out any with no words: an era the
        index has no story of.

    """
    not_indexed = [info.submitted_year for info in stories_not_indexed(bubbles)]
    clouds = [
        Cloud(
            voice.key,
            f"{voice.possessive} Words",
            VOICE_CLOUD_SUBTITLE,
            voice_cloud(bubbles, voice),
        )
        for voice in VOICES
    ]

    sounds = sound_effect_counts(bubbles)
    if sounds:
        loudest, in_effects = sounds.most_common(1)[0]
        clouds.append(
            Cloud(
                SOUND_EFFECTS_KEY,
                "The Sounds of Duckburg",
                with_stories_not_counted(
                    f"{len(sound_effects(bubbles)):,} sound effects, of {len(sounds):,} different"
                    f" words; {loudest} is lettered in {in_effects} of them",
                    not_indexed,
                ),
                {word: count**COUNT_DAMPING for word, count in sounds.items()},
            )
        )

    sign_words = sign_counts(bubbles)
    if sign_words:
        commonest, in_stories = sign_words.most_common(1)[0]
        clouds.append(
            Cloud(
                SIGNS_KEY,
                SIGNS_LABEL,
                with_stories_not_counted(
                    f"The words on {len(signs(bubbles)):,} signs, labels and headlines, less"
                    " the characters' names, by how many stories each is in:"
                    f" {commonest.upper()} is in {in_stories}",
                    not_indexed,
                ),
                {word: count**COUNT_DAMPING for word, count in sign_words.items()},
            )
        )

    clouds.extend(slang_clouds(bubbles, not_indexed))
    clouds.extend(
        Cloud(
            era.key,
            f"The Words of {era.label}",
            with_stories_not_counted(
                ERA_CLOUD_SUBTITLE, [year for year in not_indexed if era.holds(year)]
            ),
            era_cloud(bubbles, era),
        )
        for era in ERAS
    )
    return [cloud for cloud in clouds if cloud.weights]


def plot_cloud(cloud: Cloud, output_dir: Path, shape: Shape) -> None:
    """Draw a word cloud under its title, in the charts' colours and the hand-lettered face.

    The cloud is laid out at the size of the plot in pixels, so it is shown as it
    was laid out and not scaled. The same weights give the same cloud each run.
    """
    fig, ax = _figure(
        shape, cloud.title, cloud.subtitle, shape.row_plot_bottom, margin=shape.cloud_margin
    )
    plot = ax.get_window_extent()
    colors = random.Random(CLOUD_SEED)
    laid_out = WordCloud(
        width=round(plot.width),
        height=round(plot.height),
        max_words=MAX_CLOUD_WORDS,
        mode="RGBA",
        background_color=None,  # see-through, so the sheet's ground shows between the words
        font_path=str(CARL_BARKS_FONT_FILE),
        prefer_horizontal=CLOUD_HORIZONTAL,
        relative_scaling=CLOUD_RELATIVE_SCALING,
        margin=CLOUD_WORD_MARGIN_PX,
        random_state=CLOUD_SEED,
        color_func=lambda *_args, **_kwargs: colors.choice(CLOUD_PALETTE),
    ).generate_from_frequencies(
        # Words of one weight are laid out in the order given: by the alphabet, and
        # not as the weights happened to be gathered.
        {word.upper(): weight for word, weight in sorted(cloud.weights.items())}
    )
    ax.imshow(laid_out.to_array(), interpolation="nearest", aspect="auto")
    ax.axis("off")
    filename = cloud_file(cloud.key)
    _save(fig, output_dir, filename if shape is WIDE else page_chart_file(filename))


def year_span(series: Sequence[Series]) -> tuple[int, int]:
    """Return the first and last year any per-year series has a value for.

    Args:
        series: Every chart's series; those labelled by name are passed over.

    Returns:
        The earliest and the latest year.

    """
    years = [label for chart in series for label in chart.labels if isinstance(label, int)]
    return min(years), max(years)


# -- CLI entry point ---------------------------------------------------------


def main(
    output_dir: Annotated[
        Path,
        typer.Option(help="Directory to write the PNG files (will be created if absent)."),
    ],
    indexes_dir: Annotated[
        Path,
        typer.Option(
            help=(
                "The Barks Reader's Indexes directory: the speech charts and the word"
                " clouds are made from the search index in it."
            )
        ),
    ],
) -> None:
    """Generate the pre-rendered charts and word clouds of the Barks Reader's Statistics screen."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    output_dir = output_dir.expanduser()
    indexes_dir = indexes_dir.expanduser()
    # Read before anything is written: an index with no group types is refused, and
    # a folder of half the charts would look like a made one.
    bubbles = bubbles_from_stored_fields(SearchEngine(indexes_dir).iter_all_stored_fields())
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Generating statistics PNGs in: {output_dir}")

    series = all_series()
    span = year_span(series)
    speech = speech_series(bubbles)
    circulation = circulation_series()
    left_out = years_left_out(bubbles)
    # The by-year speech charts are of the years the index has whole, and no wider.
    speech_span = (span[0], max(charted_years(left_out), default=span[1]))
    plotters = {
        **PLOTTERS,
        **speech_plotters(
            spoken_words_in_all(bubbles),
            thought_words_in_all(bubbles),
            left_out,
            [info.submitted_year for info in stories_not_indexed(bubbles)],
        ),
        **CIRCULATION_PLOTTERS,
    }
    clouds = clouds_of(bubbles)
    for shape in SHAPES:
        for chart in [*series, *circulation]:
            plotters[chart.name](chart, output_dir, span, shape)
        for chart in speech:
            plotters[chart.name](chart, output_dir, speech_span, shape)
        for cloud in clouds:
            plot_cloud(cloud, output_dir, shape)
    sidecar = output_dir / CHART_DATA_FILE
    sidecar.write_text(dump_series([*series, *speech, *circulation]) + "\n", encoding="utf-8")
    print(f"  Wrote {sidecar}")

    print("Done.")


if __name__ == "__main__":
    typer.run(main)

"""The statistics generator draws every chart and cloud, and writes the charts' sidecar."""

# cspell:ignore flatnonzero markerfacecolor xydata

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

import generate_stats_images as gen
import numpy as np
import pytest
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO, SERIES_GG
from barks_fantagraphics.speech_types import BACKGROUND, DIALOGUE, NARRATION, SOUND_EFFECT, THOUGHT
from barks_fantagraphics.testing.whoosh_index import bubble_doc, build_test_index
from barks_reader.core import speech_statistics
from barks_reader.core.circulation_statistics import (
    BARRIER,
    CIRCULATION_CHART_FILES,
    CIRCULATION_CHARTS,
    DONALD_DUCK_PRINTED,
    PAGE_CIRCULATION_CHART_FILES,
    PRINTED,
    SHERMAN,
    STATEMENTS,
    UNCLE_SCROOGE_PRINTED,
    UNCLE_SCROOGE_SOLD,
    WDCS_PRINTED,
    WDCS_SOLD,
    Figure,
    Line,
    circulation_series,
)
from barks_reader.core.speech_statistics import (
    ALL_THREE,
    CLOUD_GLOB,
    DIALOGUE_WORDS,
    DONALD,
    EXCLAMATIONS_KEY,
    GYRO,
    MADE_UP_WORDS_KEY,
    NEPHEWS,
    PAGE_SPEECH_CHART_FILES,
    SCROOGE,
    SIGNS_KEY,
    SLANG_KEY,
    SOUND_EFFECTS_KEY,
    SPEECH_CHART_FILES,
    THE_THINKERS,
    THE_THREE,
    THOUGHT_WORDS,
    Bubble,
    NoGroupTypesError,
    Voice,
    bubbles_from_stored_fields,
    cloud_file,
    speech_series,
    talk_by_year,
    thought_by_year,
)
from barks_reader.core.statistics_series import (
    CHART_DATA_FILE,
    CHART_FILES,
    CHART_GROUND,
    ONE_PAGE,
    PAGE_CHART_FILES,
    ROLES,
    SCRIPT_AND_ART,
    Part,
    Series,
    all_series,
    load_series,
    page_chart_file,
    payment_rate,
    stories_per_year,
)
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

_SPAN = (1942, 1973)
ANDES = "Lost in the Andes!"  # submitted in 1948
POOR_OLD_MAN = "Only a Poor Old Man"  # 1951
# What the small index below has the words to make a cloud of.
_CLOUD_KEYS = (
    "donald",
    "nephews",
    "scrooge",
    SOUND_EFFECTS_KEY,
    SIGNS_KEY,
    EXCLAMATIONS_KEY,  # Donald's "GOSH!": there is no slang
    MADE_UP_WORDS_KEY,  # the caption's "PLAIN AWFUL"
    "1947-50",
    "1951-55",
)
_EVERY_CHART = [
    *CHART_FILES.values(),
    *PAGE_CHART_FILES.values(),
    *SPEECH_CHART_FILES.values(),
    *PAGE_SPEECH_CHART_FILES.values(),
    *CIRCULATION_CHART_FILES.values(),
    *PAGE_CIRCULATION_CHART_FILES.values(),
]
_EVERY_CLOUD = [
    name for key in _CLOUD_KEYS for name in (cloud_file(key), page_chart_file(cloud_file(key)))
]


def _group(
    title: str, volume: str, page: int, group: int, speaker: str, text: str, kind: str = DIALOGUE
) -> dict[str, str]:
    return bubble_doc(
        title,
        text.lower(),
        fanta_vol=volume,
        fanta_page=f"{page:03d}",
        content_id=str(group),
        speaker=speaker,
        content_raw=text,
        type=kind,
    )


def _speech_docs(kind: str = DIALOGUE) -> list[dict[str, str]]:
    """Return a small index: two stories, the three voices, a noise, a sign and a caption."""
    docs = []
    for page in range(41, 50):  # nine pages of a story of 1948
        docs.append(_group(ANDES, "7", page, 0, "Donald", "GOSH! SQUARE EGGS!", kind))
        docs.append(_group(ANDES, "7", page, 1, "Huey", "UNCA [b]DONALD![/b]", kind))
    docs.append(_group(ANDES, "7", 41, 2, "", "CRASH! BANG!", SOUND_EFFECT))
    docs.append(_group(ANDES, "7", 41, 3, "narrator", "PLAIN AWFUL, PERU", NARRATION))
    docs.append(_group(ANDES, "7", 42, 2, "", "DUCKBURG MUSEUM", BACKGROUND))
    docs.extend(
        _group(POOR_OLD_MAN, "12", page, 0, "Scrooge", "MY MONEY BIN!", THOUGHT)
        for page in range(10, 18)  # eight of a story of 1951
    )
    return docs


def _bubbles() -> list[Bubble]:
    return bubbles_from_stored_fields(_speech_docs())


@dataclass(frozen=True, slots=True)
class _Plot:
    """What a sheet had on it as it was saved: where its plot was, and the lines on the plot."""

    box: tuple[float, float, float, float]  # left, foot, right and top, in parts of the sheet
    lines: list[tuple[str, list[tuple[float, float]]]]  # each line's colour and its points
    under_title: str  # the line under the title, as it is broken
    figures: list[tuple[str, float, float]]  # what is written on it, and where, in pixels


_PLOTS: dict[Path, _Plot] = {}


@pytest.fixture(scope="module", autouse=True)
def _plots_on_record() -> Iterator[None]:
    """Keep what each sheet's plot had on it: an image has only its pixels to tell.

    A legend's swatch is the colour of the line it names, so a line that was never
    drawn cannot be missed in the image as a whole.
    """
    save = gen._save  # noqa: SLF001

    def save_and_record(fig: gen.plt.Figure, output_dir: Path, filename: str) -> None:
        (ax,) = fig.axes
        _PLOTS[output_dir / filename] = _Plot(
            ax.get_position().extents,
            [
                (
                    # A lone dot has no stretch to it, and its colour is its face's.
                    gen.to_hex(
                        line.get_markerfacecolor()
                        if line.get_linestyle() == "None"
                        else line.get_color()
                    ),
                    [(float(x), float(y)) for x, y in np.asarray(line.get_xydata())],
                )
                for line in ax.get_lines()
            ],
            fig.texts[1].get_text(),
            [
                (text.get_text(), float(x), float(y))
                for text in ax.texts
                for x, y in [text.get_transform().transform(text.get_position())]
            ],
        )
        save(fig, output_dir, filename)

    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(gen, "_save", save_and_record)
        yield
    _PLOTS.clear()


@pytest.fixture(scope="module", autouse=True)
def _every_year_is_charted() -> Iterator[None]:
    """Let in the years of the small index, none of which has all its stories."""
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(speech_statistics, "MAX_SHARE_OF_PAGES_MISSING", 1.0)
        yield


@pytest.fixture(scope="module")
def indexes(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build a small index whose every group has its type."""
    return build_test_index(tmp_path_factory.mktemp("Indexes"), _speech_docs())


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, indexes: Path) -> Path:
    """Run the generator once into a folder, for the tests that only look at what it made."""
    folder = tmp_path_factory.mktemp("Statistics")
    gen.main(folder, indexes)
    return folder


class TestMain:
    def test_writes_every_chart_every_cloud_and_the_sidecar(self, made: Path) -> None:
        pngs = sorted(p.name for p in made.glob("*.png"))
        assert pngs == sorted([*_EVERY_CHART, *_EVERY_CLOUD])
        for name in pngs:
            with Image.open(made / name) as image:
                assert image.size[0] > 1000  # noqa: PLR2004
        assert sorted(p.name for p in made.iterdir() if p.suffix != ".png") == [CHART_DATA_FILE]

    def test_each_image_is_drawn_wide_and_in_the_shape_of_a_page(self, made: Path) -> None:
        wide_files = [
            *CHART_FILES.values(),
            *SPEECH_CHART_FILES.values(),
            *CIRCULATION_CHART_FILES.values(),
        ]
        wide_files += [cloud_file(key) for key in _CLOUD_KEYS]
        for name in wide_files:
            with Image.open(made / name) as wide:
                assert wide.size[0] > wide.size[1], name
            with Image.open(made / page_chart_file(name)) as page:
                # A comic page's shape, near enough to fill the spread's right-hand page.
                assert 1.4 < page.size[1] / page.size[0] < 1.6, name  # noqa: PLR2004

    def test_the_sidecar_has_the_corpus_the_speech_then_the_circulation_charts(
        self, made: Path
    ) -> None:
        written = load_series((made / CHART_DATA_FILE).read_text(encoding="utf-8"))

        assert written == [*all_series(), *speech_series(_bubbles()), *circulation_series()]
        assert [series.name for series in written] == [
            *CHART_FILES,
            *SPEECH_CHART_FILES,
            *CIRCULATION_CHART_FILES,
        ]

    def test_every_image_is_drawn_on_the_ground_the_screen_paints(self, made: Path) -> None:
        # The screen fills the window round an image with CHART_GROUND: one drawn on
        # any other colour would show as a panel with bands beside it. The clouds
        # were once on white.
        ground = tuple(round(channel * 255) for channel in CHART_GROUND[:3])
        for name in [*_EVERY_CHART, *_EVERY_CLOUD]:
            with Image.open(made / name) as image:
                rgb = image.convert("RGB")
                width, height = rgb.size
                corners = [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)]
                assert [rgb.getpixel(corner) for corner in corners] == [ground] * 4, name

    def test_a_cloud_with_no_words_is_not_drawn(self, made: Path) -> None:
        # Gyro says nothing in the small index, and it has no story of the sixties.
        drawn = {path.name for path in made.glob(CLOUD_GLOB)}

        assert drawn == set(_EVERY_CLOUD)
        assert cloud_file("gyro") not in drawn
        assert cloud_file("1960-63") not in drawn

    def test_a_quoted_tilde_is_the_home_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("USERPROFILE", str(tmp_path))
        monkeypatch.chdir(tmp_path)
        (tmp_path / "Indexes").mkdir()
        build_test_index(tmp_path / "Indexes", _speech_docs())

        gen.main(Path("~/Statistics"), Path("~/Indexes"))

        assert (tmp_path / "Statistics" / CHART_DATA_FILE).is_file()
        assert not (tmp_path / "~").exists()

    def test_an_index_built_before_the_types_is_refused_and_nothing_is_written(
        self, tmp_path: Path
    ) -> None:
        # A folder of half the charts would look like a made one.
        indexes = tmp_path / "Indexes"
        indexes.mkdir()
        build_test_index(indexes, _speech_docs(kind=""))
        output = tmp_path / "Statistics"

        with pytest.raises(NoGroupTypesError, match="Rebuild the index"):
            gen.main(output, indexes)

        assert not output.exists()


class TestPlotters:
    def test_one_plotter_per_chart(self) -> None:
        assert gen.PLOTTERS.keys() == CHART_FILES.keys()
        assert gen.speech_plotters(1, 1, ()).keys() == SPEECH_CHART_FILES.keys()
        assert gen.CIRCULATION_PLOTTERS.keys() == CIRCULATION_CHART_FILES.keys()

    def test_the_per_year_charts_share_the_years_of_every_series(self) -> None:
        # The pay series stop at 1971; the stories go on to 1973.
        assert gen.year_span(all_series()) == _SPAN
        assert gen.year_span([Series("s", (1950, 1944), (1, 2)), Series("t", ("a",), (3,))]) == (
            1944,
            1950,
        )

    def test_an_event_is_a_year_with_stories(self) -> None:
        years = stories_per_year().labels
        assert all(event.year in years for event in gen.EVENTS)
        assert gen.SCRIPT_YEARS[0] > max(event.year for event in gen.EVENTS)
        assert gen.SCRIPT_YEARS[1] == _SPAN[1]

    def test_a_chart_has_the_notes_of_every_chart_and_its_own(self) -> None:
        assert gen.events_for("payment_rate") == gen.EVENTS
        assert [(event.year, event.note) for event in gen.events_for("stories_per_year")] == [
            (1947, "Scrooge arrives"),
            (1950, "Ten-pagers paused"),
            (1960, "Drawing others' scripts"),
            (1966, "Barks retires"),
        ]
        assert [(event.year, event.note) for event in gen.events_for("pages_per_year")] == [
            (1946, "Paper shortage eases"),
            (1947, "Scrooge arrives"),
            (1959, "Drawing others' scripts"),
            (1966, "Barks retires"),
        ]

    def test_a_note_is_headed_with_its_year_or_the_years_it_is_of(self) -> None:
        assert gen.Event(1947, "Scrooge arrives").text == "1947\nScrooge arrives"
        assert gen.Event(1960, "Drawing", "1959 and 1960").text == "1959 and 1960\nDrawing"

    @pytest.mark.parametrize("name", ["stories_per_year", "pages_per_year"])
    def test_a_note_is_clear_of_the_peaks_figure(self, made: Path, name: str) -> None:
        # The note of 1959 and 1960 stands beside the peak, and its foot was on the "53".
        series = next(series for series in all_series() if series.name == name)
        for shape in gen.SHAPES:
            at = {text: y for text, _x, y in _PLOTS[made / shape.files[name]].figures}
            note = next(y for text, y in at.items() if text.endswith("others' scripts"))
            peak = at[f"{max(series.values):,}"]
            assert note - peak >= shape.value_size * gen.CHART_DPI / 72, shape.name

    def test_the_locations_chart_names_the_places_tied_with_its_last(self, made: Path) -> None:
        for shape in gen.SHAPES:
            words = _PLOTS[made / shape.files["top_locations"]].under_title.split()
            assert " ".join(words).endswith(". Australia, Greece and Indo-China have 4 too"), (
                shape.name
            )

    @pytest.mark.parametrize(
        ("count", "name"),
        [
            (1, "1 story"),
            (2, "2 or 3"),
            (3, "2 or 3"),
            (4, "4 to 7"),
            (7, "4 to 7"),
            (24, "8 or more"),
        ],
    )
    def test_a_characters_year_has_the_colour_its_stories_come_up_to(
        self, count: int, name: str
    ) -> None:
        assert gen.cast_step(count) == gen.SWATCH_COLORS[name]

    def test_the_cast_chart_names_each_character_beside_its_total(self, made: Path) -> None:
        top = next(series for series in all_series() if series.name == "top_characters")
        for shape in gen.SHAPES:
            drawn = _PLOTS[made / shape.files["cast_by_year"]].figures
            row_of = {text: round(y) for text, _x, y in drawn if not text.isdigit()}
            total_on = {round(y): text for text, _x, y in drawn if text.isdigit()}
            assert {name: total_on[y] for name, y in row_of.items()} == {
                str(name): str(count) for name, count in zip(top.labels, top.values, strict=True)
            }

    def test_a_pay_rate_ending_at_its_peak_near_enough_has_one_figure(self, made: Path) -> None:
        # $45.59 in 1964 was written across the note of 1966, over a line ending at $45.50.
        for shape in gen.SHAPES:
            then = [t for t, _x, _y in _PLOTS[made / shape.files["payment_rate_then"]].figures]
            assert {t for t in then if t.startswith("$")} == {"$45.50", "$34.00", "$11.50"}
            now = [t for t, _x, _y in _PLOTS[made / shape.files["payment_rate"]].figures]
            assert len([t for t in now if t.startswith("$")]) == 4  # noqa: PLR2004

    def test_a_chart_that_stops_before_the_years_of_scripts_does_not_note_them(
        self, tmp_path: Path
    ) -> None:
        short = Series("stories_per_year", (1942, 1943, 1944), (3, 14, 13))
        gen.plot_stories_per_year(short, tmp_path, (1942, 1944), gen.WIDE)
        written = _PLOTS[tmp_path / CHART_FILES["stories_per_year"]].figures
        assert [text for text, _x, _y in written] == ["14"]

    def test_a_charts_own_note_is_on_a_year_it_has(self) -> None:
        # A note on a year its chart has no value for is not drawn at all.
        by_name = {series.name: series for series in all_series()}
        assert gen.CHART_EVENTS.keys() <= by_name.keys() | SPEECH_CHART_FILES.keys()
        for name, events in gen.CHART_EVENTS.items():
            for event in events:
                assert event.year < gen.SCRIPT_YEARS[0], (name, event)
                if name in by_name:  # a speech chart's years are the index's, not known here
                    assert event.year in by_name[name].labels, (name, event)

    def test_gyros_own_stories_begin_in_the_year_the_thinking_chart_notes(self) -> None:
        submitted = [
            info.comic_book_info.submitted_year
            for info in ALL_FANTA_COMIC_BOOK_INFO.values()
            if info.series_name == SERIES_GG
        ]
        (event,) = gen.CHART_EVENTS["thought_by_year"]

        assert (event.year, event.note) == (min(submitted), "Gyro's own stories begin")
        assert [e.year for e in gen.events_for("thought_by_year")] == [1947, event.year, 1966]

    def test_a_series_with_one_lone_year_is_drawn(self, tmp_path: Path) -> None:
        # A run of one year has no line to draw: it is a dot.
        lone = Series("payment_rate", (1942, 1943, 1950), (10.0, 20.0, 15.0))
        gen.plot_payment_rate(lone, tmp_path, (1942, 1950), gen.WIDE)
        assert (tmp_path / CHART_FILES["payment_rate"]).is_file()

    def test_the_shapes_write_to_their_own_files(self) -> None:
        assert gen.SHAPES == (gen.WIDE, gen.PAGE)
        assert gen.WIDE.files == {**CHART_FILES, **SPEECH_CHART_FILES, **CIRCULATION_CHART_FILES}
        assert gen.PAGE.files == {
            **PAGE_CHART_FILES,
            **PAGE_SPEECH_CHART_FILES,
            **PAGE_CIRCULATION_CHART_FILES,
        }
        assert gen.WIDE.width > gen.WIDE.height
        assert gen.PAGE.height > gen.PAGE.width
        assert (gen.WIDE.names_over_rows, gen.PAGE.names_over_rows) == (False, True)

    def test_the_plot_is_between_the_margins(self) -> None:
        assert gen.WIDE.plot_width == pytest.approx(0.90)
        assert gen.PAGE.plot_width == pytest.approx(0.855)

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_a_cloud_has_a_narrower_margin_than_a_charts_left_one(self, shape: gen.Shape) -> None:
        # A cloud has no figures beside it, and the sheet's width is its to fill.
        assert shape.margin_right <= shape.cloud_margin < shape.margin_left


def _one_a_letter(text: str) -> float:
    """Measure a line as its letters, each a unit wide."""
    return float(len(text))


class TestWrapToWidth:
    @pytest.mark.parametrize(
        ("text", "width", "wrapped"),
        [
            ("", 5, ""),
            ("one", 5, "one"),
            ("one two", 7, "one two"),
            ("one two", 6, "one\ntwo"),
            ("one two three four", 9, "one two\nthree\nfour"),
            ("one two three four", 10, "one two\nthree four"),
            ("a mountain b", 4, "a\nmountain\nb"),
            ("one  two", 7, "one two"),
        ],
    )
    def test_lines_break_between_words(self, text: str, width: float, wrapped: str) -> None:
        assert gen.wrap_to_width(text, _one_a_letter, width) == wrapped

    def test_the_breaks_a_text_has_are_kept(self) -> None:
        wrapped = gen.wrap_to_width("1969 to 1973\nmostly these scripts", _one_a_letter, 12)
        assert wrapped == "1969 to 1973\nmostly these\nscripts"

    def test_a_line_that_fits_exactly_is_not_broken(self) -> None:
        assert gen.wrap_to_width("abc def", _one_a_letter, 7) == "abc def"
        assert gen.wrap_to_width("abc def", _one_a_letter, 6.99) == "abc\ndef"


class TestWrapEvenly:
    def test_a_line_that_fits_stays_one_line(self) -> None:
        assert gen.wrap_evenly("one two three", _one_a_letter, 20) == "one two three"

    def test_the_last_line_is_not_left_a_word(self) -> None:
        # Filled a line at a time this was "the titles of each series among" over "them".
        text = "the titles of each series among them"
        assert gen.wrap_to_width(text, _one_a_letter, 31) == (
            "the titles of each series among\nthem"
        )
        assert gen.wrap_evenly(text, _one_a_letter, 31) == "the titles of each\nseries among them"

    def test_it_takes_no_more_lines_than_filling_them_would(self) -> None:
        text = "aa bb cc dd ee ff gg hh"
        filled = gen.wrap_to_width(text, _one_a_letter, 11)
        even = gen.wrap_evenly(text, _one_a_letter, 11)
        assert even.count("\n") == filled.count("\n") == 1
        assert max(map(len, even.split("\n"))) <= 11  # noqa: PLR2004


class TestNoteMiddle:
    def test_a_note_with_room_is_over_its_year(self) -> None:
        assert gen.note_middle(1947, 2.0, 1941.5, 1968.2) == 1947  # noqa: PLR2004

    def test_a_note_is_moved_clear_of_the_shaded_years(self) -> None:
        assert gen.note_middle(1966, 3.0, 1941.5, 1968.2) == pytest.approx(1965.2)

    def test_a_note_is_moved_clear_of_the_plots_left_side(self) -> None:
        assert gen.note_middle(1943, 3.0, 1941.5, 1968.2) == pytest.approx(1944.5)

    def test_the_right_limit_wins(self) -> None:
        assert gen.note_middle(1950, 6.0, 1945.0, 1955.0) == pytest.approx(1949.0)


class TestConsecutiveRuns:
    def test_the_pay_rate_breaks_at_the_years_with_no_amount(self) -> None:
        # The line once ran from 1966 to 1969 through two years of no record.
        years = [int(year) for year in payment_rate().labels]
        runs = [[years[i] for i in run] for run in gen.consecutive_runs(years)]
        assert [(run[0], run[-1]) for run in runs] == [(1942, 1966), (1969, 1971)]

    @pytest.mark.parametrize(
        ("years", "runs"),
        [
            ([], []),
            ([1950], [[0]]),
            ([1950, 1951, 1952], [[0, 1, 2]]),
            ([1950, 1952], [[0], [1]]),
            ([1950, 1951, 1953, 1954, 1960], [[0, 1], [2, 3], [4]]),
        ],
    )
    def test_runs(self, years: list[int], runs: list[list[int]]) -> None:
        assert gen.consecutive_runs(years) == runs


class TestYearsInWords:
    @pytest.mark.parametrize(
        ("years", "words"),
        [
            ([], ""),
            ([1967], "1967"),
            ([1967, 1968], "1967 or 1968"),
            ([1967, 1968, 1972, 1973], "1967, 1968, 1972 or 1973"),
        ],
    )
    def test_year_list(self, years: list[int], words: str) -> None:
        assert gen.year_list(years) == words

    def test_years_without_a_value(self) -> None:
        series = Series("s", (1942, 1944), (1, 2))
        assert gen.years_without(series, (1942, 1945)) == [1943, 1945]
        assert gen.years_without(series, (1942, 1942)) == []

    def test_the_pay_charts_name_the_years_with_no_amount(self) -> None:
        assert gen._missing_amounts(payment_rate(), _SPAN) == (  # noqa: SLF001
            " No amount is recorded for 1967, 1968, 1972 or 1973."
        )
        assert gen._missing_amounts(payment_rate(), _SPAN, (1970, 1971)) == (  # noqa: SLF001
            " No amount is recorded for 1967, 1968, 1972 or 1973, and only part of 1970 and 1971."
        )
        assert gen._missing_amounts(stories_per_year(), _SPAN) == ""  # noqa: SLF001

    @pytest.mark.parametrize(
        ("years", "words"),
        [
            ([], ""),
            ([1963], "1963"),
            ([1951, 1963], "1951 and 1963"),
            ([1962, 1963], "1962 to 1963"),
            (
                [1951, *range(1962, 1969), *range(1970, 1974)],
                "1951, 1962 to 1968 and 1970 to 1973",
            ),
        ],
    )
    def test_year_runs(self, years: list[int], words: str) -> None:
        assert gen.year_runs(years) == words


class TestTheYearsLeftOut:
    def test_the_line_under_a_title_names_them(self) -> None:
        series = Series("s", (1961, 1964, 1966), (1, 2, 3))
        assert gen.with_years_left_out("Some words", series, ()) == "Some words"
        assert gen.with_years_left_out("Some words", series, (1962, 1963, 1965)) == (
            "Some words. Left out, as their stories are not all in the search index yet:"
            " 1962 to 1963 and 1965"
        )

    def test_a_chart_that_stops_before_them_all_says_so(self) -> None:
        series = Series("s", (1960, 1961), (1, 2))
        assert gen.with_years_left_out("Some words", series, (1962, 1963, 1965)) == (
            "Some words. It stops at 1961, as the later stories are not all in the search index yet"
        )

    @pytest.mark.parametrize(
        ("years", "words"),
        [
            ([1951], "1 story of 1951"),
            ([1962, 1962, 1963], "3 stories of 1962 to 1963"),
            ([1951, *[1962] * 40], "41 stories, nearly all from 1962 on,"),
            ([1951, *[1962] * 9], "10 stories of 1951 to 1962"),  # one in ten is no stray
        ],
    )
    def test_the_stories_not_counted(self, years: list[int], words: str) -> None:
        assert gen.with_stories_not_counted("Some words", []) == "Some words"
        assert gen.with_stories_not_counted("Some words", years) == (
            f"Some words. Not counted: {words} not in the search index yet"
        )

    def test_every_ranking_of_the_speech_says_what_is_not_counted(self, tmp_path: Path) -> None:
        series = {chart.name: chart for chart in speech_series(_bubbles())}
        saying = []
        for name, plot in gen.speech_plotters(100, 100, (), [1963, 1964]).items():
            plot(series[name], tmp_path, _SPAN, gen.WIDE)
            words = " ".join(_PLOTS[tmp_path / gen.WIDE.files[name]].under_title.split())
            if words.endswith("Not counted: 2 stories of 1963 to 1964 not in the search index yet"):
                saying.append(name)

        assert saying == [
            "words_by_speaker",
            "thought_by_speaker",
            "words_per_balloon",
            "talkiest_stories",
        ]

    def test_every_by_year_speech_chart_names_them_and_no_other_does(self, tmp_path: Path) -> None:
        series = {chart.name: chart for chart in speech_series(_bubbles())}
        naming = []
        for name, plot in gen.speech_plotters(100, 100, (1943, 1944)).items():
            plot(series[name], tmp_path, _SPAN, gen.WIDE)
            words = " ".join(_PLOTS[tmp_path / gen.WIDE.files[name]].under_title.split())
            if words.endswith("not all in the search index yet: 1943 to 1944"):
                naming.append(name)

        assert naming == [
            "talk_by_year",
            "thought_by_year",
            "dialogue_and_thought_by_year",
            "words_per_page",
        ]

    def test_an_index_with_no_whole_year_has_its_by_year_charts_drawn_empty(
        self, tmp_path: Path, indexes: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(speech_statistics, "MAX_SHARE_OF_PAGES_MISSING", 0.1)

        gen.main(tmp_path, indexes)

        for name in ("talk_by_year", "dialogue_and_thought_by_year", "words_per_page"):
            drawn = _PLOTS[tmp_path / gen.WIDE.files[name]]
            assert drawn.lines == [], name
            assert "Left out" in drawn.under_title, name
        assert not _plot_has_colour(tmp_path / gen.WIDE.files["words_per_page"], gen.GOLD)


class TestPeak:
    def test_the_first_of_equal_peaks(self) -> None:
        assert gen.peak_of(Series("s", (1942, 1943, 1944), (3, 7, 7))) == (1943, 7)

    def test_the_stories_peak(self) -> None:
        assert gen.peak_of(stories_per_year()) == (1959, 53)


class TestRoundEndedBar:
    def test_a_tall_bar_has_its_corners_at_the_radius(self) -> None:
        outline = gen.round_ended_bar(1.0, 3.0, 10.0, 0.5, 2.0)
        expected = [
            (1.0, 0.0),
            (1.0, 8.0),
            (1.0, 10.0),
            (1.5, 10.0),
            (2.5, 10.0),
            (3.0, 10.0),
            (3.0, 8.0),
            (3.0, 0.0),
            (1.0, 0.0),
        ]
        assert [tuple(point) for point in outline.tolist()] == expected
        assert len(outline) == len(gen._ROUND_ENDED_CODES)  # noqa: SLF001

    def test_a_bar_shorter_than_the_radius_stays_its_own_height(self) -> None:
        # Its corners shrink in proportion: it never dips below zero nor rises past its value.
        outline = gen.round_ended_bar(1.0, 3.0, 1.0, 0.5, 2.0)
        assert outline[:, 1].min() == 0.0
        assert outline[:, 1].max() == 1.0
        assert outline[1].tolist() == [1.0, 0.0]
        assert outline[3].tolist() == [1.25, 1.0]

    def test_a_bar_narrower_than_two_radii_is_a_round_top(self) -> None:
        outline = gen.round_ended_bar(0.0, 1.0, 10.0, 1.0, 2.0)
        assert outline[3].tolist() == outline[4].tolist() == [0.5, 10.0]
        assert outline[1].tolist() == [0.0, 9.0]

    def test_a_row_is_the_same_outline_turned(self) -> None:
        outline = gen.round_ended_bar(1.0, 3.0, 10.0, 0.5, 2.0)
        assert np.array_equal(outline[:, ::-1][:, 0], outline[:, 1])


class TestAxisFigures:
    @pytest.mark.parametrize(
        ("format_figure", "amount", "figure"),
        [
            (gen.COUNTS, 1200.0, "1,200"),
            (gen.DOLLARS, 450.0, "$450"),
            (gen.THOUSANDS_OF_DOLLARS, 160000.0, "$160K"),
            (gen.THOUSANDS_OF_DOLLARS, 0.0, "$0"),
        ],
    )
    def test_figures(
        self, format_figure: Callable[[float, int], str], amount: float, figure: str
    ) -> None:
        assert format_figure(amount, 0) == figure


class TestStackedSpans:
    def test_one_part_stands_on_the_ground(self) -> None:
        assert gen.stacked_spans([5], 0.2) == [(0, 5)]

    def test_parts_stand_one_on_another_with_ground_between(self) -> None:
        assert gen.stacked_spans([5, 3, 2], 0.2) == [(0, 5), (5.2, 8), (8.2, 10)]

    def test_the_top_is_the_total(self) -> None:
        assert gen.stacked_spans([5, 3, 2], 0.2)[-1][1] == 10  # noqa: PLR2004

    def test_a_part_of_nothing_has_no_height_and_takes_no_gap(self) -> None:
        spans = gen.stacked_spans([5, 0, 2], 0.2)
        assert spans == [(0, 5), (5, 5), (5.2, 7)]
        assert gen.stacked_spans([0, None, 2], 0.2) == [(0, 0), (0, 0), (0, 2)]

    def test_a_thin_part_keeps_all_its_height(self) -> None:
        # Under twice the gap: the gap would be half of it or more.
        assert gen.stacked_spans([5, 0.3], 0.2) == [(0, 5), (5, 5.3)]
        assert gen.stacked_spans([5, 0.4], 0.2) == [(0, 5), (5.2, 5.4)]


def _side_gaps(path: Path, shape: gen.Shape) -> tuple[int, int]:
    """Return the bare sheet left and right of what is drawn under the title, in pixels."""
    with Image.open(path) as image:
        rgb = np.asarray(image.convert("RGB")).astype(int)
    height, width = rgb.shape[:2]
    drawn = np.abs(rgb - gen.sheet_ground(width, height).astype(int)).sum(axis=2) > 40  # noqa: PLR2004
    columns = np.flatnonzero(drawn[round(height * (1 - shape.plot_top)) :].any(axis=0))
    return int(columns[0]), int(width - 1 - columns[-1])


class TestCentring:
    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    @pytest.mark.parametrize(
        "name", ["stories_per_series", "top_characters", "words_by_speaker", "thought_by_speaker"]
    )
    def test_a_chart_of_rows_is_in_the_middle_of_its_sheet(
        self, made: Path, shape: gen.Shape, name: str
    ) -> None:
        # The names start at the left margin and the widest row's figures end as far
        # from the right side: on a page they once ran nearly to the sheet's side.
        left, right = _side_gaps(made / shape.files[name], shape)

        assert abs(left - right) <= 8  # noqa: PLR2004
        assert left == pytest.approx(shape.margin_left * shape.width * gen.CHART_DPI, abs=8)

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_a_clouds_plot_is_in_the_middle_of_its_sheet(
        self, tmp_path: Path, shape: gen.Shape
    ) -> None:
        # Between the two margins it sat to the right: the left one is the wider.
        words = {f"word{n}": 1.0 + n for n in range(60)}
        gen.plot_cloud(gen.Cloud("donald", "Donald's Words", "", words), tmp_path, shape)
        file = "cloud_donald.png" if shape is gen.WIDE else "cloud_donald-page.png"

        left, right = _side_gaps(tmp_path / file, shape)

        margin = shape.cloud_margin * shape.width * gen.CHART_DPI
        assert margin - 1 <= left <= margin + 40
        assert margin - 1 <= right <= margin + 40


class TestRowScale:
    def test_the_widest_row_ends_at_the_plots_side(self) -> None:
        scale = gen.row_scale([100.0], [50.0], plot_width=500.0, gap=10.0)

        bar = 100.0 / scale * 500.0
        assert bar + 10.0 + 50.0 == pytest.approx(500.0)

    def test_a_short_bar_with_long_figures_can_be_the_widest_row(self) -> None:
        # The scale is set by whichever row reaches furthest, not by the longest bar.
        by_the_longest_bar = gen.row_scale([100.0], [20.0], plot_width=500.0, gap=10.0)

        scale = gen.row_scale([100.0, 90.0], [20.0, 200.0], plot_width=500.0, gap=10.0)

        assert scale > by_the_longest_bar
        assert 90.0 / scale * 500.0 + 10.0 + 200.0 == pytest.approx(500.0)

    def test_every_row_is_within_the_plot(self) -> None:
        values, widths = [178832.0, 150526.0, 5011.0], [95.0, 95.0, 70.0]

        scale = gen.row_scale(values, widths, plot_width=1094.0, gap=12.5)

        for value, width in zip(values, widths, strict=True):
            assert value / scale * 1094.0 + 12.5 + width <= 1094.0 + 1e-6


class TestAxisFiguresWeight:
    def test_the_figures_along_both_axes_are_semibold(self) -> None:
        fig = gen.plt.figure()
        ax = fig.add_axes((0.1, 0.1, 0.8, 0.8))
        ax.set_xticks([1945, 1950])
        ax.set_yticks([0, 15, 30])

        gen.semibold_axis_figures(ax)

        weights = {
            label.get_fontweight() for label in (*ax.get_xticklabels(), *ax.get_yticklabels())
        }
        gen.plt.close(fig)
        assert weights == {gen.SEMIBOLD}

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_a_per_year_chart_has_figures_in_the_axis_colour(
        self, made: Path, shape: gen.Shape
    ) -> None:
        assert gen.AXIS not in (gen.TEXT, gen.MUTED, gen.GOLD, gen.BLUE, gen.ACCENT)
        for name in (
            "stories_per_year",
            "thought_by_year",
            "dialogue_and_thought_by_year",
            *CIRCULATION_CHART_FILES,
        ):
            assert _has_colour(made / shape.files[name], gen.AXIS), name
        # A chart of rows has no axis, and so no figures in that colour.
        assert not _has_colour(made / shape.files["top_characters"], gen.AXIS)


class TestSheetGround:
    def test_every_side_is_the_ground_the_screen_paints(self) -> None:
        # The bands the screen paints beside an image join it with no seam.
        sheet = gen.sheet_ground(40, 30)
        ground = tuple(round(channel * 255) for channel in CHART_GROUND[:3])

        assert sheet.shape == (30, 40, 3)
        assert sheet.dtype == np.uint8
        for side in (sheet[0], sheet[-1], sheet[:, 0], sheet[:, -1]):
            assert (side == ground).all()

    def test_the_middle_is_the_glow(self) -> None:
        sheet = gen.sheet_ground(41, 31)

        assert gen.to_hex(sheet[15, 20] / 255).upper() == gen.GLOW

    def test_it_lightens_steadily_from_a_side_to_the_middle(self) -> None:
        row = gen.sheet_ground(41, 31)[15].astype(int).sum(axis=1)

        toward_the_middle = row[:21]
        assert (np.diff(toward_the_middle) >= 0).all()
        assert toward_the_middle[-1] > toward_the_middle[0]
        assert (row == row[::-1]).all()  # and the same from the other side


def _is_patch(pixels: np.ndarray, colour: str) -> bool:
    wanted = tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))
    return int((pixels == wanted).all(axis=-1).sum()) > 200  # noqa: PLR2004


def _has_colour(path: Path, colour: str) -> bool:
    """Say whether an image has a fair patch of exactly this colour, its legend's or not."""
    with Image.open(path) as image:
        return _is_patch(np.asarray(image.convert("RGB")), colour)


def _plot_has_colour(path: Path, colour: str) -> bool:
    """Say whether an image has a fair patch of exactly this colour on its plot.

    The title, the line under it and the legend are over the plot, and not looked at.
    """
    left, foot, right, top = _PLOTS[path].box
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGB"))
    height, width = pixels.shape[:2]
    rows = slice(round(height * (1 - top)), round(height * (1 - foot)))
    return _is_patch(pixels[rows, round(width * left) : round(width * right)], colour)


def _assert_line_drawn(
    path: Path, colour: str, years: Sequence[int | str], values: Sequence[float | None]
) -> None:
    """Check a line of this colour has every value, and joins each year to the next."""
    known = [
        (float(year), float(value))
        for year, value in zip(years, values, strict=True)
        if value is not None
    ]
    assert known, "no value to look for"
    drawn = [points for of_line, points in _PLOTS[path].lines if of_line == colour.lower()]
    assert set(known) <= {point for points in drawn for point in points}
    joined = {pair for points in drawn for pair in pairwise(points)}
    assert joined == {(a, b) for a, b in pairwise(known) if b[0] == a[0] + 1}


class TestTheRolesColours:
    def test_each_role_has_a_colour_of_its_own(self) -> None:
        assert tuple(gen.ROLE_COLORS) == ROLES
        assert len(set(gen.ROLE_COLORS.values())) == len(ROLES)
        assert gen.ROLE_COLORS[SCRIPT_AND_ART] == gen.GOLD

    def test_a_per_year_chart_is_drawn_in_every_roles_colour(self, made: Path) -> None:
        for files in (CHART_FILES, PAGE_CHART_FILES):
            for name in ("stories_per_year", "pages_per_year", "payments_per_year", "payment_rate"):
                for role in ROLES:
                    drawn = made / files[name]
                    assert _plot_has_colour(drawn, gen.ROLE_COLORS[role]), (name, role)
            # A ranked chart is of no role: it is all in the gold.
            assert _plot_has_colour(made / files["top_characters"], gen.GOLD)
            assert not _has_colour(made / files["top_characters"], gen.BLUE)
            assert not _has_colour(made / files["top_characters"], gen.ACCENT)

    def test_a_series_with_no_parts_is_drawn_whole_in_the_gold(self, tmp_path: Path) -> None:
        whole = Series("stories_per_year", (1942, 1943, 1944), (3, 14, 13))
        gen.plot_stories_per_year(whole, tmp_path, (1942, 1944), gen.WIDE)
        drawn = tmp_path / CHART_FILES["stories_per_year"]
        assert _plot_has_colour(drawn, gen.GOLD)
        assert not _has_colour(drawn, gen.BLUE)

    def test_the_pay_rate_has_a_line_of_every_roles_values(self, made: Path) -> None:
        rate = payment_rate()
        assert [part.name for part in rate.parts] == list(ROLES)
        for files in (CHART_FILES, PAGE_CHART_FILES):
            for part in rate.parts:
                _assert_line_drawn(
                    made / files["payment_rate"],
                    gen.ROLE_COLORS[part.name],
                    rate.labels,
                    part.values,
                )


class TestTheVoicesColours:
    def test_each_line_has_a_colour_of_its_own(self) -> None:
        lines = [*(voice.name for voice in THE_THREE), GYRO.name, ALL_THREE]

        assert list(gen.VOICE_COLORS) == lines
        assert len(set(gen.VOICE_COLORS.values())) == len(lines)
        # Scrooge in his coat's red, Donald in his sailor suit's blue.
        assert gen.VOICE_COLORS[SCROOGE.name] == gen.ACCENT
        assert gen.VOICE_COLORS[DONALD.name] == gen.BLUE

    def test_every_thinker_has_a_line_and_one_voice_is_one_colour_on_both_charts(self) -> None:
        assert {voice.name for voice in THE_THINKERS} <= gen.VOICE_COLORS.keys()
        # Gyro's green is his alone: the gold stays the nephews'.
        assert gen.VOICE_COLORS[GYRO.name] == gen.GREEN
        assert gen.GREEN not in (gen.GOLD, gen.BLUE, gen.ACCENT, gen.TEXT)

    def test_a_legend_has_a_colour_for_every_role_line_and_kind_of_words(self) -> None:
        steps = [name for _least, name, _color in gen.CAST_STEPS]
        groups = (ROLES, [ONE_PAGE], steps, gen.VOICE_COLORS, gen.KIND_COLORS, gen.COPIES_COLORS)
        assert gen.SWATCH_COLORS.keys() == {name for group in groups for name in group}
        assert gen.KIND_COLORS == {DIALOGUE_WORDS: gen.GOLD, THOUGHT_WORDS: gen.BLUE}
        # No name is a swatch of two colours.
        assert len(gen.SWATCH_COLORS) == sum(len(group) for group in groups)
        assert gen.ONE_PAGE_COLOR not in gen.ROLE_COLORS.values()

    def test_gyro_has_no_line_on_the_chart_of_who_talks(self, made: Path) -> None:
        for files in (SPEECH_CHART_FILES, PAGE_SPEECH_CHART_FILES):
            assert not _has_colour(made / files["talk_by_year"], gen.GREEN)

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    @pytest.mark.parametrize(
        ("name", "plot", "voices"),
        [
            ("talk_by_year", gen.plot_talk_by_year, THE_THREE),
            ("thought_by_year", gen.plot_thought_by_year, THE_THINKERS),
        ],
        ids=["talk", "thought"],
    )
    def test_a_year_by_year_chart_has_every_voices_line_and_the_threes(
        self,
        tmp_path: Path,
        shape: gen.Shape,
        name: str,
        plot: Callable[..., None],
        voices: Sequence[Voice],
    ) -> None:
        first, second, third = (voice.name for voice in voices)
        series = Series(
            name,
            (1950, 1951, 1955, 1956),
            (90.0, 85.0, 80.0, 95.0),
            (
                Part(first, (60.0, 50.0, 40.0, 30.0)),
                Part(second, (30.0, 35.0, 20.0, 25.0)),
                Part(third, (None, None, 20.0, 40.0)),
            ),
        )

        plot(series, tmp_path, _SPAN, shape, left_out=())

        drawn = tmp_path / shape.files[name]
        for line in (*series.parts, Part(ALL_THREE, series.values)):
            _assert_line_drawn(drawn, gen.VOICE_COLORS[line.name], series.labels, line.values)

    def test_a_thinking_chart_of_no_years_is_drawn_empty(self, made: Path, tmp_path: Path) -> None:
        # The small index has no year with thought enough: a sheet with its title,
        # its legend and no line.
        assert thought_by_year(_bubbles()).labels == ()
        for files in (SPEECH_CHART_FILES, PAGE_SPEECH_CHART_FILES):
            drawn = made / files["thought_by_year"]
            assert _has_colour(drawn, gen.GREEN)  # the legend's swatch
            assert _PLOTS[drawn].lines == []
            assert _has_colour(drawn, gen.AXIS)

        gen.plot_thought_by_year(thought_by_year([]), tmp_path, _SPAN, gen.WIDE, left_out=())
        assert (tmp_path / SPEECH_CHART_FILES["thought_by_year"]).is_file()

    def test_the_dialogue_and_thought_columns_are_in_the_two_kinds_colours(
        self, made: Path
    ) -> None:
        for files in (SPEECH_CHART_FILES, PAGE_SPEECH_CHART_FILES):
            drawn = made / files["dialogue_and_thought_by_year"]
            for kind, colour in gen.KIND_COLORS.items():
                assert _plot_has_colour(drawn, colour), kind
            assert not _has_colour(drawn, gen.ACCENT)

    def test_a_ranked_speech_chart_is_all_in_the_gold(self, made: Path) -> None:
        for name in (
            "words_by_speaker",
            "thought_by_speaker",
            "words_per_balloon",
            "talkiest_stories",
        ):
            drawn = made / SPEECH_CHART_FILES[name]
            assert _plot_has_colour(drawn, gen.GOLD), name
            assert not _has_colour(drawn, gen.BLUE), name

    def test_a_cloud_is_drawn_in_the_charts_colours(self, made: Path) -> None:
        drawn = made / cloud_file("1947-50")

        assert any(_plot_has_colour(drawn, colour) for colour in set(gen.CLOUD_PALETTE))
        assert set(gen.CLOUD_PALETTE) == {gen.GOLD, gen.TEXT, gen.BLUE, gen.ACCENT}


class TestJoins:
    def test_points_a_year_apart_are_joined_by_a_solid_stretch(self) -> None:
        assert gen.joins([1963.5, 1964.5, 1965.5], 1.5, 4.0) == [(0, True), (1, True)]

    def test_points_a_few_years_apart_are_joined_by_a_broken_one(self) -> None:
        # No statement gave a figure for 1961 or 1962.
        assert gen.joins([1960.5, 1963.5, 1964.5], 1.5, 4.0) == [(0, False), (1, True)]

    def test_points_many_years_apart_are_not_joined(self) -> None:
        # The six years after the peak of 1953, with no figure at all.
        assert gen.joins([1952.7, 1953.7, 1960.75, 1961.75], 1.5, 4.0) == [(0, True), (2, True)]

    def test_a_gap_of_just_the_most_is_still_joined(self) -> None:
        assert gen.joins([1950.0, 1951.5, 1955.5], 1.5, 4.0) == [(0, True), (1, False)]

    def test_one_point_or_none_has_nothing_to_join(self) -> None:
        assert gen.joins([1950.0], 1.5, 4.0) == []
        assert gen.joins([], 1.5, 4.0) == []

    def test_the_printed_figures_break_only_after_the_peak(self) -> None:
        whens = [figure.when for figure in WDCS_PRINTED.figures]
        joined = gen.joins(whens, gen.SOLID_WITHIN_YEARS, gen.BROKEN_WITHIN_YEARS)

        peak = max(range(len(whens)), key=lambda i: WDCS_PRINTED.figures[i].copies)
        assert [index for index, _solid in joined] == [
            index for index in range(len(whens) - 1) if index != peak
        ]


class TestCopiesInShort:
    @pytest.mark.parametrize(
        ("copies", "written"),
        [
            (0, "0"),
            (250_000, "250K"),
            (800_000, "800K"),
            (1_000_000, "1M"),
            (1_250_000, "1.25M"),
            (3_000_000, "3M"),
        ],
    )
    def test_thousands_under_a_million_and_millions_from_there(
        self, copies: int, written: str
    ) -> None:
        assert gen.copies_in_short(copies) == written
        assert gen.COPIES(copies, 0) == written


class TestSpreadApart:
    def test_none_is_under_the_floor_and_those_over_it_move_up(self) -> None:
        assert gen.spread_apart([0.0], 4.0, floor=2.0) == [2.0]
        assert gen.spread_apart([35.0], 4.0, floor=2.0) == [35.0]
        assert gen.spread_apart([0.0, 0.0, 5.0, 40.0], 4.0, floor=2.0) == [2.0, 6.0, 10.0, 40.0]

    def test_heights_far_enough_apart_stay_where_they_are(self) -> None:
        assert gen.spread_apart([10.0, 50.0, 30.0], 5.0) == [10.0, 50.0, 30.0]

    def test_two_too_near_are_moved_apart_about_their_middle(self) -> None:
        assert gen.spread_apart([30.0, 26.0], 10.0) == [33.0, 23.0]

    def test_a_move_that_crowds_the_next_one_moves_that_too(self) -> None:
        spread = gen.spread_apart([10.0, 11.0, 12.0], 4.0)

        assert spread == [7.0, 11.0, 15.0]

    def test_a_stack_that_reaches_a_height_beyond_it_takes_that_in_too(self) -> None:
        # The pair's upper one would be written at 14, within 6 of the 17.
        assert gen.spread_apart([10.0, 12.0, 17.0], 6.0) == [7.0, 13.0, 19.0]

    def test_a_height_just_clear_of_a_stack_stays_where_it_is(self) -> None:
        assert gen.spread_apart([10.0, 12.0, 20.0], 6.0) == [8.0, 14.0, 20.0]

    def test_one_height_or_none_is_left_alone(self) -> None:
        assert gen.spread_apart([7.0], 3.0) == [7.0]
        assert gen.spread_apart([], 3.0) == []


class TestTheCirculationCharts:
    def test_each_line_has_a_colour_and_no_two_of_one_chart_share_one(self) -> None:
        for lines in CIRCULATION_CHARTS.values():
            colours = [gen.COPIES_COLORS[line.name] for line in lines]
            assert len(set(colours)) == len(lines)
        # One title is one colour on both charts.
        assert gen.COPIES_COLORS[WDCS_SOLD.name] == gen.GREEN
        assert gen.COPIES_COLORS[UNCLE_SCROOGE_SOLD.name] == gen.ACCENT
        assert gen.COPIES_COLORS[DONALD_DUCK_PRINTED.name] == gen.BLUE

    def test_a_line_drawn_by_its_points_alone_or_broken_is_one_of_the_lines(self) -> None:
        assert gen.COPIES_COLORS.keys() >= gen.DOTS_ALONE | gen.BROKEN_LINES
        assert not gen.DOTS_ALONE & gen.BROKEN_LINES

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_each_chart_is_drawn_in_its_lines_colours(self, made: Path, shape: gen.Shape) -> None:
        rise = made / shape.files["copies_an_issue"]
        fall = made / shape.files["copies_after_the_price_rise"]

        for colour in (gen.GOLD, gen.GREEN, gen.BLUE):
            assert _plot_has_colour(rise, colour), colour
        assert not _has_colour(rise, gen.ACCENT)
        for colour in (gen.GREEN, gen.ACCENT, gen.PALE_RED):
            assert _plot_has_colour(fall, colour), colour
        assert not _has_colour(fall, gen.BLUE)

    def test_the_credit_names_each_source_of_the_lines_once(self) -> None:
        assert gen.credit_line(CIRCULATION_CHARTS["copies_an_issue"]) == (
            f"Sources: {BARRIER}; {SHERMAN}; {STATEMENTS}."
        )
        assert gen.credit_line([UNCLE_SCROOGE_SOLD, UNCLE_SCROOGE_PRINTED]) == (
            f"Sources: {STATEMENTS}."
        )

    def test_a_note_dates_an_issue_by_its_month_and_a_year_by_itself(self) -> None:
        assert gen.dated_count(Figure(1953, 9, 3_038_000, SHERMAN)) == "September 1953\n3,038,000"
        assert gen.dated_count(Figure(1960, None, 1_004_901, STATEMENTS)) == "1960\n1,004,901"

    def test_a_chart_of_other_figures_is_drawn(self, tmp_path: Path) -> None:
        # A ring, a broken stretch, a gap too long to join and a line of one point.
        printed = Line(
            WDCS_PRINTED.name,
            PRINTED,
            (
                Figure(1960, 3, 900_000, BARRIER, about=True),
                Figure(1962, 6, 700_000, BARRIER),
                Figure(1966, 9, 100_000, BARRIER),
            ),
        )
        sold = Line(WDCS_SOLD.name, PRINTED, (Figure(1963, None, 450_000, STATEMENTS),))

        gen._copies_chart(  # noqa: SLF001
            [printed, sold],
            (1960, 1966),
            tmp_path,
            "other.png",
            gen.WIDE,
            title="Other Figures",
            subtitle="Three figures and one",
            legend=[printed.name, sold.name],
            notes=[gen.CopiesNote(1962.5, 700_000, "a note", muted=True, bold=True)],
            ends=[printed.name, sold.name],
        )

        drawn = tmp_path / "other.png"
        assert _plot_has_colour(drawn, gen.GOLD)
        (lone,) = sold.figures  # one dot is no patch: it is looked for by its place
        green = [points for colour, points in _PLOTS[drawn].lines if colour == gen.GREEN.lower()]
        assert [(lone.when, float(lone.copies))] in green

    def test_a_legend_too_wide_for_a_page_goes_onto_a_second_row(self) -> None:
        names = [line.name for line in CIRCULATION_CHARTS["copies_an_issue"]]
        feet = {}
        for shape in gen.SHAPES:
            fig = gen.plt.figure(figsize=(shape.width, shape.height), dpi=gen.CHART_DPI)
            top = fig.bbox.height * shape.plot_top
            feet[shape.name] = (
                gen._legend(fig, shape, names[:1], top),  # noqa: SLF001
                gen._legend(fig, shape, names, top),  # noqa: SLF001
            )
            gen.plt.close(fig)

        one_row, three_names = feet[gen.WIDE.name]
        assert three_names == one_row
        one_row, three_names = feet[gen.PAGE.name]
        assert three_names < one_row

    def test_uncle_scrooges_printed_line_is_named_on_the_chart_and_not_in_the_legend(self) -> None:
        # Its swatch would be a tint of the red beside the red.
        assert UNCLE_SCROOGE_PRINTED.name in gen.BROKEN_LINES
        assert gen.COPIES_COLORS[UNCLE_SCROOGE_PRINTED.name] == gen.PALE_RED


class TestTheEndsOfLines:
    @staticmethod
    def _drawn(
        tmp_path: Path, shape: gen.Shape, last_year: int, lasts: tuple[float, float, float]
    ) -> dict[str, list[tuple[float, float]]]:
        """Draw who talks to its last year; return where each percentage is written."""
        years = (last_year - 1, last_year)
        parts = tuple(
            Part(voice.name, (30.0, last)) for voice, last in zip(THE_THREE, lasts, strict=True)
        )
        series = Series("talk_by_year", years, (90.0, 85.0), parts)
        gen.plot_talk_by_year(series, tmp_path, _SPAN, shape, left_out=())
        written: dict[str, list[tuple[float, float]]] = {}
        for text, x, y in _PLOTS[tmp_path / shape.files["talk_by_year"]].figures:
            written.setdefault(text.rsplit(" ", 1)[-1], []).append((x, y))
        return written

    @pytest.mark.parametrize("last_year", [1961, 1973], ids=["beside", "over"])
    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_two_lines_that_end_together_have_their_values_apart(
        self, tmp_path: Path, shape: gen.Shape, last_year: int
    ) -> None:
        written = self._drawn(tmp_path, shape, last_year, (16.0, 48.0, 16.0))

        (first, second), (alone,) = written["16%"], written["48%"]
        line_height = shape.value_size * gen.CHART_DPI / 72
        assert abs(first[1] - second[1]) >= line_height
        assert first[0] == second[0]  # one over the other, in line with the third
        assert alone[0] == first[0]

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_a_line_ends_in_its_name_and_there_is_room_for_it(
        self, tmp_path: Path, shape: gen.Shape
    ) -> None:
        self._drawn(tmp_path, shape, 1973, (16.0, 48.0, 30.0))

        plot = _PLOTS[tmp_path / shape.files["talk_by_year"]]
        at = {text: x for text, x, _y in plot.figures}
        assert {"Donald 16%", "The nephews 48%", "Uncle Scrooge 30%", "All three 85%"} <= at.keys()
        # Sixteen letters, each near half as wide as it is tall, end within the plot.
        width = 0.5 * len("Uncle Scrooge 30%") * shape.value_size * gen.CHART_DPI / 72
        right = plot.box[2] * shape.width * gen.CHART_DPI
        assert at["Uncle Scrooge 30%"] + width <= right

    @pytest.mark.parametrize("shape", gen.SHAPES, ids=lambda shape: shape.name)
    def test_lines_that_end_on_the_axis_have_their_values_over_it_and_apart(
        self, tmp_path: Path, shape: gen.Shape
    ) -> None:
        low, high = sorted(
            y for _x, y in self._drawn(tmp_path, shape, 1961, (0.0, 48.0, 0.0))["0%"]
        )

        half_a_line = shape.value_size * gen.CHART_DPI / 72 / 2
        axis = _PLOTS[tmp_path / shape.files["talk_by_year"]].box[1]
        assert low >= axis * shape.height * gen.CHART_DPI + half_a_line - 1
        assert high - low >= 2 * half_a_line


class TestBestYears:
    SERIES = Series(
        "talk_by_year",
        (1944, 1947, 1963),
        (80.0, 70.0, 60.0),
        (
            Part(DONALD.name, (51.0, 40.0, 51.0)),
            Part(NEPHEWS.name, (None, None, None)),
            Part(SCROOGE.name, (None, 4.4, 34.4)),
        ),
    )

    def test_the_first_of_a_voices_equal_best_years(self) -> None:
        assert gen.best_year(self.SERIES.parts[0], self.SERIES.labels) == (1944, 51.0)

    def test_a_year_before_a_voices_first_word_is_not_its_best(self) -> None:
        assert gen.best_year(self.SERIES.parts[2], self.SERIES.labels) == (1963, 34.4)

    def test_a_voice_with_no_words_has_no_best_year(self) -> None:
        assert gen.best_year(self.SERIES.parts[1], self.SERIES.labels) is None
        assert gen.best_year(Part("x", (0.0, None, 0.0)), self.SERIES.labels) is None

    def test_the_best_years_in_words(self) -> None:
        words = gen.best_years_in_words(self.SERIES, (DONALD.name, SCROOGE.name))

        assert words == "Donald has 51% of them in 1944, Uncle Scrooge 34% in 1963"

    def test_a_voice_with_no_words_is_left_out_of_them(self) -> None:
        assert gen.best_years_in_words(self.SERIES, (NEPHEWS.name, SCROOGE.name)) == (
            "Uncle Scrooge has 34% of them in 1963"
        )
        assert gen.best_years_in_words(self.SERIES, (NEPHEWS.name,)) == ""

    def test_a_year_by_year_chart_of_one_voice_alone_is_drawn(self, tmp_path: Path) -> None:
        # An index Scrooge and the nephews say nothing in: no line for them, and no end.
        series = talk_by_year([Bubble(ANDES, ("7", "041"), "Donald", DIALOGUE, "SQUARE EGGS!")])

        gen.plot_talk_by_year(series, tmp_path, (1942, 1973), gen.WIDE, left_out=())

        assert (tmp_path / SPEECH_CHART_FILES["talk_by_year"]).is_file()


class TestTitleFit:
    def test_a_title_that_fits_is_left_as_it_is(self) -> None:
        assert gen.title_fit(800.0, 1000.0) == 1.0
        assert gen.title_fit(1000.0, 1000.0) == 1.0

    def test_a_title_too_wide_is_made_smaller_to_its_room(self) -> None:
        assert gen.title_fit(1250.0, 1000.0) == pytest.approx(0.8)

    def test_a_title_of_no_width_is_left_as_it_is(self) -> None:
        assert gen.title_fit(0.0, 1000.0) == 1.0

    def test_the_longest_title_is_within_the_sheet_in_the_shape_of_a_page(
        self, tmp_path: Path
    ) -> None:
        # "Gladstone Gander's Words" ran off the side of the page-shaped sheet.
        cloud = gen.Cloud("gladstone", "Gladstone Gander's Words", "", {"luck": 2.0, "lucky": 1.0})

        gen.plot_cloud(cloud, tmp_path, gen.PAGE)

        with Image.open(tmp_path / "cloud_gladstone-page.png") as image:
            rgb = np.asarray(image.convert("RGB"))
        height, width = rgb.shape[:2]
        margin = round(width * 0.04)
        bare = gen.sheet_ground(width, height)
        assert (rgb[:, -margin:] == bare[:, -margin:]).all()


class TestClouds:
    def test_a_cloud_is_the_same_however_its_weights_were_gathered(self, tmp_path: Path) -> None:
        # Words of one weight are laid out in the order given; the sound words were
        # counted in an order that changed from run to run, and so was their cloud.
        words = [f"word{n}" for n in range(40)]
        one_way = dict.fromkeys(words, 1.0)
        another = dict.fromkeys(reversed(words), 1.0)

        for folder, gathered in (("one", one_way), ("other", another)):
            (tmp_path / folder).mkdir()
            gen.plot_cloud(gen.Cloud("donald", "Words", "", gathered), tmp_path / folder, gen.WIDE)

        drawn = [
            (tmp_path / folder / "cloud_donald.png").read_bytes() for folder in ("one", "other")
        ]
        assert drawn[0] == drawn[1]

    def test_a_cloud_shows_the_sheets_ground_between_its_words(self, tmp_path: Path) -> None:
        # The cloud is laid out on nothing, not on a block of the ground's colour:
        # in the lighter middle of the sheet the block would show.
        gen.plot_cloud(gen.Cloud("donald", "Donald's Words", "", {"kids": 2.0}), tmp_path, gen.WIDE)

        with Image.open(tmp_path / "cloud_donald.png") as image:
            rgb = np.asarray(image.convert("RGB"))
        bare = gen.sheet_ground(rgb.shape[1], rgb.shape[0])
        lighter = (bare != bare[0, 0]).any(axis=2)  # where the sheet is not its sides' colour
        as_the_sides = (rgb == bare[0, 0]).all(axis=2) & lighter
        as_the_sheet = (rgb == bare).all(axis=2) & lighter
        # A word's soft edge may pass through the sides' colour: a few pixels, not a block.
        assert as_the_sides.sum() < 50  # noqa: PLR2004
        assert as_the_sheet.sum() > lighter.sum() / 2

    def test_the_clouds_there_are_words_for_in_menu_order(self) -> None:
        clouds = gen.clouds_of(_bubbles())

        assert [cloud.key for cloud in clouds] == list(_CLOUD_KEYS)
        assert all(cloud.weights for cloud in clouds)

    def test_a_voices_cloud_is_titled_as_its_own(self) -> None:
        by_key = {cloud.key: cloud for cloud in gen.clouds_of(_bubbles())}

        assert by_key["donald"].title == "Donald's Words"
        assert by_key["nephews"].title == "The Nephews' Words"
        assert by_key["donald"].subtitle == gen.VOICE_CLOUD_SUBTITLE
        assert set(by_key["scrooge"].weights) == {"money", "bin"}

    def test_an_eras_cloud_is_titled_with_its_years(self) -> None:
        by_key = {cloud.key: cloud for cloud in gen.clouds_of(_bubbles())}

        assert by_key["1951-55"].title == "The Words of 1951\u201355"
        assert by_key["1951-55"].subtitle.startswith(f"{gen.ERA_CLOUD_SUBTITLE}. Not counted: ")
        assert set(by_key["1951-55"].weights) == {"money", "bin"}

    def test_the_sounds_cloud_says_how_many_there_are_and_which_is_most(self) -> None:
        bubbles = [
            *_bubbles(),
            Bubble(ANDES, ("7", "042"), "", SOUND_EFFECT, "CRASH!"),
            Bubble(ANDES, ("7", "043"), "", SOUND_EFFECT, "CRASH! CRASH!"),
        ]

        sounds = next(c for c in gen.clouds_of(bubbles) if c.key == SOUND_EFFECTS_KEY)

        assert sounds.title == "The Sounds of Duckburg"
        assert sounds.subtitle.startswith(
            "3 sound effects, of 2 different words; CRASH is lettered in 3 of them. Not counted: "
        )
        # A sound in three effects is not drawn three times the size of one in one.
        assert sounds.weights == {
            "CRASH": pytest.approx(3**gen.COUNT_DAMPING),
            "BANG": pytest.approx(1.0),
        }

    def test_an_index_of_no_noises_has_no_sounds_cloud(self) -> None:
        quiet = [bubble for bubble in _bubbles() if bubble.type != SOUND_EFFECT]

        assert SOUND_EFFECTS_KEY not in [cloud.key for cloud in gen.clouds_of(quiet)]

    def test_the_signs_cloud_says_how_many_there_are_and_which_word_is_most(self) -> None:
        bubbles = [
            *_bubbles(),
            Bubble(ANDES, ("7", "043"), "", BACKGROUND, "MUSEUM"),
            Bubble(POOR_OLD_MAN, ("12", "010"), "", BACKGROUND, "SCROOGE McDUCK, DUCKBURG"),
        ]

        signs = next(c for c in gen.clouds_of(bubbles) if c.key == SIGNS_KEY)

        assert signs.title == "The Signs"
        assert signs.subtitle.startswith(
            "The words on 3 signs, labels and headlines, less the characters' names, by how"
            " many stories each is in: DUCKBURG is in 2. Not counted: "
        )
        assert signs.weights == {
            "duckburg": pytest.approx(2**gen.COUNT_DAMPING),
            "museum": pytest.approx(1.0),
        }

    def test_an_index_of_no_signs_has_no_signs_cloud(self) -> None:
        bare = [bubble for bubble in _bubbles() if bubble.type != BACKGROUND]

        assert SIGNS_KEY not in [cloud.key for cloud in gen.clouds_of(bare)]

    def test_the_slang_clouds_are_of_the_list_and_say_what_they_are(self) -> None:
        bubbles = [
            *_bubbles(),
            Bubble(ANDES, ("7", "043"), "Donald", DIALOGUE, "SWELL! A GNEEZLE!"),
            Bubble(ANDES, ("7", "044"), "Donald", DIALOGUE, "WAK! GNEEZLES! GNEEZLES!"),
            Bubble(POOR_OLD_MAN, ("12", "010"), "Scrooge", DIALOGUE, "SWELL! YOU SAP! GIZMOS!"),
        ]

        by_key = {cloud.key: cloud for cloud in gen.clouds_of(bubbles)}

        slang, made_up = by_key[SLANG_KEY], by_key[MADE_UP_WORDS_KEY]
        assert slang.title == "The Slang"
        assert slang.subtitle.startswith(
            "The words and phrases of slang, by how many stories each is in: SWELL is in 2."
            " Not counted: "
        )
        assert slang.weights == {
            "swell": pytest.approx(2**gen.COUNT_DAMPING),
            "gizmo": pytest.approx(1.0),
        }
        assert set(by_key[EXCLAMATIONS_KEY].weights) == {"gosh", "wak"}
        # In two balloons, though it is said three times. The other is the small index's.
        assert made_up.weights == {
            "gneezles": pytest.approx(2**gen.COUNT_DAMPING),
            "plain awful": pytest.approx(1.0),
        }

    def test_an_eras_slang_is_titled_with_its_years(self) -> None:
        early, late = gen.slang_clouds(_bubbles(), [1943, 1965, 1966])[1:3]

        assert (early.key, early.title) == ("slang_1942-50", "The Slang of 1942\u201350")
        assert early.subtitle.startswith(gen.SLANG_ERA_CLOUD_SUBTITLE)
        assert "Not counted: 1 story of 1943 not in" in early.subtitle
        assert "2 stories of 1965 to 1966" in late.subtitle

    def test_no_bubbles_is_no_clouds(self) -> None:
        assert gen.clouds_of([]) == []

    def test_the_same_weights_draw_the_same_cloud(self, tmp_path: Path) -> None:
        # The clouds' bytes are fingerprinted in the data manifest and in
        # scripts/generated-files.json: a cloud that differed run to run would
        # be a changed file every time the statistics were made.
        cloud = gen.Cloud("scrooge", "Uncle Scrooge's Words", "", {"money": 3.0, "bin": 1.5})
        first, second = tmp_path / "first", tmp_path / "second"

        for folder in (first, second):
            folder.mkdir()
            gen.plot_cloud(cloud, folder, gen.WIDE)

        drawn = "cloud_scrooge.png"
        assert (first / drawn).read_bytes() == (second / drawn).read_bytes()

    def test_a_cloud_is_drawn_to_its_own_file_in_each_shape(self, tmp_path: Path) -> None:
        cloud = gen.Cloud("1951-55", "The Words of 1951-55", "", {"money": 3.0, "bin": 1.5})

        for shape in gen.SHAPES:
            gen.plot_cloud(cloud, tmp_path, shape)

        assert sorted(path.name for path in tmp_path.iterdir()) == [
            "cloud_1951-55-page.png",
            "cloud_1951-55.png",
        ]


class TestNoteBottoms:
    def test_notes_apart_stand_on_their_floors(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1964, 1968)], [30, 12], [6, 6], 1)
        assert bottoms == [30, 12]

    def test_the_earlier_of_two_that_share_some_width_stands_over_the_later(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1948, 1952)], [31, 33], [6, 6], 1)
        assert bottoms == [40, 33]

    def test_a_note_already_clear_of_the_one_under_it_is_left(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1948, 1952)], [50, 33], [6, 6], 1)
        assert bottoms == [50, 33]

    def test_notes_that_only_touch_share_no_width(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1949, 1953)], [31, 33], [6, 6], 1)
        assert bottoms == [31, 33]

    def test_three_in_a_row_make_stairs(self) -> None:
        sides = [(1944, 1948), (1947, 1951), (1950, 1954)]
        bottoms = gen.note_bottoms(sides, [10, 10, 10], [5, 6, 7], 2)
        # The first shares no width with the third, but stands over the second.
        assert bottoms == [27, 19, 10]

    def test_no_notes(self) -> None:
        assert gen.note_bottoms([], [], [], 1) == []

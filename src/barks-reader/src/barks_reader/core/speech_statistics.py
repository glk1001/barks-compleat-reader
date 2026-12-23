"""The numbers behind the Statistics screen's speech charts: who says what, and when.

The search index holds every speech group of the stories (a balloon, a caption, a
sound effect, a sign) with who says it and what kind of lettering it is. The charts
here are counts of the words in them: each one's share of the talk, year by year
and in all, the same of the thought bubbles alone, a year's dialogue and thought side
by side, the words to a page and to a balloon, and the stories with the most.

Like ``statistics_series``, this module only works the numbers out. A chart is a
pre-rendered PNG that ``scripts/generate_stats_images.py`` draws from one ``Series``
here, and writes beside the PNGs in the ``chart-data.json`` sidecar; the corpus
validator recomputes the series from the shipped index against that sidecar, so an
index rebuilt without a rerun is reported as a stale chart. The word clouds'
weights are worked out beside where the clouds are drawn (``scripts/word_cloud_weights.py``),
from the ``Voice`` and ``Era`` each is a cloud of here: this module names the clouds,
since the screen lists them.

Nothing here reads the index. ``bubbles_from_stored_fields`` takes the stored fields
whoever opened it hands over, so this module is Kivy-free and imports no search
engine.

Four things are decided here once, for every chart:

* **What counts as talk.** The words of dialogue, thought and narration
  (``SPOKEN_TYPES``). A sound effect, a sign in the scene and a story's logo are
  lettering and nobody's words, whoever makes the noise.
* **Who a speaker is.** A ``Voice`` gathers the stored speaker values that are one
  voice on a chart: Huey, Dewey, Louie and the nephews the art will not tell apart
  are one, as the vision pass itself often cannot say which of them speaks.
* **What a page is.** A page of the index: a volume's page with any lettering on it.
  The payment ledger's page counts leave out a one-pager a story carries, whose
  words are indexed under that story, so a count of words is divided by the pages
  those words are on.
* **Which years have words enough.** The index may not hold every volume, and a year
  with half its stories in it looked like a year Barks wrote half as much. A by-year
  chart leaves out each of ``years_left_out``, and says so under its title; and it
  ends where the whole years do (``charted_years``). A ranking counts every bubble
  there is, and says how many stories it is without (``stories_not_indexed``).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comic_book_info import is_one_pager_located
from barks_fantagraphics.speech_groupers import join_line_breaks
from barks_fantagraphics.speech_markup import strip_markup
from barks_fantagraphics.speech_speakers import (
    NARRATOR,
    NEPHEW_NAMES,
    NEPHEWS_COLLECTIVE,
    UNKNOWN_SPEAKER,
    speaker_display_name,
)
from barks_fantagraphics.speech_types import (
    BACKGROUND,
    DIALOGUE,
    GROUP_TYPES,
    SOUND_EFFECT,
    SPOKEN_TYPES,
    THOUGHT,
)

from .corpus_stats import get_stories
from .statistics_series import TOP_N, Part, Series, page_chart_file, ranked

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from barks_fantagraphics.comic_book_info import ComicBookInfo


@dataclass(frozen=True, slots=True)
class Bubble:
    """One speech group of the index: a balloon, a caption, a sound effect, a sign.

    Args:
        title: The title it is indexed under, as the index writes it.
        page: The Fantagraphics volume and the page in it, as the index writes them.
        speaker: The stored speaker value (see ``speech_speakers``).
        type: What kind of lettering it is: one of ``speech_types.GROUP_TYPE_OPTIONS``.
        text: Its words, plain: no emphasis markup, and a word broken across two
            lines of lettering joined.

    """

    title: str
    page: tuple[str, str]
    speaker: str
    type: str
    text: str

    @property
    def num_words(self) -> int:
        """Return how many words it has: a dash, a "..." or a "?" by itself is none."""
        return sum(any(char.isalnum() for char in token) for token in self.text.split())


class NoGroupTypesError(ValueError):
    """The index stores no type for its speech groups, or one this module does not know."""


def bubbles_from_stored_fields(stored: Iterable[Mapping[str, str]]) -> list[Bubble]:
    """Read the index's speech groups from the fields it stores for each.

    Args:
        stored: Each group's stored fields, as ``SearchEngine.iter_all_stored_fields``
            gives them.

    Returns:
        The groups, in the order given.

    Raises:
        NoGroupTypesError: A group has no type, or one that is not a known type. An
            index built before the type was stored has none: no chart here can be
            made from it, and one made by guessing would count the signs as talk.

    """
    bubbles = [
        Bubble(
            title=fields["title"],
            page=(fields["fanta_vol"], fields["fanta_page"]),
            speaker=fields.get("speaker") or "",
            type=fields.get("type") or "",
            text=" ".join(strip_markup(join_line_breaks(fields["content_raw"])).split()),
        )
        for fields in stored
    ]
    untyped = [bubble for bubble in bubbles if bubble.type not in GROUP_TYPES]
    if untyped:
        first = untyped[0]
        msg = (
            f"{len(untyped):,} of the index's {len(bubbles):,} speech groups have no known"
            f' type: the first is in "{first.title}" on page {first.page[1]} of volume'
            f' {first.page[0]}, with the type "{first.type}". Rebuild the index.'
        )
        raise NoGroupTypesError(msg)
    return bubbles


@dataclass(frozen=True, slots=True)
class Voice:
    """One voice of the stories, as a chart or a word cloud names it.

    Args:
        key: Its name in a file name: ``cloud_scrooge.png``.
        name: Its name on a chart and in a menu.
        possessive: Its name before what is its own, as a cloud's title starts.
        speakers: The stored speaker values that are this voice.

    """

    key: str
    name: str
    possessive: str
    speakers: frozenset[str]


DONALD: Final = Voice("donald", "Donald", "Donald's", frozenset({"Donald"}))
NEPHEWS: Final = Voice(
    "nephews", "The nephews", "The Nephews'", NEPHEW_NAMES | {NEPHEWS_COLLECTIVE}
)
SCROOGE: Final = Voice("scrooge", "Uncle Scrooge", "Uncle Scrooge's", frozenset({"Scrooge"}))
GYRO: Final = Voice("gyro", "Gyro Gearloose", "Gyro Gearloose's", frozenset({"Gyro"}))
GLADSTONE: Final = Voice(
    "gladstone", "Gladstone Gander", "Gladstone Gander's", frozenset({"Gladstone"})
)
DAISY: Final = Voice("daisy", "Daisy Duck", "Daisy Duck's", frozenset({"Daisy"}))
BEAGLE_BOYS: Final = Voice(
    "beagle_boys", "The Beagle Boys", "The Beagle Boys'", frozenset({"The Beagle Boys"})
)
GRANDMA: Final = Voice("grandma", "Grandma Duck", "Grandma Duck's", frozenset({"Grandma Duck"}))
MAGICA: Final = Voice(
    "magica", "Magica De Spell", "Magica De Spell's", frozenset({"Magica De Spell"})
)

# The voices with a word cloud of their own, in menu order: the nine with the most to say.
VOICES: Final = (DONALD, NEPHEWS, SCROOGE, GYRO, GLADSTONE, DAISY, BEAGLE_BOYS, GRANDMA, MAGICA)
# The three the year-by-year chart follows: between them, most of every year's talk.
THE_THREE: Final = (DONALD, NEPHEWS, SCROOGE)
# The three whose thoughts are lettered most. The nephews, who say a quarter of the
# words, think one in a hundred of theirs: they talk to one another. Gyro, alone in
# his workshop, thinks four in ten of his.
THE_THINKERS: Final = (DONALD, SCROOGE, GYRO)
ALL_THREE: Final = "All three"

_VOICE_OF_SPEAKER: Final[dict[str, Voice]] = {
    speaker: voice for voice in VOICES for speaker in voice.speakers
}
_NARRATOR_NAME: Final = "The narrator"


def voice_name(speaker: str) -> str:
    """Return the name a stored speaker value is charted under.

    Args:
        speaker: A ``speaker`` value as stored.

    Returns:
        Its ``Voice``'s name where it has one, "The narrator" for a caption, and
        any other value as the reader shows a speaker (``speaker_display_name``).
        "" where there is nobody to name: no speaker, or one nobody could tell.
        The reader shows the second as "Unknown", which is no voice to rank.

    """
    voice = _VOICE_OF_SPEAKER.get(speaker)
    if voice is not None:
        return voice.name
    if speaker == NARRATOR:
        return _NARRATOR_NAME
    if speaker == UNKNOWN_SPEAKER:
        return ""
    return speaker_display_name(speaker) or ""


@cache
def _stories_by_title() -> dict[str, ComicBookInfo]:
    return {ENUM_TO_STR_TITLE[info.title]: info for info in get_stories()}


def story_of(title: str) -> ComicBookInfo:
    """Return the story a title of the index is.

    Args:
        title: A title as the index writes it.

    Returns:
        The story's record.

    Raises:
        KeyError: The title is not a story's. The index holds stories alone (a
            one-pager is one), so this is an index of some other corpus.

    """
    try:
        return _stories_by_title()[title]
    except KeyError:
        msg = f'The index has speech under "{title}", which is not a story.'
        raise KeyError(msg) from None


def year_of(bubble: Bubble) -> int:
    """Return the year a bubble's story was submitted, as the other per-year charts count it."""
    return story_of(bubble.title).submitted_year


def spoken(bubbles: Iterable[Bubble]) -> list[Bubble]:
    """Return the bubbles that are somebody's words: dialogue, thought and narration."""
    return [bubble for bubble in bubbles if bubble.type in SPOKEN_TYPES]


def thoughts(bubbles: Iterable[Bubble]) -> list[Bubble]:
    """Return the bubbles that are somebody's thought."""
    return [bubble for bubble in bubbles if bubble.type == THOUGHT]


def sound_effects(bubbles: Iterable[Bubble]) -> list[Bubble]:
    """Return the bubbles that are a noise no voice makes."""
    return [bubble for bubble in bubbles if bubble.type == SOUND_EFFECT]


def signs(bubbles: Iterable[Bubble]) -> list[Bubble]:
    """Return the bubbles that are lettering in the scene: signs, labels, newspapers."""
    return [bubble for bubble in bubbles if bubble.type == BACKGROUND]


# A year is on no by-year chart with more of its stories' pages than this not in the
# index. One short story of 1951 is in none of the volumes indexed, and is 4% of it.
MAX_SHARE_OF_PAGES_MISSING: Final = 0.1


def stories_not_indexed(bubbles: Iterable[Bubble]) -> list[ComicBookInfo]:
    """Return the stories the index has nothing of, in chronological order.

    A story is in the index if it has a bubble there. A one-pager with a known page
    is not looked for: its words may be under the story that has the page.

    Args:
        bubbles: Every speech group of the index.

    Returns:
        The missing stories' records.

    """
    indexed = {bubble.title for bubble in bubbles}
    return [
        info
        for title, info in _stories_by_title().items()
        if title not in indexed and not is_one_pager_located(info.title)
    ]


def years_left_out(bubbles: Iterable[Bubble]) -> tuple[int, ...]:
    """Return the years too few of whose stories are in the index to be charted.

    Which stories those are is ``stories_not_indexed``. Pages are the payment
    ledger's, as the chart of the pages of each year counts them.

    Args:
        bubbles: Every speech group of the index.

    Returns:
        The years of the stories, ascending, with more than
        MAX_SHARE_OF_PAGES_MISSING of their pages in stories the index does not have.

    """
    not_indexed = {info.title for info in stories_not_indexed(bubbles)}
    pages: dict[int, int] = {}
    missing: dict[int, int] = {}
    for info in _stories_by_title().values():
        if info.title not in BARKS_PAYMENTS:
            continue
        year, num_pages = info.submitted_year, BARKS_PAYMENTS[info.title].num_pages
        pages[year] = pages.get(year, 0) + num_pages
        if info.title in not_indexed:
            missing[year] = missing.get(year, 0) + num_pages
    return tuple(
        year for year in sorted(missing) if missing[year] > MAX_SHARE_OF_PAGES_MISSING * pages[year]
    )


def charted_years(left_out: Iterable[int]) -> tuple[int, ...]:
    """Return the years a by-year chart shows: the whole ones, to where they stop.

    A last run of whole years shorter than the gap before it is not charted either:
    1969, whose two stories were indexed when none of the seven years before was
    whole, was a lone dot across a third of the plot. As the later volumes are
    indexed the gap closes, and the years come back.

    Args:
        left_out: The years too few of whose stories are in the index
            (``years_left_out``).

    Returns:
        The years to chart, ascending.

    """
    left = set(left_out)
    whole = sorted({info.submitted_year for info in get_stories()} - left)
    runs: list[list[int]] = []
    for year in whole:
        if runs and year == runs[-1][-1] + 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    while len(runs) > 1 and len(runs[-1]) < runs[-1][0] - runs[-2][-1] - 1:
        runs.pop()
    return tuple(year for run in runs for year in run)


# -- The series ----------------------------------------------------------------

# A story of fewer pages has no place among the talkiest: a one-page gag of four
# crowded panels would lead a ranking of words to the page.
MIN_STORY_PAGES: Final = 8
_ONE_DECIMAL: Final = 1


# A year with fewer words of thought has no place on the year-by-year chart of who
# thinks: in 1942 there are 55 in all, and one bubble would be a tenth of the year.
MIN_THOUGHT_WORDS: Final = 200
# The two parts of a year's column on the chart of dialogue and thought.
DIALOGUE_WORDS: Final = "Dialogue"
THOUGHT_WORDS: Final = "Thought"


def _shares_by_year(
    name: str, bubbles: Sequence[Bubble], voices: Sequence[Voice], min_words: int = 1
) -> Series:
    """Give some voices' shares of each year's words in these bubbles, as percentages.

    A year is the year the story was submitted; one with fewer than min_words in the
    bubbles is left out. A part is one voice's share; it is None in the years before
    that voice's first word (Scrooge has no share to draw before he arrives) and
    zero in a later year he says nothing. The series' own values are the voices'
    share together, worked out from the words and not from the rounded parts.
    """
    words: dict[int, int] = {}
    by_voice: dict[str, dict[int, int]] = {voice.name: {} for voice in voices}
    for bubble in bubbles:
        year = year_of(bubble)
        words[year] = words.get(year, 0) + bubble.num_words
        voice = _VOICE_OF_SPEAKER.get(bubble.speaker)
        if voice is not None and voice in voices:
            of_voice = by_voice[voice.name]
            of_voice[year] = of_voice.get(year, 0) + bubble.num_words
    years = sorted(year for year, count in words.items() if count >= min_words)

    def share(count: int, year: int) -> float:
        return round(100 * count / words[year], _ONE_DECIMAL)

    parts = []
    for voice in voices:
        of_voice = by_voice[voice.name]
        first = min(of_voice, default=None)
        parts.append(
            Part(
                voice.name,
                tuple(
                    None if first is None or year < first else share(of_voice.get(year, 0), year)
                    for year in years
                ),
            )
        )
    together = tuple(
        share(sum(by_voice[voice.name].get(year, 0) for voice in voices), year) for year in years
    )
    return Series(name, tuple(years), together, tuple(parts))


def talk_by_year(bubbles: Sequence[Bubble]) -> Series:
    """Give the three main voices' share of each year's words, as percentages."""
    return _shares_by_year("talk_by_year", spoken(bubbles), THE_THREE)


def thought_by_year(bubbles: Sequence[Bubble]) -> Series:
    """Give the three main thinkers' share of each year's words of thought, as percentages.

    Only the years with MIN_THOUGHT_WORDS of thought or more: before 1947 a thought
    bubble is rare, and a share of a few dozen words says nothing.
    """
    return _shares_by_year(
        "thought_by_year", thoughts(bubbles), THE_THINKERS, min_words=MIN_THOUGHT_WORDS
    )


def thought_by_speaker(bubbles: Sequence[Bubble], top_n: int = TOP_N) -> Series:
    """Rank the voices by the words each thinks."""
    words: dict[str, int] = {}
    for bubble in thoughts(bubbles):
        name = voice_name(bubble.speaker)
        if name:
            words[name] = words.get(name, 0) + bubble.num_words
    return ranked("thought_by_speaker", words, top_n)


def thought_words_in_all(bubbles: Sequence[Bubble]) -> int:
    """Return every word of thought in the index: what thought_by_speaker's counts are part of."""
    return sum(bubble.num_words for bubble in thoughts(bubbles))


def dialogue_and_thought_by_year(bubbles: Sequence[Bubble]) -> Series:
    """Sum each year's words of dialogue and of thought, by the year the story was submitted.

    The two are the series' parts, dialogue first, and its values are the two
    together. A narrator's captions are neither, and are left out.
    """
    words: dict[str, dict[int, int]] = {DIALOGUE: {}, THOUGHT: {}}
    for bubble in bubbles:
        of_type = words.get(bubble.type)
        if of_type is not None:
            year = year_of(bubble)
            of_type[year] = of_type.get(year, 0) + bubble.num_words
    years = sorted(words[DIALOGUE].keys() | words[THOUGHT].keys())
    dialogue = tuple(words[DIALOGUE].get(year, 0) for year in years)
    thought = tuple(words[THOUGHT].get(year, 0) for year in years)
    return Series(
        "dialogue_and_thought_by_year",
        tuple(years),
        tuple(said + in_thought for said, in_thought in zip(dialogue, thought, strict=True)),
        (Part(DIALOGUE_WORDS, dialogue), Part(THOUGHT_WORDS, thought)),
    )


def _words_and_balloons(bubbles: Sequence[Bubble]) -> tuple[dict[str, int], dict[str, int]]:
    """Count each voice's words and its balloons, by the name it is charted under."""
    words: dict[str, int] = {}
    balloons: dict[str, int] = {}
    for bubble in spoken(bubbles):
        name = voice_name(bubble.speaker)
        if not name:
            continue
        words[name] = words.get(name, 0) + bubble.num_words
        balloons[name] = balloons.get(name, 0) + 1
    return words, balloons


def words_by_speaker(bubbles: Sequence[Bubble], top_n: int = TOP_N) -> Series:
    """Rank the voices by the words each says, the narrator's captions among them."""
    words, _balloons = _words_and_balloons(bubbles)
    return ranked("words_by_speaker", words, top_n)


def words_per_balloon(bubbles: Sequence[Bubble], top_n: int = TOP_N) -> Series:
    """Rank the voices of words_by_speaker by the words in their average balloon.

    The same voices as that chart, so the two can be read together: a voice with a
    dozen balloons in one story would otherwise lead on the length of one speech.
    """
    words, balloons = _words_and_balloons(bubbles)
    voices = words_by_speaker(bubbles, top_n).labels
    return ranked(
        "words_per_balloon",
        {str(name): round(words[str(name)] / balloons[str(name)], _ONE_DECIMAL) for name in voices},
        len(voices),
    )


def spoken_words_in_all(bubbles: Sequence[Bubble]) -> int:
    """Return every word of talk in the index: what words_by_speaker's counts are part of."""
    return sum(bubble.num_words for bubble in spoken(bubbles))


def words_per_page(bubbles: Sequence[Bubble]) -> Series:
    """Give the words of talk on an average page, by the year the story was submitted."""
    words: dict[int, int] = {}
    pages: dict[int, set[tuple[str, str]]] = {}
    for bubble in bubbles:
        year = year_of(bubble)
        pages.setdefault(year, set()).add(bubble.page)
        if bubble.type in SPOKEN_TYPES:
            words[year] = words.get(year, 0) + bubble.num_words
    years = sorted(pages)
    return Series(
        "words_per_page",
        tuple(years),
        tuple(round(words.get(year, 0) / len(pages[year])) for year in years),
    )


def talkiest_stories(bubbles: Sequence[Bubble], top_n: int = TOP_N) -> Series:
    """Rank the stories of MIN_STORY_PAGES pages or more by their words to the page.

    A story is named as the reader shows it: in parentheses where the title is not
    Barks's own.
    """
    words: dict[str, int] = {}
    pages: dict[str, set[tuple[str, str]]] = {}
    for bubble in bubbles:
        pages.setdefault(bubble.title, set()).add(bubble.page)
        if bubble.type in SPOKEN_TYPES:
            words[bubble.title] = words.get(bubble.title, 0) + bubble.num_words
    rates = {
        story_of(title).get_display_title(): round(words.get(title, 0) / len(on))
        for title, on in pages.items()
        if len(on) >= MIN_STORY_PAGES
    }
    return ranked("talkiest_stories", rates, top_n)


# Series name -> the PNG the Statistics screen shows for it, in the Speech menu's order.
SPEECH_CHART_FILES: Final[dict[str, str]] = {
    "talk_by_year": "talk_by_year.png",
    "words_by_speaker": "words_by_speaker.png",
    "thought_by_year": "thought_by_year.png",
    "thought_by_speaker": "thought_by_speaker.png",
    "dialogue_and_thought_by_year": "dialogue_and_thought_by_year.png",
    "words_per_page": "words_per_page.png",
    "words_per_balloon": "words_per_balloon.png",
    "talkiest_stories": "talkiest_stories.png",
}
# The same charts in the shape of a page, for the two-page spread.
PAGE_SPEECH_CHART_FILES: Final[dict[str, str]] = {
    name: page_chart_file(filename) for name, filename in SPEECH_CHART_FILES.items()
}

# The Statistics screen's Speech menu: each chart's label and file, in menu order.
SPEECH_ITEMS: Final[list[tuple[str, str]]] = [
    ("Who Talks, by Year", SPEECH_CHART_FILES["talk_by_year"]),
    ("Who Does the Talking", SPEECH_CHART_FILES["words_by_speaker"]),
    ("Who Thinks, by Year", SPEECH_CHART_FILES["thought_by_year"]),
    ("Who Does the Thinking", SPEECH_CHART_FILES["thought_by_speaker"]),
    ("Dialogue and Thought", SPEECH_CHART_FILES["dialogue_and_thought_by_year"]),
    ("Words per Page", SPEECH_CHART_FILES["words_per_page"]),
    ("Words to the Balloon", SPEECH_CHART_FILES["words_per_balloon"]),
    ("Talkiest Stories", SPEECH_CHART_FILES["talkiest_stories"]),
]


def speech_series(bubbles: Sequence[Bubble]) -> list[Series]:
    """Compute every speech chart's series, in the order the screen lists the charts.

    The by-year ones are of the ``charted_years``; the rankings are of every bubble.
    """
    charted = frozenset(charted_years(years_left_out(bubbles)))
    of_whole_years = [bubble for bubble in bubbles if year_of(bubble) in charted]
    return [
        talk_by_year(of_whole_years),
        words_by_speaker(bubbles),
        thought_by_year(of_whole_years),
        thought_by_speaker(bubbles),
        dialogue_and_thought_by_year(of_whole_years),
        words_per_page(of_whole_years),
        words_per_balloon(bubbles),
        talkiest_stories(bubbles),
    ]


# -- The word clouds -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Era:
    """A run of years with a word cloud of its own: the first and the last, both in it."""

    start: int
    end: int

    @property
    def key(self) -> str:
        """Return the era as a file name has it: "1942-46"."""
        return f"{self.start}-{self.end % 100:02d}"

    @property
    def label(self) -> str:
        """Return the era as a menu and a title have it: "1942–46", with an en dash."""  # noqa: RUF002
        return f"{self.start}–{self.end % 100:02d}"  # noqa: RUF001

    def holds(self, year: int) -> bool:
        """Return whether a year is one of the era's."""
        return self.start <= year <= self.end


# Every year a story was submitted in is in one era. The cuts are where the stories
# change: Scrooge arrives in 1947, his own comic starts in the early fifties, Gyro and
# the long adventures fill the late fifties, Magica comes in the sixties, and from
# 1969 the stories are scripts for the Junior Woodchucks. An era the index has no
# story of has no cloud, and so no row in the menu.
ERAS: Final = (
    Era(1942, 1946),
    Era(1947, 1950),
    Era(1951, 1955),
    Era(1956, 1959),
    Era(1960, 1963),
    Era(1964, 1968),
    Era(1969, 1973),
)

SOUND_EFFECTS_KEY: Final = "sound_effects"
_SOUND_EFFECTS_LABEL: Final = "Sound Effects"
SIGNS_KEY: Final = "signs"
SIGNS_LABEL: Final = "The Signs"  # in the menu, and the cloud's title
SLANG_KEY: Final = "slang"
SLANG_LABEL: Final = "The Slang"
EXCLAMATIONS_KEY: Final = "exclamations"
EXCLAMATIONS_LABEL: Final = "The Exclamations"
MADE_UP_WORDS_KEY: Final = "made_up_words"
MADE_UP_WORDS_LABEL: Final = "The Made-Up Words"
# The years the slang is told apart by: it thins out after 1950, and in more runs of
# years than two there was too little of it in each to say which was whose.
SLANG_ERAS: Final = (Era(1942, 1950), Era(1951, 1973))
CLOUD_GLOB: Final = "cloud_*.png"


def slang_era_key(era: Era) -> str:
    """Return the key of the cloud of an era's slang: "slang_1942-50"."""
    return f"{SLANG_KEY}_{era.key}"


def cloud_file(key: str) -> str:
    """Name a word cloud's PNG, wide; its page-shaped drawing is ``page_chart_file`` of it.

    Args:
        key: A voice's key, an era's, ``slang_era_key`` of one, or one of the keys
            above: SOUND_EFFECTS_KEY, SIGNS_KEY and so on.

    Returns:
        The file name: ``cloud_scrooge.png``.

    """
    return f"cloud_{key}.png"


# The Statistics screen's Word Clouds menu: each cloud's label and file, in menu order:
# the voices, the sound effects, the signs, the slang, then the eras. The screen lists
# those there is a file of (``statistics_series.items_in``): an era the index has no story
# of is not drawn.
CLOUD_ITEMS: Final[list[tuple[str, str]]] = [
    *((voice.name, cloud_file(voice.key)) for voice in VOICES),
    (_SOUND_EFFECTS_LABEL, cloud_file(SOUND_EFFECTS_KEY)),
    (SIGNS_LABEL, cloud_file(SIGNS_KEY)),
    (SLANG_LABEL, cloud_file(SLANG_KEY)),
    *((f"Slang, {era.label}", cloud_file(slang_era_key(era))) for era in SLANG_ERAS),
    (EXCLAMATIONS_LABEL, cloud_file(EXCLAMATIONS_KEY)),
    (MADE_UP_WORDS_LABEL, cloud_file(MADE_UP_WORDS_KEY)),
    *((era.label, cloud_file(era.key)) for era in ERAS),
]

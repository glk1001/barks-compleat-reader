"""What Quotable Barks shows: its chapters, how each one opens, and its rows. Kivy-free.

The quotes are ``BARKS_QUOTES``'s, in its order. A row is the setting, the balloons in the
order they are read, and the story they are from.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from barks_fantagraphics.barks_quotes import BARKS_QUOTES, QuoteTheme
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO
from barks_fantagraphics.speech_speakers import speaker_display_name
from barks_fantagraphics.speech_types import NARRATION

from .quote_book import QuoteBook, QuoteChapter
from .reader_consts_and_types import QUOTES_NODE_TEXT
from .reader_formatter import get_display_title_str

if TYPE_CHECKING:
    from barks_fantagraphics.barks_quotes import QuoteBalloon, QuoteEntry
    from barks_fantagraphics.barks_titles import Titles

# The index gives these balloons to the lot of them, where the art does not tell which one
# it is. Of one balloon's words, that is one of them.
_ONE_OF_THEM = {"nephews": "A Nephew", "The Beagle Boys": "A Beagle Boy"}

_OPENINGS = {
    QuoteTheme.MONEY: (
        "Scrooge speaks in seven out of ten of these. Nobody has thought about money for"
        " longer, or liked parting with it less. Donald, who never has any, has views on it"
        " too."
    ),
    QuoteTheme.WORK: (
        "Donald will take on any job, once. Gladstone will take on none: thinking is a form"
        " of work, he says, and so are cheating and answering questions."
    ),
    QuoteTheme.DONALD: (
        "Hero, genius, strong man, nobody: what Donald thinks of himself depends on the day,"
        ' and sometimes on the minute. He is "not scared of anything" a moment before a'
        " mummy moves."
    ),
    QuoteTheme.WORLD: (
        "Neighbor Jones, Gladstone's luck, the weather, and once a rat: there is always"
        " something. Donald does not often win, and he does not suffer in silence."
    ),
    QuoteTheme.INSULTS: (
        'The first of these goes from "miserable mallard" to "scorpion" in one breath, and'
        " Donald, who has earned it, thinks it beautiful. He gives as good as he gets in the"
        " rest."
    ),
    QuoteTheme.NEPHEWS: (
        "The three of them can usually see what is coming, and they say so. It is often"
        ' impossible to tell which one is speaking: then it is just "A Nephew".'
    ),
    QuoteTheme.ROGUES: (
        "A third of these are the Beagle Boys', who want a mansion with diamond doorknobs."
        " Crooks, con men and a sorceress have their say as well. But after the Beagle Boys,"
        " the one who speaks most often is Scrooge, and not always as the victim."
    ),
    QuoteTheme.WORDS: (
        "Advice and reflections, from ducks who seldom profit by them. Some come out of books,"
        " some from bitter experience, and one from a mynah bird."
    ),
    QuoteTheme.BLUE: (
        "What on earth? A rock wears a necktie, a doctor's X-ray finds a school report card,"
        " and a fireman hurries off to shave the women and children."
    ),
    QuoteTheme.LAST_WORDS: (
        "Barks liked to go out on a good line. Donald has the last word more often than"
        " anybody, though it is seldom about how well things went."
    ),
    QuoteTheme.NARRATOR: (
        "Most captions only say that it is later, or somewhere else. In these the voice"
        " telling the story has opinions of its own, and it is not always on the ducks' side."
    ),
}


@dataclass(frozen=True, slots=True)
class QuotableBalloon:
    """One balloon or caption of a row.

    Attributes:
        speaker: Who says it, by the name to show; "" for a caption, whose box says it.
        words: The words, as lettered.
        kind: What kind of lettering it is, as ``barks_fantagraphics.speech_types`` has it.

    """

    speaker: str
    words: str
    kind: str


@dataclass(frozen=True, slots=True)
class QuotableRow:
    """One quote of a chapter, as its row shows it.

    Attributes:
        title: The story.
        page: The page of the story the quote starts on, to offer when it is opened; None
            for a one-pager.
        story: The story's title as the app shows a title.
        year: The year Barks sent the story in.
        setting: What is going on, as a sentence begins.
        balloons: The balloons, in the order they are read.

    """

    title: Titles
    page: str | None
    story: str
    year: int
    setting: str
    balloons: tuple[QuotableBalloon, ...]

    @property
    def text(self) -> str:
        """What the log names the row by: its first words, which no other row starts with."""
        return self.balloons[0].words


def quotable_chapters() -> tuple[QuoteChapter[QuotableRow], ...]:
    """Return the chapters of Quotable Barks, in the order they are shown.

    The quotes of each are in the order Barks sent the stories in.
    """
    return tuple(
        QuoteChapter(
            name=theme.value, opening=_OPENINGS[theme], rows=tuple(_row(entry) for entry in entries)
        )
        for theme, entries in BARKS_QUOTES.items()
    )


QUOTABLE_BARKS_BOOK = QuoteBook(
    title=QUOTES_NODE_TEXT, log_name="Quotable Barks", chapters=quotable_chapters
)


def _row(entry: QuoteEntry) -> QuotableRow:
    return QuotableRow(
        title=entry.title,
        page=entry.page,
        story=get_display_title_str(entry.title),
        year=BARKS_TITLE_INFO[entry.title].submitted_year,
        setting=entry.setting[:1].upper() + entry.setting[1:],
        balloons=tuple(_balloon(each) for each in entry.balloons),
    )


def _balloon(balloon: QuoteBalloon) -> QuotableBalloon:
    return QuotableBalloon(
        speaker="" if balloon.type == NARRATION else _speaker_text(balloon.speaker),
        words=balloon.text,
        kind=balloon.type,
    )


def _speaker_text(speaker: str) -> str:
    return _ONE_OF_THEM.get(speaker) or speaker_display_name(speaker) or speaker

"""The weights behind the Statistics screen's word clouds: which words, and how big.

``generate_stats_images.py`` draws five kinds of cloud from the speech groups of the
search index, and this module works out what goes in each. It draws nothing and
imports no plotting library, so the unit tests reach all of it.

* **A voice's cloud** and **an era's cloud** are of the words that are *theirs*: said
  by that voice, or in those years, more than by the rest. A cloud of the words said
  most is the same cloud every time (SCROOGE, UNCLE, BOYS, MONEY led all four of the
  era clouds this replaces), so a word is weighed by how far its use here is from
  its use elsewhere, and not by its count.
* **The sound effects' cloud** is of every word lettered as a noise, weighed by the
  number of sound effects it is in.
* **The signs' cloud** is of the words lettered in the scene, weighed by the number of
  stories each is in, and without the main characters' names (``SIGN_NAMES``).
* **The slang's clouds** are of the words picked by hand in ``slang_words.txt``: the slang
  and the exclamations by the stories each is in, the made-up words, which are most of
  them in one story, by the balloons, and the slang of some years as an era's words are.

The measure of "theirs" is the weighted log-odds ratio with an informative Dirichlet
prior (Monroe, Colaresi and Quinn, "Fightin' Words", 2008): the log of the odds of a
word here over its odds elsewhere, each count first padded with a share of the whole
corpus's use of the word, and the result divided by its standard error. The padding
is what keeps a rare word from winning on two uses to none, and the division what
keeps a common one from winning on a small lean over many uses.
"""
# cspell:ignore Colaresi Fightin orita señorita

from __future__ import annotations

import math
import re
from collections import Counter
from typing import TYPE_CHECKING, Final

from barks_reader.core.speech_statistics import signs, sound_effects, spoken, year_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from barks_reader.core.speech_statistics import Bubble, Era, Voice
    from slang_words import WordList

# The most words a cloud shows.
MAX_CLOUD_WORDS: Final = 120
# The fewest times a word must be said by a voice, or in an era, to be in its cloud.
MIN_USES: Final = 5
# The fewest of an era's stories a word of slang must be in, to be in the cloud of them:
# one story of stolen maple sap has SNITCH nine times.
MIN_SLANG_STORIES: Final = 3
# How many words of the whole corpus's use are added to each side before the odds
# are taken: the prior's strength. A voice of a few thousand words is steadied by it,
# and one of a hundred thousand hardly moved.
PRIOR_WORDS: Final = 2000
_MIN_WORD_LETTERS: Final = 3
_MIN_SOUND_LETTERS: Final = 2

# A word, with the apostrophes and hyphens inside it: "o'clock", "second-richest".
# One at either end is not part of it: "unca'" is "unca", and "'em" is "em". A letter
# is one of any alphabet: with a to z alone, the "señorita" of a story was an "orita".
_LETTERS: Final = r"[^\W\d_]+"
_WORD: Final = re.compile(rf"{_LETTERS}(?:['\-]{_LETTERS})*")
# What a contraction or a possessive adds to a word: "he'll" is counted as "he", and
# "donald's" with "donald". ("n't" is not taken off: "can't" less it is no word, so
# the negatives are in the stop words whole.)
_CONTRACTION: Final = re.compile(r"'(?:s|ll|re|ve|d|m)$")

# The words of no cloud: the grammar of any English, which a voice has more or less
# of without it saying anything about the voice. "ain't" is not among them.
STOP_WORDS: Final = frozenset(
    """
    a about above after again against all almost also am an and any are as at away
    back be because been before being below between both but by came can can't
    cannot come could couldn't did didn't do does doesn't doing don't done down
    during each either else even ever every few for from further get gets getting
    go goes going gone got had hadn't has hasn't have haven't having he her here
    hers herself him himself his how however i if in into is isn't it its itself
    just let like made make makes many may me might mine more most much must my
    myself neither never no nor not now of off on once one only onto or other our
    ours ourselves out over own put said same say says see seen shall shan't she
    should shouldn't so some still such take than that the their theirs them
    themselves then there these they this those though through thus to too under
    until up upon us very was wasn't way we well went were weren't what when where
    whether which while who whom whose why will with within without won't would
    wouldn't yet you your yours yourself yourselves
    """.split()  # noqa: SIM905  (a block of words is read, and edited, as a block)
)

# The main characters' names, which are in no sign's count: on a mailbox, an office door
# or a money bin they are in more stories than any other word, and were most of the cloud.
# The "Inc." is the Beagle Boys': it is on their chests, and on few other signs.
SIGN_NAMES: Final = frozenset(
    {
        *("donald", "daisy", "duck", "scrooge", "mcduck", "grandma"),
        *("huey", "dewey", "louie"),
        *("gyro", "gearloose", "gladstone", "gander", "magica"),
        *("beagle", "boys", "inc"),
    }
)


def words_of(text: str) -> list[str]:
    """Return the words of a text that a cloud can be made of, in lower case.

    Args:
        text: A bubble's plain text.

    Returns:
        Its words in order, a contraction or a possessive counted as the word it is
        of, without the stop words and the words of one or two letters.

    """
    words = (_CONTRACTION.sub("", word) for word in _WORD.findall(text.lower()))
    return [word for word in words if len(word) >= _MIN_WORD_LETTERS and word not in STOP_WORDS]


def word_counts(bubbles: Iterable[Bubble]) -> Counter[str]:
    """Count the cloud words of the bubbles."""
    counts: Counter[str] = Counter()
    for bubble in bubbles:
        counts.update(words_of(bubble.text))
    return counts


def distinctive_words(
    own: Counter[str],
    others: Counter[str],
    top_n: int = MAX_CLOUD_WORDS,
    *,
    num_words: tuple[int, int] | None = None,
) -> dict[str, float]:
    """Weigh the words that are said more in one body of text than in the rest.

    Args:
        own: The count of each word in the text the cloud is of.
        others: The count of each word in all the rest.
        top_n: The most words to return.
        num_words: How many words there are in each text, where the counts are of
            some of them alone; without it, as many as were counted.

    Returns:
        The words used at least MIN_USES times in ``own`` and more there than the
        rest would lead one to expect, each with its weight (the z-score of its
        log-odds ratio), the heaviest first; equal weights are in the words' order.

    """
    num_own, num_others = num_words or (sum(own.values()), sum(others.values()))
    num_all = num_own + num_others
    if not num_own or not num_others:
        return {}

    weights: dict[str, float] = {}
    for word, uses in own.items():
        if uses < MIN_USES:
            continue
        uses_elsewhere = others.get(word, 0)
        prior = PRIOR_WORDS * (uses + uses_elsewhere) / num_all
        here, elsewhere = uses + prior, uses_elsewhere + prior
        log_odds_ratio = math.log(here / (num_own + PRIOR_WORDS - here)) - math.log(
            elsewhere / (num_others + PRIOR_WORDS - elsewhere)
        )
        z_score = log_odds_ratio / math.sqrt(1 / here + 1 / elsewhere)
        if z_score > 0:
            weights[word] = z_score
    heaviest = sorted(weights.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    return dict(heaviest)


def voice_cloud(bubbles: Sequence[Bubble], voice: Voice) -> dict[str, float]:
    """Weigh the words a voice says more than every other voice does.

    Args:
        bubbles: The index's speech groups.
        voice: The voice the cloud is of.

    Returns:
        The voice's words and their weights, the heaviest first: nothing if it
        says nothing.

    """
    talk = spoken(bubbles)
    own = word_counts(bubble for bubble in talk if bubble.speaker in voice.speakers)
    others = word_counts(bubble for bubble in talk if bubble.speaker not in voice.speakers)
    return distinctive_words(own, others)


def era_cloud(bubbles: Sequence[Bubble], era: Era) -> dict[str, float]:
    """Weigh the words said more in an era's stories than in those of the other years.

    Args:
        bubbles: The index's speech groups.
        era: The years the cloud is of.

    Returns:
        The era's words and their weights, the heaviest first: nothing if the
        index has no story of those years.

    """
    talk = spoken(bubbles)
    own = word_counts(bubble for bubble in talk if era.holds(year_of(bubble)))
    others = word_counts(bubble for bubble in talk if not era.holds(year_of(bubble)))
    return distinctive_words(own, others)


def sound_words(text: str) -> list[str]:
    """Return the words of a sound effect, in capitals and in the order lettered.

    Args:
        text: A sound effect's words, plain.

    Returns:
        Its words of two letters or more, each as many times as it is lettered.

    """
    return [word for word in _WORD.findall(text.upper()) if len(word) >= _MIN_SOUND_LETTERS]


def sound_effect_counts(bubbles: Sequence[Bubble]) -> Counter[str]:
    """Count the sound effects each sound word is lettered in, in capitals.

    A word lettered three times in one effect ("BANG BANG BANG") is in one effect,
    and is counted once for it. A word is as it is lettered: the same noise with
    one more letter is another word.

    Args:
        bubbles: The index's speech groups.

    Returns:
        Each sound word of two letters or more, with the number of sound effects
        it is in.

    """
    counts: Counter[str] = Counter()
    for bubble in sound_effects(bubbles):
        # Each word once, in the order lettered. As a set they came in an order that
        # changed from run to run, the words' order in the count with it, and the
        # cloud drawn from the count was laid out anew each time.
        counts.update(list(dict.fromkeys(sound_words(bubble.text))))
    return counts


def sign_counts(bubbles: Iterable[Bubble]) -> Counter[str]:
    """Count the stories each word of the signs is in.

    A sign is lettered again in each panel it is seen in, and the Beagle Boys wear
    theirs: by the signs themselves, one long story of a shop was a shop's cloud, and
    BEAGLE BOYS INC. was most of it all.

    Args:
        bubbles: The index's speech groups.

    Returns:
        Each cloud word of a sign, less the SIGN_NAMES, with the number of stories
        that have a sign with it.

    """
    # A dict and not a set, for the order: see ``sound_effect_counts``.
    in_stories = dict.fromkeys(
        (bubble.title, word)
        for bubble in signs(bubbles)
        for word in words_of(bubble.text)
        if word not in SIGN_NAMES
    )
    return Counter(word for _title, word in in_stories)


def story_counts(bubbles: Iterable[Bubble], words: WordList) -> Counter[str]:
    """Count the stories each word of a list is said in.

    Args:
        bubbles: The index's speech groups.
        words: The words to look for.

    Returns:
        Each word somebody says, thinks or narrates, with the number of stories.

    """
    in_stories = dict.fromkeys(
        (bubble.title, word) for bubble in spoken(bubbles) for word in words.find_in(bubble.text)
    )
    return Counter(word for _title, word in in_stories)


def balloon_counts(bubbles: Iterable[Bubble], words: WordList) -> Counter[str]:
    """Count the balloons each word of a list is in.

    Args:
        bubbles: The index's speech groups.
        words: The words to look for.

    Returns:
        Each word somebody says, thinks or narrates, with the number of balloons and
        captions, a word said twice in one counted once for it.

    """
    return Counter(
        word for bubble in spoken(bubbles) for word in dict.fromkeys(words.find_in(bubble.text))
    )


def slang_era_cloud(bubbles: Sequence[Bubble], words: WordList, era: Era) -> dict[str, float]:
    """Weigh the words of a list said more in an era's stories than in the other years'.

    More of everything said, and not of the slang: an era with twice the slang has more
    of most of it.

    Args:
        bubbles: The index's speech groups.
        words: The words to look for.
        era: The years the cloud is of.

    Returns:
        The words in at least MIN_SLANG_STORIES of the era's stories and more its own
        than the other years', with their weights, the heaviest first.

    """
    talk = spoken(bubbles)
    theirs = [bubble for bubble in talk if era.holds(year_of(bubble))]
    rest = [bubble for bubble in talk if not era.holds(year_of(bubble))]
    in_stories = story_counts(theirs, words)
    weights = distinctive_words(
        Counter(word for bubble in theirs for word in words.find_in(bubble.text)),
        Counter(word for bubble in rest for word in words.find_in(bubble.text)),
        top_n=len(words.words),
        num_words=(
            sum(bubble.num_words for bubble in theirs),
            sum(bubble.num_words for bubble in rest),
        ),
    )
    of_enough = [word for word in weights if in_stories[word] >= MIN_SLANG_STORIES]
    return {word: weights[word] for word in of_enough[:MAX_CLOUD_WORDS]}

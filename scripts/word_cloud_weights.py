"""The weights behind the Statistics screen's word clouds: which words, and how big.

``generate_stats_images.py`` draws three kinds of cloud from the speech groups of the
search index, and this module works out what goes in each. It draws nothing and
imports no plotting library, so the unit tests reach all of it.

* **A voice's cloud** and **an era's cloud** are of the words that are *theirs*: said
  by that voice, or in those years, more than by the rest. A cloud of the words said
  most is the same cloud every time (SCROOGE, UNCLE, BOYS, MONEY led all four of the
  era clouds this replaces), so a word is weighed by how far its use here is from
  its use elsewhere, and not by its count.
* **The sound effects' cloud** is of every word lettered as a noise, weighed by the
  number of sound effects it is in.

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

from barks_reader.core.speech_statistics import sound_effects, spoken, year_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from barks_reader.core.speech_statistics import Bubble, Era, Voice

# The most words a cloud shows.
MAX_CLOUD_WORDS: Final = 120
# The fewest times a word must be said by a voice, or in an era, to be in its cloud.
MIN_USES: Final = 5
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
    own: Counter[str], others: Counter[str], top_n: int = MAX_CLOUD_WORDS
) -> dict[str, float]:
    """Weigh the words that are said more in one body of text than in the rest.

    Args:
        own: The count of each word in the text the cloud is of.
        others: The count of each word in all the rest.
        top_n: The most words to return.

    Returns:
        The words used at least MIN_USES times in ``own`` and more there than the
        rest would lead one to expect, each with its weight (the z-score of its
        log-odds ratio), the heaviest first; equal weights are in the words' order.

    """
    num_own, num_others = sum(own.values()), sum(others.values())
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
        lettered = dict.fromkeys(
            word for word in _WORD.findall(bubble.text.upper()) if len(word) >= _MIN_SOUND_LETTERS
        )
        counts.update(list(lettered))
    return counts

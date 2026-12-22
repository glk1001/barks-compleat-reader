"""The word clouds' weights: which words are a voice's or an era's own, and the sounds."""

# cspell:ignore señorita

from __future__ import annotations

from collections import Counter

import pytest
import word_cloud_weights as weights
from barks_fantagraphics.speech_types import BACKGROUND, DIALOGUE, NARRATION, SOUND_EFFECT, THOUGHT
from barks_reader.core.speech_statistics import DONALD, NEPHEWS, SCROOGE, Bubble, Era

ANDES = "Lost in the Andes!"  # submitted in 1948
POOR_OLD_MAN = "Only a Poor Old Man"  # 1951


def said(title: str, speaker: str, text: str, kind: str = DIALOGUE) -> Bubble:
    return Bubble(title, ("1", "001"), speaker, kind, text)


class TestWordsOf:
    def test_the_words_in_lower_case_and_in_order(self) -> None:
        assert weights.words_of("SQUARE EGGS, Unca Donald!") == ["square", "eggs", "unca", "donald"]

    def test_the_grammar_of_any_english_is_left_out(self) -> None:
        assert weights.words_of("I WILL NOT GO OVER THERE WITH YOU") == []

    def test_a_word_of_one_or_two_letters_is_left_out(self) -> None:
        assert weights.words_of("OH NO! AH, ME! OW! GOSH") == ["gosh"]

    @pytest.mark.parametrize(
        ("text", "word"),
        [
            ("DONALD'S", "donald"),
            ("SCROOGE'LL", "scrooge"),
            ("NEPHEWS'RE", "nephews"),
            ("DUCKS'VE", "ducks"),
            ("GYRO'D", "gyro"),
        ],
    )
    def test_a_contraction_or_a_possessive_is_the_word_it_is_of(self, text: str, word: str) -> None:
        assert weights.words_of(text) == [word]

    def test_a_contraction_of_a_stop_word_is_a_stop_word(self) -> None:
        assert weights.words_of("HE'LL SAY THAT'S WHAT WE'VE GOT, AND I'M SURE") == ["sure"]

    def test_a_negative_is_a_stop_word_whole_but_one_of_dialect_is_a_word(self) -> None:
        assert weights.words_of("CAN'T WON'T DIDN'T AIN'T") == ["ain't"]

    def test_an_apostrophe_or_a_hyphen_inside_a_word_is_part_of_it(self) -> None:
        assert weights.words_of("FIVE O'CLOCK, SECOND-RICHEST") == [
            "five",
            "o'clock",
            "second-richest",
        ]

    def test_one_at_either_end_is_not(self) -> None:
        assert weights.words_of("UNCA' DONALD, GET 'EM! WAIT--STOP-") == [
            "unca",
            "donald",
            "wait",
            "stop",
        ]

    def test_digits_and_punctuation_are_no_words(self) -> None:
        assert weights.words_of("$1,000,000.16 ... !!! 313 ___") == []

    def test_a_letter_with_an_accent_is_a_letter(self) -> None:
        assert weights.words_of("SÍ, SEÑORITA! TOUCHÉ, SEÑOR'S CAFÉ") == [
            "señorita",
            "touché",
            "señor",
            "café",
        ]

    def test_no_text_is_no_words(self) -> None:
        assert weights.words_of("") == []


def test_word_counts_are_of_every_bubble() -> None:
    bubbles = [said(ANDES, "Donald", "EGGS! SQUARE EGGS!"), said(ANDES, "Huey", "EGGS AGAIN")]

    assert weights.word_counts(bubbles) == Counter({"eggs": 3, "square": 1})


_OWN = Counter({"money": 40, "dime": 20, "gosh": 20, "bin": weights.MIN_USES - 1})
_OTHERS = Counter({"money": 5, "gosh": 60, "eggs": 80, "dime": 1})


class TestDistinctiveWords:
    def test_the_words_said_more_here_than_elsewhere_heaviest_first(self) -> None:
        found = weights.distinctive_words(_OWN, _OTHERS)

        assert list(found) == ["money", "dime"]
        assert found["money"] > found["dime"] > 0

    def test_a_word_said_less_here_is_not_in_the_cloud(self) -> None:
        # "gosh" is a quarter of the talk here, and more than that elsewhere.
        assert "gosh" not in weights.distinctive_words(_OWN, _OTHERS)

    def test_a_word_said_fewer_than_min_uses_times_is_not_in_the_cloud(self) -> None:
        assert "bin" not in weights.distinctive_words(_OWN, _OTHERS)
        often = _OWN + Counter({"bin": 1})
        assert "bin" in weights.distinctive_words(often, _OTHERS)

    def test_a_word_the_rest_never_say_is_weighed_and_does_not_fail(self) -> None:
        found = weights.distinctive_words(Counter({"bin": 30, "gosh": 30}), Counter({"gosh": 60}))

        assert list(found) == ["bin"]

    def test_the_prior_keeps_a_rare_word_below_a_common_one_of_the_same_lean(self) -> None:
        # Both are said here alone; the one said eight times as often is the surer.
        own = Counter({"money": 400, "dime": 50, "gosh": 550})
        others = Counter({"gosh": 1000})

        found = weights.distinctive_words(own, others)

        assert list(found) == ["money", "dime"]

    def test_at_most_top_n_words(self) -> None:
        found = weights.distinctive_words(_OWN, _OTHERS, top_n=1)

        assert list(found) == ["money"]

    def test_equal_weights_are_in_the_words_order(self) -> None:
        own = Counter({"zebra": 10, "apple": 10, "mango": 10})

        assert list(weights.distinctive_words(own, Counter({"gosh": 50}))) == [
            "apple",
            "mango",
            "zebra",
        ]

    @pytest.mark.parametrize(
        ("own", "others"),
        [
            (Counter(), Counter({"gosh": 9})),
            (Counter({"gosh": 9}), Counter()),
            (Counter(), Counter()),
        ],
    )
    def test_with_nothing_to_compare_there_is_no_cloud(
        self, own: Counter[str], others: Counter[str]
    ) -> None:
        assert weights.distinctive_words(own, others) == {}

    def test_the_same_counts_give_the_same_weights(self) -> None:
        first = weights.distinctive_words(_OWN, _OTHERS)

        assert list(weights.distinctive_words(_OWN, _OTHERS).items()) == list(first.items())


class TestVoiceCloud:
    BUBBLES = (
        said(ANDES, "Scrooge", "MONEY " * 10),
        said(ANDES, "Donald", "GOSH EGGS " * 10),
        said(ANDES, "Huey", "UNCA EGGS " * 10),
        said(ANDES, "nephews", "UNCA " * 10, THOUGHT),
    )

    def test_a_voices_cloud_is_of_the_words_it_says_more_than_the_others(self) -> None:
        assert list(weights.voice_cloud(self.BUBBLES, SCROOGE)) == ["money"]
        assert list(weights.voice_cloud(self.BUBBLES, DONALD)) == ["gosh", "eggs"]

    def test_the_nephews_are_one_voice(self) -> None:
        assert list(weights.voice_cloud(self.BUBBLES, NEPHEWS)) == ["unca"]

    def test_a_noise_and_a_sign_are_in_no_voices_cloud(self) -> None:
        bubbles = [
            *self.BUBBLES,
            said(ANDES, "Scrooge", "CLANK " * 50, SOUND_EFFECT),
            said(ANDES, "Scrooge", "BANK " * 50, BACKGROUND),
        ]

        assert list(weights.voice_cloud(bubbles, SCROOGE)) == ["money"]

    def test_a_voice_that_says_nothing_has_no_cloud(self) -> None:
        silent = [bubble for bubble in self.BUBBLES if bubble.speaker != "Scrooge"]

        assert weights.voice_cloud(silent, SCROOGE) == {}


class TestEraCloud:
    BUBBLES = (
        said(ANDES, "Donald", "GOSH " * 30),
        said(ANDES, "narrator", "PLAIN AWFUL " * 10, NARRATION),
        said(POOR_OLD_MAN, "Scrooge", "MONEY " * 10 + "GOSH " * 5),
    )

    def test_an_eras_cloud_is_of_the_words_said_more_in_its_years(self) -> None:
        # "gosh" is said in both, and is a larger part of the talk of 1948.
        assert set(weights.era_cloud(self.BUBBLES, Era(1947, 1950))) == {"gosh", "plain", "awful"}
        assert list(weights.era_cloud(self.BUBBLES, Era(1951, 1955))) == ["money"]

    def test_an_era_the_index_has_no_story_of_has_no_cloud(self) -> None:
        assert weights.era_cloud(self.BUBBLES, Era(1964, 1968)) == {}

    def test_an_era_that_is_every_story_has_nothing_to_differ_from(self) -> None:
        assert weights.era_cloud(self.BUBBLES, Era(1942, 1973)) == {}


class TestSoundEffectCounts:
    def test_a_sound_is_counted_once_for_each_effect_it_is_in(self) -> None:
        bubbles = [
            said(ANDES, "", "BANG! BANG! BANG!", SOUND_EFFECT),
            said(ANDES, "Donald", "Bang! Crash!", SOUND_EFFECT),
        ]

        assert weights.sound_effect_counts(bubbles) == Counter({"BANG": 2, "CRASH": 1})

    def test_a_sound_is_as_it_is_lettered(self) -> None:
        bubbles = [said(ANDES, "", "TAP", SOUND_EFFECT), said(ANDES, "", "TAPS", SOUND_EFFECT)]

        assert weights.sound_effect_counts(bubbles) == Counter({"TAP": 1, "TAPS": 1})

    def test_a_single_letter_is_no_sound_and_a_hyphen_joins_one(self) -> None:
        bubbles = [said(ANDES, "", "Z Z Z OW! KA-POW! RAT-A-TAT", SOUND_EFFECT)]

        assert weights.sound_effect_counts(bubbles) == Counter(
            {"OW": 1, "KA-POW": 1, "RAT-A-TAT": 1}
        )

    def test_a_sound_with_an_accent_is_one_sound(self) -> None:
        bubbles = [said(ANDES, "", "OLÉ! POW!", SOUND_EFFECT)]

        assert weights.sound_effect_counts(bubbles) == Counter({"OLÉ": 1, "POW": 1})

    def test_the_words_are_counted_in_the_order_lettered(self) -> None:
        # Gathered as a set they came in an order that changed from run to run, and
        # the cloud of them, which lays equal words out in the order given, with it.
        lettered = ["ZIP", "BANG", "CLANK", "THUD", "WHAM", "POP", "FIZZ", "SNAP", "BOOM", "TICK"]
        bubbles = [said(ANDES, "", " ".join([*lettered, "ZIP"]), SOUND_EFFECT)]

        assert list(weights.sound_effect_counts(bubbles)) == lettered

    def test_talk_is_no_sound_effect(self) -> None:
        assert weights.sound_effect_counts([said(ANDES, "Donald", "CRASH! WHAT WAS THAT?")]) == {}

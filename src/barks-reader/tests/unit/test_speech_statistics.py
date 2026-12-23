"""The speech charts' numbers, and the lists of charts and clouds the screen shows."""

from __future__ import annotations

from itertools import pairwise

import pytest
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comic_book_info import get_located_one_pagers
from barks_fantagraphics.speech_types import (
    BACKGROUND,
    DIALOGUE,
    GROUP_TYPE_OPTIONS,
    NARRATION,
    SOUND_EFFECT,
    THOUGHT,
    TITLE,
)
from barks_reader.core import speech_statistics
from barks_reader.core.corpus_stats import get_stories
from barks_reader.core.speech_statistics import (
    ALL_THREE,
    CLOUD_GLOB,
    CLOUD_ITEMS,
    DIALOGUE_WORDS,
    DONALD,
    ERAS,
    GYRO,
    MIN_STORY_PAGES,
    MIN_THOUGHT_WORDS,
    NEPHEWS,
    PAGE_SPEECH_CHART_FILES,
    SCROOGE,
    SIGNS_KEY,
    SLANG_ERAS,
    SOUND_EFFECTS_KEY,
    SPEECH_CHART_FILES,
    SPEECH_ITEMS,
    THE_THINKERS,
    THE_THREE,
    THOUGHT_WORDS,
    VOICES,
    Bubble,
    Era,
    NoGroupTypesError,
    bubbles_from_stored_fields,
    charted_years,
    cloud_file,
    dialogue_and_thought_by_year,
    signs,
    slang_era_key,
    sound_effects,
    speech_series,
    spoken,
    spoken_words_in_all,
    stories_not_indexed,
    story_of,
    talk_by_year,
    talkiest_stories,
    thought_by_speaker,
    thought_by_year,
    thought_words_in_all,
    thoughts,
    voice_name,
    words_by_speaker,
    words_per_balloon,
    words_per_page,
    year_of,
    years_left_out,
)
from barks_reader.core.statistics_series import (
    CHART_FILES,
    PAGE_CHART_FILES,
    Part,
    Series,
    dump_series,
    load_series,
    page_chart_file,
)

PIRATE_GOLD = "Donald Duck Finds Pirate Gold"  # submitted in 1942
ANDES = "Lost in the Andes!"  # 1948
POOR_OLD_MAN = "Only a Poor Old Man"  # 1951
FAULTY_FORTUNE = "Faulty Fortune"  # 1955, and not Barks's own title
YEAR_1942, YEAR_1948, YEAR_1951 = 1942, 1948, 1951


def said(
    title: str,
    speaker: str,
    num_words: int,
    *,
    page: str = "001",
    kind: str = DIALOGUE,
    volume: str = "1",
) -> Bubble:
    """Return a bubble of ``num_words`` words."""
    return Bubble(title, (volume, page), speaker, kind, " ".join(["word"] * num_words))


class TestBubblesFromStoredFields:
    @staticmethod
    def _fields(**changed: str) -> dict[str, str]:
        return {
            "title": ANDES,
            "fanta_vol": "7",
            "fanta_page": "041",
            "speaker": "Donald",
            "type": DIALOGUE,
            "content_raw": "SQUARE EGGS!",
            **changed,
        }

    def test_a_group_is_read_with_its_page_speaker_and_type(self) -> None:
        assert bubbles_from_stored_fields([self._fields()]) == [
            Bubble(ANDES, ("7", "041"), "Donald", DIALOGUE, "SQUARE EGGS!")
        ]

    def test_the_text_is_plain_and_a_word_broken_by_the_lettering_is_joined(self) -> None:
        raw = "GO TO [b]DUCK[/b]\u00ad\nBURG,  DUK\nDUK!"

        (bubble,) = bubbles_from_stored_fields([self._fields(content_raw=raw)])

        assert bubble.text == "GO TO DUCKBURG, DUK DUK!"
        assert bubble.num_words == 5  # noqa: PLR2004

    @pytest.mark.parametrize(
        ("text", "num_words"),
        [
            ("WELL \u2014 I ...", 2),
            ("?", 0),
            ("", 0),
            ("$ 100 !", 1),
            ("THAT'S SECOND-RICHEST, SE\u00d1OR!", 3),
        ],
    )
    def test_punctuation_by_itself_is_no_word(self, text: str, num_words: int) -> None:
        assert Bubble(ANDES, ("7", "041"), "Donald", DIALOGUE, text).num_words == num_words

    def test_a_group_with_no_speaker_has_none(self) -> None:
        fields = self._fields()
        del fields["speaker"]

        assert bubbles_from_stored_fields([fields])[0].speaker == ""

    def test_the_groups_are_in_the_order_given(self) -> None:
        stored = [self._fields(fanta_page=page) for page in ("043", "041", "042")]

        assert [b.page[1] for b in bubbles_from_stored_fields(stored)] == ["043", "041", "042"]

    @pytest.mark.parametrize("kind", GROUP_TYPE_OPTIONS)
    def test_every_type_of_lettering_is_read(self, kind: str) -> None:
        assert bubbles_from_stored_fields([self._fields(type=kind)])[0].type == kind

    def test_an_index_built_before_the_types_is_refused(self) -> None:
        old = self._fields()
        del old["type"]
        stored = [self._fields(), old, old]

        with pytest.raises(NoGroupTypesError) as refused:
            bubbles_from_stored_fields(stored)

        message = str(refused.value)
        assert message.startswith("2 of the index's 3 speech groups have no known type")
        assert f'the first is in "{ANDES}" on page 041 of volume 7' in message
        assert message.endswith("Rebuild the index.")

    def test_a_type_this_module_does_not_know_is_refused_and_named(self) -> None:
        with pytest.raises(NoGroupTypesError, match='with the type "whisper"'):
            bubbles_from_stored_fields([self._fields(type="whisper")])

    def test_no_groups_is_no_bubbles(self) -> None:
        assert bubbles_from_stored_fields([]) == []


class TestWhoseWordsAreCounted:
    def test_talk_is_dialogue_thought_and_narration(self) -> None:
        bubbles = [said(ANDES, "Donald", 1, kind=kind) for kind in GROUP_TYPE_OPTIONS]

        assert [bubble.type for bubble in spoken(bubbles)] == [DIALOGUE, NARRATION, THOUGHT]

    def test_a_sound_effect_is_a_noise_and_nothing_else_is(self) -> None:
        bubbles = [said(ANDES, "Donald", 1, kind=kind) for kind in GROUP_TYPE_OPTIONS]

        assert [bubble.type for bubble in sound_effects(bubbles)] == [SOUND_EFFECT]
        assert [bubble.type for bubble in signs(bubbles)] == [BACKGROUND]

    def test_a_thought_is_a_thought_and_nothing_else_is(self) -> None:
        bubbles = [said(ANDES, "Donald", 1, kind=kind) for kind in GROUP_TYPE_OPTIONS]

        assert [bubble.type for bubble in thoughts(bubbles)] == [THOUGHT]

    def test_the_words_of_thought_in_all(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 3, kind=THOUGHT),
            said(ANDES, "", 4, kind=THOUGHT),
            said(ANDES, "Donald", 5),
            said(ANDES, "narrator", 6, kind=NARRATION),
        ]

        # A thought the index names nobody for is still a thought.
        assert thought_words_in_all(bubbles) == 3 + 4
        assert thought_words_in_all([]) == 0

    def test_the_words_in_all_are_the_words_of_talk(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 3),
            said(ANDES, "narrator", 4, kind=NARRATION),
            said(ANDES, "", 5, kind=BACKGROUND),
            said(ANDES, "Donald", 6, kind=SOUND_EFFECT),
            said(ANDES, "", 7, kind=TITLE),
        ]

        assert spoken_words_in_all(bubbles) == 3 + 4


class TestTheVoices:
    def test_each_nephew_and_the_three_together_are_one_voice(self) -> None:
        assert {voice_name(name) for name in ("Huey", "Dewey", "Louie", "nephews")} == {
            NEPHEWS.name
        }

    def test_donald_is_donald(self) -> None:
        # The chart's label is his first name alone.
        assert voice_name("Donald") == "Donald" == DONALD.name

    def test_a_caption_is_the_narrators(self) -> None:
        assert voice_name("narrator") == "The narrator"

    def test_a_cast_name_is_shown_as_the_reader_shows_a_speaker(self) -> None:
        assert voice_name("The Beagle Boys") == "The Beagle Boys"
        assert voice_name("other:a parrot") == "A Parrot"

    @pytest.mark.parametrize("speaker", ["", "none", "unknown"])
    def test_nobody_has_no_name(self, speaker: str) -> None:
        # The reader shows a speaker nobody could tell as "Unknown": no voice to rank.
        assert voice_name(speaker) == ""

    def test_no_stored_speaker_is_two_voices(self) -> None:
        speakers = [speaker for voice in VOICES for speaker in voice.speakers]
        assert len(speakers) == len(set(speakers))

    def test_a_voices_key_is_its_own_and_fit_for_a_file_name(self) -> None:
        keys = [voice.key for voice in VOICES]
        assert len(keys) == len(set(keys))
        assert all(key.replace("_", "").isalpha() and key.islower() for key in keys)

    def test_the_three_are_voices_with_a_cloud(self) -> None:
        assert THE_THREE == (DONALD, NEPHEWS, SCROOGE)
        assert set(THE_THREE) <= set(VOICES)


class TestStoryOf:
    def test_the_year_of_a_story_is_the_year_it_was_submitted(self) -> None:
        assert year_of(said(PIRATE_GOLD, "Donald", 1)) == YEAR_1942
        assert year_of(said(ANDES, "Donald", 1)) == story_of(ANDES).submitted_year == YEAR_1948

    def test_a_title_that_is_no_story_is_named(self) -> None:
        with pytest.raises(KeyError) as missing:
            story_of("Not a Story")

        assert missing.value.args[0] == (
            'The index has speech under "Not a Story", which is not a story.'
        )


class TestTalkByYear:
    def test_each_voices_share_of_its_years_words(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 50),
            said(ANDES, "Huey", 20),
            said(ANDES, "nephews", 5),
            said(ANDES, "Scrooge", 10),
            said(ANDES, "other:a professor", 15),
        ]

        assert talk_by_year(bubbles) == Series(
            "talk_by_year",
            (YEAR_1948,),
            (85.0,),
            (
                Part(DONALD.name, (50.0,)),
                Part(NEPHEWS.name, (25.0,)),
                Part(SCROOGE.name, (10.0,)),
            ),
        )

    def test_the_years_are_in_order_whatever_the_bubbles_order(self) -> None:
        bubbles = [said(POOR_OLD_MAN, "Donald", 1), said(PIRATE_GOLD, "Donald", 1)]

        assert talk_by_year(bubbles).labels == (YEAR_1942, YEAR_1951)

    def test_a_voice_has_no_share_before_its_first_word_and_none_after_is_zero(self) -> None:
        bubbles = [
            said(PIRATE_GOLD, "Donald", 4),
            said(ANDES, "Scrooge", 1),
            said(ANDES, "Donald", 3),
            said(POOR_OLD_MAN, "Donald", 2),
        ]

        scrooge = talk_by_year(bubbles).parts[2]

        # He is not drawn before he arrives; a later year without him is a nought.
        assert scrooge == Part(SCROOGE.name, (None, 25.0, 0.0))

    def test_a_voice_that_never_speaks_has_no_share_in_any_year(self) -> None:
        series = talk_by_year([said(ANDES, "Donald", 2), said(POOR_OLD_MAN, "Donald", 2)])

        assert series.parts[1] == Part(NEPHEWS.name, (None, None))

    def test_the_three_together_are_worked_out_from_the_words(self) -> None:
        # A third each rounds to 33.3: the three rounded parts add to 99.9.
        bubbles = [said(ANDES, speaker, 1) for speaker in ("Donald", "Dewey", "Scrooge")]

        series = talk_by_year(bubbles)

        assert [part.values for part in series.parts] == [(33.3,)] * 3
        assert series.values == (100.0,)

    def test_only_talk_is_counted(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 1),
            said(ANDES, "Gyro", 1, kind=THOUGHT),
            said(ANDES, "Donald", 98, kind=SOUND_EFFECT),
            said(ANDES, "", 98, kind=BACKGROUND),
        ]

        assert talk_by_year(bubbles).values == (50.0,)

    def test_a_voice_outside_the_three_is_in_no_part(self) -> None:
        series = talk_by_year([said(ANDES, "Gyro", 3), said(ANDES, "narrator", 1)])

        assert series.values == (0.0,)
        assert [part.name for part in series.parts] == [voice.name for voice in THE_THREE]

    def test_the_line_of_the_three_together_is_no_voices_name(self) -> None:
        assert ALL_THREE not in {voice.name for voice in VOICES}

    def test_no_bubbles_is_no_years(self) -> None:
        series = talk_by_year([])

        assert (series.labels, series.values) == ((), ())
        assert all(part.values == () for part in series.parts)


def thought(title: str, speaker: str, num_words: int) -> Bubble:
    """Return a thought bubble of ``num_words`` words."""
    return said(title, speaker, num_words, kind=THOUGHT)


class TestThoughtByYear:
    def test_each_thinkers_share_of_its_years_words_of_thought(self) -> None:
        bubbles = [
            thought(ANDES, "Donald", 500),
            thought(ANDES, "Scrooge", 200),
            thought(ANDES, "Gyro", 100),
            thought(ANDES, "Gladstone", 200),
        ]

        assert thought_by_year(bubbles) == Series(
            "thought_by_year",
            (YEAR_1948,),
            (80.0,),
            (
                Part(DONALD.name, (50.0,)),
                Part(SCROOGE.name, (20.0,)),
                Part(GYRO.name, (10.0,)),
            ),
        )

    def test_the_thinkers_are_donald_scrooge_and_gyro(self) -> None:
        # The nephews say a quarter of the words, and think next to none of them.
        assert THE_THINKERS == (DONALD, SCROOGE, GYRO)
        assert NEPHEWS not in THE_THINKERS

    def test_only_thought_is_counted(self) -> None:
        bubbles = [
            thought(ANDES, "Donald", MIN_THOUGHT_WORDS),
            said(ANDES, "Scrooge", 9 * MIN_THOUGHT_WORDS),
            said(ANDES, "narrator", MIN_THOUGHT_WORDS, kind=NARRATION),
            said(ANDES, "Donald", MIN_THOUGHT_WORDS, kind=SOUND_EFFECT),
        ]

        series = thought_by_year(bubbles)

        assert series.values == (100.0,)
        assert series.parts[0] == Part(DONALD.name, (100.0,))

    def test_a_year_of_few_words_of_thought_is_left_out(self) -> None:
        bubbles = [
            thought(PIRATE_GOLD, "Donald", MIN_THOUGHT_WORDS - 1),
            thought(ANDES, "Donald", MIN_THOUGHT_WORDS),
        ]

        assert thought_by_year(bubbles).labels == (YEAR_1948,)

    def test_a_years_words_are_every_thinkers_and_not_the_threes_alone(self) -> None:
        # Words enough between them all, though not of the three.
        bubbles = [thought(ANDES, "Donald", 1), thought(ANDES, "Daisy", MIN_THOUGHT_WORDS - 1)]

        series = thought_by_year(bubbles)

        assert series.labels == (YEAR_1948,)
        assert series.values == (0.5,)

    def test_a_thinker_has_no_share_before_a_first_thought_and_none_after_is_zero(self) -> None:
        bubbles = [
            thought(PIRATE_GOLD, "Donald", 400),
            thought(ANDES, "Gyro", 100),
            thought(ANDES, "Donald", 300),
            thought(POOR_OLD_MAN, "Donald", 200),
        ]

        gyro = thought_by_year(bubbles).parts[2]

        assert gyro == Part(GYRO.name, (None, 25.0, 0.0))

    def test_a_first_thought_in_a_year_left_out_still_starts_the_line(self) -> None:
        # Gyro's first few words of thought are in a year too thin to chart: his line
        # starts in the first charted year after, at nought.
        bubbles = [
            thought(PIRATE_GOLD, "Gyro", 1),
            thought(ANDES, "Donald", MIN_THOUGHT_WORDS),
        ]

        series = thought_by_year(bubbles)

        assert series.labels == (YEAR_1948,)
        assert series.parts[2] == Part(GYRO.name, (0.0,))

    def test_no_thought_is_no_years(self) -> None:
        series = thought_by_year([said(ANDES, "Donald", MIN_THOUGHT_WORDS)])

        assert (series.labels, series.values) == ((), ())
        assert [part.name for part in series.parts] == [voice.name for voice in THE_THINKERS]
        assert all(part.values == () for part in series.parts)


class TestThoughtBySpeaker:
    def test_the_voices_ranked_by_the_words_they_think(self) -> None:
        bubbles = [
            thought(ANDES, "Gyro", 5),
            thought(ANDES, "Huey", 2),
            thought(POOR_OLD_MAN, "Louie", 4),
            thought(ANDES, "Donald", 3),
            said(ANDES, "Donald", 90),
            said(ANDES, "narrator", 90, kind=NARRATION),
        ]

        assert thought_by_speaker(bubbles) == Series(
            "thought_by_speaker", (NEPHEWS.name, "Gyro Gearloose", "Donald"), (6, 5, 3)
        )

    def test_a_thought_with_no_thinker_is_no_voices(self) -> None:
        bubbles = [thought(ANDES, "unknown", 9), thought(ANDES, "", 9), thought(ANDES, "Daisy", 1)]

        assert thought_by_speaker(bubbles).labels == ("Daisy Duck",)

    def test_at_most_top_n_voices(self) -> None:
        bubbles = [thought(ANDES, name, words) for name, words in (("Gyro", 3), ("Daisy", 2))]
        bubbles.append(thought(ANDES, "Donald", 1))

        assert thought_by_speaker(bubbles, top_n=2).labels == ("Gyro Gearloose", "Daisy Duck")

    def test_no_thought_is_no_rows(self) -> None:
        assert thought_by_speaker([said(ANDES, "Donald", 3)]).labels == ()


class TestDialogueAndThoughtByYear:
    def test_each_years_words_of_dialogue_and_of_thought(self) -> None:
        bubbles = [
            said(POOR_OLD_MAN, "Scrooge", 7),
            thought(POOR_OLD_MAN, "Scrooge", 2),
            said(ANDES, "Donald", 5),
            said(ANDES, "", 4),
            thought(ANDES, "unknown", 3),
        ]

        assert dialogue_and_thought_by_year(bubbles) == Series(
            "dialogue_and_thought_by_year",
            (YEAR_1948, YEAR_1951),
            (12, 9),
            (Part(DIALOGUE_WORDS, (9, 7)), Part(THOUGHT_WORDS, (3, 2))),
        )

    def test_a_caption_and_the_lettering_are_neither(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 1),
            said(ANDES, "narrator", 9, kind=NARRATION),
            said(ANDES, "Donald", 9, kind=SOUND_EFFECT),
            said(ANDES, "", 9, kind=BACKGROUND),
            said(ANDES, "", 9, kind=TITLE),
        ]

        assert dialogue_and_thought_by_year(bubbles).values == (1,)

    def test_a_year_of_one_kind_alone_has_a_nought_of_the_other(self) -> None:
        bubbles = [said(PIRATE_GOLD, "Donald", 4), thought(ANDES, "Donald", 3)]

        series = dialogue_and_thought_by_year(bubbles)

        assert series.labels == (YEAR_1942, YEAR_1948)
        assert [part.values for part in series.parts] == [(4, 0), (0, 3)]
        assert series.values == (4, 3)

    def test_a_year_of_captions_alone_is_no_year(self) -> None:
        bubbles = [said(PIRATE_GOLD, "narrator", 4, kind=NARRATION), said(ANDES, "Donald", 1)]

        assert dialogue_and_thought_by_year(bubbles).labels == (YEAR_1948,)

    def test_the_two_kinds_have_names_of_their_own(self) -> None:
        assert DIALOGUE_WORDS != THOUGHT_WORDS
        assert not {DIALOGUE_WORDS, THOUGHT_WORDS} & {voice.name for voice in VOICES}


class TestWordsBySpeaker:
    def test_the_voices_ranked_by_their_words(self) -> None:
        bubbles = [
            said(ANDES, "Huey", 4),
            said(ANDES, "Louie", 3),
            said(ANDES, "Donald", 5),
            said(ANDES, "narrator", 2, kind=NARRATION),
            said(POOR_OLD_MAN, "Donald", 1, kind=THOUGHT),
        ]

        assert words_by_speaker(bubbles) == Series(
            "words_by_speaker", (NEPHEWS.name, "Donald", "The narrator"), (7, 6, 2)
        )

    def test_words_with_no_speaker_are_no_voices(self) -> None:
        bubbles = [said(ANDES, "unknown", 9), said(ANDES, "", 9), said(ANDES, "Daisy", 1)]

        assert words_by_speaker(bubbles).labels == ("Daisy Duck",)

    def test_a_noise_a_character_makes_is_not_their_words(self) -> None:
        bubbles = [said(ANDES, "Donald", 1), said(ANDES, "Donald", 9, kind=SOUND_EFFECT)]

        assert words_by_speaker(bubbles).values == (1,)

    def test_at_most_top_n_voices(self) -> None:
        bubbles = [said(ANDES, name, words) for name, words in (("Gyro", 3), ("Daisy", 2))]
        bubbles.append(said(ANDES, "Donald", 1))

        assert words_by_speaker(bubbles, top_n=2).labels == ("Gyro Gearloose", "Daisy Duck")


class TestWordsPerBalloon:
    def test_the_same_voices_ranked_by_their_average_balloon(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 10),
            said(ANDES, "Donald", 5),
            said(ANDES, "Gyro", 12),
            said(ANDES, "Huey", 2),
            said(ANDES, "Dewey", 3),
            said(ANDES, "Louie", 3),
        ]

        assert words_per_balloon(bubbles) == Series(
            "words_per_balloon", ("Gyro Gearloose", "Donald", NEPHEWS.name), (12.0, 7.5, 2.7)
        )

    def test_a_balloon_of_no_words_is_still_a_balloon(self) -> None:
        wordless = Bubble(ANDES, ("1", "001"), "Donald", DIALOGUE, "?")

        series = words_per_balloon([said(ANDES, "Donald", 6), wordless])

        assert series.values == (3.0,)

    def test_a_voice_cut_from_words_by_speaker_is_not_here_either(self) -> None:
        # One long speech from a voice of few words would lead the chart.
        bubbles = [said(ANDES, "Donald", 3), said(ANDES, "Donald", 3), said(ANDES, "Gyro", 5)]

        assert words_per_balloon(bubbles, top_n=1) == Series(
            "words_per_balloon", ("Donald",), (3.0,)
        )
        assert set(words_per_balloon(bubbles).labels) == set(words_by_speaker(bubbles).labels)


class TestWordsPerPage:
    def test_a_years_words_of_talk_over_its_pages(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 30, page="041"),
            said(ANDES, "Huey", 10, page="041"),
            said(ANDES, "Donald", 20, page="042"),
            said(POOR_OLD_MAN, "Scrooge", 7, page="010", volume="12"),
        ]

        assert words_per_page(bubbles) == Series("words_per_page", (YEAR_1948, YEAR_1951), (30, 7))

    def test_a_page_of_lettering_and_no_talk_is_still_a_page(self) -> None:
        bubbles = [
            said(ANDES, "Donald", 30, page="041"),
            said(ANDES, "", 99, page="042", kind=SOUND_EFFECT),
        ]

        assert words_per_page(bubbles).values == (15,)

    def test_the_same_page_number_in_two_volumes_is_two_pages(self) -> None:
        bubbles = [
            said(PIRATE_GOLD, "Donald", 10, page="001", volume="1"),
            said("The Victory Garden", "Donald", 30, page="001", volume="2"),
        ]

        assert words_per_page(bubbles) == Series("words_per_page", (YEAR_1942,), (20,))

    def test_a_year_of_lettering_alone_has_no_words(self) -> None:
        assert words_per_page([said(ANDES, "", 5, kind=TITLE)]).values == (0,)


class TestTalkiestStories:
    @staticmethod
    def _story(title: str, num_pages: int, words_a_page: int) -> list[Bubble]:
        return [
            said(title, "Donald", words_a_page, page=f"{page:03d}") for page in range(num_pages)
        ]

    def test_the_stories_ranked_by_their_words_to_the_page(self) -> None:
        bubbles = [*self._story(ANDES, 8, 100), *self._story(POOR_OLD_MAN, 10, 120)]

        assert talkiest_stories(bubbles) == Series(
            "talkiest_stories", (POOR_OLD_MAN, ANDES), (120, 100)
        )

    def test_a_short_story_is_not_ranked(self) -> None:
        # A one-page gag of four crowded panels would lead it.
        bubbles = [
            *self._story(ANDES, MIN_STORY_PAGES, 10),
            *self._story(PIRATE_GOLD, MIN_STORY_PAGES - 1, 500),
        ]

        assert talkiest_stories(bubbles).labels == (ANDES,)

    def test_a_title_that_is_not_his_own_is_shown_in_parentheses(self) -> None:
        series = talkiest_stories(self._story(FAULTY_FORTUNE, 10, 50))

        assert series.labels == ("(Faulty Fortune)",)

    def test_only_talk_is_counted_but_every_page_is(self) -> None:
        bubbles = [
            *self._story(ANDES, 8, 20),
            said(ANDES, "", 400, page="100", kind=SOUND_EFFECT),
            said(ANDES, "", 400, page="101", kind=BACKGROUND),
        ]

        assert talkiest_stories(bubbles).values == (16,)

    def test_at_most_top_n_stories(self) -> None:
        bubbles = [*self._story(ANDES, 8, 100), *self._story(POOR_OLD_MAN, 8, 120)]

        assert talkiest_stories(bubbles, top_n=1).labels == (POOR_OLD_MAN,)


def _every_story_but(*left: str) -> list[Bubble]:
    """Return a bubble of every story there is, but for some."""
    titles = [ENUM_TO_STR_TITLE[info.title] for info in get_stories()]
    assert set(left) <= set(titles)
    return [said(title, "Donald", 2) for title in titles if title not in left]


class TestYearsLeftOut:
    def test_an_index_of_every_story_leaves_out_none(self) -> None:
        assert years_left_out(_every_story_but()) == ()

    def test_an_index_of_nothing_leaves_out_every_year(self) -> None:
        assert years_left_out([]) == tuple(sorted({info.submitted_year for info in get_stories()}))

    def test_a_year_missing_a_long_story_is_left_out(self) -> None:
        # 64 of the year's pages: well over a tenth.
        assert years_left_out(_every_story_but(PIRATE_GOLD)) == (YEAR_1942,)

    def test_a_year_missing_a_short_story_is_kept(self) -> None:
        assert years_left_out(_every_story_but("Attic Antics")) == ()  # 8 pages of 220

    def test_the_line_is_a_share_of_the_years_pages(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(speech_statistics, "MAX_SHARE_OF_PAGES_MISSING", 8 / 220)
        assert years_left_out(_every_story_but("Attic Antics")) == ()  # as many, and not more

        monkeypatch.setattr(speech_statistics, "MAX_SHARE_OF_PAGES_MISSING", 7.9 / 220)
        assert years_left_out(_every_story_but("Attic Antics")) == (YEAR_1951,)

    def test_a_one_pager_with_a_known_page_is_not_missed(self) -> None:
        # Its words are under the story that has its page, where one has.
        one_pagers = {ENUM_TO_STR_TITLE[title] for title in get_located_one_pagers()}

        assert years_left_out(_every_story_but(*one_pagers)) == ()

    def test_the_stories_not_indexed_leave_out_a_one_pager_with_a_known_page(self) -> None:
        one_pagers = {ENUM_TO_STR_TITLE[title] for title in get_located_one_pagers()}

        missing = stories_not_indexed(_every_story_but(PIRATE_GOLD, "Attic Antics", *one_pagers))

        assert [ENUM_TO_STR_TITLE[info.title] for info in missing] == [PIRATE_GOLD, "Attic Antics"]

    @pytest.mark.parametrize(
        ("left_out", "last", "count"),
        [
            ((), 1973, 32),
            # 1969 alone, seven years on, is not charted; nor 1969 and 1970.
            ((*range(1962, 1969), *range(1970, 1974)), 1961, 20),
            ((*range(1962, 1969), *range(1971, 1974)), 1961, 20),
            ((1965,), 1973, 31),  # a gap of one, and eight years after it
            ((1951, *range(1970, 1974)), 1969, 27),
            (tuple(range(1942, 1974)), None, 0),
        ],
    )
    def test_the_charted_years(self, left_out: tuple[int, ...], last: int, count: int) -> None:
        years = charted_years(left_out)

        assert max(years, default=None) == last
        assert len(years) == count
        assert not set(years) & set(left_out)

    def test_only_the_by_year_series_leave_the_year_out(self) -> None:
        bubbles = [
            *(b for b in _every_story_but(PIRATE_GOLD)),
            *(
                said(title, "Daisy", MIN_THOUGHT_WORDS, kind=THOUGHT)
                for title in ("The Victory Garden", ANDES)
            ),
        ]
        assert year_of(bubbles[-2]) == YEAR_1942
        by_name = {series.name: series for series in speech_series(bubbles)}

        by_year = [
            name
            for name in SPEECH_CHART_FILES
            if by_name[name].labels and isinstance(by_name[name].labels[0], int)
        ]
        assert by_year == [
            "talk_by_year",
            "thought_by_year",
            "dialogue_and_thought_by_year",
            "words_per_page",
        ]
        for name in by_year:
            assert YEAR_1942 not in by_name[name].labels, name
            assert YEAR_1948 in by_name[name].labels, name
        # The rankings are of every bubble, the left out year's among them.
        assert by_name["thought_by_speaker"].values == (2 * MIN_THOUGHT_WORDS,)


class TestTheSeriesAndTheirFiles:
    def test_every_speech_chart_has_a_series_and_a_file_in_menu_order(self) -> None:
        names = [series.name for series in speech_series([said(ANDES, "Donald", 1)])]

        assert names == list(SPEECH_CHART_FILES)
        assert [filename for _label, filename in SPEECH_ITEMS] == list(SPEECH_CHART_FILES.values())

    def test_the_thinking_charts_follow_the_talking_ones_in_the_menu(self) -> None:
        assert [label for label, _filename in SPEECH_ITEMS][:5] == [
            "Who Talks, by Year",
            "Who Does the Talking",
            "Who Thinks, by Year",
            "Who Does the Thinking",
            "Dialogue and Thought",
        ]

    def test_every_speech_chart_has_a_page_shaped_file_of_its_own(self) -> None:
        assert PAGE_SPEECH_CHART_FILES.keys() == SPEECH_CHART_FILES.keys()
        assert PAGE_SPEECH_CHART_FILES["talk_by_year"] == "talk_by_year-page.png"

    def test_no_speech_chart_shares_a_name_or_a_file_with_a_corpus_chart(self) -> None:
        # Both are in one sidecar, by name, and in one folder.
        assert not SPEECH_CHART_FILES.keys() & CHART_FILES.keys()
        every = [
            *CHART_FILES.values(),
            *PAGE_CHART_FILES.values(),
            *SPEECH_CHART_FILES.values(),
            *PAGE_SPEECH_CHART_FILES.values(),
        ]
        assert len(every) == len(set(every))

    def test_the_series_go_through_the_sidecar_unchanged(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Three stories are no whole year: every year is let in, to have parts to write.
        monkeypatch.setattr(speech_statistics, "MAX_SHARE_OF_PAGES_MISSING", 1.0)
        bubbles = [
            said(PIRATE_GOLD, "Donald", 7),
            said(ANDES, "Scrooge", 3),
            said(ANDES, "Louie", 4),
            *[said(POOR_OLD_MAN, "Scrooge", 31, page=f"{page:03d}") for page in range(9)],
        ]
        series = speech_series(bubbles)

        assert load_series(dump_series(series)) == series

    def test_no_bubbles_is_every_chart_empty(self) -> None:
        assert all(series.labels == () for series in speech_series([]))


class TestTheClouds:
    def test_an_eras_key_and_label_are_its_years(self) -> None:
        era = Era(1947, 1950)

        assert era.key == "1947-50"
        assert era.label == "1947\u201350"  # an en dash

    def test_an_era_ending_early_in_a_century_keeps_two_digits(self) -> None:
        assert Era(1998, 2003).key == "1998-03"

    def test_an_era_holds_its_first_and_last_years(self) -> None:
        era = Era(1947, 1950)

        assert [year for year in range(1945, 1953) if era.holds(year)] == [1947, 1948, 1949, 1950]

    def test_every_year_a_story_was_submitted_in_is_in_one_era(self) -> None:
        assert ERAS[0].start == YEAR_1942
        for before, after in pairwise(ERAS):
            assert after.start == before.end + 1
        assert all(era.start <= era.end for era in ERAS)

    def test_the_slang_eras_are_every_year_once(self) -> None:
        before, after = SLANG_ERAS

        assert (before.start, after.end) == (ERAS[0].start, ERAS[-1].end)
        assert after.start == before.end + 1

    def test_a_clouds_file_is_named_for_its_key(self) -> None:
        assert cloud_file(slang_era_key(SLANG_ERAS[0])) == "cloud_slang_1942-50.png"
        assert cloud_file("scrooge") == "cloud_scrooge.png"
        assert page_chart_file(cloud_file("1951-55")) == "cloud_1951-55-page.png"

    def test_the_menu_lists_the_voices_the_sounds_the_signs_the_slang_then_the_eras(self) -> None:
        labels = [label for label, _filename in CLOUD_ITEMS]

        assert labels[: len(VOICES)] == [voice.name for voice in VOICES]
        assert labels[len(VOICES)] == "Sound Effects"
        assert labels[len(VOICES) + 1] == "The Signs"
        assert labels[len(VOICES) + 2 : -len(ERAS)] == [
            "The Slang",
            "Slang, 1942\u201350",
            "Slang, 1951\u201373",
            "The Exclamations",
            "The Made-Up Words",
        ]
        assert labels[-len(ERAS) :] == [era.label for era in ERAS]
        assert CLOUD_ITEMS[len(VOICES)][1] == cloud_file(SOUND_EFFECTS_KEY)
        assert CLOUD_ITEMS[len(VOICES) + 1][1] == cloud_file(SIGNS_KEY)

    def test_every_cloud_has_a_file_of_its_own_that_the_glob_finds(
        self, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        folder = tmp_path_factory.mktemp("clouds")
        files = [filename for _label, filename in CLOUD_ITEMS]
        assert len(files) == len(set(files))
        for filename in files:
            (folder / filename).touch()
        (folder / "talk_by_year.png").touch()  # a chart is no cloud

        assert sorted(path.name for path in folder.glob(CLOUD_GLOB)) == sorted(files)

    def test_no_cloud_is_named_as_a_chart_is(self) -> None:
        charts = {*CHART_FILES.values(), *SPEECH_CHART_FILES.values()}

        assert not charts & {filename for _label, filename in CLOUD_ITEMS}

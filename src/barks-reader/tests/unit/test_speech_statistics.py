"""The speech charts' numbers, and the lists of charts and clouds the screen shows."""

from __future__ import annotations

from itertools import pairwise

import pytest
from barks_fantagraphics.speech_types import (
    BACKGROUND,
    DIALOGUE,
    GROUP_TYPE_OPTIONS,
    NARRATION,
    SOUND_EFFECT,
    THOUGHT,
    TITLE,
)
from barks_reader.core.speech_statistics import (
    ALL_THREE,
    CLOUD_GLOB,
    CLOUD_ITEMS,
    DONALD,
    ERAS,
    MIN_STORY_PAGES,
    NEPHEWS,
    PAGE_SPEECH_CHART_FILES,
    SCROOGE,
    SOUND_EFFECTS_KEY,
    SPEECH_CHART_FILES,
    SPEECH_ITEMS,
    THE_THREE,
    VOICES,
    Bubble,
    Era,
    NoGroupTypesError,
    bubbles_from_stored_fields,
    cloud_file,
    sound_effects,
    speech_series,
    spoken,
    spoken_words_in_all,
    story_of,
    talk_by_year,
    talkiest_stories,
    voice_name,
    words_by_speaker,
    words_per_balloon,
    words_per_page,
    year_of,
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


class TestTheSeriesAndTheirFiles:
    def test_every_speech_chart_has_a_series_and_a_file_in_menu_order(self) -> None:
        names = [series.name for series in speech_series([said(ANDES, "Donald", 1)])]

        assert names == list(SPEECH_CHART_FILES)
        assert [filename for _label, filename in SPEECH_ITEMS] == list(SPEECH_CHART_FILES.values())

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

    def test_the_series_go_through_the_sidecar_unchanged(self) -> None:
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

    def test_a_clouds_file_is_named_for_its_key(self) -> None:
        assert cloud_file("scrooge") == "cloud_scrooge.png"
        assert page_chart_file(cloud_file("1951-55")) == "cloud_1951-55-page.png"

    def test_the_menu_lists_the_voices_the_sounds_then_the_eras(self) -> None:
        labels = [label for label, _filename in CLOUD_ITEMS]

        assert labels[: len(VOICES)] == [voice.name for voice in VOICES]
        assert labels[len(VOICES)] == "Sound Effects"
        assert labels[len(VOICES) + 1 :] == [era.label for era in ERAS]
        assert CLOUD_ITEMS[len(VOICES)][1] == cloud_file(SOUND_EFFECTS_KEY)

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

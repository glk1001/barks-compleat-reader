"""The hand-picked slang: reading the list, and finding its words in a balloon."""
# cspell:ignore sufferin

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import slang_words
from slang_words import (
    EXCLAMATIONS_SECTION,
    MADE_UP_SECTION,
    SLANG_SECTION,
    SlangWordsError,
    WordList,
    read_slang_words,
)
from word_cloud_weights import MAX_CLOUD_WORDS

if TYPE_CHECKING:
    from pathlib import Path

WORDS = WordList(
    {
        "guy": ["guy", "guys"],
        "wise guy": ["wise guy"],
        "oh boy": ["oh boy"],
        "no-good": ["no-good"],
        "doggoned": ["doggoned"],
        "well, I'll be doggoned": ["i'll be doggoned"],
        "sufferin' sawfish": ["sufferin' sawfish"],
        "rats": ["rats!"],
    }
)


class TestFindIn:
    @pytest.mark.parametrize(
        ("text", "found"),
        [
            ("THAT GUY AND THOSE GUYS", ["guy", "guy"]),
            ("THAT GUY'S HAT", ["guy"]),
            ("OH, BOY! OH BOY!", ["oh boy", "oh boy"]),
            ("GUYANA IS FAR", []),
            ("A G-GUY", []),
            ("A FALL-GUY", []),
            ("SUFFERIN' SAWFISH! LOOK!", ["sufferin' sawfish"]),
            ("SUFFERIN\u2019 SAWFISH!", ["sufferin' sawfish"]),
            ("", []),
        ],
    )
    def test_a_form_is_whole_words(self, text: str, found: list[str]) -> None:
        assert WORDS.find_in(text) == found

    def test_the_longer_of_two_is_taken_alone(self) -> None:
        assert WORDS.find_in("WISE GUY, EH? WISE-GUY!") == ["wise guy", "wise guy"]
        assert WORDS.find_in("WELL, I'LL BE DOGGONED! THE DOGGONED THING!") == [
            "well, I'll be doggoned",
            "doggoned",
        ]

    def test_a_hyphen_in_a_form_is_a_hyphen(self) -> None:
        assert WORDS.find_in("YOU NO-GOOD PEST! IT'S NO GOOD!") == ["no-good"]

    @pytest.mark.parametrize("text", ["RATS!", "AW, RATS!", "MISSED! RATS! AGAIN!", "RATS, I FELL"])
    def test_a_shouted_form_is_found_by_itself(self, text: str) -> None:
        assert WORDS.find_in(text) == ["rats"]

    @pytest.mark.parametrize("text", ["THE BIN IS FULL OF RATS!", "RATS ATE THE MONEY!"])
    def test_and_not_as_a_word_of_a_sentence(self, text: str) -> None:
        assert WORDS.find_in(text) == []

    def test_a_list_of_no_shouted_form_finds_its_words(self) -> None:
        assert WordList({"swell": ["swell"]}).find_in("SWELL! RATS!") == ["swell"]

    def test_a_form_of_two_words_is_refused(self) -> None:
        with pytest.raises(SlangWordsError, match='"hot-rod" is counted as "hot rod"'):
            WordList({"hot rod": ["hot rod"], "car": ["hot-rod"]})


class TestReadSlangWords:
    @staticmethod
    def _read(tmp_path: Path, text: str) -> dict[str, dict[str, list[str]]]:
        path = tmp_path / "words.txt"
        path.write_text(text, encoding="utf-8")
        return read_slang_words(path)

    def test_a_word_is_its_own_form_unless_it_has_others(self, tmp_path: Path) -> None:
        sections = self._read(
            tmp_path,
            "# a note\n[slang]\nswell\nguy: guy, Guys\n\n[exclamations]\nrats: rats!\n"
            "[made-up words]\nflipism\n",
        )

        assert sections == {
            SLANG_SECTION: {"swell": ["swell"], "guy": ["guy", "guys"]},
            EXCLAMATIONS_SECTION: {"rats": ["rats!"]},
            MADE_UP_SECTION: {"flipism": ["flipism"]},
        }

    @pytest.mark.parametrize(
        ("text", "problem"),
        [
            ("swell\n", 'line 1: "swell" is in no section'),
            ("[slang]\nswell\nswell\n", 'line 3: "swell" is there already'),
            ("[slag]\n", "line 1: no such section"),
            ("[slang]\nswell\n", "no words in: exclamations, made-up words"),
        ],
    )
    def test_a_line_that_cannot_be_read_is_named(
        self, tmp_path: Path, text: str, problem: str
    ) -> None:
        with pytest.raises(SlangWordsError, match=problem):
            self._read(tmp_path, text)


class TestTheList:
    def test_no_form_is_counted_twice(self) -> None:
        sections = read_slang_words()
        slang, exclamations = sections[SLANG_SECTION], sections[EXCLAMATIONS_SECTION]

        assert not slang.keys() & exclamations.keys()
        assert WordList(slang | exclamations).words == slang.keys() | exclamations.keys()

    def test_the_cloud_has_room_for_every_made_up_word(self) -> None:
        # Most are in one balloon: past the limit the last by the alphabet were left out.
        made_up = read_slang_words()[MADE_UP_SECTION]

        assert len(made_up) <= MAX_CLOUD_WORDS
        assert WordList(made_up).words == made_up.keys()

    def test_every_word_is_found_in_a_balloon_of_itself(self) -> None:
        for words in read_slang_words().values():
            looked_for = WordList(words)
            for word, forms in words.items():
                for form in forms:
                    text = f"{form.removesuffix('!')}!".upper()
                    assert looked_for.find_in(text) == [word], form

    def test_it_is_beside_the_script(self) -> None:
        assert slang_words.SLANG_WORDS_FILE.is_file()

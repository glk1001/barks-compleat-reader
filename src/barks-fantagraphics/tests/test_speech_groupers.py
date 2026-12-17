# ruff: noqa: PLR2004

from __future__ import annotations

import errno
import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics import speech_groupers as speech_groupers_module
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comics_consts import PageType
from barks_fantagraphics.speech_groupers import (
    OCR_TYPE_DICT,
    PRELIM_ENGINES,
    OcrTypes,
    SpeechGroups,
    SpeechPageGroup,
    SpeechText,
    _get_speech_text_list,
    _has_speech_page_group_changed,
    _is_page_number,
    get_speech_page_group,
    join_line_breaks,
    move_group_to_panel,
)
from barks_fantagraphics.speech_markup import strip_markup
from barks_fantagraphics.speech_speakers import SpeakerCall
from spec_mocks import mock_comic_book, mock_comics_database

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_speech_text(
    group_id: str = "1",
    panel_num: int = 1,
    raw_ai_text: str = "Hello world",
    ai_text: str | None = None,
    stype: str = "balloon",
    speaker: SpeakerCall | None = None,
) -> SpeechText:
    resolved = ai_text if ai_text is not None else raw_ai_text
    return SpeechText(
        group_id=group_id,
        panel_num=panel_num,
        raw_ai_text=raw_ai_text,
        ai_text=strip_markup(resolved),
        ai_text_markup=resolved,
        type=stype,
        text_box=[(0, 0), (100, 100)],
        speaker=speaker,
    )


def _make_speech_page_group(
    speech_groups: dict[str, SpeechText] | None = None,
    speech_page_json: dict | None = None,
    json_file: Path = Path("test.json"),
) -> SpeechPageGroup:
    return SpeechPageGroup(
        fanta_vol=1,
        title=Titles.DONALD_DUCK_FINDS_PIRATE_GOLD,
        ocr_index=OcrTypes.EASYOCR,
        fanta_page="001",
        comic_page="i",
        speech_groups=speech_groups if speech_groups is not None else {},
        speech_page_json=speech_page_json if speech_page_json is not None else {"groups": {}},
        ocr_prelim_groups_json_file=json_file,
    )


def _make_json_content(groups: dict | None = None) -> dict:
    return {"groups": groups or {}}


def _make_group_entry(
    ai_text: str = "Hello",
    panel_num: int = 1,
    stype: str = "balloon",
    notes: str = "",
    text_box: list | None = None,
    speaker: str | None = None,
    cap_colour: str | None = None,
    identified_by: list[str] | None = None,
    order_in_panel: int | None = None,
) -> dict:
    entry: dict[str, Any] = {
        "ai_text": ai_text,
        "panel_num": panel_num,
        "type": stype,
        "notes": notes,
        "text_box": text_box or [[0, 0], [100, 100]],
    }
    if order_in_panel is not None:
        entry["order_in_panel"] = order_in_panel
    if speaker is not None:
        # The shape the vision pass writes, review bookkeeping included, so a
        # test can check that keys `SpeechText` does not model still round-trip.
        entry.update(
            {
                "speaker": speaker,
                "speaker_confidence": "high",
                "cap_colour": cap_colour,
                "identified_by": identified_by,
                "speaker_reviewed": True,
                "speaker_reviewed_date": "2026-09-18",
            }
        )
    return entry


# ---------------------------------------------------------------------------
# OcrTypes / OCR_TYPE_DICT
# ---------------------------------------------------------------------------


class TestOcrTypes:
    def test_str_values(self) -> None:
        assert OcrTypes.EASYOCR == "easyocr"
        assert OcrTypes.PADDLEOCR == "paddleocr"

    def test_dict_mapping(self) -> None:
        assert OCR_TYPE_DICT[0] == OcrTypes.EASYOCR
        assert OCR_TYPE_DICT[1] == OcrTypes.PADDLEOCR

    def test_prelim_pages_are_read_from_easyocr_alone(self) -> None:
        assert PRELIM_ENGINES == (OcrTypes.EASYOCR,)


# ---------------------------------------------------------------------------
# _is_page_number
# ---------------------------------------------------------------------------


class TestIsPageNumber:
    def test_page_number_panel_minus_one_with_note(self) -> None:
        group = _make_group_entry(panel_num=-1, notes="This is a page number")
        assert _is_page_number(group) is True

    def test_page_number_note_case_insensitive(self) -> None:
        group = _make_group_entry(panel_num=-1, notes="PAGE NUMBER at bottom")
        assert _is_page_number(group) is True

    def test_not_page_number_wrong_panel(self) -> None:
        group = _make_group_entry(panel_num=1, notes="page number")
        assert _is_page_number(group) is False

    def test_not_page_number_no_note(self) -> None:
        # Returns empty string (falsy) when notes is empty, not literal False
        group = _make_group_entry(panel_num=-1, notes="")
        assert _is_page_number(group) is False

    def test_not_page_number_no_notes_key(self) -> None:
        group = _make_group_entry(panel_num=-1)
        del group["notes"]
        assert _is_page_number(group) is False

    def test_not_page_number_wrong_note(self) -> None:
        group = _make_group_entry(panel_num=-1, notes="some other note")
        assert _is_page_number(group) is False


# ---------------------------------------------------------------------------
# _get_speech_text_list
# ---------------------------------------------------------------------------


class TestGetSpeechTextList:
    def test_parses_basic_group(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(_make_json_content({"1": _make_group_entry(ai_text="Hello world")}))
        )

        speech_groups, _raw_json = _get_speech_text_list(f)

        assert "1" in speech_groups
        st = speech_groups["1"]
        assert st.group_id == "1"
        assert st.raw_ai_text == "Hello world"
        assert st.ai_text == "Hello world"
        assert st.panel_num == 1

    def test_skips_page_numbers(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(
                _make_json_content(
                    {
                        "1": _make_group_entry(ai_text="Real text"),
                        "2": _make_group_entry(panel_num=-1, notes="page number here", ai_text="5"),
                    }
                )
            )
        )

        speech_groups, _ = _get_speech_text_list(f)

        assert "1" in speech_groups
        assert "2" not in speech_groups

    def test_ai_text_hyphen_newline_replaced(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(_make_json_content({"1": _make_group_entry(ai_text="hyph-\nnated")}))
        )

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups["1"].ai_text == "hyph-nated"
        assert speech_groups["1"].raw_ai_text == "hyph-\nnated"

    def test_ai_text_strips_emphasis_markup(self, tmp_path: Path) -> None:
        """The default view is plain, so a consumer that ignores emphasis is correct."""
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(_make_json_content({"1": _make_group_entry(ai_text="A [b]SUCCESS[/b]!")}))
        )

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups["1"].ai_text == "A SUCCESS!"
        assert speech_groups["1"].ai_text_markup == "A [b]SUCCESS[/b]!"
        assert speech_groups["1"].raw_ai_text == "A [b]SUCCESS[/b]!"

    def test_ai_text_unescapes_literal_brackets(self, tmp_path: Path) -> None:
        """Gemini's own bracketed annotations survive the round trip."""
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(
                _make_json_content({"1": _make_group_entry(ai_text="&bl;Chinese Characters&br;")})
            )
        )

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups["1"].ai_text == "[Chinese Characters]"

    def test_soft_hyphen_newline_removed(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(_make_json_content({"1": _make_group_entry(ai_text="soft\u00ad\nhyph")}))
        )

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups["1"].ai_text == "softhyph"

    def test_join_line_breaks_is_the_join_from_stored_applies(self) -> None:
        """A consumer joining stored text itself (the validator) gets ai_text's joins."""
        stored = "re-\nenter, under\u00ad\nstand, some\u200b\nthing and a plain\nbreak"
        joined = join_line_breaks(stored)
        assert joined == "re-enter, understand, something and a plain\nbreak"
        assert SpeechText.from_stored("1", 1, stored, "speech", []).ai_text_markup == joined

    def test_join_line_breaks_joins_across_emphasis_tags(self) -> None:
        """A tag closing at the line's end must not hide the break marker from the join."""
        stored = (
            "[b]MR. SOME\u00ad[/b]\n[b]BODY ELSE[/b], [i]VAN SNOOT\u200b[/i]\n[i]LEY[/i]"
            " and [b]RE-[/b]\n[b]ENTER[/b]"
        )
        joined = join_line_breaks(stored)
        assert joined == (
            "[b]MR. SOME[/b][b]BODY ELSE[/b], [i]VAN SNOOT[/i][i]LEY[/i] and [b]RE-[/b][b]ENTER[/b]"
        )
        speech = SpeechText.from_stored("1", 1, stored, "speech", [])
        assert speech.ai_text == "MR. SOMEBODY ELSE, VAN SNOOTLEY and RE-ENTER"
        assert speech.ai_text_markup == joined

    def test_join_line_breaks_keeps_a_tagged_line_with_no_marker(self) -> None:
        """Only a marker joins: a tagged line ending in a plain word keeps its break."""
        stored = "[b]BIG[/b]\n[b]SALE[/b] and a\u00ad[b]b[/b]\nc"
        assert join_line_breaks(stored) == stored

    def test_raises_value_error_on_missing_file(self, tmp_path: Path) -> None:
        missing = tmp_path / "no-such-file.json"
        with pytest.raises(ValueError, match="Error reading ocr_prelim_groups"):
            _get_speech_text_list(missing)

    def test_returns_raw_json(self, tmp_path: Path) -> None:
        content = _make_json_content({"1": _make_group_entry()})
        f = tmp_path / "groups.json"
        f.write_text(json.dumps(content))

        _, raw_json = _get_speech_text_list(f)

        assert raw_json == content

    def test_empty_groups(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(json.dumps(_make_json_content()))

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups == {}

    def test_speaker_call_loaded(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(
            json.dumps(
                _make_json_content(
                    {
                        "1": _make_group_entry(
                            speaker="Huey",
                            cap_colour="red",
                            identified_by=["cap-colour", "balloon-tail"],
                        )
                    }
                )
            )
        )

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups["1"].speaker == SpeakerCall(
            speaker="Huey",
            confidence="high",
            cap_colour="red",
            identified_by=("balloon-tail", "cap-colour"),
        )

    def test_group_without_speaker_has_none(self, tmp_path: Path) -> None:
        """Later volumes carry no call at all; that is ordinary, not an error."""
        f = tmp_path / "groups.json"
        f.write_text(json.dumps(_make_json_content({"1": _make_group_entry()})))

        speech_groups, _ = _get_speech_text_list(f)

        assert speech_groups["1"].speaker is None

    def test_speaker_with_null_evidence(self, tmp_path: Path) -> None:
        f = tmp_path / "groups.json"
        f.write_text(json.dumps(_make_json_content({"1": _make_group_entry(speaker="none")})))

        speech_groups, _ = _get_speech_text_list(f)

        call = speech_groups["1"].speaker
        assert call is not None
        assert call.speaker == "none"
        assert call.cap_colour is None
        assert call.identified_by == ()


class TestWithStoredText:
    def test_recomputes_views(self) -> None:
        st = _make_speech_text("1", raw_ai_text="OLD")

        edited = st.with_stored_text("[b]NEW[/b]")

        assert edited.raw_ai_text == "[b]NEW[/b]"
        assert edited.ai_text == "NEW"
        assert edited.ai_text_markup == "[b]NEW[/b]"

    def test_preserves_speaker(self) -> None:
        """An edit to the words is not a change of who said them."""
        call = SpeakerCall(speaker="Scrooge", confidence="high")
        st = _make_speech_text("1", raw_ai_text="OLD", speaker=call)

        assert st.with_stored_text("NEW").speaker == call


# ---------------------------------------------------------------------------
# SpeechPageGroup.get_panel_groups
# ---------------------------------------------------------------------------


class TestGetPanelGroups:
    def test_groups_by_panel_num(self) -> None:
        groups = {
            "1": _make_speech_text("1", panel_num=1, raw_ai_text="A"),
            "2": _make_speech_text("2", panel_num=2, raw_ai_text="B"),
            "3": _make_speech_text("3", panel_num=1, raw_ai_text="C"),
        }
        spg = _make_speech_page_group(speech_groups=groups)

        result = spg.get_panel_groups()

        assert set(result.keys()) == {1, 2}
        assert len(result[1]) == 2
        assert len(result[2]) == 1

    def test_excludes_panel_minus_one(self) -> None:
        groups = {
            "1": _make_speech_text("1", panel_num=-1, raw_ai_text="page num"),
            "2": _make_speech_text("2", panel_num=1, raw_ai_text="real"),
        }
        spg = _make_speech_page_group(speech_groups=groups)

        result = spg.get_panel_groups()

        assert -1 not in result
        assert 1 in result

    def test_empty_groups(self) -> None:
        spg = _make_speech_page_group(speech_groups={})
        assert spg.get_panel_groups() == {}

    def test_sorted_by_panel_num(self) -> None:
        groups = {
            "1": _make_speech_text("1", panel_num=3),
            "2": _make_speech_text("2", panel_num=1),
            "3": _make_speech_text("3", panel_num=2),
        }
        spg = _make_speech_page_group(speech_groups=groups)

        result = spg.get_panel_groups()

        assert list(result.keys()) == [1, 2, 3]


# ---------------------------------------------------------------------------
# move_group_to_panel
# ---------------------------------------------------------------------------


class TestMoveGroupToPanel:
    def test_the_place_it_had_in_the_old_panel_goes(self) -> None:
        group = _make_group_entry(panel_num=1, order_in_panel=2)

        move_group_to_panel(group, 3)

        assert group == _make_group_entry(panel_num=3)

    def test_a_group_put_where_it_is_keeps_its_place(self) -> None:
        group = _make_group_entry(panel_num=1, order_in_panel=2)

        move_group_to_panel(group, 1)

        assert group == _make_group_entry(panel_num=1, order_in_panel=2)


# ---------------------------------------------------------------------------
# SpeechPageGroup.renumber_groups
# ---------------------------------------------------------------------------


class TestRenumberGroups:
    def test_already_sorted_and_sequential_returns_false(self) -> None:
        json_data = _make_json_content(
            {
                "0": _make_group_entry(panel_num=1, ai_text="A"),
                "1": _make_group_entry(panel_num=2, ai_text="B"),
            }
        )
        spg = _make_speech_page_group(speech_page_json=json_data)

        assert spg.renumber_groups() is False
        assert list(json_data["groups"].keys()) == ["0", "1"]
        assert json_data["groups"]["0"]["ai_text"] == "A"

    # Each row: the groups as keyed in the JSON, and the ai_text order the renumber
    # must leave them in under keys "0", "1", ...
    @pytest.mark.parametrize(
        ("entries", "expected_texts"),
        [
            pytest.param(
                {
                    "0": _make_group_entry(panel_num=2, ai_text="B"),
                    "1": _make_group_entry(panel_num=1, ai_text="A"),
                },
                ["A", "B"],
                id="by panel",
            ),
            pytest.param(
                {
                    "0": _make_group_entry(panel_num=-1, ai_text="pg"),
                    "1": _make_group_entry(panel_num=1, ai_text="real"),
                },
                ["real", "pg"],
                id="panel -1 last",
            ),
            pytest.param(
                {
                    "0": _make_group_entry(
                        panel_num=1, ai_text="bottom", text_box=[[50, 300], [150, 400]]
                    ),
                    "1": _make_group_entry(
                        panel_num=1, ai_text="top", text_box=[[50, 0], [150, 100]]
                    ),
                },
                ["top", "bottom"],
                id="by y bucket within a panel",
            ),
            pytest.param(
                {
                    "0": _make_group_entry(
                        panel_num=1, ai_text="right", text_box=[[500, 0], [600, 50]]
                    ),
                    "1": _make_group_entry(
                        panel_num=1, ai_text="left", text_box=[[0, 0], [100, 50]]
                    ),
                },
                ["left", "right"],
                id="by x within a y bucket",
            ),
            pytest.param(
                # y values 10 and 40 both bucket to 0: the order is by x, not y.
                {
                    "0": _make_group_entry(
                        panel_num=1,
                        ai_text="right-slightly-higher",
                        text_box=[[500, 10], [600, 60]],
                    ),
                    "1": _make_group_entry(
                        panel_num=1, ai_text="left-slightly-lower", text_box=[[0, 40], [100, 90]]
                    ),
                },
                ["left-slightly-lower", "right-slightly-higher"],
                id="a small y difference is one row",
            ),
            pytest.param(
                {
                    "0": _make_group_entry(panel_num=1, ai_text="A"),
                    "5": _make_group_entry(panel_num=2, ai_text="B"),
                },
                ["A", "B"],
                id="keys made sequential",
            ),
            pytest.param(
                # A caption beside the middle of its panel, read before the balloon above it.
                {
                    "0": _make_group_entry(
                        panel_num=1, ai_text="top", text_box=[[500, 0], [600, 50]]
                    ),
                    "1": _make_group_entry(
                        panel_num=1,
                        ai_text="caption",
                        text_box=[[0, 300], [100, 400]],
                        order_in_panel=1,
                    ),
                    "2": _make_group_entry(
                        panel_num=1, ai_text="bottom", text_box=[[500, 600], [600, 650]]
                    ),
                },
                ["caption", "top", "bottom"],
                id="a given place comes before position",
            ),
            pytest.param(
                {
                    "0": _make_group_entry(panel_num=2, ai_text="B", order_in_panel=1),
                    "1": _make_group_entry(panel_num=1, ai_text="A2", order_in_panel=2),
                    "2": _make_group_entry(panel_num=1, ai_text="A1", order_in_panel=1),
                },
                ["A1", "A2", "B"],
                id="a given place is a place in its own panel",
            ),
        ],
    )
    def test_groups_are_reordered_and_rekeyed(
        self, entries: dict[str, dict], expected_texts: list[str]
    ) -> None:
        json_data = _make_json_content(entries)
        spg = _make_speech_page_group(speech_page_json=json_data)

        assert spg.renumber_groups() is True
        groups = json_data["groups"]
        assert list(groups.keys()) == [str(i) for i in range(len(expected_texts))]
        assert [group["ai_text"] for group in groups.values()] == expected_texts

    def test_empty_groups_returns_false(self) -> None:
        json_data = _make_json_content()
        spg = _make_speech_page_group(speech_page_json=json_data)

        assert spg.renumber_groups() is False
        assert json_data["groups"] == {}

    def test_given_places_already_in_order_return_false(self) -> None:
        # The order a person gave is the page's order: saving again must not undo it.
        json_data = _make_json_content(
            {
                "0": _make_group_entry(
                    ai_text="caption", text_box=[[0, 300], [100, 400]], order_in_panel=1
                ),
                "1": _make_group_entry(ai_text="top"),
            }
        )
        spg = _make_speech_page_group(speech_page_json=json_data)

        assert spg.renumber_groups() is False

    @pytest.mark.parametrize("order", [0, -1, "1", 1.5, True])
    def test_a_place_that_is_not_a_whole_number_from_1_raises(self, order: object) -> None:
        entry = _make_group_entry()
        entry["order_in_panel"] = order
        spg = _make_speech_page_group(speech_page_json=_make_json_content({"0": entry}))

        with pytest.raises(ValueError, match="order_in_panel must be a whole number from 1"):
            spg.renumber_groups()

    def test_empty_text_box_raises_value_error(self) -> None:
        no_box = _make_group_entry(panel_num=1, ai_text="no-box")
        no_box["text_box"] = []
        json_data = _make_json_content(
            {
                "0": no_box,
                "1": _make_group_entry(panel_num=2, ai_text="has-box"),
            }
        )
        spg = _make_speech_page_group(speech_page_json=json_data)

        with pytest.raises(ValueError, match="empty text_box"):
            spg.renumber_groups()

    def test_rekeys_speech_groups_on_reorder(self) -> None:
        json_data = _make_json_content(
            {
                "0": _make_group_entry(panel_num=2, ai_text="B"),
                "1": _make_group_entry(panel_num=1, ai_text="A"),
            }
        )
        speech_groups = {
            "0": _make_speech_text(group_id="0", panel_num=2, raw_ai_text="B"),
            "1": _make_speech_text(group_id="1", panel_num=1, raw_ai_text="A"),
        }
        spg = _make_speech_page_group(speech_groups=speech_groups, speech_page_json=json_data)

        assert spg.renumber_groups() is True
        assert list(spg.speech_groups.keys()) == ["0", "1"]
        assert spg.speech_groups["0"].raw_ai_text == "A"
        assert spg.speech_groups["0"].group_id == "0"
        assert spg.speech_groups["1"].raw_ai_text == "B"
        assert spg.speech_groups["1"].group_id == "1"

    def test_rekeys_speech_groups_skipping_page_number_groups(self) -> None:
        # The page-number group is in the JSON but excluded from speech_groups
        # at load; the rekey must tolerate the gap.
        json_data = _make_json_content(
            {
                "0": _make_group_entry(panel_num=-1, ai_text="7", notes="Page number"),
                "1": _make_group_entry(panel_num=1, ai_text="A"),
            }
        )
        speech_groups = {"1": _make_speech_text(group_id="1", panel_num=1, raw_ai_text="A")}
        spg = _make_speech_page_group(speech_groups=speech_groups, speech_page_json=json_data)

        assert spg.renumber_groups() is True
        # The real group sorts first, the page number (panel -1) last.
        assert json_data["groups"]["0"]["ai_text"] == "A"
        assert list(spg.speech_groups.keys()) == ["0"]
        assert spg.speech_groups["0"].raw_ai_text == "A"

    def test_save_group_after_renumber_writes_to_right_groups(self, tmp_path: Path) -> None:
        # The regression: save_group() looks the JSON up by speech_groups' keys,
        # and before the rekey a renumber left those keys pointing at whatever
        # group inherited the old id — an edit then landed in the wrong balloon.
        json_data = _make_json_content(
            {
                "0": _make_group_entry(panel_num=2, ai_text="B"),
                "1": _make_group_entry(panel_num=1, ai_text="A"),
            }
        )
        speech_groups = {
            "0": _make_speech_text(group_id="0", panel_num=2, raw_ai_text="B"),
            "1": _make_speech_text(group_id="1", panel_num=1, raw_ai_text="A"),
        }
        spg = _make_speech_page_group(speech_groups=speech_groups, speech_page_json=json_data)

        assert spg.renumber_groups() is True
        spg.speech_groups["0"] = spg.speech_groups["0"].with_stored_text("A edited")

        assert spg.save_group(to_file=tmp_path / "out.json") is True
        assert json_data["groups"]["0"]["ai_text"] == "A edited"
        assert json_data["groups"]["1"]["ai_text"] == "B"

    def test_stale_speech_groups_id_raises_value_error(self) -> None:
        # "5" forces a renumber; the orphaned "9" must fail loudly rather than
        # be silently dropped from speech_groups.
        json_data = _make_json_content({"5": _make_group_entry(panel_num=2, ai_text="B")})
        speech_groups = {"9": _make_speech_text(group_id="9", panel_num=1, raw_ai_text="orphan")}
        spg = _make_speech_page_group(speech_groups=speech_groups, speech_page_json=json_data)

        with pytest.raises(ValueError, match="not present in the page JSON"):
            spg.renumber_groups()


# ---------------------------------------------------------------------------
# _has_speech_page_group_changed
# ---------------------------------------------------------------------------


class TestRenumberPreservesSpeaker:
    def test_speaker_rides_along_with_rekeyed_groups(self) -> None:
        json_data = _make_json_content(
            {
                "0": _make_group_entry(panel_num=2, ai_text="B", speaker="Donald"),
                "1": _make_group_entry(panel_num=1, ai_text="A", speaker="Scrooge"),
            }
        )
        groups = {
            "0": _make_speech_text(
                "0", panel_num=2, raw_ai_text="B", speaker=SpeakerCall("Donald", "high")
            ),
            "1": _make_speech_text(
                "1", panel_num=1, raw_ai_text="A", speaker=SpeakerCall("Scrooge", "high")
            ),
        }
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data)

        assert spg.renumber_groups() is True

        assert spg.speech_groups["0"].speaker == SpeakerCall("Scrooge", "high")
        assert spg.speech_groups["1"].speaker == SpeakerCall("Donald", "high")
        assert json_data["groups"]["0"]["speaker"] == "Scrooge"
        assert json_data["groups"]["1"]["speaker"] == "Donald"


class TestHasSpeechPageGroupChanged:
    def test_unchanged_returns_false(self) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="Same text")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Same text")})
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data)

        assert _has_speech_page_group_changed(spg) is False

    def test_changed_returns_true(self) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="New text")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Old text")})
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data)

        assert _has_speech_page_group_changed(spg) is True

    def test_empty_groups_unchanged(self) -> None:
        spg = _make_speech_page_group(speech_groups={}, speech_page_json={"groups": {}})
        assert _has_speech_page_group_changed(spg) is False


# ---------------------------------------------------------------------------
# SpeechPageGroup.save_group
# ---------------------------------------------------------------------------


class TestSaveSpeechPageGroup:
    def test_no_changes_returns_false(self, tmp_path: Path) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="Same")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Same")})
        f = tmp_path / "out.json"
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data, json_file=f)

        result = spg.save_group(to_file=f, backup_file=None)

        assert result is False
        assert not f.exists()

    def test_with_changes_returns_true_and_writes(self, tmp_path: Path) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="New")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Old")})
        f = tmp_path / "out.json"
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data, json_file=f)

        result = spg.save_group(to_file=f, backup_file=None)

        assert result is True
        assert f.exists()
        saved = json.loads(f.read_text())
        assert saved["groups"]["1"]["ai_text"] == "New"

    def test_updates_json_dict_in_place(self, tmp_path: Path) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="Updated")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Original")})
        f = tmp_path / "out.json"
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data, json_file=f)

        spg.save_group(to_file=f, backup_file=None)

        assert json_data["groups"]["1"]["ai_text"] == "Updated"

    def test_emphasis_only_edit_is_still_saved(self, tmp_path: Path) -> None:
        """Saving must stay markup-sensitive, or an emphasis edit is silently lost."""
        groups = {"1": _make_speech_text("1", raw_ai_text="A [b]SUCCESS[/b]!")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="A SUCCESS!")})
        f = tmp_path / "out.json"
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data, json_file=f)

        assert spg.save_group(to_file=f, backup_file=None) is True
        assert json.loads(f.read_text())["groups"]["1"]["ai_text"] == "A [b]SUCCESS[/b]!"

    def test_speaker_keys_survive_a_text_save(self, tmp_path: Path) -> None:
        """Only `ai_text` is written back; every speaker key stays as loaded."""
        entry = _make_group_entry(
            ai_text="Old", speaker="Huey", cap_colour="red", identified_by=["cap-colour"]
        )
        entry["speaker_was"] = "nephews"
        json_data = _make_json_content({"1": entry})
        before = {k: v for k, v in json_data["groups"]["1"].items() if k != "ai_text"}
        groups = {"1": _make_speech_text("1", raw_ai_text="New")}
        f = tmp_path / "out.json"
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data, json_file=f)

        assert spg.save_group(to_file=f, backup_file=None) is True

        saved = json.loads(f.read_text())["groups"]["1"]
        assert saved["ai_text"] == "New"
        assert {k: v for k, v in saved.items() if k != "ai_text"} == before


class TestGroupsWithTextChanges:
    """The correction-rate metric must not count emphasis edits as text changes."""

    def test_emphasis_only_edit_is_not_a_text_change(self) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="A [b]SUCCESS[/b]!")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="A SUCCESS!")})
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data)

        assert spg.has_group_changed() is True
        assert spg.groups_with_text_changes() == []

    def test_real_text_change_is_reported(self) -> None:
        groups = {"1": _make_speech_text("1", raw_ai_text="A [b]FAILURE[/b]!")}
        json_data = _make_json_content({"1": _make_group_entry(ai_text="A SUCCESS!")})
        spg = _make_speech_page_group(speech_groups=groups, speech_page_json=json_data)

        assert spg.groups_with_text_changes() == ["1"]


# ---------------------------------------------------------------------------
# SpeechPageGroup.save_json
# ---------------------------------------------------------------------------


class TestSaveSpeechPageGroupJson:
    def test_writes_to_explicit_file(self, tmp_path: Path) -> None:
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Hello")})
        f = tmp_path / "out.json"
        spg = _make_speech_page_group(speech_page_json=json_data, json_file=f)

        spg.save_json(to_file=f, backup_file=None)

        saved = json.loads(f.read_text())
        assert saved == json_data
        assert list(tmp_path.iterdir()) == [f]  # no temporary file left beside it

    def test_a_write_that_fails_part_way_leaves_the_old_file_whole(self, tmp_path: Path) -> None:
        """json.dump writes as it goes, so a value it cannot write fails mid-file."""
        original = tmp_path / "original.json"
        original.write_text(json.dumps({"old": True}))
        json_data = _make_json_content({"1": _make_group_entry(ai_text="Hello")})
        json_data["not_json"] = object()
        spg = _make_speech_page_group(speech_page_json=json_data, json_file=original)

        with pytest.raises(TypeError):
            spg.save_json(to_file=original, backup_file=None)

        assert json.loads(original.read_text()) == {"old": True}
        assert list(tmp_path.iterdir()) == [original]

    def test_writes_to_default_file_when_none(self, tmp_path: Path) -> None:
        json_data = _make_json_content({"1": _make_group_entry()})
        f = tmp_path / "default.json"
        spg = _make_speech_page_group(speech_page_json=json_data, json_file=f)

        spg.save_json(to_file=None, backup_file=None)

        assert f.exists()
        saved = json.loads(f.read_text())
        assert saved == json_data

    def test_backup_file_gets_the_previous_content(self, tmp_path: Path) -> None:
        json_data = _make_json_content()
        original = tmp_path / "original.json"
        original.write_text(json.dumps({"old": True}))
        backup = tmp_path / "backup" / "original.json"
        spg = _make_speech_page_group(speech_page_json=json_data, json_file=original)

        spg.save_json(to_file=original, backup_file=backup)

        assert backup.exists()
        assert json.loads(backup.read_text()) == {"old": True}
        saved = json.loads(original.read_text())
        assert saved == json_data

    def test_backup_works_across_a_filesystem_boundary(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The backup dir may be on another disk, so this must not use rename().

        In practice Prelim-backups is a symlink to a second drive, and a
        rename() there raises OSError(EXDEV) on every save.
        """
        json_data = _make_json_content()
        original = tmp_path / "original.json"
        original.write_text(json.dumps({"old": True}))
        backup = tmp_path / "backup" / "original.json"
        spg = _make_speech_page_group(speech_page_json=json_data, json_file=original)

        def _refuse_cross_device(*_args: object, **_kwargs: object) -> None:
            msg = "Invalid cross-device link"
            raise OSError(errno.EXDEV, msg)

        monkeypatch.setattr(Path, "rename", _refuse_cross_device)

        spg.save_json(to_file=original, backup_file=backup)

        assert json.loads(backup.read_text()) == {"old": True}
        assert json.loads(original.read_text()) == json_data

    def test_missing_original_still_writes(self, tmp_path: Path) -> None:
        """A first save has nothing to back up and must not fail trying."""
        json_data = _make_json_content()
        original = tmp_path / "brand-new.json"
        backup = tmp_path / "backup" / "brand-new.json"
        spg = _make_speech_page_group(speech_page_json=json_data, json_file=original)

        spg.save_json(to_file=original, backup_file=backup)

        assert not backup.exists()
        assert json.loads(original.read_text()) == json_data


# ---------------------------------------------------------------------------
# get_speech_page_group
# ---------------------------------------------------------------------------


class TestGetSpeechPageGroup:
    def test_returns_correct_speech_page_group(self, tmp_path: Path) -> None:
        db = mock_comics_database()
        db.get_fantagraphics_restored_ocr_prelim_volume_dir.return_value = tmp_path

        json_content = _make_json_content({"1": _make_group_entry(ai_text="Quack!")})
        json_file = tmp_path / "001-easyocr-gemini-prelim-groups.json"
        json_file.write_text(json.dumps(json_content))

        result = get_speech_page_group(
            db,
            volume=3,
            title=Titles.DONALD_DUCK_FINDS_PIRATE_GOLD,
            ocr_index=OcrTypes.EASYOCR,
            srce_page="001",
            dest_page="1",
        )

        db.get_fantagraphics_restored_ocr_prelim_volume_dir.assert_called_once_with(3)
        assert result.fanta_vol == 3
        assert result.title == Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        assert result.ocr_index == OcrTypes.EASYOCR
        assert result.fanta_page == "001"
        assert result.comic_page == "1"
        assert "1" in result.speech_groups
        assert result.speech_groups["1"].ai_text == "Quack!"


# ---------------------------------------------------------------------------
# SpeechGroups._get_srce_page_to_dest_page_map
# ---------------------------------------------------------------------------


def _make_srce_dest_pages(
    page_stems: list[str], page_types: list[PageType] | None = None
) -> MagicMock:
    types = page_types or [PageType.BODY] * len(page_stems)
    result = MagicMock()
    result.srce_pages = [
        MagicMock(page_filename=f"/some/dir/{stem}.png", page_type=ptype)
        for stem, ptype in zip(page_stems, types, strict=True)
    ]
    result.dest_pages = [MagicMock(page_num=i) for i, _ in enumerate(page_stems)]
    return result


def _make_comic(fixes_files: dict[str, Path]) -> MagicMock:
    """Make a comic whose get_srce_original_fixes_story_file returns the given paths."""
    comic = mock_comic_book()
    comic.get_srce_original_fixes_story_file.side_effect = lambda page: fixes_files.get(
        page, Path("/no/such/fixes/file.png")
    )
    return comic


class TestGetSrcePageToDestPageMap:
    def test_symlinked_source_page_is_excluded(self, tmp_path: Path) -> None:
        """A one-pager reprinted from another volume is not this title's OCR work."""
        target = tmp_path / "other-volume-page.png"
        target.write_text("art")
        symlinked = tmp_path / "500.png"
        try:
            symlinked.symlink_to(target)
        except OSError as e:  # Windows, without Developer Mode or admin rights
            pytest.skip(f"cannot create a symlink here: {e}")
        real = tmp_path / "001.png"
        real.write_text("art")

        comic = _make_comic({"001": real, "500": symlinked})
        srce_dest = _make_srce_dest_pages(["001", "500"])

        with patch.object(
            speech_groupers_module, "get_srce_and_dest_pages_in_order", return_value=srce_dest
        ):
            result = SpeechGroups._get_srce_page_to_dest_page_map(comic)  # noqa: SLF001

        assert list(result) == ["001"]

    def test_non_restorable_page_types_are_excluded(self, tmp_path: Path) -> None:
        real = tmp_path / "001.png"
        real.write_text("art")
        comic = _make_comic({"001": real, "002": real})
        srce_dest = _make_srce_dest_pages(["001", "002"], [PageType.BODY, PageType.COVER])

        with patch.object(
            speech_groupers_module, "get_srce_and_dest_pages_in_order", return_value=srce_dest
        ):
            result = SpeechGroups._get_srce_page_to_dest_page_map(comic)  # noqa: SLF001

        assert list(result) == ["001"]

    def test_missing_fixes_file_is_kept(self) -> None:
        """A page with no fixes file at all is ordinary OCR work."""
        comic = _make_comic({})
        srce_dest = _make_srce_dest_pages(["001"])

        with patch.object(
            speech_groupers_module, "get_srce_and_dest_pages_in_order", return_value=srce_dest
        ):
            result = SpeechGroups._get_srce_page_to_dest_page_map(comic)  # noqa: SLF001

        assert list(result) == ["001"]


# ---------------------------------------------------------------------------
# SpeechGroups.get_speech_page_groups / get_missing_prelim_pages
# ---------------------------------------------------------------------------


def _make_speech_groups(
    tmp_path: Path, pages: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> SpeechGroups:
    """Make a SpeechGroups over `pages` (srce -> dest), with tmp_path as the prelim dir."""
    db = mock_comics_database()
    db.get_fanta_volume_int_for.return_value = 1
    db.get_fantagraphics_restored_ocr_prelim_volume_dir.return_value = tmp_path
    db.get_comic_book_for.return_value = mock_comic_book()

    monkeypatch.setattr(
        SpeechGroups, "_get_srce_page_to_dest_page_map", staticmethod(lambda _comic: pages)
    )
    return SpeechGroups(db)


def _write_prelim(tmp_path: Path, page: str, ocr_type: OcrTypes, text: str = "Quack!") -> Path:
    json_file = tmp_path / f"{page}-{ocr_type}-gemini-prelim-groups.json"
    json_file.write_text(json.dumps(_make_json_content({"1": _make_group_entry(ai_text=text)})))
    return json_file


class TestGetSpeechPageGroups:
    def test_loads_the_kept_engine_alone_for_each_page(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A paddleocr prelim file still on disk is not read."""
        speech_groups = _make_speech_groups(tmp_path, {"001": "1"}, monkeypatch)
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "001", ocr_type)

        result = speech_groups.get_speech_page_groups(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD)

        assert [g.ocr_index for g in result] == [OcrTypes.EASYOCR]
        assert all(g.fanta_page == "001" for g in result)

    def test_missing_file_raises_by_default(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The default must stay loud: a gap in the OCR data is a defect."""
        speech_groups = _make_speech_groups(tmp_path, {"001": "1"}, monkeypatch)

        with pytest.raises(ValueError, match="Error reading ocr_prelim_groups"):
            speech_groups.get_speech_page_groups(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD)

    def test_missing_file_skipped_when_opted_in(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups = _make_speech_groups(tmp_path, {"001": "1", "002": "2"}, monkeypatch)
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "001", ocr_type)
        _write_prelim(tmp_path, "002", OcrTypes.PADDLEOCR)

        result = speech_groups.get_speech_page_groups(
            Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, skip_missing=True
        )

        assert [(g.fanta_page, g.ocr_index) for g in result] == [("001", OcrTypes.EASYOCR)]

    def test_malformed_file_still_raises_when_opted_in(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """skip_missing tolerates an absent file, never an unreadable one."""
        speech_groups = _make_speech_groups(tmp_path, {"001": "1"}, monkeypatch)
        for ocr_type in OcrTypes:
            bad = tmp_path / f"001-{ocr_type}-gemini-prelim-groups.json"
            bad.write_text("{not json")

        with pytest.raises(ValueError, match="Error reading ocr_prelim_groups"):
            speech_groups.get_speech_page_groups(
                Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, skip_missing=True
            )


class TestGetMissingPrelimPages:
    def test_reports_only_the_absent_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups = _make_speech_groups(tmp_path, {"001": "1", "002": "2"}, monkeypatch)
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "001", ocr_type)
        _write_prelim(tmp_path, "002", OcrTypes.PADDLEOCR)

        result = speech_groups.get_missing_prelim_pages(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD)

        assert len(result) == 1
        assert result[0].fanta_page == "002"
        assert result[0].ocr_index == OcrTypes.EASYOCR
        assert result[0].json_file.name == "002-easyocr-gemini-prelim-groups.json"

    def test_a_page_with_no_paddleocr_file_is_not_missing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups = _make_speech_groups(tmp_path, {"001": "1"}, monkeypatch)
        _write_prelim(tmp_path, "001", OcrTypes.EASYOCR)

        assert speech_groups.get_missing_prelim_pages(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD) == []

    def test_empty_when_nothing_is_missing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups = _make_speech_groups(tmp_path, {"001": "1"}, monkeypatch)
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "001", ocr_type)

        assert speech_groups.get_missing_prelim_pages(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD) == []


# ---------------------------------------------------------------------------
# SpeechGroups one-pager resolution
# ---------------------------------------------------------------------------


class TestOnePagerPages:
    """A one-pager has no `.ini`, so it must resolve without a ComicBook."""

    @staticmethod
    def _locate(monkeypatch: pytest.MonkeyPatch, vol: int, page: int, issue: int | None) -> None:
        monkeypatch.setattr(
            speech_groupers_module,
            "get_one_pager_fanta_vol_and_page",
            lambda _title: (vol, page),
        )
        monkeypatch.setattr(
            speech_groupers_module, "get_one_pager_issue_page", lambda _title: issue
        )

    def test_loads_the_single_page_without_a_comic_book(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._locate(monkeypatch, 5, 123, 2)
        db = mock_comics_database()
        db.get_fantagraphics_restored_ocr_prelim_volume_dir.return_value = tmp_path
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "123", ocr_type)

        result = SpeechGroups(db).get_speech_page_groups(Titles.IF_THE_HAT_FITS)

        assert [g.ocr_index for g in result] == [OcrTypes.EASYOCR]
        assert all(g.fanta_page == "123" for g in result)
        # The issue page is what `comic_page` means everywhere else.
        assert all(g.comic_page == "002" for g in result)
        db.get_comic_book_for.assert_not_called()

    def test_its_page_is_read_from_the_volume_it_was_located_in(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Not from the volume its series is in: its files were looked for where it is."""
        self._locate(monkeypatch, 5, 123, 2)
        db = mock_comics_database()
        db.get_fanta_volume_int_for.return_value = 9
        db.get_fantagraphics_restored_ocr_prelim_volume_dir.return_value = tmp_path
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "123", ocr_type)

        speech_groups = SpeechGroups(db)
        result = speech_groups.get_speech_page_groups(Titles.IF_THE_HAT_FITS)
        missing = speech_groups.get_missing_prelim_pages(Titles.IF_THE_HAT_FITS)

        assert [g.fanta_vol for g in result] == [5]
        assert missing == []
        assert {
            call.args for call in db.get_fantagraphics_restored_ocr_prelim_volume_dir.mock_calls
        } == {(5,)}

    def test_unrecorded_issue_page_falls_back_to_the_fanta_page(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._locate(monkeypatch, 5, 26, None)

        result = SpeechGroups._one_pager_volume_and_pages(  # noqa: SLF001
            Titles.FASHION_IN_FLIGHT
        )

        assert result == (5, {"026": "026"})

    def test_returns_none_for_an_ordinary_title(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            speech_groupers_module,
            "get_one_pager_fanta_vol_and_page",
            lambda _title: (None, None),
        )

        result = SpeechGroups._one_pager_volume_and_pages(  # noqa: SLF001
            Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        )

        assert result is None


# ---------------------------------------------------------------------------
# SpeechGroups.get_titles_with_speech
# ---------------------------------------------------------------------------

_STORY_VOLUMES = {Titles.LOST_IN_THE_ANDES: 7, Titles.VOLCANO_VALLEY: 5}
# Where each one-pager is: (volume, page), or (None, None) for one not located.
_ONE_PAGER_PAGES: dict[Titles, tuple[int | None, int | None]] = {
    Titles.IF_THE_HAT_FITS: (5, 123),
    Titles.NEST_EGG_COLLECTOR: (28, 112),
    Titles.FASHION_IN_FLIGHT: (5, 26),
    Titles.LAUNDRY_FOR_LESS: (None, None),
}


class TestGetTitlesWithSpeech:
    """The stories, and the one-pagers whose page no story has."""

    @staticmethod
    def _speech_groups(
        monkeypatch: pytest.MonkeyPatch, story_pages: dict[Titles, list[str]]
    ) -> tuple[SpeechGroups, MagicMock]:
        """Make a SpeechGroups over `story_pages`, each story's srce pages in its volume."""
        db = mock_comics_database()
        db.get_configured_titles_in_fantagraphics_volumes.side_effect = (
            lambda volumes, exclude_non_comics: [  # noqa: ARG005
                (ENUM_TO_STR_TITLE[t], MagicMock(comic_book_info=MagicMock(title=t)))
                for t in story_pages
                if _STORY_VOLUMES[t] in volumes
            ]
        )
        db.get_fanta_volume_int_for.side_effect = _STORY_VOLUMES.__getitem__
        db.get_comic_book_for.side_effect = lambda title: title

        monkeypatch.setattr(speech_groupers_module, "ONE_PAGERS", list(_ONE_PAGER_PAGES))
        monkeypatch.setattr(
            speech_groupers_module,
            "get_one_pager_fanta_vol_and_page",
            lambda title: _ONE_PAGER_PAGES.get(title, (None, None)),  # a story is at neither
        )
        monkeypatch.setattr(speech_groupers_module, "get_one_pager_issue_page", lambda _title: None)
        monkeypatch.setattr(
            SpeechGroups,
            "_get_srce_page_to_dest_page_map",
            staticmethod(lambda story: dict.fromkeys(story_pages[story], "1")),
        )
        return SpeechGroups(db), db

    def test_a_one_pager_no_story_has_as_a_page_is_a_title_of_its_own(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups, _ = self._speech_groups(monkeypatch, {Titles.VOLCANO_VALLEY: ["101"]})

        result = speech_groups.get_titles_with_speech([5])

        assert result == [
            ("Fashion in Flight", Titles.FASHION_IN_FLIGHT),
            ("If the Hat Fits", Titles.IF_THE_HAT_FITS),
            ("Volcano Valley", Titles.VOLCANO_VALLEY),
        ]

    def test_a_one_pager_a_story_has_as_a_page_is_read_with_the_story(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups, _ = self._speech_groups(monkeypatch, {Titles.VOLCANO_VALLEY: ["101", "123"]})

        result = speech_groups.get_titles_with_speech([5])

        assert result == [
            ("Fashion in Flight", Titles.FASHION_IN_FLIGHT),
            ("Volcano Valley", Titles.VOLCANO_VALLEY),
        ]

    def test_the_same_page_number_in_another_volume_is_another_page(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Vol. 7's page 112 is not Vol. 28's, where the one-pager is."""
        speech_groups, _ = self._speech_groups(monkeypatch, {Titles.LOST_IN_THE_ANDES: ["112"]})

        result = speech_groups.get_titles_with_speech([7, 28])

        assert result == [
            ("Lost in the Andes!", Titles.LOST_IN_THE_ANDES),
            ("Nest Egg Collector", Titles.NEST_EGG_COLLECTOR),
        ]

    def test_a_one_pager_of_a_volume_not_asked_for_is_left_out(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        speech_groups, db = self._speech_groups(monkeypatch, {Titles.LOST_IN_THE_ANDES: ["041"]})

        result = speech_groups.get_titles_with_speech([7])

        assert result == [("Lost in the Andes!", Titles.LOST_IN_THE_ANDES)]
        db.get_configured_titles_in_fantagraphics_volumes.assert_called_once_with(
            [7], exclude_non_comics=True
        )

    def test_a_story_of_a_volume_with_no_one_pager_is_not_opened(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Its page map could take no one-pager away, and reading it costs a comic book."""
        speech_groups, db = self._speech_groups(
            monkeypatch, {Titles.LOST_IN_THE_ANDES: ["041"], Titles.VOLCANO_VALLEY: ["123"]}
        )

        speech_groups.get_titles_with_speech([5, 7])

        db.get_comic_book_for.assert_called_once_with(Titles.VOLCANO_VALLEY)

    def test_a_story_opened_for_its_page_map_is_not_opened_again_for_its_bubbles(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """An index build asks for both, and a comic book is costly to open."""
        speech_groups, db = self._speech_groups(monkeypatch, {Titles.VOLCANO_VALLEY: ["101"]})
        db.get_fantagraphics_restored_ocr_prelim_volume_dir.return_value = tmp_path
        for ocr_type in OcrTypes:
            _write_prelim(tmp_path, "101", ocr_type)

        speech_groups.get_titles_with_speech([5])
        pages = speech_groups.get_speech_page_groups(Titles.VOLCANO_VALLEY)
        speech_groups.get_missing_prelim_pages(Titles.VOLCANO_VALLEY)

        assert [(page.fanta_vol, page.fanta_page) for page in pages] == [(5, "101")]
        db.get_comic_book_for.assert_called_once_with(Titles.VOLCANO_VALLEY)

    def test_another_speech_groups_works_the_page_map_out_again(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What one kept is its own: a later one sees the pages as they are then."""
        first, db = self._speech_groups(monkeypatch, {Titles.VOLCANO_VALLEY: ["101"]})
        first.get_titles_with_speech([5])

        SpeechGroups(db).get_titles_with_speech([5])

        assert db.get_comic_book_for.call_count == 2


class TestOnePagersAndTheRealPageMap:
    """Which one-pagers a story carries is the page map's rule, so it is run here."""

    @staticmethod
    def _titles_with_speech(
        monkeypatch: pytest.MonkeyPatch, fixes_files: dict[str, Path], page_types: list[PageType]
    ) -> list[tuple[str, Titles]]:
        """List Vol. 5's titles, its one story having pages 101 and 123 as given."""
        db = mock_comics_database()
        db.get_configured_titles_in_fantagraphics_volumes.return_value = [
            ("Volcano Valley", MagicMock(comic_book_info=MagicMock(title=Titles.VOLCANO_VALLEY)))
        ]
        db.get_fanta_volume_int_for.return_value = 5
        db.get_comic_book_for.return_value = _make_comic(fixes_files)

        monkeypatch.setattr(speech_groupers_module, "ONE_PAGERS", [Titles.IF_THE_HAT_FITS])
        monkeypatch.setattr(
            speech_groupers_module, "get_one_pager_fanta_vol_and_page", lambda _title: (5, 123)
        )
        monkeypatch.setattr(speech_groupers_module, "get_one_pager_issue_page", lambda _title: 2)
        srce_dest = _make_srce_dest_pages(["101", "123"], page_types)
        with patch.object(
            speech_groupers_module, "get_srce_and_dest_pages_in_order", return_value=srce_dest
        ):
            return SpeechGroups(db).get_titles_with_speech([5])

    def test_a_page_the_story_has_only_as_a_link_is_the_one_pagers_own(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The story's page map skips a linked page, so no story reads its bubbles."""
        target = tmp_path / "other-volume-page.png"
        target.write_text("art")
        linked = tmp_path / "123.png"
        try:
            linked.symlink_to(target)
        except OSError as e:  # Windows, without Developer Mode or admin rights
            pytest.skip(f"cannot create a symlink here: {e}")

        result = self._titles_with_speech(
            monkeypatch, {"123": linked}, [PageType.BODY, PageType.BODY]
        )

        assert result == [
            ("If the Hat Fits", Titles.IF_THE_HAT_FITS),
            ("Volcano Valley", Titles.VOLCANO_VALLEY),
        ]

    def test_a_page_the_story_has_as_a_file_of_its_own_is_read_with_the_story(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real = tmp_path / "123.png"
        real.write_text("art")

        result = self._titles_with_speech(
            monkeypatch, {"123": real}, [PageType.BODY, PageType.BODY]
        )

        assert result == [("Volcano Valley", Titles.VOLCANO_VALLEY)]

    def test_a_page_the_story_has_as_a_cover_is_the_one_pagers_own(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A page of a type that is never read for speech is in no story's page map."""
        real = tmp_path / "123.png"
        real.write_text("art")

        result = self._titles_with_speech(
            monkeypatch, {"123": real}, [PageType.BODY, PageType.COVER]
        )

        assert result == [
            ("If the Hat Fits", Titles.IF_THE_HAT_FITS),
            ("Volcano Valley", Titles.VOLCANO_VALLEY),
        ]

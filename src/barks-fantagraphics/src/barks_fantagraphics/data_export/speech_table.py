"""The table of speech: every balloon, caption, sign and sound effect, and who says it."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, Any, Final

from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.ocr_file_paths import get_ocr_prelim_groups_json_filename
from barks_fantagraphics.speech_groupers import OcrTypes, SpeechText, _group_sort_key
from barks_fantagraphics.speech_speakers import SpeakerCall, speaker_call_from_group

from .errors import ExportError
from .page_files import iter_page_files, read_json
from .page_tables import IMAGE, VOLUME
from .panel_tables import PANEL, PANEL_REFERENCE
from .schema import Column, Release, Rights, Row, SqlType, Table
from .text_tables import BARKS_WORDS, SPEAKER_ABOUT, WAITS_FOR_ADVICE, get_speaker
from .values import get_html_from_kivy_markup

if TYPE_CHECKING:
    from pathlib import Path

_NO_CALL: Final = SpeakerCall("unknown")


def _get_group_row(
    page: tuple[int, str], balloon_number: int, group_id: str, group: dict[str, Any]
) -> Row:
    volume, image = page
    speech = SpeechText.from_stored(
        group_id=group_id,
        panel_num=group["panel_num"],
        stored_text=group["ai_text"],
        type_=group["type"],
        text_box=group["text_box"],
    )
    call = speaker_call_from_group(group) or _NO_CALL
    return {
        "volume": volume,
        "image": image,
        "panel": speech.panel_num,
        "balloon_number": balloon_number,
        "type": speech.type.replace("_", " "),
        "speaker": get_speaker(call.speaker),
        "confidence": call.confidence,
        "identified_by": ", ".join(call.identified_by) or None,
        "speaker_reviewed": int(bool(group.get("speaker_reviewed"))),
        "type_reviewed": int(bool(group.get("type_reviewed"))),
        "text": speech.ai_text,
        "marked_text": get_html_from_kivy_markup(speech.ai_text_markup),
        "group_id": group_id,
    }


def _get_page_rows(volume: int, image: str, file: Path) -> list[Row]:
    groups = read_json(file)["groups"]
    rows: list[Row] = []
    counts: defaultdict[int, int] = defaultdict(int)
    for group_id, group in sorted(groups.items(), key=lambda item: _group_sort_key(item[1])):
        panel = group["panel_num"]
        if panel < 1:
            msg = f'Group {group_id} is in no panel in "{file}".'
            raise ExportError(msg)
        counts[panel] += 1
        rows.append(_get_group_row((volume, image), counts[panel], group_id, group))
    return rows


def _get_speech_rows() -> list[Row]:
    files = iter_page_files(
        "speech",
        ComicsDatabase(for_building_comics=False).get_fantagraphics_restored_ocr_prelim_volume_dir,
        get_ocr_prelim_groups_json_filename("", OcrTypes.EASYOCR),
    )
    return [row for volume, image, file in files for row in _get_page_rows(volume, image, file)]


_TEXT_RIGHTS: Final = Rights(
    source="Fantagraphics-restored-ocr/Prelim: read by program from the art, then corrected",
    credit="Carl Barks",
    rights=BARKS_WORDS,
    release=Release.PRIVATE,
    why=WAITS_FOR_ADVICE,
)

SPEECH: Final = Table(
    name="speech",
    about="A piece of lettering in a panel: a balloon, a caption, a sign, a sound effect, a title",
    columns=(
        VOLUME,
        IMAGE,
        PANEL,
        Column("balloon_number", "Its place in the panel as read, from 1", SqlType.INTEGER),
        Column("type", "dialogue, thought, narration, sound effect, background or title"),
        Column("speaker", SPEAKER_ABOUT, is_optional=True),
        Column("confidence", "How sure the speaker is: high, medium or low", is_optional=True),
        Column(
            "identified_by",
            "What told us the speaker: balloon-tail, cap-colour...",
            is_optional=True,
        ),
        Column("speaker_reviewed", "1 if a person has passed the speaker", SqlType.INTEGER),
        Column("type_reviewed", "1 if a person has passed the type", SqlType.INTEGER),
        Column(
            "text",
            "The words, line by line as lettered, with a word split over two lines made whole",
            rights=_TEXT_RIGHTS,
        ),
        Column("marked_text", "The same with <b> and <i>", rights=_TEXT_RIGHTS),
        Column(
            "group_id",
            "Its name in our own files today; it can change, so do not keep it",
            rights=Rights(
                source="Fantagraphics-restored-ocr/Prelim",
                credit="",
                rights="Our own work",
                release=Release.PRIVATE,
                why="Of use only with those files, which are private",
            ),
        ),
    ),
    key=("volume", "image", "panel", "balloon_number"),
    rights=Rights(
        source="Fantagraphics-restored-ocr/Prelim: read by a model from the art, then reviewed",
        credit="",
        rights="Our own work",
        release=Release.PUBLIC,
    ),
    get_rows=_get_speech_rows,
    references=(PANEL_REFERENCE,),
)

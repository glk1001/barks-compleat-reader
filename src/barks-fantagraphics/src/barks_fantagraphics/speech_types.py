"""What kind of lettering an OCR speech group is: the ``type`` vocabulary.

Every prelim OCR group carries a ``type``, and the search index stores it beside the
group's speaker. This is the reader-side definition of its values, kept to the names
and order of ``barks_ocr.utils.vision_schema.GROUP_TYPE_OPTIONS`` for the reason
``speech_speakers`` gives for the speaker roster: ``barks_ocr`` depends on this
package and never the reverse, so a vocabulary both read has to live on this side.

A type and a speaker are two questions. A sound effect is a noise no voice makes,
but about a fifth of them still name the character who makes the noise; a sign in
the scene (``background``) and a story's logo (``title``) are said by nobody.
"""

from __future__ import annotations

from typing import Final

BACKGROUND: Final = "background"  # lettering in the scene: signs, labels, newspapers
DIALOGUE: Final = "dialogue"  # somebody's voice, balloon or not
NARRATION: Final = "narration"  # a caption box
SOUND_EFFECT: Final = "sound_effect"  # a noise no character's voice makes
THOUGHT: Final = "thought"  # a thought balloon
TITLE: Final = "title"  # the story logo and byline

GROUP_TYPE_OPTIONS: Final[tuple[str, ...]] = (
    BACKGROUND,
    DIALOGUE,
    NARRATION,
    SOUND_EFFECT,
    THOUGHT,
    TITLE,
)
GROUP_TYPES: Final[frozenset[str]] = frozenset(GROUP_TYPE_OPTIONS)

# The types that are somebody's words: what a count of who says what is made from.
# A sound effect, a sign and a logo are lettering, and nobody's words.
SPOKEN_TYPES: Final[frozenset[str]] = frozenset({DIALOGUE, NARRATION, THOUGHT})

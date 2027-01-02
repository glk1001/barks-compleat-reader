"""Tree nodes and stories the GUI tests boot onto, in the app's own terms.

A node is leaf-to-root, as ``AAA_Settings.last_selected_node`` stores it; titles
go in by enum name. A cue map is keyed by DISPLAY title, which is what
``barks-reader.json`` keys on. To find a new chain, navigate there by hand once
and read back what the app saved in a test's scratch ``barks-reader.json``.
"""

from __future__ import annotations

import re

Cue = dict[str, int | str] | None
# Any chronological year-range node, as the tree names them.
YEAR_RANGE_NODE = re.compile(r"19\d\d-19\d\d")

# --- group nodes ---------------------------------------------------------------
THE_STORIES = ["The Stories", "root"]
# Booted onto, it lies open on the Atlas, Dollars and Cents, Characters, Sound Effects,
# Signs and Headlines, Splashes, Silhouettes, and Irregular Panels rows.
EXPLORATIONS = ["Explorations", "The Stories", "root"]
SERIES = ["Series", "The Stories", "root"]
CHRONO_RANGE = ["1947-1950", "Chronological", "The Stories", "root"]
# Booted onto, Themes heads the tree's view. Its 17 rows fit a tall window (1360 px on
# greg-dell, 2026-10-17), so the tree can end on screen below them.
THEMES = ["Themes", "Categories", "The Stories", "root"]
# Booted onto, Places heads the tree's view, its 68 rows running past the bottom at any
# window height the app picks.
PLACES = ["Places", "Categories", "The Stories", "root"]
# Its letter groups' rows are made as each is opened, and not at startup.
ONE_OFF_CHARACTERS = [
    "One-off Characters",
    "Characters",
    "Categories",
    "The Stories",
    "root",
]
SPEECH_INDEX = ["Speech Bubble Index", "Indexes", "root"]
MAIN_INDEX = ["Main Index", "Indexes", "root"]
NAMES_INDEX = ["Names", "Speech Bubble Index", "Indexes", "root"]
LOCATIONS_INDEX = ["Locations", "Speech Bubble Index", "Indexes", "root"]
STATISTICS = ["Statistics", "Appendix", "root"]
READING = ["Reading", "root"]
HISTORY = ["History", "Reading", "root"]
ALL_SEARCH = ["All", "Search", "root"]
TITLE_SEARCH = ["Titles", "Search", "root"]
TAG_SEARCH = ["Tags", "Search", "root"]
WORD_SEARCH = ["Words", "Search", "root"]
INTRODUCTION = ["Introduction", "root"]
ONE_PAGERS = ["One Pagers", "Series", "The Stories", "root"]
APPENDIX = ["Appendix", "root"]
# Full-screen leaves (documents, By the Numbers, the atlas, the Ledger, the walls, the
# wiki) are not boot nodes: a restore opens them straight away, so a test selects them from
# their parent.
INTRO_DOCUMENT = "The Compleat Barks Disney Reader"
HOW_TO_DOCUMENT = "How to Use the Barks Reader"
WHY_UNCENSORED_DOCUMENT = "Why Uncensored?"
CENSORSHIP_DOCUMENT = "Censorship Fixes and Other Changes"
BY_THE_NUMBERS = "By the Numbers"
# Under Explorations, first.
ATLAS = "Atlas"
# Under Explorations, after the Atlas.
LEDGER = "Dollars and Cents"
# Under Explorations, after Dollars and Cents.
QUOTES = "Quotable Barks"
# Under Explorations, after Quotable Barks; there only when Reader Files holds the wall.
CHARACTERS = "Characters"
# Under Explorations, after Characters, on the same terms.
SOUND_EFFECTS = "Sound Effects"
# Under Explorations, after Sound Effects, on the same terms.
SIGNS = "Signs and Headlines"
# Under Explorations, after Signs and Headlines, on the same terms.
SPLASHES = "Splashes"
# Under Explorations, after Splashes, on the same terms.
SILHOUETTES = "Silhouettes"
# Under Explorations, after Silhouettes, on the same terms.
IRREGULAR_PANELS = "Irregular Panels"
# Under Introduction, before By the Numbers; there only when Reader Files holds chapters.
ILLUSTRATED_HISTORY = "A Short Illustrated History"
WIKI_NODE = "Carl Barks Wiki"
INDEXES = ["Indexes", "root"]
# An article under Introduction. Not a boot node: restoring a saved article node
# opens its reader straight away, so a test reaches it from INTRODUCTION instead.
FANTA_INTRO_ARTICLE = "Don Ault: Fantagraphics Introduction"

# --- stories -------------------------------------------------------------------
# A plain story with a wiki page and no overrides: the seventh title in the
# 1947-1950 chronological range, which is where the browse beat lands.
GHOST_OF_THE_GROTTO = ["GHOST_OF_THE_GROTTO_THE", *CHRONO_RANGE]
GHOST_OF_THE_GROTTO_TITLE = "The Ghost of the Grotto"

# Reached through the series tree; has an overrides row ("deah"/"theah").
LOST_IN_THE_ANDES = ["LOST_IN_THE_ANDES", "Donald Duck Adventures", *SERIES]
LOST_IN_THE_ANDES_TITLE = "Lost in the Andes!"
# A body-page cue for it, so the title view shows a ticked goto-page row and the
# reader opens there. page_index is what the reader logs as "Showed page N".
LOST_IN_THE_ANDES_PAGE = 34
LOST_IN_THE_ANDES_CUE: Cue = {
    "page_index": LOST_IN_THE_ANDES_PAGE,
    "display_page_num": "29",
    "page_type": "BODY",
    "last_body_page": "32",
}

# The same story under a tag that marks three runs of its pages: 19-24, 26-29 and 31.
LOST_IN_THE_ANDES_UNDER_AWFULTONIANS = [
    "LOST_IN_THE_ANDES",
    "Awfultonians",
    "cultural groups",
    "Themes",
    "Categories",
    "The Stories",
    "root",
]
# A story under its one-off character, the first of the first letter group.
GOOD_DEEDS_UNDER_ALVIS_LESSLY = ["GOOD_DEEDS_THE", "Alvis Lessly", "A", *ONE_OFF_CHARACTERS]
# And under a splash tag, which groups its titles by year: its splash is page 17.
LOST_IN_THE_ANDES_UNDER_SPLASH = [
    "LOST_IN_THE_ANDES",
    "1947-1952",
    "full splashes",
    "splash pages",
    "Themes",
    "Categories",
    "The Stories",
    "root",
]
LOST_IN_THE_ANDES_SPLASH_PAGE = "17"

# Under Gyro Gearloose, a tag with no pages of its own: its part "Gyro not in GG" tags
# this story's page 4, which the whole offers too (barks_tags.BARKS_TAG_PARTS).
GLADSTONES_STORY_UNDER_GYRO = [
    "GLADSTONES_TERRIBLE_SECRET",
    "Gyro Gearloose",
    "Primary Characters",
    "Characters",
    "Categories",
    "The Stories",
    "root",
]
GLADSTONES_STORY_TITLE = "Gladstone's Terrible Secret"
GLADSTONES_STORY_GYRO_PAGE = "4"

# A censored-but-fixed story with an overrides row (the GLK alternate ending).
THE_FIREBUG = [
    "FIREBUG_THE",
    "censored but fixed stories",
    "Themes",
    "Categories",
    "The Stories",
    "root",
]
THE_FIREBUG_TITLE = "The Firebug"

# Pin every story above to "no cue": opens at the front page, no goto-page row.
NO_CUES: dict[str, Cue] = {
    GHOST_OF_THE_GROTTO_TITLE: None,
    LOST_IN_THE_ANDES_TITLE: None,
    THE_FIREBUG_TITLE: None,
    GLADSTONES_STORY_TITLE: None,
}

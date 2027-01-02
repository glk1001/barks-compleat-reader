from __future__ import annotations

from barks_fantagraphics.barks_titles import Titles

RAW_ACTION_BAR_SIZE_Y = 45

# Shared action-bar look, used by the kv bars (ui/action_bar.kv) and passed to
# the okf viewer's TopBarSpec (core/wiki_integration.py) so all four bars match.
ACTION_BAR_BG_COLOR = (0.12, 0.12, 0.12, 1)  # standard ActionBar background color
ACTION_BAR_SEPARATOR_COLOR = (0.3, 0.3, 0.3, 1)
RAW_ACTION_BAR_ICON_WIDTH = 70  # dp, the icon-container width
# Width of the separator fencing the Quit button off from the working buttons:
# the 1dp line sits centered, leaving ~8dp of dead space on each side.
RAW_QUIT_FENCE_WIDTH = 17  # dp

APP_TITLE = "The Compleat Barks Disney Reader"
FANTAGRAPHICS_BARKS_LIBRARY = "Fantagraphics Complete Carl Barks Disney Library"

LONG_PATH_SETTING = "longpath"
OPTIONS_SETTING = "options"
NUMERIC_SETTING = "numeric"
ALT_ESCAPE_KEY_SETTING = "altescapekey"
NO_OVERRIDES_SUFFIX = "-no-overrides"
COMIC_BEGIN_PAGE = "0"
FIRST_BODY_PAGE = "1"
CLOSE_TO_ZERO = 0.001

# fmt: off
INTRO_NODE_TEXT = "Introduction"
INTRO_COMPLEAT_BARKS_READER_TEXT = "The Compleat Barks Disney Reader"
# The How To: its node under Introduction and the title in its reader's bar (the dots
# menu opens the same document).
INTRO_HOW_TO_TEXT = "How to Use the Barks Reader"
INTRO_DON_AULT_FANTA_INTRO_TEXT = "Don Ault: Fantagraphics Introduction"
INTRO_ILLUSTRATED_HISTORY_TEXT = "A Short Illustrated History"
INTRO_BY_THE_NUMBERS_TEXT = "By the Numbers"
THE_STORIES_NODE_TEXT = "The Stories"
CHRONOLOGICAL_NODE_TEXT = "Chronological"
SERIES_NODE_TEXT = "Series"
CATEGORIES_NODE_TEXT = "Categories"
# The Stories' row over the screens that look across every story at one thing: the
# atlas, the Ledger, the quotes, the characters, the sound effects, the signs, the
# splash pages, the silhouettes, and the irregular panels.
EXPLORATIONS_NODE_TEXT = "Explorations"
# The atlas: its node under Explorations and the title in its screen's bar.
ATLAS_NODE_TEXT = "Atlas"
# The Ledger, by the name readers see: its node under Explorations and the title in its
# screen's bar. Not "The Ledger", which could be taken for what Barks was paid.
LEDGER_NODE_TEXT = "Dollars and Cents"
# The best lines of the stories: its node under Explorations and the title in its screen's bar.
QUOTES_NODE_TEXT = "Quotable Barks"
# The wall of sound effects: its node under Explorations and the title in its screen's bar.
SOUND_EFFECTS_NODE_TEXT = "Sound Effects"
# The wall of characters, alike.
CHARACTERS_NODE_TEXT = "Characters"
# The wall of signs and headlines, alike.
SIGNS_NODE_TEXT = "Signs and Headlines"
# The wall of splash pages, alike.
SPLASHES_NODE_TEXT = "Splashes"
# The wall of silhouettes, alike.
SILHOUETTES_NODE_TEXT = "Silhouettes"
# The wall of irregular panels, alike.
IRREGULAR_PANELS_NODE_TEXT = "Irregular Panels"
SEARCH_NODE_TEXT = "Search"
ALL_SEARCH_NODE_TEXT = "All"
TITLE_SEARCH_NODE_TEXT = "Titles"
TAG_SEARCH_NODE_TEXT = "Tags"
WORD_SEARCH_NODE_TEXT = "Words"
READING_NODE_TEXT = "Reading"
HISTORY_NODE_TEXT = "History"
CONTINUE_READING_NODE_TEXT = "Continue reading"
# The row under 'Continue reading' when no story's latest read stopped inside it.
NOTHING_TO_CONTINUE_TEXT = "No story is waiting part-way through."
CHOOSE_FOR_ME_NODE_TEXT = "Choose for me"
SURPRISE_ME_NODE_TEXT = "Surprise me"
# '<Month> in Barks' is named for the month: `this_month.get_month_node_text`.
# The tick row that heads 'Choose for me': ticked, every node under it picks only
# from the stories not yet started.
ONLY_NOT_YET_READ_NODE_TEXT = "Only stories not yet read"
# The row under a 'Choose for me' node, the tick on, when every story it picks from
# has been finished or is part-read.
NOTHING_UNREAD_TEXT = "Every story here has been read."
FROM_THE_1940S_NODE_TEXT = "From the 1940s"
FROM_THE_1950S_NODE_TEXT = "From the 1950s"
FROM_THE_1960S_NODE_TEXT = "From the 1960s"
FROM_FAVOURITES_NODE_TEXT = "From favourites"
WITH_SCROOGE_NODE_TEXT = "With Scrooge"
WITH_GLADSTONE_NODE_TEXT = "With Gladstone"
WITH_GYRO_NODE_TEXT = "With Gyro"
WITH_DAISY_NODE_TEXT = "With Daisy"
WITH_BEAGLE_BOYS_NODE_TEXT = "With the Beagle Boys"
WITH_GRANDMA_DUCK_NODE_TEXT = "With Grandma Duck"
PLAYLISTS_NODE_TEXT = "Playlists"  # the cbarks.dk idea
APPENDIX_NODE_TEXT = "Appendix"
APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_TEXT = "Rich Tommaso: On Coloring Barks"
APPENDIX_DON_AULT_LIFE_AMONG_DUCKS_TEXT = "Don Ault: Life Among the Ducks"
APPENDIX_MAGGIE_THOMPSON_COMICS_READERS_FIND_COMIC_BOOK_GOLD_TEXT = "Maggie Thompson: Comics Readers Find..."  # noqa: E501
APPENDIX_GEORGE_LUCAS_AN_APPRECIATION_TEXT = "George Lucas: An Appreciation"
APPENDIX_WHY_UNCENSORED_NODE_TEXT = "Why Uncensored?"
APPENDIX_CENSORSHIP_FIXES_NODE_TEXT = "Censorship Fixes and Other Changes"
# The articles by title, named as their tree nodes are, for a bar over an open one (the
# comic reader's): an article is a non-Barks title, which the reader otherwise names
# by its issue, "Extras (Non-Barks) #1".
ARTICLE_TITLE_TEXTS: dict[Titles, str] = {
    Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION: INTRO_DON_AULT_FANTA_INTRO_TEXT,
    Titles.RICH_TOMMASO___ON_COLORING_BARKS: APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_TEXT,
    Titles.DON_AULT___LIFE_AMONG_THE_DUCKS: APPENDIX_DON_AULT_LIFE_AMONG_DUCKS_TEXT,
    Titles.MAGGIE_THOMPSON___COMICS_READERS_FIND_COMIC_BOOK_GOLD: (
        APPENDIX_MAGGIE_THOMPSON_COMICS_READERS_FIND_COMIC_BOOK_GOLD_TEXT
    ),
    Titles.GEORGE_LUCAS___AN_APPRECIATION: APPENDIX_GEORGE_LUCAS_AN_APPRECIATION_TEXT,
}
APPENDIX_STATISTICS_NODE_TEXT = "Statistics"
INDEX_NODE_TEXT = "Indexes"
INDEX_MAIN_TEXT = "Main Index"
INDEX_SPEECH_TEXT = "Speech Bubble Index"
INDEX_SPEECH_WORDS_TEXT = "Words"
INDEX_NAMES_TEXT = "Names"
INDEX_LOCATIONS_TEXT = "Locations"
INDEX_WIKI_TEXT = "Carl Barks Wiki"
# fmt: on

CHRONO_YEAR_RANGES = [
    (1942, 1946),
    (1947, 1950),
    (1951, 1954),
    (1955, 1957),
    (1958, 1961),
    (1962, 1971),
]
CS_YEAR_RANGES = [
    (1942, 1946),
    (1947, 1950),
    (1951, 1954),
    (1955, 1957),
    (1958, 1961),
    (1962, 1966),
]
US_YEAR_RANGES = [
    (1951, 1954),
    (1955, 1957),
    (1958, 1961),
    (1962, 1966),
]
# Year buckets for the One Pagers and Covers series nodes, chosen so each group
# holds ~40-50 titles. Undated covers (submitted_year == -1) fold into the final
# COVER bucket (see FilteredTitleLists.get_title_lists).
ONE_PAGER_YEAR_RANGES = [
    (1946, 1952),
    (1953, 1956),
    (1957, 1962),
]
COVER_YEAR_RANGES = [
    (1948, 1952),
    (1953, 1955),
    (1956, 1959),
    (1960, 1965),
]
# Decade buckets for the 'Choose for me' random-title nodes. The last bucket
# absorbs the few 1970-71 submissions (mirroring CHRONO_YEAR_RANGES' final bucket).
RANDOM_TITLE_YEAR_RANGES = [
    (1942, 1949),
    (1950, 1959),
    (1960, 1971),
]

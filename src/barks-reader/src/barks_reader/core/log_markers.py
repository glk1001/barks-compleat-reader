"""The log lines that mark the app's user-visible transitions, written in one place.

The app's log is the oracle the GUI path tests wait on (``scripts/gui_driver.py``,
``src/barks-reader/tests/gui/``): a test presses a key and blocks until the line
that transition logs appears. That makes each line's text part of a screen's
contract, and this module is the one place the text is written. The app logs a
marker through ``.format`` (or as-is for the ones with no slots); a test waits on
it through `pattern`, which turns the same template into a regex. Renaming a line
therefore changes both sides or neither, and a marker unit test (``loguru_sink``)
proves the call site still fires it.

Templates use named ``str.format`` fields. A field's value goes into the app's
line verbatim, so a template must not itself contain braces other than its fields.
Stdlib only: this is ``core``, imported by the UI and by tests that must not pull
in Kivy.
"""

from __future__ import annotations

import re
from typing import Final

# ------------------------------------------------------------ the app itself --
# The first line of every run. The GUI suite's live-profile guard looks for it in
# the live profile's log, to say when the reader was run by hand during a session.
APP_STARTING: Final = "*** Starting barks reader ***"

# ---------------------------------------------------------------- the tree --
NEW_SELECTED_NODE: Final = 'New selected node: "{name}". Previous node: "{previous}".'
NODE_EXPANDED: Final = "Node expanded: '{name}'."
NODE_OPENED_ON_CHILD: Final = "Node '{name}' opened on its child '{child}'."
SAVED_NODE_ANCESTOR_SELECTED: Final = "Saved node gone: selected its ancestor '{name}'."
NODE_COLLAPSED: Final = "Node collapsed: '{name}'."
COLLAPSE_OVERLAY_SHOWN: Final = "Collapse overlay shown for '{name}'."
COLLAPSE_OVERLAY_HIDDEN: Final = "Collapse overlay hidden."
# The tree scrolling, after a node expands, so its children show below its row.
TREE_CHILDREN_REVEALED: Final = "Tree scrolled to show the children of '{name}'."
NODE_COLLAPSED_NO_STATE_CHANGE: Final = "Node collapsed but not allowing state change: '{name}'."
GOING_BACK_TO_NODE: Final = 'Going back to previous node "{name}".'
# Go Back with nowhere left to go: the tree is collapsed.
GOING_BACK_TO_NOWHERE: Final = "Going back with nothing to go back to: collapsing the tree."
# After each selection: whether it was a step or a jump, and how far back Go Back can go.
BACK_HISTORY_DEPTH: Final = "Back history after a {kind}: {depth} to go back to."
# A place gone back to whose row is no longer in the tree (a playlist deleted, say).
BACK_NODE_GONE: Final = 'Going back: "{name}" is gone from the tree.'
BACK_NODE_ANCESTOR: Final = 'Going back: "{name}" is gone, so to its ancestor "{ancestor}".'
REPOPULATED_NODE: Final = "Repopulated '{name}' with {count} children."
# The tick row that heads 'Choose for me', pressed: whether its nodes now pick only
# from the stories not yet started.
CHOOSE_ONLY_UNREAD_SET: Final = "Choose for me: only stories not yet read = {value}."
# A lazy node's children made, once for each node (each expansion for a random-title node).
POPULATED_NODE: Final = "Populated '{name}' with {count} children."
# The read marks those children were made with, logged after the line above.
POPULATED_READ_MARKS: Final = (
    "Read marks under '{name}': {finished} finished, {part_read} part-read, {unread} unread."
)
ARTICLE_NODE_PRESSED: Final = "Article node pressed: Reading '{name}'."
UPDATING_BACKGROUND_VIEW_STATE: Final = "Updating background view state to {state}."
# A view's top and bottom (fun) images, each logged when one is picked for it.
TOP_VIEW_IMAGE_PICKED: Final = (
    "Top view image: State: {state}, Image: '{image}', FitMode: '{fit_mode}',"
    " Color: {color}, Opacity: {opacity}."
)
FUN_VIEW_IMAGE_PICKED: Final = (
    "Bottom view fun image: State: {state}, Image: '{image}', FitMode: '{fit_mode}',"
    " Color: {color}, Opacity: {opacity}."
)
# A collapse, or Go Back, renders the node's view but keeps the images on show.
NODE_IMAGES_KEPT: Final = "Keeping the top and fun images for node: '{name}'."

# ------------------------------------------------------------------ keys --
# Every key press the window receives, before any handler can consume it. The
# GUI harness counts these against the keys its probe injected: a key from
# elsewhere (the host keyboard, while a visible test window has focus) then
# shows up in the failure report as what it is.
KEY_PRESSED: Final = "Key pressed: {key} ({name})."

# ------------------------------------------------------------------ taps --
# The answer to a GUI test's tap-targets request (``barks_reader.core.tap_targets``):
# the window's size in pixels and every tappable widget it shows, as JSON.
TAP_TARGETS: Final = "Tap targets #{request}: {width}x{height} {targets}"

# ---------------------------------------------------------------- memory --
# The answer to a GUI test's memory census request (``barks_reader.core.memory_census``):
# what is alive after a full garbage collection, and the resident size then.
MEMORY_CENSUS: Final = (
    "Memory census #{request}: widgets={widgets} textures={textures} objects={objects}"
    " rss={rss_mib}MiB, took {took_ms}ms."
)
# The answer to a GUI test's frame request (``barks_reader.ui.frame_capture``): what the
# window draws, drawn again off screen and saved as a PNG beside the request file.
FRAME_CAPTURED: Final = 'Frame #{request} captured: {width}x{height} to "{path}".'
# The popup gallery (``barks_reader.ui.popup_gallery``): a popup opened on a request
# from ``scripts/popup_gallery.py`` (``{request}`` is empty in live mode), a request
# naming no popup, and the live gallery starting.
POPUP_GALLERY_SHOWN: Final = 'Popup gallery #{request}: "{name}" shown.'
POPUP_GALLERY_UNKNOWN: Final = 'Popup gallery #{request}: no popup "{name}".'
POPUP_GALLERY_LIVE: Final = "Popup gallery: live, {count} popups (Page Up / Page Down)."
# A press on a margin that turns a page (the comic reader) or an image (the fun view).
LEFT_MARGIN_PRESSED: Final = "Left margin pressed: x_rel,y_rel = {x},{y}."
RIGHT_MARGIN_PRESSED: Final = "Right margin pressed: x_rel,y_rel = {x},{y}."
# The search box's choice of keyboard with the virtual keyboard setting on: a
# press that follows a hardware touch is a tap and may show the virtual one.
TEXT_INPUT_TOUCHED: Final = "Text input tapped by touch: {widget}."
TEXT_INPUT_CLICKED: Final = "Text input clicked by mouse: {widget}, using the system keyboard."

# --------------------------------------------- the main screen and its bar --
GO_BACK_SELECTED: Final = "'Go back' menu item selected."
SEARCH_SELECTED: Final = "'Search' menu item selected."
# The bar's Search is on the spread only: True when the layout puts it on the bar.
SEARCH_BUTTON_ON_BAR: Final = "Bar Search button on the bar: {shown}."
MENU_ENTERED: Final = "Entered menu mode."
MENU_EXITED: Final = "Exited menu mode."
NAV_FOCUS_PREFIX: Final = "Nav focus on"
NAV_FOCUS: Final = f"{NAV_FOCUS_PREFIX} {{widget}}."
DROPDOWN_DISMISSED: Final = "Dropdown dismissed."
# The dots menu opened by mouse, the next key takes the keys onto it.
MENU_DOTS_ADOPTED: Final = "Keys taken onto the open menu."
# A bottom screen's list opened by mouse (the word statistics, the speakers), the
# next key takes the keys onto it.
OPEN_LIST_ADOPTED: Final = "Keys taken onto the open list."
# A dropdown asked for while its button is off screen (mid-fade): nothing opens.
DROPDOWN_NOT_SHOWN: Final = "Dropdown not opened: {widget} is not on screen."
ENTERED_BOTTOM_FOCUS: Final = "Entered bottom focus region."
ENTERED_BOTTOM_FOCUS_FOR_SEARCH: Final = "Entered bottom focus region at search screen's request."
ENTERED_BOTTOM_FOCUS_AT_PORTAL: Final = "Entered bottom focus region at the title portal."
EXITED_BOTTOM_FOCUS: Final = "Exited bottom focus region."
ENTERED_TOP_GOTO_ARROW: Final = "Entered top-view goto arrow focus."
TOP_GOTO_ARROW_INACTIVE: Final = "Top-view goto arrow inactive: Up stays on the first node."
GOTO_TITLE: Final = 'Goto title: "{name}", "{filename}".'
# A collection (All One-Pagers, All Covers) has no row: the goto lands on its series.
GOTO_COLLECTION_SERIES: Final = 'Goto title: "{name}" is a collection: going to "{series}".'
GOTO_TAG: Final = 'Goto the stories of tag "{tag}".'
QUIT_ASKING: Final = "Quit requested: asking for confirmation."
QUIT_NO_CONFIRMATION: Final = "Quit requested: no confirmation needed."
CLOSING_APP: Final = "Closing app..."
# An interrupt signal, from Ctrl-C in a terminal or from the standalone build's launcher
# when it is itself told to stop: the app closes as a confirmed quit does.
INTERRUPT_CLOSING: Final = "Interrupt signal: closing the app."
DISPLAY_SETTINGS: Final = "Display settings object."
SETTINGS_CLOSED: Final = "Settings closed."
CONFIG_CHANGE: Final = "Config change: section = '{section}', key = '{key}', value = '{value}'."
# A folder setting's picker (Enter on its row opens it; a remote can only Escape it,
# or tap its box and press Enter to take the path shown).
# A GUI test's request (a memory census, a frame of the window) the app could not answer.
REQUEST_FAILED: Final = '{what}: request "{request}" failed.'
FOLDER_CHOOSER_OPENED: Final = 'Folder chooser opened for "{title}".'
FOLDER_CHOOSER_SELECTED: Final = 'Folder chooser: selected "{path}".'
FOLDER_CHOOSER_CLOSED: Final = "Folder chooser closed."
FOLDER_CHOOSER_AT: Final = 'Folder chooser: at "{path}".'  # Up/Down moved the highlight
FOLDER_CHOOSER_IN: Final = 'Folder chooser: in "{path}".'  # Right/Left opened a folder
# Right/Left on a folder the reader may not list: the chooser stays where it was.
# The chooser built with its line on how the keys reach another drive: only where
# there is more than one (Windows).
FOLDER_CHOOSER_NEXT_DRIVE_HINT: Final = "Folder chooser: says how to reach the next drive."
FOLDER_CHOOSER_NOT_LISTED: Final = 'Folder chooser: cannot list "{path}".'
# An options setting's value picked from its list (written straight to the ini, so
# no CONFIG_CHANGE line follows).
SETTING_OPTION_SET: Final = 'Setting "{key}" set to "{value}".'
SETTING_OPTIONS_OPENED: Final = 'Setting options opened for "{key}" (current "{value}").'
# A number setting's entry box (its value, once taken, logs the CONFIG_CHANGE line).
SETTING_NUMBER_OPENED: Final = 'Setting number entry opened for "{key}" (current "{value}").'
SETTING_NUMBER_REFUSED: Final = 'Setting "{key}" left as it was: "{text}" is not a number.'
# A changed setting its check refused: the ini and the panel go back to the value it had.
SETTING_REFUSED: Final = 'Setting "{key}" refused "{value}": put back to "{kept}".'
SETTING_NOT_VALID_AT_BOOT: Final = 'Setting "{key}" is not valid: "{value}".'
# The alternate-Escape setting's capture popup: the next key pressed (real Escape cancels).
ALT_ESCAPE_CAPTURE_OPENED: Final = "Alternate Escape capture opened (current {name})."
ALT_ESCAPE_CAPTURED: Final = "Alternate Escape captured: {name} ({keycode})."
ALT_ESCAPE_CAPTURE_CANCELLED: Final = "Alternate Escape capture cancelled."
ALT_ESCAPE_CLEARED: Final = "Alternate Escape cleared."
ABOUT_BOX_OPENED: Final = "About box opened."
ABOUT_BOX_DISMISSED: Final = "About box dismissed."
# The machine's properties (core/system_info.py): a line a row at boot, then their count;
# and the dots menu's popup of them.
SYSTEM_INFO_ROW: Final = "System info: {row}"
SYSTEM_INFO_LOGGED: Final = "System info logged: {count} properties."
SYSTEM_INFO_BOX_OPENED: Final = "System Info box opened."
SYSTEM_INFO_BOX_DISMISSED: Final = "System Info box dismissed."
# The installed data pack (core/data_pack.py), logged at boot with the app's version.
DATA_PACK_INSTALLED: Final = "Installed data: {version}."
# The look for newer packs beside the executable: at boot, and from the dots menu.
DATA_PACK_CHECK: Final = 'Data pack check: {status} (looked in "{dir}").'
DATA_PACK_UPDATE_OFFERED: Final = "Data pack update offered: {version}."
# The user accepted: the installer is spawned and the reader closes for it.
DATA_PACK_INSTALLER_STARTED: Final = (
    "Data pack installer started for {version}; closing the reader."
)
# Any popup shown through show_standalone_popup: the About box, the error popups,
# and the first-run installer's (which has no main reader, so these are its only
# lines - the build smoke test waits on them). Closed is logged when the popup
# has left the window, however it was closed.
STANDALONE_POPUP_OPENED: Final = 'Standalone popup opened: "{title}".'
STANDALONE_POPUP_CLOSED: Final = 'Standalone popup closed: "{title}".'
WIKI_PAGE_BUTTON_PRESSED: Final = "Wiki page button pressed."
ENTERED_FULLSCREEN: Final = "Entered fullscreen mode on {screen}."
ENTERED_WINDOWED: Final = "Entered windowed mode on {screen}."
# A window-mode switch starting; ENTERED_FULLSCREEN or ENTERED_WINDOWED ends it. The
# macOS GUI probe holds input between the two and a moment after: a key or click sent
# while the window moved to or from its fullscreen Space was lost there.
ENTERING_FULLSCREEN: Final = "{screen}: Entering fullscreen mode."
EXITING_FULLSCREEN: Final = "{screen}: Exiting fullscreen mode."
# Every window resize event the app receives: the GUI harness compares the last
# one a test leaves against the first, since a shrink after a reader close or a
# fullscreen round trip is a defect whatever the test asserted.
WINDOW_RESIZED: Final = "Main window resize event: width, height = {width},{height}."
# A resize that left the window out of its layout's shape (one from outside the app), put right
# once the resizing has stopped: the size the event gave, and the size the window is set.
WINDOW_ASPECT_CORRECTED: Final = (
    "Aspect-ratio correction: resize event {width},{height}"
    " -> Window.size = ({to_width}, {to_height})."
)
MAIN_WINDOW_SHOWN: Final = "Main window shown."  # the first moment a key can reach it
# A label holding its text to the lines that fit (the title panel's notes), once its
# layout has come to rest, and when that leaves some of the text out.
TEXT_LAID_OUT: Final = "Text laid out: {lines} lines, {shown} shown."
TEXT_CUT_SHORT: Final = 'Text cut short: {lines} lines, {shown} shown: "{snippet}".'
# The window's minimum size, set for the monitor it is on (core.window_minimum).
WINDOW_MINIMUM_SET: Final = "Window minimum size: {width}x{height}, on a {screen} screen."
# The main screen's layout, single page or two-page spread, each time the rule is
# decided (core.main_layout): at boot, on a monitor change, on a rotation, and on a
# change of the setting. The GUI tests wait on it to know which layout they are on.
MAIN_LAYOUT_MODE: Final = "Main screen layout: {mode} ({reason}, on a {screen} screen)."
# The main screen's layout box each time its size changes, and the window mode it changed
# in. A GUI test holds the last one to the window's size after a change of layout.
MAIN_LAYOUT_SIZE: Final = (
    "Main layout size changed: size = {width}x{height}, fullscreen = '{mode}'."
)
# The main screen's size is fixed while it is fullscreen. A fullscreen that another screen
# drove (a comic opened fullscreen over it) once left it fixed when that screen went back
# to a window, so a later change of layout resized the window and not the screen in it.
# The main screen now lets its size follow the window again, and says so.
MAIN_SIZE_HINTS_RESTORED: Final = (
    "MainScreen: its size, fixed at {width}x{height} by a fullscreen another screen left,"
    " follows the window again."
)
# A screen smaller than the reader is laid out for: warned once per screen size.
SCREEN_TOO_SMALL_WARNED: Final = (
    "Screen {screen} is smaller than the reader is laid out for: warned."
)
SCREEN_TOO_SMALL_ALREADY_WARNED: Final = (
    "Screen {screen} is smaller than the reader is laid out for: warned before."
)
# The main window's size and position once a change has settled: at boot and on
# every entry into fullscreen or windowed mode, on either screen. Any run's log
# then shows a window that shrank or moved, on any platform - not only a run
# under the GUI harness.
WINDOW_GEOMETRY: Final = "Main window geometry ({reason}): {width}x{height}+{left}+{top}."
# Where the comic reader drew its page image, once fitted, in window pixels from the
# bottom left, each time that changes. A stray layout (a spread half off the screen
# after fullscreen switches, which no other line showed) is then in the log, and the
# GUI harness holds every settled one centred in its window (assert_page_centred).
PAGE_PLACED: Final = "Page placed: {width}x{height}+{x}+{y} in a {win_width}x{win_height} window."
# The page the comic reader shows next: its index, its type and the image drawn for it.
# A blank page (the reader's own empty page for a volume's title or blank page, or a
# prebuilt comic's blank page) is one plain colour, as a render that failed is: the GUI
# harness reads this to tell the two apart in a final frame (reader_shows_a_blank_page).
PAGE_IMAGE_SHOWN: Final = "Displaying image {index} ({page_type}): {image}."
# Straight after it when two pages are up side by side, and only then: which two. A read
# closed there saves one of them (ComicLayout.resolve_last_read), and the GUI harness holds
# the saved page to this.
PAGE_PAIR_SHOWN: Final = "Displaying images {left} and {right} side by side."
# The image named for a volume's title page and blank pages: the reader's empty page.
EMPTY_PAGE_IMAGE: Final = "__empty_page__"
# The reader's size as its closing animation starts, which draws the screen as it
# stands then: closed from a window, the reader goes full screen first, and a reader
# not yet laid out for it fell out with its page at the old size, at the left edge.
READER_CLOSING: Final = (
    "Comic reader closing at {width}x{height} in a {win_width}x{win_height} window."
)

# ---------------------------------------------------------------- popups --
CONFIRM_POPUP_OPENED: Final = 'Confirm popup opened: "{title}".'
CONFIRM_POPUP_CONFIRMED: Final = 'Confirm popup "{title}": confirmed.'
CONFIRM_POPUP_CANCELLED: Final = 'Confirm popup "{title}": cancelled.'
CONFIRM_POPUP_CLOSED: Final = 'Confirm popup "{title}": closed.'
# A message popup (the error popups): one or two buttons, keyboard-operable like
# the confirm popup, with its own lines so a test tells the two kinds apart.
MESSAGE_POPUP_OPENED: Final = 'Message popup opened: "{title}".'
MESSAGE_POPUP_OK: Final = 'Message popup "{title}": {button} pressed.'
MESSAGE_POPUP_CANCELLED: Final = 'Message popup "{title}": cancelled.'
MESSAGE_POPUP_CLOSED: Final = 'Message popup "{title}": closed.'

# -------------------------------------------------------- screen switches --
SCREEN_ENTERED: Final = "Screen '{name}' entered."
SCREEN_LEFT: Final = "Screen '{name}' left."
MAIN_SCREEN_ACTIVE: Final = "Main screen is active (from {origin})."
FROM_COMIC_READER: Final = "comic reader"
FROM_DOCUMENT_READER: Final = "document reader"
FROM_BY_THE_NUMBERS: Final = "By the Numbers"
FROM_WIKI_READER: Final = "wiki reader"
FROM_ATLAS: Final = "atlas"
FROM_LEDGER: Final = "ledger"
FROM_QUOTES: Final = "Quotable Barks"
FROM_SOUND_EFFECTS: Final = "sound effects"
FROM_CHARACTERS: Final = "characters"
FROM_SIGNS: Final = "signs and headlines"
FROM_SPLASHES: Final = "splash pages"
FROM_SILHOUETTES: Final = "silhouettes"
FROM_IRREGULAR_PANELS: Final = "irregular panels"
SWITCHING_TO_DOCUMENT_READER: Final = 'Switching to document reader for "{title}"...'
DOCUMENT_READER_ACTIVE: Final = 'Document reader screen is active: "{title}".'
SWITCHING_TO_BY_THE_NUMBERS: Final = "Switching to the By the Numbers page..."
BY_THE_NUMBERS_ACTIVE: Final = "By the Numbers screen is active."
WIKI_READER_ACTIVE: Final = "Wiki reader screen is active."
SWITCHING_TO_ATLAS: Final = "Switching to the atlas..."
ATLAS_ACTIVE: Final = "Atlas screen is active."
SWITCHING_TO_LEDGER: Final = "Switching to the ledger..."
LEDGER_ACTIVE: Final = "Ledger screen is active."
SWITCHING_TO_QUOTES: Final = "Switching to Quotable Barks..."
QUOTES_ACTIVE: Final = "Quotable Barks screen is active."
SWITCHING_TO_SOUND_EFFECTS: Final = "Switching to the sound effects..."
SOUND_EFFECTS_ACTIVE: Final = "Sound effects screen is active."
SWITCHING_TO_CHARACTERS: Final = "Switching to the characters..."
SWITCHING_TO_SIGNS: Final = "Switching to the signs and headlines..."
SWITCHING_TO_SPLASHES: Final = "Switching to the splash pages..."
SWITCHING_TO_SILHOUETTES: Final = "Switching to the silhouettes..."
SWITCHING_TO_IRREGULAR_PANELS: Final = "Switching to the irregular panels..."
CHARACTERS_ACTIVE: Final = "Characters screen is active."
SIGNS_ACTIVE: Final = "Signs and headlines screen is active."
SPLASHES_ACTIVE: Final = "Splash pages screen is active."
SILHOUETTES_ACTIVE: Final = "Silhouettes screen is active."
IRREGULAR_PANELS_ACTIVE: Final = "Irregular panels screen is active."

# --------------------------------------------------- the document reader --
DOCUMENT_OPENED: Final = 'Document reader opened "{title}" with {pages} pages.'
DOCUMENT_PAGE: Final = 'Document page {page}/{pages}: "{filename}".'
# On the two-page spread, the page shown beside DOCUMENT_PAGE's (the unit's first page).
DOCUMENT_RIGHT_PAGE: Final = 'Document right page {page}/{pages}: "{filename}".'
# A document opened to show one page at a time on the two-page spread as well (the How To).
DOCUMENT_ONE_PAGE_AT_A_TIME: Final = 'Document "{title}" shows one page at a time.'
DOCUMENT_CLOSING: Final = "Document reader closing."
DOCUMENT_LINKS_UNREADABLE: Final = 'Document story links "{path}" unreadable: {error}.'
DOCUMENT_LINK_SKIPPED: Final = 'Document story links "{path}": skipped {entry}.'
DOCUMENT_GOTO_STORY: Final = 'Document goto story: "{name}", page {page}.'
DOCUMENT_NOT_OPENED: Final = 'Document "{title}" not opened: no pages in "{path}".'
# A page turn past a chapter's end, or back from its start, opened the chapter beside it.
DOCUMENT_CHAPTER_TURNED: Final = 'Document reader turned to chapter "{title}" with {pages} pages.'
DOCUMENT_CHAPTER_NODE_SELECTED: Final = 'Tree follows the document reader to chapter "{name}".'
DOCUMENT_CHAPTER_NODE_MISSING: Final = 'No tree node for the chapter in "{path}": tree left alone.'
DOCUMENT_CHAPTER_NO_PAGES: Final = 'Document chapter "{path}" has no pages: left out.'
DOCUMENT_CHAPTER_UNTITLED: Final = (
    'Document chapter info "{path}" unreadable ({error}): titled by its folder.'
)
DOCUMENT_FOLDER_UNREADABLE: Final = 'Document folder "{path}" cannot be listed ({error}): left out.'
CORPUS_STATS_OPENED: Final = "CorpusStats: opened."
# The 'You have read' row's count, logged at each open that shows the row.
CORPUS_STATS_STORIES_READ: Final = "CorpusStats: showing {read} stories read."
CORPUS_STATS_CLOSING: Final = "CorpusStats: closing."

# -------------------------------------------------------------- the atlas --
ATLAS_NODE_PRESSED: Final = "Atlas node pressed."
ATLAS_OPENED: Final = "Atlas: opened."
ATLAS_CLOSING: Final = "Atlas: closing."
# A map drawn: at the open, at each step to another map, and after a resize. `labels` is
# how many of its pins have their name on the map; a dot is a place too small to name.
# `all_read` and `part_read` are how many of its pins and dots are drawn so: the rest
# are unread.
ATLAS_MAP_SHOWN: Final = (
    'Atlas: showing "{name}" at {width}x{height}: {pins} pins, {labels} with their label, '
    "{dots} dots, {all_read} all read, {part_read} part read, drawn in {elapsed}."
)
# The focus on a region's name or on a pin, and so the place listed under the map:
# `kind` is "region" or "pin", `counts` what is listed ("14 stories", "33 places, 54
# stories"). A story's row logs its own focus, as every ring does (`NAV_FOCUS`).
ATLAS_FOCUS_ON: Final = 'Atlas: the focus is on the {kind} "{name}" ({counts}).'
# The read marks on the rows of the pin that has the focus, logged with its focus line.
ATLAS_STORY_MARKS: Final = (
    'Atlas: the stories of "{name}" are marked {finished} finished, {part_read} part read, '
    "{unread} unread."
)
ATLAS_REGION_ENTERED: Final = 'Atlas: entered the region "{name}".'
ATLAS_REGION_LEFT: Final = 'Atlas: left the region "{name}" for the world.'
ATLAS_STORIES_ENTERED: Final = 'Atlas: into the stories of "{name}".'
ATLAS_STORIES_LEFT: Final = 'Atlas: out of the stories of "{name}".'
# The wallpaper behind the place that has the focus: picked when the focus comes to
# the place, and up once its picture is loaded. `image` is the picture's file name and
# `title` the enum name of the story it is from.
ATLAS_WALLPAPER_PICKED: Final = 'Atlas: the wallpaper behind "{name}" is "{image}" from "{title}".'
ATLAS_WALLPAPER_UP: Final = (
    'Atlas: the wallpaper behind "{name}" is up: "{image}", loaded in {elapsed}.'
)
# On one page the map has a wallpaper of its own, another picture of the same place's.
# On the two-page spread the place's is behind both pages, and neither line is logged.
ATLAS_MAP_WALLPAPER_PICKED: Final = (
    'Atlas: the wallpaper behind the map, at "{name}", is "{image}" from "{title}".'
)
ATLAS_MAP_WALLPAPER_UP: Final = (
    'Atlas: the wallpaper behind the map, at "{name}", is up: "{image}", loaded in {elapsed}.'
)
# A story chosen: the atlas closes and the main screen selects it. `title` is the
# title's enum name, as the tree's selection line gives it.
ATLAS_STORY_OPENING: Final = 'Atlas: opening "{title}" from "{place}".'
# The atlas opened where it was left for a story: `name` is the map, `place` what has
# the focus on it.
ATLAS_RESUMED: Final = 'Atlas: back on "{name}" at "{place}".'

# ------------------------------------------------------------- the ledger --
LEDGER_NODE_PRESSED: Final = "Ledger node pressed."

# ---------------------------------------------------------- Quotable Barks --
QUOTES_NODE_PRESSED: Final = "Quotable Barks node pressed."

# ------------------------------------------------------------ a quote book --
# Those of every quote book. `book` is `QuoteBook.log_name`: "Ledger" or
# "Quotable Barks".
QUOTE_BOOK_OPENED: Final = "{book}: opened."
QUOTE_BOOK_CLOSING: Final = "{book}: closing."
# A chapter shown: at the open, and at each step to another chapter. `elapsed` is what its
# rows took to make, next to nothing for one already shown since the open. The ring on a
# chapter or a row logs itself, as every ring does (`NAV_FOCUS`).
QUOTE_BOOK_CHAPTER_SHOWN: Final = '{book}: showing "{name}", {rows} rows, made in {elapsed}.'
QUOTE_BOOK_ROWS_ENTERED: Final = '{book}: into the rows of "{name}".'
QUOTE_BOOK_ROWS_LEFT: Final = '{book}: out of the rows of "{name}".'
# A row chosen: the book closes and the main screen selects its story. `title` is the
# title's enum name, `page` is empty for a one-pager.
QUOTE_BOOK_STORY_OPENING: Final = '{book}: opening "{title}" at page "{page}" from "{name}".'
# The book opened where it was left for a story: `row` is the row's place, from 1.
QUOTE_BOOK_RESUMED: Final = '{book}: back on row {row} of "{name}".'
# On the two-page spread, the picture behind both pages: `name` is the chapter's, or the
# story's when the keys are on a row. Up once it is loaded.
QUOTE_BOOK_WALLPAPER_PICKED: Final = (
    '{book}: the wallpaper for "{name}" is "{image}" from "{title}".'
)
QUOTE_BOOK_WALLPAPER_UP: Final = (
    '{book}: the wallpaper for "{name}" is up: "{image}", loaded in {elapsed}.'
)

# ------------------------------------------ the walls of pictures --------------
SOUND_EFFECTS_NODE_PRESSED: Final = "Sound effects node pressed."
CHARACTERS_NODE_PRESSED: Final = "Characters node pressed."
SIGNS_NODE_PRESSED: Final = "Signs and headlines node pressed."
SPLASHES_NODE_PRESSED: Final = "Splash pages node pressed."
SILHOUETTES_NODE_PRESSED: Final = "Silhouettes node pressed."
IRREGULAR_PANELS_NODE_PRESSED: Final = "Irregular panels node pressed."

# ------------------------------------------------------- a wall of pictures --
# Those of every wall. `wall` is `Wall.log_name`: "Sound effects".
WALL_OPENED: Final = "{wall}: opened."
WALL_CLOSING: Final = "{wall}: closing."
# The reader changed the order the tiles are in, by the bar's button; the wall is laid again.
WALL_ORDER_CHANGED: Final = '{wall}: the tiles are in the order "{order}".'
# The neighbors of a wall's panels shown or hidden, by the bar's button: nothing is laid again.
WALL_NEIGHBORS_CHANGED: Final = "{wall}: the neighbors are {state}."
NEIGHBORS_SHOWN: Final = "shown"
NEIGHBORS_HIDDEN: Final = "hidden"
# The wall laid out, and every tile in view with its picture: once at each open or change of
# order, `elapsed` from it. The tile in focus logs itself, as every ring does (`NAV_FOCUS`).
WALL_UP: Final = (
    "{wall}: the wall is up: {tiles} tiles in {rows} rows, {width} pixels wide, "
    "the pictures in view loaded in {elapsed}."
)
# The panel of the tile the focus rested on, and its words.
# `source` is "the whole panel", or "its tile" where the reader has not got the page.
WALL_PANEL_UP: Final = (
    '{wall}: the panel of "{name}" is up: {source}, {width} x {height} pixels, loaded in {elapsed}.'
)
# The picture behind them, from the panel's story. Up once it is loaded.
WALL_WALLPAPER_PICKED: Final = '{wall}: the wallpaper for "{name}" is "{image}" from "{title}".'
WALL_WALLPAPER_UP: Final = (
    '{wall}: the wallpaper for "{name}" is up: "{image}", loaded in {elapsed}.'
)
# The wall's file could not be read: the page says so, with no wall.
NO_WALL: Final = "{wall}: no wall: {reason}"
# A tile chosen: the wall closes and the main screen selects its story. `title` is the
# title's enum name, `page` is empty for a one-pager.
WALL_STORY_OPENING: Final = '{wall}: opening "{title}" at page "{page}" from "{name}".'
# The button that opens the comic at a tile's page pressed: the wall closes, and the comic's
# close comes back to it.
WALL_PAGE_READING: Final = '{wall}: reading "{title}" at page "{page}" from "{name}".'
# The button for a tile's stories pressed: the wall closes, and the tree goes to their list.
WALL_STORIES_OPENING: Final = '{wall}: opening the list of stories of "{name}".'
# The wall opened where it was left for a story, or for a list of them.
WALL_RESUMED: Final = '{wall}: back on "{name}".'

# ---------------------------------------------------------- the title view --
TITLE_VIEW_ENTERED_NAV: Final = "BottomTitleViewScreen: entered nav focus."
TITLE_VIEW_ENTERED_AT_PORTAL: Final = "BottomTitleViewScreen: entered nav focus at portal."
TITLE_VIEW_EXITED_NAV: Final = "BottomTitleViewScreen: exited nav focus."
TITLE_FADE_STARTED: Final = "Title view fade started: {duration}s."
TITLE_FADE_FINISHED: Final = "Title view fade finished."
TITLE_PANEL_PEEK_TOGGLED: Final = "Title view panel toggled by the eye: shown = {shown}."
USE_OVERRIDES_CHANGED: Final = "Use overrides checkbox changed: use_overrides = {value}."
GOTO_PAGE_CHECKBOX_TOGGLED: Final = "Goto page checkbox toggled: active = {value}."
# The title view offers its "Goto page n" box: a last-read page, or a tag's page. The row
# reads as the label shows it: "Goto pages 19-24 (1 of 3):" for a run of pages.
GOTO_PAGE_OFFERED: Final = 'Goto page "{page}" offered: active = {active}; the row reads "{text}".'
GOTO_PAGE_STEPPED: Final = (
    'Goto page stepped to "{page}" ({index} of {count}); the row reads "{text}".'
)

# -------------------------------------------------------- the comic sources --
# Which source the pages come from, logged once at boot (use_prebuilt_comics).
USING_PREBUILT_ARCHIVES: Final = "Using prebuilt archives. No extra data to initialize."
USING_VOLUME_ARCHIVES: Final = "Using Fantagraphics volume archives. Now loading volume info..."
VOLUMES_LOADED: Final = "Finished loading all volumes in {elapsed}."

# ------------------------------------------------------- timed startup work --
# Each carries an {elapsed} the app formats itself ("2.4s" or "12ms"); the GUI
# suite holds them to a budget at every teardown (barks_gui.timings).
TREE_NODES_LOADED: Final = "Finished loading all nodes in {elapsed}."
POST_TREE_SETUP: Final = "Time of post tree setup: {elapsed}."
IMAGE_LOADED: Final = 'Time taken to load image "{filename}" was {elapsed}.'
TITLE_INSET_IMAGE_SET: Final = "Time taken to set title inset image: {elapsed}."

# ------------------------------------------------------------ view images --
# A view's panel image that could not be read or decoded; the view keeps the image
# it had. Logged at ERROR, so the GUI and overnight runs that look for errors see it.
IMAGE_LOAD_FAILED: Final = 'Could not load image "{filename}": {error}'

# ------------------------------------------------------- what a read persists --
# One per read that saves progress (articles do not): the harness checks the
# profile's last-read cue and reading history against these at every teardown.
LAST_READ_PAGE_SAVED: Final = '"{title}": Saved last read page "{page}".'
# A comic's pages all loaded: how many, which the saves after it are judged by (a
# prebuilt collection can hold fewer pages than the collection's data lists).
COMIC_IMAGES_LOADED: Final = 'Loaded {count} images from "{comic}".'
HISTORY_OPEN_RECORDED: Final = 'History: Recorded open of "{title}".'
# The tree's title rows given their read marks again, after any change to the history.
READ_STATES_SHOWN: Final = (
    "Tree: read marks shown on {rows} rows: {finished} finished, {part_read} part-read."
)
HISTORY_CLOSE_RECORDED: Final = 'History: Recorded close of "{title}".'

# --------------------------------------------------------- the comic reader --
ALL_IMAGES_LOADED: Final = "All images loaded in {elapsed}: current page index = {index}."
SHOWED_PAGE: Final = "Showed page {index} in {elapsed}."
# A page turned to before it has loaded: the reader is on it, and shows it (SHOWED_PAGE)
# once it arrives. A read closed in between saves this page, never shown.
PAGE_AWAITING_LOAD: Final = "Page index {index} not loaded yet; awaiting load."
ALREADY_ON_FIRST_PAGE: Final = "Already on the first page: current index = {index}."
ALREADY_ON_LAST_PAGE: Final = "Already on the last page: current index = {index}."
GOTO_START_PAGE: Final = "Goto start page: requested index = {index}."
GOTO_LAST_PAGE: Final = "Goto last page: requested index = {index}."
DOUBLE_PAGE_TOGGLED: Final = "Double page mode toggled: {mode}."
DOUBLE_PAGE_IGNORED: Final = "Double page toggle ignored: single-page collection."
GOTO_PAGE_DROPDOWN_OPENED: Final = "Goto page dropdown opened."
GOTO_PAGE_SELECTED: Final = 'Goto page selected: "{page}".'
ACTION_BAR_SHOWN_ON_TOP_MARGIN: Final = "Showing action bar on top margin press."
ACTION_BAR_HIDDEN_ON_TOP_MARGIN: Final = "Hiding action bar on top margin press."
ACTION_BAR_HIDDEN_ON_ESCAPE: Final = "Hiding action bar on Escape."

# ------------------------------------------------------------ the fun view --
FUN_OPTIONS_PRESSED: Final = "Fun view options button pressed. New state is '{state}'."
FUN_VIEW_TITLE_SET: Final = 'Set fun view title to "{title}".'
FUN_IMAGE_LOADED: Final = 'Set last loaded fun image file "{filename}" and title: "{title}".'
# The spread's fun page: the image before the one on show, in the lower tier, or none.
FUN_VIEW_LOWER_TIER: Final = 'Fun view lower tier: "{filename}" from "{title}".'
FUN_VIEW_LOWER_TIER_EMPTY: Final = "Fun view lower tier: empty."
MIDDLE_PRESSED: Final = "Middle pressed at ({x}, {y}): zoom {tier}."
FUN_VIEW_ZOOM: Final = "Fun view zoom: {tier}."
# Two tiers on show (a landscape image over the one before it) or one.
FUN_VIEW_STACKED: Final = "Fun view stacked: {state}."
FUN_VIEW_SEEDED: Final = 'Fun view seeded with a second image "{filename}" from "{title}".'

# --------------------------------------------------------------- history --
HISTORY_ENTERED_NAV: Final = "HistoryScreen: entered nav focus."
HISTORY_SELECTED_VIEW: Final = "History: selected '{view}' view."
HISTORY_BUILT_VIEW: Final = "History: built '{view}' view with {rows} rows."
HISTORY_MOUNTED_CACHED_VIEW: Final = "History: mounted cached '{view}' view with {rows} rows."
HISTORY_DELETED_EVENT: Final = 'History: deleted event "{event_id}".'
HISTORY_DELETED_TITLE: Final = 'History: deleted title "{title}".'
HISTORY_CLEARED: Final = "History: cleared."

# --------------------------------------------------------------- indexes --
INDEX_ENTERED_NAV: Final = "IndexScreen: entered nav focus."
INDEX_BUILD_COMPLETE: Final = "Index build complete (in {elapsed})."
INDEX_LETTER_POPULATED: Final = "Populated index page for letter '{letter}' in {elapsed}."
INDEX_LETTER_EMPTY: Final = "Populated index page for letter '{letter}': no items."
INDEX_ITEM_PRESSED: Final = "Index item pressed: {item}"
# The background an index shows, once its texture is in ("none" for no image).
# Change Pics reached an index: its rotation shows new backgrounds too, unasked.
INDEX_BACKGROUND_CHANGE_ASKED: Final = "Index background: a new image asked for."
INDEX_BACKGROUND_SHOWN: Final = 'Index background image shown: "{filename}".'
# The main index opening a tag (its titles) or a tag group (its tags) beneath it.
INDEX_HANDLING_TAG: Final = 'Handling tag: "{name}".'
INDEX_HANDLING_TAG_GROUP: Final = 'Handling tag group: "{name}".'
INDEX_SUB_ITEMS_ADDED: Final = "Index sub-items added under '{name}': {count}."
# The index scrolling, after a tag opens, so its sub-items show below its row.
INDEX_SUB_ITEMS_REVEALED: Final = "Index scrolled to show the sub-items under '{name}'."
# A "See" cross-reference pressed: the index goes to its target's entry and opens it.
INDEX_SEE_FOLLOWED: Final = 'Following "{name}" to "{see}".'
# The target's row tinted to show where it is, when no focus ring does (a click, not a key).
INDEX_SEE_TARGET_MARKED: Final = 'Index marked "{name}" as where the cross-reference led.'
INDEX_TERM_HANDLED: Final = 'Handling index term: "{term}".'
INDEX_PREFIX_PRESSED: Final = "Pressed prefix button: '{prefix}'."
SHOW_BUBBLES_FOR_INDEX_TERMS: Final = (
    'Show speech bubbles for: "{title}" and index terms "{terms}".'
)
TITLE_FROM_BUBBLE_BROWSER: Final = 'Handling title from speech bubble browser: "{title}" - {page}.'
BUBBLES_POPUP_OPENED: Final = "Speech bubbles popup opened."
BUBBLES_POPUP_DISMISSED: Final = "Speech bubbles popup dismissed."

# ---------------------------------------------------------------- search --
SEARCH_MODE_SET: Final = "SearchScreen mode set to '{mode}'."
SEARCH_ENTERED_NAV: Final = "SearchScreen: entered nav focus."
SEARCH_EXITED_NAV: Final = "SearchScreen: exited nav focus."
# Back from a story: the keyboard is on the result it was opened from, if still listed.
SEARCH_ENTERED_NAV_AT_LAST_RESULT: Final = "SearchScreen: entered nav focus at last result."
# The screen claimed the keyboard itself (Enter in a box): its focus is left as it is.
SEARCH_ADOPTED_NAV: Final = "SearchScreen: adopted nav focus."
# A tap emptied the chip row the keyboard was on (the scope, the speakers); the key moves on.
SEARCH_PANEL_ROW_LOST: Final = "SearchScreen: the '{area}' row the keyboard was on is gone."
SEARCH_BOX_FOCUS: Final = "SearchScreen: {mode} search box {state}."
SEARCH_SELECTED_TITLE: Final = 'Search: selected "{title}".'
SEARCH_TITLE_RESULTS: Final = "Search results: {count} titles for '{text}'."
SEARCH_TAG_RESULTS: Final = "Search results: {count} tags for '{text}'."
# Every keystroke in the All box, whatever it finds: what each search found for the text,
# shown or not (docs/plans/search-everything.md). The wiki's is a count once its index is
# built; until then "building" (or "failed"), and "no" with no wiki to search.
ALL_SEARCH_RESULTS: Final = (
    "Search results: all for '{text}': {titles} titles, {tags} tags, {words} words,"
    " {wiki} wiki pages."
)
# The All search's wiki index: its build begun on a worker thread ("building"), and how it
# ended ("ready" or "failed"). When it ends, a text in the box is listed again first: the
# line is logged with the list as it will stay.
ALL_SEARCH_WIKI_INDEX: Final = "All search: wiki index {state}."
# A wiki row opened the Wiki Reader at its page; "more wiki pages" opened it searching.
ALL_SEARCH_WIKI_OPENED: Final = 'All search: opened wiki page "{title}".'
ALL_SEARCH_WIKI_SEARCHED: Final = 'All search: searched the wiki for "{text}".'
SEARCH_WORD_RESULTS: Final = "Search results: {count} word rows."
# An All row sent the user on, logged once it is done: the search shown now has the text
# in its box, and has picked it (a tag, a word), run it (a query), or only listed what it
# finds (a "more"). The keys go to what it lists once that settles.
ALL_SEARCH_HANDED_OFF: Final = 'All search: "{text}" handed to {mode}.'
WORD_SEARCH_MATCHED: Final = 'Word search: "{text}" matched {count} words.'
SEARCH_CLEARED: Final = "Search cleared: {mode}."
TAG_SELECTED_TAG: Final = 'Tag search: selected tag "{tag}".'
TAG_SELECTED_MEMBER: Final = 'Tag search: selected member "{member}".'
# A tag group's members opened under it (a subgroup's, nested), or closed again.
TAG_GROUP_OPENED: Final = 'Tag search: group "{group}" opened.'
TAG_GROUP_CLOSED: Final = 'Tag search: group "{group}" closed.'
# The stories a picked tag (or member) lists: its chip shows the same count.
TAG_TITLES_LISTED: Final = 'Tag search: "{tag}" lists {count} stories.'
WORD_SELECTED_CHIP: Final = 'Word search: selected chip "{word}".'
# A typed query run from the word box (its query syntax, or no word matching it), and
# how many stories it found. Logged last, after the query's notices and suggestions.
WORD_QUERY_RUN: Final = 'Word query: "{text}" found {count} stories.'
# Text that does not parse as a query, searched as it stands instead.
WORD_QUERY_FALLBACK: Final = (
    'Word query: "{text}" does not parse ({error}); searched for it as it stands.'
)
# Each thing a query's run tells the user: a word left out, a tag not found, an error.
WORD_QUERY_NOTICE: Final = "Word query notice: {notice}"
# The close spellings offered for a word of the query that is in no story.
WORD_SUGGESTIONS: Final = 'Word query: for "{word}", suggested {spellings}.'
# The words picked with a word's + to search together, after each one added or removed,
# and how they combine (ALL or ANY); the basket then runs as a query (WORD_QUERY_RUN).
WORD_BASKET_CHANGED: Final = "Word basket: {count} picked ({mode}): {words}."
WORD_BASKET_MODE: Final = "Word basket: combining {mode}."
# The tags picked with a tag's + (or typed, "scrooge + gyro -christmas"), after each
# change, as the selection would be typed; how they combine; and the stories they list
# together. TAG_TITLES_LISTED stays the line for one tag picked alone.
TAG_BASKET_CHANGED: Final = "Tag basket: {count} picked ({mode}): {tags}."
TAG_BASKET_MODE: Final = "Tag basket: combining {mode}."
TAG_COMBINED_RESULTS: Final = 'Tag search: combined "{tags}" list {count} stories.'
# Why typed tags could not be combined: a name that is no tag, + and | both used.
TAG_QUERY_NOTICE: Final = "Tag query notice: {notice}"
# The era (range of submitted years) both searches list stories from; "All years" once
# it is lifted.
ERA_FILTER_SET: Final = 'Search: era "{era}".'
# The tags whose stories a word search is limited to ("Only in: ..."), as typed;
# "Everywhere" once the limit is lifted.
WORD_TAG_FILTER_SET: Final = 'Word search: tag filter "{tags}".'
# The speaker a word search is filtered to; "All" once the filter is lifted.
SPEAKER_FILTER_SET: Final = 'Word search: speaker filter "{speaker}".'
# The speaker filter's list opened: the speakers who say what was searched, besides anyone.
SPEAKER_LIST_OPENED: Final = "Word search: speaker list opened with {count} speakers."
# A new word search the picked speaker says none of (but others do) lifts the filter.
SPEAKER_FILTER_LIFTED: Final = (
    'Word search: "{speaker}" never says "{text}"; speaker filter lifted.'
)
# An index built before speakers were stored: the speaker filter shows no chip.
SPEAKER_FILTER_NO_SPEAKERS: Final = "Word search: index has no speakers; no speaker filter."
# What {page} reads in a line about a title opened at no page: a one-pager found by
# its speech is one page, with none to open it at. Never left empty.
NO_PAGE: Final = "none"
WORD_RESULT_OPENED: Final = 'Word search: navigating to "{title}", page {page}.'
SHOW_BUBBLES_FOR_SEARCH: Final = 'Show speech bubbles for: "{title}" and search "{text}".'
WORD_BUBBLE_PRESS: Final = 'Word search bubble press: "{title}" page {page}.'

# ------------------------------------------------------------ statistics --
STATISTICS_LOADING_IMAGE: Final = 'Statistics: loading image "{path}".'
# A step from the image on show to the one after or before it, by an arrow key or
# a tap on the image; {way} is STATISTICS_STEP_ON or STATISTICS_STEP_BACK.
STATISTICS_STEPPED: Final = 'Statistics: stepped {way} to "{name}".'
STATISTICS_STEP_ON: Final = "on"
STATISTICS_STEP_BACK: Final = "back"
STATISTICS_ENTERED_NAV: Final = "StatisticsScreen: entered nav focus."
STATISTICS_EXITED_NAV: Final = "StatisticsScreen: exited nav focus."
STATISTICS_ENTERED_DROPDOWN: Final = "StatisticsScreen: entered dropdown nav."
STATISTICS_EXITED_DROPDOWN: Final = "StatisticsScreen: exited dropdown nav."

# ------------------------------------------------------------------ wiki --
WIKI_GOTO_TITLE: Final = 'Wiki goto title: "{name}".'
WIKI_STRIP: Final = "Wiki strip: {size} in fullscreen on the {layout} layout."


_FIELD_RE = re.compile(r"\{(\w+)\}")
_WORD_CHAR_RE = re.compile(r"\w")


def for_wall(template: str, wall: str) -> str:
    """Return one wall's own marker, the rest of its fields still to be given.

    Args:
        template: A marker of `a wall of pictures`.
        wall: The wall's name in the log.

    """
    return template.replace("{wall}", wall)


def for_book(template: str, book: str) -> str:
    """Return one quote book's own marker, the rest of its fields still to be given.

    Args:
        template: A marker of `a quote book`.
        book: The book's name in the log.

    """
    return template.replace("{book}", book)


def pattern(template: str, **fields: object) -> str:
    r"""Turn a marker template into a regex that matches the line the app logs.

    Literal text is escaped. A field given here is escaped too, unless it is a
    compiled regex, whose pattern is spliced in as written; a field left out
    matches anything. So ``pattern(SHOWED_PAGE, index=3)`` matches "Showed page 3
    in 12ms." but not "Showed page 34 in 12ms.", and ``pattern(NEW_SELECTED_NODE,
    name=re.compile(r"19\\d\\d-19\\d\\d"))`` matches any year-range node.

    A value given for a field at the template's very start or end has no literal
    text on that side to stop it, so it is held there by a word boundary (when its
    edge character is a word character): ``pattern(INDEX_ITEM_PRESSED, item="A")``
    does not match "Index item pressed: Abbey". ``\\b`` is in both Python's regexes
    and GNU ``grep -E``.

    Args:
        template: A marker from this module.
        **fields: Values for some or all of its fields.

    Returns:
        A regex for ``re.search`` (or ``grep -E``) over the app log.

    Raises:
        KeyError: If a field named here is not in the template.

    """
    names = set(_FIELD_RE.findall(template))
    unknown = set(fields) - names
    if unknown:
        msg = f"{sorted(unknown)} not in template {template!r}"
        raise KeyError(msg)

    # split() alternates literal text and field name, starting and ending with a
    # literal, which is empty when the template starts or ends with a field.
    parts = _FIELD_RE.split(template)
    out: list[str] = []
    for i, part in enumerate(parts):
        if i % 2 == 0:
            out.append(re.escape(part))
        elif part not in fields:
            out.append(".*")
        else:
            value = fields[part]
            if isinstance(value, re.Pattern):
                out.append(value.pattern)
                continue
            text = str(value)
            at_start = i == 1 and not parts[0]
            at_end = i == len(parts) - 2 and not parts[-1]
            out.append(
                (r"\b" if at_start and _WORD_CHAR_RE.match(text[:1]) else "")
                + re.escape(text)
                + (r"\b" if at_end and _WORD_CHAR_RE.match(text[-1:]) else "")
            )
    return "".join(out)


def capture(template: str, field: str, **fields: object) -> str:
    """Turn a marker template into a regex that captures one of its fields.

    Like `pattern`, with `field` becoming the named group ``(?P<field>.*)``, so a
    test can read a value the app logged: ``re.search(capture(SHOWED_PAGE,
    "index"), line)["index"]``. The other fields match as `pattern` matches them.

    Args:
        template: A marker from this module.
        field: The field to capture.
        **fields: Values for some of the other fields.

    Returns:
        A regex for ``re.search`` over one log line.

    Raises:
        KeyError: If `field` (or a field named here) is not in the template, or
            `field` is also given a value.

    """
    if field not in set(_FIELD_RE.findall(template)):
        msg = f"{field!r} not in template {template!r}"
        raise KeyError(msg)
    if field in fields:
        msg = f"{field!r} is captured, so it cannot also be given a value"
        raise KeyError(msg)
    return pattern(template, **fields, **{field: re.compile(f"(?P<{field}>.*)")})

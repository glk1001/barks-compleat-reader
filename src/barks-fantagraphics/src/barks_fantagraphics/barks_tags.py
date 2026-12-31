# ruff: noqa: D205

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from .barks_bibliography import BIBLIOGRAPHY
from .barks_tags_data import (
    BARKS_HEARD_ONLY,
    BARKS_PLACE_CAPTIONS,
    BARKS_PLACE_PARENTS,
    BARKS_PLACE_POSITIONS,
    BARKS_PLACE_STORY_POSITIONS,
    BARKS_PLACES_OFF_THE_ATLAS,
    BARKS_PLACES_OFF_THE_EARTH,
    BARKS_ROLE_NAMES,
    BARKS_TAG_CATEGORIES,
    BARKS_TAG_GROUPS,
    BARKS_TAGGED_PAGES,
    BARKS_TAGGED_TITLES,
    ONE_OFF_CHARACTER_LETTERS,
    SPLASH_KINDS,
)
from .barks_tags_enums import TagCategories, TagGroups, Tags
from .barks_titles import US_ISSUE_AS_FC_ISSUE, Titles
from .comic_book_info import BARKS_TITLE_INFO, COVERS_SET
from .comic_issues import Issues

if TYPE_CHECKING:
    from collections.abc import Sequence


BARKS_TAG_EXTRA_ALIASES = {
    "abduction": Tags.ABDUCTION_STORIES,
    "aeolian": Tags.AEOLIAN_ISLANDS,
    "aliens": Tags.ALIEN_STORIES,
    "amerind": Tags.AMERIND_STORIES,
    "amerinds": Tags.AMERIND_STORIES,
    "amnesia": Tags.AMNESIA_STORIES,
    "arabia": Tags.ARABIAN_PENINSULA,
    "arctic": Tags.ARCTIC_OCEAN,
    "argus": Tags.ARGUS_MCFIENDY,
    "artifacts": Tags.ARTIFACT_STORIES,
    "azure": Tags.AZURE_BLUE,
    "banzoony": Tags.BENZENE_BANZOONY,
    "barnacle": Tags.BARNACLE_BAY,
    "beakoff": Tags.CARVER_BEAKOFF,
    "benzene": Tags.BENZENE_BANZOONY,
    "bill hiccup": Tags.WILD_BILL_TRUESHOT,
    "bombie": Tags.BOMBIE_THE_ZOMBIE,
    "bumrisk": Tags.ROCKJAW_BUMRISK,
    "car 313": Tags.CAR_313,
    "carver beakoff": Tags.CARVER_BEAKOFF,
    "carver": Tags.CARVER_BEAKOFF,
    "chisel": Tags.CHISEL_MC_SUE,
    "coot": Tags.CORNELIUS_COOT,
    "cornelius": Tags.CORNELIUS_MC_COBB,
    "daisy": Tags.DAISY,
    "demon": Tags.OLD_DEMON_TOOTH,
    "dorado": Tags.EL_DORADO,
    "driving car": Tags.HDL_DRIVING_CAR,
    "flintheart": Tags.FLINTHEART_GLOMGOLD,
    "foola": Tags.FOOLA_ZOOLA,
    "gearloose": Tags.GYRO_GEARLOOSE,
    "ghosts": Tags.GHOST_STORIES,
    "giltwhiskers": Tags.J_MORGANBILT_GILTWHISKERS,
    "gladstone": Tags.GLADSTONE_GANDER,
    "glomgold": Tags.FLINTHEART_GLOMGOLD,
    "gnossy": Tags.GNOSTRADAMUS,
    "goldie": Tags.GOLDIE_OGILT,
    "grandma": Tags.GRANDMA_DUCK,
    "gyro": Tags.GYRO_GEARLOOSE,
    "helper": Tags.LITTLE_HELPER,
    "jones": Tags.NEIGHBOR_JONES,
    "jonesie": Tags.NEIGHBOR_JONES,
    "magica": Tags.MAGICA_DE_SPELL,
    "mcbrine": Tags.P_J_MC_BRINE,
    "mccobb": Tags.CORNELIUS_MC_COBB,
    "mcfiendy": Tags.ARGUS_MCFIENDY,
    "mcsue": Tags.CHISEL_MC_SUE,
    "mcswine": Tags.MR_MC_SWINE,
    "morganbilt": Tags.J_MORGANBILT_GILTWHISKERS,
    "mount demon tooth": Tags.OLD_DEMON_TOOTH,
    "niagara": Tags.NIAGARA_FALLS,
    "ogilt": Tags.GOLDIE_OGILT,
    "old demon tooth": Tags.OLD_DEMON_TOOTH,
    "pete": Tags.BLACK_PETE,
    "pjmcbrine": Tags.P_J_MC_BRINE,
    "prof. batty": Tags.PROFESSOR_BATTY,
    "rockjaw": Tags.ROCKJAW_BUMRISK,
    "santa": Tags.SANTA_CLAUS,
    "scrooge": Tags.SCROOGE_NOT_IN_US,
    "snootleys": Tags.MRS_SNOOTLEY,
    "snozzie": Tags.GENERAL_SNOZZIE,
    "south pole": Tags.ANTARCTICA,
    "spell": Tags.MAGICA_DE_SPELL,
    "squattie": Tags.SIWASH,
    "swamphole": Tags.SWAMPHOLE_MCDUCK,
    "teengiggle": Tags.APPLECHEEKS_TEENGIGGLE,
    "the beagle boys": Tags.BEAGLE_BOYS,
    "united states": Tags.USA,
    "utopia": Tags.UTOPIAN_STORIES,
    "utopias": Tags.UTOPIAN_STORIES,
    "wild bill hiccup": Tags.WILD_BILL_TRUESHOT,
    "woodchucks": Tags.JUNIOR_WOODCHUCKS,
    "yucatan": Tags.YUCATAN,
    "zombie": Tags.BOMBIE_THE_ZOMBIE,
    "zoola": Tags.FOOLA_ZOOLA,
}

# Tags kept for their stories and pages but listed nowhere: the tag group of the same name
# is what the reader sees. Every splash is Tags.SPLASH; `../barks-wiki` reads it.
BARKS_UNLISTED_TAGS: frozenset[Tags] = frozenset({Tags.SPLASH})

BARKS_TAG_ALIASES = {
    str(t.value).lower(): t for t in Tags if t not in BARKS_UNLISTED_TAGS
} | BARKS_TAG_EXTRA_ALIASES

# A role's name, lower-cased, to the character's tag and the one story it plays it in.
BARKS_ROLE_ALIASES: dict[str, tuple[Tags, Titles]] = {
    name.lower(): tag_title for tag_title, name in BARKS_ROLE_NAMES.items()
}

BARKS_FIRSTS_MAP: dict[Tags, Tags] = {
    Tags.FIRST_BEAGLE_BOYS: Tags.BEAGLE_BOYS,
    Tags.FIRST_BOLIVAR: Tags.BOLIVAR,
    Tags.FIRST_CAR_313: Tags.CAR_313,
    Tags.FIRST_DAISY: Tags.DAISY,
    Tags.FIRST_DUCKBURG: Tags.DUCKBURG,
    Tags.FIRST_FLINTHEART: Tags.FLINTHEART_GLOMGOLD,
    # Tags.FIRST_GARE_INK,
    Tags.FIRST_GLADSTONE: Tags.GLADSTONE_GANDER,
    Tags.FIRST_GYRO_NOT_IN_GG: Tags.GYRO_NOT_IN_GG,
    Tags.FIRST_HERBERT: Tags.HERBERT,
    Tags.FIRST_LITTLE_HELPER: Tags.LITTLE_HELPER,
    Tags.FIRST_MAGICA: Tags.MAGICA_DE_SPELL,
    # Tags.FIRST_MONEY_BIN,
    # Tags.FIRST_MONEY_SWIM,
    Tags.FIRST_NEIGHBOR_JONES: Tags.NEIGHBOR_JONES,
    # Tags.FIRST_NUMBER_ONE_DIME,
    Tags.FIRST_PIG_VILLAIN: Tags.PORKO_DE_LARDO,
    # Tags.FIRST_REAL_NEIGHBOR_JONES,
    Tags.FIRST_UNCLE_SCROOGE: Tags.SCROOGE_NOT_IN_US,
    Tags.FIRST_WORRY_ROOM: Tags.WORRY_ROOM,
}


# Not One-off Characters' letter groups: "a" would find "A", and the search lists every
# character already.
BARKS_TAG_GROUPS_ALIASES: dict[str, TagGroups] = {
    str(t.value).lower(): t for t in TagGroups if t not in ONE_OFF_CHARACTER_LETTERS
} | {
    "splash": TagGroups.SPLASH_PAGES,
    "splashes": TagGroups.SPLASH_PAGES,
}

BARKS_TAG_CATEGORIES_DICT = {cat.value: cat for cat in TagCategories}


def _set_firsts_tags() -> None:
    for firsts_tag in BARKS_TAG_GROUPS[TagGroups.FIRSTS]:
        if firsts_tag in BARKS_FIRSTS_MAP:
            tag = BARKS_FIRSTS_MAP[firsts_tag]
            titles = BARKS_TAGGED_TITLES[tag]
            # `Titles` is in chronological order, the one every tag's list is held to.
            first_title = min(titles)
            BARKS_TAGGED_TITLES[firsts_tag] = [first_title]
            if (tag, first_title) in BARKS_TAGGED_PAGES:
                BARKS_TAGGED_PAGES[(firsts_tag, first_title)] = [
                    BARKS_TAGGED_PAGES[(tag, first_title)][0]
                ]

    BARKS_TAGGED_TITLES[Tags.FIRST_GARE_INK] = [Titles.SOMETHIN_FISHY_HERE]
    BARKS_TAGGED_TITLES[Tags.FIRST_MONEY_BIN] = [Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE]
    BARKS_TAGGED_TITLES[Tags.FIRST_MONEY_SWIM] = [Titles.BILLIONS_TO_SNEEZE_AT]
    BARKS_TAGGED_TITLES[Tags.FIRST_NUMBER_ONE_DIME] = [Titles.ROUND_MONEY_BIN_THE]
    BARKS_TAGGED_TITLES[Tags.FIRST_REAL_NEIGHBOR_JONES] = [Titles.GOOD_NEIGHBORS]

    BARKS_TAGGED_PAGES[(Tags.FIRST_NUMBER_ONE_DIME, Titles.ROUND_MONEY_BIN_THE)] = ["2", "9"]


_set_firsts_tags()


def _validate_firsts_tags() -> None:
    """Validate that every 'Tags' enum starting with 'FIRST_' is in 'BARKS_TAG_GROUPS[FIRSTS]'."""
    firsts_group = set(BARKS_TAG_GROUPS[TagGroups.FIRSTS])
    first_tags = {tag for tag in Tags if tag.name.startswith("FIRST_")}
    missing = first_tags - firsts_group
    assert not missing, f"FIRST_ tags missing from BARKS_TAG_GROUPS[FIRSTS]: {missing}"


# The bibliography's heading over Gyro's own comic: Four Color 1047, 1095, 1184 and 1267,
# then Gold Key's Gyro Gearloose 1 (a cover only).
_GYRO_GEARLOOSE_BIB_SERIES = "GYRO GEARLOOSE (Dell)"


def _get_gyro_gearloose_issues() -> set[tuple[Issues | None, int]]:
    """Return the (issue name, number) of each issue of Gyro's own comic."""
    gg_issues = {
        (issue.issue_name, issue.issue_number)
        for series in BIBLIOGRAPHY
        if series.h1_name == _GYRO_GEARLOOSE_BIB_SERIES
        for issue in series.issues
    }
    assert gg_issues, f'No "{_GYRO_GEARLOOSE_BIB_SERIES}" series in the bibliography.'
    return gg_issues


def _validate_gyro_tags() -> None:
    """GYRO_GEARLOOSE is every Gyro story, split by first issue into GYRO_IN_GG and GYRO_NOT_IN_GG.

    "In GG" means first published in Gyro's own comic, so the two parts cannot overlap,
    and every story of that comic is a Gyro story.
    """
    gg_issues = _get_gyro_gearloose_issues()

    def in_gg(title: Titles) -> bool:
        info = BARKS_TITLE_INFO[title]
        return (info.issue_name, info.issue_number) in gg_issues

    gyro = set(BARKS_TAGGED_TITLES[Tags.GYRO_GEARLOOSE])
    in_gg_titles = set(BARKS_TAGGED_TITLES[Tags.GYRO_IN_GG])
    not_in_gg_titles = set(BARKS_TAGGED_TITLES[Tags.GYRO_NOT_IN_GG])

    both = in_gg_titles & not_in_gg_titles
    assert not both, f"In both GYRO_IN_GG and GYRO_NOT_IN_GG: {sorted(both)}"
    parts = in_gg_titles | not_in_gg_titles
    assert parts == gyro, (
        f"Not in GYRO_GEARLOOSE: {sorted(parts - gyro)};"
        f" in neither GYRO_IN_GG nor GYRO_NOT_IN_GG: {sorted(gyro - parts)}"
    )

    wrong_in = sorted(t for t in in_gg_titles if not in_gg(t))
    assert not wrong_in, f"In GYRO_IN_GG but not from a Gyro Gearloose issue: {wrong_in}"
    wrong_not_in = sorted(t for t in not_in_gg_titles if in_gg(t))
    assert not wrong_not_in, f"In GYRO_NOT_IN_GG but from a Gyro Gearloose issue: {wrong_not_in}"

    gg_stories = {info.title for info in BARKS_TITLE_INFO if in_gg(info.title)} - COVERS_SET
    missing = sorted(gg_stories - in_gg_titles)
    assert not missing, f"Stories from a Gyro Gearloose issue missing from GYRO_IN_GG: {missing}"


def _get_longest_ordered_run(titles: list[Titles]) -> set[int]:
    """Return the positions of the most titles already in order with each other."""
    run_length = [1] * len(titles)
    previous = [-1] * len(titles)
    for i, title in enumerate(titles):
        for j in range(i):
            if titles[j] < title and run_length[j] + 1 > run_length[i]:
                run_length[i] = run_length[j] + 1
                previous[i] = j

    run = set()
    i = max(range(len(titles)), key=run_length.__getitem__, default=-1)
    while i >= 0:
        run.add(i)
        i = previous[i]
    return run


def get_title_moves(titles: list[Titles]) -> list[str]:
    """Say how to put a list of titles into chronological order with the fewest moves.

    The most titles already in order with each other stay where they are; each other
    title goes straight after the title that comes before it chronologically.

    Args:
        titles: The titles, in the order they are listed.

    Returns:
        One "move X after Y" (or "move X to the top") for each title to move, in the
        order to make them (chronological, so that each Y is in place before X moves);
        empty when the titles are already in order.

    """
    staying = _get_longest_ordered_run(titles)
    in_order = sorted(titles)
    moves = []
    for title in sorted(title for i, title in enumerate(titles) if i not in staying):
        position = in_order.index(title)
        where = f"after {in_order[position - 1].name}" if position else "to the top"
        moves.append(f"move {title.name} {where}")
    return moves


def _validate_chronological_order() -> None:
    """Each tag lists its titles in chronological order: the order of `Titles`.

    PERSONAL_FAVOURITES is the reader's own list, put in by the app, in its own order.
    """
    unsorted = {
        tag.name: get_title_moves(titles)
        for tag, titles in BARKS_TAGGED_TITLES.items()
        if tag != Tags.PERSONAL_FAVOURITES and titles != sorted(titles)
    }
    assert not unsorted, "Tags not in chronological order:" + "".join(
        f"\n  {tag}: {'; '.join(moves)}" for tag, moves in unsorted.items()
    )


def _validate_unique_titles() -> None:
    """No tag lists a title more than once."""
    repeated = {
        tag.name: sorted(title.name for title, count in Counter(titles).items() if count > 1)
        for tag, titles in BARKS_TAGGED_TITLES.items()
        if len(set(titles)) != len(titles)
    }
    assert not repeated, f"Tags listing a title more than once: {repeated}"


def _validate_little_helper_tags() -> None:
    """Little Helper is Gyro's: every story he is in is a Gyro story."""
    gyro = set(BARKS_TAGGED_TITLES[Tags.GYRO_GEARLOOSE])
    not_gyro = [t.name for t in BARKS_TAGGED_TITLES[Tags.LITTLE_HELPER] if t not in gyro]
    assert not not_gyro, f"In LITTLE_HELPER but not in GYRO_GEARLOOSE: {not_gyro}"


def _validate_splash_tags() -> None:
    """Each splash page is of one kind, and each story of a kind has a page of it."""
    kind_of: dict[tuple[Titles, str], Tags] = {}
    for kind in BARKS_TAG_PARTS[Tags.SPLASH]:
        for title in BARKS_TAGGED_TITLES[kind]:
            pages = BARKS_TAGGED_PAGES.get((kind, title))
            assert pages, f"In {kind.name} with no page: {title.name}"
            for page in pages:
                other = kind_of.setdefault((title, page), kind)
                assert other == kind, f"{title.name} page {page} is {other.name} and {kind.name}"


def _validate_uncle_scrooge_tags() -> None:
    us_not_in_us_titles = set(BARKS_TAGGED_TITLES[Tags.SCROOGE_NOT_IN_US])
    wrong_titles = [
        t
        for t in us_not_in_us_titles
        if (BARKS_TITLE_INFO[t].issue_name == Issues.US)
        or (
            # The first three Uncle Scrooge issues came out as Four Color numbers.
            BARKS_TITLE_INFO[t].issue_name == Issues.FC
            and BARKS_TITLE_INFO[t].issue_number in US_ISSUE_AS_FC_ISSUE.values()
        )
    ]
    assert len(wrong_titles) == 0, f"{wrong_titles}"


def special_case_personal_favourites_tag_update(my_title_picks: list[Titles]) -> None:
    """Make `my_title_picks` the reader's own favourites.

    The per-category and per-group title lists are built at import, when this tag
    is still empty, so the ones holding it are rebuilt here: else a category view
    of the favourites would never show a personal pick.

    Args:
        my_title_picks: The reader's picks, in their own order.

    """
    BARKS_TAGGED_TITLES[Tags.PERSONAL_FAVOURITES] = my_title_picks
    for category, items in BARKS_TAG_CATEGORIES.items():
        if Tags.PERSONAL_FAVOURITES in get_all_tags_in_tag_category(category):
            BARKS_TAG_CATEGORIES_TITLES[category] = sorted(_get_titles_for_tags_or_groups(items))
    for tag_group, items in BARKS_TAG_GROUPS.items():
        if Tags.PERSONAL_FAVOURITES in get_all_tags_in_tag_group(tag_group):
            BARKS_TAG_GROUPS_TITLES[tag_group] = sorted(_get_titles_for_tags_or_groups(items))


def _set_tag_alias(main_tag: Tags, alias_tag: Tags) -> None:
    assert alias_tag not in BARKS_TAGGED_TITLES
    BARKS_TAGGED_TITLES[alias_tag] = BARKS_TAGGED_TITLES[main_tag]

    main_tag_title_pages = [(k[1], v) for k, v in BARKS_TAGGED_PAGES.items() if main_tag == k[0]]
    for title, pages in main_tag_title_pages:
        assert (alias_tag, title) not in BARKS_TAGGED_PAGES
        BARKS_TAGGED_PAGES[(alias_tag, title)] = pages


_set_tag_alias(Tags.CAMERAS, Tags.PHOTOGRAPHY)

# A tag split into parts: every story of the whole is in one of them (_validate_gyro_tags,
# and barks_tags_data, which makes Tags.SPLASH from its parts).
BARKS_TAG_PARTS: dict[Tags, tuple[Tags, ...]] = {
    Tags.GYRO_GEARLOOSE: (Tags.GYRO_IN_GG, Tags.GYRO_NOT_IN_GG),
    Tags.SPLASH: SPLASH_KINDS,
}


def _set_whole_tag_pages() -> None:
    """Give a tag split into parts its parts' pages, unless it tags its own.

    A part's page shows the whole's subject: Gyro, on page 4 of a story tagged
    "Gyro not in GG", is on page 4 of a Gyro Gearloose story too, so the story offers
    that page under either node.
    """
    for whole, parts in BARKS_TAG_PARTS.items():
        for (tag, title), pages in list(BARKS_TAGGED_PAGES.items()):
            if tag in parts and (whole, title) not in BARKS_TAGGED_PAGES:
                BARKS_TAGGED_PAGES[(whole, title)] = pages


_set_whole_tag_pages()


def get_place_ancestors(tag: Tags) -> list[Tags | TagGroups]:
    """Return the places a place tag is within, nearest first.

    Args:
        tag: A place tag: a key of `BARKS_PLACE_PARENTS`.

    Returns:
        Its parent, its parent's parent and so on, ending at its continent's group: for
        the Everglades, Florida, the USA and then the North America group.

    """
    ancestors: list[Tags | TagGroups] = []
    place: Tags | TagGroups = tag
    while isinstance(place, Tags):
        place = BARKS_PLACE_PARENTS[place]
        assert place != tag, f"Place '{tag.value}' is within itself."
        assert place not in ancestors, f"Place '{tag.value}' is within a loop of places."
        ancestors.append(place)
    return ancestors


def get_story_places() -> dict[Titles, list[Tags]]:
    """Return each story's own places: its place tags, less any that contain another.

    A place lists the stories of every place within it, so a story set in the Everglades
    is listed by Florida and the USA too; its own place is the Everglades alone. A story
    that visits places which do not contain each other has several.

    Returns:
        Each story with a place tag, and its own places in the order of
        `BARKS_PLACE_PARENTS`.

    """
    listed: dict[Titles, list[Tags]] = {}
    for tag in BARKS_PLACE_PARENTS:
        for title in BARKS_TAGGED_TITLES.get(tag, ()):
            listed.setdefault(title, []).append(tag)

    story_places: dict[Titles, list[Tags]] = {}
    for title, tags in listed.items():
        containing = {place for tag in tags for place in get_place_ancestors(tag)}
        story_places[title] = [tag for tag in tags if tag not in containing]
    return story_places


def _page_order(page: str) -> tuple[int, str]:
    return (int(page), "") if page.isdigit() else (-1, page)


def _set_place_ancestor_titles() -> None:
    """Give each place the stories, and their pages, of the places within it.

    A story is tagged with the most specific place only. One in the Everglades is in
    Florida and in the USA too, so each of those lists it. A place that tags pages of
    its own in a story keeps them; otherwise it offers the pages of the places within it.
    """
    tagged = {tag: tuple(BARKS_TAGGED_TITLES.get(tag, ())) for tag in BARKS_PLACE_PARENTS}
    own_pages = frozenset(BARKS_TAGGED_PAGES)
    for tag, titles in tagged.items():
        for place in get_place_ancestors(tag):
            if not isinstance(place, Tags):
                continue
            BARKS_TAGGED_TITLES[place] = sorted({*BARKS_TAGGED_TITLES.get(place, ()), *titles})
            for title in titles:
                if (tag, title) in own_pages and (place, title) not in own_pages:
                    pages = {
                        *BARKS_TAGGED_PAGES.get((place, title), ()),
                        *BARKS_TAGGED_PAGES[(tag, title)],
                    }
                    BARKS_TAGGED_PAGES[(place, title)] = sorted(pages, key=_page_order)


_set_place_ancestor_titles()


def validate_tag_data() -> None:
    """Perform various assertions to ensure the integrity of the tag data.

    Raise AssertionError if any validation fails.
    """
    # Validate BARKS_TAGGED_TITLES keys and values
    for tag, titles_list in BARKS_TAGGED_TITLES.items():
        assert isinstance(tag, Tags), f"Invalid tag key in BARKS_TAGGED_TITLES: {tag}"
        for title in titles_list:
            assert isinstance(
                title,
                Titles,
            ), f"Invalid title '{title}' for tag '{tag.value}' in BARKS_TAGGED_TITLES"

    # Validate BARKS_TAGGED_PAGES
    for (tag, title), pages in BARKS_TAGGED_PAGES.items():
        assert isinstance(tag, Tags), f"Invalid tag key in BARKS_TAGGED_PAGES: {tag}"
        assert isinstance(title, Titles), f"Invalid title key in BARKS_TAGGED_PAGES: {title}"
        assert tag in BARKS_TAGGED_TITLES, (
            f"Tag '{tag.value}' in BARKS_TAGGED_PAGES is not in BARKS_TAGGED_TITLES."
        )
        assert title in BARKS_TAGGED_TITLES[tag], (
            f"Title '{title.value}' for tag '{tag.value}' in BARKS_TAGGED_PAGES "
            f"is not listed under that tag in BARKS_TAGGED_TITLES."
        )
        for page in pages:
            assert isinstance(
                page,
                str,
            ), f"Page '{page}' for ({tag.value}, {title.value}) must be a string."

    # Validate BARKS_TAG_CATEGORIES
    for category, tags_or_groups_list in BARKS_TAG_CATEGORIES.items():
        assert isinstance(category, TagCategories), f"Invalid category key: {category}"
        for item in tags_or_groups_list:
            assert isinstance(
                item,
                (Tags, TagGroups),
            ), f"Invalid item '{item}' in category '{category.value}'. Must be Tags or TagGroups."

    # Validate BARKS_TAG_GROUPS
    for group, tags_list in BARKS_TAG_GROUPS.items():
        assert isinstance(group, TagGroups), f"Invalid group key: {group}"
        for tag_item in tags_list:
            assert isinstance(tag_item, (Tags, TagGroups)), (
                f"Invalid tag '{tag_item}' in group '{group.value}'. Must be Tags or TagGroups."
            )

    _validate_places()
    _validate_firsts_tags()
    _validate_gyro_tags()
    _validate_little_helper_tags()
    _validate_splash_tags()
    _validate_chronological_order()
    _validate_unique_titles()
    _validate_uncle_scrooge_tags()
    _validate_place_parents()
    _validate_place_captions()
    _validate_place_positions()
    _validate_place_story_positions()
    _validate_one_off_letters()
    _validate_heard_only()
    _validate_role_names()


# The words a character's name may start with that it is not filed under: Mr. Faraway files
# under F, as an index would.
_FILING_TITLES = frozenset(
    {
        "Auntie", "Baron", "Captain", "Chief", "Colonel", "Commodore", "Cousin", "Doctor",
        "Don", "Dr.", "Farmer", "General", "Governor", "Grandma", "Grandpa", "King", "Lady",
        "Lord", "Madame", "Manager", "Mayor", "Miss", "Monsieur", "Mr.", "Mrs.", "Ms.",
        "Prince", "Princess", "Professor", "Queen", "Senator", "Senorita", "Sir",
    }
)  # fmt: skip
_FILING_PARTICLES = frozenset({"de", "del", "la", "le", "van", "von"})


def get_filing_name(name: str) -> str:
    """Return a character's name as it is filed: without a title, or a particle after it.

    Args:
        name: The name as lettered, such as "Mr. Faraway" or "Baron de Sleezy".

    Returns:
        The name to file it under, such as "Faraway" or "Sleezy". The last word always
        stays, so a name of one word files as itself.

    """
    words = name.split()
    while len(words) > 1 and words[0] in _FILING_TITLES:
        words = words[1:]
    while len(words) > 1 and words[0] in _FILING_PARTICLES:
        words = words[1:]
    return " ".join(words)


def _filing_key(tag: Tags) -> tuple[str, str]:
    return get_filing_name(tag.value).lower(), tag.value


def _validate_one_off_letters() -> None:
    """One-off Characters is its letter groups, each its names in its letters, in order.

    And each is in one story: a character in two or more is a Secondary Character.
    """
    groups = list(ONE_OFF_CHARACTER_LETTERS)
    assert BARKS_TAG_GROUPS[TagGroups.ONE_OFF_CHARACTERS] == groups, (
        "One-off Characters must list its letter groups, in order, and nothing else."
    )
    for group, (first, last) in ONE_OFF_CHARACTER_LETTERS.items():
        tags = [tag for tag in BARKS_TAG_GROUPS[group] if isinstance(tag, Tags)]
        assert tags == BARKS_TAG_GROUPS[group], f"'{group.value}' lists a group."
        for tag in tags:
            name = get_filing_name(tag.value).lower()
            where = f"'{tag.value}' files under '{name}', not in '{group.value}'."
            assert first <= name[: len(first)], where
            assert name[: len(last)] <= last, where
            assert len(BARKS_TAGGED_TITLES[tag]) == 1, (
                f"'{tag.value}' is in more than one story: a Secondary Character."
            )
        assert tags == sorted(tags, key=_filing_key), f"'{group.value}' is not in filing order."


def _validate_heard_only() -> None:
    """Each heard-only story is a character's, and one the character's tag lists."""
    characters = get_all_tags_in_tag_category(TagCategories.CHARACTERS)
    for tag, title in BARKS_HEARD_ONLY:
        assert tag in characters, f"'{tag.value}' is heard only, but is no character."
        assert title in BARKS_TAGGED_TITLES[tag], (
            f"'{tag.value}' is heard only in '{title.name}', which the tag does not list."
        )


def _validate_role_names() -> None:
    """Each role is a character's, in a story its tag lists, by a name no tag goes by."""
    characters = get_all_tags_in_tag_category(TagCategories.CHARACTERS)
    names = set(BARKS_TAG_ALIASES) | set(BARKS_TAG_GROUPS_ALIASES)
    for (tag, title), name in BARKS_ROLE_NAMES.items():
        assert tag in characters, f"'{name}' is a role of '{tag.value}', which is no character."
        assert title in BARKS_TAGGED_TITLES[tag], (
            f"'{name}' is '{tag.value}' in '{title.name}', which the tag does not list."
        )
        assert name == name.strip() != "", f"A role of '{tag.value}' is blank or padded."
        assert name.lower() not in names, f"The role '{name}' is a tag's name already."
    assert len(BARKS_ROLE_ALIASES) == len(BARKS_ROLE_NAMES), "Two roles share a name."


def _validate_places() -> None:
    places_groups = {
        TagGroups.AFRICA,
        TagGroups.AUSTRALASIA,
        TagGroups.ASIA,
        TagGroups.EUROPE,
        TagGroups.OFF_THE_EARTH,
        TagGroups.OTHER_PLACES,
        TagGroups.NORTH_AMERICA,
        TagGroups.SOUTH_AMERICA,
    }

    places_tags = set()
    for group in places_groups:
        places_tags.update(get_all_tags_in_tag_group(group))

    symmetric_diff = places_tags ^ get_all_tags_in_tag_category(TagCategories.PLACES)
    assert len(symmetric_diff) == 0, f"Non-empty diff: '{symmetric_diff}'"


def _validate_place_parents() -> None:
    """Every place tag is within one place, and its continent's group lists it."""
    places = get_all_tags_in_tag_category(TagCategories.PLACES)
    unplaced = sorted(tag.name for tag in places ^ set(BARKS_PLACE_PARENTS))
    assert not unplaced, f"Place tags and BARKS_PLACE_PARENTS differ: {unplaced}"

    for tag in BARKS_PLACE_PARENTS:
        continent = get_place_ancestors(tag)[-1]
        assert isinstance(continent, TagGroups)  # the walk up only stops at a group
        assert tag in BARKS_TAG_GROUPS[continent], (
            f"Place '{tag.value}' is within '{continent.value}' but that group does not list it."
        )


def _validate_place_captions() -> None:
    """Check each caption is for a place and a story the place lists."""
    for (tag, title), caption in BARKS_PLACE_CAPTIONS.items():
        assert tag in BARKS_PLACE_PARENTS, f"Caption '{caption}' is for '{tag.value}': not a place."
        assert title in BARKS_TAGGED_TITLES.get(tag, ()), (
            f"Caption '{caption}' is for '{title.name}', which '{tag.value}' does not list."
        )
        assert caption == caption.strip() != "", f"Caption for '{tag.value}' is blank or padded."


_MAX_LATITUDE = 90
_MAX_LONGITUDE = 180


def _is_on_the_globe(position: tuple[float, float]) -> bool:
    latitude, longitude = position
    return abs(latitude) <= _MAX_LATITUDE and abs(longitude) <= _MAX_LONGITUDE


def _validate_place_positions() -> None:
    """Check each story's own place has a spot on the atlas, or is left off it on purpose."""
    for tag, position in BARKS_PLACE_POSITIONS.items():
        assert tag in BARKS_PLACE_PARENTS, f"'{tag.value}' has a spot on the atlas: not a place."
        assert _is_on_the_globe(position), f"The spot of '{tag.value}' is not on the globe."
    for tag in BARKS_PLACES_OFF_THE_ATLAS:
        assert tag in BARKS_PLACE_PARENTS, f"'{tag.value}' is left off the atlas: not a place."
        assert tag not in BARKS_PLACE_POSITIONS, f"'{tag.value}' is both on the atlas and off it."
    for tag in BARKS_PLACES_OFF_THE_EARTH:
        assert tag in BARKS_PLACE_PARENTS, f"'{tag.value}' is off the Earth: not a place."
        assert tag not in BARKS_PLACE_POSITIONS, f"'{tag.value}' is both on the Earth and off it."

    for title, tags in get_story_places().items():
        for tag in tags:
            assert (
                tag in BARKS_PLACE_POSITIONS
                or tag in BARKS_PLACES_OFF_THE_ATLAS
                or tag in BARKS_PLACES_OFF_THE_EARTH
                or (tag, title) in BARKS_PLACE_STORY_POSITIONS
            ), f"'{tag.value}' has no spot on the atlas, and '{title.name}' is set there."


def _validate_place_story_positions() -> None:
    """Check each story's spot is in a place of its own, on the atlas, and has a label."""
    story_places = get_story_places()
    for (tag, title), position in BARKS_PLACE_STORY_POSITIONS.items():
        spot = f"The spot of '{title.name}' in '{tag.value}'"
        assert tag in story_places.get(title, ()), f"{spot} is not in a place of its own."
        assert tag not in BARKS_PLACES_OFF_THE_ATLAS, f"{spot} is in a place left off the atlas."
        assert tag not in BARKS_PLACES_OFF_THE_EARTH, f"{spot} is in a place off the Earth."
        assert (tag, title) in BARKS_PLACE_CAPTIONS, f"{spot} has no caption to label it."
        assert _is_on_the_globe(position), f"{spot} is not on the globe."


def get_sorted_tagged_titles(tag: Tags) -> list[Titles]:
    """Retrieve a sorted list of unique titles associated with a specific tag.

    Return an empty list if the tag is not found or has no titles.
    """
    if tag not in BARKS_TAGGED_TITLES:
        return []
    return sorted(set(BARKS_TAGGED_TITLES[tag]))  # Ensure uniqueness and sort


def get_tag_titles(tag: Tags) -> set[Titles]:
    """Retrieve a set of titles associated with a specific tag."""
    if tag not in BARKS_TAGGED_TITLES:
        return set()
    return set(BARKS_TAGGED_TITLES[tag])


def _get_tag_categories_titles() -> dict[TagCategories, list[Titles]]:
    """Get a dictionary mapping each TagCategory to a sorted list of unique
    titles associated with the tags/groups in that category.
    """
    tag_categories_titles: dict[TagCategories, list[Titles]] = {}
    for category, items_list in BARKS_TAG_CATEGORIES.items():
        tag_categories_titles[category] = sorted(_get_titles_for_tags_or_groups(items_list))
    return tag_categories_titles


def _get_tag_groups_titles() -> dict[TagGroups, list[Titles]]:
    """Get a dictionary mapping each TagGroup to a sorted list of unique
    titles associated with the tags/groups in that tag group.
    """
    tag_groups_titles: dict[TagGroups, list[Titles]] = {}
    for tag_group, items_list in BARKS_TAG_GROUPS.items():
        tag_groups_titles[tag_group] = sorted(_get_titles_for_tags_or_groups(items_list))
    return tag_groups_titles


def _get_titles_for_tags_or_groups(items_list: Sequence[Tags | TagGroups]) -> set[Titles]:
    """Recursively collect all unique titles for a list that may contain individual
    Tags or TagGroups.
    """
    all_tags = set()
    for tag_or_group in items_list:
        if isinstance(tag_or_group, Tags):
            all_tags.add(tag_or_group)
        else:
            all_tags.update(get_all_tags_in_tag_group(tag_or_group))

    collected_titles: set[Titles] = set()
    for tag in all_tags:
        if tag in BARKS_TAGGED_TITLES:
            collected_titles.update(BARKS_TAGGED_TITLES[tag])

    return collected_titles


def get_all_tags_in_tag_category(tag_category: TagCategories) -> set[Tags]:
    """Recursively collect all unique tags for a tag category."""
    tags = set()
    for tag_or_group in BARKS_TAG_CATEGORIES[tag_category]:
        if isinstance(tag_or_group, Tags):
            tags.add(tag_or_group)
        else:
            assert isinstance(tag_or_group, TagGroups)
            tags.update(get_all_tags_in_tag_group(tag_or_group))

    return tags


def get_all_tags_in_tag_group(tag_group: TagGroups) -> set[Tags]:
    """Recursively collect all unique tags for a tag group."""
    tags = set()
    for tag_or_group in BARKS_TAG_GROUPS[tag_group]:
        if isinstance(tag_or_group, Tags):
            tags.add(tag_or_group)
        else:
            tags.update(get_all_tags_in_tag_group(tag_or_group))

    return tags


BARKS_TAG_CATEGORIES_TITLES: dict[TagCategories, list[Titles]] = _get_tag_categories_titles()
BARKS_TAG_GROUPS_TITLES: dict[TagGroups, list[Titles]] = _get_tag_groups_titles()

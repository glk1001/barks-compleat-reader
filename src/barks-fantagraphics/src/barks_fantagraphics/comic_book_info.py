# ruff: noqa: E501, FBT003

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from comic_utils.comic_consts import DEC, JAN, PanelPath

from .barks_covers import BARKS_COVERS, get_cover_collection_pages, get_cover_title
from .barks_titles import (
    ENUM_TO_STR_TITLE,
    GYRO_GEARLOOSE,
    NUM_TITLES,
    STR_TITLE_TO_ENUM,
    US_1_FC_ISSUE_NUM,
    US_2_FC_ISSUE_NUM,
    US_3_FC_ISSUE_NUM,
    Titles,
)
from .comic_issues import (
    ISSUE_NAME,
    ISSUE_NAME_WRAPPED,
    SHORT_ISSUE_NAME,
    Issues,
    get_shortest_issue_name,
)
from .comics_consts import PageType
from .comics_utils import get_safe_file_title
from .page_classes import OriginalPage, get_collection_pages


@dataclass(frozen=True, slots=True)
class ComicBookInfo:
    """A title's publication facts: its issue, the issue's date, and when Barks submitted it."""

    title: Titles
    is_barks_title: bool
    issue_name: Issues
    issue_number: int
    issue_month: int
    issue_year: int
    submitted_day: int
    submitted_month: int
    submitted_year: int

    @property
    def chronological_number(self) -> int:
        """The title's place in `Titles` order, counted from 1."""
        return self.title + 1

    def get_title_str(self) -> str:
        """Return the title as written: "Lost in the Andes!"."""
        return ENUM_TO_STR_TITLE[self.title]

    def get_issue_name(self) -> str:
        """Return the full name of the title's series: "Four Color"."""
        return ISSUE_NAME[self.issue_name]

    def get_short_issue_title(self) -> str:
        """Return the issue in short: "FC 223", "WDCS 31"."""
        short_issue_name = SHORT_ISSUE_NAME[self.issue_name]
        return f"{short_issue_name} {self.issue_number}"

    def get_shortest_issue_title(self) -> str:
        """Return the issue as briefly as it is written: "CS 100" where the short form is WDCS."""
        return f"{get_shortest_issue_name(self.issue_name)} {self.issue_number}"

    def get_title_from_issue_name(self) -> str:
        """Return the issue as a title for a story with none of its own: "Four Color #223".

        A few stories are better known by another issue than the one recorded
        (`USEFUL_TITLES`): the first Uncle Scrooge issues came out as Four Color numbers.
        """
        if self.title in USEFUL_TITLES:
            return USEFUL_TITLES[self.title]

        return f"{self.get_issue_name()} #{self.issue_number}"

    def get_formatted_title_from_issue_name(self) -> str:
        """Return the issue as it is lettered on a title page, over several lines.

        A series name that wraps takes the number on its last line after a "#"
        ("Uncle" over "Scrooge #4"). Any other has the number alone on the next line
        ("Comics and Stories" over "31"): the Comics and Stories title page draws the name as a
        masthead and takes what follows it as the number.
        """
        if self.issue_name in ISSUE_NAME_WRAPPED:
            issue_name_str = ISSUE_NAME_WRAPPED[self.issue_name] + " #"
        else:
            issue_name_str = self.get_issue_name() + "\n"

        return f"{issue_name_str}{self.issue_number}"

    def get_display_title(self) -> str:
        """Return the title as shown: in brackets if Barks did not name it himself."""
        return self.get_title_str() if self.is_barks_title else f"({self.get_title_str()})"

    @staticmethod
    def get_title_str_from_display_title(display_title: str) -> str:
        """Return the canonical title a display title shows.

        A title Barks did not name is shown in one pair of parentheses, and only that
        pair goes: a title of his own can hold parentheses of its own, as "Maple Sugar
        Time (How Sweet It Is!)" does, and is shown as it is.
        """
        if display_title in STR_TITLE_TO_ENUM:
            return display_title
        if display_title.startswith("(") and display_title.endswith(")"):
            return display_title[1:-1]
        return display_title


# fmt: off
BARKS_TITLE_INFO: list[ComicBookInfo] = [
    ComicBookInfo(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, True, Issues.FC, 9, 10, 1942, 21, 5, 1942),
    ComicBookInfo(Titles.VICTORY_GARDEN_THE, False, Issues.CS, 31, 4, 1943, 23, 11, 1942),
    ComicBookInfo(Titles.RABBITS_FOOT_THE, False, Issues.CS, 32, 5, 1943, 23, 12, 1942),
    ComicBookInfo(Titles.LIFEGUARD_DAZE, False, Issues.CS, 33, 6, 1943, 29, 1, 1943),
    ComicBookInfo(Titles.GOOD_DEEDS, False, Issues.CS, 34, 7, 1943, 24, 2, 1943),
    ComicBookInfo(Titles.LIMBER_W_GUEST_RANCH_THE, False, Issues.CS, 35, 8, 1943, 17, 3, 1943),
    ComicBookInfo(Titles.MIGHTY_TRAPPER_THE, True, Issues.CS, 36, 9, 1943, 20, 4, 1943),
    ComicBookInfo(Titles.DONALD_DUCK_AND_THE_MUMMYS_RING, True, Issues.FC, 29, 9, 1943, 10, 5, 1943),
    ComicBookInfo(Titles.HARD_LOSER_THE, True, Issues.FC, 29, 9, 1943, 10, 5, 1943),
    ComicBookInfo(Titles.TOO_MANY_PETS, True, Issues.FC, 29, 9, 1943, 29, 5, 1943),
    ComicBookInfo(Titles.GOOD_NEIGHBORS, True, Issues.CS, 38, 11, 1943, 22, 6, 1943),
    ComicBookInfo(Titles.SALESMAN_DONALD, True, Issues.CS, 39, 12, 1943, 23, 7, 1943),
    ComicBookInfo(Titles.SNOW_FUN, True, Issues.CS, 40, 1, 1944, 28, 8, 1943),
    ComicBookInfo(Titles.DUCK_IN_THE_IRON_PANTS_THE, True, Issues.CS, 41, 2, 1944, 22, 9, 1943),
    ComicBookInfo(Titles.KITE_WEATHER, True, Issues.CS, 42, 3, 1944, 20, 10, 1943),
    ComicBookInfo(Titles.THREE_DIRTY_LITTLE_DUCKS, True, Issues.CS, 43, 4, 1944, 27, 11, 1943),
    ComicBookInfo(Titles.MAD_CHEMIST_THE, True, Issues.CS, 44, 5, 1944, 30, 12, 1943),
    ComicBookInfo(Titles.RIVAL_BOATMEN, True, Issues.CS, 45, 6, 1944, 19, 1, 1944),
    ComicBookInfo(Titles.CAMERA_CRAZY, True, Issues.CS, 46, 7, 1944, 29, 2, 1944),
    ComicBookInfo(Titles.FARRAGUT_THE_FALCON, False, Issues.CS, 47, 8, 1944, 1, 4, 1944),
    ComicBookInfo(Titles.PURLOINED_PUTTY_THE, False, Issues.CS, 48, 9, 1944, 26, 4, 1944),
    ComicBookInfo(Titles.HIGH_WIRE_DAREDEVILS, False, Issues.CS, 49, 10, 1944, 26, 5, 1944),
    ComicBookInfo(Titles.TEN_CENTS_WORTH_OF_TROUBLE, False, Issues.CS, 50, 11, 1944, 22, 6, 1944),
    ComicBookInfo(Titles.DONALDS_BAY_LOT, False, Issues.CS, 51, 12, 1944, 27, 7, 1944),
    ComicBookInfo(Titles.FROZEN_GOLD, True, Issues.FC, 62, 1, 1945, 9, 8, 1944),
    ComicBookInfo(Titles.THIEVERY_AFOOT, False, Issues.CS, 52, 1, 1945, 26, 8, 1944),
    ComicBookInfo(Titles.MYSTERY_OF_THE_SWAMP, True, Issues.FC, 62, 1, 1945, 23, 9, 1944),
    ComicBookInfo(Titles.TRAMP_STEAMER_THE, False, Issues.CS, 53, 2, 1945, 6, 10, 1944),
    ComicBookInfo(Titles.LONG_RACE_TO_PUMPKINBURG_THE, False, Issues.CS, 54, 3, 1945, 27, 10, 1944),
    ComicBookInfo(Titles.WEBFOOTED_WRANGLER, False, Issues.CS, 55, 4, 1945, 1, 12, 1944),
    ComicBookInfo(Titles.ICEBOX_ROBBER_THE, False, Issues.CS, 56, 5, 1945, 3, 1, 1945),
    ComicBookInfo(Titles.PECKING_ORDER, False, Issues.CS, 57, 6, 1945, 2, 2, 1945),
    ComicBookInfo(Titles.TAMING_THE_RAPIDS, False, Issues.CS, 58, 7, 1945, 9, 3, 1945),
    ComicBookInfo(Titles.DAYS_AT_THE_LAZY_K, False, Issues.CS, 59, 8, 1945, 3, 4, 1945),
    ComicBookInfo(Titles.RIDDLE_OF_THE_RED_HAT_THE, True, Issues.FC, 79, 8, 1945, 27, 4, 1945),
    ComicBookInfo(Titles.EYES_IN_THE_DARK, False, Issues.CS, 60, 9, 1945, 12, 5, 1945),
    ComicBookInfo(Titles.THUG_BUSTERS, False, Issues.CS, 61, 10, 1945, 31, 5, 1945),
    ComicBookInfo(Titles.GREAT_SKI_RACE_THE, False, Issues.CS, 62, 11, 1945, 27, 6, 1945),
    ComicBookInfo(Titles.FIREBUG_THE, True, Issues.FC, 108, 4, 1946, 19, 7, 1945),
    ComicBookInfo(Titles.TEN_DOLLAR_DITHER, False, Issues.CS, 63, 12, 1945, 2, 8, 1945),
    ComicBookInfo(Titles.DONALD_DUCKS_BEST_CHRISTMAS, True, Issues.FG, 45, 12, 1945, 31, 8, 1945),
    ComicBookInfo(Titles.SILENT_NIGHT, False, Issues.CS, 64, 1, 1946, 31, 8, 1945),
    ComicBookInfo(Titles.DONALD_TAMES_HIS_TEMPER, False, Issues.CS, 64, 1, 1946, 19, 9, 1945),
    ComicBookInfo(Titles.SINGAPORE_JOE, False, Issues.CS, 65, 2, 1946, 4, 10, 1945),
    ComicBookInfo(Titles.MASTER_ICE_FISHER, False, Issues.CS, 66, 3, 1946, 27, 10, 1945),
    ComicBookInfo(Titles.JET_RESCUE, False, Issues.CS, 67, 4, 1946, 23, 11, 1945),
    ComicBookInfo(Titles.DONALDS_MONSTER_KITE, False, Issues.CS, 68, 5, 1946, 4, 1, 1946),
    ComicBookInfo(Titles.TERROR_OF_THE_RIVER_THE, True, Issues.FC, 108, 4, 1946, 25, 1, 1946),
    ComicBookInfo(Titles.SEALS_ARE_SO_SMART, True, Issues.FC, 108, 4, 1946, 25, 1, 1946),
    ComicBookInfo(Titles.BICEPS_BLUES, False, Issues.CS, 69, 6, 1946, 1, 2, 1946),
    ComicBookInfo(Titles.SMUGSNORKLE_SQUATTIE_THE, False, Issues.CS, 70, 7, 1946, 28, 2, 1946),
    ComicBookInfo(Titles.SANTAS_STORMY_VISIT, True, Issues.FG, 46, 12, 1946, 8, 3, 1946),
    ComicBookInfo(Titles.SWIMMING_SWINDLERS, False, Issues.CS, 71, 8, 1946, 26, 3, 1946),
    ComicBookInfo(Titles.PLAYIN_HOOKEY, False, Issues.CS, 72, 9, 1946, 25, 4, 1946),
    ComicBookInfo(Titles.GOLD_FINDER_THE, False, Issues.CS, 73, 10, 1946, 27, 5, 1946),
    ComicBookInfo(Titles.BILL_COLLECTORS_THE, False, Issues.CS, 74, 11, 1946, 14, 6, 1946),
    ComicBookInfo(Titles.TURKEY_RAFFLE, False, Issues.CS, 75, 12, 1946, 8, 7, 1946),
    ComicBookInfo(Titles.MAHARAJAH_DONALD, True, Issues.MC, 4, -1, 1947, 13, 8, 1946),
    ComicBookInfo(Titles.CANTANKEROUS_CAT_THE, False, Issues.CS, 76, 1, 1947, 29, 8, 1946),
    ComicBookInfo(Titles.DONALD_DUCKS_ATOM_BOMB, True, Issues.CH, 1, -1, 1947, 9, 9, 1946),
    ComicBookInfo(Titles.GOING_BUGGY, False, Issues.CS, 77, 2, 1947, 25, 9, 1946),
    ComicBookInfo(Titles.PEACEFUL_HILLS_THE, True, Issues.MC, 4, -1, 1947, 4, 10, 1946),
    ComicBookInfo(Titles.JAM_ROBBERS, False, Issues.CS, 78, 3, 1947, 28, 10, 1946),
    ComicBookInfo(Titles.PICNIC_TRICKS, False, Issues.CS, 79, 4, 1947, 18, 11, 1946),
    ComicBookInfo(Titles.VOLCANO_VALLEY, True, Issues.FC, 147, 5, 1947, 9, 12, 1946),
    ComicBookInfo(Titles.IF_THE_HAT_FITS, False, Issues.FC, 147, 5, 1947, 30, 12, 1946),
    ComicBookInfo(Titles.DONALDS_POSY_PATCH, False, Issues.CS, 80, 5, 1947, 10, 1, 1947),
    ComicBookInfo(Titles.DONALD_MINES_HIS_OWN_BUSINESS, False, Issues.CS, 81, 6, 1947, 28, 1, 1947),
    ComicBookInfo(Titles.MAGICAL_MISERY, False, Issues.CS, 82, 7, 1947, 19, 2, 1947),
    ComicBookInfo(Titles.THREE_GOOD_LITTLE_DUCKS, True, Issues.FG, 47, 12, 1947, 28, 2, 1947),
    ComicBookInfo(Titles.VACATION_MISERY, False, Issues.CS, 83, 8, 1947, 19, 3, 1947),
    ComicBookInfo(Titles.ADVENTURE_DOWN_UNDER, True, Issues.FC, 159, 8, 1947, 4, 4, 1947),
    ComicBookInfo(Titles.GHOST_OF_THE_GROTTO_THE, True, Issues.FC, 159, 8, 1947, 15, 4, 1947),
    ComicBookInfo(Titles.WALTZ_KING_THE, False, Issues.CS, 84, 9, 1947, 1, 5, 1947),
    ComicBookInfo(Titles.MASTERS_OF_MELODY_THE, False, Issues.CS, 85, 10, 1947, 5, 5, 1947),
    ComicBookInfo(Titles.FIREMAN_DONALD, False, Issues.CS, 86, 11, 1947, 23, 6, 1947),
    ComicBookInfo(Titles.CHRISTMAS_ON_BEAR_MOUNTAIN, True, Issues.FC, 178, 12, 1947, 22, 7, 1947),
    ComicBookInfo(Titles.FASHION_IN_FLIGHT, False, Issues.FC, 178, 12, 1947, 22, 7, 1947),
    ComicBookInfo(Titles.TURN_FOR_THE_WORSE, False, Issues.FC, 178, 12, 1947, 22, 7, 1947),
    ComicBookInfo(Titles.MACHINE_MIX_UP, False, Issues.FC, 178, 12, 1947, 22, 7, 1947),
    ComicBookInfo(Titles.TERRIBLE_TURKEY_THE, False, Issues.CS, 87, 12, 1947, 31, 7, 1947),
    ComicBookInfo(Titles.WINTERTIME_WAGER, False, Issues.CS, 88, 1, 1948, 15, 8, 1947),
    ComicBookInfo(Titles.WATCHING_THE_WATCHMAN, False, Issues.CS, 89, 2, 1948, 4, 9, 1947),
    ComicBookInfo(Titles.DARKEST_AFRICA, True, Issues.MC, 20, -1, 1948, 26, 9, 1947),
    ComicBookInfo(Titles.WIRED, False, Issues.CS, 90, 3, 1948, 9, 10, 1947),
    ComicBookInfo(Titles.GOING_APE, False, Issues.CS, 91, 4, 1948, 28, 10, 1947),
    ComicBookInfo(Titles.OLD_CASTLES_SECRET_THE, True, Issues.FC, 189, 6, 1948, 3, 12, 1947),
    ComicBookInfo(Titles.SPOIL_THE_ROD, False, Issues.CS, 92, 5, 1948, 30, 12, 1947),
    ComicBookInfo(Titles.BIRD_WATCHING, False, Issues.FC, 189, 6, 1948, 6, 1, 1948),
    ComicBookInfo(Titles.HORSESHOE_LUCK, False, Issues.FC, 189, 6, 1948, 6, 1, 1948),
    ComicBookInfo(Titles.BEAN_TAKEN, False, Issues.FC, 189, 6, 1948, 6, 1, 1948),
    ComicBookInfo(Titles.ROCKET_RACE_TO_THE_MOON, False, Issues.CS, 93, 6, 1948, 16, 1, 1948),
    ComicBookInfo(Titles.DONALD_OF_THE_COAST_GUARD, False, Issues.CS, 94, 7, 1948, 3, 2, 1948),
    ComicBookInfo(Titles.GLADSTONE_RETURNS, False, Issues.CS, 95, 8, 1948, 19, 2, 1948),
    ComicBookInfo(Titles.SHERIFF_OF_BULLET_VALLEY, True, Issues.FC, 199, 10, 1948, 16, 3, 1948),
    ComicBookInfo(Titles.LINKS_HIJINKS, False, Issues.CS, 96, 9, 1948, 25, 3, 1948),
    ComicBookInfo(Titles.SORRY_TO_BE_SAFE, False, Issues.FC, 199, 10, 1948, 22, 4, 1948),
    ComicBookInfo(Titles.BEST_LAID_PLANS, False, Issues.FC, 199, 10, 1948, 22, 4, 1948),
    ComicBookInfo(Titles.GENUINE_ARTICLE_THE, False, Issues.FC, 199, 10, 1948, 22, 4, 1948),
    ComicBookInfo(Titles.PEARLS_OF_WISDOM, False, Issues.CS, 97, 10, 1948, 29, 4, 1948),
    ComicBookInfo(Titles.FOXY_RELATIONS, False, Issues.CS, 98, 11, 1948, 28, 5, 1948),
    ComicBookInfo(Titles.CRAZY_QUIZ_SHOW_THE, False, Issues.CS, 99, 12, 1948, 10, 6, 1948),
    ComicBookInfo(Titles.GOLDEN_CHRISTMAS_TREE_THE, True, Issues.FC, 203, 12, 1948, 30, 6, 1948),
    ComicBookInfo(Titles.TOYLAND, True, Issues.FG, 48, 12, 1948, 8, 7, 1948),
    ComicBookInfo(Titles.JUMPING_TO_CONCLUSIONS, False, Issues.FC, 203, 12, 1948, 22, 7, 1948),
    ComicBookInfo(Titles.TRUE_TEST_THE, False, Issues.FC, 203, 12, 1948, 22, 7, 1948),
    ComicBookInfo(Titles.ORNAMENTS_ON_THE_WAY, False, Issues.FC, 203, 12, 1948, 22, 7, 1948),
    ComicBookInfo(Titles.TRUANT_OFFICER_DONALD, False, Issues.CS, 100, 1, 1949, 29, 7, 1948),
    ComicBookInfo(Titles.DONALD_DUCKS_WORST_NIGHTMARE, False, Issues.CS, 101, 2, 1949, 26, 8, 1948),
    ComicBookInfo(Titles.PIZEN_SPRING_DUDE_RANCH, False, Issues.CS, 102, 3, 1949, 9, 9, 1948),
    ComicBookInfo(Titles.RIVAL_BEACHCOMBERS, False, Issues.CS, 103, 4, 1949, 23, 9, 1948),
    ComicBookInfo(Titles.LOST_IN_THE_ANDES, True, Issues.FC, 223, 4, 1949, 21, 10, 1948),
    ComicBookInfo(Titles.TOO_FIT_TO_FIT, False, Issues.FC, 223, 4, 1949, 24, 11, 1948),
    ComicBookInfo(Titles.TUNNEL_VISION, False, Issues.FC, 223, 4, 1949, 24, 11, 1948),
    ComicBookInfo(Titles.SLEEPY_SITTERS, False, Issues.FC, 223, 4, 1949, 24, 11, 1948),
    ComicBookInfo(Titles.SUNKEN_YACHT_THE, False, Issues.CS, 104, 5, 1949, 24, 11, 1948),
    ComicBookInfo(Titles.RACE_TO_THE_SOUTH_SEAS, True, Issues.MC, 41, -1, 1949, 15, 12, 1948),
    ComicBookInfo(Titles.MANAGING_THE_ECHO_SYSTEM, False, Issues.CS, 105, 6, 1949, 13, 1, 1949),
    ComicBookInfo(Titles.PLENTY_OF_PETS, False, Issues.CS, 106, 7, 1949, 27, 1, 1949),
    ComicBookInfo(Titles.VOODOO_HOODOO, True, Issues.FC, 238, 8, 1949, 3, 3, 1949),
    ComicBookInfo(Titles.SLIPPERY_SHINE, False, Issues.FC, 238, 8, 1949, 17, 3, 1949),
    ComicBookInfo(Titles.FRACTIOUS_FUN, False, Issues.FC, 238, 8, 1949, 17, 3, 1949),
    ComicBookInfo(Titles.KING_SIZE_CONE, False, Issues.FC, 238, 8, 1949, 17, 3, 1949),
    ComicBookInfo(Titles.SUPER_SNOOPER, False, Issues.CS, 107, 8, 1949, 22, 3, 1949),
    ComicBookInfo(Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE, False, Issues.CS, 108, 9, 1949, 14, 4, 1949),
    ComicBookInfo(Titles.DOWSING_DUCKS, False, Issues.CS, 109, 10, 1949, 28, 4, 1949),
    ComicBookInfo(Titles.GOLDILOCKS_GAMBIT_THE, False, Issues.CS, 110, 11, 1949, 12, 5, 1949),
    ComicBookInfo(Titles.LETTER_TO_SANTA, True, Issues.CP, 1, 11, 1949, 1, 6, 1949),
    ComicBookInfo(Titles.LUCK_OF_THE_NORTH, True, Issues.FC, 256, 12, 1949, 29, 6, 1949),
    ComicBookInfo(Titles.NEW_TOYS, True, Issues.FG, 49, 12, 1949, 7, 7, 1949),
    ComicBookInfo(Titles.TOASTY_TOYS, False, Issues.FC, 256, 12, 1949, 21, 7, 1949),
    ComicBookInfo(Titles.NO_PLACE_TO_HIDE, False, Issues.FC, 256, 12, 1949, 21, 7, 1949),
    ComicBookInfo(Titles.TIED_DOWN_TOOLS, False, Issues.FC, 256, 12, 1949, 21, 7, 1949),
    ComicBookInfo(Titles.NO_NOISE_IS_GOOD_NOISE, False, Issues.CP, 1, 11, 1949, 4, 8, 1949),
    ComicBookInfo(Titles.DONALDS_LOVE_LETTERS, False, Issues.CS, 111, 12, 1949, 4, 8, 1949),
    ComicBookInfo(Titles.RIP_VAN_DONALD, False, Issues.CS, 112, 1, 1950, 24, 8, 1949),
    ComicBookInfo(Titles.TRAIL_OF_THE_UNICORN, True, Issues.FC, 263, 2, 1950, 8, 9, 1949),
    ComicBookInfo(Titles.LAND_OF_THE_TOTEM_POLES, True, Issues.FC, 263, 2, 1950, 29, 9, 1949),
    ComicBookInfo(Titles.NOISE_NULLIFIER, False, Issues.FC, 263, 2, 1950, 6, 10, 1949),
    ComicBookInfo(Titles.MATINEE_MADNESS, False, Issues.FC, 263, 2, 1950, 6, 10, 1949),
    ComicBookInfo(Titles.FETCHING_PRICE_A, False, Issues.FC, 263, 2, 1950, 6, 10, 1949),
    ComicBookInfo(Titles.SERUM_TO_CODFISH_COVE, False, Issues.CS, 114, 3, 1950, 13, 10, 1949),
    ComicBookInfo(Titles.WILD_ABOUT_FLOWERS, False, Issues.CS, 117, 6, 1950, 27, 10, 1949),
    ComicBookInfo(Titles.IN_ANCIENT_PERSIA, True, Issues.FC, 275, 5, 1950, 23, 11, 1949),
    ComicBookInfo(Titles.VACATION_TIME, True, Issues.VP, 1, 7, 1950, 5, 1, 1950),
    ComicBookInfo(Titles.DONALDS_GRANDMA_DUCK, True, Issues.VP, 1, 7, 1950, 19, 1, 1950),
    ComicBookInfo(Titles.CAMP_COUNSELOR, True, Issues.VP, 1, 7, 1950, 27, 1, 1950),
    ComicBookInfo(Titles.PIXILATED_PARROT_THE, True, Issues.FC, 282, 7, 1950, 23, 2, 1950),
    ComicBookInfo(Titles.MAGIC_HOURGLASS_THE, True, Issues.FC, 291, 9, 1950, 16, 3, 1950),
    ComicBookInfo(Titles.BIG_TOP_BEDLAM, True, Issues.FC, 300, 11, 1950, 20, 4, 1950),
    ComicBookInfo(Titles.YOU_CANT_GUESS, True, Issues.CP, 2, 11, 1950, 24, 5, 1950),
    ComicBookInfo(Titles.DANGEROUS_DISGUISE, True, Issues.FC, 308, 1, 1951, 29, 6, 1950),
    ComicBookInfo(Titles.NO_SUCH_VARMINT, True, Issues.FC, 318, 3, 1951, 27, 7, 1950),
    ComicBookInfo(Titles.BILLIONS_TO_SNEEZE_AT, False, Issues.CS, 124, 1, 1951, 10, 8, 1950),
    ComicBookInfo(Titles.OPERATION_ST_BERNARD, False, Issues.CS, 125, 2, 1951, 31, 8, 1950),
    ComicBookInfo(Titles.FINANCIAL_FABLE_A, False, Issues.CS, 126, 3, 1951, 14, 9, 1950),
    ComicBookInfo(Titles.APRIL_FOOLERS_THE, False, Issues.CS, 127, 4, 1951, 28, 9, 1950),
    ComicBookInfo(Titles.IN_OLD_CALIFORNIA, True, Issues.FC, 328, 5, 1951, 2, 11, 1950),
    ComicBookInfo(Titles.KNIGHTLY_RIVALS, False, Issues.CS, 128, 5, 1951, 30, 11, 1950),
    ComicBookInfo(Titles.POOL_SHARKS, False, Issues.CS, 129, 6, 1951, 7, 12, 1950),
    ComicBookInfo(Titles.TROUBLE_WITH_DIMES_THE, False, Issues.CS, 130, 7, 1951, 28, 12, 1950),
    ComicBookInfo(Titles.GLADSTONES_LUCK, False, Issues.CS, 131, 8, 1951, 11, 1, 1951),
    ComicBookInfo(Titles.TEN_STAR_GENERALS, False, Issues.CS, 132, 9, 1951, 25, 1, 1951),
    ComicBookInfo(Titles.CHRISTMAS_FOR_SHACKTOWN_A, True, Issues.FC, 367, 1, 1952, 15, 3, 1951),
    ComicBookInfo(Titles.ATTIC_ANTICS, False, Issues.CS, 132, 9, 1951, 29, 3, 1951),
    ComicBookInfo(Titles.TRUANT_NEPHEWS_THE, False, Issues.CS, 133, 10, 1951, 12, 4, 1951),
    ComicBookInfo(Titles.TERROR_OF_THE_BEAGLE_BOYS, False, Issues.CS, 134, 11, 1951, 5, 5, 1951),
    ComicBookInfo(Titles.TREEING_OFF, False, Issues.FC, 367, 1, 1952, 24, 5, 1951),
    ComicBookInfo(Titles.CHRISTMAS_KISS, False, Issues.FC, 367, 1, 1952, 24, 5, 1951),
    ComicBookInfo(Titles.PROJECTING_DESIRES, False, Issues.FC, 367, 1, 1952, 24, 5, 1951),
    ComicBookInfo(Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE, False, Issues.CS, 135, 12, 1951, 31, 5, 1951),
    ComicBookInfo(Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR, False, Issues.CS, 136, 1, 1952, 7, 6, 1951),
    ComicBookInfo(Titles.SCREAMING_COWBOY_THE, False, Issues.CS, 137, 2, 1952, 21, 6, 1951),
    ComicBookInfo(Titles.STATUESQUE_SPENDTHRIFTS, False, Issues.CS, 138, 3, 1952, 12, 7, 1951),
    ComicBookInfo(Titles.ROCKET_WING_SAVES_THE_DAY, False, Issues.CS, 139, 4, 1952, 26, 7, 1951),
    ComicBookInfo(Titles.GLADSTONES_TERRIBLE_SECRET, False, Issues.CS, 140, 5, 1952, 23, 8, 1951),
    ComicBookInfo(Titles.ONLY_A_POOR_OLD_MAN, True, Issues.FC, US_1_FC_ISSUE_NUM, 3, 1952, 27, 9, 1951),
    ComicBookInfo(Titles.OSOGOOD_SILVER_POLISH, False, Issues.FC, US_1_FC_ISSUE_NUM, 3, 1952, 27, 9, 1951),
    ComicBookInfo(Titles.COFFEE_FOR_TWO, False, Issues.FC, US_1_FC_ISSUE_NUM, 3, 1952, 27, 9, 1951),
    ComicBookInfo(Titles.SOUPLINE_EIGHT, False, Issues.FC, US_1_FC_ISSUE_NUM, 3, 1952, 27, 9, 1951),
    ComicBookInfo(Titles.THINK_BOX_BOLLIX_THE, False, Issues.CS, 141, 6, 1952, 18, 10, 1951),
    ComicBookInfo(Titles.GOLDEN_HELMET_THE, True, Issues.FC, 408, 7, 1952, 3, 12, 1951),
    ComicBookInfo(Titles.FULL_SERVICE_WINDOWS, False, Issues.FC, 408, 7, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.RIGGED_UP_ROLLER, False, Issues.FC, 408, 7, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.AWASH_IN_SUCCESS, False, Issues.FC, 408, 7, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.HOUSEBOAT_HOLIDAY, False, Issues.CS, 142, 7, 1952, 10, 1, 1952),
    ComicBookInfo(Titles.GEMSTONE_HUNTERS, False, Issues.CS, 143, 8, 1952, 10, 1, 1952),
    ComicBookInfo(Titles.GILDED_MAN_THE, True, Issues.FC, 422, 9, 1952, 31, 1, 1952),
    ComicBookInfo(Titles.STABLE_PRICES, False, Issues.FC, 422, 9, 1952, 31, 1, 1952),
    ComicBookInfo(Titles.ARMORED_RESCUE, False, Issues.FC, 422, 9, 1952, 31, 1, 1952),
    ComicBookInfo(Titles.CRAFTY_CORNER, False, Issues.FC, 422, 9, 1952, 31, 1, 1952),
    ComicBookInfo(Titles.SPENDING_MONEY, False, Issues.CS, 144, 9, 1952, 21, 2, 1952),
    ComicBookInfo(Titles.HYPNO_GUN_THE, False, Issues.CS, 145, 10, 1952, 6, 3, 1952),
    ComicBookInfo(Titles.TRICK_OR_TREAT, True, Issues.DD, 26, 11, 1952, 31, 3, 1952),
    ComicBookInfo(Titles.PRANK_ABOVE_A, False, Issues.DD, 26, 11, 1952, 10, 4, 1952),
    ComicBookInfo(Titles.FRIGHTFUL_FACE, False, Issues.DD, 26, 11, 1952, 10, 4, 1952),
    ComicBookInfo(Titles.HOBBLIN_GOBLINS, True, Issues.DD, 26, 11, 1952, 8, 5, 1952),
    ComicBookInfo(Titles.OMELET, False, Issues.CS, 146, 11, 1952, 15, 5, 1952),
    ComicBookInfo(Titles.CHARITABLE_CHORE_A, False, Issues.CS, 147, 12, 1952, 29, 5, 1952),
    ComicBookInfo(Titles.TURKEY_WITH_ALL_THE_SCHEMINGS, False, Issues.CS, 148, 1, 1953, 12, 6, 1952),
    ComicBookInfo(Titles.FLIP_DECISION, False, Issues.CS, 149, 2, 1953, 30, 6, 1952),
    ComicBookInfo(Titles.MY_LUCKY_VALENTINE, False, Issues.CS, 150, 3, 1953, 30, 6, 1952),
    ComicBookInfo(Titles.SOMETHIN_FISHY_HERE, True, Issues.FC, US_2_FC_ISSUE_NUM, 3, 1953, 3, 9, 1952),
    ComicBookInfo(Titles.BACK_TO_THE_KLONDIKE, True, Issues.FC, US_2_FC_ISSUE_NUM, 3, 1953, 18, 9, 1952),
    ComicBookInfo(Titles.FARE_DELAY, False, Issues.FC, US_2_FC_ISSUE_NUM, 3, 1953, 16, 10, 1952),
    ComicBookInfo(Titles.MONEY_LADDER_THE, False, Issues.FC, US_2_FC_ISSUE_NUM, 3, 1953, 16, 10, 1952),
    ComicBookInfo(Titles.CHECKER_GAME_THE, False, Issues.FC, US_2_FC_ISSUE_NUM, 3, 1953, 16, 10, 1952),
    ComicBookInfo(Titles.EASTER_ELECTION_THE, False, Issues.CS, 151, 4, 1953, 23, 10, 1952),
    ComicBookInfo(Titles.TALKING_DOG_THE, False, Issues.CS, 152, 5, 1953, 30, 10, 1952),
    ComicBookInfo(Titles.WORM_WEARY, False, Issues.CS, 153, 6, 1953, 27, 11, 1952),
    ComicBookInfo(Titles.MUCH_ADO_ABOUT_QUACKLY_HALL, False, Issues.CS, 154, 7, 1953, 27, 11, 1952),
    ComicBookInfo(Titles.SOME_HEIR_OVER_THE_RAINBOW, False, Issues.CS, 155, 8, 1953, 24, 12, 1952),
    ComicBookInfo(Titles.MASTER_RAINMAKER_THE, False, Issues.CS, 156, 9, 1953, 31, 12, 1952),
    ComicBookInfo(Titles.MONEY_STAIRS_THE, False, Issues.CS, 157, 10, 1953, 15, 1, 1953),
    ComicBookInfo(Titles.HORSERADISH_STORY_THE, False, Issues.FC, US_3_FC_ISSUE_NUM, 9, 1953, 26, 2, 1953),
    ComicBookInfo(Titles.ROUND_MONEY_BIN_THE, False, Issues.FC, US_3_FC_ISSUE_NUM, 9, 1953, 26, 2, 1953),
    ComicBookInfo(Titles.BARBER_COLLEGE, False, Issues.FC, US_3_FC_ISSUE_NUM, 9, 1953, 26, 2, 1953),
    ComicBookInfo(Titles.FOLLOW_THE_RAINBOW, False, Issues.FC, US_3_FC_ISSUE_NUM, 9, 1953, 26, 2, 1953),
    ComicBookInfo(Titles.ITCHING_TO_SHARE, False, Issues.FC, US_3_FC_ISSUE_NUM, 9, 1953, 26, 2, 1953),
    ComicBookInfo(Titles.BEE_BUMBLES, False, Issues.CS, 158, 11, 1953, 26, 3, 1953),
    ComicBookInfo(Titles.WISPY_WILLIE, False, Issues.CS, 159, 12, 1953, 6, 4, 1953),
    ComicBookInfo(Titles.HAMMY_CAMEL_THE, False, Issues.CS, 160, 1, 1954, 23, 4, 1953),
    ComicBookInfo(Titles.FIX_UP_MIX_UP, False, Issues.CS, 161, 2, 1954, 30, 4, 1953),
    ComicBookInfo(Titles.BALLET_EVASIONS, False, Issues.US, 4, 12, 1953, 21, 5, 1953),
    ComicBookInfo(Titles.CHEAPEST_WEIGH_THE, False, Issues.US, 4, 12, 1953, 21, 5, 1953),
    ComicBookInfo(Titles.BUM_STEER, False, Issues.US, 4, 12, 1953, 21, 5, 1953),
    ComicBookInfo(Titles.MENEHUNE_MYSTERY_THE, False, Issues.US, 4, 12, 1953, 28, 5, 1953),
    ComicBookInfo(Titles.TURKEY_TROT_AT_ONE_WHISTLE, False, Issues.CS, 162, 3, 1954, 25, 6, 1953),
    ComicBookInfo(Titles.RAFFLE_REVERSAL, False, Issues.CS, 163, 4, 1954, 2, 7, 1953),
    ComicBookInfo(Titles.SECRET_OF_ATLANTIS_THE, False, Issues.US, 5, 3, 1954, 30, 7, 1953),
    ComicBookInfo(Titles.HOSPITALITY_WEEK, False, Issues.US, 5, 3, 1954, 30, 7, 1953),
    ComicBookInfo(Titles.MCDUCK_TAKES_A_DIVE, False, Issues.US, 5, 3, 1954, 30, 7, 1953),
    ComicBookInfo(Titles.SLIPPERY_SIPPER, False, Issues.US, 5, 3, 1954, 30, 7, 1953),
    ComicBookInfo(Titles.FLOUR_FOLLIES, False, Issues.CS, 164, 5, 1954, 27, 8, 1953),
    ComicBookInfo(Titles.PRICE_OF_FAME_THE, False, Issues.CS, 165, 6, 1954, 27, 8, 1953),
    ComicBookInfo(Titles.MIDGETS_MADNESS, False, Issues.CS, 166, 7, 1954, 17, 9, 1953),
    ComicBookInfo(Titles.SALMON_DERBY, False, Issues.CS, 167, 8, 1954, 1, 10, 1953),
    ComicBookInfo(Titles.TRALLA_LA, False, Issues.US, 6, 6, 1954, 29, 10, 1953),
    ComicBookInfo(Titles.OIL_THE_NEWS, False, Issues.US, 6, 6, 1954, 29, 10, 1953),
    ComicBookInfo(Titles.DIG_IT, False, Issues.US, 6, 6, 1954, 29, 10, 1953),
    ComicBookInfo(Titles.MENTAL_FEE, False, Issues.US, 6, 6, 1954, 29, 10, 1953),
    ComicBookInfo(Titles.OUTFOXED_FOX, False, Issues.US, 6, 6, 1954, 26, 11, 1953),
    ComicBookInfo(Titles.CHELTENHAMS_CHOICE, False, Issues.CS, 168, 9, 1954, 3, 12, 1953),
    ComicBookInfo(Titles.TRAVELLING_TRUANTS, False, Issues.CS, 169, 10, 1954, 7, 1, 1954),
    ComicBookInfo(Titles.RANTS_ABOUT_ANTS, False, Issues.CS, 170, 11, 1954, 7, 1, 1954),
    ComicBookInfo(Titles.SEVEN_CITIES_OF_CIBOLA_THE, False, Issues.US, 7, 9, 1954, 28, 1, 1954),
    ComicBookInfo(Titles.MILLION_DOLLAR_PIGEON, False, Issues.US, 7, 9, 1954, 25, 2, 1954),
    ComicBookInfo(Titles.TEMPER_TAMPERING, False, Issues.US, 7, 9, 1954, 25, 2, 1954),
    ComicBookInfo(Titles.WRONG_NUMBER, False, Issues.US, 7, 9, 1954, 25, 2, 1954),
    ComicBookInfo(Titles.DINER_DILEMMA, False, Issues.US, 7, 9, 1954, 25, 2, 1954),
    ComicBookInfo(Titles.TOO_SAFE_SAFE, False, Issues.CS, 171, 12, 1954, 4, 3, 1954),
    ComicBookInfo(Titles.SEARCH_FOR_THE_CUSPIDORIA, False, Issues.CS, 172, 1, 1955, 18, 3, 1954),
    ComicBookInfo(Titles.NEW_YEARS_REVOLUTIONS, False, Issues.CS, 173, 2, 1955, 25, 3, 1954),
    ComicBookInfo(Titles.ICEBOAT_TO_BEAVER_ISLAND, False, Issues.CS, 174, 3, 1955, 22, 4, 1954),
    ComicBookInfo(Titles.MYSTERIOUS_STONE_RAY_THE, False, Issues.US, 8, 12, 1954, 20, 5, 1954),
    ComicBookInfo(Titles.CAMPAIGN_OF_NOTE_A, False, Issues.US, 8, 12, 1954, 10, 6, 1954),
    ComicBookInfo(Titles.CASH_ON_THE_BRAIN, False, Issues.US, 8, 12, 1954, 10, 6, 1954),
    ComicBookInfo(Titles.CLASSY_TAXI, False, Issues.US, 8, 12, 1954, 10, 6, 1954),
    ComicBookInfo(Titles.BLANKET_INVESTMENT, False, Issues.US, 8, 12, 1954, 10, 6, 1954),
    ComicBookInfo(Titles.DAFFY_TAFFY_PULL_THE, False, Issues.CS, 175, 4, 1955, 17, 6, 1954),
    ComicBookInfo(Titles.TUCKERED_TIGER_THE, True, Issues.US, 9, 3, 1955, 24, 6, 1954),
    ComicBookInfo(Titles.DONALD_DUCK_TELLS_ABOUT_KITES, True, Issues.KI, 2, 11, 1954, 8, 7, 1954),
    ComicBookInfo(Titles.LEMMING_WITH_THE_LOCKET_THE, True, Issues.US, 9, 3, 1955, 15, 7, 1954),
    ComicBookInfo(Titles.EASY_MOWING, False, Issues.US, 9, 3, 1955, 22, 7, 1954),
    ComicBookInfo(Titles.SKI_LIFT_LETDOWN, False, Issues.US, 9, 3, 1955, 22, 7, 1954),
    ComicBookInfo(Titles.CAST_OF_THOUSANDS, False, Issues.US, 9, 3, 1955, 22, 7, 1954),
    ComicBookInfo(Titles.GHOST_SHERIFF_OF_LAST_GASP_THE, False, Issues.CS, 176, 5, 1955, 22, 7, 1954),
    ComicBookInfo(Titles.DESCENT_INTERVAL_A, False, Issues.CS, 177, 6, 1955, 29, 7, 1954),
    ComicBookInfo(Titles.SECRET_OF_HONDORICA, True, Issues.DD, 46, 3, 1956, 30, 9, 1954),
    ComicBookInfo(Titles.DOGCATCHER_DUCK, False, Issues.DD, 45, 1, 1956, 7, 10, 1954),
    ComicBookInfo(Titles.COURTSIDE_HEATING, False, Issues.DD, 45, 1, 1956, 14, 10, 1954),
    ComicBookInfo(Titles.POWER_PLOWING, False, Issues.DD, 45, 1, 1956, 14, 10, 1954),
    ComicBookInfo(Titles.REMEMBER_THIS, False, Issues.DD, 45, 1, 1956, 14, 10, 1954),
    ComicBookInfo(Titles.FABULOUS_PHILOSOPHERS_STONE_THE, True, Issues.US, 10, 6, 1955, 28, 10, 1954),
    ComicBookInfo(Titles.HEIRLOOM_WATCH, True, Issues.US, 10, 6, 1955, 11, 11, 1954),
    ComicBookInfo(Titles.DONALDS_RAUCOUS_ROLE, False, Issues.CS, 178, 7, 1955, 26, 11, 1954),
    ComicBookInfo(Titles.GOOD_CANOES_AND_BAD_CANOES, False, Issues.CS, 179, 8, 1955, 26, 11, 1954),
    ComicBookInfo(Titles.DEEP_DECISION, False, Issues.US, 10, 6, 1955, 9, 12, 1954),
    ComicBookInfo(Titles.SMASH_SUCCESS, False, Issues.US, 10, 6, 1955, 9, 12, 1954),
    ComicBookInfo(Titles.TROUBLE_INDEMNITY, False, Issues.CS, 180, 9, 1955, 6, 1, 1955),
    ComicBookInfo(Titles.CHICKADEE_CHALLENGE_THE, False, Issues.CS, 181, 10, 1955, 6, 1, 1955),
    ComicBookInfo(Titles.UNORTHODOX_OX_THE, False, Issues.CS, 182, 11, 1955, 6, 1, 1955),
    ComicBookInfo(Titles.GREAT_STEAMBOAT_RACE_THE, True, Issues.US, 11, 9, 1955, 3, 2, 1955),
    ComicBookInfo(Titles.LUNCHEON_LAMENT, False, Issues.US, 14, 6, 1956, 24, 2, 1955),
    ComicBookInfo(Titles.COME_AS_YOU_ARE, False, Issues.US, 11, 9, 1955, 24, 2, 1955),
    ComicBookInfo(Titles.ROUNDABOUT_HANDOUT, False, Issues.US, 11, 9, 1955, 24, 2, 1955),
    ComicBookInfo(Titles.RICHES_RICHES_EVERYWHERE, True, Issues.US, 11, 9, 1955, 10, 3, 1955),
    ComicBookInfo(Titles.CUSTARD_GUN_THE, False, Issues.CS, 183, 12, 1955, 17, 3, 1955),
    ComicBookInfo(Titles.THREE_UN_DUCKS, False, Issues.CS, 184, 1, 1956, 31, 3, 1955),
    ComicBookInfo(Titles.SECRET_RESOLUTIONS, False, Issues.CS, 185, 2, 1956, 21, 4, 1955),
    ComicBookInfo(Titles.ICE_TAXIS_THE, False, Issues.CS, 186, 3, 1956, 21, 4, 1955),
    ComicBookInfo(Titles.SEARCHING_FOR_A_SUCCESSOR, False, Issues.CS, 187, 4, 1956, 28, 4, 1955),
    ComicBookInfo(Titles.OLYMPIC_HOPEFUL_THE, False, Issues.CS, 188, 5, 1956, 28, 4, 1955),
    ComicBookInfo(Titles.GOLDEN_FLEECING_THE, True, Issues.US, 12, 12, 1955, 2, 6, 1955),
    ComicBookInfo(Titles.WATT_AN_OCCASION, False, Issues.US, 12, 12, 1955, 2, 6, 1955),
    ComicBookInfo(Titles.DOUGHNUT_DARE, False, Issues.US, 12, 12, 1955, 2, 6, 1955),
    ComicBookInfo(Titles.SWEAT_DEAL_A, False, Issues.US, 12, 12, 1955, 2, 6, 1955),
    ComicBookInfo(Titles.GOPHER_GOOF_UPS, False, Issues.CS, 189, 6, 1956, 30, 6, 1955),
    ComicBookInfo(Titles.IN_THE_SWIM, False, Issues.CS, 190, 7, 1956, 14, 7, 1955),
    ComicBookInfo(Titles.LAND_BENEATH_THE_GROUND, True, Issues.US, 13, 3, 1956, 18, 8, 1955),
    ComicBookInfo(Titles.TRAPPED_LIGHTNING, False, Issues.US, 13, 3, 1956, 1, 9, 1955),
    ComicBookInfo(Titles.ART_OF_SECURITY_THE, False, Issues.US, 13, 3, 1956, 1, 9, 1955),
    ComicBookInfo(Titles.FASHION_FORECAST, False, Issues.US, 13, 3, 1956, 1, 9, 1955),
    ComicBookInfo(Titles.MUSH, False, Issues.US, 13, 3, 1956, 1, 9, 1955),
    ComicBookInfo(Titles.CAMPING_CONFUSION, False, Issues.CS, 191, 8, 1956, 1, 9, 1955),
    ComicBookInfo(Titles.MASTER_THE, False, Issues.CS, 192, 9, 1956, 22, 9, 1955),
    ComicBookInfo(Titles.WHALE_OF_A_STORY_A, False, Issues.CS, 193, 10, 1956, 29, 9, 1955),
    ComicBookInfo(Titles.SMOKE_WRITER_IN_THE_SKY, False, Issues.CS, 194, 11, 1956, 29, 9, 1955),
    ComicBookInfo(Titles.INVENTOR_OF_ANYTHING, True, Issues.US, 14, 6, 1956, 1, 10, 1955),
    ComicBookInfo(Titles.LOST_CROWN_OF_GENGHIS_KHAN_THE, True, Issues.US, 14, 6, 1956, 3, 11, 1955),
    ComicBookInfo(Titles.FAULTY_FORTUNE, False, Issues.US, 14, 6, 1956, 17, 11, 1955),
    ComicBookInfo(Titles.RUNAWAY_TRAIN_THE, False, Issues.CS, 195, 12, 1956, 23, 11, 1955),
    ComicBookInfo(Titles.GOLD_RUSH, False, Issues.US, 14, 6, 1956, 8, 12, 1955),
    ComicBookInfo(Titles.FIREFLIES_ARE_FREE, False, Issues.US, 14, 6, 1956, 8, 12, 1955),
    ComicBookInfo(Titles.EARLY_TO_BUILD, False, Issues.US, 17, 3, 1957, 8, 12, 1955),
    ComicBookInfo(Titles.STATUES_OF_LIMITATIONS, False, Issues.CS, 196, 1, 1957, 22, 12, 1955),
    ComicBookInfo(Titles.BORDERLINE_HERO, False, Issues.CS, 197, 2, 1957, 5, 1, 1956),
    ComicBookInfo(Titles.SECOND_RICHEST_DUCK_THE, True, Issues.US, 15, 9, 1956, 2, 2, 1956),
    ComicBookInfo(Titles.MIGRATING_MILLIONS, False, Issues.US, 15, 9, 1956, 9, 2, 1956),
    ComicBookInfo(Titles.CAT_BOX_THE, False, Issues.US, 15, 9, 1956, 9, 2, 1956),
    ComicBookInfo(Titles.CHINA_SHOP_SHAKEUP, False, Issues.US, 17, 3, 1957, 23, 2, 1956),
    ComicBookInfo(Titles.BUFFO_OR_BUST, False, Issues.US, 15, 9, 1956, 23, 2, 1956),
    ComicBookInfo(Titles.POUND_FOR_SOUND, False, Issues.US, 15, 9, 1956, 23, 2, 1956),
    ComicBookInfo(Titles.FERTILE_ASSETS, False, Issues.US, 16, 12, 1956, 23, 2, 1956),
    ComicBookInfo(Titles.GRANDMAS_PRESENT, True, Issues.CP, 8, 12, 1956, 1, 3, 1956),
    ComicBookInfo(Titles.KNIGHT_IN_SHINING_ARMOR, False, Issues.CS, 198, 3, 1957, 15, 3, 1956),
    ComicBookInfo(Titles.FEARSOME_FLOWERS, False, Issues.CS, 214, 7, 1958, 15, 3, 1956),
    ComicBookInfo(Titles.DONALDS_PET_SERVICE, False, Issues.CS, 200, 5, 1957, 5, 4, 1956),
    ComicBookInfo(Titles.BACK_TO_LONG_AGO, True, Issues.US, 16, 12, 1956, 26, 4, 1956),
    ComicBookInfo(Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, False, Issues.US, 16, 12, 1956, 17, 5, 1956),
    ComicBookInfo(Titles.FORECASTING_FOLLIES, False, Issues.US, 16, 12, 1956, 17, 5, 1956),
    ComicBookInfo(Titles.BACKYARD_BONANZA, False, Issues.US, 16, 12, 1956, 24, 5, 1956),
    ComicBookInfo(Titles.ALL_SEASON_HAT, False, Issues.DD, 51, 1, 1957, 24, 5, 1956),
    ComicBookInfo(Titles.EYES_HAVE_IT_THE, False, Issues.US, 17, 3, 1957, 24, 5, 1956),
    ComicBookInfo(Titles.RELATIVE_REACTION, False, Issues.US, 18, 6, 1957, 24, 5, 1956),
    ComicBookInfo(Titles.SECRET_BOOK_THE, False, Issues.US, 31, 9, 1960, 24, 5, 1956),
    ComicBookInfo(Titles.TREE_TRICK, False, Issues.US, 33, 3, 1961, 24, 5, 1956),
    ComicBookInfo(Titles.FISHING_MYSTERY, False, Issues.US, 17, 3, 1957, 24, 5, 1956),
    ComicBookInfo(Titles.IN_KAKIMAW_COUNTRY, False, Issues.CS, 202, 7, 1957, 31, 5, 1956),
    ComicBookInfo(Titles.LOST_PEG_LEG_MINE_THE, True, Issues.DD, 52, 3, 1957, 14, 6, 1956),
    ComicBookInfo(Titles.LOSING_FACE, False, Issues.CS, 204, 9, 1957, 21, 6, 1956),
    ComicBookInfo(Titles.DAY_DUCKBURG_GOT_DYED_THE, False, Issues.CS, 201, 6, 1957, 5, 7, 1956),
    ComicBookInfo(Titles.PICNIC, True, Issues.VP, 8, 7, 1957, 12, 7, 1956),
    ComicBookInfo(Titles.COLD_BARGAIN_A, True, Issues.US, 17, 3, 1957, 2, 8, 1956),
    ComicBookInfo(Titles.GYROS_IMAGINATION_INVENTION, False, Issues.CS, 199, 4, 1957, 20, 9, 1956),
    ComicBookInfo(Titles.RED_APPLE_SAP, False, Issues.CS, 205, 10, 1957, 25, 9, 1956),
    ComicBookInfo(Titles.SURE_FIRE_GOLD_FINDER_THE, False, Issues.US, 18, 6, 1957, 11, 10, 1956),
    ComicBookInfo(Titles.SPECIAL_DELIVERY, False, Issues.CS, 203, 8, 1957, 11, 10, 1956),
    ComicBookInfo(Titles.CODE_OF_DUCKBURG_THE, False, Issues.CS, 208, 1, 1958, 18, 10, 1956),
    ComicBookInfo(Titles.LAND_OF_THE_PYGMY_INDIANS, True, Issues.US, 18, 6, 1957, 15, 11, 1956),
    ComicBookInfo(Titles.NET_WORTH, False, Issues.US, 18, 6, 1957, 15, 11, 1956),
    ComicBookInfo(Titles.FORBIDDEN_VALLEY, True, Issues.DD, 54, 7, 1957, 13, 12, 1956),
    ComicBookInfo(Titles.FANTASTIC_RIVER_RACE_THE, False, Issues.USGTD, 1, 8, 1957, 10, 1, 1957),
    ComicBookInfo(Titles.SAGMORE_SPRINGS_HOTEL, False, Issues.CS, 206, 11, 1957, 17, 1, 1957),
    ComicBookInfo(Titles.TENDERFOOT_TRAP_THE, False, Issues.CS, 207, 12, 1957, 17, 1, 1957),
    ComicBookInfo(Titles.MINES_OF_KING_SOLOMON_THE, True, Issues.US, 19, 9, 1957, 15, 2, 1957),
    ComicBookInfo(Titles.GYRO_BUILDS_A_BETTER_HOUSE, False, Issues.US, 19, 9, 1957, 28, 2, 1957),
    ComicBookInfo(Titles.HISTORY_TOSSED, False, Issues.US, 19, 9, 1957, 28, 2, 1957),
    ComicBookInfo(Titles.BLACK_PEARLS_OF_TABU_YAMA_THE, False, Issues.CID, 1, 10, 1957, 14, 3, 1957),
    ComicBookInfo(Titles.AUGUST_ACCIDENT, True, Issues.MMA, 1, 12, 1957, 21, 3, 1957),
    ComicBookInfo(Titles.SEPTEMBER_SCRIMMAGE, True, Issues.MMA, 1, 12, 1957, 21, 3, 1957),
    ComicBookInfo(Titles.WISHING_STONE_ISLAND, False, Issues.CS, 211, 4, 1958, 18, 4, 1957),
    ComicBookInfo(Titles.ROCKET_RACE_AROUND_THE_WORLD, False, Issues.CS, 212, 5, 1958, 18, 4, 1957),
    ComicBookInfo(Titles.ROSCOE_THE_ROBOT, False, Issues.US, 20, 12, 1957, 25, 4, 1957),
    ComicBookInfo(Titles.CITY_OF_GOLDEN_ROOFS, True, Issues.US, 20, 12, 1957, 23, 5, 1957),
    ComicBookInfo(Titles.DOGGED_DETERMINATION, False, Issues.US, 21, 3, 1958, 6, 6, 1957),
    ComicBookInfo(Titles.FORGOTTEN_PRECAUTION, False, Issues.US, 21, 3, 1958, 6, 6, 1957),
    ComicBookInfo(Titles.BIG_BOBBER_THE, False, Issues.US, 33, 3, 1961, 6, 6, 1957),
    ComicBookInfo(Titles.WINDFALL_OF_THE_MIND, False, Issues.US, 21, 3, 1958, 6, 6, 1957),
    ComicBookInfo(Titles.GETTING_THOR, False, Issues.US, 21, 3, 1958, 20, 6, 1957),
    ComicBookInfo(Titles.TITANIC_ANTS_THE, True, Issues.DD, 60, 7, 1958, 20, 6, 1957),
    ComicBookInfo(Titles.RESCUE_ENHANCEMENT, False, Issues.US, 20, 12, 1957, 25, 7, 1957),
    ComicBookInfo(Titles.PERSISTENT_POSTMAN_THE, False, Issues.CS, 209, 2, 1958, 25, 7, 1957),
    ComicBookInfo(Titles.HALF_BAKED_BAKER_THE, False, Issues.CS, 210, 3, 1958, 25, 7, 1957),
    ComicBookInfo(Titles.DODGING_MISS_DAISY, False, Issues.CS, 213, 6, 1958, 25, 7, 1957),
    ComicBookInfo(Titles.MONEY_WELL_THE, True, Issues.US, 21, 3, 1958, 22, 8, 1957),
    ComicBookInfo(Titles.MILKMAN_THE, False, Issues.CS, 215, 8, 1958, 19, 9, 1957),
    ComicBookInfo(Titles.MOCKING_BIRD_RIDGE, False, Issues.CS, 215, 8, 1958, 19, 9, 1957),
    ComicBookInfo(Titles.OLD_FROGGIE_CATAPULT, False, Issues.CS, 216, 9, 1958, 3, 10, 1957),
    ComicBookInfo(Titles.DRAMATIC_DONALD, False, Issues.CS, 217, 10, 1958, 24, 10, 1957),
    ComicBookInfo(Titles.GOING_TO_PIECES, False, Issues.US, 22, 6, 1958, 31, 10, 1957),
    ComicBookInfo(Titles.HIGH_RIDER, False, Issues.US, 22, 6, 1958, 31, 10, 1957),
    ComicBookInfo(Titles.THAT_SINKING_FEELING, False, Issues.US, 22, 6, 1958, 31, 10, 1957),
    ComicBookInfo(Titles.WATER_SKI_RACE, True, Issues.DD, 60, 7, 1958, 31, 10, 1957),
    ComicBookInfo(Titles.BALMY_SWAMI_THE, False, Issues.US, 31, 9, 1960, 31, 10, 1957),
    ComicBookInfo(Titles.WINDY_STORY_THE, False, Issues.US, 37, 3, 1962, 31, 10, 1957),
    ComicBookInfo(Titles.ALL_CHOKED_UP, False, Issues.US, 23, 9, 1958, 31, 10, 1957),
    ComicBookInfo(Titles.GOLDEN_RIVER_THE, True, Issues.US, 22, 6, 1958, 21, 11, 1957),
    ComicBookInfo(Titles.MOOLA_ON_THE_MOVE, False, Issues.US, 23, 9, 1958, 5, 12, 1957),
    ComicBookInfo(Titles.THUMBS_UP, False, Issues.US, 33, 3, 1961, 5, 12, 1957),
    ComicBookInfo(Titles.KNOW_IT_ALL_MACHINE_THE, False, Issues.US, 22, 6, 1958, 12, 12, 1957),
    ComicBookInfo(Titles.STRANGE_SHIPWRECKS_THE, True, Issues.US, 23, 9, 1958, 31, 12, 1957),
    ComicBookInfo(Titles.FABULOUS_TYCOON_THE, True, Issues.US, 23, 9, 1958, 9, 1, 1958),
    ComicBookInfo(Titles.GYRO_GOES_FOR_A_DIP, False, Issues.US, 23, 9, 1958, 9, 1, 1958),
    ComicBookInfo(Titles.BILL_WIND, False, Issues.US, 25, 3, 1959, 10, 1, 1958),
    ComicBookInfo(Titles.TWENTY_FOUR_CARAT_MOON_THE, True, Issues.US, 24, 12, 1958, 20, 1, 1958),
    ComicBookInfo(Titles.HOUSE_ON_CYCLONE_HILL_THE, False, Issues.US, 24, 12, 1958, 20, 1, 1958),
    ComicBookInfo(Titles.FORBIDIUM_MONEY_BIN_THE, False, Issues.DIBP, 1, 10, 1958, 4, 2, 1958),
    ComicBookInfo(Titles.NOBLE_PORPOISES, False, Issues.CS, 218, 11, 1958, 14, 2, 1958),
    ComicBookInfo(Titles.MAGIC_INK_THE, True, Issues.US, 24, 12, 1958, 17, 2, 1958),
    ComicBookInfo(Titles.SLEEPIES_THE, False, Issues.DD, 81, 1, 1962, 17, 2, 1958),
    ComicBookInfo(Titles.TRACKING_SANDY, False, Issues.CS, 221, 2, 1959, 5, 3, 1958),
    ComicBookInfo(Titles.LITTLEST_CHICKEN_THIEF_THE, False, Issues.CS, 219, 12, 1958, 12, 3, 1958),
    ComicBookInfo(Titles.BEACHCOMBERS_PICNIC_THE, False, Issues.CS, 224, 5, 1959, 19, 3, 1958),
    ComicBookInfo(Titles.LIGHTS_OUT, False, Issues.US, 23, 9, 1958, 25, 3, 1958),
    ComicBookInfo(Titles.CHRISTMAS_IN_DUCKBURG, True, Issues.CP, 9, 12, 1958, 6, 4, 1958),
    ComicBookInfo(Titles.ROCKET_ROASTED_CHRISTMAS_TURKEY, False, Issues.CS, 220, 1, 1959, 14, 4, 1958),
    ComicBookInfo(Titles.MASTER_MOVER_THE, False, Issues.CS, 222, 3, 1959, 14, 4, 1958),
    ComicBookInfo(Titles.SPRING_FEVER, False, Issues.CS, 223, 4, 1959, 18, 4, 1958),
    ComicBookInfo(Titles.FLYING_DUTCHMAN_THE, True, Issues.US, 25, 3, 1959, 20, 4, 1958),
    ComicBookInfo(Titles.PYRAMID_SCHEME, False, Issues.US, 25, 3, 1959, 9, 6, 1958),
    ComicBookInfo(Titles.WISHING_WELL_THE, False, Issues.US, 25, 3, 1959, 9, 6, 1958),
    ComicBookInfo(Titles.RETURN_TO_PIZEN_BLUFF, False, Issues.US, 26, 6, 1959, 16, 6, 1958),
    ComicBookInfo(Titles.KRANKENSTEIN_GYRO, True, Issues.US, 26, 6, 1959, 16, 6, 1958),
    ComicBookInfo(Titles.MONEY_CHAMP_THE, True, Issues.US, 27, 9, 1959, 12, 7, 1958),
    ComicBookInfo(Titles.HIS_HANDY_ANDY, True, Issues.US, 27, 9, 1959, 12, 7, 1958),
    ComicBookInfo(Titles.FIREFLY_TRACKER_THE, True, Issues.US, 27, 9, 1959, 15, 7, 1958),
    ComicBookInfo(Titles.PRIZE_OF_PIZARRO_THE, True, Issues.US, 26, 6, 1959, 11, 8, 1958),
    ComicBookInfo(Titles.LOVELORN_FIREMAN_THE, False, Issues.CS, 225, 6, 1959, 15, 8, 1958),
    ComicBookInfo(Titles.IMMOVABLE_MISER, False, Issues.US, 25, 3, 1959, 9, 9, 1958),
    ComicBookInfo(Titles.KITTY_GO_ROUND, False, Issues.US, 25, 3, 1959, 9, 9, 1958),
    ComicBookInfo(Titles.POOR_LOSER, False, Issues.DD, 79, 9, 1961, 9, 9, 1958),
    ComicBookInfo(Titles.FLOATING_ISLAND_THE, False, Issues.CS, 226, 7, 1959, 16, 9, 1958),
    ComicBookInfo(Titles.CRAWLS_FOR_CASH, False, Issues.US, 27, 9, 1959, 1, 10, 1958),
    ComicBookInfo(Titles.BLACK_FOREST_RESCUE_THE, False, Issues.CS, 227, 8, 1959, 10, 10, 1958),
    ComicBookInfo(Titles.GOOD_DEEDS_THE, True, Issues.CS, 229, 10, 1959, 15, 10, 1958),
    ComicBookInfo(Titles.BLACK_WEDNESDAY, True, Issues.CS, 230, 11, 1959, 30, 10, 1958),
    ComicBookInfo(Titles.WATCHFUL_PARENTS_THE, False, Issues.CS, 228, 9, 1959, 10, 11, 1958),
    ComicBookInfo(Titles.WAX_MUSEUM_THE, True, Issues.CS, 231, 12, 1959, 17, 11, 1958),
    ComicBookInfo(Titles.PAUL_BUNYAN_MACHINE_THE, True, Issues.US, 28, 12, 1959, 15, 12, 1958),
    ComicBookInfo(Titles.PIED_PIPER_OF_DUCKBURG_THE, True, Issues.USA, 21, 5, 1990, 1, 1, 1959),  # Unfinished story no submission date
    ComicBookInfo(Titles.PIED_PIPER_OF_DUCKBURG, True, Issues.ANDERS, 47, 11, 2007, 1, 1, 1959),  # Unfinished story no submission date
    ComicBookInfo(Titles.FUN_WHATS_THAT, True, Issues.SF, 2, 8, 1959, 8, 1, 1959),
    ComicBookInfo(Titles.WITCHING_STICK_THE, True, Issues.US, 28, 12, 1959, 16, 1, 1959),
    ComicBookInfo(Titles.INVENTORS_CONTEST_THE, True, Issues.US, 28, 12, 1959, 16, 1, 1959),
    ComicBookInfo(Titles.JUNGLE_HI_JINKS, True, Issues.SF, 2, 8, 1959, 30, 1, 1959),
    ComicBookInfo(Titles.MASTERING_THE_MATTERHORN, True, Issues.FC, 1025, 8, 1959, 14, 2, 1959),
    ComicBookInfo(Titles.ON_THE_DREAM_PLANET, True, Issues.FC, 1025, 8, 1959, 14, 2, 1959),
    ComicBookInfo(Titles.TRAIL_TYCOON, True, Issues.FC, 1025, 8, 1959, 14, 2, 1959),
    ComicBookInfo(Titles.FLYING_FARMHAND_THE, True, Issues.FC, 1010, 7, 1959, 6, 3, 1959),
    ComicBookInfo(Titles.HONEY_OF_A_HEN_A, True, Issues.FC, 1010, 7, 1959, 6, 3, 1959),
    ComicBookInfo(Titles.WEATHER_WATCHERS_THE, True, Issues.FC, 1010, 7, 1959, 6, 3, 1959),
    ComicBookInfo(Titles.SHEEPISH_COWBOYS_THE, True, Issues.FC, 1010, 7, 1959, 6, 3, 1959),
    ComicBookInfo(Titles.GAB_MUFFER_THE, True, Issues.FC, 1047, 11, 1959, 18, 3, 1959),
    ComicBookInfo(Titles.BIRD_CAMERA_THE, True, Issues.FC, 1047, 11, 1959, 18, 3, 1959),
    ComicBookInfo(Titles.ODD_ORDER_THE, True, Issues.FC, 1047, 11, 1959, 18, 3, 1959),
    ComicBookInfo(Titles.STUBBORN_STORK_THE, True, Issues.FC, 1047, 11, 1959, 14, 4, 1959),
    ComicBookInfo(Titles.MILKTIME_MELODIES, True, Issues.FC, 1047, 11, 1959, 14, 4, 1959),
    ComicBookInfo(Titles.LOST_RABBIT_FOOT_THE, True, Issues.FC, 1047, 11, 1959, 14, 4, 1959),
    ComicBookInfo(Titles.OODLES_OF_OOMPH, True, Issues.US, 29, 3, 1960, 20, 4, 1959),
    ComicBookInfo(Titles.DAISYS_DAZED_DAYS, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.LIBRARIAN_THE, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.DOUBLE_DATE_THE, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.TV_BABYSITTER_THE, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.BEAUTY_QUEEN_THE, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.TIGHT_SHOES, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.FRAMED_MIRROR_THE, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.NEW_GIRL_THE, True, Issues.FC, 1055, 11, 1959, 14, 5, 1959),
    ComicBookInfo(Titles.MASTER_GLASSER_THE, True, Issues.DD, 68, 11, 1959, 20, 5, 1959),
    ComicBookInfo(Titles.MONEY_HAT_THE, True, Issues.US, 28, 12, 1959, 20, 5, 1959),
    ComicBookInfo(Titles.CHRISTMAS_CHA_CHA_THE, True, Issues.CP, 26, 12, 1959, 26, 5, 1959),
    ComicBookInfo(Titles.DONALDS_PARTY, True, Issues.FC, 1055, 11, 1959, 29, 5, 1959),
    ComicBookInfo(Titles.ISLAND_IN_THE_SKY, True, Issues.US, 29, 3, 1960, 15, 6, 1959),
    ComicBookInfo(Titles.UNDER_THE_POLAR_ICE, True, Issues.CS, 232, 1, 1960, 11, 7, 1959),
    ComicBookInfo(Titles.HOUND_OF_THE_WHISKERVILLES, True, Issues.US, 29, 3, 1960, 11, 7, 1959),
    ComicBookInfo(Titles.TOUCHE_TOUPEE, True, Issues.FC, 1073, 1, 1960, 15, 7, 1959),
    ComicBookInfo(Titles.FREE_SKI_SPREE, True, Issues.FC, 1073, 1, 1960, 15, 7, 1959),
    ComicBookInfo(Titles.MOPPING_UP, True, Issues.FC, 1073, 1, 1960, 28, 7, 1959),
    ComicBookInfo(Titles.SNOW_CHASER_THE, True, Issues.FC, 1073, 1, 1960, 28, 7, 1959),
    ComicBookInfo(Titles.KNIGHTS_OF_THE_FLYING_SLEDS, True, Issues.CS, 233, 2, 1960, 12, 8, 1959),
    ComicBookInfo(Titles.RIDING_THE_PONY_EXPRESS, True, Issues.CS, 234, 3, 1960, 17, 8, 1959),
    ComicBookInfo(Titles.CAVE_OF_THE_WINDS, True, Issues.FC, 1095, 4, 1960, 12, 9, 1959),
    ComicBookInfo(Titles.MADBALL_PITCHER_THE, True, Issues.FC, 1095, 4, 1960, 12, 9, 1959),
    ComicBookInfo(Titles.MIXED_UP_MIXER, True, Issues.FC, 1095, 4, 1960, 16, 9, 1959),
    ComicBookInfo(Titles.WANT_TO_BUY_AN_ISLAND, True, Issues.CS, 235, 4, 1960, 28, 9, 1959),
    ComicBookInfo(Titles.FROGGY_FARMER, True, Issues.CS, 236, 5, 1960, 14, 10, 1959),
    ComicBookInfo(Titles.CALL_OF_THE_WILD_THE, True, Issues.FC, 1095, 4, 1960, 19, 10, 1959),
    ComicBookInfo(Titles.TALE_OF_THE_TAPE, True, Issues.FC, 1095, 4, 1960, 19, 10, 1959),
    ComicBookInfo(Titles.HIS_SHINING_HOUR, True, Issues.FC, 1095, 4, 1960, 19, 10, 1959),
    ComicBookInfo(Titles.BEAR_TAMER_THE, True, Issues.FC, 1095, 4, 1960, 29, 10, 1959),
    ComicBookInfo(Titles.PIPELINE_TO_DANGER, True, Issues.US, 30, 6, 1960, 13, 11, 1959),
    ComicBookInfo(Titles.YOICKS_THE_FOX, True, Issues.US, 30, 6, 1960, 9, 12, 1959),
    ComicBookInfo(Titles.WAR_PAINT, True, Issues.US, 30, 6, 1960, 9, 12, 1959),
    ComicBookInfo(Titles.DOG_SITTER_THE, True, Issues.CS, 238, 7, 1960, 7, 1, 1960),
    ComicBookInfo(Titles.MYSTERY_OF_THE_LOCH, True, Issues.CS, 237, 6, 1960, 15, 1, 1960),
    ComicBookInfo(Titles.VILLAGE_BLACKSMITH_THE, True, Issues.CS, 239, 8, 1960, 15, 1, 1960),
    ComicBookInfo(Titles.FRAIDY_FALCON_THE, True, Issues.CS, 240, 9, 1960, 15, 1, 1960),
    ComicBookInfo(Titles.ROCKS_TO_RICHES, True, Issues.CS, 241, 10, 1960, 28, 1, 1960),
    ComicBookInfo(Titles.ALL_AT_SEA, True, Issues.US, 31, 9, 1960, 12, 2, 1960),
    ComicBookInfo(Titles.FISHY_WARDEN, True, Issues.US, 31, 9, 1960, 16, 2, 1960),
    ComicBookInfo(Titles.TWO_WAY_LUCK, True, Issues.US, 31, 9, 1960, 26, 2, 1960),
    ComicBookInfo(Titles.BALLOONATICS, True, Issues.CS, 242, 11, 1960, 11, 3, 1960),
    ComicBookInfo(Titles.TURKEY_TROUBLE, True, Issues.CS, 243, 12, 1960, 11, 4, 1960),
    ComicBookInfo(Titles.MISSILE_FIZZLE, True, Issues.CS, 244, 1, 1961, 11, 4, 1960),
    ComicBookInfo(Titles.SITTING_HIGH, True, Issues.CS, 245, 2, 1961, 18, 4, 1960),
    ComicBookInfo(Titles.THATS_NO_FABLE, True, Issues.US, 32, 12, 1960, 12, 5, 1960),
    ComicBookInfo(Titles.CLOTHES_MAKE_THE_DUCK, True, Issues.US, 32, 12, 1960, 17, 5, 1960),
    ComicBookInfo(Titles.STICKY_SITUATION_A,True, Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.RING_LEADER_ROUNDUP, True,Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.TOO_MUCH_HELP, True,Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.RULING_THE_ROOST, True,Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.DARINGLY_DIFFERENT, True,Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.SMALL_FRYERS, True, Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.FALSE_FLATTERY, True, Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.FRIENDLY_ENEMY, True, Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.UNDERCOVER_GIRL, True, Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.INVENTIVE_GENTLEMAN_THE, True, Issues.FC, 1150, 12, 1960, 6, 6, 1960),
    ComicBookInfo(Titles.THAT_SMALL_FEELING, True, Issues.US, 32, 12, 1960, 13, 6, 1960),
    ComicBookInfo(Titles.MADCAP_MARINER_THE, True, Issues.CS, 247, 4, 1961, 11, 7, 1960),
    ComicBookInfo(Titles.TERRIBLE_TOURIST, True, Issues.CS, 248, 5, 1961, 11, 7, 1960),
    ComicBookInfo(Titles.THRIFT_GIFT_A, True, Issues.US, 32, 12, 1960, 18, 7, 1960),
    ComicBookInfo(Titles.LOST_FRONTIER, True, Issues.CS, 246, 3, 1961, 18, 7, 1960),
    ComicBookInfo(Titles.WHOLE_HERD_OF_HELP_THE, True, Issues.FC, 1161, 1, 1961, 8, 8, 1960),
    ComicBookInfo(Titles.DAY_THE_FARM_STOOD_STILL_THE, True, Issues.FC, 1161, 1, 1961, 8, 8, 1960),
    ComicBookInfo(Titles.TRAINING_FARM_FUSS_THE, True, Issues.FC, 1161, 1, 1961, 8, 8, 1960),
    ComicBookInfo(Titles.REVERSED_RESCUE_THE, True, Issues.FC, 1161, 1, 1961, 8, 8, 1960),
    ComicBookInfo(Titles.YOU_CANT_WIN, True, Issues.US, 33, 3, 1961, 15, 8, 1960),
    ComicBookInfo(Titles.BILLIONS_IN_THE_HOLE, True, Issues.US, 33, 3, 1961, 3, 9, 1960),
    ComicBookInfo(Titles.BONGO_ON_THE_CONGO, True, Issues.US, 33, 3, 1961, 12, 9, 1960),
    ComicBookInfo(Titles.MONSTERVILLE, True, Issues.FC, 1184, 6, 1961, 12, 10, 1960),
    ComicBookInfo(Titles.CUBE_THE, True, Issues.FC, 1184, 6, 1961, 12, 10, 1960),
    ComicBookInfo(Titles.MIGHTY_BUT_MISERABLE, True, Issues.FC, 1184, 6, 1961, 12, 10, 1960),
    ComicBookInfo(Titles.BRAIN_STRAIN, True, Issues.FC, 1184, 6, 1961, 12, 10, 1960),
    ComicBookInfo(Titles.NOSE_KNOWS_THE, True, Issues.FC, 1184, 6, 1961, 31, 10, 1960),
    ComicBookInfo(Titles.OLD_TIMER_THE, True, Issues.FC, 1184, 6, 1961, 31, 10, 1960),
    ComicBookInfo(Titles.MECHANIZED_MESS, True, Issues.FC, 1184, 6, 1961, 31, 10, 1960),
    ComicBookInfo(Titles.STRANGER_THAN_FICTION, True, Issues.CS, 249, 6, 1961, 31, 10, 1960),
    ComicBookInfo(Titles.BOXED_IN, True, Issues.CS, 250, 7, 1961, 12, 11, 1960),
    ComicBookInfo(Titles.CHUGWAGON_DERBY, True, Issues.US, 34, 6, 1961, 16, 11, 1960),
    ComicBookInfo(Titles.MYTHTIC_MYSTERY, True, Issues.US, 34, 6, 1961, 10, 12, 1960),
    ComicBookInfo(Titles.WILY_RIVAL, True, Issues.US, 34, 6, 1961, 10, 12, 1960),
    ComicBookInfo(Titles.DUCK_LUCK, True, Issues.CS, 251, 8, 1961, 28, 12, 1960),
    ComicBookInfo(Titles.MR_PRIVATE_EYE, True, Issues.CS, 252, 9, 1961, 10, 1, 1961),
    ComicBookInfo(Titles.HOUND_HOUNDER, True, Issues.CS, 253, 10, 1961, 16, 1, 1961),
    ComicBookInfo(Titles.GOLDEN_NUGGET_BOAT_THE, True, Issues.US, 35, 9, 1961, 16, 2, 1961),
    ComicBookInfo(Titles.FAST_AWAY_CASTAWAY, True, Issues.US, 35, 9, 1961, 24, 2, 1961),
    ComicBookInfo(Titles.GIFT_LION, True, Issues.US, 35, 9, 1961, 24, 2, 1961),
    ComicBookInfo(Titles.JET_WITCH, True, Issues.CS, 254, 11, 1961, 13, 3, 1961),
    ComicBookInfo(Titles.BOAT_BUSTER, True, Issues.CS, 255, 12, 1961, 20, 3, 1961),
    ComicBookInfo(Titles.MIDAS_TOUCH_THE, True, Issues.US, 36, 12, 1961, 17, 4, 1961),
    ComicBookInfo(Titles.MONEY_BAG_GOAT, True, Issues.US, 36, 12, 1961, 3, 5, 1961),
    ComicBookInfo(Titles.DUCKBURGS_DAY_OF_PERIL, True, Issues.US, 36, 12, 1961, 3, 5, 1961),
    ComicBookInfo(Titles.NORTHEASTER_ON_CAPE_QUACK, True, Issues.CS, 256, 1, 1962, 17, 5, 1961),
    ComicBookInfo(Titles.MOVIE_MAD, True, Issues.CS, 257, 2, 1962, 5, 6, 1961),
    ComicBookInfo(Titles.TEN_CENT_VALENTINE, True, Issues.CS, 258, 3, 1962, 14, 6, 1961),
    ComicBookInfo(Titles.BUFFALOED_BY_BUFFALOES, True, Issues.FC, 1267, 11, 1961, 19, 6, 1961),
    ComicBookInfo(Titles.CAVE_OF_ALI_BABA, True, Issues.US, 37, 3, 1962, 7, 7, 1961),
    ComicBookInfo(Titles.DEEP_DOWN_DOINGS, True, Issues.US, 37, 3, 1962, 13, 7, 1961),
    ComicBookInfo(Titles.GREAT_POP_UP_THE, True, Issues.US, 37, 3, 1962, 22, 8, 1961),
    ComicBookInfo(Titles.JUNGLE_BUNGLE, True, Issues.CS, 259, 4, 1962, 14, 9, 1961),
    ComicBookInfo(Titles.MERRY_FERRY, True, Issues.CS, 260, 5, 1962, 19, 9, 1961),
    ComicBookInfo(Titles.UNSAFE_SAFE_THE, True, Issues.US, 38, 6, 1962, 11, 10, 1961),
    ComicBookInfo(Titles.MUCH_LUCK_MCDUCK, True, Issues.US, 38, 6, 1962, 16, 10, 1961),
    ComicBookInfo(Titles.UNCLE_SCROOGE___MONKEY_BUSINESS, False, Issues.US, 38, 6, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.COLLECTION_DAY, True, Issues.US, 38, 6, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.SEEING_IS_BELIEVING, True, Issues.US, 38, 6, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.PLAYMATES, True, Issues.US, 38, 6, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.RAGS_TO_RICHES, True, Issues.CS, 262, 7, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.ART_APPRECIATION, True, Issues.US, 39, 9, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.FLOWERS_ARE_FLOWERS, True, Issues.US, 54, 12, 1964, 1, 11, 1961),
    ComicBookInfo(Titles.MADCAP_INVENTORS, True, Issues.US, 38, 6, 1962, 3, 11, 1961),
    ComicBookInfo(Titles.MEDALING_AROUND, True, Issues.CS, 261, 6, 1962, 16, 11, 1961),
    ComicBookInfo(Titles.WAY_OUT_YONDER, True, Issues.CS, 262, 7, 1962, 5, 12, 1961),
    ComicBookInfo(Titles.CANDY_KID_THE, True, Issues.CS, 263, 8, 1962, 13, 12, 1961),
    ComicBookInfo(Titles.SPICY_TALE_A, True, Issues.US, 39, 9, 1962, 15, 1, 1962),
    ComicBookInfo(Titles.FINNY_FUN, True, Issues.US, 39, 9, 1962, 15, 1, 1962),
    ComicBookInfo(Titles.GETTING_THE_BIRD, True, Issues.US, 39, 9, 1962, 15, 1, 1962),
    ComicBookInfo(Titles.NEST_EGG_COLLECTOR, True, Issues.US, 39, 9, 1962, 15, 1, 1962),
    ComicBookInfo(Titles.MILLION_DOLLAR_SHOWER, False, Issues.CS, 297, 6, 1965, 15, 1, 1962),
    ComicBookInfo(Titles.TRICKY_EXPERIMENT, True, Issues.US, 39, 9, 1962, 5, 2, 1962),
    ComicBookInfo(Titles.MASTER_WRECKER, True, Issues.CS, 264, 9, 1962, 9, 2, 1962),
    ComicBookInfo(Titles.RAVEN_MAD, True, Issues.CS, 265, 10, 1962, 17, 2, 1962),
    ComicBookInfo(Titles.STALWART_RANGER, True, Issues.CS, 266, 11, 1962, 5, 3, 1962),
    ComicBookInfo(Titles.LOG_JOCKEY, True, Issues.CS, 267, 12, 1962, 15, 3, 1962),
    ComicBookInfo(Titles.SNOW_DUSTER, True, Issues.US, 41, 3, 1963, 19, 3, 1962),
    ComicBookInfo(Titles.ODDBALL_ODYSSEY, True, Issues.US, 40, 1, 1963, 12, 4, 1962),
    ComicBookInfo(Titles.POSTHASTY_POSTMAN, True, Issues.US, 40, 1, 1963, 18, 4, 1962),
    ComicBookInfo(Titles.STATUS_SEEKER_THE, True, Issues.US, 41, 3, 1963, 16, 5, 1962),
    ComicBookInfo(Titles.CHRISTMAS_CHEERS, True, Issues.CS, 268, 1, 1963, 4, 6, 1962),
    ComicBookInfo(Titles.MATTER_OF_FACTORY_A, True, Issues.CS, 269, 2, 1963, 7, 6, 1962),
    ComicBookInfo(Titles.JINXED_JALOPY_RACE_THE, True, Issues.CS, 270, 3, 1963, 25, 6, 1962),
    ComicBookInfo(Titles.FOR_OLD_DIMES_SAKE, True, Issues.US, 43, 7, 1963, 16, 7, 1962),
    ComicBookInfo(Titles.STONES_THROW_FROM_GHOST_TOWN_A, True, Issues.CS, 271, 4, 1963, 11, 8, 1962),
    ComicBookInfo(Titles.SPARE_THAT_HAIR, True, Issues.CS, 272, 5, 1963, 15, 8, 1962),
    ComicBookInfo(Titles.DUCKS_EYE_VIEW_OF_EUROPE_A, False, Issues.CS, 273, 6, 1963, 27, 8, 1962),
    ComicBookInfo(Titles.CASE_OF_THE_STICKY_MONEY_THE, True, Issues.US, 42, 5, 1963, 17, 9, 1962),
    ComicBookInfo(Titles.DUELING_TYCOONS, False, Issues.US, 42, 5, 1963, 24, 9, 1962),
    ComicBookInfo(Titles.WISHFUL_EXCESS, False, Issues.US, 42, 5, 1963, 24, 9, 1962),
    ComicBookInfo(Titles.SIDEWALK_OF_THE_MIND, False, Issues.US, 42, 5, 1963, 24, 9, 1962),
    ComicBookInfo(Titles.NO_BARGAIN, False, Issues.US, 47, 2, 1964, 24, 9, 1962),
    ComicBookInfo(Titles.UP_AND_AT_IT, False, Issues.US, 47, 2, 1964, 24, 9, 1962),
    ComicBookInfo(Titles.GALL_OF_THE_WILD, False, Issues.CS, 274, 7, 1963, 10, 10, 1962),
    ComicBookInfo(Titles.ZERO_HERO, False, Issues.CS, 275, 8, 1963, 29, 10, 1962),
    ComicBookInfo(Titles.BEACH_BOY, False, Issues.CS, 276, 9, 1963, 13, 11, 1962),
    ComicBookInfo(Titles.CROWN_OF_THE_MAYAS, True, Issues.US, 44, 8, 1963, 10, 12, 1962),
    ComicBookInfo(Titles.INVISIBLE_INTRUDER_THE, True, Issues.US, 44, 8, 1963, 26, 12, 1962),
    ComicBookInfo(Titles.ISLE_OF_GOLDEN_GEESE, True, Issues.US, 45, 10, 1963, 28, 1, 1963),
    ComicBookInfo(Titles.TRAVEL_TIGHTWAD_THE, True, Issues.US, 45, 10, 1963, 7, 2, 1963),
    ComicBookInfo(Titles.DUCKBURG_PET_PARADE_THE, False, Issues.CS, 277, 10, 1963, 7, 3, 1963),
    ComicBookInfo(Titles.HELPERS_HELPING_HAND_A, True, Issues.US, 46, 12, 1963, 19, 3, 1963),
    ComicBookInfo(Titles.HAVE_GUN_WILL_DANCE, False, Issues.CS, 278, 11, 1963, 11, 4, 1963),
    ComicBookInfo(Titles.LOST_BENEATH_THE_SEA, True, Issues.US, 46, 12, 1963, 27, 5, 1963),
    ComicBookInfo(Titles.LEMONADE_FLING_THE, True, Issues.US, 46, 12, 1963, 4, 6, 1963),
    ComicBookInfo(Titles.FIREMAN_SCROOGE, False, Issues.US, 46, 12, 1963, 7, 6, 1963),
    ComicBookInfo(Titles.SAVED_BY_THE_BAG, False, Issues.US, 54, 12, 1964, 7, 6, 1963),
    ComicBookInfo(Titles.ONCE_UPON_A_CARNIVAL, True, Issues.CS, 279, 12, 1963, 24, 6, 1963),
    ComicBookInfo(Titles.DOUBLE_MASQUERADE, False, Issues.CS, 280, 1, 1964, 15, 7, 1963),
    ComicBookInfo(Titles.MAN_VERSUS_MACHINE, True, Issues.US, 47, 2, 1964, 22, 7, 1963),
    ComicBookInfo(Titles.THRIFTY_SPENDTHRIFT_THE, True, Issues.US, 47, 2, 1964, 14, 8, 1963),
    ComicBookInfo(Titles.IT_HAPPENED_ONE_WINTER, False, Issues.US, 61, 1, 1966, 19, 8, 1963),
    ComicBookInfo(Titles.FEUD_AND_FAR_BETWEEN, True, Issues.CS, 281, 2, 1964, 26, 8, 1963),
    ComicBookInfo(Titles.BUBBLEWEIGHT_CHAMP, True, Issues.CS, 282, 3, 1964, 6, 9, 1963),
    ComicBookInfo(Titles.JONAH_GYRO, True, Issues.US, 48, 3, 1964, 16, 9, 1963),
    ComicBookInfo(Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE, True, Issues.US, 48, 3, 1964, 5, 10, 1963),
    ComicBookInfo(Titles.CAPN_BLIGHTS_MYSTERY_SHIP, True, Issues.CS, 283, 4, 1964, 29, 10, 1963),
    ComicBookInfo(Titles.LOONY_LUNAR_GOLD_RUSH_THE, True, Issues.US, 49, 5, 1964, 12, 11, 1963),
    ComicBookInfo(Titles.OLYMPIAN_TORCH_BEARER_THE, True, Issues.CS, 286, 7, 1964, 3, 12, 1963),
    ComicBookInfo(Titles.RUG_RIDERS_IN_THE_SKY, True, Issues.US, 50, 7, 1964, 26, 12, 1963),
    ComicBookInfo(Titles.HOW_GREEN_WAS_MY_LETTUCE, True, Issues.US, 51, 8, 1964, 18, 1, 1964),
    ComicBookInfo(Titles.GREAT_WIG_MYSTERY_THE, True, Issues.US, 52, 9, 1964, 19, 2, 1964),
    ComicBookInfo(Titles.HERO_OF_THE_DIKE, True, Issues.CS, 288, 9, 1964, 6, 3, 1964),
    ComicBookInfo(Titles.INTERPLANETARY_POSTMAN, True, Issues.US, 53, 10, 1964, 27, 3, 1964),
    ComicBookInfo(Titles.UNFRIENDLY_ENEMIES, True, Issues.CS, 289, 10, 1964, 6, 4, 1964),
    ComicBookInfo(Titles.BILLION_DOLLAR_SAFARI_THE, True, Issues.US, 54, 12, 1964, 11, 5, 1964),
    ComicBookInfo(Titles.DELIVERY_DILEMMA, True, Issues.CS, 291, 12, 1964, 25, 5, 1964),
    ComicBookInfo(Titles.INSTANT_HERCULES, True, Issues.CS, 292, 1, 1965, 11, 6, 1964),
    ComicBookInfo(Titles.MCDUCK_OF_ARABIA, True, Issues.US, 55, 2, 1965, 13, 7, 1964),
    ComicBookInfo(Titles.TICKING_DETECTOR, False, Issues.US, 55, 2, 1965, 3, 8, 1964),
    ComicBookInfo(Titles.MYSTERY_OF_THE_GHOST_TOWN_RAILROAD, True, Issues.US, 56, 3, 1965, 31, 8, 1964),
    ComicBookInfo(Titles.DUCK_OUT_OF_LUCK, False, Issues.CS, 294, 3, 1965, 17, 9, 1964),
    ComicBookInfo(Titles.LOCK_OUT_THE, False, Issues.US, 57, 5, 1965, 19, 9, 1964),
    ComicBookInfo(Titles.BIGGER_THE_BEGGAR_THE, False, Issues.US, 57, 5, 1965, 28, 9, 1964),
    ComicBookInfo(Titles.PLUMMETING_WITH_PRECISION, False, Issues.US, 57, 5, 1965, 28, 9, 1964),
    ComicBookInfo(Titles.SNAKE_TAKE, False, Issues.US, 57, 5, 1965, 28, 9, 1964),
    ComicBookInfo(Titles.SWAMP_OF_NO_RETURN_THE, True, Issues.US, 57, 5, 1965, 30, 10, 1964),
    ComicBookInfo(Titles.MONKEY_BUSINESS, True, Issues.CS, 297, 6, 1965, 16, 11, 1964),
    ComicBookInfo(Titles.GIANT_ROBOT_ROBBERS_THE, True, Issues.US, 58, 7, 1965, 13, 12, 1964),
    ComicBookInfo(Titles.LAUNDRY_FOR_LESS, False, Issues.US, 58, 7, 1965, 21, 12, 1964),
    ComicBookInfo(Titles.LONG_DISTANCE_COLLISION, False, Issues.US, 58, 7, 1965, 21, 12, 1964),
    ComicBookInfo(Titles.TOP_WAGES, False, Issues.US, 61, 1, 1966, 21, 12, 1964),
    ComicBookInfo(Titles.NORTH_OF_THE_YUKON, True, Issues.US, 59, 9, 1965, 25, 1, 1965),
    ComicBookInfo(Titles.DOWN_FOR_THE_COUNT, False, Issues.US, 61, 1, 1966, 1, 2, 1965),
    ComicBookInfo(Titles.WASTED_WORDS, False, Issues.US, 61, 1, 1966, 8, 2, 1965),
    ComicBookInfo(Titles.PHANTOM_OF_NOTRE_DUCK_THE, True, Issues.US, 60, 11, 1965, 4, 3, 1965),
    ComicBookInfo(Titles.SO_FAR_AND_NO_SAFARI, True, Issues.US, 61, 1, 1966, 1, 4, 1965),
    ComicBookInfo(Titles.QUEEN_OF_THE_WILD_DOG_PACK_THE, True, Issues.US, 62, 3, 1966, 12, 5, 1965),
    ComicBookInfo(Titles.HOUSE_OF_HAUNTS, True, Issues.US, 63, 5, 1966, 3, 8, 1965),
    ComicBookInfo(Titles.TREASURE_OF_MARCO_POLO, True, Issues.US, 64, 7, 1966, 13, 10, 1965),
    ComicBookInfo(Titles.BEAUTY_BUSINESS_THE, True, Issues.CS, 308, 5, 1966, 16, 11, 1965),
    ComicBookInfo(Titles.MICRO_DUCKS_FROM_OUTER_SPACE, True, Issues.US, 65, 9, 1966, 7, 12, 1965),
    ComicBookInfo(Titles.NOT_SO_ANCIENT_MARINER_THE, True, Issues.CS, 312, 9, 1966, 5, 1, 1966),
    ComicBookInfo(Titles.HEEDLESS_HORSEMAN_THE, True, Issues.US, 66, 11, 1966, 15, 2, 1966),
    ComicBookInfo(Titles.DOOM_DIAMOND_THE, True, Issues.US, 70, 7, 1967, 19, 3, 1966),
    ComicBookInfo(Titles.HALL_OF_THE_MERMAID_QUEEN, True, Issues.US, 68, 3, 1967, 13, 4, 1966),
    ComicBookInfo(Titles.CATTLE_KING_THE, True, Issues.US, 69, 5, 1967, 27, 5, 1966),
    ComicBookInfo(Titles.KING_SCROOGE_THE_FIRST, True, Issues.US, 71, 10, 1967, 22, 6, 1966),
    ComicBookInfo(Titles.PAWNS_OF_THE_LOUP_GAROU, True, Issues.DD, 117, 1, 1968, 21, 3, 1967),
    ComicBookInfo(Titles.OFFICER_OF_THE_DAY, True, Issues.DD, 126, 7, 1969, 6, 11, 1968),
    ComicBookInfo(Titles.PERIL_OF_THE_BLACK_FOREST, True, Issues.HDL, 6, 7, 1970, 3, 10, 1969),
    ComicBookInfo(Titles.LIFE_SAVERS, True, Issues.HDL, 6, 7, 1970, 10, 10, 1969),
    ComicBookInfo(Titles.WHALE_OF_A_GOOD_DEED, True, Issues.HDL, 7, 10, 1970, 1, 1, 1970),
    ComicBookInfo(Titles.BAD_DAY_FOR_TROOP_A, True, Issues.HDL, 8, 1, 1971, 1, 1, 1970),
    ComicBookInfo(Titles.DAY_IN_A_DUCKS_LIFE_A, True, Issues.DD, 138, 7, 1971, 16, 2, 1970),
    ComicBookInfo(Titles.LET_SLEEPING_BONES_LIE, True, Issues.HDL, 8, 1, 1971, 16, 3, 1970),
    ComicBookInfo(Titles.SAVIORS_OF_THE_LAKE,True, Issues.HDL, 9, 4, 1971, 25, 6, 1970),
    ComicBookInfo(Titles.BOTTLED_BATTLERS,True, Issues.HDL, 10, 7, 1971, 21, 8, 1970),
    ComicBookInfo(Titles.MAPLE_SUGAR_TIME_HOW_SWEET_IT_IS, True, Issues.HDL, 10, 7, 1971, 11, 9, 1970),
    ComicBookInfo(Titles.TRAITOR_IN_THE_RANKS,True, Issues.HDL, 11, 10, 1971, 26, 10, 1970),
    ComicBookInfo(Titles.EAGLE_SAVERS,True, Issues.HDL, 11, 10, 1971, 3, 12, 1970),
    ComicBookInfo(Titles.STORM_DANCERS,True, Issues.HDL, 12, 1, 1972, 4, 2, 1971),
    ComicBookInfo(Titles.HOUND_OF_THE_MOANING_HILLS,True, Issues.HDL, 12, 1, 1972, 3, 3, 1971),
    ComicBookInfo(Titles.DAY_THE_MOUNTAIN_SHOOK_THE,True, Issues.HDL, 13, 3, 1972, 4, 5, 1971),
    ComicBookInfo(Titles.GOLD_OF_THE_49ERS, True, Issues.HDL, 13, 3, 1972, 25, 5, 1971),
    ComicBookInfo(Titles.DUCKMADE_DISASTER, True, Issues.HDL, 14, 5, 1972, 30, 7, 1971),
    ComicBookInfo(Titles.WAILING_WHALERS, True, Issues.HDL, 15, 7, 1972, 30, 9, 1971),
    ComicBookInfo(Titles.WHERE_THERES_SMOKE, True, Issues.HDL, 16, 9, 1972, 3, 1, 1972),
    ComicBookInfo(Titles.BE_LEERY_OF_LAKE_EERIE, True, Issues.HDL, 17, 11, 1972, 27, 1, 1972),
    ComicBookInfo(Titles.TEAHOUSE_OF_THE_WAGGIN_DRAGON, True, Issues.HDL, 19, 3, 1973, 31, 3, 1972),
    ComicBookInfo(Titles.NEW_ZOO_BREWS_ADO, True, Issues.HDL, 20, 5, 1973, 5, 6, 1972),
    ComicBookInfo(Titles.MUSIC_HATH_CHARMS, True, Issues.HDL, 21, 7, 1973, 18, 9, 1972),
    ComicBookInfo(Titles.PHANTOM_JOKER_THE, True, Issues.HDL, 22, 9, 1973, 9, 12, 1972),
    ComicBookInfo(Titles.HARK_HARK_THE_ARK, True, Issues.HDL, 23, 11, 1973, 9, 3, 1973),
    ComicBookInfo(Titles.CAPTAINS_OUTRAGEOUS, True, Issues.HDL, 25, 3, 1974, 30, 3, 1973),
    # Covers (assigned titles, from Barrier's bibliography - see barks_covers.py).
    # In submitted-date order; exempt from the main story check (COVERS_SET),
    # validated by check_cover_submitted_order.
    ComicBookInfo(Titles.FOUR_COLOR_189_COVER, False, Issues.FC, 189, 6, 1948, 16, 1, 1948),
    ComicBookInfo(Titles.COMICS_AND_STORIES_95_COVER, False, Issues.CS, 95, 8, 1948, 4, 3, 1948),
    ComicBookInfo(Titles.COMICS_AND_STORIES_96_COVER, False, Issues.CS, 96, 9, 1948, 4, 3, 1948),
    ComicBookInfo(Titles.FOUR_COLOR_199_COVER, False, Issues.FC, 199, 10, 1948, 29, 4, 1948),
    ComicBookInfo(Titles.FOUR_COLOR_203_COVER, False, Issues.FC, 203, 12, 1948, 29, 7, 1948),
    ComicBookInfo(Titles.FOUR_COLOR_223_COVER, False, Issues.FC, 223, 4, 1949, 24, 11, 1948),
    ComicBookInfo(Titles.COMICS_AND_STORIES_104_COVER, False, Issues.CS, 104, 5, 1949, 9, 12, 1948),
    ComicBookInfo(Titles.COMICS_AND_STORIES_108_COVER, False, Issues.CS, 108, 9, 1949, 23, 2, 1949),
    ComicBookInfo(Titles.FOUR_COLOR_238_COVER, False, Issues.FC, 238, 8, 1949, 17, 3, 1949),
    ComicBookInfo(Titles.COMICS_AND_STORIES_109_COVER, False, Issues.CS, 109, 10, 1949, 16, 6, 1949),
    ComicBookInfo(Titles.FOUR_COLOR_256_COVER, False, Issues.FC, 256, 12, 1949, 21, 7, 1949),
    ComicBookInfo(Titles.FOUR_COLOR_263_COVER, False, Issues.FC, 263, 2, 1950, 6, 10, 1949),
    ComicBookInfo(Titles.FOUR_COLOR_275_COVER, False, Issues.FC, 275, 5, 1950, 10, 11, 1949),
    ComicBookInfo(Titles.FOUR_COLOR_282_COVER, False, Issues.FC, 282, 7, 1950, 23, 2, 1950),
    ComicBookInfo(Titles.COMICS_AND_STORIES_130_COVER, False, Issues.CS, 130, 7, 1951, 22, 2, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_131_COVER, False, Issues.CS, 131, 8, 1951, 1, 3, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_132_COVER, False, Issues.CS, 132, 9, 1951, 3, 3, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_353_COVER, False, Issues.FC, 353, 10, 1951, 8, 3, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_348_COVER, False, Issues.FC, 348, 9, 1951, 5, 4, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_133_COVER, False, Issues.CS, 133, 10, 1951, 5, 5, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_134_COVER, False, Issues.CS, 134, 11, 1951, 10, 5, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_135_COVER, False, Issues.CS, 135, 12, 1951, 10, 5, 1951),
    # Submitted date for #137 cover is a guess (Barrier offers 10-May-1951 or 27-Sep-1951)
    ComicBookInfo(Titles.COMICS_AND_STORIES_137_COVER, False, Issues.CS, 137, 2, 1952, 10, 5, 1951),
    # Submitted date for #138 cover is a guess (Barrier offers 10-May-1951 or 27-Sep-1951)
    ComicBookInfo(Titles.COMICS_AND_STORIES_138_COVER, False, Issues.CS, 138, 3, 1952, 10, 5, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_139_COVER, False, Issues.CS, 139, 4, 1952, 10, 5, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_356_COVER, False, Issues.FC, 356, 11, 1951, 24, 5, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_367_COVER, False, Issues.FC, 367, 1, 1952, 24, 5, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_136_COVER, False, Issues.CS, 136, 1, 1952, 2, 8, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_386_COVER, False, Issues.FC, 386, 3, 1952, 27, 9, 1951),
    # Submitted date for #140 cover is a guess (Barrier offers 10-May-1951 or 27-Sep-1951)
    ComicBookInfo(Titles.COMICS_AND_STORIES_140_COVER, False, Issues.CS, 140, 5, 1952, 27, 9, 1951),
    ComicBookInfo(Titles.COMICS_AND_STORIES_141_COVER, False, Issues.CS, 141, 6, 1952, 27, 9, 1951),
    # Submitted date for #142 cover is a guess (Barrier offers 10-May-1951 or 27-Sep-1951)
    ComicBookInfo(Titles.COMICS_AND_STORIES_142_COVER, False, Issues.CS, 142, 7, 1952, 27, 9, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_394_COVER, False, Issues.FC, 394, 5, 1952, 8, 11, 1951),
    ComicBookInfo(Titles.FOUR_COLOR_408_COVER, False, Issues.FC, 408, 7, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_143_COVER, False, Issues.CS, 143, 8, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_144_COVER, False, Issues.CS, 144, 9, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_145_COVER, False, Issues.CS, 145, 10, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_146_COVER, False, Issues.CS, 146, 11, 1952, 3, 1, 1952),
    ComicBookInfo(Titles.FOUR_COLOR_422_COVER, False, Issues.FC, 422, 9, 1952, 21, 2, 1952),
    ComicBookInfo(Titles.DONALD_DUCK_26_COVER, False, Issues.DD, 26, 11, 1952, 10, 4, 1952),
    ComicBookInfo(Titles.DONALD_DUCK_27_COVER, False, Issues.DD, 27, 1, 1953, 31, 7, 1952),
    ComicBookInfo(Titles.FOUR_COLOR_450_COVER, False, Issues.FC, 450, 2, 1953, 31, 7, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_147_COVER, False, Issues.CS, 147, 12, 1952, 31, 7, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_148_COVER, False, Issues.CS, 148, 1, 1953, 31, 7, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_149_COVER, False, Issues.CS, 149, 2, 1953, 31, 7, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_152_COVER, False, Issues.CS, 152, 5, 1953, 14, 8, 1952),
    ComicBookInfo(Titles.DONALD_DUCK_28_COVER, False, Issues.DD, 28, 3, 1953, 28, 8, 1952),
    ComicBookInfo(Titles.FOUR_COLOR_456_COVER, False, Issues.FC, 456, 3, 1953, 28, 8, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_150_COVER, False, Issues.CS, 150, 3, 1953, 18, 9, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_151_COVER, False, Issues.CS, 151, 4, 1953, 2, 10, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_153_COVER, False, Issues.CS, 153, 6, 1953, 2, 10, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_154_COVER, False, Issues.CS, 154, 7, 1953, 2, 10, 1952),
    ComicBookInfo(Titles.DONALD_DUCK_29_COVER, False, Issues.DD, 29, 5, 1953, 9, 10, 1952),
    ComicBookInfo(Titles.DONALD_DUCK_30_COVER, False, Issues.DD, 30, 7, 1953, 9, 10, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_155_COVER, False, Issues.CS, 155, 8, 1953, 6, 12, 1952),
    ComicBookInfo(Titles.COMICS_AND_STORIES_158_COVER, False, Issues.CS, 158, 11, 1953, 6, 12, 1952),
    ComicBookInfo(Titles.FOUR_COLOR_495_COVER, False, Issues.FC, 495, 9, 1953, 6, 3, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_157_COVER, False, Issues.CS, 157, 10, 1953, 12, 3, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_156_COVER, False, Issues.CS, 156, 9, 1953, 6, 4, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_159_COVER, False, Issues.CS, 159, 12, 1953, 9, 4, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_164_COVER, False, Issues.CS, 164, 5, 1954, 9, 4, 1953),
    ComicBookInfo(Titles.UNCLE_SCROOGE_4_COVER, False, Issues.US, 4, 12, 1953, 7, 5, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_160_COVER, False, Issues.CS, 160, 1, 1954, 8, 6, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_161_COVER, False, Issues.CS, 161, 2, 1954, 8, 6, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_162_COVER, False, Issues.CS, 162, 3, 1954, 9, 7, 1953),
    ComicBookInfo(Titles.UNCLE_SCROOGE_5_COVER, False, Issues.US, 5, 3, 1954, 30, 7, 1953),
    ComicBookInfo(Titles.DONALD_DUCK_35_COVER, False, Issues.DD, 35, 5, 1954, 8, 10, 1953),
    ComicBookInfo(Titles.UNCLE_SCROOGE_7_COVER, False, Issues.US, 7, 9, 1954, 8, 10, 1953),
    ComicBookInfo(Titles.UNCLE_SCROOGE_8_COVER, False, Issues.US, 8, 12, 1954, 8, 10, 1953),
    ComicBookInfo(Titles.UNCLE_SCROOGE_9_COVER, False, Issues.US, 9, 3, 1955, 8, 10, 1953),
    # Submitted date for US #6 cover is a guess - just used the same as the story submission date.
    ComicBookInfo(Titles.UNCLE_SCROOGE_6_COVER, False, Issues.US, 6, 6, 1954, 29, 10, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_163_COVER, False, Issues.CS, 163, 4, 1954, 6, 11, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_166_COVER, False, Issues.CS, 166, 7, 1954, 6, 11, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_168_COVER, False, Issues.CS, 168, 9, 1954, 6, 11, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_165_COVER, False, Issues.CS, 165, 6, 1954, 31, 12, 1953),
    ComicBookInfo(Titles.COMICS_AND_STORIES_176_COVER, False, Issues.CS, 176, 5, 1955, 11, 2, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_167_COVER, False, Issues.CS, 167, 8, 1954, 18, 3, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_171_COVER, False, Issues.CS, 171, 12, 1954, 15, 4, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_169_COVER, False, Issues.CS, 169, 10, 1954, 22, 4, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_170_COVER, False, Issues.CS, 170, 11, 1954, 22, 4, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_172_COVER, False, Issues.CS, 172, 1, 1955, 29, 4, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_173_COVER, False, Issues.CS, 173, 2, 1955, 12, 8, 1954),
    ComicBookInfo(Titles.UNCLE_SCROOGE_10_COVER, False, Issues.US, 10, 6, 1955, 23, 9, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_174_COVER, False, Issues.CS, 174, 3, 1955, 14, 10, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_175_COVER, False, Issues.CS, 175, 4, 1955, 14, 10, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_177_COVER, False, Issues.CS, 177, 6, 1955, 23, 12, 1954),
    ComicBookInfo(Titles.COMICS_AND_STORIES_178_COVER, False, Issues.CS, 178, 7, 1955, 23, 12, 1954),
    ComicBookInfo(Titles.UNCLE_SCROOGE_11_COVER, False, Issues.US, 11, 9, 1955, 24, 2, 1955),
    ComicBookInfo(Titles.UNCLE_SCROOGE_12_COVER, False, Issues.US, 12, 12, 1955, 26, 5, 1955),
    ComicBookInfo(Titles.DONALD_DUCK_44_COVER, False, Issues.DD, 44, 11, 1955, 23, 6, 1955),
    ComicBookInfo(Titles.COMICS_AND_STORIES_183_COVER, False, Issues.CS, 183, 12, 1955, 23, 6, 1955),
    ComicBookInfo(Titles.UNCLE_SCROOGE_13_COVER, False, Issues.US, 13, 3, 1956, 1, 9, 1955),
    ComicBookInfo(Titles.DONALD_DUCK_46_COVER, False, Issues.DD, 46, 3, 1956, 15, 9, 1955),
    ComicBookInfo(Titles.UNCLE_SCROOGE_15_COVER, False, Issues.US, 15, 9, 1956, 15, 9, 1955),
    # US #16 Cover submission dates guess - using cbarks.dk payment accepted date.
    ComicBookInfo(Titles.UNCLE_SCROOGE_16_COVER, False, Issues.US, 16, 12, 1956, 17, 11, 1955),
    ComicBookInfo(Titles.UNCLE_SCROOGE_14_COVER, False, Issues.US, 14, 6, 1956, 8, 12, 1955),
    ComicBookInfo(Titles.UNCLE_SCROOGE_16_BACK_COVER, False, Issues.US, 16, 12, 1956, 24, 5, 1956),
    ComicBookInfo(Titles.UNCLE_SCROOGE_17_COVER, False, Issues.US, 17, 3, 1957, 16, 8, 1956),
    ComicBookInfo(Titles.UNCLE_SCROOGE_18_COVER, False, Issues.US, 18, 6, 1957, 16, 8, 1956),
    ComicBookInfo(Titles.DONALD_DUCK_52_COVER, False, Issues.DD, 52, 3, 1957, 6, 9, 1956),
    ComicBookInfo(Titles.COMICS_AND_STORIES_198_COVER, False, Issues.CS, 198, 3, 1957, 6, 9, 1956),
    ComicBookInfo(Titles.COMICS_AND_STORIES_199_COVER, False, Issues.CS, 199, 4, 1957, 6, 9, 1956),
    ComicBookInfo(Titles.DONALD_DUCK_55_COVER, False, Issues.DD, 55, 9, 1957, 18, 10, 1956),
    ComicBookInfo(Titles.UNCLE_SCROOGE_19_COVER, False, Issues.US, 19, 9, 1957, 18, 10, 1956),
    ComicBookInfo(Titles.COMICS_AND_STORIES_200_COVER, False, Issues.CS, 200, 5, 1957, 29, 11, 1956),
    ComicBookInfo(Titles.COMICS_AND_STORIES_204_COVER, False, Issues.CS, 204, 9, 1957, 25, 1, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_206_COVER, False, Issues.CS, 206, 11, 1957, 31, 1, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_213_COVER, False, Issues.CS, 213, 6, 1958, 21, 2, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_207_COVER, False, Issues.CS, 207, 12, 1957, 14, 3, 1957),
    ComicBookInfo(Titles.UNCLE_SCROOGE_23_COVER, False, Issues.US, 23, 9, 1958, 23, 5, 1957),
    ComicBookInfo(Titles.UNCLE_SCROOGE_20_COVER, False, Issues.US, 20, 12, 1957, 29, 5, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_208_COVER, False, Issues.CS, 208, 1, 1958, 29, 5, 1957),
    ComicBookInfo(Titles.UNCLE_SCROOGE_22_COVER, False, Issues.US, 22, 6, 1958, 20, 6, 1957),
    ComicBookInfo(Titles.DONALD_DUCK_57_COVER, False, Issues.DD, 57, 1, 1958, 25, 7, 1957),
    ComicBookInfo(Titles.UNCLE_SCROOGE_21_COVER, False, Issues.US, 21, 3, 1958, 15, 8, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_209_COVER, False, Issues.CS, 209, 2, 1958, 15, 8, 1957),
    ComicBookInfo(Titles.UNCLE_SCROOGE_24_COVER, False, Issues.US, 24, 12, 1958, 10, 10, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_212_COVER, False, Issues.CS, 212, 5, 1958, 7, 11, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_214_COVER, False, Issues.CS, 214, 7, 1958, 7, 11, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_215_COVER, False, Issues.CS, 215, 8, 1958, 19, 12, 1957),
    ComicBookInfo(Titles.COMICS_AND_STORIES_216_COVER, False, Issues.CS, 216, 9, 1958, 7, 2, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_218_COVER, False, Issues.CS, 218, 11, 1958, 4, 4, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_220_COVER, False, Issues.CS, 220, 1, 1959, 4, 4, 1958),
    ComicBookInfo(Titles.DONALD_DUCK_65_COVER, False, Issues.DD, 65, 5, 1959, 20, 4, 1958),
    ComicBookInfo(Titles.UNCLE_SCROOGE_25_COVER, False, Issues.US, 25, 3, 1959, 4, 8, 1958),
    ComicBookInfo(Titles.UNCLE_SCROOGE_30_COVER, False, Issues.US, 30, 6, 1960, 4, 8, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_226_COVER, False, Issues.CS, 226, 7, 1959, 20, 9, 1958),
    ComicBookInfo(Titles.UNCLE_SCROOGE_26_COVER, False, Issues.US, 26, 6, 1959, 1, 10, 1958),
    ComicBookInfo(Titles.UNCLE_SCROOGE_27_COVER, False, Issues.US, 27, 9, 1959, 1, 10, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_228_COVER, False, Issues.CS, 228, 9, 1959, 1, 10, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_229_COVER, False, Issues.CS, 229, 10, 1959, 22, 11, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_240_COVER, False, Issues.CS, 240, 9, 1960, 22, 11, 1958),
    ComicBookInfo(Titles.COMICS_AND_STORIES_230_COVER, False, Issues.CS, 230, 11, 1959, 2, 1, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_231_COVER, False, Issues.CS, 231, 12, 1959, 2, 1, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_233_COVER, False, Issues.CS, 233, 2, 1960, 2, 1, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_237_COVER, False, Issues.CS, 237, 6, 1960, 22, 1, 1959),
    ComicBookInfo(Titles.FOUR_COLOR_1047_COVER, False, Issues.FC, 1047, 11, 1959, 4, 2, 1959),
    ComicBookInfo(Titles.FOUR_COLOR_1047_INSIDE_FRONT_COVER, False, Issues.FC, 1047, 11, 1959, 18, 3, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_236_COVER, False, Issues.CS, 236, 5, 1960, 1, 4, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_243_COVER, False, Issues.CS, 243, 12, 1960, 23, 4, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_232_COVER, False, Issues.CS, 232, 1, 1960, 12, 6, 1959),
    ComicBookInfo(Titles.UNCLE_SCROOGE_28_COVER, False, Issues.US, 28, 12, 1959, 11, 7, 1959),
    ComicBookInfo(Titles.UNCLE_SCROOGE_29_COVER, False, Issues.US, 29, 3, 1960, 11, 7, 1959),
    ComicBookInfo(Titles.FOUR_COLOR_1073_COVER, False, Issues.FC, 1073, 1, 1960, 18, 7, 1959),
    ComicBookInfo(Titles.UNCLE_SCROOGE_32_COVER, False, Issues.US, 32, 12, 1960, 31, 7, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_235_COVER, False, Issues.CS, 235, 4, 1960, 31, 7, 1959),
    ComicBookInfo(Titles.UNCLE_SCROOGE_31_COVER, False, Issues.US, 31, 9, 1960, 12, 8, 1959),
    ComicBookInfo(Titles.DONALD_DUCK_70_COVER, False, Issues.DD, 70, 3, 1960, 21, 8, 1959),
    ComicBookInfo(Titles.FOUR_COLOR_1095_COVER, False, Issues.FC, 1095, 3, 1960, 28, 9, 1959),
    ComicBookInfo(Titles.DONALD_DUCK_71_COVER, False, Issues.DD, 71, 5, 1960, 22, 10, 1959),
    ComicBookInfo(Titles.DONALD_DUCK_72_COVER, False, Issues.DD, 72, 7, 1960, 22, 10, 1959),
    ComicBookInfo(Titles.FOUR_COLOR_1099_COVER, False, Issues.FC, 1099, 5, 1960, 22, 10, 1959),
    ComicBookInfo(Titles.DONALD_DUCK_73_COVER, False, Issues.DD, 73, 9, 1960, 27, 11, 1959),
    ComicBookInfo(Titles.COMICS_AND_STORIES_238_COVER, False, Issues.CS, 238, 7, 1960, 7, 1, 1960),
    ComicBookInfo(Titles.COMICS_AND_STORIES_242_COVER, False, Issues.CS, 242, 11, 1960, 26, 2, 1960),
    ComicBookInfo(Titles.FOUR_COLOR_1140_COVER, False, Issues.FC, 1140, 10, 1960, 18, 4, 1960),
    ComicBookInfo(Titles.COMICS_AND_STORIES_241_COVER, False, Issues.CS, 241, 10, 1960, 18, 4, 1960),
    ComicBookInfo(Titles.UNCLE_SCROOGE_33_COVER, False, Issues.US, 33, 3, 1961, 21, 4, 1960),
    ComicBookInfo(Titles.MERRY_CHRISTMAS_39_COVER, False, Issues.EXTRAS, 39, 12, 1960, 25, 4, 1960),
    ComicBookInfo(Titles.UNCLE_DONALD_AND_HIS_NEPHEWS_FAMILY_FUN_1_COVER, False, Issues.EXTRAS, 1, 11, 1960, 25, 4, 1960),
    ComicBookInfo(Titles.UNCLE_SCROOGE_34_COVER, False, Issues.US, 34, 6, 1961, 25, 7, 1960),
    ComicBookInfo(Titles.COMICS_AND_STORIES_247_COVER, False, Issues.CS, 247, 4, 1961, 25, 7, 1960),
    ComicBookInfo(Titles.UNCLE_SCROOGE_35_COVER, False, Issues.US, 35, 9, 1961, 1, 8, 1960),
    ComicBookInfo(Titles.DONALD_DUCK_78_COVER, False, Issues.DD, 78, 7, 1961, 8, 8, 1960),
    ComicBookInfo(Titles.UNCLE_SCROOGE_36_COVER, False, Issues.US, 36, 12, 1961, 3, 9, 1960),
    ComicBookInfo(Titles.DONALD_DUCK_77_COVER, False, Issues.DD, 77, 5, 1961, 19, 9, 1960),
    ComicBookInfo(Titles.DONALD_DUCK_79_COVER, False, Issues.DD, 79, 9, 1961, 19, 9, 1960),
    ComicBookInfo(Titles.COMICS_AND_STORIES_250_COVER, False, Issues.CS, 250, 7, 1961, 19, 9, 1960),
    ComicBookInfo(Titles.COMICS_AND_STORIES_253_COVER, False, Issues.CS, 253, 10, 1961, 19, 9, 1960),
    ComicBookInfo(Titles.FOUR_COLOR_1184_COVER, False, Issues.FC, 1184, 5, 1961, 1, 10, 1960),
    ComicBookInfo(Titles.COMICS_AND_STORIES_256_COVER, False, Issues.CS, 256, 1, 1962, 23, 1, 1961),
    ComicBookInfo(Titles.DONALD_DUCK_80_COVER, False, Issues.DD, 80, 11, 1961, 4, 3, 1961),
    ComicBookInfo(Titles.UNCLE_SCROOGE_37_COVER, False, Issues.US, 37, 3, 1962, 27, 3, 1961),
    ComicBookInfo(Titles.FOUR_COLOR_1239_COVER, False, Issues.FC, 1239, 9, 1961, 8, 4, 1961),
    ComicBookInfo(Titles.FOUR_COLOR_1267_COVER, False, Issues.FC, 1267, 11, 1961, 8, 4, 1961),
    ComicBookInfo(Titles.COMICS_AND_STORIES_261_COVER, False, Issues.CS, 261, 6, 1962, 21, 4, 1961),
    ComicBookInfo(Titles.GYRO_GEARLOOSE_1_COVER, False, Issues.EXTRAS, 1, 4, 1962, 3, 5, 1961),
    ComicBookInfo(Titles.COMICS_AND_STORIES_260_COVER, False, Issues.CS, 260, 5, 1962, 7, 9, 1961),
    ComicBookInfo(Titles.UNCLE_SCROOGE_39_COVER, False, Issues.US, 39, 9, 1962, 1, 11, 1961),
    ComicBookInfo(Titles.DONALD_DUCK_83_COVER, False, Issues.DD, 83, 6, 1962, 6, 11, 1961),
    ComicBookInfo(Titles.UNCLE_SCROOGE_40_COVER, False, Issues.US, 40, 1, 1963, 21, 5, 1962),
    ComicBookInfo(Titles.UNCLE_SCROOGE_43_COVER, False, Issues.US, 43, 7, 1963, 5, 11, 1962),
    ComicBookInfo(Titles.UNCLE_SCROOGE_44_COVER, False, Issues.US, 44, 8, 1963, 17, 1, 1963),
    ComicBookInfo(Titles.DONALD_DUCK_ALBUM_1_COVER, False, Issues.EXTRAS, 1, 8, 1963, 23, 1, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_276_COVER, False, Issues.CS, 276, 9, 1963, 21, 2, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_45_COVER, False, Issues.US, 45, 10, 1963, 6, 3, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_277_COVER, False, Issues.CS, 277, 10, 1963, 4, 4, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_278_COVER, False, Issues.CS, 278, 11, 1963, 8, 5, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_46_COVER, False, Issues.US, 46, 12, 1963, 4, 6, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_279_COVER, False, Issues.CS, 279, 12, 1963, 1, 7, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_280_COVER, False, Issues.CS, 280, 1, 1964, 5, 8, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_47_COVER, False, Issues.US, 47, 2, 1964, 21, 8, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_281_COVER, False, Issues.CS, 281, 2, 1964, 6, 9, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_282_COVER, False, Issues.CS, 282, 3, 1964, 16, 9, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_48_COVER, False, Issues.US, 48, 3, 1964, 15, 10, 1963),
    ComicBookInfo(Titles.COMICS_AND_STORIES_283_COVER, False, Issues.CS, 283, 4, 1964, 31, 10, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_49_COVER, False, Issues.US, 49, 5, 1964, 12, 11, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_50_COVER, False, Issues.US, 50, 7, 1964, 26, 12, 1963),
    ComicBookInfo(Titles.UNCLE_SCROOGE_51_COVER, False, Issues.US, 51, 8, 1964, 18, 1, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_52_COVER, False, Issues.US, 52, 9, 1964, 19, 2, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_288_COVER, False, Issues.CS, 288, 9, 1964, 18, 3, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_53_COVER, False, Issues.US, 53, 10, 1964, 27, 3, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_289_COVER, False, Issues.CS, 289, 10, 1964, 22, 4, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_54_COVER, False, Issues.US, 54, 12, 1964, 11, 5, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_290_COVER, False, Issues.CS, 290, 11, 1964, 15, 5, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_291_COVER, False, Issues.CS, 291, 12, 1964, 29, 5, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_292_COVER, False, Issues.CS, 292, 1, 1965, 16, 6, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_55_COVER, False, Issues.US, 55, 2, 1965, 13, 7, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_56_COVER, False, Issues.US, 56, 3, 1965, 31, 8, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_56_INSIDE_FRONT_COVER, False, Issues.US, 56, 3, 1965, 31, 8, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_295_COVER, False, Issues.CS, 295, 4, 1965, 9, 10, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_296_COVER, False, Issues.CS, 296, 5, 1965, 9, 10, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_57_COVER, False, Issues.US, 57, 5, 1965, 19, 10, 1964),
    ComicBookInfo(Titles.DONALD_DUCK_101_COVER, False, Issues.DD, 101, 5, 1965, 23, 10, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_297_COVER, False, Issues.CS, 297, 6, 1965, 28, 11, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_58_COVER, False, Issues.US, 58, 7, 1965, 3, 12, 1964),
    ComicBookInfo(Titles.COMICS_AND_STORIES_298_COVER, False, Issues.CS, 298, 7, 1965, 22, 12, 1964),
    ComicBookInfo(Titles.UNCLE_SCROOGE_59_COVER, False, Issues.US, 59, 9, 1965, 16, 1, 1965),
    ComicBookInfo(Titles.DONALD_DUCK_103_COVER, False, Issues.DD, 103, 9, 1965, 18, 2, 1965),
    ComicBookInfo(Titles.UNCLE_SCROOGE_60_COVER, False, Issues.US, 60, 11, 1965, 15, 3, 1965),
    ComicBookInfo(Titles.COMICS_AND_STORIES_301_COVER, False, Issues.CS, 301, 10, 1965, 15, 3, 1965),
    ComicBookInfo(Titles.UNCLE_SCROOGE_61_COVER, False, Issues.US, 61, 1, 1966, 15, 5, 1965),
    ComicBookInfo(Titles.COMICS_AND_STORIES_303_COVER, False, Issues.CS, 303, 12, 1965, 25, 5, 1965),
    ComicBookInfo(Titles.DONALD_DUCK_105_COVER, False, Issues.DD, 105, 1, 1966, 23, 6, 1965),
    ComicBookInfo(Titles.COMICS_AND_STORIES_304_COVER, False, Issues.CS, 304, 1, 1966, 24, 6, 1965),
    ComicBookInfo(Titles.DONALD_DUCK_106_COVER, False, Issues.DD, 106, 3, 1966, 22, 7, 1965),
    ComicBookInfo(Titles.UNCLE_SCROOGE_62_COVER, False, Issues.US, 62, 3, 1966, 22, 7, 1965),
    ComicBookInfo(Titles.COMICS_AND_STORIES_306_COVER, False, Issues.CS, 306, 3, 1966, 26, 8, 1965),
    ComicBookInfo(Titles.UNCLE_SCROOGE_63_COVER, False, Issues.US, 63, 5, 1966, 12, 9, 1965),
    ComicBookInfo(Titles.COMICS_AND_STORIES_307_COVER, False, Issues.CS, 307, 4, 1966, 1, 10, 1965),
    ComicBookInfo(Titles.UNCLE_SCROOGE_64_COVER, False, Issues.US, 64, 7, 1966, 23, 12, 1965),
    ComicBookInfo(Titles.COMICS_AND_STORIES_309_COVER, False, Issues.CS, 309, 6, 1966, 2, 1, 1966),
    ComicBookInfo(Titles.UNCLE_SCROOGE_65_COVER, False, Issues.US, 65, 9, 1966, 27, 1, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_310_COVER, False, Issues.CS, 310, 7, 1966, 28, 1, 1966),
    ComicBookInfo(Titles.UNCLE_SCROOGE_66_COVER, False, Issues.US, 66, 11, 1966, 21, 3, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_313_COVER, False, Issues.CS, 313, 10, 1966, 6, 4, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_314_COVER, False, Issues.CS, 314, 11, 1966, 28, 4, 1966),
    ComicBookInfo(Titles.UNCLE_SCROOGE_70_COVER, False, Issues.US, 70, 7, 1967, 21, 5, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_315_COVER, False, Issues.CS, 315, 12, 1966, 2, 6, 1966),
    ComicBookInfo(Titles.DONALD_DUCK_111_COVER, False, Issues.DD, 111, 1, 1967, 9, 6, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_316_COVER, False, Issues.CS, 316, 1, 1967, 15, 6, 1966),
    ComicBookInfo(Titles.UNCLE_SCROOGE_68_COVER, False, Issues.US, 68, 3, 1967, 20, 7, 1966),
    ComicBookInfo(Titles.UNCLE_SCROOGE_69_COVER, False, Issues.US, 69, 5, 1967, 30, 9, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_319_COVER, False, Issues.CS, 319, 4, 1967, 30, 9, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_321_COVER, False, Issues.CS, 321, 6, 1967, 27, 10, 1966),
    ComicBookInfo(Titles.COMICS_AND_STORIES_322_COVER, False, Issues.CS, 322, 7, 1967, 15, 12, 1966),
    ComicBookInfo(Titles.UNCLE_SCROOGE_71_COVER, False, Issues.US, 71, 10, 1967, 18, 1, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_324_COVER, False, Issues.CS, 324, 9, 1967, 15, 2, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_326_COVER, False, Issues.CS, 326, 11, 1967, 25, 3, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_328_COVER, False, Issues.CS, 328, 1, 1968, 21, 6, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_329_COVER, False, Issues.CS, 329, 2, 1968, 11, 8, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_331_COVER, False, Issues.CS, 331, 4, 1968, 15, 9, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_332_COVER, False, Issues.CS, 332, 5, 1968, 9, 10, 1967),
    ComicBookInfo(Titles.COMICS_AND_STORIES_334_COVER, False, Issues.CS, 334, 7, 1968, 23, 1, 1968),
    ComicBookInfo(Titles.COMICS_AND_STORIES_341_COVER, False, Issues.CS, 341, 2, 1969, 7, 6, 1968),
    ComicBookInfo(Titles.COMICS_AND_STORIES_342_COVER, False, Issues.CS, 342, 3, 1969, 28, 8, 1968),
    ComicBookInfo(Titles.DONALD_DUCK_126_COVER, False, Issues.DD, 126, 7, 1969, 18, 12, 1968),
    ComicBookInfo(Titles.COMICS_AND_STORIES_350_COVER, False, Issues.CS, 350, 11, 1969, 12, 4, 1969),
    ComicBookInfo(Titles.COMICS_AND_STORIES_351_COVER, False, Issues.CS, 351, 12, 1969, 6, 5, 1969),
    ComicBookInfo(Titles.DAISY_AND_DONALD_25_COVER, False, Issues.EXTRAS, 25, 8, 1977, -1, -1, -1),
    ComicBookInfo(Titles.DONALD_DUCK_ALBUM_1_BACK_COVER, False, Issues.EXTRAS, 1, 8, 1963, -1, -1, -1),
    ComicBookInfo(Titles.HUEY_DEWEY_AND_LOUIE_JUNIOR_WOODCHUCKS_9_COVER, False, Issues.HDL, 9, 4, 1971, -1, -1, -1),
    ComicBookInfo(Titles.UNCLE_SCROOGE_40_BACK_COVER, False, Issues.US, 40, 1, 1963, -1, -1, -1),
    ComicBookInfo(Titles.COMICS_AND_STORIES_405_COVER, False, Issues.CS, 405, 6, 1974, -1, -1, -1),
    # Synthetic "All One-Pagers" collection - bundles every one-pager into one comic.
    ComicBookInfo(Titles.ALL_ONE_PAGERS, True, Issues.EXTRAS, 1, 1, 1982, 1, 1, 1982),
    # Synthetic "All Covers" collection - bundles every located cover into one comic.
    ComicBookInfo(Titles.ALL_COVERS, True, Issues.EXTRAS, 2, 1, 1982, 1, 1, 1982),
    # Not comics below!
    ComicBookInfo(Titles.GEORGE_LUCAS___AN_APPRECIATION, False, Issues.EXTRAS, 1, 1, 1983, 1, 1, 1983),
    ComicBookInfo(Titles.RICH_TOMMASO___ON_COLORING_BARKS, False, Issues.EXTRAS, 1, 1, 2011, 1, 1, 2011),
    ComicBookInfo(Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION, False, Issues.EXTRAS, 1, 1, 2011, 1, 1, 2011),
    ComicBookInfo(Titles.DON_AULT___LIFE_AMONG_THE_DUCKS, False, Issues.EXTRAS, 1, 1, 2014, 1, 1, 2014),
    ComicBookInfo(Titles.MAGGIE_THOMPSON___COMICS_READERS_FIND_COMIC_BOOK_GOLD, False, Issues.EXTRAS, 1, 1, 2025, 1, 1, 2025),
]
# fmt: on

assert len(BARKS_TITLE_INFO) == NUM_TITLES, f"{len(BARKS_TITLE_INFO)} != {NUM_TITLES}"

ONE_PAGERS = [
    Titles.IF_THE_HAT_FITS,
    Titles.FASHION_IN_FLIGHT,
    Titles.TURN_FOR_THE_WORSE,
    Titles.MACHINE_MIX_UP,
    Titles.BIRD_WATCHING,
    Titles.HORSESHOE_LUCK,
    Titles.BEAN_TAKEN,
    Titles.SORRY_TO_BE_SAFE,
    Titles.BEST_LAID_PLANS,
    Titles.GENUINE_ARTICLE_THE,
    Titles.JUMPING_TO_CONCLUSIONS,
    Titles.TRUE_TEST_THE,
    Titles.ORNAMENTS_ON_THE_WAY,
    Titles.TOO_FIT_TO_FIT,
    Titles.TUNNEL_VISION,
    Titles.SLEEPY_SITTERS,
    Titles.SLIPPERY_SHINE,
    Titles.FRACTIOUS_FUN,
    Titles.KING_SIZE_CONE,
    Titles.TOASTY_TOYS,
    Titles.NO_PLACE_TO_HIDE,
    Titles.TIED_DOWN_TOOLS,
    Titles.NO_NOISE_IS_GOOD_NOISE,
    Titles.NOISE_NULLIFIER,
    Titles.MATINEE_MADNESS,
    Titles.FETCHING_PRICE_A,
    Titles.TREEING_OFF,
    Titles.CHRISTMAS_KISS,
    Titles.PROJECTING_DESIRES,
    Titles.OSOGOOD_SILVER_POLISH,
    Titles.COFFEE_FOR_TWO,
    Titles.SOUPLINE_EIGHT,
    Titles.FULL_SERVICE_WINDOWS,
    Titles.RIGGED_UP_ROLLER,
    Titles.AWASH_IN_SUCCESS,
    Titles.STABLE_PRICES,
    Titles.ARMORED_RESCUE,
    Titles.CRAFTY_CORNER,
    Titles.PRANK_ABOVE_A,
    Titles.FRIGHTFUL_FACE,
    Titles.FARE_DELAY,
    Titles.MONEY_LADDER_THE,
    Titles.CHECKER_GAME_THE,
    Titles.BARBER_COLLEGE,
    Titles.FOLLOW_THE_RAINBOW,
    Titles.ITCHING_TO_SHARE,
    Titles.BALLET_EVASIONS,
    Titles.CHEAPEST_WEIGH_THE,
    Titles.BUM_STEER,
    Titles.HOSPITALITY_WEEK,
    Titles.MCDUCK_TAKES_A_DIVE,
    Titles.SLIPPERY_SIPPER,
    Titles.OIL_THE_NEWS,
    Titles.DIG_IT,
    Titles.MENTAL_FEE,
    Titles.TEMPER_TAMPERING,
    Titles.WRONG_NUMBER,
    Titles.DINER_DILEMMA,
    Titles.CASH_ON_THE_BRAIN,
    Titles.CLASSY_TAXI,
    Titles.BLANKET_INVESTMENT,
    Titles.EASY_MOWING,
    Titles.SKI_LIFT_LETDOWN,
    Titles.CAST_OF_THOUSANDS,
    Titles.COURTSIDE_HEATING,
    Titles.POWER_PLOWING,
    Titles.REMEMBER_THIS,
    Titles.DEEP_DECISION,
    Titles.SMASH_SUCCESS,
    Titles.LUNCHEON_LAMENT,
    Titles.COME_AS_YOU_ARE,
    Titles.ROUNDABOUT_HANDOUT,
    Titles.WATT_AN_OCCASION,
    Titles.DOUGHNUT_DARE,
    Titles.SWEAT_DEAL_A,
    Titles.ART_OF_SECURITY_THE,
    Titles.FASHION_FORECAST,
    Titles.MUSH,
    Titles.GOLD_RUSH,
    Titles.FIREFLIES_ARE_FREE,
    Titles.EARLY_TO_BUILD,
    Titles.CHINA_SHOP_SHAKEUP,
    Titles.BUFFO_OR_BUST,
    Titles.POUND_FOR_SOUND,
    Titles.FERTILE_ASSETS,
    Titles.BACKYARD_BONANZA,
    Titles.ALL_SEASON_HAT,
    Titles.EYES_HAVE_IT_THE,
    Titles.RELATIVE_REACTION,
    Titles.SECRET_BOOK_THE,
    Titles.TREE_TRICK,
    Titles.NET_WORTH,
    Titles.HISTORY_TOSSED,
    Titles.DOGGED_DETERMINATION,
    Titles.FORGOTTEN_PRECAUTION,
    Titles.BIG_BOBBER_THE,
    Titles.WINDFALL_OF_THE_MIND,
    Titles.RESCUE_ENHANCEMENT,
    Titles.GOING_TO_PIECES,
    Titles.HIGH_RIDER,
    Titles.THAT_SINKING_FEELING,
    Titles.BALMY_SWAMI_THE,
    Titles.WINDY_STORY_THE,
    Titles.ALL_CHOKED_UP,
    Titles.MOOLA_ON_THE_MOVE,
    Titles.THUMBS_UP,
    Titles.BILL_WIND,
    Titles.SLEEPIES_THE,
    Titles.LIGHTS_OUT,
    Titles.IMMOVABLE_MISER,
    Titles.KITTY_GO_ROUND,
    Titles.POOR_LOSER,
    Titles.CRAWLS_FOR_CASH,
    Titles.BIRD_CAMERA_THE,
    Titles.ODD_ORDER_THE,
    Titles.DAISYS_DAZED_DAYS,
    Titles.TIGHT_SHOES,
    Titles.FRAMED_MIRROR_THE,
    Titles.NEW_GIRL_THE,
    Titles.MONEY_HAT_THE,
    Titles.MOPPING_UP,
    Titles.CALL_OF_THE_WILD_THE,
    Titles.TALE_OF_THE_TAPE,
    Titles.HIS_SHINING_HOUR,
    Titles.SMALL_FRYERS,
    Titles.FALSE_FLATTERY,
    Titles.FRIENDLY_ENEMY,
    Titles.UNDERCOVER_GIRL,
    Titles.INVENTIVE_GENTLEMAN_THE,
    Titles.THRIFT_GIFT_A,
    Titles.NOSE_KNOWS_THE,
    Titles.OLD_TIMER_THE,
    Titles.MECHANIZED_MESS,
    Titles.UNCLE_SCROOGE___MONKEY_BUSINESS,
    Titles.COLLECTION_DAY,
    Titles.SEEING_IS_BELIEVING,
    Titles.PLAYMATES,
    Titles.RAGS_TO_RICHES,
    Titles.ART_APPRECIATION,
    Titles.FLOWERS_ARE_FLOWERS,
    Titles.GETTING_THE_BIRD,
    Titles.NEST_EGG_COLLECTOR,
    Titles.MILLION_DOLLAR_SHOWER,
    Titles.DUELING_TYCOONS,
    Titles.WISHFUL_EXCESS,
    Titles.SIDEWALK_OF_THE_MIND,
    Titles.NO_BARGAIN,
    Titles.UP_AND_AT_IT,
    Titles.FIREMAN_SCROOGE,
    Titles.SAVED_BY_THE_BAG,
    Titles.IT_HAPPENED_ONE_WINTER,
    Titles.TICKING_DETECTOR,
    Titles.LOCK_OUT_THE,
    Titles.BIGGER_THE_BEGGAR_THE,
    Titles.PLUMMETING_WITH_PRECISION,
    Titles.SNAKE_TAKE,
    Titles.LAUNDRY_FOR_LESS,
    Titles.LONG_DISTANCE_COLLISION,
    Titles.TOP_WAGES,
    Titles.DOWN_FOR_THE_COUNT,
    Titles.WASTED_WORDS,
]

# ONE_PAGERS is the only definition of which titles are one-pagers, so nothing else can
# be cross-checked against it to notice an entry going missing: TestOnePagerOrdering
# derives its reference order by filtering BARKS_TITLE_INFO *through* this list, and
# ONE_PAGER_LOCATIONS only covers the located ones. This count is that missing
# independent check - bump it deliberately when a one-pager is genuinely added.
NUM_ONE_PAGERS = 161
assert len(ONE_PAGERS) == NUM_ONE_PAGERS, f"{len(ONE_PAGERS)} != {NUM_ONE_PAGERS}"
assert len(set(ONE_PAGERS)) == NUM_ONE_PAGERS, "ONE_PAGERS has a duplicate entry"

# Every cover title, in BARKS_COVERS (submitted-date) order. Covers are assigned
# titles synthesized from their issue (see barks_covers.get_cover_title_str); like
# one-pagers they sit outside the main chronological story sequence, so the main
# submitted-order check and chrono year lists exempt them - their own submitted
# order is validated by check_cover_submitted_order instead.
COVERS: list[Titles] = [get_cover_title(cover) for cover in BARKS_COVERS]
COVERS_SET: frozenset[Titles] = frozenset(COVERS)

# Hand-authored location of each one-pager. Maps a one-pager `Titles` member to
# `(fantagraphics_volume, fantagraphics_page, original_issue_page)`:
#   * fantagraphics_volume / fantagraphics_page - where the page lives in the CBDL
#     volumes (drives the pre-baked "All One-Pagers" collection and the deep-link
#     from each one-pager's node). Both must be > 0 for the one-pager to count as
#     "located" (and thus appear in the collection / One Pagers series).
#   * original_issue_page - the page within the originally-published comic issue,
#     shown next to the issue in the bottom title panel. 0 means "not recorded yet".
#
# `_TODO` (== `(0, 0, 0)`) marks an unauthored entry; `_TODO` entries are skipped
# everywhere until given real Fantagraphics volume+page values.
_TODO = (0, 0, 0)
ONE_PAGER_LOCATIONS: dict[Titles, tuple[int, int, int]] = {
    Titles.IF_THE_HAT_FITS: (5, 123, 2),
    Titles.FASHION_IN_FLIGHT: (5, 26, 2),
    Titles.TURN_FOR_THE_WORSE: (5, 27, 35),
    Titles.MACHINE_MIX_UP: (5, 198, 36),
    Titles.BIRD_WATCHING: (6, 38, 2),
    Titles.HORSESHOE_LUCK: (6, 39, 35),
    Titles.BEAN_TAKEN: (6, 102, 36),
    Titles.SORRY_TO_BE_SAFE: (6, 103, 2),
    Titles.BEST_LAID_PLANS: (6, 176, 35),
    Titles.GENUINE_ARTICLE_THE: (6, 177, 36),
    Titles.JUMPING_TO_CONCLUSIONS: (7, 210, 2),
    Titles.TRUE_TEST_THE: (7, 211, 35),
    Titles.ORNAMENTS_ON_THE_WAY: (7, 212, 36),
    Titles.TOO_FIT_TO_FIT: (7, 213, 2),
    Titles.TUNNEL_VISION: (7, 216, 35),
    Titles.SLEEPY_SITTERS: (7, 214, 36),
    Titles.SLIPPERY_SHINE: (7, 215, 2),
    Titles.FRACTIOUS_FUN: (7, 240, 35),
    Titles.KING_SIZE_CONE: (7, 241, 36),
    Titles.NO_NOISE_IS_GOOD_NOISE: (8, 78, 132),
    Titles.TOASTY_TOYS: (8, 77, 2),
    Titles.NO_PLACE_TO_HIDE: (8, 107, 35),
    Titles.TIED_DOWN_TOOLS: (8, 108, 36),
    Titles.NOISE_NULLIFIER: (8, 141, 2),
    Titles.MATINEE_MADNESS: (8, 142, 51),
    Titles.FETCHING_PRICE_A: (8, 197, 52),
    Titles.TREEING_OFF: (11, 208, 2),
    Titles.CHRISTMAS_KISS: (11, 209, 35),
    Titles.PROJECTING_DESIRES: (11, 210, 36),
    Titles.OSOGOOD_SILVER_POLISH: (12, 40, 2),
    Titles.COFFEE_FOR_TWO: (12, 41, 35),
    Titles.SOUPLINE_EIGHT: (12, 42, 36),
    Titles.FULL_SERVICE_WINDOWS: (11, 108, 2),
    Titles.RIGGED_UP_ROLLER: (11, 109, 35),
    Titles.AWASH_IN_SUCCESS: (11, 142, 36),
    Titles.STABLE_PRICES: (11, 143, 2),
    Titles.ARMORED_RESCUE: (11, 196, 35),
    Titles.CRAFTY_CORNER: (11, 197, 36),
    Titles.PRANK_ABOVE_A: (13, 47, 2),
    Titles.FRIGHTFUL_FACE: (13, 188, 36),
    Titles.FARE_DELAY: (12, 43, 2),
    Titles.MONEY_LADDER_THE: (12, 76, 35),
    Titles.CHECKER_GAME_THE: (12, 77, 36),
    Titles.BARBER_COLLEGE: (12, 83, 2),
    Titles.FOLLOW_THE_RAINBOW: (12, 106, 35),
    Titles.ITCHING_TO_SHARE: (12, 107, 36),
    Titles.BALLET_EVASIONS: (12, 118, 2),
    Titles.CHEAPEST_WEIGH_THE: (12, 119, 35),
    Titles.BUM_STEER: (12, 152, 36),
    Titles.HOSPITALITY_WEEK: (12, 153, 2),
    Titles.MCDUCK_TAKES_A_DIVE: (12, 186, 35),
    Titles.SLIPPERY_SIPPER: (12, 187, 36),
    Titles.OIL_THE_NEWS: (12, 210, 2),
    Titles.DIG_IT: (12, 211, 35),
    Titles.MENTAL_FEE: (12, 222, 36),  # page offset extrapolated - verify
    Titles.TEMPER_TAMPERING: (14, 38, 2),
    Titles.WRONG_NUMBER: (14, 39, 35),
    Titles.DINER_DILEMMA: (14, 72, 36),
    Titles.CASH_ON_THE_BRAIN: (14, 73, 2),
    Titles.CLASSY_TAXI: (14, 96, 35),
    Titles.BLANKET_INVESTMENT: (14, 97, 36),
    Titles.EASY_MOWING: (14, 108, 2),
    Titles.SKI_LIFT_LETDOWN: (14, 109, 35),
    Titles.CAST_OF_THOUSANDS: (14, 134, 36),
    Titles.COURTSIDE_HEATING: (17, 37, 2),
    Titles.POWER_PLOWING: (17, 179, 36),  # page offset extrapolated - verify
    Titles.REMEMBER_THIS: (17, 38, 35),
    Titles.DEEP_DECISION: (14, 135, 2),
    Titles.SMASH_SUCCESS: (14, 144, 35),
    Titles.COME_AS_YOU_ARE: (14, 162, 35),
    Titles.ROUNDABOUT_HANDOUT: (14, 163, 36),
    Titles.WATT_AN_OCCASION: (14, 180, 2),
    Titles.DOUGHNUT_DARE: (14, 181, 35),
    Titles.SWEAT_DEAL_A: (14, 214, 36),  # page offset extrapolated - verify
    Titles.ART_OF_SECURITY_THE: (16, 27, 2),
    Titles.FASHION_FORECAST: (16, 57, 35),
    Titles.MUSH: (16, 58, 36),
    Titles.LUNCHEON_LAMENT: (14, 145, 2),
    Titles.GOLD_RUSH: (16, 59, 35),
    Titles.FIREFLIES_ARE_FREE: (16, 68, 36),
    Titles.EARLY_TO_BUILD: (16, 69, 2),
    Titles.CHINA_SHOP_SHAKEUP: (16, 99, 36),
    Titles.BUFFO_OR_BUST: (16, 90, 2),
    Titles.POUND_FOR_SOUND: (16, 91, 35),
    Titles.FERTILE_ASSETS: (16, 121, 2),
    Titles.BACKYARD_BONANZA: (16, 122, 35),
    Titles.ALL_SEASON_HAT: (16, 208, 0),  # page offset extrapolated - verify
    Titles.EYES_HAVE_IT_THE: (16, 123, 35),
    Titles.RELATIVE_REACTION: (16, 159, 35),
    Titles.SECRET_BOOK_THE: (16, 158, 0),
    Titles.TREE_TRICK: (16, 157, 2),
    Titles.NET_WORTH: (16, 187, 2),
    Titles.HISTORY_TOSSED: (20, 34, 2),
    Titles.DOGGED_DETERMINATION: (20, 95, 0),
    Titles.FORGOTTEN_PRECAUTION: (20, 68, 35),
    Titles.BIG_BOBBER_THE: (20, 36, 0),
    Titles.WINDFALL_OF_THE_MIND: (20, 67, 2),
    Titles.RESCUE_ENHANCEMENT: (20, 96, 0),
    Titles.GOING_TO_PIECES: (20, 127, 2),
    Titles.HIGH_RIDER: (20, 126, 0),
    Titles.THAT_SINKING_FEELING: (20, 124, 35),
    Titles.BALMY_SWAMI_THE: (20, 125, 35),
    Titles.WINDY_STORY_THE: (20, 128, 2),
    Titles.MOOLA_ON_THE_MOVE: (22, 29, 2),
    Titles.THUMBS_UP: (22, 51, 35),
    Titles.BILL_WIND: (22, 57, 0),
    Titles.SLEEPIES_THE: (22, 74, 35),
    Titles.LIGHTS_OUT: (22, 75, 35),
    Titles.IMMOVABLE_MISER: (22, 102, 0),
    Titles.KITTY_GO_ROUND: (22, 103, 0),
    Titles.POOR_LOSER: (22, 116, 0),
    Titles.CRAWLS_FOR_CASH: (22, 117, 0),
    Titles.ALL_CHOKED_UP: (22, 28, 0),
    Titles.BIRD_CAMERA_THE: (24, 87, 35),
    Titles.ODD_ORDER_THE: (24, 97, 36),
    Titles.DAISYS_DAZED_DAYS: (23, 150, 0),
    Titles.TIGHT_SHOES: (23, 70, 0),
    Titles.FRAMED_MIRROR_THE: (23, 128, 0),
    Titles.NEW_GIRL_THE: (23, 142, 0),
    Titles.MONEY_HAT_THE: (24, 27, 0),
    Titles.MOPPING_UP: (23, 175, 0),
    Titles.CALL_OF_THE_WILD_THE: (26, 156, 2),
    Titles.TALE_OF_THE_TAPE: (26, 164, 35),
    Titles.HIS_SHINING_HOUR: (26, 124, 36),
    # The five FC 1150 Daisy's Diary gags (Barks art).
    Titles.SMALL_FRYERS: (27, 36, 0),
    Titles.FALSE_FLATTERY: (27, 66, 0),
    Titles.FRIENDLY_ENEMY: (27, 118, 0),
    Titles.UNDERCOVER_GIRL: (27, 119, 0),
    Titles.INVENTIVE_GENTLEMAN_THE: (27, 120, 0),
    Titles.THRIFT_GIFT_A: (26, 26, 0),
    # The FC 1184 Gyro gags (Barks art).
    Titles.NOSE_KNOWS_THE: (28, 129, 0),
    Titles.OLD_TIMER_THE: (28, 137, 0),
    Titles.MECHANIZED_MESS: (28, 145, 0),
    Titles.UNCLE_SCROOGE___MONKEY_BUSINESS: (28, 24, 0),
    Titles.COLLECTION_DAY: (28, 25, 0),
    Titles.SEEING_IS_BELIEVING: (28, 35, 0),
    Titles.PLAYMATES: (28, 55, 0),
    Titles.RAGS_TO_RICHES: (28, 63, 0),
    Titles.ART_APPRECIATION: (28, 82, 0),
    Titles.FLOWERS_ARE_FLOWERS: (28, 83, 0),
    Titles.GETTING_THE_BIRD: (28, 111, 0),
    Titles.NEST_EGG_COLLECTOR: (28, 112, 0),
    Titles.MILLION_DOLLAR_SHOWER: _TODO,
    Titles.DUELING_TYCOONS: (30, 30, 0),
    Titles.WISHFUL_EXCESS: (30, 31, 0),
    Titles.SIDEWALK_OF_THE_MIND: (30, 121, 0),
    Titles.NO_BARGAIN: (30, 145, 0),
    Titles.UP_AND_AT_IT: (30, 171, 0),
    Titles.FIREMAN_SCROOGE: _TODO,
    Titles.SAVED_BY_THE_BAG: _TODO,
    Titles.TICKING_DETECTOR: _TODO,
    Titles.IT_HAPPENED_ONE_WINTER: _TODO,
    Titles.LOCK_OUT_THE: _TODO,
    Titles.BIGGER_THE_BEGGAR_THE: _TODO,
    Titles.PLUMMETING_WITH_PRECISION: _TODO,
    Titles.SNAKE_TAKE: _TODO,
    Titles.LAUNDRY_FOR_LESS: _TODO,
    Titles.LONG_DISTANCE_COLLISION: _TODO,
    Titles.TOP_WAGES: _TODO,
    Titles.DOWN_FOR_THE_COUNT: _TODO,
    Titles.WASTED_WORDS: _TODO,
}


def _get_located_loc(title: Titles) -> tuple[int, int, int] | None:
    """Return a one-pager's authored ``(volume, page, issue_page)``, or None.

    A title is "located" only when both its Fantagraphics volume and page are > 0;
    unauthored ``_TODO`` placeholders (and unknown titles) return None. This is the
    single gate every one-pager accessor below relies on.

    Args:
        title: The one-pager title.

    Returns:
        The location tuple, or None if the title has no authored location.

    """
    loc = ONE_PAGER_LOCATIONS.get(title)
    if loc is None or loc[0] <= 0 or loc[1] <= 0:
        return None
    return loc


def is_one_pager_located(title: Titles) -> bool:
    """Return whether a one-pager has an authored (volume, page) location.

    Args:
        title: The one-pager title to check.

    Returns:
        True if the title has a real location (both volume and page > 0).

    """
    return _get_located_loc(title) is not None


def get_located_one_pagers() -> list[Titles]:
    """Return one-pagers with an authored location, in chronological order.

    `ONE_PAGERS` is submitted-date ordered, gated by `TestOnePagerOrdering`. Its
    positions drive the collection's pre-baked page numbering, so reordering it
    requires re-running barks-stage-one-pagers.

    Returns:
        The located one-pager titles, ordered as in `ONE_PAGERS`.

    """
    return [t for t in ONE_PAGERS if is_one_pager_located(t)]


def get_one_pager_issue_page(title: Titles) -> int | None:
    """Return a one-pager's page within its originally-published comic issue.

    Args:
        title: The one-pager title.

    Returns:
        The 1-based original-issue page number, or None if not recorded (0) or the
        title has no location entry.

    """
    loc = _get_located_loc(title)
    if loc is None or loc[2] <= 0:
        return None
    return loc[2]


def get_one_pager_fanta_vol_and_page(title: Titles) -> tuple[int | None, int | None]:
    """Return a one-pager's volume and page within its Fantagraphics CBDL volume.

    Args:
        title: The one-pager title.

    Returns:
        The volume and page number within the Fantagraphics volume, or None if the title has
        no (located) entry.

    """
    loc = _get_located_loc(title)
    if loc is None:
        return None, None
    return loc[0], loc[1]


def get_one_pager_fanta_page(title: Titles) -> int | None:
    """Return a one-pager's page within its Fantagraphics CBDL volume.

    Args:
        title: The one-pager title.

    Returns:
        The page number within the Fantagraphics volume, or None if the title has
        no (located) entry.

    """
    return get_one_pager_fanta_vol_and_page(title)[1]


def get_one_pager_display_title(title: Titles) -> str:
    """Return a one-pager's display title: its issue plus its original-issue page.

    For example "Four Color #178, p. 2". Used for both the bottom title panel and
    the comic-reader window title (so they never drift). Falls back to just the
    issue name when the original-issue page is not recorded.

    Args:
        title: The one-pager title.

    Returns:
        The formatted display title.

    """
    comic_book_info = BARKS_TITLE_INFO[title]
    issue = comic_book_info.get_title_from_issue_name()
    issue_page = get_one_pager_issue_page(title)
    return f"{issue}, p. {issue_page}" if issue_page is not None else issue


def is_one_pager_collection(title: Titles) -> bool:
    """Return whether a title is the synthetic "All One-Pagers" collection."""
    return title == Titles.ALL_ONE_PAGERS


def is_covers_collection(title: Titles) -> bool:
    """Return whether a title is the synthetic "All Covers" collection."""
    return title == Titles.ALL_COVERS


# Page number of the first one-pager within the collection's nominal volume
# (FANTA_01). Chosen well above any real Fantagraphics volume's page count so the
# pre-baked "extra" pages never collide with real volume pages or fixes.
ONE_PAGER_COLLECTION_PAGE_BASE = 500


def get_one_pager_collection_pages() -> list[OriginalPage]:
    """Return the body pages making up the "All One-Pagers" collection.

    One `BODY` page per *located* one-pager, in chronological order. The pages are
    pre-baked offline as "extra" images in the collection's nominal volume
    (FANTA_01) override, numbered sequentially from
    `ONE_PAGER_COLLECTION_PAGE_BASE` so they never collide with that volume's real
    pages. The offline assembly script must use this same numbering.

    Returns:
        Ordered `OriginalPage` list; empty until one-pager locations are authored.

    """
    return get_collection_pages(
        ONE_PAGER_COLLECTION_PAGE_BASE, len(get_located_one_pagers()), PageType.BODY
    )


def get_one_pager_collection_page_num(title: Titles) -> int | None:
    """Return a one-pager's 1-based page position within the collection.

    Used to deep-link a one-pager's tree node to its page in the collection.

    Args:
        title: The one-pager title.

    Returns:
        The 1-based page number, or None if the one-pager has no authored location.

    """
    located = get_located_one_pagers()
    if title not in located:
        return None
    return located.index(title) + 1


# Nominal Fantagraphics volumes the synthetic collections are built as. Their staged
# "extra" pages live in these volumes' fixes dirs (read-write) rather than the
# read-only original dirs, so offline staging needs no permission changes.
ONE_PAGER_COLLECTION_VOLUME = 1
COVER_COLLECTION_VOLUME = 2


def get_one_pager_collection_slot(title: Titles) -> int | None:
    """Return the page number a one-pager is staged under in the collection's volume.

    This is the number its collection files are named by - 624, where
    `get_one_pager_collection_page_num` gives 125.

    Args:
        title: The one-pager title.

    Returns:
        The page number in `ONE_PAGER_COLLECTION_VOLUME`, or None if the one-pager has no
        authored location.

    """
    page_num = get_one_pager_collection_page_num(title)

    # Numbered as `get_one_pager_collection_pages` numbers the collection's pages.
    return None if page_num is None else ONE_PAGER_COLLECTION_PAGE_BASE + page_num - 1


def get_panel_override_home(volume: int, page_num: int) -> tuple[int, int]:
    """Return the volume and page that a page's hand-made panel overrides are kept under.

    That is the page itself, except for a one-pager staged in the collection: its
    overrides go in its own volume under its own page number, whichever of the two holds
    its restored page. The collection's page numbers shift whenever a one-pager is
    located or inserted, and an override filed under one would stay behind and be used for
    another one-pager.

    Args:
        volume: The Fantagraphics volume.
        page_num: The page in that volume.

    Returns:
        The volume and the page number to look for the overrides under.

    """
    if volume != ONE_PAGER_COLLECTION_VOLUME:
        return volume, page_num

    index = page_num - ONE_PAGER_COLLECTION_PAGE_BASE
    located = get_located_one_pagers()
    if not 0 <= index < len(located):
        return volume, page_num

    home_volume, home_page, _issue_page = ONE_PAGER_LOCATIONS[located[index]]

    return home_volume, home_page


def get_one_pager_file(title: Titles, get_volume_dir: Callable[[int], Path], suffix: str) -> Path:
    """Return a located one-pager's file in one of the per-volume trees, wherever it lives.

    A one-pager that belongs to a story in its home volume is processed with that story,
    so its files are in the home volume under its own page number. One that belongs to
    no story is processed only as part of "All One-Pagers", so its files are real files
    in the collection's volume under its collection page, and its home volume never has
    them - Vol 20 page 036, "The Big Bobber", is collection page 595. The home file is
    tried first, so an owned one-pager is found whether or not the collection is staged.

    Args:
        title: The one-pager title.
        get_volume_dir: The tree's per-volume directory, e.g.
            `ComicsDatabase.get_fantagraphics_restored_volume_image_dir`.
        suffix: What follows the page number in the file name, e.g. ".png" or ".svg.png".

    Returns:
        The home file if it exists, else the collection file if that exists, else the
        home file's path - so a report of a missing file names the home volume.

    Raises:
        ValueError: If the one-pager has no location in `ONE_PAGER_LOCATIONS`.

    """
    volume, page = get_one_pager_fanta_vol_and_page(title)
    collection_page = get_one_pager_collection_slot(title)
    if volume is None or page is None or collection_page is None:
        msg = f'One-pager "{title.name}" has no location in ONE_PAGER_LOCATIONS.'
        raise ValueError(msg)

    home_file = Path(get_volume_dir(volume)) / f"{page:03d}{suffix}"
    if home_file.exists():
        return home_file

    collection_file = (
        Path(get_volume_dir(ONE_PAGER_COLLECTION_VOLUME)) / f"{collection_page:03d}{suffix}"
    )

    return collection_file if collection_file.exists() else home_file


def get_collection_page_nums(volume: int) -> frozenset[int]:
    """Return the staged synthetic-collection page numbers for a Fantagraphics volume.

    The "All One-Pagers" (FANTA_01) and "All Covers" (FANTA_02) collections are staged
    as "extra" pages in their nominal volume's fixes dir, numbered from the relevant
    collection page base. The numbers are read back off the collection page lists
    rather than recomputed from the base, so this can never disagree with the pages
    that are actually built. Authoring a new one-pager or cover location extends the
    returned set automatically.

    Args:
        volume: Fantagraphics volume number.

    Returns:
        The staged page numbers, empty for volumes that host no collection.

    """
    if volume == ONE_PAGER_COLLECTION_VOLUME:
        pages = get_one_pager_collection_pages()
    elif volume == COVER_COLLECTION_VOLUME:
        pages = get_cover_collection_pages()
    else:
        return frozenset()

    return frozenset(int(page.page_filenames) for page in pages)


USEFUL_TITLES = {
    Titles.HORSERADISH_STORY_THE: "Uncle Scrooge #3",
    Titles.ROUND_MONEY_BIN_THE: "Uncle Scrooge #3",
    Titles.ROSCOE_THE_ROBOT: GYRO_GEARLOOSE,
    Titles.TRAPPED_LIGHTNING: GYRO_GEARLOOSE,
    Titles.CAT_BOX_THE: GYRO_GEARLOOSE,
    Titles.FISHING_MYSTERY: GYRO_GEARLOOSE,
    Titles.FORECASTING_FOLLIES: GYRO_GEARLOOSE,
    Titles.GETTING_THOR: GYRO_GEARLOOSE,
    Titles.GYRO_BUILDS_A_BETTER_HOUSE: GYRO_GEARLOOSE,
    Titles.GYRO_GOES_FOR_A_DIP: GYRO_GEARLOOSE,
    Titles.HOUSE_ON_CYCLONE_HILL_THE: GYRO_GEARLOOSE,
    Titles.FORBIDIUM_MONEY_BIN_THE: "Uncle Scrooge and Gyro",
    Titles.WISHING_WELL_THE: GYRO_GEARLOOSE,
    Titles.KNOW_IT_ALL_MACHINE_THE: GYRO_GEARLOOSE,
    Titles.SURE_FIRE_GOLD_FINDER_THE: GYRO_GEARLOOSE,
}

NON_COMIC_TITLES = [
    Titles.RICH_TOMMASO___ON_COLORING_BARKS,
    Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION,
    Titles.DON_AULT___LIFE_AMONG_THE_DUCKS,
    Titles.MAGGIE_THOMPSON___COMICS_READERS_FIND_COMIC_BOOK_GOLD,
    Titles.GEORGE_LUCAS___AN_APPRECIATION,
]

# Synthetic titles that are not real Barks stories: they have no payment record and
# no natural chronological position, so they are exempt from those data-integrity
# checks. (Unlike NON_COMIC_TITLES, these are readable comics, so they are kept out
# of NON_COMIC_TITLES to avoid the article-routing/display semantics attached to it.)
SYNTHETIC_TITLES = [
    Titles.ALL_ONE_PAGERS,
    Titles.ALL_COVERS,
]

# The titles whose submission date nobody recorded: it was chosen to put them in order. The
# comment above each one's row says how.
GUESSED_SUBMITTED_DATES: frozenset[Titles] = frozenset(
    {
        Titles.COMICS_AND_STORIES_137_COVER,
        Titles.COMICS_AND_STORIES_138_COVER,
        Titles.COMICS_AND_STORIES_140_COVER,
        Titles.COMICS_AND_STORIES_142_COVER,
        Titles.UNCLE_SCROOGE_6_COVER,
        Titles.UNCLE_SCROOGE_16_COVER,
    }
)

# The essays and the collections have no title page: nothing in their ini files is a
# TITLE page, so no title is lettered for them.
TITLES_WITHOUT_TITLE_PAGE = frozenset(
    ENUM_TO_STR_TITLE[title] for title in [*NON_COMIC_TITLES, *SYNTHETIC_TITLES]
)

# A filename cannot hold every character a title can ("Fun? What's That?"), so those
# titles' files go by `get_safe_file_title`. Both maps follow from it and the title list:
# a new title with such a character needs no entry here.
TITLE_TO_FILENAME_SPECIAL_CASE_MAP: dict[str, str] = {
    title: get_safe_file_title(title)
    for title in ENUM_TO_STR_TITLE
    if get_safe_file_title(title) != title
}
FILENAME_TO_TITLE_SPECIAL_CASE_MAP: dict[str, str] = {
    filename: title for title, filename in TITLE_TO_FILENAME_SPECIAL_CASE_MAP.items()
}
assert len(FILENAME_TO_TITLE_SPECIAL_CASE_MAP) == len(TITLE_TO_FILENAME_SPECIAL_CASE_MAP), (
    "Two titles have the same filename."
)
assert FILENAME_TO_TITLE_SPECIAL_CASE_MAP.keys().isdisjoint(ENUM_TO_STR_TITLE), (
    "A title's filename is another title."
)


def check_story_submitted_order(title_list: list[ComicBookInfo]) -> None:
    """Check that a list of ComicBookInfo is in valid submitted-date and chronological order.

    Args:
        title_list: List of ComicBookInfo entries to validate.

    Raises:
        RuntimeError: If any entry has an invalid submission month, an out-of-order
            submission date, or an out-of-order chronological number.

    """
    prev_chronological_number = 0
    prev_title: ComicBookInfo | None = None
    prev_submitted_date = date(1940, 1, 1)
    for title in title_list:
        if title.title in SYNTHETIC_TITLES:
            # Synthetic collections have no real submission date - skip ordering.
            continue
        if title.title in COVERS_SET:
            # Covers sit outside the story sequence (and some have no recorded
            # submission date) - skip ordering.
            continue
        if not JAN <= title.submitted_month <= DEC:
            msg = f'"{title}": Invalid submission month: {title.submitted_month}.'
            raise RuntimeError(msg)
        submitted_day = 1 if title.submitted_day == -1 else title.submitted_day
        submitted_date = date(
            title.submitted_year,
            title.submitted_month,
            submitted_day,
        )
        if prev_submitted_date > submitted_date:
            assert prev_title is not None
            msg = (
                f'"{title}": Out of order submitted date {submitted_date}.'
                f' Previous entry: "{prev_title.get_title_str()}" - {prev_submitted_date}.'
            )
            raise RuntimeError(msg)
        chronological_number = title.chronological_number
        if prev_chronological_number >= chronological_number:
            assert prev_title is not None
            msg = (
                f'"{title}": Out of order chronological number {chronological_number}.'
                f' Previous title: "{prev_title.get_title_str()}"'
                f" with chronological number {prev_chronological_number}."
            )
            raise RuntimeError(msg)
        prev_title = title
        prev_submitted_date = submitted_date
        prev_chronological_number = chronological_number


def check_cover_submitted_order(title_list: list[ComicBookInfo]) -> None:
    """Check that the cover titles are in valid submitted-date order.

    Covers form their own sequence (separate from the main story run, which is why
    they are skipped by check_story_submitted_order). Iterating the cover members
    in list order, every dated cover (submitted_month != -1) must have a valid
    month and a non-decreasing submitted date; the fully-undated covers
    (submitted_month == -1) must all come after every dated cover.

    Args:
        title_list: List of ComicBookInfo entries; non-cover entries are ignored.

    Raises:
        RuntimeError: If a dated cover appears after an undated one, or has an
            invalid submission month or an out-of-order submitted date.

    """
    prev_title: ComicBookInfo | None = None
    prev_submitted_date = date(1940, 1, 1)
    seen_undated = False
    for title in title_list:
        if title.title not in COVERS_SET:
            continue
        if title.submitted_month == -1:
            seen_undated = True
            continue
        if seen_undated:
            msg = (
                f'"{title}": Dated cover appears after an undated cover.'
                f' Previous entry: "{prev_title.get_title_str() if prev_title else "?"}".'
            )
            raise RuntimeError(msg)
        if not JAN <= title.submitted_month <= DEC:
            msg = f'"{title}": Invalid submission month: {title.submitted_month}.'
            raise RuntimeError(msg)
        submitted_day = 1 if title.submitted_day == -1 else title.submitted_day
        submitted_date = date(title.submitted_year, title.submitted_month, submitted_day)
        if prev_submitted_date > submitted_date:
            assert prev_title is not None
            msg = (
                f'"{title}": Out of order submitted date {submitted_date}.'
                f' Previous entry: "{prev_title.get_title_str()}" - {prev_submitted_date}.'
            )
            raise RuntimeError(msg)
        prev_title = title
        prev_submitted_date = submitted_date


def is_non_comic_title(title_str: str) -> bool:
    """Return True if the given title string corresponds to a non-comic title.

    Args:
        title_str: The title string to look up.

    Returns:
        True if the title is in NON_COMIC_TITLES, False otherwise.

    """
    return STR_TITLE_TO_ENUM[title_str] in NON_COMIC_TITLES


def get_filename_from_title(title: Titles, ext: str) -> str:
    """Return the filename for a given title enum member."""
    return get_filename_from_title_str(ENUM_TO_STR_TITLE[title], ext)


def get_filename_from_title_str(title_str: str, ext: str) -> str:
    """Return the filename for a given title string."""
    return TITLE_TO_FILENAME_SPECIAL_CASE_MAP.get(title_str, title_str) + ext


# A file extension: a dot, then a few letters or digits, at the end of a name. The tail of
# a title after its dot ("Mr. Private Eye") has a space, so it is not taken for one.
_FILE_EXTENSION = re.compile(r"(?<=.)\.[A-Za-z0-9]{1,5}$")


def get_title_str_from_filename(filename: str | PanelPath) -> str:
    """Return the title a title's file or directory is named after.

    The name alone decides: nothing is asked of the disk, so a directory that does not
    exist yet, or a bare name, gives the same answer as a real path.

    Args:
        filename: A title's ini, image or directory, as a path or a name.

    Returns:
        The title, with any file extension dropped and the characters a filename
        cannot hold put back.

    """
    path: PanelPath = Path(filename) if isinstance(filename, str) else filename

    # Not 'stem': a title may contain a '.', and a directory has no extension to drop.
    name = _FILE_EXTENSION.sub("", path.name)

    return FILENAME_TO_TITLE_SPECIAL_CASE_MAP.get(name, name)

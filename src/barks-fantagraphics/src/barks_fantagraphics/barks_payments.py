# ruff: noqa: E501, T201, ERA001

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from dateutil.relativedelta import relativedelta

from .barks_bibliography import TITLE_TO_BIB_ENTRY
from .barks_titles import ENUM_TO_STR_TITLE, Titles
from .comic_book_info import (
    BARKS_TITLE_INFO,
    COVERS_SET,
    NON_COMIC_TITLES,
    ONE_PAGERS,
    SYNTHETIC_TITLES,
)


@dataclass(frozen=True, slots=True)
class PaymentInfo:
    """What Barks was paid for a title, for how many pages, and when it was accepted.

    The amounts are from the payment tables at www.cbarks.dk. A payment of -1.0 is one
    nobody has a figure for; none is zero, which would say he worked for nothing.
    """

    title: Titles
    num_pages: int
    accepted_day: int
    accepted_month: int
    accepted_year: int
    payment: float


# fmt: off
BARKS_PAYMENTS = {
    Titles.DONALD_DUCK_FINDS_PIRATE_GOLD: PaymentInfo(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, 64, 21, 5, 1942, 320.0),
    Titles.VICTORY_GARDEN_THE: PaymentInfo(Titles.VICTORY_GARDEN_THE, 10, 23, 11, 1942, 126.25),
    Titles.RABBITS_FOOT_THE: PaymentInfo(Titles.RABBITS_FOOT_THE, 10, 14, 1, 1943, 150.0),
    Titles.LIFEGUARD_DAZE: PaymentInfo(Titles.LIFEGUARD_DAZE, 10, 29, 1, 1943, 152.49),
    Titles.GOOD_DEEDS: PaymentInfo(Titles.GOOD_DEEDS, 10, 24, 2, 1943, 150.0),
    Titles.LIMBER_W_GUEST_RANCH_THE: PaymentInfo(Titles.LIMBER_W_GUEST_RANCH_THE, 10, 19, 3, 1943, 150.0),
    Titles.MIGHTY_TRAPPER_THE: PaymentInfo(Titles.MIGHTY_TRAPPER_THE, 10, 20, 4, 1943, 150.0),
    Titles.DONALD_DUCK_AND_THE_MUMMYS_RING: PaymentInfo(Titles.DONALD_DUCK_AND_THE_MUMMYS_RING, 28, 10, 5, 1943, 420.0),
    Titles.HARD_LOSER_THE: PaymentInfo(Titles.HARD_LOSER_THE, 10, 10, 5, 1943, 150.0),
    Titles.TOO_MANY_PETS: PaymentInfo(Titles.TOO_MANY_PETS, 26, 29, 5, 1943, 390.0),
    Titles.GOOD_NEIGHBORS: PaymentInfo(Titles.GOOD_NEIGHBORS, 10, 22, 6, 1943, 150.0),
    Titles.SALESMAN_DONALD: PaymentInfo(Titles.SALESMAN_DONALD, 10, 23, 7, 1943, 150.0),
    Titles.SNOW_FUN: PaymentInfo(Titles.SNOW_FUN, 10, 28, 8, 1943, 150.0),
    Titles.DUCK_IN_THE_IRON_PANTS_THE: PaymentInfo(Titles.DUCK_IN_THE_IRON_PANTS_THE, 10, 22, 9, 1943, 150.0),
    Titles.KITE_WEATHER: PaymentInfo(Titles.KITE_WEATHER, 7, 20, 10, 1943, 160.0),
    Titles.THREE_DIRTY_LITTLE_DUCKS: PaymentInfo(Titles.THREE_DIRTY_LITTLE_DUCKS, 10, 4, 12, 1943, 215.0),
    Titles.MAD_CHEMIST_THE: PaymentInfo(Titles.MAD_CHEMIST_THE, 10, 30, 12, 1943, 215.0),
    Titles.RIVAL_BOATMEN: PaymentInfo(Titles.RIVAL_BOATMEN, 10, 19, 1, 1944, 215.0),
    Titles.CAMERA_CRAZY: PaymentInfo(Titles.CAMERA_CRAZY, 10, 29, 2, 1944, 215.0),
    Titles.FARRAGUT_THE_FALCON: PaymentInfo(Titles.FARRAGUT_THE_FALCON, 10, 4, 4, 1944, 215.0),
    Titles.PURLOINED_PUTTY_THE: PaymentInfo(Titles.PURLOINED_PUTTY_THE, 10, 26, 4, 1944, 215.0),
    Titles.HIGH_WIRE_DAREDEVILS: PaymentInfo(Titles.HIGH_WIRE_DAREDEVILS, 10, 26, 5, 1944, 215.0),
    Titles.TEN_CENTS_WORTH_OF_TROUBLE: PaymentInfo(Titles.TEN_CENTS_WORTH_OF_TROUBLE, 10, 23, 6, 1944, 215.0),
    Titles.DONALDS_BAY_LOT: PaymentInfo(Titles.DONALDS_BAY_LOT, 10, 27, 7, 1944, 215.0),
    Titles.FROZEN_GOLD: PaymentInfo(Titles.FROZEN_GOLD, 24, 9, 8, 1944, 516.0),
    Titles.THIEVERY_AFOOT: PaymentInfo(Titles.THIEVERY_AFOOT, 10, 28, 8, 1944, 215.0),
    Titles.MYSTERY_OF_THE_SWAMP: PaymentInfo(Titles.MYSTERY_OF_THE_SWAMP, 24, 23, 9, 1944, 516.0),
    Titles.TRAMP_STEAMER_THE: PaymentInfo(Titles.TRAMP_STEAMER_THE, 10, 6, 10, 1944, 215.0),
    Titles.LONG_RACE_TO_PUMPKINBURG_THE: PaymentInfo(Titles.LONG_RACE_TO_PUMPKINBURG_THE, 10, 27, 10, 1944, 215.0),
    Titles.WEBFOOTED_WRANGLER: PaymentInfo(Titles.WEBFOOTED_WRANGLER, 10, 1, 12, 1944, 215.0),
    Titles.ICEBOX_ROBBER_THE: PaymentInfo(Titles.ICEBOX_ROBBER_THE, 10, 6, 1, 1945, 215.0),
    Titles.PECKING_ORDER: PaymentInfo(Titles.PECKING_ORDER, 10, 2, 2, 1945, 215.0),
    Titles.TAMING_THE_RAPIDS: PaymentInfo(Titles.TAMING_THE_RAPIDS, 8, 9, 3, 1945, 255.0),
    Titles.DAYS_AT_THE_LAZY_K: PaymentInfo(Titles.DAYS_AT_THE_LAZY_K, 8, 3, 4, 1945, 255.0),
    Titles.RIDDLE_OF_THE_RED_HAT_THE: PaymentInfo(Titles.RIDDLE_OF_THE_RED_HAT_THE, 11, 27, 4, 1945, 290.5),
    Titles.EYES_IN_THE_DARK: PaymentInfo(Titles.EYES_IN_THE_DARK, 10, 12, 5, 1945, 305.0),
    Titles.THUG_BUSTERS: PaymentInfo(Titles.THUG_BUSTERS, 8, 31, 5, 1945, 228.45),
    Titles.GREAT_SKI_RACE_THE: PaymentInfo(Titles.GREAT_SKI_RACE_THE, 10, 27, 6, 1945, 225.0),
    Titles.FIREBUG_THE: PaymentInfo(Titles.FIREBUG_THE, 13, 19, 7, 1945, 378.0),
    Titles.TEN_DOLLAR_DITHER: PaymentInfo(Titles.TEN_DOLLAR_DITHER, 10, 2, 8, 1945, 225.0),
    Titles.DONALD_DUCKS_BEST_CHRISTMAS: PaymentInfo(Titles.DONALD_DUCKS_BEST_CHRISTMAS, 8, 31, 8, 1945, 223.0),
    Titles.SILENT_NIGHT: PaymentInfo(Titles.SILENT_NIGHT, 10, 31, 8, 1945, 225.0),
    Titles.DONALD_TAMES_HIS_TEMPER: PaymentInfo(Titles.DONALD_TAMES_HIS_TEMPER, 10, 19, 9, 1945, 225.0),
    Titles.SINGAPORE_JOE: PaymentInfo(Titles.SINGAPORE_JOE, 10, 4, 10, 1945, 225.0),
    Titles.MASTER_ICE_FISHER: PaymentInfo(Titles.MASTER_ICE_FISHER, 10, 27, 10, 1945, 225.0),
    Titles.JET_RESCUE: PaymentInfo(Titles.JET_RESCUE, 10, 23, 11, 1945, 225.0),
    Titles.DONALDS_MONSTER_KITE: PaymentInfo(Titles.DONALDS_MONSTER_KITE, 10, 4, 1, 1946, 225.0),
    Titles.TERROR_OF_THE_RIVER_THE: PaymentInfo(Titles.TERROR_OF_THE_RIVER_THE, 28, 25, 1, 1946, 630.0),
    Titles.SEALS_ARE_SO_SMART: PaymentInfo(Titles.SEALS_ARE_SO_SMART, 10, 25, 1, 1946, 225.0),
    Titles.BICEPS_BLUES: PaymentInfo(Titles.BICEPS_BLUES, 10, 1, 2, 1946, 225.0),
    Titles.SMUGSNORKLE_SQUATTIE_THE: PaymentInfo(Titles.SMUGSNORKLE_SQUATTIE_THE, 10, 28, 2, 1946, 225.0),
    Titles.SANTAS_STORMY_VISIT: PaymentInfo(Titles.SANTAS_STORMY_VISIT, 8, 8, 3, 1946, 187.0),
    Titles.SWIMMING_SWINDLERS: PaymentInfo(Titles.SWIMMING_SWINDLERS, 10, 26, 3, 1946, 230.0),
    Titles.PLAYIN_HOOKEY: PaymentInfo(Titles.PLAYIN_HOOKEY, 10, 25, 4, 1946, 230.0),
    Titles.GOLD_FINDER_THE: PaymentInfo(Titles.GOLD_FINDER_THE, 10, 27, 5, 1946, 230.0),
    Titles.BILL_COLLECTORS_THE: PaymentInfo(Titles.BILL_COLLECTORS_THE, 10, 14, 6, 1946, 230.0),
    Titles.TURKEY_RAFFLE: PaymentInfo(Titles.TURKEY_RAFFLE, 10, 8, 7, 1946, 230.0),
    Titles.MAHARAJAH_DONALD: PaymentInfo(Titles.MAHARAJAH_DONALD, 28, 20, 8, 1946, 644.0),
    Titles.CANTANKEROUS_CAT_THE: PaymentInfo(Titles.CANTANKEROUS_CAT_THE, 10, 29, 8, 1946, 230.0),
    Titles.DONALD_DUCKS_ATOM_BOMB: PaymentInfo(Titles.DONALD_DUCKS_ATOM_BOMB, 30, 9, 9, 1946, 276.0),
    Titles.GOING_BUGGY: PaymentInfo(Titles.GOING_BUGGY, 10, 25, 9, 1946, 230.0),
    Titles.PEACEFUL_HILLS_THE: PaymentInfo(Titles.PEACEFUL_HILLS_THE, 2, 4, 10, 1946, 46.0),
    Titles.JAM_ROBBERS: PaymentInfo(Titles.JAM_ROBBERS, 10, 28, 10, 1946, 230.0),
    Titles.PICNIC_TRICKS: PaymentInfo(Titles.PICNIC_TRICKS, 10, 18, 11, 1946, 230.0),
    Titles.VOLCANO_VALLEY: PaymentInfo(Titles.VOLCANO_VALLEY, 30, 9, 12, 1946, 690.0),
    Titles.IF_THE_HAT_FITS: PaymentInfo(Titles.IF_THE_HAT_FITS, 1, 30, 12, 1946, 25.0),
    Titles.DONALDS_POSY_PATCH: PaymentInfo(Titles.DONALDS_POSY_PATCH, 10, 10, 1, 1947, 230.0),
    Titles.DONALD_MINES_HIS_OWN_BUSINESS: PaymentInfo(Titles.DONALD_MINES_HIS_OWN_BUSINESS, 10, 28, 1, 1947, 250.0),
    Titles.MAGICAL_MISERY: PaymentInfo(Titles.MAGICAL_MISERY, 10, 19, 2, 1947, 250.0),
    Titles.THREE_GOOD_LITTLE_DUCKS: PaymentInfo(Titles.THREE_GOOD_LITTLE_DUCKS, 8, 28, 2, 1947, 200.0),
    Titles.VACATION_MISERY: PaymentInfo(Titles.VACATION_MISERY, 10, 19, 3, 1947, 250.0),
    Titles.ADVENTURE_DOWN_UNDER: PaymentInfo(Titles.ADVENTURE_DOWN_UNDER, 25, 4, 4, 1947, 625.0),
    Titles.GHOST_OF_THE_GROTTO_THE: PaymentInfo(Titles.GHOST_OF_THE_GROTTO_THE, 26, 15, 4, 1947, 650.0),
    Titles.WALTZ_KING_THE: PaymentInfo(Titles.WALTZ_KING_THE, 10, 1, 5, 1947, 250.0),
    Titles.MASTERS_OF_MELODY_THE: PaymentInfo(Titles.MASTERS_OF_MELODY_THE, 10, 15, 5, 1947, 250.0),
    Titles.FIREMAN_DONALD: PaymentInfo(Titles.FIREMAN_DONALD, 10, 23, 6, 1947, 250.0),
    Titles.CHRISTMAS_ON_BEAR_MOUNTAIN: PaymentInfo(Titles.CHRISTMAS_ON_BEAR_MOUNTAIN, 20, 22, 7, 1947, 500.0),
    Titles.FASHION_IN_FLIGHT: PaymentInfo(Titles.FASHION_IN_FLIGHT, 1, 22, 7, 1947, 30.0),
    Titles.TURN_FOR_THE_WORSE: PaymentInfo(Titles.TURN_FOR_THE_WORSE, 1, 22, 7, 1947, 30.0),
    Titles.MACHINE_MIX_UP: PaymentInfo(Titles.MACHINE_MIX_UP, 1, 22, 7, 1947, 30.0),
    Titles.TERRIBLE_TURKEY_THE: PaymentInfo(Titles.TERRIBLE_TURKEY_THE, 10, 31, 7, 1947, 250.0),
    Titles.WINTERTIME_WAGER: PaymentInfo(Titles.WINTERTIME_WAGER, 10, 15, 8, 1947, 250.0),
    Titles.WATCHING_THE_WATCHMAN: PaymentInfo(Titles.WATCHING_THE_WATCHMAN, 10, 4, 9, 1947, 250.0),
    Titles.DARKEST_AFRICA: PaymentInfo(Titles.DARKEST_AFRICA, 22, 26, 9, 1947, 550.0),
    Titles.WIRED: PaymentInfo(Titles.WIRED, 10, 9, 10, 1947, 250.0),
    Titles.GOING_APE: PaymentInfo(Titles.GOING_APE, 10, 28, 10, 1947, 250.0),
    Titles.OLD_CASTLES_SECRET_THE: PaymentInfo(Titles.OLD_CASTLES_SECRET_THE, 32, 3, 12, 1947, 800.0),
    Titles.SPOIL_THE_ROD: PaymentInfo(Titles.SPOIL_THE_ROD, 10, 30, 12, 1947, 250.0),
    Titles.BIRD_WATCHING: PaymentInfo(Titles.BIRD_WATCHING, 1, 6, 1, 1948, 30.0),
    Titles.HORSESHOE_LUCK: PaymentInfo(Titles.HORSESHOE_LUCK, 1, 6, 1, 1948, 30.0),
    Titles.BEAN_TAKEN: PaymentInfo(Titles.BEAN_TAKEN, 1, 6, 1, 1948, 30.0),
    Titles.ROCKET_RACE_TO_THE_MOON: PaymentInfo(Titles.ROCKET_RACE_TO_THE_MOON, 10, 16, 1, 1948, 250.0),
    Titles.DONALD_OF_THE_COAST_GUARD: PaymentInfo(Titles.DONALD_OF_THE_COAST_GUARD, 10, 3, 2, 1948, 250.0),
    Titles.GLADSTONE_RETURNS: PaymentInfo(Titles.GLADSTONE_RETURNS, 10, 19, 2, 1948, 250.0),
    Titles.SHERIFF_OF_BULLET_VALLEY: PaymentInfo(Titles.SHERIFF_OF_BULLET_VALLEY, 32, 16, 3, 1948, 800.0),
    Titles.LINKS_HIJINKS: PaymentInfo(Titles.LINKS_HIJINKS, 10, 25, 3, 1948, 250.0),
    Titles.SORRY_TO_BE_SAFE: PaymentInfo(Titles.SORRY_TO_BE_SAFE, 1, 22, 4, 1948, 30.0),
    Titles.BEST_LAID_PLANS: PaymentInfo(Titles.BEST_LAID_PLANS, 1, 22, 4, 1948, 30.0),
    Titles.GENUINE_ARTICLE_THE: PaymentInfo(Titles.GENUINE_ARTICLE_THE, 1, 22, 4, 1948, 30.0),
    Titles.PEARLS_OF_WISDOM: PaymentInfo(Titles.PEARLS_OF_WISDOM, 10, 29, 4, 1948, 250.0),
    Titles.FOXY_RELATIONS: PaymentInfo(Titles.FOXY_RELATIONS, 10, 28, 5, 1948, 250.0),
    Titles.CRAZY_QUIZ_SHOW_THE: PaymentInfo(Titles.CRAZY_QUIZ_SHOW_THE, 10, 10, 6, 1948, 225.0),
    Titles.GOLDEN_CHRISTMAS_TREE_THE: PaymentInfo(Titles.GOLDEN_CHRISTMAS_TREE_THE, 20, 30, 6, 1948, 600.0),
    Titles.TOYLAND: PaymentInfo(Titles.TOYLAND, 8, 8, 7, 1948, 180.0),
    Titles.JUMPING_TO_CONCLUSIONS: PaymentInfo(Titles.JUMPING_TO_CONCLUSIONS, 1, 22, 7, 1948, 25.0),
    Titles.TRUE_TEST_THE: PaymentInfo(Titles.TRUE_TEST_THE, 1, 22, 7, 1948, 25.0),
    Titles.ORNAMENTS_ON_THE_WAY: PaymentInfo(Titles.ORNAMENTS_ON_THE_WAY, 1, 22, 7, 1948, 25.0),
    Titles.TRUANT_OFFICER_DONALD: PaymentInfo(Titles.TRUANT_OFFICER_DONALD, 10, 29, 7, 1948, 250.0),
    Titles.DONALD_DUCKS_WORST_NIGHTMARE: PaymentInfo(Titles.DONALD_DUCKS_WORST_NIGHTMARE, 10, 26, 8, 1948, 250.0),
    Titles.PIZEN_SPRING_DUDE_RANCH: PaymentInfo(Titles.PIZEN_SPRING_DUDE_RANCH, 10, 9, 9, 1948, 225.0),
    Titles.RIVAL_BEACHCOMBERS: PaymentInfo(Titles.RIVAL_BEACHCOMBERS, 10, 23, 9, 1948, 250.0),
    Titles.LOST_IN_THE_ANDES: PaymentInfo(Titles.LOST_IN_THE_ANDES, 32, 14, 10, 1948, 800.0),
    Titles.TOO_FIT_TO_FIT: PaymentInfo(Titles.TOO_FIT_TO_FIT, 1, 24, 11, 1948, 30.0),
    Titles.TUNNEL_VISION: PaymentInfo(Titles.TUNNEL_VISION, 1, 24, 11, 1948, 30.0),
    Titles.SLEEPY_SITTERS: PaymentInfo(Titles.SLEEPY_SITTERS, 1, 24, 11, 1948, 30.0),
    Titles.SUNKEN_YACHT_THE: PaymentInfo(Titles.SUNKEN_YACHT_THE, 10, 24, 11, 1948, 225.0),
    Titles.RACE_TO_THE_SOUTH_SEAS: PaymentInfo(Titles.RACE_TO_THE_SOUTH_SEAS, 22, 15, 12, 1948, 550.0),
    Titles.MANAGING_THE_ECHO_SYSTEM: PaymentInfo(Titles.MANAGING_THE_ECHO_SYSTEM, 10, 13, 1, 1949, 250.0),
    Titles.PLENTY_OF_PETS: PaymentInfo(Titles.PLENTY_OF_PETS, 10, 27, 1, 1949, 250.0),
    Titles.VOODOO_HOODOO: PaymentInfo(Titles.VOODOO_HOODOO, 32, 3, 3, 1949, 800.0),
    Titles.SLIPPERY_SHINE: PaymentInfo(Titles.SLIPPERY_SHINE, 1, 17, 3, 1949, 20.0),
    Titles.FRACTIOUS_FUN: PaymentInfo(Titles.FRACTIOUS_FUN, 1, 17, 3, 1949, 20.0),
    Titles.KING_SIZE_CONE: PaymentInfo(Titles.KING_SIZE_CONE, 1, 17, 3, 1949, 20.0),
    Titles.SUPER_SNOOPER: PaymentInfo(Titles.SUPER_SNOOPER, 10, 22, 3, 1949, 250.0),
    Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE: PaymentInfo(Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE, 10, 14, 4, 1949, 250.0),
    Titles.DOWSING_DUCKS: PaymentInfo(Titles.DOWSING_DUCKS, 10, 28, 4, 1949, 250.0),
    Titles.GOLDILOCKS_GAMBIT_THE: PaymentInfo(Titles.GOLDILOCKS_GAMBIT_THE, 10, 12, 5, 1949, 250.0),
    Titles.LETTER_TO_SANTA: PaymentInfo(Titles.LETTER_TO_SANTA, 24, 1, 6, 1949, 600.0),
    Titles.LUCK_OF_THE_NORTH: PaymentInfo(Titles.LUCK_OF_THE_NORTH, 32, 16, 6, 1949, 800.0),
    Titles.NEW_TOYS: PaymentInfo(Titles.NEW_TOYS, 8, 21, 7, 1949, 200.0),
    Titles.TOASTY_TOYS: PaymentInfo(Titles.TOASTY_TOYS, 1, 21, 7, 1949, 20.0),
    Titles.NO_PLACE_TO_HIDE: PaymentInfo(Titles.NO_PLACE_TO_HIDE, 1, 21, 7, 1949, 20.0),
    Titles.TIED_DOWN_TOOLS: PaymentInfo(Titles.TIED_DOWN_TOOLS, 1, 21, 7, 1949, 20.0),
    Titles.NO_NOISE_IS_GOOD_NOISE: PaymentInfo(Titles.NO_NOISE_IS_GOOD_NOISE, 1, 4, 8, 1949, -1.0),
    Titles.DONALDS_LOVE_LETTERS: PaymentInfo(Titles.DONALDS_LOVE_LETTERS, 10, 4, 8, 1949, 250.0),
    Titles.RIP_VAN_DONALD: PaymentInfo(Titles.RIP_VAN_DONALD, 10, 24, 8, 1949, 250.0),
    Titles.TRAIL_OF_THE_UNICORN: PaymentInfo(Titles.TRAIL_OF_THE_UNICORN, 24, 8, 9, 1949, 684.0),
    Titles.LAND_OF_THE_TOTEM_POLES: PaymentInfo(Titles.LAND_OF_THE_TOTEM_POLES, 24, 29, 9, 1949, 684.0),
    Titles.NOISE_NULLIFIER: PaymentInfo(Titles.NOISE_NULLIFIER, 1, 6, 10, 1949, 22.0),
    Titles.MATINEE_MADNESS: PaymentInfo(Titles.MATINEE_MADNESS, 1, 6, 10, 1949, 22.0),
    Titles.FETCHING_PRICE_A: PaymentInfo(Titles.FETCHING_PRICE_A, 1, 6, 10, 1949, 22.0),
    Titles.SERUM_TO_CODFISH_COVE: PaymentInfo(Titles.SERUM_TO_CODFISH_COVE, 10, 13, 10, 1949, 285.0),
    Titles.WILD_ABOUT_FLOWERS: PaymentInfo(Titles.WILD_ABOUT_FLOWERS, 10, 27, 10, 1949, 285.0),
    Titles.IN_ANCIENT_PERSIA: PaymentInfo(Titles.IN_ANCIENT_PERSIA, 24, 23, 11, 1949, 684.0),
    Titles.VACATION_TIME: PaymentInfo(Titles.VACATION_TIME, 33, 5, 1, 1950, 940.5),
    Titles.DONALDS_GRANDMA_DUCK: PaymentInfo(Titles.DONALDS_GRANDMA_DUCK, 14, 19, 1, 1950, 308.0),
    Titles.CAMP_COUNSELOR: PaymentInfo(Titles.CAMP_COUNSELOR, 8, 27, 1, 1950, 176.0),
    Titles.PIXILATED_PARROT_THE: PaymentInfo(Titles.PIXILATED_PARROT_THE, 22, 23, 2, 1950, 627.0),
    Titles.MAGIC_HOURGLASS_THE: PaymentInfo(Titles.MAGIC_HOURGLASS_THE, 28, 16, 3, 1950, 798.0),
    Titles.BIG_TOP_BEDLAM: PaymentInfo(Titles.BIG_TOP_BEDLAM, 28, 20, 4, 1950, 798.0),
    Titles.YOU_CANT_GUESS: PaymentInfo(Titles.YOU_CANT_GUESS, 25, 24, 5, 1950, 712.5),
    Titles.DANGEROUS_DISGUISE: PaymentInfo(Titles.DANGEROUS_DISGUISE, 28, 29, 6, 1950, 798.0),
    Titles.NO_SUCH_VARMINT: PaymentInfo(Titles.NO_SUCH_VARMINT, 28, 27, 7, 1950, 798.0),
    Titles.BILLIONS_TO_SNEEZE_AT: PaymentInfo(Titles.BILLIONS_TO_SNEEZE_AT, 10, 10, 8, 1950, 285.0),
    Titles.OPERATION_ST_BERNARD: PaymentInfo(Titles.OPERATION_ST_BERNARD, 10, 31, 8, 1950, 285.0),
    Titles.FINANCIAL_FABLE_A: PaymentInfo(Titles.FINANCIAL_FABLE_A, 10, 14, 9, 1950, 285.0),
    Titles.APRIL_FOOLERS_THE: PaymentInfo(Titles.APRIL_FOOLERS_THE, 10, 28, 9, 1950, 285.0),
    Titles.IN_OLD_CALIFORNIA: PaymentInfo(Titles.IN_OLD_CALIFORNIA, 28, 2, 11, 1950, 840.0),
    Titles.KNIGHTLY_RIVALS: PaymentInfo(Titles.KNIGHTLY_RIVALS, 10, 30, 11, 1950, 300.0),
    Titles.POOL_SHARKS: PaymentInfo(Titles.POOL_SHARKS, 10, 7, 12, 1950, 300.0),
    Titles.TROUBLE_WITH_DIMES_THE: PaymentInfo(Titles.TROUBLE_WITH_DIMES_THE, 10, 28, 12, 1950, 300.0),
    Titles.GLADSTONES_LUCK: PaymentInfo(Titles.GLADSTONES_LUCK, 10, 11, 1, 1951, 335.0),
    Titles.TEN_STAR_GENERALS: PaymentInfo(Titles.TEN_STAR_GENERALS, 10, 25, 1, 1951, 335.0),
    Titles.CHRISTMAS_FOR_SHACKTOWN_A: PaymentInfo(Titles.CHRISTMAS_FOR_SHACKTOWN_A, 32, 2, 2, 1951, 1037.0),
    Titles.ATTIC_ANTICS: PaymentInfo(Titles.ATTIC_ANTICS, 8, 29, 3, 1951, 200.0),
    Titles.TRUANT_NEPHEWS_THE: PaymentInfo(Titles.TRUANT_NEPHEWS_THE, 10, 12, 4, 1951, 335.0),
    Titles.TERROR_OF_THE_BEAGLE_BOYS: PaymentInfo(Titles.TERROR_OF_THE_BEAGLE_BOYS, 10, 5, 5, 1951, 335.0),
    Titles.TREEING_OFF: PaymentInfo(Titles.TREEING_OFF, 1, 24, 5, 1951, 50.0),
    Titles.CHRISTMAS_KISS: PaymentInfo(Titles.CHRISTMAS_KISS, 1, 24, 5, 1951, 50.0),
    Titles.PROJECTING_DESIRES: PaymentInfo(Titles.PROJECTING_DESIRES, 1, 24, 5, 1951, 50.0),
    Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE: PaymentInfo(Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE, 10, 31, 5, 1951, 335.0),
    Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR: PaymentInfo(Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR, 10, 7, 6, 1951, 335.0),
    Titles.SCREAMING_COWBOY_THE: PaymentInfo(Titles.SCREAMING_COWBOY_THE, 10, 21, 6, 1951, 335.0),
    Titles.STATUESQUE_SPENDTHRIFTS: PaymentInfo(Titles.STATUESQUE_SPENDTHRIFTS, 10, 12, 7, 1951, 335.0),
    Titles.ROCKET_WING_SAVES_THE_DAY: PaymentInfo(Titles.ROCKET_WING_SAVES_THE_DAY, 10, 26, 7, 1951, 335.0),
    Titles.GLADSTONES_TERRIBLE_SECRET: PaymentInfo(Titles.GLADSTONES_TERRIBLE_SECRET, 10, 23, 8, 1951, 335.0),
    Titles.ONLY_A_POOR_OLD_MAN: PaymentInfo(Titles.ONLY_A_POOR_OLD_MAN, 32, 27, 9, 1951, 1136.0),
    Titles.OSOGOOD_SILVER_POLISH: PaymentInfo(Titles.OSOGOOD_SILVER_POLISH, 1, 27, 9, 1951, 50.0),
    Titles.COFFEE_FOR_TWO: PaymentInfo(Titles.COFFEE_FOR_TWO, 1, 27, 9, 1951, 50.0),
    Titles.SOUPLINE_EIGHT: PaymentInfo(Titles.SOUPLINE_EIGHT, 1, 27, 9, 1951, 50.0),
    Titles.THINK_BOX_BOLLIX_THE: PaymentInfo(Titles.THINK_BOX_BOLLIX_THE, 10, 18, 10, 1951, 355.0),
    Titles.GOLDEN_HELMET_THE: PaymentInfo(Titles.GOLDEN_HELMET_THE, 32, 3, 12, 1951, 1136.0),
    Titles.FULL_SERVICE_WINDOWS: PaymentInfo(Titles.FULL_SERVICE_WINDOWS, 1, 3, 1, 1952, 26.0),
    Titles.RIGGED_UP_ROLLER: PaymentInfo(Titles.RIGGED_UP_ROLLER, 1, 3, 1, 1952, 26.0),
    Titles.AWASH_IN_SUCCESS: PaymentInfo(Titles.AWASH_IN_SUCCESS, 1, 3, 1, 1952, 26.0),
    Titles.HOUSEBOAT_HOLIDAY: PaymentInfo(Titles.HOUSEBOAT_HOLIDAY, 10, 10, 1, 1952, 355.0),
    Titles.GEMSTONE_HUNTERS: PaymentInfo(Titles.GEMSTONE_HUNTERS, 10, 10, 1, 1952, 355.0),
    Titles.GILDED_MAN_THE: PaymentInfo(Titles.GILDED_MAN_THE, 32, 31, 1, 1952, 1136.0),
    Titles.STABLE_PRICES: PaymentInfo(Titles.STABLE_PRICES, 1, 31, 1, 1952, 35.50),
    Titles.ARMORED_RESCUE: PaymentInfo(Titles.ARMORED_RESCUE, 1, 31, 1, 1952, 35.50),
    Titles.CRAFTY_CORNER: PaymentInfo(Titles.CRAFTY_CORNER, 1, 31, 1, 1952, 35.50),
    Titles.SPENDING_MONEY: PaymentInfo(Titles.SPENDING_MONEY, 10, 21, 2, 1952, 355.0),
    Titles.HYPNO_GUN_THE: PaymentInfo(Titles.HYPNO_GUN_THE, 10, 6, 3, 1952, 355.0),
    Titles.TRICK_OR_TREAT: PaymentInfo(Titles.TRICK_OR_TREAT, 23, 31, 3, 1952, 1136.0),
    Titles.PRANK_ABOVE_A: PaymentInfo(Titles.PRANK_ABOVE_A, 1, 10, 4, 1952, 39.0),
    Titles.FRIGHTFUL_FACE: PaymentInfo(Titles.FRIGHTFUL_FACE, 1, 10, 4, 1952, 39.0),
    Titles.HOBBLIN_GOBLINS: PaymentInfo(Titles.HOBBLIN_GOBLINS, 9, 8, 5, 1952, 319.5),
    Titles.OMELET: PaymentInfo(Titles.OMELET, 10, 15, 5, 1952, 355.0),
    Titles.CHARITABLE_CHORE_A: PaymentInfo(Titles.CHARITABLE_CHORE_A, 10, 29, 5, 1952, 355.0),
    Titles.TURKEY_WITH_ALL_THE_SCHEMINGS: PaymentInfo(Titles.TURKEY_WITH_ALL_THE_SCHEMINGS, 10, 12, 6, 1952, 355.0),
    Titles.FLIP_DECISION: PaymentInfo(Titles.FLIP_DECISION, 10, 10, 7, 1952, 355.0),
    Titles.MY_LUCKY_VALENTINE: PaymentInfo(Titles.MY_LUCKY_VALENTINE, 10, 30, 6, 1952, 355.0),
    Titles.SOMETHIN_FISHY_HERE: PaymentInfo(Titles.SOMETHIN_FISHY_HERE, 5, 1, 9, 1952, -1.0),
    Titles.BACK_TO_THE_KLONDIKE: PaymentInfo(Titles.BACK_TO_THE_KLONDIKE, 27, 18, 9, 1952, 1136.0),
    Titles.FARE_DELAY: PaymentInfo(Titles.FARE_DELAY, 1, 16, 10, 1952, 26.0),
    Titles.MONEY_LADDER_THE: PaymentInfo(Titles.MONEY_LADDER_THE, 1, 16, 10, 1952, 26.0),
    Titles.CHECKER_GAME_THE: PaymentInfo(Titles.CHECKER_GAME_THE, 1, 16, 10, 1952, 26.0),
    Titles.EASTER_ELECTION_THE: PaymentInfo(Titles.EASTER_ELECTION_THE, 10, 23, 10, 1952, 355.0),
    Titles.TALKING_DOG_THE: PaymentInfo(Titles.TALKING_DOG_THE, 10, 30, 10, 1952, 355.0),
    Titles.WORM_WEARY: PaymentInfo(Titles.WORM_WEARY, 10, 27, 11, 1952, 355.0),
    Titles.MUCH_ADO_ABOUT_QUACKLY_HALL: PaymentInfo(Titles.MUCH_ADO_ABOUT_QUACKLY_HALL, 10, 27, 11, 1952, 355.0),
    Titles.SOME_HEIR_OVER_THE_RAINBOW: PaymentInfo(Titles.SOME_HEIR_OVER_THE_RAINBOW, 10, 24, 12, 1952, 365.0),
    Titles.MASTER_RAINMAKER_THE: PaymentInfo(Titles.MASTER_RAINMAKER_THE, 10, 31, 12, 1952, 365.0),
    Titles.MONEY_STAIRS_THE: PaymentInfo(Titles.MONEY_STAIRS_THE, 10, 15, 1, 1953, 365.0),
    Titles.HORSERADISH_STORY_THE: PaymentInfo(Titles.HORSERADISH_STORY_THE, 22, 26, 2, 1953, 803.0),
    Titles.ROUND_MONEY_BIN_THE: PaymentInfo(Titles.ROUND_MONEY_BIN_THE, 10, 26, 2, 1953, 365.0),
    Titles.BARBER_COLLEGE: PaymentInfo(Titles.BARBER_COLLEGE, 1, 6, 2, 1953, 42.0),
    Titles.FOLLOW_THE_RAINBOW: PaymentInfo(Titles.FOLLOW_THE_RAINBOW, 1, 6, 2, 1953, 42.0),
    Titles.ITCHING_TO_SHARE: PaymentInfo(Titles.ITCHING_TO_SHARE, 1, 6, 2, 1953, 42.0),
    Titles.BEE_BUMBLES: PaymentInfo(Titles.BEE_BUMBLES, 10, 26, 3, 1953, 365.0),
    Titles.WISPY_WILLIE: PaymentInfo(Titles.WISPY_WILLIE, 10, 6, 4, 1953, 365.0),
    Titles.HAMMY_CAMEL_THE: PaymentInfo(Titles.HAMMY_CAMEL_THE, 10, 23, 4, 1953, 365.0),
    Titles.FIX_UP_MIX_UP: PaymentInfo(Titles.FIX_UP_MIX_UP, 10, 30, 4, 1953, 365.0),
    Titles.BALLET_EVASIONS: PaymentInfo(Titles.BALLET_EVASIONS, 1, 6, 2, 1953, 42.0),
    Titles.CHEAPEST_WEIGH_THE: PaymentInfo(Titles.CHEAPEST_WEIGH_THE, 1, 6, 2, 1953, 42.0),
    Titles.BUM_STEER: PaymentInfo(Titles.BUM_STEER, 1, 21, 5, 1953, 15.0),
    Titles.MENEHUNE_MYSTERY_THE: PaymentInfo(Titles.MENEHUNE_MYSTERY_THE, 32, 28, 5, 1953, 1168.0),
    Titles.TURKEY_TROT_AT_ONE_WHISTLE: PaymentInfo(Titles.TURKEY_TROT_AT_ONE_WHISTLE, 10, 25, 6, 1953, 365.0),
    Titles.RAFFLE_REVERSAL: PaymentInfo(Titles.RAFFLE_REVERSAL, 10, 2, 7, 1953, 365.0),
    Titles.SECRET_OF_ATLANTIS_THE: PaymentInfo(Titles.SECRET_OF_ATLANTIS_THE, 32, 30, 7, 1953, 1168.0),
    Titles.HOSPITALITY_WEEK: PaymentInfo(Titles.HOSPITALITY_WEEK, 1, 30, 7, 1953, 42.0),
    Titles.MCDUCK_TAKES_A_DIVE: PaymentInfo(Titles.MCDUCK_TAKES_A_DIVE, 1, 30, 7, 1953, 42.0),
    Titles.SLIPPERY_SIPPER: PaymentInfo(Titles.SLIPPERY_SIPPER, 1, 30, 7, 1953, 42.0),
    Titles.FLOUR_FOLLIES: PaymentInfo(Titles.FLOUR_FOLLIES, 10, 27, 8, 1953, 365.0),
    Titles.PRICE_OF_FAME_THE: PaymentInfo(Titles.PRICE_OF_FAME_THE, 10, 27, 8, 1953, 365.0),
    Titles.MIDGETS_MADNESS: PaymentInfo(Titles.MIDGETS_MADNESS, 10, 17, 9, 1953, 365.0),
    Titles.SALMON_DERBY: PaymentInfo(Titles.SALMON_DERBY, 10, 1, 10, 1953, 365.0),
    Titles.TRALLA_LA: PaymentInfo(Titles.TRALLA_LA, 22, 29, 10, 1953, 803.0),
    Titles.OIL_THE_NEWS: PaymentInfo(Titles.OIL_THE_NEWS, 1, 29, 10, 1953, 42.0),
    Titles.DIG_IT: PaymentInfo(Titles.DIG_IT, 1, 29, 10, 1953, 42.0),
    Titles.MENTAL_FEE: PaymentInfo(Titles.MENTAL_FEE, 1, 29, 10, 1953, 42.0),
    Titles.OUTFOXED_FOX: PaymentInfo(Titles.OUTFOXED_FOX, 10, 26, 11, 1953, 365.0),
    Titles.CHELTENHAMS_CHOICE: PaymentInfo(Titles.CHELTENHAMS_CHOICE, 10, 3, 12, 1953, 365.0),
    Titles.TRAVELLING_TRUANTS: PaymentInfo(Titles.TRAVELLING_TRUANTS, 10, 7, 1, 1954, 365.0),
    Titles.RANTS_ABOUT_ANTS: PaymentInfo(Titles.RANTS_ABOUT_ANTS, 10, 7, 1, 1954, 365.0),
    Titles.SEVEN_CITIES_OF_CIBOLA_THE: PaymentInfo(Titles.SEVEN_CITIES_OF_CIBOLA_THE, 28, 28, 1, 1954, 1022.0),
    Titles.MILLION_DOLLAR_PIGEON: PaymentInfo(Titles.MILLION_DOLLAR_PIGEON, 4, 25, 2, 1954, 146.0),
    Titles.TEMPER_TAMPERING: PaymentInfo(Titles.TEMPER_TAMPERING, 1, 11, 2, 1954, 42.0),
    Titles.WRONG_NUMBER: PaymentInfo(Titles.WRONG_NUMBER, 1, 11, 2, 1954, 42.0),
    Titles.DINER_DILEMMA: PaymentInfo(Titles.DINER_DILEMMA, 1, 1, 2, 1954, 42.0),
    Titles.TOO_SAFE_SAFE: PaymentInfo(Titles.TOO_SAFE_SAFE, 10, 4, 3, 1954, 365.0),
    Titles.SEARCH_FOR_THE_CUSPIDORIA: PaymentInfo(Titles.SEARCH_FOR_THE_CUSPIDORIA, 10, 18, 3, 1954, 365.0),
    Titles.NEW_YEARS_REVOLUTIONS: PaymentInfo(Titles.NEW_YEARS_REVOLUTIONS, 10, 25, 3, 1954, 365.0),
    Titles.ICEBOAT_TO_BEAVER_ISLAND: PaymentInfo(Titles.ICEBOAT_TO_BEAVER_ISLAND, 10, 22, 4, 1954, 365.0),
    Titles.MYSTERIOUS_STONE_RAY_THE: PaymentInfo(Titles.MYSTERIOUS_STONE_RAY_THE, 28, 20, 5, 1954, 1022.0),
    Titles.CAMPAIGN_OF_NOTE_A: PaymentInfo(Titles.CAMPAIGN_OF_NOTE_A, 4, 10, 6, 1954, 146.0),
    Titles.CASH_ON_THE_BRAIN: PaymentInfo(Titles.CASH_ON_THE_BRAIN, 1, 10, 6, 1954, 42.0),
    Titles.CLASSY_TAXI: PaymentInfo(Titles.CLASSY_TAXI, 1, 10, 6, 1954, 42.0),
    Titles.BLANKET_INVESTMENT: PaymentInfo(Titles.BLANKET_INVESTMENT, 1, 10, 6, 1954, 42.0),
    Titles.DAFFY_TAFFY_PULL_THE: PaymentInfo(Titles.DAFFY_TAFFY_PULL_THE, 10, 17, 6, 1954, 365.0),
    Titles.TUCKERED_TIGER_THE: PaymentInfo(Titles.TUCKERED_TIGER_THE, 10, 24, 6, 1954, 365.0),
    Titles.DONALD_DUCK_TELLS_ABOUT_KITES: PaymentInfo(Titles.DONALD_DUCK_TELLS_ABOUT_KITES, 8, 4, 6, 1954, 205.65),
    Titles.LEMMING_WITH_THE_LOCKET_THE: PaymentInfo(Titles.LEMMING_WITH_THE_LOCKET_THE, 22, 15, 7, 1954, 803.0),
    Titles.EASY_MOWING: PaymentInfo(Titles.EASY_MOWING, 1, 22, 7, 1954, 42.0),
    Titles.SKI_LIFT_LETDOWN: PaymentInfo(Titles.SKI_LIFT_LETDOWN, 1, 22, 7, 1954, 42.0),
    Titles.CAST_OF_THOUSANDS: PaymentInfo(Titles.CAST_OF_THOUSANDS, 1, 22, 7, 1954, 42.0),
    Titles.GHOST_SHERIFF_OF_LAST_GASP_THE: PaymentInfo(Titles.GHOST_SHERIFF_OF_LAST_GASP_THE, 10, 22, 7, 1954, 365.0),
    Titles.DESCENT_INTERVAL_A: PaymentInfo(Titles.DESCENT_INTERVAL_A, 10, 29, 7, 1954, 365.0),
    Titles.SECRET_OF_HONDORICA: PaymentInfo(Titles.SECRET_OF_HONDORICA, 24, 30, 9, 1954, 876.0),
    Titles.DOGCATCHER_DUCK: PaymentInfo(Titles.DOGCATCHER_DUCK, 6, 7, 10, 1954, 292.0),
    Titles.COURTSIDE_HEATING: PaymentInfo(Titles.COURTSIDE_HEATING, 1, 14, 10, 1954, 42.0),
    Titles.POWER_PLOWING: PaymentInfo(Titles.POWER_PLOWING, 1, 14, 10, 1954, 42.0),
    Titles.REMEMBER_THIS: PaymentInfo(Titles.REMEMBER_THIS, 1, 14, 10, 1954, 42.0),
    Titles.FABULOUS_PHILOSOPHERS_STONE_THE: PaymentInfo(Titles.FABULOUS_PHILOSOPHERS_STONE_THE, 24, 28, 10, 1954, 876.0),
    Titles.HEIRLOOM_WATCH: PaymentInfo(Titles.HEIRLOOM_WATCH, 8, 11, 11, 1954, 292.0),
    Titles.DONALDS_RAUCOUS_ROLE: PaymentInfo(Titles.DONALDS_RAUCOUS_ROLE, 10, 26, 11, 1954, 365.0),
    Titles.GOOD_CANOES_AND_BAD_CANOES: PaymentInfo(Titles.GOOD_CANOES_AND_BAD_CANOES, 10, 26, 11, 1954, 365.0),
    Titles.DEEP_DECISION: PaymentInfo(Titles.DEEP_DECISION, 1, 9, 12, 1954, 42.0),
    Titles.SMASH_SUCCESS: PaymentInfo(Titles.SMASH_SUCCESS, 1, 9, 12, 1954, 42.0),
    Titles.TROUBLE_INDEMNITY: PaymentInfo(Titles.TROUBLE_INDEMNITY, 10, 6, 1, 1955, 365.0),
    Titles.CHICKADEE_CHALLENGE_THE: PaymentInfo(Titles.CHICKADEE_CHALLENGE_THE, 10, 6, 1, 1955, 365.0),
    Titles.UNORTHODOX_OX_THE: PaymentInfo(Titles.UNORTHODOX_OX_THE, 10, 6, 1, 1955, 365.0),
    Titles.GREAT_STEAMBOAT_RACE_THE: PaymentInfo(Titles.GREAT_STEAMBOAT_RACE_THE, 16, 3, 2, 1955, 584.0),
    Titles.LUNCHEON_LAMENT: PaymentInfo(Titles.LUNCHEON_LAMENT, 1, 24, 2, 1955, 42.0),
    Titles.COME_AS_YOU_ARE: PaymentInfo(Titles.COME_AS_YOU_ARE, 1, 24, 2, 1955, 42.0),
    Titles.ROUNDABOUT_HANDOUT: PaymentInfo(Titles.ROUNDABOUT_HANDOUT, 1, 24, 2, 1955, 42.0),
    Titles.RICHES_RICHES_EVERYWHERE: PaymentInfo(Titles.RICHES_RICHES_EVERYWHERE, 16, 10, 3, 1955, 584.0),
    Titles.CUSTARD_GUN_THE: PaymentInfo(Titles.CUSTARD_GUN_THE, 10, 17, 3, 1955, 375.0),
    Titles.THREE_UN_DUCKS: PaymentInfo(Titles.THREE_UN_DUCKS, 10, 31, 3, 1955, 375.0),
    Titles.SECRET_RESOLUTIONS: PaymentInfo(Titles.SECRET_RESOLUTIONS, 10, 21, 4, 1955, 375.0),
    Titles.ICE_TAXIS_THE: PaymentInfo(Titles.ICE_TAXIS_THE, 10, 21, 4, 1955, 375.0),
    Titles.SEARCHING_FOR_A_SUCCESSOR: PaymentInfo(Titles.SEARCHING_FOR_A_SUCCESSOR, 10, 28, 4, 1955, 375.0),
    Titles.OLYMPIC_HOPEFUL_THE: PaymentInfo(Titles.OLYMPIC_HOPEFUL_THE, 10, 28, 4, 1955, 375.0),
    Titles.GOLDEN_FLEECING_THE: PaymentInfo(Titles.GOLDEN_FLEECING_THE, 32, 2, 6, 1955, 1200.0),
    Titles.WATT_AN_OCCASION: PaymentInfo(Titles.WATT_AN_OCCASION, 1, 2, 6, 1955, 43.0),
    Titles.DOUGHNUT_DARE: PaymentInfo(Titles.DOUGHNUT_DARE, 1, 2, 6, 1955, 43.0),
    Titles.SWEAT_DEAL_A: PaymentInfo(Titles.SWEAT_DEAL_A, 1, 2, 6, 1955, 43.0),
    Titles.GOPHER_GOOF_UPS: PaymentInfo(Titles.GOPHER_GOOF_UPS, 10, 30, 6, 1955, 375.0),
    Titles.IN_THE_SWIM: PaymentInfo(Titles.IN_THE_SWIM, 10, 14, 7, 1955, 375.0),
    Titles.LAND_BENEATH_THE_GROUND: PaymentInfo(Titles.LAND_BENEATH_THE_GROUND, 27, 18, 8, 1955, 1200.0),
    Titles.TRAPPED_LIGHTNING: PaymentInfo(Titles.TRAPPED_LIGHTNING, 4, 1, 9, 1955, 150.0),
    Titles.ART_OF_SECURITY_THE: PaymentInfo(Titles.ART_OF_SECURITY_THE, 1, 1, 9, 1955, 43.0),
    Titles.FASHION_FORECAST: PaymentInfo(Titles.FASHION_FORECAST, 1, 1, 9, 1955, 43.0),
    Titles.MUSH: PaymentInfo(Titles.MUSH, 1, 1, 9, 1955, 43.0),
    Titles.CAMPING_CONFUSION: PaymentInfo(Titles.CAMPING_CONFUSION, 10, 1, 9, 1955, 375.0),
    Titles.MASTER_THE: PaymentInfo(Titles.MASTER_THE, 10, 22, 9, 1955, 375.0),
    Titles.WHALE_OF_A_STORY_A: PaymentInfo(Titles.WHALE_OF_A_STORY_A, 10, 29, 9, 1955, 375.0),
    Titles.SMOKE_WRITER_IN_THE_SKY: PaymentInfo(Titles.SMOKE_WRITER_IN_THE_SKY, 10, 29, 9, 1955, 375.0),
    Titles.INVENTOR_OF_ANYTHING: PaymentInfo(Titles.INVENTOR_OF_ANYTHING, 4, 20, 10, 1955, 190.0),
    Titles.LOST_CROWN_OF_GENGHIS_KHAN_THE: PaymentInfo(Titles.LOST_CROWN_OF_GENGHIS_KHAN_THE, 19, 3, 11, 1955, 712.5),
    Titles.FAULTY_FORTUNE: PaymentInfo(Titles.FAULTY_FORTUNE, 8, 17, 11, 1955, 300.0),
    Titles.RUNAWAY_TRAIN_THE: PaymentInfo(Titles.RUNAWAY_TRAIN_THE, 10, 23, 11, 1955, 375.0),
    Titles.GOLD_RUSH: PaymentInfo(Titles.GOLD_RUSH, 1, 8, 12, 1955, 43.0),
    Titles.FIREFLIES_ARE_FREE: PaymentInfo(Titles.FIREFLIES_ARE_FREE, 1, 8, 12, 1955, 43.0),
    Titles.EARLY_TO_BUILD: PaymentInfo(Titles.EARLY_TO_BUILD, 1, 8, 12, 1955, 43.0),
    Titles.STATUES_OF_LIMITATIONS: PaymentInfo(Titles.STATUES_OF_LIMITATIONS, 10, 22, 12, 1955, 375.0),
    Titles.BORDERLINE_HERO: PaymentInfo(Titles.BORDERLINE_HERO, 10, 5, 1, 1956, 375.0),
    Titles.SECOND_RICHEST_DUCK_THE: PaymentInfo(Titles.SECOND_RICHEST_DUCK_THE, 20, 2, 2, 1956, 750.0),
    Titles.MIGRATING_MILLIONS: PaymentInfo(Titles.MIGRATING_MILLIONS, 7, 9, 2, 1956, 262.5),
    Titles.CAT_BOX_THE: PaymentInfo(Titles.CAT_BOX_THE, 4, 9, 2, 1956, 150.0),
    Titles.CHINA_SHOP_SHAKEUP: PaymentInfo(Titles.CHINA_SHOP_SHAKEUP, 1, 23, 2, 1956, 44.0),
    Titles.BUFFO_OR_BUST: PaymentInfo(Titles.BUFFO_OR_BUST, 1, 23, 2, 1956, 44.0),
    Titles.POUND_FOR_SOUND: PaymentInfo(Titles.POUND_FOR_SOUND, 1, 23, 2, 1956, 44.0),
    Titles.FERTILE_ASSETS: PaymentInfo(Titles.FERTILE_ASSETS, 1, 23, 2, 1956, 44.0),
    Titles.GRANDMAS_PRESENT: PaymentInfo(Titles.GRANDMAS_PRESENT, 8, 1, 3, 1956, 316.0),
    Titles.KNIGHT_IN_SHINING_ARMOR: PaymentInfo(Titles.KNIGHT_IN_SHINING_ARMOR, 10, 15, 3, 1956, 395.0),
    Titles.FEARSOME_FLOWERS: PaymentInfo(Titles.FEARSOME_FLOWERS, 10, 15, 3, 1956, 395.0),
    Titles.DONALDS_PET_SERVICE: PaymentInfo(Titles.DONALDS_PET_SERVICE, 10, 5, 4, 1956, 395.0),
    Titles.BACK_TO_LONG_AGO: PaymentInfo(Titles.BACK_TO_LONG_AGO, 21, 26, 4, 1956, 829.5),
    Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE: PaymentInfo(Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, 6, 17, 5, 1956, 249.0),
    Titles.FORECASTING_FOLLIES: PaymentInfo(Titles.FORECASTING_FOLLIES, 4, 17, 5, 1956, 166.0),
    Titles.BACKYARD_BONANZA: PaymentInfo(Titles.BACKYARD_BONANZA, 1, 24, 5, 1956, 46.0),
    Titles.ALL_SEASON_HAT: PaymentInfo(Titles.ALL_SEASON_HAT, 1, 24, 5, 1956, 46.0),
    Titles.EYES_HAVE_IT_THE: PaymentInfo(Titles.EYES_HAVE_IT_THE, 1, 24, 5, 1956, 46.0),
    Titles.RELATIVE_REACTION: PaymentInfo(Titles.RELATIVE_REACTION, 1, 24, 5, 1956, 31.0),
    Titles.SECRET_BOOK_THE: PaymentInfo(Titles.SECRET_BOOK_THE, 1, 31, 5, 1956, 31.0),
    Titles.TREE_TRICK: PaymentInfo(Titles.TREE_TRICK, 1, 24, 5, 1956, 31.0),
    Titles.FISHING_MYSTERY: PaymentInfo(Titles.FISHING_MYSTERY, 4, 27, 7, 1956, 166.0),
    Titles.IN_KAKIMAW_COUNTRY: PaymentInfo(Titles.IN_KAKIMAW_COUNTRY, 10, 31, 5, 1956, 415.0),
    Titles.LOST_PEG_LEG_MINE_THE: PaymentInfo(Titles.LOST_PEG_LEG_MINE_THE, 10, 14, 6, 1956, 415.0),
    Titles.LOSING_FACE: PaymentInfo(Titles.LOSING_FACE, 10, 21, 6, 1956, 415.0),
    Titles.DAY_DUCKBURG_GOT_DYED_THE: PaymentInfo(Titles.DAY_DUCKBURG_GOT_DYED_THE, 10, 5, 7, 1956, 415.0),
    Titles.PICNIC: PaymentInfo(Titles.PICNIC, 6, 12, 7, 1956, 249.0),
    Titles.COLD_BARGAIN_A: PaymentInfo(Titles.COLD_BARGAIN_A, 27, 2, 8, 1956, 1120.5),
    Titles.GYROS_IMAGINATION_INVENTION: PaymentInfo(Titles.GYROS_IMAGINATION_INVENTION, 10, 20, 9, 1956, 415.0),
    Titles.RED_APPLE_SAP: PaymentInfo(Titles.RED_APPLE_SAP, 10, 25, 9, 1956, 415.0),
    Titles.SURE_FIRE_GOLD_FINDER_THE: PaymentInfo(Titles.SURE_FIRE_GOLD_FINDER_THE, 4, 11, 10, 1956, 166.0),
    Titles.SPECIAL_DELIVERY: PaymentInfo(Titles.SPECIAL_DELIVERY, 10, 11, 10, 1956, 415.0),
    Titles.CODE_OF_DUCKBURG_THE: PaymentInfo(Titles.CODE_OF_DUCKBURG_THE, 10, 18, 10, 1956, 415.0),
    Titles.LAND_OF_THE_PYGMY_INDIANS: PaymentInfo(Titles.LAND_OF_THE_PYGMY_INDIANS, 27, 15, 11, 1956, 1120.5),
    Titles.NET_WORTH: PaymentInfo(Titles.NET_WORTH, 1, 15, 11, 1956, 46.0),
    Titles.FORBIDDEN_VALLEY: PaymentInfo(Titles.FORBIDDEN_VALLEY, 26, 13, 12, 1956, 1079.0),
    Titles.FANTASTIC_RIVER_RACE_THE: PaymentInfo(Titles.FANTASTIC_RIVER_RACE_THE, 20, 10, 1, 1957, 819.5),
    Titles.SAGMORE_SPRINGS_HOTEL: PaymentInfo(Titles.SAGMORE_SPRINGS_HOTEL, 10, 17, 1, 1957, 415.0),
    Titles.TENDERFOOT_TRAP_THE: PaymentInfo(Titles.TENDERFOOT_TRAP_THE, 10, 17, 1, 1957, 415.0),
    Titles.MINES_OF_KING_SOLOMON_THE: PaymentInfo(Titles.MINES_OF_KING_SOLOMON_THE, 27, 15, 2, 1957, 1120.5),
    Titles.GYRO_BUILDS_A_BETTER_HOUSE: PaymentInfo(Titles.GYRO_BUILDS_A_BETTER_HOUSE, 4, 28, 2, 1957, 166.0),
    Titles.HISTORY_TOSSED: PaymentInfo(Titles.HISTORY_TOSSED, 1, 28, 2, 1957, 46.0),
    Titles.BLACK_PEARLS_OF_TABU_YAMA_THE: PaymentInfo(Titles.BLACK_PEARLS_OF_TABU_YAMA_THE, 18, 14, 3, 1957, 747.0),
    Titles.AUGUST_ACCIDENT: PaymentInfo(Titles.AUGUST_ACCIDENT, 4, 21, 3, 1957, 166.0),
    Titles.SEPTEMBER_SCRIMMAGE: PaymentInfo(Titles.SEPTEMBER_SCRIMMAGE, 4, 4, 4, 1957, 170.0),
    Titles.WISHING_STONE_ISLAND: PaymentInfo(Titles.WISHING_STONE_ISLAND, 10, 18, 4, 1957, 425.0),
    Titles.ROCKET_RACE_AROUND_THE_WORLD: PaymentInfo(Titles.ROCKET_RACE_AROUND_THE_WORLD, 10, 18, 4, 1957, 425.0),
    Titles.ROSCOE_THE_ROBOT: PaymentInfo(Titles.ROSCOE_THE_ROBOT, 4, 25, 4, 1957, 170.0),
    Titles.CITY_OF_GOLDEN_ROOFS: PaymentInfo(Titles.CITY_OF_GOLDEN_ROOFS, 26, 23, 5, 1957, 1105.0),
    Titles.DOGGED_DETERMINATION: PaymentInfo(Titles.DOGGED_DETERMINATION, 1, 6, 6, 1957, 46.5),
    Titles.FORGOTTEN_PRECAUTION: PaymentInfo(Titles.FORGOTTEN_PRECAUTION, 1, 6, 6, 1957, 46.5),
    Titles.BIG_BOBBER_THE: PaymentInfo(Titles.BIG_BOBBER_THE, 1, 6, 6, 1957, 46.5),
    Titles.WINDFALL_OF_THE_MIND: PaymentInfo(Titles.WINDFALL_OF_THE_MIND, 1, 6, 6, 1957, 46.5),
    Titles.GETTING_THOR: PaymentInfo(Titles.GETTING_THOR, 4, 20, 6, 1957, 170.0),
    Titles.TITANIC_ANTS_THE: PaymentInfo(Titles.TITANIC_ANTS_THE, 20, 20, 6, 1957, 850.0),
    Titles.RESCUE_ENHANCEMENT: PaymentInfo(Titles.RESCUE_ENHANCEMENT, 1, 25, 7, 1957, 31.5),
    Titles.PERSISTENT_POSTMAN_THE: PaymentInfo(Titles.PERSISTENT_POSTMAN_THE, 10, 25, 7, 1957, 425.0),
    Titles.HALF_BAKED_BAKER_THE: PaymentInfo(Titles.HALF_BAKED_BAKER_THE, 10, 25, 7, 1957, 425.0),
    Titles.DODGING_MISS_DAISY: PaymentInfo(Titles.DODGING_MISS_DAISY, 10, 25, 7, 1957, 425.0),
    Titles.MONEY_WELL_THE: PaymentInfo(Titles.MONEY_WELL_THE, 26, 22, 8, 1957, 1105.0),
    Titles.MILKMAN_THE: PaymentInfo(Titles.MILKMAN_THE, 10, 19, 9, 1957, 425.0),
    Titles.MOCKING_BIRD_RIDGE: PaymentInfo(Titles.MOCKING_BIRD_RIDGE, 10, 19, 9, 1957, 425.0),
    Titles.OLD_FROGGIE_CATAPULT: PaymentInfo(Titles.OLD_FROGGIE_CATAPULT, 10, 9, 10, 1957, 425.0),
    Titles.DRAMATIC_DONALD: PaymentInfo(Titles.DRAMATIC_DONALD, 10, 24, 10, 1957, 425.0),
    Titles.GOING_TO_PIECES: PaymentInfo(Titles.GOING_TO_PIECES, 1, 31, 10, 1957, 46.5),
    Titles.HIGH_RIDER: PaymentInfo(Titles.HIGH_RIDER, 1, 31, 10, 1957, 46.5),
    Titles.THAT_SINKING_FEELING: PaymentInfo(Titles.THAT_SINKING_FEELING, 1, 31, 10, 1957, 46.5),
    Titles.WATER_SKI_RACE: PaymentInfo(Titles.WATER_SKI_RACE, 6, 31, 10, 1957, 255.0),
    Titles.BALMY_SWAMI_THE: PaymentInfo(Titles.BALMY_SWAMI_THE, 1, 31, 10, 1957, 46.5),
    Titles.WINDY_STORY_THE: PaymentInfo(Titles.WINDY_STORY_THE, 1, 31, 10, 1957, 46.5),
    Titles.ALL_CHOKED_UP: PaymentInfo(Titles.ALL_CHOKED_UP, 1, 31, 10, 1957, 46.5),
    Titles.GOLDEN_RIVER_THE: PaymentInfo(Titles.GOLDEN_RIVER_THE, 26, 27, 11, 1957, 1105.0),
    Titles.MOOLA_ON_THE_MOVE: PaymentInfo(Titles.MOOLA_ON_THE_MOVE, 1, 5, 12, 1957, 46.5),
    Titles.THUMBS_UP: PaymentInfo(Titles.THUMBS_UP, 1, 5, 12, 1957, 46.5),
    Titles.KNOW_IT_ALL_MACHINE_THE: PaymentInfo(Titles.KNOW_IT_ALL_MACHINE_THE, 4, 12, 12, 1957, 170.0),
    Titles.STRANGE_SHIPWRECKS_THE: PaymentInfo(Titles.STRANGE_SHIPWRECKS_THE, 21, 2, 1, 1958, 771.5),
    Titles.FABULOUS_TYCOON_THE: PaymentInfo(Titles.FABULOUS_TYCOON_THE, 5, 16, 1, 1958, 212.5),
    Titles.GYRO_GOES_FOR_A_DIP: PaymentInfo(Titles.GYRO_GOES_FOR_A_DIP, 4, 16, 1, 1958, 170.0),
    Titles.BILL_WIND: PaymentInfo(Titles.BILL_WIND, 1, 16, 1, 1958, 11.82),
    Titles.TWENTY_FOUR_CARAT_MOON_THE: PaymentInfo(Titles.TWENTY_FOUR_CARAT_MOON_THE, 20, 23, 1, 1958, 850.0),
    Titles.HOUSE_ON_CYCLONE_HILL_THE: PaymentInfo(Titles.HOUSE_ON_CYCLONE_HILL_THE, 4, 23, 1, 1958, 170.0),
    Titles.FORBIDIUM_MONEY_BIN_THE: PaymentInfo(Titles.FORBIDIUM_MONEY_BIN_THE, 16, 13, 2, 1958, 680.0),
    Titles.NOBLE_PORPOISES: PaymentInfo(Titles.NOBLE_PORPOISES, 10, 20, 2, 1958, 425.0),
    Titles.MAGIC_INK_THE: PaymentInfo(Titles.MAGIC_INK_THE, 6, 27, 2, 1958, 255.0),
    Titles.SLEEPIES_THE: PaymentInfo(Titles.SLEEPIES_THE, 1, 17, 2, 1958, -1.0),
    Titles.TRACKING_SANDY: PaymentInfo(Titles.TRACKING_SANDY, 10, 13, 3, 1958, 425.0),
    Titles.LITTLEST_CHICKEN_THIEF_THE: PaymentInfo(Titles.LITTLEST_CHICKEN_THIEF_THE, 10, 12, 3, 1958, 425.0),
    Titles.BEACHCOMBERS_PICNIC_THE: PaymentInfo(Titles.BEACHCOMBERS_PICNIC_THE, 10, 27, 3, 1958, 425.0),
    Titles.LIGHTS_OUT: PaymentInfo(Titles.LIGHTS_OUT, 1, 3, 4, 1958, 31.5),
    Titles.CHRISTMAS_IN_DUCKBURG: PaymentInfo(Titles.CHRISTMAS_IN_DUCKBURG, 20, 15, 5, 1958, 630.0),
    Titles.ROCKET_ROASTED_CHRISTMAS_TURKEY: PaymentInfo(Titles.ROCKET_ROASTED_CHRISTMAS_TURKEY, 10, 24, 4, 1958, 425.0),
    Titles.MASTER_MOVER_THE: PaymentInfo(Titles.MASTER_MOVER_THE, 10, 24, 4, 1958, 425.0),
    Titles.SPRING_FEVER: PaymentInfo(Titles.SPRING_FEVER, 10, 24, 4, 1958, 425.0),
    Titles.FLYING_DUTCHMAN_THE: PaymentInfo(Titles.FLYING_DUTCHMAN_THE, 20, 29, 5, 1958, 850.0),
    Titles.PYRAMID_SCHEME: PaymentInfo(Titles.PYRAMID_SCHEME, 6, 19, 6, 1958, 255.0),
    Titles.WISHING_WELL_THE: PaymentInfo(Titles.WISHING_WELL_THE, 4, 19, 6, 1958, 170.0),
    Titles.RETURN_TO_PIZEN_BLUFF: PaymentInfo(Titles.RETURN_TO_PIZEN_BLUFF, 6, 19, 6, 1958, 255.0),
    Titles.KRANKENSTEIN_GYRO: PaymentInfo(Titles.KRANKENSTEIN_GYRO, 4, 19, 6, 1958, 170.0),
    Titles.MONEY_CHAMP_THE: PaymentInfo(Titles.MONEY_CHAMP_THE, 22, 24, 7, 1958, 935.0),
    Titles.HIS_HANDY_ANDY: PaymentInfo(Titles.HIS_HANDY_ANDY, 4, 24, 7, 1958, 170.0),
    Titles.FIREFLY_TRACKER_THE: PaymentInfo(Titles.FIREFLY_TRACKER_THE, 4, 24, 7, 1958, 170.0),
    Titles.PRIZE_OF_PIZARRO_THE: PaymentInfo(Titles.PRIZE_OF_PIZARRO_THE, 20, 21, 8, 1958, 850.0),
    Titles.LOVELORN_FIREMAN_THE: PaymentInfo(Titles.LOVELORN_FIREMAN_THE, 10, 21, 8, 1958, 425.0),
    Titles.IMMOVABLE_MISER: PaymentInfo(Titles.IMMOVABLE_MISER, 1, 18, 9, 1958, 46.5),
    Titles.KITTY_GO_ROUND: PaymentInfo(Titles.KITTY_GO_ROUND, 1, 18, 9, 1958, 46.5),
    Titles.POOR_LOSER: PaymentInfo(Titles.POOR_LOSER, 1, 18, 9, 1958, 46.5),
    Titles.FLOATING_ISLAND_THE: PaymentInfo(Titles.FLOATING_ISLAND_THE, 10, 18, 9, 1958, 425.0),
    Titles.CRAWLS_FOR_CASH: PaymentInfo(Titles.CRAWLS_FOR_CASH, 1, 9, 10, 1958, 31.5),
    Titles.BLACK_FOREST_RESCUE_THE: PaymentInfo(Titles.BLACK_FOREST_RESCUE_THE, 10, 16, 10, 1958, 425.0),
    Titles.GOOD_DEEDS_THE: PaymentInfo(Titles.GOOD_DEEDS_THE, 10, 23, 10, 1958, 425.0),
    Titles.BLACK_WEDNESDAY: PaymentInfo(Titles.BLACK_WEDNESDAY, 10, 20, 11, 1958, 425.0),
    Titles.WATCHFUL_PARENTS_THE: PaymentInfo(Titles.WATCHFUL_PARENTS_THE, 10, 20, 11, 1958, 425.0),
    Titles.WAX_MUSEUM_THE: PaymentInfo(Titles.WAX_MUSEUM_THE, 10, 20, 11, 1958, 425.0),
    Titles.PAUL_BUNYAN_MACHINE_THE: PaymentInfo(Titles.PAUL_BUNYAN_MACHINE_THE, 21, 18, 12, 1958, 892.0),
    Titles.PIED_PIPER_OF_DUCKBURG_THE: PaymentInfo(Titles.PIED_PIPER_OF_DUCKBURG_THE, 8, 1, 1, 1959, -1.0),
    Titles.PIED_PIPER_OF_DUCKBURG: PaymentInfo(Titles.PIED_PIPER_OF_DUCKBURG, 8, 1, 1, 1959, -1.0),
    Titles.FUN_WHATS_THAT: PaymentInfo(Titles.FUN_WHATS_THAT, 10, 15, 1, 1959, 425.0),
    Titles.WITCHING_STICK_THE: PaymentInfo(Titles.WITCHING_STICK_THE, 5, 22, 1, 1959, 212.5),
    Titles.INVENTORS_CONTEST_THE: PaymentInfo(Titles.INVENTORS_CONTEST_THE, 4, 22, 1, 1959, 170.0),
    Titles.JUNGLE_HI_JINKS: PaymentInfo(Titles.JUNGLE_HI_JINKS, 14, 5, 2, 1959, 441.0),
    Titles.MASTERING_THE_MATTERHORN: PaymentInfo(Titles.MASTERING_THE_MATTERHORN, 8, 19, 2, 1959, 252.0),
    Titles.ON_THE_DREAM_PLANET: PaymentInfo(Titles.ON_THE_DREAM_PLANET, 6, 19, 2, 1959, 189.0),
    Titles.TRAIL_TYCOON: PaymentInfo(Titles.TRAIL_TYCOON, 6, 19, 2, 1959, 189.0),
    Titles.FLYING_FARMHAND_THE: PaymentInfo(Titles.FLYING_FARMHAND_THE, 8, 12, 3, 1959, 252.0),
    Titles.HONEY_OF_A_HEN_A: PaymentInfo(Titles.HONEY_OF_A_HEN_A, 7, 12, 3, 1959, 220.5),
    Titles.WEATHER_WATCHERS_THE: PaymentInfo(Titles.WEATHER_WATCHERS_THE, 7, 12, 3, 1959, 220.5),
    Titles.SHEEPISH_COWBOYS_THE: PaymentInfo(Titles.SHEEPISH_COWBOYS_THE, 7, 12, 3, 1959, 220.5),
    Titles.GAB_MUFFER_THE: PaymentInfo(Titles.GAB_MUFFER_THE, 10, 26, 3, 1959, 425.0),
    Titles.BIRD_CAMERA_THE: PaymentInfo(Titles.BIRD_CAMERA_THE, 1, 26, 3, 1959, 46.5),
    Titles.ODD_ORDER_THE: PaymentInfo(Titles.ODD_ORDER_THE, 1, 26, 3, 1959, 46.5),
    Titles.STUBBORN_STORK_THE: PaymentInfo(Titles.STUBBORN_STORK_THE, 8, 23, 4, 1959, 340.0),
    Titles.MILKTIME_MELODIES: PaymentInfo(Titles.MILKTIME_MELODIES, 7, 23, 4, 1959, 297.5),
    Titles.LOST_RABBIT_FOOT_THE: PaymentInfo(Titles.LOST_RABBIT_FOOT_THE, 7, 23, 4, 1959, 297.5),
    Titles.OODLES_OF_OOMPH: PaymentInfo(Titles.OODLES_OF_OOMPH, 4, 23, 4, 1959, 170.0),
    Titles.DAISYS_DAZED_DAYS: PaymentInfo(Titles.DAISYS_DAZED_DAYS, 1, 21, 5, 1959, 31.50),
    Titles.LIBRARIAN_THE: PaymentInfo(Titles.LIBRARIAN_THE, 6, 21, 5, 1959, 189.0),
    Titles.DOUBLE_DATE_THE: PaymentInfo(Titles.DOUBLE_DATE_THE, 5, 21, 5, 1959, 157.50),
    Titles.TV_BABYSITTER_THE: PaymentInfo(Titles.TV_BABYSITTER_THE, 6, 21, 5, 1959, 189.0),
    Titles.BEAUTY_QUEEN_THE: PaymentInfo(Titles.BEAUTY_QUEEN_THE, 7, 21, 5, 1959, 220.50),
    Titles.TIGHT_SHOES: PaymentInfo(Titles.TIGHT_SHOES, 1, 21, 5, 1959, 31.50),
    Titles.FRAMED_MIRROR_THE: PaymentInfo(Titles.FRAMED_MIRROR_THE, 1, 21, 5, 1959, 31.50),
    Titles.NEW_GIRL_THE: PaymentInfo(Titles.NEW_GIRL_THE, 1, 21, 5, 1959, 31.50),
    Titles.MASTER_GLASSER_THE: PaymentInfo(Titles.MASTER_GLASSER_THE, 5, 28, 5, 1959, 157.5),
    Titles.MONEY_HAT_THE: PaymentInfo(Titles.MONEY_HAT_THE, 1, 28, 5, 1959, 15.75),
    Titles.CHRISTMAS_CHA_CHA_THE: PaymentInfo(Titles.CHRISTMAS_CHA_CHA_THE, 16, 16, 6, 1959, 528.0),
    Titles.DONALDS_PARTY: PaymentInfo(Titles.DONALDS_PARTY, 7, 4, 6, 1959, 231.0),
    Titles.ISLAND_IN_THE_SKY: PaymentInfo(Titles.ISLAND_IN_THE_SKY, 18, 18, 6, 1959, 801.0),
    Titles.UNDER_THE_POLAR_ICE: PaymentInfo(Titles.UNDER_THE_POLAR_ICE, 10, 16, 7, 1959, 445.0),
    Titles.HOUND_OF_THE_WHISKERVILLES: PaymentInfo(Titles.HOUND_OF_THE_WHISKERVILLES, 8, 16, 7, 1959, 356.0),
    Titles.TOUCHE_TOUPEE: PaymentInfo(Titles.TOUCHE_TOUPEE, 6, 23, 7, 1959, 198.0),
    Titles.FREE_SKI_SPREE: PaymentInfo(Titles.FREE_SKI_SPREE, 6, 23, 7, 1959, 198.0),
    Titles.MOPPING_UP: PaymentInfo(Titles.MOPPING_UP, 1, 6, 8, 1959, 33.0),
    Titles.SNOW_CHASER_THE: PaymentInfo(Titles.SNOW_CHASER_THE, 6, 6, 8, 1959, 198.0),
    Titles.KNIGHTS_OF_THE_FLYING_SLEDS: PaymentInfo(Titles.KNIGHTS_OF_THE_FLYING_SLEDS, 10, 20, 8, 1959, 445.0),
    Titles.RIDING_THE_PONY_EXPRESS: PaymentInfo(Titles.RIDING_THE_PONY_EXPRESS, 10, 27, 8, 1959, 445.0),
    Titles.CAVE_OF_THE_WINDS: PaymentInfo(Titles.CAVE_OF_THE_WINDS, 10, 17, 9, 1959, 445.0),
    Titles.MADBALL_PITCHER_THE: PaymentInfo(Titles.MADBALL_PITCHER_THE, 8, 17, 9, 1959, 356.0),
    Titles.MIXED_UP_MIXER: PaymentInfo(Titles.MIXED_UP_MIXER, 7, 24, 9, 1959, 311.5),
    Titles.WANT_TO_BUY_AN_ISLAND: PaymentInfo(Titles.WANT_TO_BUY_AN_ISLAND, 10, 8, 10, 1959, 445.0),
    Titles.FROGGY_FARMER: PaymentInfo(Titles.FROGGY_FARMER, 10, 22, 10, 1959, 445.0),
    Titles.CALL_OF_THE_WILD_THE: PaymentInfo(Titles.CALL_OF_THE_WILD_THE, 1, 29, 10, 1959, 48.0),
    Titles.TALE_OF_THE_TAPE: PaymentInfo(Titles.TALE_OF_THE_TAPE, 1, 29, 10, 1959, 48.0),
    Titles.HIS_SHINING_HOUR: PaymentInfo(Titles.HIS_SHINING_HOUR, 1, 29, 10, 1959, 48.0),
    Titles.BEAR_TAMER_THE: PaymentInfo(Titles.BEAR_TAMER_THE, 7, 5, 11, 1959, 311.5),
    Titles.PIPELINE_TO_DANGER: PaymentInfo(Titles.PIPELINE_TO_DANGER, 17, 19, 11, 1959, 756.5),
    Titles.YOICKS_THE_FOX: PaymentInfo(Titles.YOICKS_THE_FOX, 9, 17, 12, 1959, 400.5),
    Titles.WAR_PAINT: PaymentInfo(Titles.WAR_PAINT, 4, 17, 12, 1959, 178.0),
    Titles.DOG_SITTER_THE: PaymentInfo(Titles.DOG_SITTER_THE, 10, 18, 12, 1959, 445.0),
    Titles.MYSTERY_OF_THE_LOCH: PaymentInfo(Titles.MYSTERY_OF_THE_LOCH, 10, 16, 12, 1959, 445.0),
    Titles.VILLAGE_BLACKSMITH_THE: PaymentInfo(Titles.VILLAGE_BLACKSMITH_THE, 10, 15, 1, 1960, 445.0),
    Titles.FRAIDY_FALCON_THE: PaymentInfo(Titles.FRAIDY_FALCON_THE, 10, 15, 1, 1960, 445.0),
    Titles.ROCKS_TO_RICHES: PaymentInfo(Titles.ROCKS_TO_RICHES, 10, 28, 1, 1960, 445.0),
    Titles.ALL_AT_SEA: PaymentInfo(Titles.ALL_AT_SEA, 17, 12, 2, 1960, 756.5),
    Titles.FISHY_WARDEN: PaymentInfo(Titles.FISHY_WARDEN, 4, 16, 2, 1960, 178.0),
    Titles.TWO_WAY_LUCK: PaymentInfo(Titles.TWO_WAY_LUCK, 9, 26, 2, 1960, 400.5),
    Titles.BALLOONATICS: PaymentInfo(Titles.BALLOONATICS, 10, 11, 3, 1960, 445.0),
    Titles.TURKEY_TROUBLE: PaymentInfo(Titles.TURKEY_TROUBLE, 10, 11, 4, 1960, 445.0),
    Titles.MISSILE_FIZZLE: PaymentInfo(Titles.MISSILE_FIZZLE, 10, 11, 4, 1960, 445.0),
    Titles.SITTING_HIGH: PaymentInfo(Titles.SITTING_HIGH, 10, 18, 4, 1960, 445.0),
    Titles.THATS_NO_FABLE: PaymentInfo(Titles.THATS_NO_FABLE, 18, 12, 5, 1960, 801.0),
    Titles.CLOTHES_MAKE_THE_DUCK: PaymentInfo(Titles.CLOTHES_MAKE_THE_DUCK, 7, 17, 5, 1960, 333.75),
    Titles.STICKY_SITUATION_A: PaymentInfo(Titles.STICKY_SITUATION_A,8,  6, 6, 1960, 264.0),
    Titles.RING_LEADER_ROUNDUP: PaymentInfo(Titles.RING_LEADER_ROUNDUP, 6,  6, 6, 1960, 198.0),
    Titles.TOO_MUCH_HELP: PaymentInfo(Titles.TOO_MUCH_HELP, 4,  6, 6, 1960, 132.0),
    Titles.RULING_THE_ROOST: PaymentInfo(Titles.RULING_THE_ROOST, 8,  6, 6, 1960, 264.0),
    Titles.DARINGLY_DIFFERENT: PaymentInfo(Titles.DARINGLY_DIFFERENT, 5,  6, 6, 1960, 165.0),
    Titles.SMALL_FRYERS: PaymentInfo(Titles.SMALL_FRYERS, 1, 6, 6, 1960, 33.0),
    Titles.FALSE_FLATTERY: PaymentInfo(Titles.FALSE_FLATTERY, 1, 6, 6, 1960, 33.0),
    Titles.FRIENDLY_ENEMY: PaymentInfo(Titles.FRIENDLY_ENEMY, 1, 6, 6, 1960, 33.0),
    Titles.UNDERCOVER_GIRL: PaymentInfo(Titles.UNDERCOVER_GIRL, 1, 6, 6, 1960, 33.0),
    Titles.INVENTIVE_GENTLEMAN_THE: PaymentInfo(Titles.INVENTIVE_GENTLEMAN_THE, 1, 6, 6, 1960, 33.0),
    Titles.THAT_SMALL_FEELING: PaymentInfo(Titles.THAT_SMALL_FEELING, 4, 13, 6, 1960, 178.0),
    Titles.MADCAP_MARINER_THE: PaymentInfo(Titles.MADCAP_MARINER_THE, 9, 11, 7, 1960, 445.0),
    Titles.TERRIBLE_TOURIST: PaymentInfo(Titles.TERRIBLE_TOURIST, 10, 11, 7, 1960, 445.0),
    Titles.THRIFT_GIFT_A: PaymentInfo(Titles.THRIFT_GIFT_A, 1, 18, 7, 1960, 33.0),
    Titles.LOST_FRONTIER: PaymentInfo(Titles.LOST_FRONTIER, 10, 18, 7, 1960, 445.0),
    Titles.WHOLE_HERD_OF_HELP_THE: PaymentInfo(Titles.WHOLE_HERD_OF_HELP_THE, 8, 8, 8, 1960, 272.0),
    Titles.DAY_THE_FARM_STOOD_STILL_THE: PaymentInfo(Titles.DAY_THE_FARM_STOOD_STILL_THE, 6, 8, 8, 1960, 204.0),
    Titles.TRAINING_FARM_FUSS_THE: PaymentInfo(Titles.TRAINING_FARM_FUSS_THE, 7, 8, 8, 1960, 204.0),
    Titles.REVERSED_RESCUE_THE: PaymentInfo(Titles.REVERSED_RESCUE_THE, 7, 8, 8, 1960, 204.0),
    Titles.YOU_CANT_WIN: PaymentInfo(Titles.YOU_CANT_WIN, 4, 15, 8, 1960, 182.0),
    Titles.BILLIONS_IN_THE_HOLE: PaymentInfo(Titles.BILLIONS_IN_THE_HOLE, 16, 3, 9, 1960, 728.0),
    Titles.BONGO_ON_THE_CONGO: PaymentInfo(Titles.BONGO_ON_THE_CONGO, 10, 12, 9, 1960, 455.0),
    Titles.MONSTERVILLE: PaymentInfo(Titles.MONSTERVILLE, 10,  12, 10, 1960, 340.0),
    Titles.CUBE_THE: PaymentInfo(Titles.CUBE_THE, 5, 12, 10, 1960, 170.0),
    Titles.MIGHTY_BUT_MISERABLE: PaymentInfo(Titles.MIGHTY_BUT_MISERABLE, 7,  12, 10, 1960, 238.0),
    Titles.BRAIN_STRAIN: PaymentInfo(Titles.BRAIN_STRAIN, 7, 12, 10, 1960, 238),
    Titles.NOSE_KNOWS_THE: PaymentInfo(Titles.NOSE_KNOWS_THE, 1, 31, 10, 1960, -1.0),
    Titles.OLD_TIMER_THE: PaymentInfo(Titles.OLD_TIMER_THE, 1, 31, 10, 1960, 34.0),
    Titles.MECHANIZED_MESS: PaymentInfo(Titles.MECHANIZED_MESS, 1, 31, 10, 1960, 34.0),
    Titles.STRANGER_THAN_FICTION: PaymentInfo(Titles.STRANGER_THAN_FICTION, 9, 31, 10, 1960, 455.0),
    Titles.BOXED_IN: PaymentInfo(Titles.BOXED_IN, 10, 12, 11, 1960, 340.0),
    Titles.CHUGWAGON_DERBY: PaymentInfo(Titles.CHUGWAGON_DERBY, 10, 16, 11, 1960, 455.0),
    Titles.MYTHTIC_MYSTERY: PaymentInfo(Titles.MYTHTIC_MYSTERY, 14, 10, 12, 1960, 728.0),
    Titles.WILY_RIVAL: PaymentInfo(Titles.WILY_RIVAL, 4, 10, 12, 1960, 182.0),
    Titles.DUCK_LUCK: PaymentInfo(Titles.DUCK_LUCK, 10, 28, 12, 1960, 340.0),
    Titles.MR_PRIVATE_EYE: PaymentInfo(Titles.MR_PRIVATE_EYE, 10, 10, 1, 1961, 455.0),
    Titles.HOUND_HOUNDER: PaymentInfo(Titles.HOUND_HOUNDER, 10, 16, 1, 1961, 455.0),
    Titles.GOLDEN_NUGGET_BOAT_THE: PaymentInfo(Titles.GOLDEN_NUGGET_BOAT_THE, 19, 16, 2, 1961, 864.5),
    Titles.FAST_AWAY_CASTAWAY: PaymentInfo(Titles.FAST_AWAY_CASTAWAY, 4, 24, 2, 1961, 182.0),
    Titles.GIFT_LION: PaymentInfo(Titles.GIFT_LION, 4, 24, 2, 1961, 182.0),
    Titles.JET_WITCH: PaymentInfo(Titles.JET_WITCH, 10, 13, 3, 1961, 455.0),
    Titles.BOAT_BUSTER: PaymentInfo(Titles.BOAT_BUSTER, 10, 20, 3, 1961, 455.0),
    Titles.MIDAS_TOUCH_THE: PaymentInfo(Titles.MIDAS_TOUCH_THE, 17, 17, 4, 1961, 773.5),
    Titles.MONEY_BAG_GOAT: PaymentInfo(Titles.MONEY_BAG_GOAT, 6, 3, 5, 1961, 273.0),
    Titles.DUCKBURGS_DAY_OF_PERIL: PaymentInfo(Titles.DUCKBURGS_DAY_OF_PERIL, 4, 3, 5, 1961, 182.0),
    Titles.NORTHEASTER_ON_CAPE_QUACK: PaymentInfo(Titles.NORTHEASTER_ON_CAPE_QUACK, 10, 17, 5, 1961, 455.0),
    Titles.MOVIE_MAD: PaymentInfo(Titles.MOVIE_MAD, 10, 5, 6, 1961, 455.0),
    Titles.TEN_CENT_VALENTINE: PaymentInfo(Titles.TEN_CENT_VALENTINE, 10, 14, 6, 1961, 455.0),
    Titles.BUFFALOED_BY_BUFFALOES: PaymentInfo(Titles.BUFFALOED_BY_BUFFALOES, 4, 19, 6, 1961, 182.0),
    Titles.CAVE_OF_ALI_BABA: PaymentInfo(Titles.CAVE_OF_ALI_BABA, 16, 7, 7, 1961, 728.0),
    Titles.DEEP_DOWN_DOINGS: PaymentInfo(Titles.DEEP_DOWN_DOINGS, 9, 13, 7, 1961, 409.5),
    Titles.GREAT_POP_UP_THE: PaymentInfo(Titles.GREAT_POP_UP_THE, 4, 22, 8, 1961, 182.0),
    Titles.JUNGLE_BUNGLE: PaymentInfo(Titles.JUNGLE_BUNGLE, 10, 14, 9, 1961, 455.0),
    Titles.MERRY_FERRY: PaymentInfo(Titles.MERRY_FERRY, 10, 19, 9, 1961, 455.0),
    Titles.UNSAFE_SAFE_THE: PaymentInfo(Titles.UNSAFE_SAFE_THE, 19, 11, 10, 1961, 864.5),
    Titles.MUCH_LUCK_MCDUCK: PaymentInfo(Titles.MUCH_LUCK_MCDUCK, 7, 16, 10, 1961, 318.5),
    Titles.UNCLE_SCROOGE___MONKEY_BUSINESS: PaymentInfo(Titles.UNCLE_SCROOGE___MONKEY_BUSINESS, 1, 1, 11, 1961, 49.0),
    Titles.COLLECTION_DAY: PaymentInfo(Titles.COLLECTION_DAY, 1, 1, 11, 1961, 24.5),
    Titles.SEEING_IS_BELIEVING: PaymentInfo(Titles.SEEING_IS_BELIEVING, 1, 1, 11, 1961, 49.0),
    Titles.PLAYMATES: PaymentInfo(Titles.PLAYMATES, 1, 1, 11, 1961, 34.0),
    Titles.RAGS_TO_RICHES: PaymentInfo(Titles.RAGS_TO_RICHES, 1, 1, 11, 1961, 24.5),
    Titles.ART_APPRECIATION: PaymentInfo(Titles.ART_APPRECIATION, 1, 1, 11, 1961, 24.5),
    Titles.FLOWERS_ARE_FLOWERS: PaymentInfo(Titles.FLOWERS_ARE_FLOWERS, 1, 1, 11, 1961, 49.0),
    Titles.MADCAP_INVENTORS: PaymentInfo(Titles.MADCAP_INVENTORS, 4, 3, 11, 1961, 182.0),
    Titles.MEDALING_AROUND: PaymentInfo(Titles.MEDALING_AROUND, 10, 16, 11, 1961, 455.0),
    Titles.WAY_OUT_YONDER: PaymentInfo(Titles.WAY_OUT_YONDER, 10, 5, 12, 1961, 455.0),
    Titles.CANDY_KID_THE: PaymentInfo(Titles.CANDY_KID_THE, 10, 13, 12, 1961, 455.0),
    Titles.SPICY_TALE_A: PaymentInfo(Titles.SPICY_TALE_A, 18, 15, 1, 1962, 819.0),
    Titles.FINNY_FUN: PaymentInfo(Titles.FINNY_FUN, 4, 15, 1, 1962, 182.0),
    Titles.GETTING_THE_BIRD: PaymentInfo(Titles.GETTING_THE_BIRD, 1, 15, 1, 1962, 49.0),
    Titles.NEST_EGG_COLLECTOR: PaymentInfo(Titles.NEST_EGG_COLLECTOR, 1, 15, 1, 1962, 49.0),
    Titles.MILLION_DOLLAR_SHOWER: PaymentInfo(Titles.MILLION_DOLLAR_SHOWER, 1, 15, 1, 1962, 49.0),
    Titles.TRICKY_EXPERIMENT: PaymentInfo(Titles.TRICKY_EXPERIMENT, 8, 5, 2, 1962, 364.0),
    Titles.MASTER_WRECKER: PaymentInfo(Titles.MASTER_WRECKER, 10, 9, 2, 1962, 455.0),
    Titles.RAVEN_MAD: PaymentInfo(Titles.RAVEN_MAD, 10, 17, 2, 1962, 455.0),
    Titles.STALWART_RANGER: PaymentInfo(Titles.STALWART_RANGER, 10, 5, 3, 1962, 455.0),
    Titles.LOG_JOCKEY: PaymentInfo(Titles.LOG_JOCKEY, 10, 15, 3, 1962, 455.0),
    Titles.SNOW_DUSTER: PaymentInfo(Titles.SNOW_DUSTER, 4, 19, 3, 1962, 182.0),
    Titles.ODDBALL_ODYSSEY: PaymentInfo(Titles.ODDBALL_ODYSSEY, 19, 12, 4, 1962, 864.5),
    Titles.POSTHASTY_POSTMAN: PaymentInfo(Titles.POSTHASTY_POSTMAN, 4, 18, 4, 1962, 182.0),
    Titles.STATUS_SEEKER_THE: PaymentInfo(Titles.STATUS_SEEKER_THE, 20, 17, 5, 1962, 910.0),
    Titles.CHRISTMAS_CHEERS: PaymentInfo(Titles.CHRISTMAS_CHEERS, 10, 14, 6, 1962, 455.0),
    Titles.MATTER_OF_FACTORY_A: PaymentInfo(Titles.MATTER_OF_FACTORY_A, 10, 28, 6, 1962, 340.0),
    Titles.JINXED_JALOPY_RACE_THE: PaymentInfo(Titles.JINXED_JALOPY_RACE_THE, 10, 25, 6, 1962, 455.0),
    Titles.FOR_OLD_DIMES_SAKE: PaymentInfo(Titles.FOR_OLD_DIMES_SAKE, 18, 26, 7, 1962, 819.0),
    Titles.STONES_THROW_FROM_GHOST_TOWN_A: PaymentInfo(Titles.STONES_THROW_FROM_GHOST_TOWN_A, 10, 16, 8, 1962, 455.0),
    Titles.SPARE_THAT_HAIR: PaymentInfo(Titles.SPARE_THAT_HAIR, 10, 16, 8, 1962, 455.0),
    Titles.DUCKS_EYE_VIEW_OF_EUROPE_A: PaymentInfo(Titles.DUCKS_EYE_VIEW_OF_EUROPE_A, 10, 30, 8, 1962, 455.0),
    Titles.CASE_OF_THE_STICKY_MONEY_THE: PaymentInfo(Titles.CASE_OF_THE_STICKY_MONEY_THE, 20, 27, 9, 1962, 910.0),
    Titles.DUELING_TYCOONS: PaymentInfo(Titles.DUELING_TYCOONS, 1, 4, 10, 1962, 49.0),
    Titles.WISHFUL_EXCESS: PaymentInfo(Titles.WISHFUL_EXCESS, 1, 4, 10, 1962, 49.0),
    Titles.SIDEWALK_OF_THE_MIND: PaymentInfo(Titles.SIDEWALK_OF_THE_MIND, 1, 4, 10, 1962, 49.0),
    Titles.NO_BARGAIN: PaymentInfo(Titles.NO_BARGAIN, 1, 4, 10, 1962, 24.5),
    Titles.UP_AND_AT_IT: PaymentInfo(Titles.UP_AND_AT_IT, 1, 4, 10, 1962, 24.5),
    Titles.GALL_OF_THE_WILD: PaymentInfo(Titles.GALL_OF_THE_WILD, 10, 18, 10, 1962, 351.5),
    Titles.ZERO_HERO: PaymentInfo(Titles.ZERO_HERO, 10, 1, 11, 1962, 455.0),
    Titles.BEACH_BOY: PaymentInfo(Titles.BEACH_BOY, 10, 21, 11, 1962, 455.0),
    Titles.CROWN_OF_THE_MAYAS: PaymentInfo(Titles.CROWN_OF_THE_MAYAS, 21, 13, 12, 1962, 955.5),
    Titles.INVISIBLE_INTRUDER_THE: PaymentInfo(Titles.INVISIBLE_INTRUDER_THE, 6, 3, 1, 1963, 204.0),
    Titles.ISLE_OF_GOLDEN_GEESE: PaymentInfo(Titles.ISLE_OF_GOLDEN_GEESE, 23, 31, 1, 1963, 1046.5),
    Titles.TRAVEL_TIGHTWAD_THE: PaymentInfo(Titles.TRAVEL_TIGHTWAD_THE, 4, 14, 2, 1963, 136.0),
    Titles.DUCKBURG_PET_PARADE_THE: PaymentInfo(Titles.DUCKBURG_PET_PARADE_THE, 10, 14, 3, 1963, 455.0),
    Titles.HELPERS_HELPING_HAND_A: PaymentInfo(Titles.HELPERS_HELPING_HAND_A, 4, 21, 3, 1963, 182.0),
    Titles.HAVE_GUN_WILL_DANCE: PaymentInfo(Titles.HAVE_GUN_WILL_DANCE, 10, 25, 4, 1963, 455.0),
    Titles.LOST_BENEATH_THE_SEA: PaymentInfo(Titles.LOST_BENEATH_THE_SEA, 22, 6, 6, 1963, 1001.0),
    Titles.LEMONADE_FLING_THE: PaymentInfo(Titles.LEMONADE_FLING_THE, 5, 20, 6, 1963, 227.5),
    # Paid in two parts, $15 for the idea on December 27, 1962, then $34 for the art, on
    # the date given here. So are SAVED_BY_THE_BAG, IT_HAPPENED_ONE_WINTER and TICKING_DETECTOR.
    Titles.FIREMAN_SCROOGE: PaymentInfo(Titles.FIREMAN_SCROOGE, 1, 20, 6, 1963, 49.0),
    Titles.SAVED_BY_THE_BAG: PaymentInfo(Titles.SAVED_BY_THE_BAG, 1, 20, 6, 1963, 49.0),
    Titles.ONCE_UPON_A_CARNIVAL: PaymentInfo(Titles.ONCE_UPON_A_CARNIVAL, 10, 27, 6, 1963, 455.0),
    Titles.DOUBLE_MASQUERADE: PaymentInfo(Titles.DOUBLE_MASQUERADE, 10, 18, 7, 1963, 455.0),
    Titles.MAN_VERSUS_MACHINE: PaymentInfo(Titles.MAN_VERSUS_MACHINE, 4, 31, 7, 1963, 182.0),
    Titles.THRIFTY_SPENDTHRIFT_THE: PaymentInfo(Titles.THRIFTY_SPENDTHRIFT_THE, 20, 16, 8, 1963, 910.0),
    Titles.IT_HAPPENED_ONE_WINTER: PaymentInfo(Titles.IT_HAPPENED_ONE_WINTER, 1, 29, 8, 1963, 49.0),
    Titles.FEUD_AND_FAR_BETWEEN: PaymentInfo(Titles.FEUD_AND_FAR_BETWEEN, 10, 29, 8, 1963, 455.0),
    Titles.BUBBLEWEIGHT_CHAMP: PaymentInfo(Titles.BUBBLEWEIGHT_CHAMP, 10, 12, 9, 1963, 455.0),
    Titles.JONAH_GYRO: PaymentInfo(Titles.JONAH_GYRO, 4, 26, 9, 1963, 182.0),
    Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE: PaymentInfo(Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE, 22, 24, 10, 1963, 1001.0),
    Titles.CAPN_BLIGHTS_MYSTERY_SHIP: PaymentInfo(Titles.CAPN_BLIGHTS_MYSTERY_SHIP, 10, 7, 11, 1963, 455.0),
    Titles.LOONY_LUNAR_GOLD_RUSH_THE: PaymentInfo(Titles.LOONY_LUNAR_GOLD_RUSH_THE, 17, 21, 11, 1963, 773.5),
    Titles.OLYMPIAN_TORCH_BEARER_THE: PaymentInfo(Titles.OLYMPIAN_TORCH_BEARER_THE, 10, 5, 12, 1963, 455.0),
    Titles.RUG_RIDERS_IN_THE_SKY: PaymentInfo(Titles.RUG_RIDERS_IN_THE_SKY, 16, 2, 1, 1964, 773.5),
    Titles.HOW_GREEN_WAS_MY_LETTUCE: PaymentInfo(Titles.HOW_GREEN_WAS_MY_LETTUCE, 15, 30, 1, 1964, 773.5),
    Titles.GREAT_WIG_MYSTERY_THE: PaymentInfo(Titles.GREAT_WIG_MYSTERY_THE, 20, 27, 2, 1964, 910.0),
    Titles.HERO_OF_THE_DIKE: PaymentInfo(Titles.HERO_OF_THE_DIKE, 10, 12, 3, 1964, 455.0),
    Titles.INTERPLANETARY_POSTMAN: PaymentInfo(Titles.INTERPLANETARY_POSTMAN, 15, 9, 4, 1964, 682.5),
    Titles.UNFRIENDLY_ENEMIES: PaymentInfo(Titles.UNFRIENDLY_ENEMIES, 10, 6, 4, 1964, 455.0),
    Titles.BILLION_DOLLAR_SAFARI_THE: PaymentInfo(Titles.BILLION_DOLLAR_SAFARI_THE, 20, 21, 5, 1964, 910.0),
    Titles.DELIVERY_DILEMMA: PaymentInfo(Titles.DELIVERY_DILEMMA, 10, 4, 6, 1964, 340.0),
    Titles.INSTANT_HERCULES: PaymentInfo(Titles.INSTANT_HERCULES, 10, 18, 6, 1964, 455.0),
    Titles.MCDUCK_OF_ARABIA: PaymentInfo(Titles.MCDUCK_OF_ARABIA, 24, 16, 7, 1964, 1092.0),
    Titles.TICKING_DETECTOR: PaymentInfo(Titles.TICKING_DETECTOR, 1, 13, 8, 1964, 49.0),
    Titles.MYSTERY_OF_THE_GHOST_TOWN_RAILROAD: PaymentInfo(Titles.MYSTERY_OF_THE_GHOST_TOWN_RAILROAD, 24, 10, 9, 1964, 1092.0),
    Titles.DUCK_OUT_OF_LUCK: PaymentInfo(Titles.DUCK_OUT_OF_LUCK, 10, 24, 9, 1964, 455.0),
    Titles.LOCK_OUT_THE: PaymentInfo(Titles.LOCK_OUT_THE, 1, 24, 9, 1964, 49.0),
    Titles.BIGGER_THE_BEGGAR_THE: PaymentInfo(Titles.BIGGER_THE_BEGGAR_THE, 1, 8, 10, 1964, 49.0),
    Titles.PLUMMETING_WITH_PRECISION: PaymentInfo(Titles.PLUMMETING_WITH_PRECISION, 1, 8, 10, 1964, 49.0),
    Titles.SNAKE_TAKE: PaymentInfo(Titles.SNAKE_TAKE, 1, 8, 10, 1964, 49.0),
    Titles.SWAMP_OF_NO_RETURN_THE: PaymentInfo(Titles.SWAMP_OF_NO_RETURN_THE, 24, 5, 11, 1964, 1092.0),
    Titles.MONKEY_BUSINESS: PaymentInfo(Titles.MONKEY_BUSINESS, 10, 19, 11, 1964, 340.0),
    Titles.GIANT_ROBOT_ROBBERS_THE: PaymentInfo(Titles.GIANT_ROBOT_ROBBERS_THE, 20, 17, 12, 1964, 910.0),
    Titles.LAUNDRY_FOR_LESS: PaymentInfo(Titles.LAUNDRY_FOR_LESS, 1, 31, 12, 1964, 34.0),
    Titles.LONG_DISTANCE_COLLISION: PaymentInfo(Titles.LONG_DISTANCE_COLLISION, 1, 31, 12, 1964, 34.0),
    Titles.TOP_WAGES: PaymentInfo(Titles.TOP_WAGES, 1, 31, 12, 1964, 34.0),
    Titles.NORTH_OF_THE_YUKON: PaymentInfo(Titles.NORTH_OF_THE_YUKON, 24, 25, 1, 1965, 1092.0),
    Titles.DOWN_FOR_THE_COUNT: PaymentInfo(Titles.DOWN_FOR_THE_COUNT, 1, 1, 2, 1965, 34.0),
    Titles.WASTED_WORDS: PaymentInfo(Titles.WASTED_WORDS, 1, 8, 2, 1965, 34.0),
    Titles.PHANTOM_OF_NOTRE_DUCK_THE: PaymentInfo(Titles.PHANTOM_OF_NOTRE_DUCK_THE, 24, 4, 3, 1965, 1092.0),
    Titles.SO_FAR_AND_NO_SAFARI: PaymentInfo(Titles.SO_FAR_AND_NO_SAFARI, 24, 1, 4, 1965, 1092.0),
    Titles.QUEEN_OF_THE_WILD_DOG_PACK_THE: PaymentInfo(Titles.QUEEN_OF_THE_WILD_DOG_PACK_THE, 24, 12, 5, 1965, 1092.0),
    Titles.HOUSE_OF_HAUNTS: PaymentInfo(Titles.HOUSE_OF_HAUNTS, 24, 3, 8, 1965, 1092.0),
    Titles.TREASURE_OF_MARCO_POLO: PaymentInfo(Titles.TREASURE_OF_MARCO_POLO, 24, 13, 10, 1965, 1092.0),
    Titles.BEAUTY_BUSINESS_THE: PaymentInfo(Titles.BEAUTY_BUSINESS_THE, 10, 16, 11, 1965, 455.0),
    Titles.MICRO_DUCKS_FROM_OUTER_SPACE: PaymentInfo(Titles.MICRO_DUCKS_FROM_OUTER_SPACE, 24, 7, 12, 1965, 1092.0),
    Titles.NOT_SO_ANCIENT_MARINER_THE: PaymentInfo(Titles.NOT_SO_ANCIENT_MARINER_THE, 10, 13, 1, 1966, 455.0),
    Titles.HEEDLESS_HORSEMAN_THE: PaymentInfo(Titles.HEEDLESS_HORSEMAN_THE, 24, 15, 2, 1966, 1092.0),
    Titles.DOOM_DIAMOND_THE: PaymentInfo(Titles.DOOM_DIAMOND_THE, 24, 24, 3, 1966, 1092.0),
    Titles.HALL_OF_THE_MERMAID_QUEEN: PaymentInfo(Titles.HALL_OF_THE_MERMAID_QUEEN, 24, 21, 4, 1966, 1092.0),
    Titles.CATTLE_KING_THE: PaymentInfo(Titles.CATTLE_KING_THE, 24, 2, 6, 1966, 1092.0),
    Titles.KING_SCROOGE_THE_FIRST: PaymentInfo(Titles.KING_SCROOGE_THE_FIRST, 21, 22, 6, 1966, 276.0),
    # TODO(glk): Placeholder payment rows for the script-only titles added from the Barrier
    # bibliography: accepted date = Barrier submission date; payment amount unknown (-1.0).
    Titles.PAWNS_OF_THE_LOUP_GAROU: PaymentInfo(Titles.PAWNS_OF_THE_LOUP_GAROU, 21, 21, 3, 1967, 241.50),
    Titles.OFFICER_OF_THE_DAY: PaymentInfo(Titles.OFFICER_OF_THE_DAY, 14, 1, 11, 1968, 161.0),
    Titles.PERIL_OF_THE_BLACK_FOREST: PaymentInfo(Titles.PERIL_OF_THE_BLACK_FOREST, 14, 3, 10, 1969, 161),
    Titles.LIFE_SAVERS: PaymentInfo(Titles.LIFE_SAVERS, 5, 3, 10, 1969, 57.50),
    Titles.WHALE_OF_A_GOOD_DEED: PaymentInfo(Titles.WHALE_OF_A_GOOD_DEED, 14, 1, 1, 1970, 161),
    Titles.BAD_DAY_FOR_TROOP_A: PaymentInfo(Titles.BAD_DAY_FOR_TROOP_A, 6, 1, 1, 1970, 69),
    # TODO(glk): Placeholder (see note above).
    Titles.DAY_IN_A_DUCKS_LIFE_A: PaymentInfo(Titles.DAY_IN_A_DUCKS_LIFE_A, 13, 16, 2, 1970, -1.0),
    Titles.LET_SLEEPING_BONES_LIE: PaymentInfo(Titles.LET_SLEEPING_BONES_LIE, 4, 16, 3, 1970, 46),
    Titles.SAVIORS_OF_THE_LAKE: PaymentInfo(Titles.SAVIORS_OF_THE_LAKE, 13, 25, 6, 1970, 149.50),
    Titles.BOTTLED_BATTLERS: PaymentInfo(Titles.BOTTLED_BATTLERS, 12, 21, 8, 1970, 138.0),
    Titles.MAPLE_SUGAR_TIME_HOW_SWEET_IT_IS: PaymentInfo(Titles.MAPLE_SUGAR_TIME_HOW_SWEET_IT_IS, 13, 11, 9, 1970, 149.50),
    Titles.TRAITOR_IN_THE_RANKS: PaymentInfo(Titles.TRAITOR_IN_THE_RANKS, 13, 26, 10, 1970, 149.50),
    Titles.EAGLE_SAVERS: PaymentInfo(Titles.EAGLE_SAVERS, 12, 26, 10, 1970, 138.0),
    Titles.STORM_DANCERS: PaymentInfo(Titles.STORM_DANCERS, 12, 4, 3, 1971,138.0),
    Titles.HOUND_OF_THE_MOANING_HILLS: PaymentInfo(Titles.HOUND_OF_THE_MOANING_HILLS, 13, 3, 3, 1971,149.50),
    Titles.DAY_THE_MOUNTAIN_SHOOK_THE: PaymentInfo(Titles.DAY_THE_MOUNTAIN_SHOOK_THE, 13, 4, 5, 1971,149.50),
    # TODO(glk): Placeholder payment rows for the Junior Woodchucks script-only titles added
    # from the Barrier bibliography: accepted date = Barrier submission date; payment unknown.
    Titles.GOLD_OF_THE_49ERS: PaymentInfo(Titles.GOLD_OF_THE_49ERS, 12, 25, 5, 1971, -1.0),
    Titles.DUCKMADE_DISASTER: PaymentInfo(Titles.DUCKMADE_DISASTER, 13, 30, 7, 1971, -1.0),
    Titles.WAILING_WHALERS: PaymentInfo(Titles.WAILING_WHALERS, 18, 30, 9, 1971, -1.0),
    Titles.WHERE_THERES_SMOKE: PaymentInfo(Titles.WHERE_THERES_SMOKE, 16, 3, 1, 1972, -1.0),
    Titles.BE_LEERY_OF_LAKE_EERIE: PaymentInfo(Titles.BE_LEERY_OF_LAKE_EERIE, 16, 27, 1, 1972, -1.0),
    Titles.TEAHOUSE_OF_THE_WAGGIN_DRAGON: PaymentInfo(Titles.TEAHOUSE_OF_THE_WAGGIN_DRAGON, 17, 31, 3, 1972, -1.0),
    Titles.NEW_ZOO_BREWS_ADO: PaymentInfo(Titles.NEW_ZOO_BREWS_ADO, 17, 5, 6, 1972, -1.0),
    Titles.MUSIC_HATH_CHARMS: PaymentInfo(Titles.MUSIC_HATH_CHARMS, 16, 18, 9, 1972, -1.0),
    Titles.PHANTOM_JOKER_THE: PaymentInfo(Titles.PHANTOM_JOKER_THE, 15, 9, 12, 1972, -1.0),
    Titles.HARK_HARK_THE_ARK: PaymentInfo(Titles.HARK_HARK_THE_ARK, 15, 9, 3, 1973, -1.0),
    Titles.CAPTAINS_OUTRAGEOUS: PaymentInfo(Titles.CAPTAINS_OUTRAGEOUS, 15, 30, 3, 1973, -1.0),
    # Covers: placeholder rows - Barrier's bibliography has no cover payment
    # amounts. accepted = submitted date (-1s where unknown).
    Titles.FOUR_COLOR_189_COVER: PaymentInfo(Titles.FOUR_COLOR_189_COVER, 1, 16, 1, 1948, -1.0),
    Titles.COMICS_AND_STORIES_95_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_95_COVER, 1, 4, 3, 1948, -1.0),
    Titles.COMICS_AND_STORIES_96_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_96_COVER, 1, 4, 3, 1948, -1.0),
    Titles.FOUR_COLOR_199_COVER: PaymentInfo(Titles.FOUR_COLOR_199_COVER, 1, 29, 4, 1948, -1.0),
    Titles.FOUR_COLOR_203_COVER: PaymentInfo(Titles.FOUR_COLOR_203_COVER, 1, 29, 7, 1948, -1.0),
    Titles.FOUR_COLOR_223_COVER: PaymentInfo(Titles.FOUR_COLOR_223_COVER, 1, 24, 11, 1948, -1.0),
    Titles.COMICS_AND_STORIES_104_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_104_COVER, 1, 9, 12, 1948, -1.0),
    Titles.COMICS_AND_STORIES_108_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_108_COVER, 1, 23, 2, 1949, -1.0),
    Titles.FOUR_COLOR_238_COVER: PaymentInfo(Titles.FOUR_COLOR_238_COVER, 1, 17, 3, 1949, -1.0),
    Titles.COMICS_AND_STORIES_109_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_109_COVER, 1, 16, 6, 1949, -1.0),
    Titles.FOUR_COLOR_256_COVER: PaymentInfo(Titles.FOUR_COLOR_256_COVER, 1, 21, 7, 1949, -1.0),
    Titles.FOUR_COLOR_263_COVER: PaymentInfo(Titles.FOUR_COLOR_263_COVER, 1, 6, 10, 1949, -1.0),
    Titles.FOUR_COLOR_275_COVER: PaymentInfo(Titles.FOUR_COLOR_275_COVER, 1, 10, 11, 1949, -1.0),
    Titles.FOUR_COLOR_282_COVER: PaymentInfo(Titles.FOUR_COLOR_282_COVER, 1, 23, 2, 1950, -1.0),
    Titles.COMICS_AND_STORIES_130_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_130_COVER, 1, 22, 2, 1951, -1.0),
    Titles.COMICS_AND_STORIES_131_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_131_COVER, 1, 1, 3, 1951, -1.0),
    Titles.COMICS_AND_STORIES_132_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_132_COVER, 1, 3, 3, 1951, -1.0),
    Titles.FOUR_COLOR_353_COVER: PaymentInfo(Titles.FOUR_COLOR_353_COVER, 1, 8, 3, 1951, -1.0),
    Titles.FOUR_COLOR_348_COVER: PaymentInfo(Titles.FOUR_COLOR_348_COVER, 1, 5, 4, 1951, -1.0),
    Titles.COMICS_AND_STORIES_133_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_133_COVER, 1, 5, 5, 1951, -1.0),
    Titles.COMICS_AND_STORIES_134_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_134_COVER, 1, 10, 5, 1951, -1.0),
    Titles.COMICS_AND_STORIES_135_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_135_COVER, 1, 10, 5, 1951, -1.0),
    Titles.COMICS_AND_STORIES_137_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_137_COVER, 1, -1, -1, -1, -1.0),
    Titles.COMICS_AND_STORIES_138_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_138_COVER, 1, -1, -1, -1, -1.0),
    Titles.COMICS_AND_STORIES_139_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_139_COVER, 1, 10, 5, 1951, -1.0),
    Titles.FOUR_COLOR_356_COVER: PaymentInfo(Titles.FOUR_COLOR_356_COVER, 1, 24, 5, 1951, -1.0),
    Titles.FOUR_COLOR_367_COVER: PaymentInfo(Titles.FOUR_COLOR_367_COVER, 1, 24, 5, 1951, -1.0),
    Titles.COMICS_AND_STORIES_136_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_136_COVER, 1, 2, 8, 1951, -1.0),
    Titles.FOUR_COLOR_386_COVER: PaymentInfo(Titles.FOUR_COLOR_386_COVER, 1, 27, 9, 1951, -1.0),
    Titles.COMICS_AND_STORIES_140_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_140_COVER, 1, -1, -1, -1, -1.0),
    Titles.COMICS_AND_STORIES_141_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_141_COVER, 1, 27, 9, 1951, -1.0),
    Titles.COMICS_AND_STORIES_142_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_142_COVER, 1, -1, -1, -1, -1.0),
    Titles.FOUR_COLOR_394_COVER: PaymentInfo(Titles.FOUR_COLOR_394_COVER, 1, 8, 11, 1951, -1.0),
    Titles.FOUR_COLOR_408_COVER: PaymentInfo(Titles.FOUR_COLOR_408_COVER, 1, 3, 1, 1952, -1.0),
    Titles.COMICS_AND_STORIES_143_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_143_COVER, 1, 3, 1, 1952, -1.0),
    Titles.COMICS_AND_STORIES_144_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_144_COVER, 1, 3, 1, 1952, -1.0),
    Titles.COMICS_AND_STORIES_145_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_145_COVER, 1, 3, 1, 1952, -1.0),
    Titles.COMICS_AND_STORIES_146_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_146_COVER, 1, 3, 1, 1952, -1.0),
    Titles.FOUR_COLOR_422_COVER: PaymentInfo(Titles.FOUR_COLOR_422_COVER, 1, 21, 2, 1952, -1.0),
    Titles.DONALD_DUCK_26_COVER: PaymentInfo(Titles.DONALD_DUCK_26_COVER, 1, 10, 4, 1952, -1.0),
    Titles.DONALD_DUCK_27_COVER: PaymentInfo(Titles.DONALD_DUCK_27_COVER, 1, 31, 7, 1952, -1.0),
    Titles.FOUR_COLOR_450_COVER: PaymentInfo(Titles.FOUR_COLOR_450_COVER, 1, 31, 7, 1952, -1.0),
    Titles.COMICS_AND_STORIES_147_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_147_COVER, 1, 31, 7, 1952, -1.0),
    Titles.COMICS_AND_STORIES_148_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_148_COVER, 1, 31, 7, 1952, -1.0),
    Titles.COMICS_AND_STORIES_149_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_149_COVER, 1, 31, 7, 1952, -1.0),
    Titles.COMICS_AND_STORIES_152_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_152_COVER, 1, 14, 8, 1952, -1.0),
    Titles.DONALD_DUCK_28_COVER: PaymentInfo(Titles.DONALD_DUCK_28_COVER, 1, 28, 8, 1952, -1.0),
    Titles.FOUR_COLOR_456_COVER: PaymentInfo(Titles.FOUR_COLOR_456_COVER, 1, 28, 8, 1952, -1.0),
    Titles.COMICS_AND_STORIES_150_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_150_COVER, 1, 18, 9, 1952, -1.0),
    Titles.COMICS_AND_STORIES_151_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_151_COVER, 1, 2, 10, 1952, -1.0),
    Titles.COMICS_AND_STORIES_153_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_153_COVER, 1, 2, 10, 1952, -1.0),
    Titles.COMICS_AND_STORIES_154_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_154_COVER, 1, 2, 10, 1952, -1.0),
    Titles.DONALD_DUCK_29_COVER: PaymentInfo(Titles.DONALD_DUCK_29_COVER, 1, 9, 10, 1952, -1.0),
    Titles.DONALD_DUCK_30_COVER: PaymentInfo(Titles.DONALD_DUCK_30_COVER, 1, 9, 10, 1952, -1.0),
    Titles.COMICS_AND_STORIES_155_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_155_COVER, 1, 6, 12, 1952, -1.0),
    Titles.COMICS_AND_STORIES_158_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_158_COVER, 1, 6, 12, 1952, -1.0),
    Titles.FOUR_COLOR_495_COVER: PaymentInfo(Titles.FOUR_COLOR_495_COVER, 1, 6, 3, 1953, -1.0),
    Titles.COMICS_AND_STORIES_157_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_157_COVER, 1, 12, 3, 1953, -1.0),
    Titles.COMICS_AND_STORIES_156_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_156_COVER, 1, 6, 4, 1953, -1.0),
    Titles.COMICS_AND_STORIES_159_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_159_COVER, 1, 9, 4, 1953, -1.0),
    Titles.COMICS_AND_STORIES_164_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_164_COVER, 1, 9, 4, 1953, -1.0),
    Titles.UNCLE_SCROOGE_4_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_4_COVER, 1, 7, 5, 1953, -1.0),
    Titles.COMICS_AND_STORIES_160_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_160_COVER, 1, 8, 6, 1953, -1.0),
    Titles.COMICS_AND_STORIES_161_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_161_COVER, 1, 8, 6, 1953, -1.0),
    Titles.COMICS_AND_STORIES_162_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_162_COVER, 1, 9, 7, 1953, -1.0),
    Titles.UNCLE_SCROOGE_5_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_5_COVER, 1, 30, 7, 1953, -1.0),
    Titles.DONALD_DUCK_35_COVER: PaymentInfo(Titles.DONALD_DUCK_35_COVER, 1, 8, 10, 1953, -1.0),
    Titles.UNCLE_SCROOGE_7_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_7_COVER, 1, 8, 10, 1953, -1.0),
    Titles.UNCLE_SCROOGE_8_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_8_COVER, 1, 8, 10, 1953, -1.0),
    Titles.UNCLE_SCROOGE_9_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_9_COVER, 1, 8, 10, 1953, -1.0),
    Titles.UNCLE_SCROOGE_6_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_6_COVER, 1, -1, -1, -1, -1.0),
    Titles.COMICS_AND_STORIES_163_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_163_COVER, 1, 6, 11, 1953, -1.0),
    Titles.COMICS_AND_STORIES_166_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_166_COVER, 1, 6, 11, 1953, -1.0),
    Titles.COMICS_AND_STORIES_168_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_168_COVER, 1, 6, 11, 1953, -1.0),
    Titles.COMICS_AND_STORIES_165_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_165_COVER, 1, 31, 12, 1953, -1.0),
    Titles.COMICS_AND_STORIES_176_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_176_COVER, 1, 11, 2, 1954, -1.0),
    Titles.COMICS_AND_STORIES_167_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_167_COVER, 1, 18, 3, 1954, -1.0),
    Titles.COMICS_AND_STORIES_171_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_171_COVER, 1, 15, 4, 1954, -1.0),
    Titles.COMICS_AND_STORIES_169_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_169_COVER, 1, 22, 4, 1954, -1.0),
    Titles.COMICS_AND_STORIES_170_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_170_COVER, 1, 22, 4, 1954, -1.0),
    Titles.COMICS_AND_STORIES_172_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_172_COVER, 1, 29, 4, 1954, -1.0),
    Titles.COMICS_AND_STORIES_173_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_173_COVER, 1, 12, 8, 1954, -1.0),
    Titles.UNCLE_SCROOGE_10_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_10_COVER, 1, 23, 9, 1954, -1.0),
    Titles.COMICS_AND_STORIES_174_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_174_COVER, 1, 14, 10, 1954, -1.0),
    Titles.COMICS_AND_STORIES_175_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_175_COVER, 1, 14, 10, 1954, -1.0),
    Titles.COMICS_AND_STORIES_177_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_177_COVER, 1, 23, 12, 1954, -1.0),
    Titles.COMICS_AND_STORIES_178_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_178_COVER, 1, 23, 12, 1954, -1.0),
    Titles.UNCLE_SCROOGE_11_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_11_COVER, 1, 24, 2, 1955, -1.0),
    Titles.UNCLE_SCROOGE_12_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_12_COVER, 1, 26, 5, 1955, -1.0),
    Titles.DONALD_DUCK_44_COVER: PaymentInfo(Titles.DONALD_DUCK_44_COVER, 1, 23, 6, 1955, -1.0),
    Titles.COMICS_AND_STORIES_183_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_183_COVER, 1, 23, 6, 1955, -1.0),
    Titles.UNCLE_SCROOGE_13_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_13_COVER, 1, 1, 9, 1955, -1.0),
    Titles.DONALD_DUCK_46_COVER: PaymentInfo(Titles.DONALD_DUCK_46_COVER, 1, 15, 9, 1955, -1.0),
    Titles.UNCLE_SCROOGE_15_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_15_COVER, 1, 15, 9, 1955, -1.0),
    Titles.UNCLE_SCROOGE_16_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_16_COVER, 1, 17, 11, 1955, 50.0),
    Titles.UNCLE_SCROOGE_14_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_14_COVER, 1, 8, 12, 1955, -1.0),
    Titles.UNCLE_SCROOGE_16_BACK_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_16_BACK_COVER, 1, 24, 5, 1956, -1.0),
    Titles.UNCLE_SCROOGE_17_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_17_COVER, 1, 16, 8, 1956, -1.0),
    Titles.UNCLE_SCROOGE_18_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_18_COVER, 1, 16, 8, 1956, -1.0),
    Titles.DONALD_DUCK_52_COVER: PaymentInfo(Titles.DONALD_DUCK_52_COVER, 1, 6, 9, 1956, -1.0),
    Titles.COMICS_AND_STORIES_198_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_198_COVER, 1, 6, 9, 1956, -1.0),
    Titles.COMICS_AND_STORIES_199_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_199_COVER, 1, 6, 9, 1956, -1.0),
    Titles.DONALD_DUCK_55_COVER: PaymentInfo(Titles.DONALD_DUCK_55_COVER, 1, 18, 10, 1956, -1.0),
    Titles.UNCLE_SCROOGE_19_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_19_COVER, 1, 18, 10, 1956, -1.0),
    Titles.COMICS_AND_STORIES_200_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_200_COVER, 1, 29, 11, 1956, -1.0),
    Titles.COMICS_AND_STORIES_204_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_204_COVER, 1, 25, 1, 1957, -1.0),
    Titles.COMICS_AND_STORIES_206_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_206_COVER, 1, 31, 1, 1957, -1.0),
    Titles.COMICS_AND_STORIES_213_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_213_COVER, 1, 21, 2, 1957, -1.0),
    Titles.COMICS_AND_STORIES_207_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_207_COVER, 1, 14, 3, 1957, -1.0),
    Titles.UNCLE_SCROOGE_23_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_23_COVER, 1, 23, 5, 1957, -1.0),
    Titles.UNCLE_SCROOGE_20_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_20_COVER, 1, 29, 5, 1957, -1.0),
    Titles.COMICS_AND_STORIES_208_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_208_COVER, 1, 29, 5, 1957, -1.0),
    Titles.UNCLE_SCROOGE_22_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_22_COVER, 1, 20, 6, 1957, -1.0),
    Titles.DONALD_DUCK_57_COVER: PaymentInfo(Titles.DONALD_DUCK_57_COVER, 1, 25, 7, 1957, -1.0),
    Titles.UNCLE_SCROOGE_21_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_21_COVER, 1, 15, 8, 1957, -1.0),
    Titles.COMICS_AND_STORIES_209_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_209_COVER, 1, 15, 8, 1957, -1.0),
    Titles.UNCLE_SCROOGE_24_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_24_COVER, 1, 10, 10, 1957, -1.0),
    Titles.COMICS_AND_STORIES_212_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_212_COVER, 1, 7, 11, 1957, -1.0),
    Titles.COMICS_AND_STORIES_214_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_214_COVER, 1, 7, 11, 1957, -1.0),
    Titles.COMICS_AND_STORIES_215_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_215_COVER, 1, 19, 12, 1957, -1.0),
    Titles.COMICS_AND_STORIES_216_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_216_COVER, 1, 7, 2, 1958, -1.0),
    Titles.COMICS_AND_STORIES_218_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_218_COVER, 1, 4, 4, 1958, -1.0),
    Titles.COMICS_AND_STORIES_220_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_220_COVER, 1, 4, 4, 1958, -1.0),
    Titles.DONALD_DUCK_65_COVER: PaymentInfo(Titles.DONALD_DUCK_65_COVER, 1, 20, 4, 1958, -1.0),
    Titles.UNCLE_SCROOGE_25_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_25_COVER, 1, 4, 8, 1958, -1.0),
    Titles.UNCLE_SCROOGE_30_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_30_COVER, 1, 4, 8, 1958, -1.0),
    Titles.COMICS_AND_STORIES_226_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_226_COVER, 1, 20, 9, 1958, -1.0),
    Titles.UNCLE_SCROOGE_26_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_26_COVER, 1, 1, 10, 1958, -1.0),
    Titles.UNCLE_SCROOGE_27_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_27_COVER, 1, 1, 10, 1958, -1.0),
    Titles.COMICS_AND_STORIES_228_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_228_COVER, 1, 1, 10, 1958, -1.0),
    Titles.COMICS_AND_STORIES_229_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_229_COVER, 1, 22, 11, 1958, -1.0),
    Titles.COMICS_AND_STORIES_240_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_240_COVER, 1, 22, 11, 1958, -1.0),
    Titles.COMICS_AND_STORIES_230_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_230_COVER, 1, 2, 1, 1959, -1.0),
    Titles.COMICS_AND_STORIES_231_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_231_COVER, 1, 2, 1, 1959, -1.0),
    Titles.COMICS_AND_STORIES_233_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_233_COVER, 1, 2, 1, 1959, -1.0),
    Titles.COMICS_AND_STORIES_237_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_237_COVER, 1, 22, 1, 1959, -1.0),
    Titles.FOUR_COLOR_1047_COVER: PaymentInfo(Titles.FOUR_COLOR_1047_COVER, 1, 4, 2, 1959, -1.0),
    Titles.FOUR_COLOR_1047_INSIDE_FRONT_COVER: PaymentInfo(Titles.FOUR_COLOR_1047_INSIDE_FRONT_COVER, 1, 18, 3, 1959, -1.0),
    Titles.COMICS_AND_STORIES_236_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_236_COVER, 1, 1, 4, 1959, -1.0),
    Titles.COMICS_AND_STORIES_243_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_243_COVER, 1, 23, 4, 1959, -1.0),
    Titles.COMICS_AND_STORIES_232_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_232_COVER, 1, 12, 6, 1959, -1.0),
    Titles.UNCLE_SCROOGE_28_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_28_COVER, 1, 11, 7, 1959, -1.0),
    Titles.UNCLE_SCROOGE_29_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_29_COVER, 1, 11, 7, 1959, -1.0),
    Titles.FOUR_COLOR_1073_COVER: PaymentInfo(Titles.FOUR_COLOR_1073_COVER, 1, 18, 7, 1959, -1.0),
    Titles.UNCLE_SCROOGE_32_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_32_COVER, 1, 31, 7, 1959, -1.0),
    Titles.COMICS_AND_STORIES_235_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_235_COVER, 1, 31, 7, 1959, -1.0),
    Titles.UNCLE_SCROOGE_31_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_31_COVER, 1, 12, 8, 1959, -1.0),
    Titles.DONALD_DUCK_70_COVER: PaymentInfo(Titles.DONALD_DUCK_70_COVER, 1, 21, 8, 1959, -1.0),
    Titles.FOUR_COLOR_1095_COVER: PaymentInfo(Titles.FOUR_COLOR_1095_COVER, 1, 28, 9, 1959, -1.0),
    Titles.DONALD_DUCK_71_COVER: PaymentInfo(Titles.DONALD_DUCK_71_COVER, 1, 22, 10, 1959, -1.0),
    Titles.DONALD_DUCK_72_COVER: PaymentInfo(Titles.DONALD_DUCK_72_COVER, 1, 22, 10, 1959, -1.0),
    Titles.FOUR_COLOR_1099_COVER: PaymentInfo(Titles.FOUR_COLOR_1099_COVER, 1, 22, 10, 1959, -1.0),
    Titles.DONALD_DUCK_73_COVER: PaymentInfo(Titles.DONALD_DUCK_73_COVER, 1, 27, 11, 1959, -1.0),
    Titles.COMICS_AND_STORIES_238_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_238_COVER, 1, 7, 1, 1960, -1.0),
    Titles.COMICS_AND_STORIES_242_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_242_COVER, 1, 26, 2, 1960, -1.0),
    Titles.FOUR_COLOR_1140_COVER: PaymentInfo(Titles.FOUR_COLOR_1140_COVER, 1, 18, 4, 1960, -1.0),
    Titles.COMICS_AND_STORIES_241_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_241_COVER, 1, 18, 4, 1960, -1.0),
    Titles.UNCLE_SCROOGE_33_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_33_COVER, 1, 21, 4, 1960, -1.0),
    Titles.MERRY_CHRISTMAS_39_COVER: PaymentInfo(Titles.MERRY_CHRISTMAS_39_COVER, 1, 25, 4, 1960, -1.0),
    Titles.UNCLE_DONALD_AND_HIS_NEPHEWS_FAMILY_FUN_1_COVER: PaymentInfo(Titles.UNCLE_DONALD_AND_HIS_NEPHEWS_FAMILY_FUN_1_COVER, 1, 25, 4, 1960, -1.0),
    Titles.UNCLE_SCROOGE_34_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_34_COVER, 1, 25, 7, 1960, -1.0),
    Titles.COMICS_AND_STORIES_247_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_247_COVER, 1, 25, 7, 1960, -1.0),
    Titles.UNCLE_SCROOGE_35_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_35_COVER, 1, 1, 8, 1960, -1.0),
    Titles.DONALD_DUCK_78_COVER: PaymentInfo(Titles.DONALD_DUCK_78_COVER, 1, 8, 8, 1960, -1.0),
    Titles.UNCLE_SCROOGE_36_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_36_COVER, 1, 3, 9, 1960, -1.0),
    Titles.DONALD_DUCK_77_COVER: PaymentInfo(Titles.DONALD_DUCK_77_COVER, 1, 19, 9, 1960, -1.0),
    Titles.DONALD_DUCK_79_COVER: PaymentInfo(Titles.DONALD_DUCK_79_COVER, 1, 19, 9, 1960, -1.0),
    Titles.COMICS_AND_STORIES_250_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_250_COVER, 1, 19, 9, 1960, -1.0),
    Titles.COMICS_AND_STORIES_253_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_253_COVER, 1, 19, 9, 1960, -1.0),
    Titles.FOUR_COLOR_1184_COVER: PaymentInfo(Titles.FOUR_COLOR_1184_COVER, 1, 1, 10, 1960, -1.0),
    Titles.COMICS_AND_STORIES_256_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_256_COVER, 1, 23, 1, 1961, -1.0),
    Titles.DONALD_DUCK_80_COVER: PaymentInfo(Titles.DONALD_DUCK_80_COVER, 1, 4, 3, 1961, -1.0),
    Titles.UNCLE_SCROOGE_37_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_37_COVER, 1, 27, 3, 1961, -1.0),
    Titles.FOUR_COLOR_1239_COVER: PaymentInfo(Titles.FOUR_COLOR_1239_COVER, 1, 8, 4, 1961, -1.0),
    Titles.FOUR_COLOR_1267_COVER: PaymentInfo(Titles.FOUR_COLOR_1267_COVER, 1, 8, 4, 1961, -1.0),
    Titles.COMICS_AND_STORIES_261_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_261_COVER, 1, 21, 4, 1961, -1.0),
    Titles.GYRO_GEARLOOSE_1_COVER: PaymentInfo(Titles.GYRO_GEARLOOSE_1_COVER, 1, 3, 5, 1961, -1.0),
    Titles.COMICS_AND_STORIES_260_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_260_COVER, 1, 7, 9, 1961, -1.0),
    Titles.UNCLE_SCROOGE_39_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_39_COVER, 1, 1, 11, 1961, -1.0),
    Titles.DONALD_DUCK_83_COVER: PaymentInfo(Titles.DONALD_DUCK_83_COVER, 1, 6, 11, 1961, -1.0),
    Titles.UNCLE_SCROOGE_40_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_40_COVER, 1, 21, 5, 1962, -1.0),
    Titles.UNCLE_SCROOGE_43_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_43_COVER, 1, 5, 11, 1962, -1.0),
    Titles.UNCLE_SCROOGE_44_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_44_COVER, 1, 17, 1, 1963, -1.0),
    Titles.DONALD_DUCK_ALBUM_1_COVER: PaymentInfo(Titles.DONALD_DUCK_ALBUM_1_COVER, 1, 23, 1, 1963, -1.0),
    Titles.COMICS_AND_STORIES_276_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_276_COVER, 1, 21, 2, 1963, -1.0),
    Titles.UNCLE_SCROOGE_45_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_45_COVER, 1, 6, 3, 1963, -1.0),
    Titles.COMICS_AND_STORIES_277_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_277_COVER, 1, 4, 4, 1963, -1.0),
    Titles.COMICS_AND_STORIES_278_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_278_COVER, 1, 8, 5, 1963, -1.0),
    Titles.UNCLE_SCROOGE_46_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_46_COVER, 1, 4, 6, 1963, -1.0),
    Titles.COMICS_AND_STORIES_279_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_279_COVER, 1, 1, 7, 1963, -1.0),
    Titles.COMICS_AND_STORIES_280_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_280_COVER, 1, 5, 8, 1963, -1.0),
    Titles.UNCLE_SCROOGE_47_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_47_COVER, 1, 21, 8, 1963, -1.0),
    Titles.COMICS_AND_STORIES_281_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_281_COVER, 1, 6, 9, 1963, -1.0),
    Titles.COMICS_AND_STORIES_282_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_282_COVER, 1, 16, 9, 1963, -1.0),
    Titles.UNCLE_SCROOGE_48_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_48_COVER, 1, 15, 10, 1963, -1.0),
    Titles.COMICS_AND_STORIES_283_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_283_COVER, 1, 31, 10, 1963, -1.0),
    Titles.UNCLE_SCROOGE_49_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_49_COVER, 1, 12, 11, 1963, -1.0),
    Titles.UNCLE_SCROOGE_50_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_50_COVER, 1, 26, 12, 1963, -1.0),
    Titles.UNCLE_SCROOGE_51_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_51_COVER, 1, 18, 1, 1964, -1.0),
    Titles.UNCLE_SCROOGE_52_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_52_COVER, 1, 19, 2, 1964, -1.0),
    Titles.COMICS_AND_STORIES_288_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_288_COVER, 1, 18, 3, 1964, -1.0),
    Titles.UNCLE_SCROOGE_53_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_53_COVER, 1, 27, 3, 1964, -1.0),
    Titles.COMICS_AND_STORIES_289_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_289_COVER, 1, 22, 4, 1964, -1.0),
    Titles.UNCLE_SCROOGE_54_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_54_COVER, 1, 11, 5, 1964, -1.0),
    Titles.COMICS_AND_STORIES_290_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_290_COVER, 1, 15, 5, 1964, -1.0),
    Titles.COMICS_AND_STORIES_291_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_291_COVER, 1, 29, 5, 1964, -1.0),
    Titles.COMICS_AND_STORIES_292_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_292_COVER, 1, 16, 6, 1964, -1.0),
    Titles.UNCLE_SCROOGE_55_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_55_COVER, 1, 13, 7, 1964, -1.0),
    Titles.UNCLE_SCROOGE_56_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_56_COVER, 1, 31, 8, 1964, -1.0),
    Titles.UNCLE_SCROOGE_56_INSIDE_FRONT_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_56_INSIDE_FRONT_COVER, 1, 31, 8, 1964, -1.0),
    Titles.COMICS_AND_STORIES_295_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_295_COVER, 1, 9, 10, 1964, -1.0),
    Titles.COMICS_AND_STORIES_296_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_296_COVER, 1, 9, 10, 1964, -1.0),
    Titles.UNCLE_SCROOGE_57_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_57_COVER, 1, 19, 10, 1964, -1.0),
    Titles.DONALD_DUCK_101_COVER: PaymentInfo(Titles.DONALD_DUCK_101_COVER, 1, 23, 10, 1964, -1.0),
    Titles.COMICS_AND_STORIES_297_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_297_COVER, 1, 28, 11, 1964, -1.0),
    Titles.UNCLE_SCROOGE_58_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_58_COVER, 1, 3, 12, 1964, -1.0),
    Titles.COMICS_AND_STORIES_298_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_298_COVER, 1, 22, 12, 1964, -1.0),
    Titles.UNCLE_SCROOGE_59_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_59_COVER, 1, 16, 1, 1965, -1.0),
    Titles.DONALD_DUCK_103_COVER: PaymentInfo(Titles.DONALD_DUCK_103_COVER, 1, 18, 2, 1965, -1.0),
    Titles.UNCLE_SCROOGE_60_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_60_COVER, 1, 15, 3, 1965, -1.0),
    Titles.COMICS_AND_STORIES_301_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_301_COVER, 1, 15, 3, 1965, -1.0),
    Titles.UNCLE_SCROOGE_61_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_61_COVER, 1, 15, 5, 1965, -1.0),
    Titles.COMICS_AND_STORIES_303_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_303_COVER, 1, 25, 5, 1965, -1.0),
    Titles.DONALD_DUCK_105_COVER: PaymentInfo(Titles.DONALD_DUCK_105_COVER, 1, 23, 6, 1965, -1.0),
    Titles.COMICS_AND_STORIES_304_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_304_COVER, 1, 24, 6, 1965, -1.0),
    Titles.DONALD_DUCK_106_COVER: PaymentInfo(Titles.DONALD_DUCK_106_COVER, 1, 22, 7, 1965, -1.0),
    Titles.UNCLE_SCROOGE_62_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_62_COVER, 1, 22, 7, 1965, -1.0),
    Titles.COMICS_AND_STORIES_306_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_306_COVER, 1, 26, 8, 1965, -1.0),
    Titles.UNCLE_SCROOGE_63_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_63_COVER, 1, 12, 9, 1965, -1.0),
    Titles.COMICS_AND_STORIES_307_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_307_COVER, 1, 1, 10, 1965, -1.0),
    Titles.UNCLE_SCROOGE_64_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_64_COVER, 1, 23, 12, 1965, -1.0),
    Titles.COMICS_AND_STORIES_309_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_309_COVER, 1, 2, 1, 1966, -1.0),
    Titles.UNCLE_SCROOGE_65_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_65_COVER, 1, 27, 1, 1966, -1.0),
    Titles.COMICS_AND_STORIES_310_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_310_COVER, 1, 28, 1, 1966, -1.0),
    Titles.UNCLE_SCROOGE_66_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_66_COVER, 1, 21, 3, 1966, -1.0),
    Titles.COMICS_AND_STORIES_313_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_313_COVER, 1, 6, 4, 1966, -1.0),
    Titles.COMICS_AND_STORIES_314_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_314_COVER, 1, 28, 4, 1966, -1.0),
    Titles.UNCLE_SCROOGE_70_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_70_COVER, 1, 21, 5, 1966, -1.0),
    Titles.COMICS_AND_STORIES_315_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_315_COVER, 1, 2, 6, 1966, -1.0),
    Titles.DONALD_DUCK_111_COVER: PaymentInfo(Titles.DONALD_DUCK_111_COVER, 1, 9, 6, 1966, -1.0),
    Titles.COMICS_AND_STORIES_316_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_316_COVER, 1, 15, 6, 1966, -1.0),
    Titles.UNCLE_SCROOGE_68_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_68_COVER, 1, 20, 7, 1966, -1.0),
    Titles.UNCLE_SCROOGE_69_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_69_COVER, 1, 30, 9, 1966, -1.0),
    Titles.COMICS_AND_STORIES_319_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_319_COVER, 1, 30, 9, 1966, -1.0),
    Titles.COMICS_AND_STORIES_321_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_321_COVER, 1, 27, 10, 1966, -1.0),
    Titles.COMICS_AND_STORIES_322_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_322_COVER, 1, 15, 12, 1966, -1.0),
    Titles.UNCLE_SCROOGE_71_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_71_COVER, 1, 18, 1, 1967, -1.0),
    Titles.COMICS_AND_STORIES_324_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_324_COVER, 1, 15, 2, 1967, -1.0),
    Titles.COMICS_AND_STORIES_326_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_326_COVER, 1, 25, 3, 1967, -1.0),
    Titles.COMICS_AND_STORIES_328_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_328_COVER, 1, 21, 6, 1967, -1.0),
    Titles.COMICS_AND_STORIES_329_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_329_COVER, 1, 11, 8, 1967, -1.0),
    Titles.COMICS_AND_STORIES_331_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_331_COVER, 1, 15, 9, 1967, -1.0),
    Titles.COMICS_AND_STORIES_332_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_332_COVER, 1, 9, 10, 1967, -1.0),
    Titles.COMICS_AND_STORIES_334_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_334_COVER, 1, 23, 1, 1968, -1.0),
    Titles.COMICS_AND_STORIES_341_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_341_COVER, 1, 7, 6, 1968, -1.0),
    Titles.COMICS_AND_STORIES_342_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_342_COVER, 1, 28, 8, 1968, -1.0),
    Titles.DONALD_DUCK_126_COVER: PaymentInfo(Titles.DONALD_DUCK_126_COVER, 1, 18, 12, 1968, -1.0),
    Titles.COMICS_AND_STORIES_350_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_350_COVER, 1, 12, 4, 1969, -1.0),
    Titles.COMICS_AND_STORIES_351_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_351_COVER, 1, 6, 5, 1969, -1.0),
    Titles.DAISY_AND_DONALD_25_COVER: PaymentInfo(Titles.DAISY_AND_DONALD_25_COVER, 1, -1, -1, -1, -1.0),
    Titles.DONALD_DUCK_ALBUM_1_BACK_COVER: PaymentInfo(Titles.DONALD_DUCK_ALBUM_1_BACK_COVER, 1, -1, -1, -1, -1.0),
    Titles.HUEY_DEWEY_AND_LOUIE_JUNIOR_WOODCHUCKS_9_COVER: PaymentInfo(Titles.HUEY_DEWEY_AND_LOUIE_JUNIOR_WOODCHUCKS_9_COVER, 1, -1, -1, -1, -1.0),
    Titles.UNCLE_SCROOGE_40_BACK_COVER: PaymentInfo(Titles.UNCLE_SCROOGE_40_BACK_COVER, 1, -1, -1, -1, -1.0),
    Titles.COMICS_AND_STORIES_405_COVER: PaymentInfo(Titles.COMICS_AND_STORIES_405_COVER, 1, -1, -1, -1, -1.0),
}
# fmt: on


# The titles whose accepted date is before the date Barks submitted them. The accepted
# dates are those of cbarks.dk's payment pages, except for "Life Savers" and "Eagle
# Savers", which the pages do not have. The submitted dates agree with Barrier's
# bibliography. For some one-pagers the accepted date is the day the idea was accepted,
# before the art was drawn. "Somethin' Fishy Here" has no day on the site, only
# September, so its 1st is a stand-in. `validate_payment_data` fails on any other title
# accepted before it was submitted, and on a title here that no longer is.
ACCEPTED_BEFORE_SUBMITTED_TITLES = frozenset(
    {
        Titles.LOST_IN_THE_ANDES,
        Titles.LUCK_OF_THE_NORTH,
        Titles.CHRISTMAS_FOR_SHACKTOWN_A,
        Titles.SOMETHIN_FISHY_HERE,
        Titles.BARBER_COLLEGE,
        Titles.FOLLOW_THE_RAINBOW,
        Titles.ITCHING_TO_SHARE,
        Titles.BALLET_EVASIONS,
        Titles.CHEAPEST_WEIGH_THE,
        Titles.TEMPER_TAMPERING,
        Titles.WRONG_NUMBER,
        Titles.DINER_DILEMMA,
        Titles.DONALD_DUCK_TELLS_ABOUT_KITES,
        Titles.DOG_SITTER_THE,
        Titles.MYSTERY_OF_THE_LOCH,
        Titles.OFFICER_OF_THE_DAY,
        Titles.LIFE_SAVERS,
        Titles.EAGLE_SAVERS,
    }
)


def validate_payment_data() -> None:
    """Check each title's payment row against its submission date.

    Prints every problem and a summary line, then fails on the first kind found.

    Raises:
        AssertionError: If a multi-page title has no payment, if a title not in
            ``ACCEPTED_BEFORE_SUBMITTED_TITLES`` was accepted before it was submitted,
            if a title in that set no longer is, or if a title was accepted more than
            13 months after it was submitted.

    """
    # TODO: Use this when all titles configured.
    # assert len(BARKS_PAYMENTS) == len(BARKS_TITLE_INFO), (
    #     f"Num payments = {len(BARKS_PAYMENTS)}, num titles = {len(BARKS_TITLE_INFO)}"
    # )

    missing_payment_errors = 0
    missing_one_pager_payments = 0
    date_order_errors = 0
    known_date_order_cases = 0
    stale_date_order_cases = 0
    date_gap_errors = 0
    max_acceptance_months_gap = 13
    max_acceptance_gap = relativedelta(months=max_acceptance_months_gap)

    for title_info in BARKS_TITLE_INFO:
        title = title_info.title
        if title in NON_COMIC_TITLES or title in SYNTHETIC_TITLES:
            continue
        if title in COVERS_SET:
            # Covers have placeholder payment rows only (no amounts in the
            # bibliography, and some have no dates) - skip the date checks.
            continue

        if title not in BARKS_PAYMENTS:
            print(f'Title "{ENUM_TO_STR_TITLE[title]}" has no payment info.')
            if title in ONE_PAGERS:
                missing_one_pager_payments += 1
            else:
                missing_payment_errors += 1
            continue

        payment_info = BARKS_PAYMENTS[title]
        assert payment_info.title == title, (
            f"Payment title {payment_info.title.name} is different from title {title.name}"
        )

        submitted_day = 1 if title_info.submitted_day == -1 else title_info.submitted_day
        submitted_date = date(title_info.submitted_year, title_info.submitted_month, submitted_day)
        accepted_date = date(
            payment_info.accepted_year, payment_info.accepted_month, payment_info.accepted_day
        )

        is_known_case = title in ACCEPTED_BEFORE_SUBMITTED_TITLES
        if accepted_date < submitted_date:
            if is_known_case:
                known_date_order_cases += 1
            else:
                print(
                    f'"{ENUM_TO_STR_TITLE[title]}":'
                    f" accepted date {accepted_date} is before submitted date {submitted_date}."
                )
                date_order_errors += 1
            continue
        if is_known_case:
            print(
                f'"{ENUM_TO_STR_TITLE[title]}":'
                f" accepted date {accepted_date} is no longer before submitted date"
                f" {submitted_date}: take it out of ACCEPTED_BEFORE_SUBMITTED_TITLES."
            )
            stale_date_order_cases += 1
        if accepted_date > submitted_date + max_acceptance_gap:
            print(
                f'"{ENUM_TO_STR_TITLE[title]}":'
                f" accepted date {accepted_date} is more than {max_acceptance_months_gap}"
                f" months after submitted date {submitted_date}."
            )
            date_gap_errors += 1

    total_issues = (
        missing_payment_errors
        + missing_one_pager_payments
        + date_order_errors
        + stale_date_order_cases
        + date_gap_errors
    )
    print(
        f"\nvalidate_payment_data summary: {total_issues} issue(s) found"
        f" (missing payment info: {missing_payment_errors},"
        f" missing one-pager payments: {missing_one_pager_payments},"
        f" accepted-before-submitted: {date_order_errors},"
        f" known accepted-before-submitted: {known_date_order_cases},"
        f" no-longer-accepted-before-submitted: {stale_date_order_cases},"
        f" accepted-more-than-{max_acceptance_months_gap}-months-after-submitted:"
        f" {date_gap_errors})."
    )

    assert missing_payment_errors == 0, f"{missing_payment_errors} title(s) have no payment info"
    assert date_order_errors == 0, (
        f"{date_order_errors} title(s) were accepted before they were submitted"
    )
    assert stale_date_order_cases == 0, (
        f"{stale_date_order_cases} title(s) in ACCEPTED_BEFORE_SUBMITTED_TITLES"
        " are no longer accepted before they were submitted"
    )
    assert date_gap_errors == 0, (
        f"{date_gap_errors} title(s) were accepted more than"
        f" {max_acceptance_months_gap} months after they were submitted"
    )


# The page count a bibliography entry starts with: "1", "7/8", "⅞", "5¾", "17 5/6" or
# "10". The rest of the entry ("(inside back cover)", "(pp. 1-10)") says where, not how
# many.
_BIB_PAGE_COUNT = re.compile(
    r"(?P<whole>\d*)"
    r"(?:\s+(?P<mixed_numerator>\d+)/(?P<mixed_denominator>\d+)"
    r"|/(?P<denominator>\d+)"
    r"|(?P<vulgar>[⅛¼⅜½⅝¾⅞]?))"
)


def _get_bib_page_count(page_count: str) -> Fraction | None:
    match = _BIB_PAGE_COUNT.match(page_count.strip())
    if match is None or not (match["whole"] or match["vulgar"]):
        return None  # A cover: the bibliography gives no count.
    if match["mixed_denominator"]:
        return int(match["whole"]) + Fraction(
            int(match["mixed_numerator"]), int(match["mixed_denominator"])
        )
    if match["denominator"]:
        return Fraction(int(match["whole"]), int(match["denominator"]))
    whole = Fraction(int(match["whole"] or "0"))
    if match["vulgar"]:
        return whole + Fraction(unicodedata.numeric(match["vulgar"]))
    return whole


def get_one_pager_page_count_errors() -> list[str]:
    """Check ONE_PAGERS against the page counts in the payments and the bibliography.

    A one-pager must have a payment row for one page, and a bibliography count, where
    it has one, of at most one page (several are a fraction, down to 3/8). The other
    way, a title paid for one page, or of at most one page in the bibliography, must be
    a one-pager unless it is a cover. A one-pager with no bibliography entry is checked
    against the payments alone; that is not an error.

    Returns:
        One message per problem found, empty when ONE_PAGERS agrees with both tables.

    """
    errors = []

    for title in ONE_PAGERS:
        payment_info = BARKS_PAYMENTS.get(title)
        if payment_info is None:
            errors.append(f"One-pager {title.name} has no payment info.")
        elif payment_info.num_pages != 1:
            errors.append(
                f"One-pager {title.name} was paid for {payment_info.num_pages} pages, not 1."
            )

        bib_entry = TITLE_TO_BIB_ENTRY.get(title)
        if bib_entry is None:
            continue
        bib_count = _get_bib_page_count(bib_entry.page_count)
        if bib_count is None or bib_count > 1:
            errors.append(
                f'One-pager {title.name} is "{bib_entry.page_count}" pages in the bibliography.'
            )

    one_pagers = set(ONE_PAGERS)
    for title, payment_info in BARKS_PAYMENTS.items():
        if payment_info.num_pages == 1 and title not in one_pagers and title not in COVERS_SET:
            errors.append(f"{title.name} was paid for 1 page but is not in ONE_PAGERS.")
    for title, bib_entry in TITLE_TO_BIB_ENTRY.items():
        bib_count = _get_bib_page_count(bib_entry.page_count)
        if (
            bib_count is not None
            and bib_count <= 1
            and title not in one_pagers
            and title not in COVERS_SET
        ):
            errors.append(
                f'{title.name} is "{bib_entry.page_count}" pages in the bibliography'
                " but is not in ONE_PAGERS."
            )

    return errors

# ruff: noqa: E501
# cspell:ignoreRegExp /quote=.*/
# cspell:ignore amplifatillion bombastium centrifugilillion crockmobile impossibitrillion
# cspell:ignore quintuplatillion shedful skydillion uncountabijillion yeekers
"""The sums of money spoken in Barks's stories that the Ledger lists, by chapter.

Kept by hand: 317 sums, picked from every bubble of the search index that names one.
``docs/plans/ledger-entries.md`` has the rest of the candidates, and which were turned down.

Nothing here is worked out. What a sum comes to today is done from the year its story
was submitted, when a row is shown, so the figures move with the price table.

The corpus validator checks every quote against the search index: a correction to a bubble's
text or speaker has to be made here too.

This is not the money Barks himself was paid, which is ``BARKS_PAYMENTS``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, StrEnum, auto

from .barks_titles import Titles


class LedgerChapter(StrEnum):
    """A chapter of the Ledger, by the name it is shown under, in the order they are shown."""

    FORTUNE = "Scrooge's Fortune"
    WAGES = "Wages"
    PRICES = "Prices"
    REWARDS = "Rewards and Prizes"
    DEBTS = "Debts, Fines and Bills"
    DEALS = "Big Deals"
    ECONOMIES = "Small Economies"


class SumKind(Enum):
    """Whether a sum can honestly be put into today's dollars, and if not, why not."""

    CONVERT = auto()  # US dollars, spoken in the story's own present
    PAST = auto()  # US dollars, but from long before the story
    SHARE = auto()  # so much of every dollar: the same share whatever a dollar buys
    NOT_DOLLARS = auto()  # shillings, pounds, bottle caps
    NO_NUMBER = auto()  # an umptillion, or three cubic acres


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """One sum of money, and the bubble it is spoken in.

    Attributes:
        title: The story.
        page: The page of the story, as the index numbers it: "iv" is one inside a cover.
            None for a one-pager, which the index numbers by the volume.
        speaker: Who says it, as the index stores a speaker: "none" is a sign and
            "narrator" a caption. ``speaker_display_name`` gives the name to show.
        quote: The bubble's words, cut to the sentences with the sum.
        thing: What the sum is for, in a few words.
        kind: Whether the sum can be put into today's dollars.
        amount: The sum in US dollars; None when it is not dollars, or not a number.
        per: What the amount is for one of, in the words to follow it: "an hour", "a pound",
            "each"; "" for a plain sum.

    """

    title: Titles
    page: str | None
    speaker: str
    quote: str
    thing: str
    kind: SumKind
    amount: float | None = None
    per: str = ""


# Each chapter is in the order Barks sent the stories in, then in the order of the pages.
# fmt: off
BARKS_LEDGER: dict[LedgerChapter, tuple[LedgerEntry, ...]] = {
    LedgerChapter.FORTUNE: (
        LedgerEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="1", speaker="Scrooge",
            quote="THE McDUCK FORTUNE IS IN BAD SHAPE! I MUST RAISE SEVERAL MILLION DOLLARS IMMEDIATELY!",
            thing="in bad shape", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.VOODOO_HOODOO, page="5", speaker="Scrooge",
            quote="IT ALL STARTED YEARS AGO WHEN I WAS A YOUNG MAN, STRUGGLING TO MAKE MY SECOND BILLION DOLLARS —",
            thing="his second billion", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.LETTER_TO_SANTA, page="6", speaker="Scrooge",
            quote="WHAT'S THE USE OF HAVING ELEVEN OCTILLION DOLLARS IF I DON'T MAKE A BIG NOISE ABOUT IT?",
            thing="eleven octillion", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.PIXILATED_PARROT_THE, page="4", speaker="Scrooge",
            quote="NINE BILLION TRILLION AND ONE — NINE BILLION TRILLION AND TWO! ... THERE, I'VE COUNTED THE THOUSAND-DOLLAR BILLS — NOW I'LL COUNT THE FIVE HUNDREDS!",
            thing="counting the thousand-dollar bills", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MAGIC_HOURGLASS_THE, page="11", speaker="Scrooge",
            quote="I CAN'T GO ON LIKE THIS — LOSING A BILLION DOLLARS A MINUTE! I'LL BE BROKE IN 600 YEARS!",
            thing="broke in 600 years", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.YOU_CANT_GUESS, page="12", speaker="Scrooge",
            quote="JUST BECAUSE I'VE GOT THREE CUBIC ACRES OF MONEY, PEOPLE THINK I CAN AFFORD ANYTHING!",
            thing="three cubic acres", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.FINANCIAL_FABLE_A, page="3", speaker="Scrooge",
            quote="BUT IF THEY KNEW I HAVE THREE CUBIC ACRES OF MONEY IN THERE, THEY'D GO LOONY!",
            thing="three cubic acres", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="5", speaker="Scrooge",
            quote="THAT'S THE TROUBLE WITH HAVING THREE CUBIC ACRES OF MONEY! IT COSTS SO MUCH TO STORE THE STUFF!",
            thing="three cubic acres", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE, page="4", speaker="Scrooge",
            quote="AND I LIKE TO RUN AROUND IN IT IN MY BARE FEET AND FEEL THOUSAND-DOLLAR BILLS CRACKLING BETWEEN MY TOES!",
            thing="a run in the money", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE, page="6", speaker="Scrooge",
            quote="FIVE HUNDRED TRIPLICATILLION MULTIPLUDILLION QUADRUPLICATILLION CENTRIFUGALILLION DOLLARS AND SIXTEEN CENTS IS WORTH FIGHTING FOR, OR MY NAME'S NOT SCROOGE MCDUCK!",
            thing="worth fighting for", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="1", speaker="narrator",
            quote="IF YOU HAD A FORTUNE OF UMPTEEN-CENTRIFUGILILLION DOLLARS, WHAT WOULD YOU DO WITH IT? WELL, RICH OLD SCROOGE McDUCK HAS THAT MUCH MONEY, AND THIS IS WHAT HE DOES WITH IT!",
            thing="umpteen-centrifugilillion", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="8", speaker="Scrooge",
            quote="AND THIS DOLLAR — 1882! I GOT THAT IN MONTANA WHERE I PUNCHED COWS WHILE I LOOKED FOR A HOMESTEAD!",
            thing="a dollar from Montana", amount=1, kind=SumKind.PAST,
        ),
        LedgerEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="16", speaker="Scrooge",
            quote="NOBODY MUST KNOW THERE'S UMPTEEN-FANTASTICATILLION DOLLARS GURGLING UNDER THESE WAVES!",
            thing="umpteen-fantasticatillion", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SOMETHIN_FISHY_HERE, page="2", speaker="Scrooge",
            quote="OH, MY WASTED DAYS! I'M PENNILESS! MY THREE CUBIC ACRES OF CASH ARE WORTH NOTHING!",
            thing="three cubic acres, worth nothing", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SOMETHIN_FISHY_HERE, page="4", speaker="Scrooge",
            quote="THINK OF IT! THREE CUBIC ACRES OF FISH!",
            thing="three cubic acres of fish", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="2", speaker="Scrooge",
            quote="SOMETHING'S GOT TO BE DONE ABOUT MY MEMORY! I LEAVE MY DOOR UNLOCKED, WITH THREE CUBIC ACRES OF MONEY JUST WAITING TO BE STOLEN!",
            thing="three cubic acres, unlocked", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="1", speaker="narrator",
            quote="AT THIS MOMENT DONALD'S UNCLE, SCROOGE McDUCK, OWNER OF THREE CUBIC ACRES OF MONEY, GOES FOR A WALK!",
            thing="three cubic acres", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="5", speaker="Scrooge",
            quote="I'LL SOON KNOW WHICH IS WORTHY TO INHERIT MY NINE FANTASTICATILLION, FOUR BILLION-JILLION, CENTRIFUGALILLION DOLLARS, AND SIXTEEN CENTS!",
            thing="what his heir will get", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.ROUND_MONEY_BIN_THE, page="1", speaker="Scrooge",
            quote="I DON'T KNOW! BUT THEY MEASURE THREE CUBIC ACRES!",
            thing="three cubic acres", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.ROUND_MONEY_BIN_THE, page="4", speaker="Scrooge",
            quote="MY THREE CUBIC ACRES OF CASH WOULDN'T FIT INTO THIS SMALL TANK, SO I HAD THE WHOLE FORTUNE CHANGED INTO $10,000 BILLS!",
            thing="changed into $10,000 bills", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="2", speaker="Scrooge",
            quote="I CHANGED IT ALL INTO $1,000,000 BILLS, AND I'M HAVING IT CANNED LIKE SPINACH!",
            thing="million-dollar bills, canned", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="3", speaker="Donald",
            quote="BY PIRATES! AFTER ALL, $500,000,000, 000,000,000,000,000,000,000, 000,000,000,000,000,000,000, 000,000,000,000,000,000,000, 000,000.16 IS A TIDY SUM TO TEMPT BUCCANEERS!",
            thing="the whole number, written out", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="5", speaker="Scrooge",
            quote="I DIDN'T GET THESE THREE CUBIC ACRES OF MONEY TOGETHER BY GIVING THE OTHER FELLOW THE BETTER BREAK!",
            thing="how he got it", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="1", speaker="narrator",
            quote="UNCLE SCROOGE IS BATHING IN HIS THREE CUBIC ACRES OF MONEY!",
            thing="three cubic acres", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="1", speaker="Scrooge",
            quote="FIVE BILLION QUADRUPLATILLION UMTUPLATILLION MULTUPLATILLION FANTASTICATILLION CENTRIFUGALILLION DOLLARS AND SIXTEEN CENTS!",
            thing="five billion quadruplatillion...", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="24", speaker="The Beagle Boys",
            quote="ANY PRICE? ... ALL OF YOUR THREE CUBIC ACRES OF GENUINE MONEY?",
            thing="a ransom for the nephews", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="24", speaker="Scrooge",
            quote="YES! EVEN MY LAST SIXTEEN CENTS!",
            thing="the last sixteen cents", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="1", speaker="Scrooge",
            quote="MY REMAINING 250 UMPTILLION FABULATILLION DOLLARS IS SAFE IN THERE FOREVER, BECAUSE ONLY I KNOW THE COMBINATION OF THE SEVEN LOCKS!",
            thing="what remains", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="16", speaker="Scrooge",
            quote="I'D SIT PENNILESS AND STARVING OUTSIDE THE DOOR OF MY SAFE! WITH 250 UMTILLION FABULATILLION DOLLARS INSIDE THAT I COULDN'T TOUCH!",
            thing="locked out of it", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="1", speaker="Scrooge",
            quote="FIVE BILLION QUINTUPLATILLION UMPTUPLATILLION MULTUPLATILLION IMPOSSIBIDILLION FANTASTICATRILLION DOLLARS IS WORTH TRYING TO SAVE!",
            thing="five billion quintuplatillion...", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="27", speaker="Scrooge",
            quote="NOT EVEN FOR MY FIVE BILLION QUINTUPLATILLION UMPTUPLATILLION MULTUPLATILLION IMPOSSIBIDILLION AND SO FORTH DOLLARS AND EXTRA ODD CENTS! I'VE HAD IT!",
            thing="not even for that", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="2", speaker="Scrooge",
            quote="IT HAS MADE ME THE RICHEST DUCK IN THE WORLD!",
            thing="the richest duck in the world", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="4", speaker="other:a clerk",
            quote="THE TOTAL VALUE OF ALL YOUR MINES, MILLS, MONEY BINS, AND SO FORTH IS ONE MULTIPLUJILLION, NINE OBSQUATUMATILLION, SIX HUNDRED AND TWENTY-THREE DOLLARS AND SIXTY-TWO CENTS!",
            thing="the clerk's total", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MONEY_CHAMP_THE, page="4", speaker="Scrooge",
            quote="I HAVE A SKI SLIDE THAT'S SURFACED WITH NICKELS!",
            thing="a ski slide of nickels", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MONEY_CHAMP_THE, page="5", speaker="Scrooge",
            quote="I MAKE MY LANDINGS IN A HAYSTACK OF THOUSAND-DOLLAR BILLS!",
            thing="a haystack of thousands", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="4", speaker="Scrooge",
            quote="I CAN'T LIE DOWN AND LET THOSE COMMON THIEVES ROB ME OF TEN UMPTILLION, UNCOUNTABIJILLION DOLLARS!",
            thing="ten umptillion, uncountabijillion", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.GIFT_LION, page="1", speaker="Scrooge",
            quote="TWELVE SKYDILLION IMPOSSIBITRILLION DOLLARS IN MY MONEY BIN, AND ALL OF THAT MOOLA KEPT SAFE BY THE MIGHTY LOCK ON THIS MIGHTY DOOR!",
            thing="twelve skydillion impossibitrillion", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.TRICKY_EXPERIMENT, page="8", speaker="Scrooge",
            quote="I FEEL LIKE A COMMON CRIMINAL — BUT, ANYWAY, I GOT MY QUADRILLION AMPLIFATILLION DOLLARS BACK AGAIN!",
            thing="quadrillion amplifatillion", kind=SumKind.NO_NUMBER,
        ),
    ),
    LedgerChapter.WAGES: (
        LedgerEntry(
            title=Titles.FROZEN_GOLD, page="1", speaker="nephews",
            quote="MAYBE IF WE SHOVELED MORE SNOW AT FIFTY CENTS AN HOUR —",
            thing="shoveling snow", amount=0.50, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.EYES_IN_THE_DARK, page="7", speaker="Donald",
            quote="WHY DO YOU SUPPOSE I'M PAYING YOU THREE CENTS A DAY?",
            thing="trimming the hedge", amount=0.03, per="a day", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEALS_ARE_SO_SMART, page="5", speaker="Donald",
            quote="NOT $5000 A DAY! — I SAID $10,000!",
            thing="a seal act, as Donald dreams it", amount=10_000, per="a day", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILL_COLLECTORS_THE, page="1", speaker="other:the collection agency manager",
            quote="REMEMBER, YOU GET TEN CENTS OUT OF EACH DOLLAR YOU COLLECT!",
            thing="bill collecting", amount=0.10, per="of each dollar collected", kind=SumKind.SHARE,
        ),
        LedgerEntry(
            title=Titles.BILL_COLLECTORS_THE, page="4", speaker="Donald",
            quote="WANGLE THE REST OF THESE BILLS AND YOU CAN KEEP TEN CENTS OUT OF EVERY TEN DOLLARS YOU COLLECT!",
            thing="bill collecting, passed on", amount=0.10, per="of every ten dollars collected", kind=SumKind.SHARE,
        ),
        LedgerEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="2", speaker="other:the radio announcer",
            quote="TEN DOLLARS IN COOL, CRINKLY CASH WILL BE PAID TO WHOEVER SUBMITS HIMSELF TO THE PROFESSOR'S HYPNOTIC POWERS!",
            thing="being hypnotized", amount=10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONE_RETURNS, page="5", speaker="Dewey",
            quote="I SCATTED CATS FOR FIFTY CENTS!",
            thing="scatting cats", amount=0.50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONE_RETURNS, page="5", speaker="Louie",
            quote="I GOT SIX BITS FOR BATHING CANARIES!",
            thing="bathing canaries", amount=0.75, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RIVAL_BEACHCOMBERS, page="4", speaker="Gladstone",
            quote="AND I'LL HIRE YOU DUMB DUCKS TO DO THE DIGGING FOR ME — AT TEN CENTS AN HOUR!",
            thing="digging for a ruby", amount=0.10, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SUNKEN_YACHT_THE, page="4", speaker="other:the artist",
            quote="I'LL GIVE YOU FIFTY DOLLARS AN HOUR TO POSE FOR ME!",
            thing="posing for an artist", amount=50, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SUNKEN_YACHT_THE, page="5", speaker="none",
            quote="JOE'S GYM BOXERS WANTED TO SPAR WITH THE CHAMP! $50 A MINUTE!",
            thing="sparring with the champ", amount=50, per="a minute", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="7", speaker="Scrooge",
            quote="YOU'LL HAVE TO MANAGE MY FORTUNE FOR ME, DONALD! I'LL PAY YOU FIFTEEN DOLLARS A WEEK!",
            thing="managing Scrooge's fortune", amount=15, per="a week", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FINANCIAL_FABLE_A, page="2", speaker="Scrooge",
            quote="I'M NOT PAYING YOU TEN DOLLARS A WEEK TO SIT DOWN!",
            thing="a hand on Scrooge's farm", amount=10, per="a week", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FINANCIAL_FABLE_A, page="2", speaker="Scrooge",
            quote="I'M GOING TO RAISE THEIR WAGES TEN CENTS A WEEK!",
            thing="a raise for the nephews", amount=0.10, per="a week", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_BEAGLE_BOYS, page="1", speaker="Scrooge",
            quote="NOT WHILE I'M PAYING YOU THIRTY CENTS AN HOUR, YOU WON'T!",
            thing="worrying", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_BEAGLE_BOYS, page="2", speaker="Scrooge",
            quote="THAT'S BETTER! I PAY TEN CENTS AN HOUR TO SITTING-DOWN WORRIERS, TWENTY CENTS TO NAIL-BITING WORRIERS, BUT FOR THIRTY CENTS I DEMAND THE WORKS!",
            thing="worrying, by the grade", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_BEAGLE_BOYS, page="5", speaker="Donald",
            quote="BOY! I SURE EARNED THAT DOLLAR AND TWENTY-TWO CENTS FOR FOUR HOURS AND TEN MINUTES WORK!",
            thing="four hours and ten minutes of worry", amount=1.22, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_BEAGLE_BOYS, page="6", speaker="Donald",
            quote="AND, BESIDES, I WON'T WORRY AT NIGHT FOR LESS THAN FIFTY CENTS AN HOUR!",
            thing="worrying at night", amount=0.50, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONES_TERRIBLE_SECRET, page="6", speaker="Scrooge",
            quote="WHAT CAN BE WRONG WITH ME LATELY? MY INCOME HAS DROPPED TO A BILLION DOLLARS AN HOUR!",
            thing="Scrooge's own income", amount=1_000_000_000, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="11", speaker="Scrooge",
            quote="YOU BOYS ARE GETTING PAID FOR THIS, OF COURSE! I'VE PUT YOU ON THE PAYROLL AT THIRTY CENTS AN HOUR!",
            thing="the nephews on the payroll", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPENDING_MONEY, page="3", speaker="Scrooge",
            quote="ROBBERY! I'LL PAY THIRTY CENTS — AND NOT A NICKEL MORE!",
            thing="spending money", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPENDING_MONEY, page="3", speaker="Donald",
            quote="I'M HIRED FOR THIRTY CENTS AN HOUR TO SPEND THIRTY TONS OF MONEY — MORE OR LESS!",
            thing="spending thirty tons of money", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="15", speaker="Scrooge",
            quote="FIFTY CENTS A DAY IS ALL YOU EARNED, AND IT'S ALL YOU GET!",
            thing="Goldie's month of digging", amount=0.50, per="a day", kind=SumKind.PAST,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="21", speaker="Scrooge",
            quote="BOYS, I THINK I'LL RAISE YOUR WAGES TO TWENTY-TWO CENTS AN HOUR!",
            thing="a raise, for a way to catch a bear", amount=0.22, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="22", speaker="Scrooge",
            quote="FIRST GUY THAT LAUGHS GETS HIS WAGES CUT TO FIVE CENTS A DAY!",
            thing="for anyone who laughs", amount=0.05, per="a day", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="23", speaker="Scrooge",
            quote="OKAY! TWENTY-THREE CENTS! GET GOIN'!",
            thing="a cent more", amount=0.23, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HORSERADISH_STORY_THE, page="5", speaker="Scrooge",
            quote='"I, SCROOGE McDUCK, AGREE TO PAY THIRTY CENTS PER HOUR, ETC. ETC. —',
            thing="the contract", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HORSERADISH_STORY_THE, page="8", speaker="Scrooge",
            quote="FIDDLING AWAY YOUR TIME WITH THAT CHICKEN-FEED STUFF! I'LL CUT YOUR WAGES TO TWENTY CENTS AN HOUR!!",
            thing="the wages, cut", amount=0.20, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HORSERADISH_STORY_THE, page="22", speaker="Scrooge",
            quote="$226.00! THAT'S A FORTUNE! YOU CAN'T MEAN IT!",
            thing="the whole voyage's wages", amount=226, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HAMMY_CAMEL_THE, page="10", speaker="other:the TV agent",
            quote="I HAVE A SPONSOR WHO'LL PAY YOU $1,000 A WEEK TO USE HIM IN HIS SHOW!",
            thing="a camel on television", amount=1_000, per="a week", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="1", speaker="Scrooge",
            quote="YOU AND THE BOYS ARE GOING WITH ME AT THIRTY CENTS AN HOUR TO GUARD THE MONEY TILL I GET SETTLED!",
            thing="guarding the money", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="2", speaker="Scrooge",
            quote="HEH! HEH! THAT'S THIRTY CENTS AN HOUR I SAVED JUST BY BEING FOXY!",
            thing="a wage saved", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TURKEY_TROT_AT_ONE_WHISTLE, page="1", speaker="Donald",
            quote="I WILL GET TWENTY DOLLARS A WEEK IF I MAKE GOOD!",
            thing="a railroad job, if he makes good", amount=20, per="a week", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TURKEY_TROT_AT_ONE_WHISTLE, page="10", speaker="Donald",
            quote="AND AFTER ONLY SIXTY YEARS OF THIS, UNCLE SCROOGE WILL LET ME RETIRE ON A PENSION OF $20 A MONTH!",
            thing="a pension, after sixty years", amount=20, per="a month", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="2", speaker="Donald",
            quote="GEE! HALF OF ALL I COLLECT! IF THE BILL IS FOR A MILLION DOLLARS, THAT'LL BE FIVE HUNDRED FOR ME — AFTER TAXES!",
            thing="half of a million, after taxes", amount=500, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="17", speaker="Scrooge",
            quote="WELL, AFTER ALL, I'M PAYING DONALD THIRTY CENTS AN HOUR!",
            thing="diving to the bottom of the Atlantic", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="5", speaker="Dewey",
            quote="WILL YOU PAY US THIRTY CENTS AN HOUR? HUH?",
            thing="a question that needs medicine", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="4", speaker="Scrooge",
            quote="FOR FIFTY CENTS EACH, I'D ROOT ARROWHEADS OUT OF BADGER HOLES WITH MY BARE NOSE!",
            thing="digging for arrowheads", amount=0.50, per="an arrowhead", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MILLION_DOLLAR_PIGEON, page="1", speaker="Scrooge",
            quote="THERE'S A WHOLE DAY'S WAGES FOR MY FAITHFUL FEATHERED ERRAND BOY!",
            thing="a whole day's wages for a pigeon", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.TOO_SAFE_SAFE, page="1", speaker="Donald",
            quote="IF I CAN KEEP ANYTHING BAD FROM HAPPENING TO IT, I MAY GET A FOUR-DOLLAR BONUS FOR CHRISTMAS!",
            thing="a Christmas bonus", amount=4, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TOO_SAFE_SAFE, page="7", speaker="Donald",
            quote="I'LL HAVE $14.40 EARNED BY THE TIME THIS IS FINISHED!",
            thing="waxing a fortune", amount=14.40, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FABULOUS_PHILOSOPHERS_STONE_THE, page="24", speaker="Scrooge",
            quote="I BET I COULD HAVE SOLD MY WHISKERS FOR FIVE DOLLARS APIECE EVERY TIME I SHAVED!",
            thing="the whiskers he shaved off", amount=5, per="a whisker", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RICHES_RICHES_EVERYWHERE, page="2", speaker="Scrooge",
            quote="I'D GIVE YOU ONE DOLLAR OUT OF EVERY HUNDRED DOLLAR'S WORTH OF MINERALS WE FOUND!",
            thing="prospecting for a relative", amount=1, per="of every hundred dollars found", kind=SumKind.SHARE,
        ),
        LedgerEntry(
            title=Titles.SMOKE_WRITER_IN_THE_SKY, page="3", speaker="narrator",
            quote="SO FOR $25 DONALD CONTRACTS TO PUT UNCLE SCROOGE'S NAME IN THE SKY, WHERE EVERY EYE IN DUCKBURG CAN SEE IT!",
            thing="a name in the sky", amount=25, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FORBIDDEN_VALLEY, page="2", speaker="Huey",
            quote="THE SCIENTISTS AT THE GOVERNMENT LAB HAVE OFFERED US FIVE CENTS FOR EACH PICKLE HATER WE CATCH!",
            thing="catching pickle haters", amount=0.05, per="a bug", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FORBIDDEN_VALLEY, page="7", speaker="Donald",
            quote="FROM GETTING A NICKEL APIECE FOR PICKLE HATERS, WE GO UP TO A THOUSAND DOLLARS APIECE FOR RAZOR WASPS!",
            thing="catching razor wasps", amount=1_000, per="a wasp", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="4", speaker="Scrooge",
            quote="REMEMBER, I'M PAYING YOU THIRTY CENTS AN HOUR!",
            thing="a rocket to the Moon", amount=0.30, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HIS_HANDY_ANDY, page="2", speaker="Scrooge",
            quote="AND FOR A THOUSAND DOLLARS I'LL BLOW YOU CLEAR OUT OF THE DOLDRUMS!",
            thing="a bit of a breeze", amount=1_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.PRIZE_OF_PIZARRO_THE, page="20", speaker="other:the Royal Guardian",
            quote="PAN 400 YEARS BACK WAGES OUT OF THIS SAND, GUARDSMEN, AND TAKE TO THE HILLS! I'VE GOT A STRONG HUNCH WE'RE OUT OF A JOB!",
            thing="four hundred years' back wages", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.CAVE_OF_THE_WINDS, page="4", speaker="Gyro",
            quote="GOLLY! INFLATION MUST BE HERE FOR SURE! IMAGINE THAT MUCH MONEY AMOUNTING TO ONLY ONE DOLLAR!",
            thing="a bill for $1.00, paid as $100,000", amount=1, kind=SumKind.CONVERT,
        ),
    ),
    LedgerChapter.PRICES: (
        LedgerEntry(
            title=Titles.DONALD_DUCK_AND_THE_MUMMYS_RING, page="2", speaker="other:the tramp",
            quote="WILL YUH GIMME FIFTY CENTS FER A ELEGANT RING WORTH FIFTY DOLLARS, BUD?",
            thing="a mummy's ring", amount=0.50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RIVAL_BOATMEN, page="5", speaker="Donald",
            quote="MY BEST NINETEEN-CENT ROD!",
            thing="a fishing rod", amount=0.19, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.PURLOINED_PUTTY_THE, page="1", speaker="Donald",
            quote="LET JONES SPEND THE TEN CENTS! WHO D'YA THINK I AM — SANTA CLAUS?",
            thing="putty", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TEN_CENTS_WORTH_OF_TROUBLE, page="1", speaker="Donald",
            quote="WHAT A DIFFERENCE BETWEEN THIS OLD DIME AND A NEW ONE — FIVE HUNDRED DOLLARS DIFFERENCE!",
            thing="an old dime", amount=500, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TEN_CENTS_WORTH_OF_TROUBLE, page="2", speaker="none",
            quote='X-RAY UPSTAIRS DR. PEEK "LET ME LOOK INTO YOUR TROUBLE" $5 A GLANCE',
            thing="an X-ray", amount=5, per="a glance", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.DONALDS_BAY_LOT, page="1", speaker="none",
            quote="FOR SALE MODERN SEASIDE HOME RIGHT ON THE BEACH $50.00 SEE HONEST HAL!",
            thing="a modern seaside home", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.DONALDS_BAY_LOT, page="10", speaker="Donald",
            quote="YES — TO THE PUBLIC THE PRICE IS $500, BUT TO YOU THE PRICE IS $1000!",
            thing="a lot that is $500 to the public", amount=1_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FROZEN_GOLD, page="17", speaker="Donald",
            quote="THAT'D COST YOU $200 IN SALT LAKE CITY!",
            thing="a fur coat", amount=200, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.PECKING_ORDER, page="8", speaker="other:the camera shop clerk",
            quote="HERE'S A SNAPPY LITTLE SNAPSHOT SNAPPER! A SNAP AT FIFTY DOLLARS!",
            thing="a camera", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FIREBUG_THE, page="13", speaker="Doctor Carver Beakoff",
            quote="I, DOCTOR CARVER BEAKOFF, NUMBER 249 GROANER BUILDING, CAN CURE HIM WITH A SIMPLE OPERATION! COST $365, PLUS TAX!",
            thing="curing a firebug, plus tax", amount=365, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SINGAPORE_JOE, page="3", speaker="other:the sailor",
            quote="OL' JOE IS YOURS FOR FIFTY CENTS!",
            thing="a parrot no ship will have", amount=0.50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.JET_RESCUE, page="2", speaker="Dewey",
            quote="AND THEY'RE ONLY $2.00 APIECE!",
            thing="jet motors", amount=2, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="2", speaker="other:the auctioneer",
            quote="SOLD TO THE GUY IN THE CORNER FOR THIRTY DOLLARS!",
            thing="a houseboat, bought by sneezing", amount=30, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="5", speaker="other:Hogan",
            quote="DON'T FORGET THE $102.10 DOCK RENT!",
            thing="five years' dock rent", amount=102.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLD_FINDER_THE, page="2", speaker="Donald",
            quote="IF IT'S SUCH A SUCCESS, LET'S SEE IT FIND $13.98 WORTH OF GOLD TO PAY ME FOR THAT WRIST WATCH — AND I DON'T MEAN PERHAPS!",
            thing="a wrist watch", amount=13.98, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.VOLCANO_VALLEY, page="3", speaker="Donald",
            quote="HERE I PAY $2.50 FOR A TINY MODEL PLANE, AND THEY SEND ME A FOUR-ENGINE BOMBER!",
            thing="a model plane, sent full size", amount=2.50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.VOLCANO_VALLEY, page="3", speaker="other:Pablo Mañana",
            quote="EEF YOU NO LIKE EET, SEÑOR, I WEEL GEEF YOU $3.00 FOR EET!",
            thing="a four-engine bomber", amount=3, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.VOLCANO_VALLEY, page="4", speaker="other:the gas attendant",
            quote="SHE TOOK 4000 GALLONS, BUD! THAT'LL BE $1200!",
            thing="4,000 gallons of gas", amount=1_200, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="4", speaker="other:the ticket clerk",
            quote="KANGAROOS DON'T HAVE FOUR HUNDRED DOLLARS!",
            thing="tickets to Australia", amount=400, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERRIBLE_TURKEY_THE, page="1", speaker="Donald",
            quote="WHAT! SEVENTY CENTS A POUND FOR TURKEY! I WOULDN'T PAY THAT MUCH FOR DIAMONDS!",
            thing="turkey", amount=0.70, per="a pound", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.DARKEST_AFRICA, page="22", speaker="Donald",
            quote="RIGHT NOW THEY'RE TWO BITS A DOZEN!",
            thing="butterflies thought nearly extinct", amount=0.25, per="a dozen", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPOIL_THE_ROD, page="6", speaker="Donald",
            quote="A HUNDRED AND TWENTY BUCKS FOR TRAINS! I SEE THAT A GUY HAS TO HAVE MONEY TO START KIDS OUT RIGHT!",
            thing="three toy trains", amount=120, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPOIL_THE_ROD, page="6", speaker="Donald",
            quote="A HUNDRED AND FIFTY DOLLARS FOR MUSICAL INSTRUMENTS! I HOPE THE KIDS WILL FEED ME WHEN I'M OLD AND POOR!",
            thing="musical instruments", amount=150, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONE_RETURNS, page="7", speaker="none",
            quote="GOLD BRICKS FOR SALE ALSO BROOKLYN BRIDGE $5.00",
            thing="gold bricks, or a bridge", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FOXY_RELATIONS, page="8", speaker="other:the farmer",
            quote="NOPE! AIN'T GOT A EXTRA HORSE, BUT YOU CAN RENT THIS ONE FOR TEN DOLLARS!",
            thing="renting a farmer's horse", amount=10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_CHRISTMAS_TREE_THE, page="2", speaker="Donald",
            quote="BLUE ONES ARE $15.48! RED ONES $20.98! THOSE IN OLD ROSE AND STRAWBERRY PINK $26.50!",
            thing="a Christmas tree in strawberry pink", amount=26.50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MANAGING_THE_ECHO_SYSTEM, page="1", speaker="Donald",
            quote="DEPOSIT TEN CENTS FOR ECHO!",
            thing="an echo", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.VOODOO_HOODOO, page="24", speaker="Foola Zoola",
            quote="TWENTY THOUSAND DOLLARS! WOWSY! FOR THAT COMFORTABLE FEE, I AM VERY WILLING TO DE-VOODOO YOUR HOODOO!",
            thing="lifting a hoodoo", amount=20_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.VOODOO_HOODOO, page="27", speaker="other:the villager with the spear",
            quote="TEN THOUSAND DOLLARS? FOR THAT KIND OF MONEY YOU CAN BUY ME, TOO!",
            thing="a spear", amount=10_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE, page="1", speaker="other:the waiter",
            quote="THE FROGS' LEGS ARE THREE DOLLARS A SERVING!",
            thing="frogs' legs", amount=3, per="a serving", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.DOWSING_DUCKS, page="10", speaker="none",
            quote="DONALD DUCK MIRACLE MAN CAN FIND WATER ANYPLACE $10",
            thing="finding water", amount=10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LUCK_OF_THE_NORTH, page="17", speaker="other:the Eskimo chief",
            quote="THEN PONY UP PRICE OF ONE WHALE — SIXTY-FIVE DOLLARS!",
            thing="a kayak, at the price of a whale", amount=65, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LAND_OF_THE_TOTEM_POLES, page="6", speaker="Donald",
            quote="I'LL LOOK IT UP IN THE BOOK — UH — $22,000!",
            thing="a steam calliope", amount=22_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LAND_OF_THE_TOTEM_POLES, page="15", speaker="Donald",
            quote="THOSE LIPSTICKS ARE FIFTY CENTS APIECE!",
            thing="lipsticks", amount=0.50, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.PIXILATED_PARROT_THE, page="2", speaker="other:the sailor",
            quote="I'LL MAKE IT A DIME IF YOU'LL TAKE HIM NOW!",
            thing="a parrot, today only", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.PIXILATED_PARROT_THE, page="6", speaker="Scrooge",
            quote="AND EVERY TIME I DO, IT COSTS ME TWO MILLION DOLLARS FOR A NEW SAFE!",
            thing="a new safe, every time", amount=2_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.YOU_CANT_GUESS, page="8", speaker="none",
            quote="MME. DE CREPIT MINDS PUMPED OUT —— 25¢",
            thing="having a mind pumped out", amount=0.25, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FINANCIAL_FABLE_A, page="10", speaker="Scrooge",
            quote="BUT IF YOU WANT BREAKFAST, THE EGGS ARE A MILLION DOLLARS APIECE!",
            thing="eggs", amount=1_000_000, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FINANCIAL_FABLE_A, page="10", speaker="none",
            quote="PRICES HAMS $1,000,000,000.00 CABBAGES $2,000,000.00 PECK OF CORN — $3,000,000.00 OUNCE OF WOOL — $4,000,000.00",
            thing="hams", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="4", speaker="Scrooge",
            quote="YOU'LL GIVE ME A DOLLAR! I DIDN'T BECOME THE WORLD'S RICHEST MAN BY TRADING EVEN!",
            thing="one of Scrooge's dimes", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="9", speaker="Louie",
            quote="IT'S WORTH $20,000!",
            thing="a dime stamped upside down", amount=20_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_HELMET_THE, page="28", speaker="other:Sharky",
            quote="A SIGH COULD COST A NICKEL — A GASP, A DIME!",
            thing="breathing", amount=0.05, per="a sigh", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GEMSTONE_HUNTERS, page="6", speaker="Donald",
            quote="AND IT COST ME FIFTY DOLLARS TO BUY FORTY ACRES OF WORTHLESS ROCKS!",
            thing="forty acres of worthless rocks", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GILDED_MAN_THE, page="iv", speaker="Donald",
            quote="THAT'LL BE A DOLLAR AN HOUR, UNCLE SCROOGE!",
            thing="a horse", amount=1, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPENDING_MONEY, page="4", speaker="other:the car salesman",
            quote="$50,000 AS IS! $100,000 WITH ERMINE SEAT COVERS!",
            thing="a car with ermine seat covers", amount=100_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPENDING_MONEY, page="5", speaker="other:the waiter",
            quote="THE CHERRY WILL BE FIVE DOLLARS EXTRA!",
            thing="a cherry on top", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPENDING_MONEY, page="9", speaker="other:the cook",
            quote="BURGERS ARE THIRTY CENTS APIECE!",
            thing="burgers", amount=0.30, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.OMELET, page="8", speaker="Donald",
            quote="WE'VE GOT TO GET A DOLLAR A DOZEN FOR OUR EGGS TO BREAK EVEN!",
            thing="eggs, to break even", amount=1, per="a dozen", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FLIP_DECISION, page="1", speaker="other:Professor Batty",
            quote="MY FRIEND, FOR ONE DOLLAR — ONLY ONE DOLLAR — I WILL SELL YOU THIS BRILLIANT BOOK EXPLAINING THE METHODS AND BENEFITS OF FLIPISM!",
            thing="a book on Flipism", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="4", speaker="none",
            quote="APPENDIX OPERATED $300 WITH ZIPPER $500 VULCANIZED $150",
            thing="an appendix out, with zipper", amount=500, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MASTER_RAINMAKER_THE, page="1", speaker="Donald",
            quote="THE PRICE FOR SQUARE, ROUND, OR S-SHAPED FIELDS IS NINETY CENTS AN ACRE-INCH!",
            thing="rain", amount=0.90, per="an acre-inch", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MONEY_STAIRS_THE, page="3", speaker="Scrooge",
            quote="ELIXIR OF YOUTH AT $1,000.00 AN OUNCE!",
            thing="elixir of youth", amount=1_000, per="an ounce", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HORSERADISH_STORY_THE, page="iii", speaker="other:the barber",
            quote="THE PRICE FOR TRIMMING YOUR SIDEBURNS WILL BE A DOLLAR, MR. McDUCK!",
            thing="trimming Scrooge's sideburns", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HORSERADISH_STORY_THE, page="2", speaker="other:Captain Seafoam McDuck",
            quote="FOR THE FEE OF TWO SHILLINGS, YES!",
            thing="two shillings to carry a case of horseradish, in 1753", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.WISPY_WILLIE, page="1", speaker="Scrooge",
            quote="I'LL BUY YOUR HOUSE, DONALD, FOR $2,000! NOT A CENT MORE!",
            thing="Donald's house", amount=2_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.WISPY_WILLIE, page="10", speaker="Donald",
            quote="THE SAME AS UNCLE SCROOGE'S EXCEPT THAT I WANTED TWENTY-FIVE CENTS MORE TO PAY FOR MY \"FOR SALE\" SIGN!",
            thing='a "For Sale" sign', amount=0.25, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HAMMY_CAMEL_THE, page="2", speaker="nephews",
            quote="IF WE'D HAD TWO DOLLARS, WE COULD HAVE BOUGHT AN ELEPHANT!",
            thing="an elephant", amount=2, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HAMMY_CAMEL_THE, page="2", speaker="Donald",
            quote="HAY IS FORTY DOLLARS A TON!",
            thing="hay, for a camel", amount=40, per="a ton", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="4", speaker="Donald",
            quote="YOU OLD CURMUDGEON! THAT'S A BALONIAN NICKEL — IT ISN'T WORTH BEANS!",
            thing="a Balonian nickel", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="9", speaker="Scrooge",
            quote="IT'S WORTH TEN SKYRILLION DOLLARS! A MILLION TIMES MORE THAN I PAID FOR IT!",
            thing="a 1916 quarter", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="6", speaker="Scrooge",
            quote="WHY, IT'D COST ME FIFTY DOLLARS AN HOUR TO HIRE JUST ONE OF THE CONTRAPTIONS!",
            thing="an airplane", amount=50, per="an hour", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="9", speaker="Scrooge",
            quote="OKAY! HERE'S TWO MILLION DOLLARS! NOW FIND A HOLE IN THOSE CLOUDS!",
            thing="a plane worth one million", amount=2_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="16", speaker="other:a villager",
            quote="I'LL GIVE YOU TWO HUNDRED PIGS FOR JUST ONE BOTTLE CAP!",
            thing="two hundred pigs for a bottle cap", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="17", speaker="other:a villager",
            quote="I'LL SELL YOU MY BRICK FACTORY FOR ONE OF YOUR BOTTLE CAPS!",
            thing="a brick factory for a bottle cap", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="iv", speaker="other:a newsboy",
            quote="BUY A PAPER — ONLY FIVE CENTS! READ ALL ABOUT THE BIG OIL STRIKE!",
            thing="a newspaper", amount=0.05, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TOO_SAFE_SAFE, page="6", speaker="Donald",
            quote="ALL I NEED IS $50,000 TO SEAL YOUR ENTIRE FORTUNE IN A COATING OF IMPERVI-WAX!",
            thing="waxing Scrooge's fortune", amount=50_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="6", speaker="Scrooge",
            quote="TWO TONS OF CABBAGE — BECAUSE IT WAS ONLY TWO CENTS A POUND!",
            thing="two tons of cabbage", amount=0.02, per="a pound", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="23", speaker="other:the skier in green",
            quote="THREE DOLLARS TO RIDE DOWN!",
            thing="a ski lift, going down", amount=3, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HEIRLOOM_WATCH, page="2", speaker="Scrooge",
            quote="A NEW WATCH WOULD COST AT LEAST A DOLLAR AND NINETY-EIGHT CENTS!",
            thing="a new watch", amount=1.98, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HEIRLOOM_WATCH, page="5", speaker="none",
            quote="GYRO GEARLOOSE INVENTOR OF ANYTHING IDEAS — 10¢ EACH",
            thing="ideas, from Gyro", amount=0.10, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TROUBLE_INDEMNITY, page="4", speaker="Donald",
            quote="ONE BILLION DOLLARS!",
            thing="an insurance policy", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LUNCHEON_LAMENT, page=None, speaker="Scrooge",
            quote="THE BROILED LOBSTER AT $4.75 A PLATE!",
            thing="a broiled lobster", amount=4.75, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ICE_TAXIS_THE, page="10", speaker="Dewey",
            quote="FOR YOU THE FARE IS FIVE DOLLARS!",
            thing="a ride on the sofa taxi, for an uncle", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRAPPED_LIGHTNING, page="4", speaker="none",
            quote="GYRO GEARLOOSE RAIN MAKER Light Sprinkles $2.49 Big Gully Washers $4.98",
            thing="a big gully washer", amount=4.98, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RUNAWAY_TRAIN_THE, page="6", speaker="other:Prof. Brainwhiz",
            quote="WHY DON'T THEY FEED IT TO THE $12,000,000 ELECTRONIC BRAIN AT THE ARMY BASE?",
            thing="an electronic brain", amount=12_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_LONG_AGO, page="3", speaker="Scrooge",
            quote="NINE MINUTES? THAT'S TEN DOLLARS A MINUTE!",
            thing="a trip into the past, by hypnotism", amount=10, per="a minute", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LOST_PEG_LEG_MINE_THE, page="7", speaker="Scrooge",
            quote="PEANUTS! YOU DRIVE TO THAT TRADING POST AND GET A WHOLE DOLLAR'S WORTH!",
            thing="peanuts", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LAND_OF_THE_PYGMY_INDIANS, page="3", speaker="Scrooge",
            quote="MOOSE STEAKS SHOULD FETCH TWO DOLLARS A POUND IN THE NEW YORK MARKET!",
            thing="moose steaks", amount=2, per="a pound", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LAND_OF_THE_PYGMY_INDIANS, page="10", speaker="Scrooge",
            quote="JUST FOR THAT, YOU REDSKINS' RENT GOES UP TO A DOLLAR A MONTH!",
            thing="the rent on a wilderness", amount=1, per="a month", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="11", speaker="Scrooge",
            quote="ONLY $18,000! AND, MAN, THE EASY TERMS! ONE CENT DOWN AND A CENT A MONTH FOREVER!",
            thing="a stove, at a cent a month", amount=18_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MONEY_WELL_THE, page="4", speaker="Scrooge",
            quote="I'LL HAVE TO ASK MY $25,000,000 ELECTRONIC BRAIN!",
            thing="an electronic brain", amount=25_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MONEY_WELL_THE, page="4", speaker="Scrooge",
            quote="AND EVERY TIME IT GOES CA-RANK IT USES $298 WORTH OF ELECTRICITY!",
            thing="asking it a question", amount=298, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MOCKING_BIRD_RIDGE, page="1", speaker="none",
            quote="BIG BOGGINS! MEN'S SUITS $399.99 MARKED DOWN FROM $400.00",
            thing="a suit, marked down a cent", amount=399.99, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FORBIDIUM_MONEY_BIN_THE, page="3", speaker="other:the tattooist",
            quote="ALL COME ON THE TWO-DOLLAR SPECIAL!",
            thing="a tattoo of a whole meal", amount=2, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.NOBLE_PORPOISES, page="3", speaker="other:the aquarium keeper",
            quote="THE PRICE IS FIFTY DOLLARS APIECE FOR GOOD, LIVELY, BIG ONES!",
            thing="good, lively porpoises", amount=50, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MONEY_CHAMP_THE, page="17", speaker="other:the Jivaro medicine man",
            quote="FIVE GALLONS OF JIVARO JUICE FOR FIVE GALLONS OF SILVER DOLLARS!",
            thing="Jivaro juice, gallon for gallon", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.TRAIL_TYCOON, page="2", speaker="Scrooge",
            quote="I'LL GIVE YOU FIVE DOLLARS FOR JUST A SPOONFUL!",
            thing="a spoonful of stew", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GAB_MUFFER_THE, page="iii", speaker="none",
            quote="TODAY'S REAL GONE INVENTION — BIKE-SAUCER ZOOM TO SCHOOL OVER THE CLOUDLETS 1,000 MILES ON A PINT OF PEANUT OIL! KRAZY PRICE $ 4.98",
            thing="a bike-saucer", amount=4.98, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_CHA_CHA_THE, page="4", speaker="Donald",
            quote="AJAX POETRY CARDS ARE ONLY TWO CENTS A WORD!",
            thing="poetry", amount=0.02, per="a word", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ISLAND_IN_THE_SKY, page="6", speaker="Scrooge",
            quote="I WAS TOLD THEY CHARGE A THOUSAND DOLLARS A PINT FOR REGULAR OUT HERE!",
            thing="rocket fuel, regular", amount=1_000, per="a pint", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ISLAND_IN_THE_SKY, page="18", speaker="none",
            quote="HOT DOGS PLAIN $7000.00 WITH MUSTARD $8000.00 SODA POP PLAIN $5000.00 WITH STRAW $6000.00 COFFEE .. $5000.00 WITH CREAM ... NO GOT!",
            thing="a hot dog on a space station", amount=7_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.THATS_NO_FABLE, page="1", speaker="nephews",
            quote="UNCA SCROOGE COULD HAVE BOUGHT THE FOUNTAIN OF YOUTH FOR FORTY DOLLARS!",
            thing="the Fountain of Youth", amount=40, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.THATS_NO_FABLE, page="2", speaker="none",
            quote="SPLIT-LEVEL HOUSE ALLIGATORS IN LOWER LEVEL $300,000",
            thing="a split-level with alligators", amount=300_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RULING_THE_ROOST, page="5", speaker="Daisy",
            quote="$127.00 FOR A LOOT CHUTE! WHAT ON EARTH IS A LOOT CHUTE, AND WHERE IS IT?",
            thing="a loot chute", amount=127, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RULING_THE_ROOST, page="7", speaker="Scrooge",
            quote="BEAUTY MUD! TEN TRAINLOADS AT TWO DOLLARS AN OUNCE — WE'RE BACK IN MONEYVILLE!",
            thing="beauty mud", amount=2, per="an ounce", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.DUCK_LUCK, page="9", speaker="other:the policeman",
            quote="THE CITY WILL GLADLY PAY TWENTY-FIVE DOLLARS!",
            thing="the only 1910 Crockmobile", amount=25, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MIDAS_TOUCH_THE, page="3", speaker="Scrooge",
            quote="I'LL SELL YOU BUSHELS OF DIMES FOR A DOLLAR APIECE!",
            thing="dimes by the bushel", amount=1, per="each", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.UNSAFE_SAFE_THE, page="13", speaker="Scrooge",
            quote="TEN DOLLARS APIECE FOR EVERY YEEKER YOU CAN CAPTURE, MEN!",
            thing="yeekers", amount=10, per="a bird", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.WAY_OUT_YONDER, page="4", speaker="other:a bone buyer",
            quote="A THOUSAND DOLLARS FOR BONES LIKE THIS ONE!",
            thing="a dinosaur bone", amount=1_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GETTING_THE_BIRD, page=None, speaker="other:the parrot",
            quote="EIGHT DOLLARS!",
            thing="a parrot that bids for itself", amount=8, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ODDBALL_ODYSSEY, page="7", speaker="Magica De Spell",
            quote="ALL I'M ASKING FOR THAT TREASURE IS TEN CENTS!",
            thing="a treasure", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_CHEERS, page="1", speaker="none",
            quote="TRUCK SALE $6000.00 $9000.00 (WITH CIGAR LIGHTER)",
            thing="a truck, with cigar lighter", amount=9_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.STONES_THROW_FROM_GHOST_TOWN_A, page="1", speaker="other:the radio announcer",
            quote="I REPEAT, FOLKS, A FABULOUS RANCH IN WILDLY BEAUTIFUL PRIMROSE VALLEY CAN BE YOURS FOR ONLY FIFTY DOLLARS CASH OR TERMS!",
            thing="a fabulous ranch", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPARE_THAT_HAIR, page="6", speaker="none",
            quote="PET FROGS SHAVED 10¢",
            thing="shaving a pet frog", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CASE_OF_THE_STICKY_MONEY_THE, page="10", speaker="The Beagle Boys",
            quote="LOOK! WE EVEN STAY CLEAN — IN TEN-DOLLAR-AN-OUNCE PERFUME!",
            thing="the Beagle Boys' perfume", amount=10, per="an ounce", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.INVISIBLE_INTRUDER_THE, page="2", speaker="Scrooge",
            quote="FOUR CORDS OF WOOD EQUALS FOUR DOLLARS! FOUR DOLLARS EQUALS FOUR INCHES OF BED!",
            thing="four inches of bed", amount=4, kind=SumKind.PAST,
        ),
        LedgerEntry(
            title=Titles.ISLE_OF_GOLDEN_GEESE, page="4", speaker="other:the grocer",
            quote="THEN, THE PRICE IS TWO DOLLARS A DOZEN! LOVE, OLD CHAP, IS EXPENSIVE!",
            thing="goose eggs", amount=2, per="a dozen", kind=SumKind.CONVERT,
        ),
    ),
    LedgerChapter.REWARDS: (
        LedgerEntry(
            title=Titles.GREAT_SKI_RACE_THE, page="1", speaker="Donald",
            quote="THE KIDS ARE ROLLING IN MONEY SINCE THEY GOT THAT FIVE HUNDRED DOLLARS REWARD FOR CATCHING THE BANK BANDIT LAST MONTH!",
            thing="catching a bank bandit", amount=500, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GREAT_SKI_RACE_THE, page="1", speaker="Donald",
            quote="SEVEN HUNDRED AND FIFTY DOLLARS! WOW! IF I COULD WIN THAT, I'D HAVE MORE MONEY THAN THE KIDS!",
            thing="a water-ski race", amount=750, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TEN_DOLLAR_DITHER, page="2", speaker="Donald",
            quote="OH, A DOLLAR, AT LEAST!",
            thing="returning a ten-dollar bill", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TEN_DOLLAR_DITHER, page="8", speaker="other:Butch",
            quote="HERE'S A DIME FER YER TROUBLE!",
            thing="what returning it paid", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="9", speaker="other:the sheep rancher",
            quote="A THOUSAND POUNDS REWARD FOR HER HIDE — DEAD OR ALIVE!",
            thing="a thousand pounds for a sheep, dead or alive", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="1", speaker="Donald",
            quote='IT SAYS "TWO THOUSAND DOLLARS REWARD FOR CAPTURE OF GANG OF CATTLE RUSTLERS NOW CLEANING OUT BULLET VALLEY"!',
            thing="a gang of rustlers", amount=2_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RIVAL_BEACHCOMBERS, page="3", speaker="nephews",
            quote='"HE OFFERS $10,000 REWARD TO WHOEVER FINDS IT!"',
            thing="a lost ruby", amount=10_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LUCK_OF_THE_NORTH, page="4", speaker="other:the radio announcer",
            quote="THE LUCKY WINNER OF STATION Y-A-K'S RADIO JACKPOT OF $200 IS GLADSTONE GANDER, 22½ DUCKLAKE LANE!",
            thing="a radio jackpot", amount=200, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="4", speaker="Scrooge",
            quote="I'LL GIVE YOU $10,000 AND ALL EXPENSES TO GO TO ASIA AND SECURE THE ANIMAL!",
            thing="fetching a unicorn", amount=10_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="23", speaker="Scrooge",
            quote="ONE MILLION DOLLARS TO ANYBODY WHO CAN SAVE MY UNICORN!",
            thing="saving the unicorn", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONES_LUCK, page="10", speaker="other:the newspaper reporter",
            quote="THE NEWS $50 PRIZE FOR BEING THE UNLUCKIEST GOLFER OF THE DAY!",
            thing="the unluckiest golfer of the day", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GILDED_MAN_THE, page="7", speaker="Donald",
            quote="A THOUSAND DOLLARS! HE GAVE ME A THOUSAND DOLLARS!",
            thing="a stamp album returned", amount=1_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SALMON_DERBY, page="10", speaker="other:the little girl's father",
            quote="TEN THOUSAND DOLLARS TO ANY MAN THAT'LL SAVE HER!",
            thing="saving a little girl", amount=10_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_HONDORICA, page="2", speaker="Scrooge",
            quote="I IMAGINE YOUR COUSIN GLADSTONE GANDER WOULD JUMP AT THE CHANCE TO WIN THIS FIVE-THOUSAND-DOLLAR REWARD!",
            thing="papers from Hondorica", amount=5_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOOD_CANOES_AND_BAD_CANOES, page="10", speaker="other:the contest announcer",
            quote="MR. DUCK WINS ONE THOUSAND DOLLARS AND A GUEST SPOT ON TV FOR HAVING THE ONLY UKULELE-PLAYING SQUIRREL IN CAPTIVITY!",
            thing="the only ukulele-playing squirrel", amount=1_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.STATUES_OF_LIMITATIONS, page="1", speaker="Dewey",
            quote="EVERYBODY IN DUCKBURG IS MAKING SNOW STATUES FOR THE MAYOR'S FIFTY-DOLLAR PRIZE CONTEST!",
            thing="the best snow statue", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, page="6", speaker="other:the quizmaster",
            quote="MR. McDUCK, FOR BEING THE MOST STUPID, THE MOST BLOCK-HEADED IGNORANT DOLT EVER TO APPEAR ON TELEVISION, WE PRESENT YOU OUR COLOSSALEST SURPRISE PRIZE OF $120,000!",
            thing="the most ignorant contestant ever", amount=120_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RED_APPLE_SAP, page="10", speaker="Huey",
            quote="HERE, GLADSTONE, IS A BLUE RIBBON AND A TEN CENT CHECK FROM THE FAIR FOR BEING THE LAZIEST CHARACTER IN DUCKBURG!",
            thing="the laziest character in Duckburg", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ROCKET_RACE_AROUND_THE_WORLD, page="1", speaker="none",
            quote="BIG EVENT SOON! AROUND THE WORLD 6:00 A.M. TOMORROW ROCKET RACE $1,000,000 PRIZE FOR FIRST ROCKET TO CIRCLE THE GLOBE IN 80 MINUTES!",
            thing="a rocket race around the world", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_CHA_CHA_THE, page="14", speaker="other:the master of ceremonies",
            quote="AND GUESS WHAT — THE BILLIONAIRES HAVE FILLED IT WITH THREE GALLONS OF SILVER DOLLARS!",
            thing="three gallons of silver dollars", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.CHUGWAGON_DERBY, page="2", speaker="Donald",
            quote="JUST TODAY IT WON $100 FOR BEING THE FRIENDLIEST CAR IN THE PARADE!",
            thing="the friendliest car in the parade", amount=100, kind=SumKind.CONVERT,
        ),
    ),
    LedgerChapter.DEBTS: (
        LedgerEntry(
            title=Titles.HARD_LOSER_THE, page="10", speaker="other:the judge",
            quote="THE FINE'LL BE TWO DOLLARS!",
            thing="disturbing the peace, and more", amount=2, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FARRAGUT_THE_FALCON, page="5", speaker="other:the neighbour in the yellow coat",
            quote="YOU OWE ME FIVE DOLLARS FOR THE HAT AND TEN DOLLARS FOR MY HUMILIATION!",
            thing="a neighbor's humiliation", amount=10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MASTER_ICE_FISHER, page="4", speaker="other:the game warden",
            quote="FIFTY DOLLARS FINE FOR FISHING WITH A LIGHT! TEN DOLLARS FOR USING A TEPEE, AND FIVE DOLLARS FOR STICKING A GAME WARDEN OUT OF SEASON!",
            thing="a warden's fines", amount=65, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILL_COLLECTORS_THE, page="2", speaker="Donald",
            quote="OWES FIVE DOLLARS FOR A BLACKJACK HE BOUGHT IN 1932!",
            thing="a blackjack, bought in 1932", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILL_COLLECTORS_THE, page="10", speaker="Donald",
            quote="HUEY, LOUIE, AND DEWEY DUCK! — 27 CENTS FOR LOLLIPOPS!",
            thing="the nephews' lollipops", amount=0.27, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SUNKEN_YACHT_THE, page="10", speaker="other:the mailman",
            quote="BILL FOR YOU, BUB, FOR $3000 FROM THE BOUNCY BALL COMPANY FOR A FANTASTIC NUMBER OF PING-PONG BALLS!",
            thing="enough ping-pong balls to raise a yacht", amount=3_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LETTER_TO_SANTA, page="10", speaker="other:the night court judge",
            quote="THE FINE WILL BE ONE MILLION DOLLARS!",
            thing="a night court fine", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="2", speaker="Scrooge",
            quote="THREE DOLLARS AND NINETY-NINE CENTS! YOU'RE A PENNY SHORT!",
            thing="a four-dollar debt, a penny short", amount=3.99, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="10", speaker="nephews",
            quote="HE CAN'T SLEEP BECAUSE HE OWES UNCA SCROOGE SEVEN HUNDRED AND EIGHTY-EIGHT BILLION, FOUR HUNDRED AND TWENTY-THREE MILLION SEVENTEEN DOLLARS AND SIXTEEN CENTS!",
            thing="what Donald owes Scrooge", amount=788_423_000_017.16, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="9", speaker="Huey",
            quote="THIS MORNING HE OWED UNCA SCROOGE TEN CENTS! TONIGHT HE OWES HIM TEN THOUSAND DOLLARS AND HE SAYS IT'S ALL OUR FAULT!",
            thing="a ten-cent debt, by nightfall", amount=10_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="11", speaker="Scrooge",
            quote="I ALSO REMEMBER THE SHILLING I LOANED YOU SIXTY YEARS AGO, YOU OLD DEADBEAT!",
            thing="a shilling, lent sixty years before", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="11", speaker="Scrooge",
            quote="EIGHT THOUSAND, THREE HUNDRED, AND TWENTY-SIX DOLLARS YOU OWE ME!",
            thing="Uncle Jake's shilling, with interest", amount=8_326, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="16", speaker="nephews",
            quote="YOU OWE US EIGHTY DOLLARS!",
            thing="the nephews' wages", amount=80, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.OMELET, page="8", speaker="other:the judge",
            quote="I FIND DONALD DUCK LIABLE FOR NINE HUNDRED DOLLARS DAMAGES!",
            thing="an avalanche of eggs", amount=900, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHARITABLE_CHORE_A, page="10", speaker="other:the doctor",
            quote="$30 FOR STOMACH PUMP!",
            thing="a stomach pump", amount=30, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TURKEY_WITH_ALL_THE_SCHEMINGS, page="7", speaker="other:the waiter",
            quote="YOU GENTLEMEN MAKE ME ALMOST ASHAMED TO PRESENT THIS PUNY BILL FOR $9.73!",
            thing="dinner for the rich", amount=9.73, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FLIP_DECISION, page="7", speaker="other:the judge",
            quote="BUT I AM GOING TO FINE YOU FIFTY DOLLARS FOR LETTING A DIME DO YOUR THINKING FOR YOU!",
            thing="letting a dime do your thinking", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="7", speaker="Scrooge",
            quote="WHICH, AT COMPOUND INTEREST FOR FIFTY YEARS, WOULD NOW AMOUNT TO ONE BILLION DOLLARS!",
            thing="Goldie's thousand, after fifty years", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="1", speaker="Scrooge",
            quote="ANYBODY THAT OWES ME LESS THAN TWO MILLION DOLLARS IS A PIKER!",
            thing="the least that is respectable to owe", amount=2_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="3", speaker="Donald",
            quote="HE SENT ME OUT HERE TO COLLECT A DIME FROM MYSELF!",
            thing="a debt collected from himself", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TROUBLE_INDEMNITY, page="5", speaker="other:the clerk",
            quote="IF MR. McDUCK GETS HURT, WE'LL HAVE TO PAY HIM TWO BILLION DOLLARS!",
            thing="if Scrooge gets hurt", amount=2_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEARCHING_FOR_A_SUCCESSOR, page="9", speaker="Gladstone",
            quote="ACCORDING TO THIS CONTRACT YOU OWE ME $200 FOR MOVING YOUR HOUSE TO THIS SITE IN ONE PIECE!",
            thing="moving a house, by wind", amount=200, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="4", speaker="Scrooge",
            quote="AT COMPOUND INTEREST THAT NOW AMOUNTS TO $500!",
            thing="fifty cents, borrowed in 1950", amount=500, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FAULTY_FORTUNE, page="8", speaker="Scrooge",
            quote="$ 2,000,000 FOR CANNY BRANNIES! $ 1,000,000 FOR WELL DRILLING! $ 208,306 FOR OTHER EXPENSES! $ 3,208,306",
            thing="a worthless oil well", amount=3_208_306, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_LONG_AGO, page="1", speaker="Scrooge",
            quote="HE OWES ME NINETY DOLLARS! SUPPOSE ALL OF MY TENANTS STOPPED PAYING THEIR RENT — IN TWO THOUSAND YEARS I'D BE BROKE!",
            thing="a tenant's rent", amount=90, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, page="3", speaker="other:the accountant",
            quote="IF YOU EARN ANY MORE MONEY, YOU'LL HAVE TO PAY AN EXTRA BILLION IN TAXES!",
            thing="extra income tax", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, page="3", speaker="Scrooge",
            quote="IF I WIN $120,000 TONIGHT, I'LL LOSE $999,880,000! NO PROFIT IN THAT!",
            thing="winning a quiz", amount=999_880_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_RIVER_THE, page="2", speaker="nephews",
            quote="WE'VE GOT TO ASK HIM FOR FIVE DOLLARS FOR OUR JUNIOR WOODCHUCKS' PLAYGROUND FUND!",
            thing="a playground", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_RIVER_THE, page="9", speaker="Scrooge",
            quote="A MILLION DOLLARS IT'LL COST ME TO REPAIR MY MONEY BIN!",
            thing="repairing a money bin", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HONEY_OF_A_HEN_A, page="2", speaker="Grandma Duck",
            quote="CORN, POTATOES, MILK, TOMATOES, — UMM — TEEDY DEE — $23.95!",
            thing="Grandma's grocery bill", amount=23.95, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LIBRARIAN_THE, page="1", speaker="other:Miss De Wak",
            quote="CALL SCROOGE McDUCK AND TELL HIM IT'S GOING TO COST HIM TWO CENTS FOR BEING A DAY LATE!",
            thing="a library book, a day late", amount=0.02, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHUGWAGON_DERBY, page="10", speaker="other:a judge",
            quote="THE FINE WILL BE TWO DOLLARS!",
            thing="biting the racing judge, and more", amount=2, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CASE_OF_THE_STICKY_MONEY_THE, page="20", speaker="other:an owl attorney",
            quote="AND AFTER THAT YOU RASCALS CAN START PAYING BACK THE TEN MILLION DOLLARS YOU OWE FOR GOLDEN COYOTE CAGES, PERFUME SWIMMING POOLS, AND FOUNTAINS THAT SPRAY DIAMONDS!",
            thing="coyote cages and perfume pools", amount=10_000_000, kind=SumKind.CONVERT,
        ),
    ),
    LedgerChapter.DEALS: (
        LedgerEntry(
            title=Titles.WATCHING_THE_WATCHMAN, page="6", speaker="other:the old watchman",
            quote="THERE'S A MILLION DOLLARS' WORTH OF SILK IN THIS DOCKSHED, AND A THOUSAND THIEVES WAITIN' TO STEAL IT!",
            thing="a shedful of silk", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONE_RETURNS, page="1", speaker="Donald",
            quote="WELL, I JUST SOLD THREE BRASS MINES FOR A MILLION BUCKS!",
            thing="three brass mines", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GLADSTONE_RETURNS, page="1", speaker="Donald",
            quote="A BILLION BUCKS! (SNIFF!) I JUST PAID THAT MUCH FOR THE DOORKNOBS ON MY YACHT!",
            thing="the doorknobs on a yacht", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="2", speaker="other:Sylvester Shyster",
            quote='"MY REASON FOR MAKING THIS GIFT IS THAT UNDER CODE 6-A-77 OF THE TAX LAWS I CAN SAVE $3,876,943.85 IN INCOME TAXES! (SIGNED) SCROOGE McDUCK."',
            thing="a saving in income tax", amount=3_876_943.85, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LETTER_TO_SANTA, page="5", speaker="Scrooge",
            quote="HIT ME WITH A DOLLAR, WILL YA? HOW DOES IT FEEL TO BE HIT WITH A MILLION?",
            thing="hitting Donald back", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MAGIC_HOURGLASS_THE, page="10", speaker="Scrooge",
            quote="I ALWAYS MADE MONEY UNTIL THIS MORNING! THEN — BINGO! — I'M LOSING A BILLION DOLLARS A MINUTE!",
            thing="Scrooge's losses", amount=1_000_000_000, per="a minute", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.STATUESQUE_SPENDTHRIFTS, page="5", speaker="other:the Maharajah of Howduyustan",
            quote="WHO HAS SOUGHT TO OUTDO ME? WHO HAS DARED MAKE MY $20,000 LOOK LIKE TWO-BITS?",
            thing="a statue, soon outdone", amount=20_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GILDED_MAN_THE, page="1", speaker="Donald",
            quote="WHY, THERE'S ONE OLD, OLD STAMP FROM BRITISH GUIANA THAT'S WORTH MORE THAN FIFTY THOUSAND DOLLARS!",
            thing="one old stamp", amount=50_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GILDED_MAN_THE, page="28", speaker="Gladstone",
            quote="I JUST SOLD A STAMP FOR $50,000!",
            thing="a stamp, sold by Gladstone", amount=50_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="6", speaker="Gladstone",
            quote="I'LL SPEND THE WHOLE FORTUNE FOR RAFFLE TICKETS AND WIN A MILLION DOLLARS IN PRIZES!",
            thing="what Gladstone would do with the fortune", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="2", speaker="other:an L.T.A.B. agitator",
            quote="I DEMAND THAT YOU GIVE A BILLION DOLLARS TO THE L.T.A.B.!",
            thing="the League to Abolish Billionaires", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TRALLA_LA, page="17", speaker="Scrooge",
            quote="THAT'S THE ANSWER! DONALD, I'LL SEND YOU OUT TO BUY A MILLION BOTTLE CAPS — NO, BY GOLLY! I'LL MAKE IT A BILLION!",
            thing="a billion bottle caps", kind=SumKind.NOT_DOLLARS,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="2", speaker="Gyro",
            quote="SCROOGE McDUCK'S AUTO FACTORY BOUGHT IT FROM ME THIS MORNING FOR FIFTY DOLLARS!",
            thing="an invention, sold too soon", amount=50, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="25", speaker="Scrooge",
            quote="I'LL GIVE YOU TEN TRILLION DOLLARS TO LET US GO!",
            thing="a way out of Cibola", amount=10_000_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MILLION_DOLLAR_PIGEON, page="1", speaker="Scrooge",
            quote="BUT ME — I SEND A MILLION DOLLARS BY PIGEON, AND ALL IT COSTS ME IS A FEW GRAINS OF CORN!",
            thing="a payment by pigeon", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLD_BARGAIN_A, page="2", speaker="other:the Brutopian agent",
            quote="MY COUNTRY, BRUTOPIA, MUST HAVE THAT BOMBASTIUM! I BID ONE HUNDRED BILLION DOLLARS!",
            thing="bombastium", amount=100_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLD_BARGAIN_A, page="3", speaker="other:the Brutopian agent",
            quote="MY COUNTRY, BRUTOPIA, BIDS ONE TRILLION DOLLARS AND ALL OF THE KITCHEN SINKS OF ITS HAPPY PEOPLE!",
            thing="bombastium, and the kitchen sinks", amount=1_000_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLD_BARGAIN_A, page="3", speaker="Scrooge",
            quote="THEN, I BID ONE TRILLION DOLLARS AND SIX KITCHEN SINKS!",
            thing="bombastium, and six kitchen sinks", amount=1_000_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLD_BARGAIN_A, page="16", speaker="Scrooge",
            quote="YOU FREELOADERS SLURP A MILLION DOLLARS' WORTH OF BOMBASTIUM EVERY TIME YOU LICK A FLAVOR!",
            thing="bombastium, as a treat", amount=1_000_000, per="a lick", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.COLD_BARGAIN_A, page="27", speaker="Scrooge",
            quote="I BID A DOLLAR FOR THE PENGUIN EGG!",
            thing="a penguin egg", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TITANIC_ANTS_THE, page="20", speaker="Scrooge",
            quote="TWO MILLION, TWO THOUSAND AND SEVENTY-FIVE DOLLARS DOWN THE HATCH!",
            thing="what the ants ate", amount=2_002_075, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="13", speaker="Scrooge",
            quote="THAT MUCH GOLD IN DOLLARS WOULD BE TWO HUNDRED AND SEVENTY-SEVEN UNTOUCHABATILLIONS, SIX HUNDRED AND SIX UNCOMPREHENDABALILLIONS, TWO HUNDRED AND EIGHTY-EIGHT FANTASTICATILLIONS —",
            thing="a moon of solid gold", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.MONEY_CHAMP_THE, page="7", speaker="Scrooge",
            quote="I PAID 500 MILLION DOLLARS FOR THOSE MINES!",
            thing="some gold mines", amount=500_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ALL_AT_SEA, page="1", speaker="narrator",
            quote="UNCLE SCROOGE HAS JUST MADE TEN MILLION DOLLARS — AND HE'S FUMING ABOUT IT!",
            thing="a profit to fume about", amount=10_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ALL_AT_SEA, page="1", speaker="Scrooge",
            quote="I SOLD A BILLION DOLLARS WORTH OF RUBBER MILLS AND RUBBER TREES TO THE NEW NATION OF TOMALI — AND HOW DO YOU THINK THEY PAID ME?",
            thing="rubber mills and rubber trees", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TWO_WAY_LUCK, page="4", speaker="Scrooge",
            quote="A MILLION-DOLLAR DEAL MISSED! A MILLION-DOLLAR PLANE WRECKED! ALL BECAUSE OF AN EMERALD CONTEST ON FRIDAY, THE THIRTEENTH!",
            thing="a deal missed, and a plane wrecked", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.THATS_NO_FABLE, page="3", speaker="other:J. Slick",
            quote="THEN YOU SELL THE FORTY ACRES THAT COST YOU FORTY DOLLARS FOR FORTY MILLION!",
            thing="forty acres of swamp, resold", amount=40_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RAVEN_MAD, page="3", speaker="Scrooge",
            quote="NOT FOR A MILLION DOLLARS!",
            thing="one touch of the dime", amount=1_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.RAVEN_MAD, page="8", speaker="other:a launch officer",
            quote="WE CAN'T STOP A BILLION-DOLLAR PROJECT FOR A DIME — NO MATTER HOW OLD IT IS!",
            thing="a rocket that will not stop for a dime", amount=1_000_000_000, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.ISLE_OF_GOLDEN_GEESE, page="16", speaker="Louie",
            quote="FIVE DOLLARS FOR FIVE MILLION DOLLARS' WORTH OF GOLDEN GEESE AND EGGS!",
            thing="five million dollars' worth of golden geese", amount=5, kind=SumKind.CONVERT,
        ),
    ),
    LedgerChapter.ECONOMIES: (
        LedgerEntry(
            title=Titles.LETTER_TO_SANTA, page="5", speaker="Donald",
            quote="HERE'S A BUCK! GET YOURSELF A CUP OF COFFEE AND A HAIRCUT!",
            thing="coffee and a haircut", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.PIXILATED_PARROT_THE, page="5", speaker="Scrooge",
            quote="TEN CENTS A MONTH FOR CRACKERS HE'LL COST ME!",
            thing="crackers for a parrot", amount=0.10, per="a month", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MAGIC_HOURGLASS_THE, page="1", speaker="nephews",
            quote="HE DID GIVE US KIDS A DIME ONCE!",
            thing="the one time he gave", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="5", speaker="Scrooge",
            quote="A NICKEL HERE — A PENNY THERE! ENOUGH MAKES ONE A MILLIONAIRE!",
            thing="how one gets rich", kind=SumKind.NO_NUMBER,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="16", speaker="Scrooge",
            quote="NOW TO SAVE A NICKEL CARFARE BY WALKING HOME THROUGH THE PARK!",
            thing="walking home", amount=0.05, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="21", speaker="Scrooge",
            quote="BUT A DIME IS A DIME! IT'S WORTH PUTTING IN MY MONEY BIN!",
            thing="a dime is a dime", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.TERROR_OF_THE_BEAGLE_BOYS, page="9", speaker="Scrooge",
            quote="TWENTY-FIVE CENTS! I DON'T CARRY THAT MUCH MONEY WITH ME!",
            thing="more than he carries", amount=0.25, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SPENDING_MONEY, page="5", speaker="Scrooge",
            quote="THERE'S A CLEAN LITTLE BEANERY! AND THEIR BURGERS ARE ONLY 20 CENTS!",
            thing="a clean little beanery", amount=0.20, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="10", speaker="Scrooge",
            quote="AFTER ALL, THEY COST TEN CENTS APIECE!",
            thing="why he skipped his pills", amount=0.10, per="a pill", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="32", speaker="Scrooge",
            quote="I LOSE A FORTUNE — ALL BECAUSE I WOULDN'T TAKE A TEN-CENT PILL!",
            thing="what skipping them cost", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MONEY_STAIRS_THE, page="10", speaker="Donald",
            quote="UNCLE SCROOGE HAD FIFTEEN CENTS LEFT OVER, AND WHEN HE OFFERED TO SPEND IT FOR A SODA, I KNEW I WAS DREAMING!",
            thing="how Donald knew he was dreaming", amount=0.15, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HORSERADISH_STORY_THE, page="12", speaker="Scrooge",
            quote="I HAVE TO GET TO JAMAICA IN TIME, EVEN IF IT COSTS TWENTY DOLLARS!",
            thing="a tow to Jamaica", amount=20, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="34", speaker="Scrooge",
            quote="NOW, MY GOOD MAN, IF YOU CAN CARRY THOSE BAGS TO THE BANK FOR ME, I'LL GIVE YOU A DIME!",
            thing="carrying the money to the bank", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="v", speaker="Scrooge",
            quote="BUT A GUEST MIGHT EAT UP A WHOLE DOLLAR'S WORTH OF FOOD!",
            thing="the trouble with guests", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="iv", speaker="other:the clerk",
            quote="BUT WOULDN'T IT HAVE BEEN A TERROR IF WE HADN'T PUT THAT NICKEL OUT THERE WHERE HE'D FIND IT?",
            thing="the clerks' precaution", amount=0.05, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="30", speaker="Scrooge",
            quote="WOULD YOU SELL ME HALF A CUP FOR A NICKEL?",
            thing="half a cup of coffee", amount=0.05, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="30", speaker="Scrooge",
            quote="HERE Y'ARE, COOKIE! MY THREE CENTS AND MY CUP! FILL 'ER HALF FULL!",
            thing="half a cup, in his own cup", amount=0.03, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="6", speaker="Scrooge",
            quote="NO FLOUR, BECAUSE IT WAS TWO DOLLARS A SACK!",
            thing="why there is no flour", amount=2, per="a sack", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FABULOUS_PHILOSOPHERS_STONE_THE, page="iv", speaker="Scrooge",
            quote="WOULD YOU BE WILLING TO SELL ME A SMALL CUP OF COFFEE FOR A NICKEL?",
            thing="a small cup of coffee", amount=0.05, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.HEIRLOOM_WATCH, page="6", speaker="Scrooge",
            quote="I EVEN PAID TEN CENTS TO HAVE IT OILED IN 1915!",
            thing="oiling a watch in 1915", amount=0.10, kind=SumKind.PAST,
        ),
        LedgerEntry(
            title=Titles.GREAT_STEAMBOAT_RACE_THE, page="14", speaker="Scrooge",
            quote="IT ONLY COST A DIME! THE NEW ONES, DOGGONE IT, WOULD'VE COST ME A DOLLAR!",
            thing="an old river chart", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SEARCHING_FOR_A_SUCCESSOR, page="2", speaker="Scrooge",
            quote="YOU'RE LUCKY I DON'T CHARGE YOU A DOLLAR FOR PUTTING THESE SMUDGY FINGERPRINTS ON THE BRIM!",
            thing="fingerprints on a hat", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_FLEECING_THE, page="33", speaker="Scrooge",
            quote="I'D GLADLY PAY YOU 10 CENTS FOR A CUP OF COFFEE IF YOUR CUPS WEREN'T SO SMALL!",
            thing="a cup that is too small", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="iv", speaker="Scrooge",
            quote="HOW I WISH I HADN'T SOLD MY WATCHDOG JUST BECAUSE HIS DOG BISCUITS WENT UP A CENT A POUND!",
            thing="why he sold the watchdog", amount=0.01, per="a pound", kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SMOKE_WRITER_IN_THE_SKY, page="5", speaker="Scrooge",
            quote="I HAVEN'T BOUGHT A PAPER SINCE THE PRICE JUMPED A CENT IN 1950!",
            thing="why he stopped buying newspapers", amount=0.01, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="1", speaker="Scrooge",
            quote="INVEST THAT TWO-BITS, AND IT WILL BECOME FIFTY CENTS AT COMPOUND INTEREST!",
            thing="two bits, invested", amount=0.25, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="3", speaker="Scrooge",
            quote="I NEVER BUY NEWSPAPERS! THEY COST SEVEN CENTS!",
            thing="a newspaper", amount=0.07, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="iii", speaker="Scrooge",
            quote="I POUR TEN CENTS' WORTH OF PLASTER INTO MY IMPRESSION IN THE MUD!",
            thing="a bust of Scrooge, homemade", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="21", speaker="Scrooge",
            quote="I'D LOVE TO HEAR THE CONCERT, BUT DOGGONED IF I WILL PAY FIVE DOLLARS FOR A SEAT!",
            thing="a seat at a concert", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.MONEY_WELL_THE, page="2", speaker="Scrooge",
            quote="I PAID ONLY ONE DOLLAR FOR THESE GLASSES IN SCOTLAND IN 1885! WHY SHOULD I PAY TEN DOLLARS NOW?",
            thing="a pair of glasses, in 1885", amount=1, kind=SumKind.PAST,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_RIVER_THE, page="8", speaker="Scrooge",
            quote="ANYBODY WHO'D GIVE A MONKEY A DOLLAR FOR A BUM DANCE LIKE THAT IS SPOILING HIM ROTTEN!",
            thing="spoiling a monkey", amount=1, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.GOLDEN_RIVER_THE, page="9", speaker="Scrooge",
            quote="FIVE DOLLARS! .. FIVE DOLLARS! SCREECH! SCREECH!",
            thing="the sound he makes", amount=5, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.FUN_WHATS_THAT, page="1", speaker="Scrooge",
            quote="NOW I CAN SAVE THREE DOLLARS BY SEEING WHAT THE DOCTOR PRESCRIBES FOR YOU!",
            thing="a second-hand prescription", amount=3, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.BILLIONS_IN_THE_HOLE, page="16", speaker="Donald",
            quote="NOW MIGHT BE A GOOD TIME FOR YOU TO SPEND A DIME FOR SOME ANT EXTERMINATOR, UNCLE SCROOGE!",
            thing="ant exterminator", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.DUCK_LUCK, page="4", speaker="Gladstone",
            quote="ME PAY TEN CENTS FOR A COMMON HORSESHOE, WHEN I CAN FIND THEM BY THE DOZEN — FREE!",
            thing="a horseshoe, to Gladstone", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="9", speaker="Donald",
            quote="UNCLE SCROOGE IS GOING TO BUY A BATHYSCAPH TO MAKE A SIX-MILE DIVE TO RECOVER A DIME!",
            thing="a six-mile dive", amount=0.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LEMONADE_FLING_THE, page="5", speaker="Scrooge",
            quote="(GROAN! MOAN! GRUNT!) THE KIDS TOOK IN NINETY-NINE DOLLARS AND TEN CENTS! EVERY BIT OF WHICH WAS MY MONEY!",
            thing="a day's lemonade", amount=99.10, kind=SumKind.CONVERT,
        ),
        LedgerEntry(
            title=Titles.LEMONADE_FLING_THE, page="5", speaker="nephews",
            quote="HE HANDED US A DOLLAR FOR HIS LAST GLASS!",
            thing="the last glass of lemonade", amount=1, kind=SumKind.CONVERT,
        ),
    ),
}
# fmt: on

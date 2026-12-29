# ruff: noqa: E501
# cspell:ignoreRegExp /QuoteBalloon\(.*/
# cspell:ignore bombastium
"""The quotable lines of Barks's stories, by chapter: what is said, thought and narrated.

Kept by hand: 984 entries, picked by reading every balloon and caption of the search index.
``docs/plans/quotable-ducks-entries.md`` has the lines that were turned down as well, and
``docs/plans/quotable-ducks.md`` what makes a line a quote. The words are all Barks's own:
stories he drew from another's script are left out.

The corpus validator checks every balloon against the search index: a correction to a
bubble's text, speaker or type has to be made here too.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .barks_titles import Titles
from .speech_types import DIALOGUE, NARRATION, THOUGHT


class QuoteTheme(StrEnum):
    """A chapter of the quotes, by the name it is shown under, in the order they are shown."""

    MONEY = "On Money"
    WORK = "Work, and How to Avoid It"
    DONALD = "Donald on Donald"
    WORLD = "Donald Against the World"
    INSULTS = "Insults and Threats"
    NEPHEWS = "The Nephews Reply"
    ROGUES = "Rogues"
    WORDS = "Words to Live By"
    BLUE = "Out of the Blue"
    LAST_WORDS = "Last Words"
    NARRATOR = "The Narrator"


@dataclass(frozen=True, slots=True)
class QuoteBalloon:
    """One balloon or caption of an entry.

    Attributes:
        speaker: Who says it, as the index stores a speaker: "narrator" is a caption.
            ``speaker_display_name`` gives the name to show.
        text: The words, as lettered; sometimes cut to the sentences that matter.
        type: What kind of lettering it is: dialogue, a thought or narration.
        page: Its page, when that is not the entry's: an entry can go on over the page.

    """

    speaker: str
    text: str
    type: str = DIALOGUE
    page: str | None = None


@dataclass(frozen=True, slots=True)
class QuoteEntry:
    """One quote: a balloon that stands by itself, or a few in a row.

    Attributes:
        title: The story.
        page: The page of the story it starts on, as the index numbers it. None for a
            one-pager, which the index numbers by the volume.
        setting: What is going on, in a few words. In it, "he" is the first to speak.
        balloons: Its balloons, in the order they are read.

    """

    title: Titles
    page: str | None
    setting: str
    balloons: tuple[QuoteBalloon, ...]


# Each chapter is in the order Barks sent the stories in, then in the order of the pages.
# fmt: off
BARKS_QUOTES: dict[QuoteTheme, tuple[QuoteEntry, ...]] = {
    QuoteTheme.MONEY: (
        QuoteEntry(
            title=Titles.DONALD_DUCK_AND_THE_MUMMYS_RING, page="2",
            setting="a tramp offers him a fifty-dollar ring for a quarter",
            balloons=(
                QuoteBalloon("Donald", "I WOULDN'T PAY THAT MUCH FOR THE HOPE DIAMOND"),
            ),
        ),
        QuoteEntry(
            title=Titles.RIVAL_BOATMEN, page="1",
            setting="a millionaire, on a boat at fifty cents an hour",
            balloons=(
                QuoteBalloon("other:J.P. Diamondtubs", "I WOULDN'T RIDE IN ANYTHING SO CHEAP! THIS OTHER BOAT IS MORE MY STYLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FARRAGUT_THE_FALCON, page="5",
            setting="a neighbor's hat has been carried off by Donald's falcon",
            balloons=(
                QuoteBalloon("other:the neighbour in the yellow coat", "YOU OWE ME FIVE DOLLARS FOR THE HAT AND TEN DOLLARS FOR MY HUMILIATION!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_CENTS_WORTH_OF_TROUBLE, page="1",
            setting="the nephews ask him for a dime for ice cream",
            balloons=(
                QuoteBalloon("Donald", "O.K! BUT STOP BEIN' SUCH SPENDTHRIFTS! I GAVE YOU A DIME NOT OVER A WEEK AGO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TAMING_THE_RAPIDS, page="5",
            setting="he is starving at the bottom of a canyon",
            balloons=(
                QuoteBalloon("Donald", "DOESN'T ANYBODY LIVE ALONG HERE? THEY COULD MAKE MONEY WITH HOT DOG STANDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_SKI_RACE_THE, page="1",
            setting="the nephews have come into some reward money",
            balloons=(
                QuoteBalloon("Donald", "I HAVE TO DO SOMETHING TO MAKE SOME BIG MONEY! THE KIDS ARE BEGINNING TO LOOK DOWN ON ME, LIKE BANKERS AT A BUM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_SKI_RACE_THE, page="4",
            setting="Donald owes them the money, and has just had an accident",
            balloons=(
                QuoteBalloon("nephews", "WAIT, HUEY! DON'T TEAR UP THAT TWO-HUNDRED-AND-FIFTY-DOLLAR NOTE! UNCA' DONALD IS STILL ALIVE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_DOLLAR_DITHER, page="8",
            setting="he has returned ten dollars, and been given a dime for his trouble",
            balloons=(
                QuoteBalloon("Donald", "NOBODY WHO IS THAT CHEAP COULD BE HONEST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_ICE_FISHER, page="4",
            setting="he is fishing through a hole in the ice",
            balloons=(
                QuoteBalloon("Donald", "HERE, FISHES, IS ONE SALMON EGG! I DON'T BELIEVE IN RUNNING A FREE LUNCH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.JET_RESCUE, page="7",
            setting="how to rescue two people from the top of a rock",
            balloons=(
                QuoteBalloon("other:a Merry Loafer", "INSURE 'EM FOR TEN G'S, AND LET THE INSURANCE COMPANY SAVE 'EM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEALS_ARE_SO_SMART, page="5",
            setting="planning a seal act",
            balloons=(
                QuoteBalloon("Donald", "THINK WHAT I COULD MAKE IF I HAD A BIGGER SEAL — I'D GO BROKE BUYING TRUCKS TO HAUL THE MONEY TO THE BANK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLD_FINDER_THE, page="10",
            setting="he has made Daisy a cake",
            balloons=(
                QuoteBalloon("Donald", "SURE WAS SMART OF ME TO MAKE THIS CAKE! IT'S A BETTER PRESENT THAN THAT WRIST WATCH — AND EVEN CHEAPER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILL_COLLECTORS_THE, page="10",
            setting="the nephews have made him pay a bill",
            balloons=(
                QuoteBalloon("Donald", "YOU KIDS ARE FIENDS! AFTER ALL, THERE ARE SUCH THINGS AS DIGNITY AND ETHICS IN BUSINESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="13",
            setting="of a kingdom next to a maharajah's",
            balloons=(
                QuoteBalloon("Donald", "WITH YOUR WEALTH, I BET YOU COULD BUY THE WHOLE KINGDOM!"),
                QuoteBalloon("other:the Maharajah of Hoopadoola", "WHY BUY IT? I ALREADY HOLD THE MORTGAGE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="4",
            setting="a ticket clerk has just sold four fares to Australia",
            balloons=(
                QuoteBalloon("other:the ticket clerk", "GRACIOUS SAKES! THAT WASN'T A KANGAROO! THAT WAS A PERSON! KANGAROOS DON'T HAVE FOUR HUNDRED DOLLARS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_ON_BEAR_MOUNTAIN, page="5",
            setting="snow has kept him from his cabin, where Donald and the boys are eating",
            balloons=(
                QuoteBalloon("Scrooge", "AND I NEVER GAVE A MAN A FREE MEAL IN MY LIFE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONE_RETURNS, page="1",
            setting="cousins lying about their wealth",
            balloons=(
                QuoteBalloon("Gladstone", "DID YOU EVER HEAR OF RADIUM? YOU KNOW WHERE IT COMES FROM?"),
                QuoteBalloon("Donald", "SURE! FROM RADIUM STATIONS!"),
                QuoteBalloon("Gladstone", "WELL, I JUST SOLD SIX RADIUM STATIONS FOR A BILLION BUCKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONE_RETURNS, page="1",
            setting="cousins boasting about their yachts' doorknobs",
            balloons=(
                QuoteBalloon("Gladstone", "MY DOORKNOBS ARE SOLID RUBIES!"),
                QuoteBalloon("Donald", "MINE ARE SOLID DIAMONDS! SO BIG IT TAKES TWO MEN TO TURN 'EM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SUNKEN_YACHT_THE, page="2",
            setting="Donald has come to do business with Scrooge",
            balloons=(
                QuoteBalloon("Donald", "HI, YA, UNKY DUNKY! BLOW THE COBWEBS OFF YOUR BANK ROLL AND LET'S TALK BUSINESS!"),
                QuoteBalloon("Scrooge", "MY BANK ROLL HAS NO COBWEBS! IT GROWS TOO FAST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SUNKEN_YACHT_THE, page="9",
            setting="Donald has raised his yacht, and wants the money",
            balloons=(
                QuoteBalloon("Scrooge", "ALL RIGHT! ALL RIGHT! FIRST TIME IN MY LIFE I EVER PAID A BILL WITHOUT BEING SUED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="4",
            setting="Scrooge's secretary, when the nephews ask to see him",
            balloons=(
                QuoteBalloon("other:the secretary", "HE FLEW TO AUSTRALIA THIS MORNING TO COUNT HIS EIGHT BILLION SHEEP! WON'T BE HOME UNTIL TOMORROW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="5",
            setting="how he came to be under a voodoo curse",
            balloons=(
                QuoteBalloon("Scrooge", "IT ALL STARTED YEARS AGO WHEN I WAS A YOUNG MAN, STRUGGLING TO MAKE MY SECOND BILLION DOLLARS —"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="12",
            setting="he is sending Donald to Africa",
            balloons=(
                QuoteBalloon("Scrooge", "HERE'S THE PRICE OF ONE TICKET! GET GOING, AND DON'T ASK FOR ANY MORE! WHAT DO YOU THINK I AM — A MILLIONAIRE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE, page="1",
            setting="Donald wanted a change from hot dogs",
            balloons=(
                QuoteBalloon("other:the waiter", "THE FROGS' LEGS ARE THREE DOLLARS A SERVING!"),
                QuoteBalloon("Donald", "FOUR HOT DOGS, AND HEAVY ON THE MUSTARD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="5",
            setting="Donald has asked him for a steam shovel, for the nephews' Christmas",
            balloons=(
                QuoteBalloon("Scrooge", "THE NERVE OF YOU, NEPHEW! IF I COULD AFFORD A STEAM SHOVEL, I'D HAVE ONE IN HERE SHOVELING THIS MONEY OUT OF MY WAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="6",
            setting="Santa Claus is to get the credit for his present",
            balloons=(
                QuoteBalloon("Scrooge", "WHAT'S THE USE OF HAVING ELEVEN OCTILLION DOLLARS IF I DON'T MAKE A BIG NOISE ABOUT IT?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="7",
            setting="steam shovels must be ordered from the factory",
            balloons=(
                QuoteBalloon("other:the machinery yard salesman", "I JUST FINISHED TELLIN' A GUY THAT YOU GOTTA ORDER THEM THINGS FROM THE FACTORY!"),
                QuoteBalloon("Scrooge", "WELL, WHERE'S THE FACTORY? I'LL BUY THE FACTORY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="10",
            setting="in court for fighting with steam shovels",
            balloons=(
                QuoteBalloon("other:the night court judge", "THE FINE WILL BE ONE MILLION DOLLARS!"),
                QuoteBalloon("Scrooge", "HERE'S TWO MILLION! PUT THE REST IN THE KITTY — IN CASE WE COME BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="23",
            setting="his new unicorn will not eat",
            balloons=(
                QuoteBalloon("Scrooge", "ONE MILLION DOLLARS TO ANYBODY WHO CAN SAVE MY UNICORN!"),
                QuoteBalloon("Donald", "DID I HEAR YOU SAY ONE MILLION?"),
                QuoteBalloon("Scrooge", "NO! I SAID TWO MILLION!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PIXILATED_PARROT_THE, page="5",
            setting="Donald has given him a parrot for his birthday",
            balloons=(
                QuoteBalloon("Scrooge", "PARROTS EAT CRACKERS, AND CRACKERS COST MONEY! WHAT DO YOU THINK I AM — A BILLIONAIRE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.PIXILATED_PARROT_THE, page="6",
            setting="outside his own safe",
            balloons=(
                QuoteBalloon("Scrooge", "26-83 — NO! ... NERTS! I'M ALWAYS FORGETTING THE COMBINATION!", THOUGHT),
                QuoteBalloon("Scrooge", "AND EVERY TIME I DO, IT COSTS ME TWO MILLION DOLLARS FOR A NEW SAFE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGIC_HOURGLASS_THE, page="11",
            setting="his luck has left him",
            balloons=(
                QuoteBalloon("Scrooge", "I CAN'T GO ON LIKE THIS — LOSING A BILLION DOLLARS A MINUTE! I'LL BE BROKE IN 600 YEARS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGIC_HOURGLASS_THE, page="26",
            setting="his nephews are dying of thirst, and he has the water",
            balloons=(
                QuoteBalloon("Scrooge", "WHEN I HAVE SOMEBODY AT MY MERCY, I JUST CAN'T HELP MYSELF — I DRIVE A HARD BARGAIN!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_GUESS, page="11",
            setting="the nephews ask what Donald wants for Christmas",
            balloons=(
                QuoteBalloon("Scrooge", "I DON'T EVER KNOW WHAT ANYBODY WANTS FOR CHRISTMAS! I DON'T WANT TO KNOW! CHRISTMAS PRESENTS COST MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_GUESS, page="12",
            setting="he may have to buy the nephews a present",
            balloons=(
                QuoteBalloon("Scrooge", "JUST BECAUSE I'VE GOT THREE CUBIC ACRES OF MONEY, PEOPLE THINK I CAN AFFORD ANYTHING!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="1",
            setting="four dollars are due today",
            balloons=(
                QuoteBalloon("Donald", "IT'S AWFUL TO BE IN DEBT, BUT BEING IN DEBT TO UNCLE SCROOGE IS LIKE HAVING YOUR TAIL CAUGHT IN A WRINGER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="2",
            setting="at work in the money bin",
            balloons=(
                QuoteBalloon("Scrooge", "I'VE GOT TO STIR THESE MONEY PILES NOW AND THEN! THEY GET MOLDY ON THE BOTTOM!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="2",
            setting="Donald has paid him $3.99 of a four-dollar debt",
            balloons=(
                QuoteBalloon("Scrooge", "I DIDN'T GET TO BE THE WORLD'S RICHEST MAN BY OVERLOOKING ANY PENNIES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_TO_SNEEZE_AT, page="8",
            setting="the second payment on his television set is due",
            balloons=(
                QuoteBalloon("other:Mr. O'Dope", "I BOUGHT THE SET SO I COULD QUIT MY JOB AN' TRY TO WIN ONE OF THEM QUIZ SHOW PRIZES!"),
                QuoteBalloon("other:Mr. O'Dope", "I CAN'T PAY FER THE SET UNLESS I WIN A PRIZE — AN' I CAN'T WIN A PRIZE IF YOU TAKE THE SET!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FINANCIAL_FABLE_A, page="3",
            setting="he keeps three cubic acres of money in a corn crib",
            balloons=(
                QuoteBalloon("Scrooge", "I WISH PEOPLE WEREN'T SO DARNED CRAZY ABOUT MONEY! THEY MAKE ME NERVOUS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FINANCIAL_FABLE_A, page="3",
            setting="alone with his fortune",
            balloons=(
                QuoteBalloon("Scrooge", "NOW, ME, I KNOW THAT MONEY ISN'T WORTH ANYTHING! IT'S JUST A LOT OF PAPER AND METAL!", THOUGHT),
                QuoteBalloon("Scrooge", "BUT I LOVE THE STUFF! I LOVE TO DIVE AROUND IN IT LIKE A PORPOISE!"),
                QuoteBalloon("Scrooge", "AND BURROW THROUGH IT LIKE A GOPHER!"),
                QuoteBalloon("Scrooge", "AND TOSS IT UP AND LET IT HIT ME ON THE HEAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FINANCIAL_FABLE_A, page="10",
            setting="everybody has a million dollars, and only Scrooge has any food",
            balloons=(
                QuoteBalloon("Scrooge", "SURE YOU CAN HAVE YOUR JOB BACK! BUT IF YOU WANT BREAKFAST, THE EGGS ARE A MILLION DOLLARS APIECE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="1",
            setting="the nephews want to know if he has any rare coins",
            balloons=(
                QuoteBalloon("Donald", "KIDS, ANY COINS I GET ARE RARE COINS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="1",
            setting="the nephews are looking for old coins",
            balloons=(
                QuoteBalloon("Donald", "I SHOULD HAVE OLD COINS WHEN I CAN'T HANG ONTO A YOUNG ONE LONG ENOUGH TO READ THE DATE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="7",
            setting="reading up on rare dimes",
            balloons=(
                QuoteBalloon("Scrooge", "COIN COLLECTORS MAKE ME SICK! THEY DON'T START COLLECTING UNTIL THE COINS ARE SCARCE!", THOUGHT),
                QuoteBalloon("Scrooge", "AND I'M THE GUY THAT MAKES 'EM SCARCE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="5",
            setting="the money bin is full",
            balloons=(
                QuoteBalloon("Scrooge", "THAT'S THE TROUBLE WITH HAVING THREE CUBIC ACRES OF MONEY! IT COSTS SO MUCH TO STORE THE STUFF!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="11",
            setting="Donald has come dressed as Scrooge's old Uncle Jake, to ask for five dollars",
            balloons=(
                QuoteBalloon("Scrooge", "OH, SURE I DO! DEAR OLD UNCLE JAKE, WHO DANDLED ME ON HIS KNEE WHEN I WAS A BABE IN SCOTLAND!"),
                QuoteBalloon("Scrooge", "I ALSO REMEMBER THE SHILLING I LOANED YOU SIXTY YEARS AGO, YOU OLD DEADBEAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="17",
            setting="four dollars short of a toy train for Shacktown",
            balloons=(
                QuoteBalloon("Donald", "I'VE STILL GOT TO RAISE FOUR DOLLARS! THAT AIN'T MUCH WHEN YOU'VE GOT IT, BUT AN AWFUL LOT WHEN YOU AIN'T!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="30",
            setting="his fortune is out of reach at the end of a badger hole",
            balloons=(
                QuoteBalloon("Scrooge", "I CAN SMELL MY MONEY! I CAN INHALE ITS DELICIOUS AROMA AND SNIFF ITS DELICATE PERFUME! I'LL BE HAPPY AS A LARK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE, page="5",
            setting="he likes to run about in his money in his bare feet",
            balloons=(
                QuoteBalloon("Scrooge", "PEOPLE THAT SPEND MONEY ARE SAPS! THEY DON'T KNOW HOW TO ENJOY IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BIG_BIN_ON_KILLMOTOR_HILL_THE, page="6",
            setting="the Beagle Boys have begun to dig",
            balloons=(
                QuoteBalloon("Scrooge", "YES! I MADE THE WALLS TEN FEET THICK — AND THE ROOF TEN FEET THICK —"),
                QuoteBalloon("Scrooge", "BUT IN ORDER TO SAVE MONEY, I DIDN'T PUT ANY BOTTOM IN THE BIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR, page="2",
            setting="he is checking his income tax",
            balloons=(
                QuoteBalloon("Donald", "10% OF LINE 14 SUBTRACTED FROM ONE-HALF THE COMBINED TOTALS OF LINES 11 AND 13, LESS THE SQUARE ROOT OF 16% OF FOUR TIMES LINE 12 —", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUESQUE_SPENDTHRIFTS, page="4",
            setting="a maharajah is spending more than he is",
            balloons=(
                QuoteBalloon("Scrooge", "A CRAZY WORLD! A MAN'S WEALTH ISN'T WHAT HE'S GOT, IT'S WHAT HE SPENDS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUESQUE_SPENDTHRIFTS, page="6",
            setting="he and the maharajah are building bigger and bigger statues",
            balloons=(
                QuoteBalloon("Scrooge", "NEXT TO MY MONEY, I LOVE A GOOD FIGHT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_TERRIBLE_SECRET, page="6",
            setting="he thinks his luck has left him",
            balloons=(
                QuoteBalloon("Scrooge", "WHAT CAN BE WRONG WITH ME LATELY? MY INCOME HAS DROPPED TO A BILLION DOLLARS AN HOUR!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="3",
            setting="he advises Donald to start saving",
            balloons=(
                QuoteBalloon("Scrooge", "YOU'D HAVE TO DO WITHOUT MOVIES AND VACATIONS AND SILLY PLEASURES LIKE THAT, BUT, EVENTUALLY, YOU'D HAVE REAL PLEASURE — LIKE I'VE GOT IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="6",
            setting="moths, rats and spiders are after his cash",
            balloons=(
                QuoteBalloon("Scrooge", "THE DARNED FOOL GOVERNMENT SHOULD PRINT MONEY ON TIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="7",
            setting="the nephews ask how he made his money",
            balloons=(
                QuoteBalloon("Scrooge", "I MADE IT BY BEING TOUGHER THAN THE TOUGHIES, AND SMARTER THAN THE SMARTIES! AND I MADE IT SQUARE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="8",
            setting="why he loves his money so much",
            balloons=(
                QuoteBalloon("Scrooge", "YOU'D LOVE YOUR MONEY, TOO, BOYS, IF YOU GOT IT THE WAY I DID — BY THINKING A LITTLE HARDER THAN THE OTHER GUY — BY JUMPING A LITTLE QUICKER —"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="14",
            setting="his fortune is at the bottom of a reservoir, and he misses his swim",
            balloons=(
                QuoteBalloon("Scrooge", "I KNOW! BUT WHAT'S THE USE OF HAVING MONEY, IF I CAN'T HAVE FUN WITH IT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPENDING_MONEY, page="1",
            setting="how the story opens",
            balloons=(
                QuoteBalloon("Scrooge", "THE TROUBLE WITH BEING RICH IS WHAT TO DO WITH THE MONEY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="7",
            setting="does Scrooge still care for Goldie?",
            balloons=(
                QuoteBalloon("Donald", "OH, NO? THEN WHY DO YOU GET THAT FARAWAY LOOK IN YOUR EYES WHENEVER YOU THINK ABOUT HER?"),
                QuoteBalloon("Scrooge", "THAT FARAWAY LOOK IS MY FIGURING LOOK! THE OLD GIRL OWES ME A THOUSAND DOLLARS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="8",
            setting="Donald says that they could fly over the Chilcoot Pass",
            balloons=(
                QuoteBalloon("Scrooge", "SO WE COULD! MY, HOW THIS COUNTRY HAS GONE SOFT!"),
                QuoteBalloon("Scrooge", "BUT I'M NOT SOFT! ... CERTAINLY NOT SOFT ENOUGH TO BUY A TICKET, WHEN WE CAN WALK FREE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="11",
            setting="how Goldie sang, fifty years ago",
            balloons=(
                QuoteBalloon("Scrooge", 'SHE WAS SINGING "AFTER THE BALL" IN A VOICE AS PRETTY AS THE CRACKLE OF NEW BILLS!'),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="31",
            setting="the nephews want Goldie to win her race with him",
            balloons=(
                QuoteBalloon("Scrooge", "THOSE KIDS'LL NEVER BE RICH! THEY'RE TOO TENDERHEARTED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="5",
            setting="after getting the better of Donald",
            balloons=(
                QuoteBalloon("Scrooge", "HEH! HEH! HEH! I DIDN'T GET THESE THREE CUBIC ACRES OF MONEY TOGETHER BY GIVING THE OTHER FELLOW THE BETTER BREAK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="3",
            setting="he has had enough of people asking for his money",
            balloons=(
                QuoteBalloon("Scrooge", "I HATE MY MONEY! IT'S BROUGHT ME NOTHING BUT WORK, LABOR, TOIL, AND JEERS! ... GET OUT OF MY SIGHT, YOU UGLY STUFF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="16",
            setting="Scrooge turns out to own five bottle caps",
            balloons=(
                QuoteBalloon("other:a villager", "IF THIS RICH OLD MISER DOESN'T GIVE HIS BOTTLE CAPS TO — UH — PEOPLE, LIKE ME, HE'S AN OLD MEANIE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="4",
            setting="off to hunt for Indian arrowheads",
            balloons=(
                QuoteBalloon("Scrooge", "FOR FIFTY CENTS EACH, I'D ROOT ARROWHEADS OUT OF BADGER HOLES WITH MY BARE NOSE!"),
                QuoteBalloon("Donald", "DON'T SOUND SO GREEDY! YOU MAY HAVE TO DO IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MILLION_DOLLAR_PIGEON, page="4",
            setting="a lost pigeon has come back with two million dollars",
            balloons=(
                QuoteBalloon("Scrooge", "IT JUST GOES TO SHOW THAT BRAINS LIKE MINE CAN'T HELP MAKING MONEY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.WRONG_NUMBER, page=None,
            setting="after a long chat with a wrong number",
            balloons=(
                QuoteBalloon("Scrooge", "NEPHEW, I'D JUST PAID TEN CENTS FOR A THREE-MINUTE CALL, AND I BELIEVE IN GETTING MY MONEY'S WORTH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="11",
            setting="it is being sailed ashore by a lemming",
            balloons=(
                QuoteBalloon("Scrooge", "AND THAT HAT COST ME TWO DOLLARS IN 1910!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="19",
            setting="a lemming has the combination of Scrooge's safe round its neck",
            balloons=(
                QuoteBalloon("Donald", "THEY'RE GONE, UNCLE SCROOGE! THE LAST OF THE MILLIONS HAS GONE OVER THE CLIFFS!"),
                QuoteBalloon("Scrooge", "YES, AND THE LAST OF MY MILLIONS HAS GONE WITH THEM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_INDEMNITY, page="2",
            setting="Donald has come to sell him an insurance policy",
            balloons=(
                QuoteBalloon("Scrooge", "I'VE NEVER BOUGHT BUT ONE THING IN MY LIFE FROM A SALESMAN!"),
                QuoteBalloon("Scrooge", "THAT IS THIS PEDDLER-ELIMINATOR, WHICH SHOOTS SALESMEN BACK TO THE STREET SIXTEEN AND A HALF TIMES FASTER THAN THEY CAME IN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_INDEMNITY, page="4",
            setting="Donald tells him he must be hurt before the policy pays",
            balloons=(
                QuoteBalloon("Scrooge", "SURE! BUT WITH THIS POLICY, I COULD AFFORD TO GET HURT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LUNCHEON_LAMENT, page=None,
            setting="Scrooge took Grandma Duck to dinner at the Ritzmore",
            balloons=(
                QuoteBalloon("Donald", "WHAT MADE YOU SICK? SOMETHING YOU ATE?"),
                QuoteBalloon("Scrooge", "NO! IT WAS SOMETHING GRANDMA ATE!"),
                QuoteBalloon("Scrooge", "THE BROILED LOBSTER AT $4.75 A PLATE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RICHES_RICHES_EVERYWHERE, page="2",
            setting="terms for joining a prospecting trip",
            balloons=(
                QuoteBalloon("Scrooge", "I'D GIVE YOU ONE DOLLAR OUT OF EVERY HUNDRED DOLLAR'S WORTH OF MINERALS WE FOUND!"),
                QuoteBalloon("Donald", "ONE PERCENT! I CAN SEE THAT YOU DIDN'T MAKE ALL OF YOUR WEALTH WITH A PICK AND SHOVEL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RICHES_RICHES_EVERYWHERE, page="15",
            setting="lost in the desert, he strikes gold, diamonds and platinum but no water",
            balloons=(
                QuoteBalloon("Scrooge", "AH, ME! I FIND RICHES EVERYWHERE, AND HE CALLS IT BAD LUCK! ALAS! THAT FATE SHOULD BE SO CRUEL!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_FLEECING_THE, page="4",
            setting="how a harpy tracked Scrooge down",
            balloons=(
                QuoteBalloon("other:Eiprah Ali", "LET US SAY THAT I HAVE A KEEN SENSE OF SMELL, AND YOU, MR. McDUCK, HAVE A STRONG AROMA OF MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_THE_SWIM, page="3",
            setting="the nephews say that they are built for swimming, not for the piano",
            balloons=(
                QuoteBalloon("Donald", "FISH ARE BUILT EVEN BETTER FOR SWIMMING!"),
                QuoteBalloon("Donald", "AND HOW MUCH MONEY DOES A FISH MAKE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="9",
            setting="the nephews know how to stop a runaway mine car",
            balloons=(
                QuoteBalloon("Donald", "HOW COME WE DON'T GET IDEAS LIKE THIS?"),
                QuoteBalloon("Scrooge", "DON'T ASK ME! I ONLY KNOW HOW TO MAKE MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="27",
            setting="Scrooge's money has poured down into their land under the ground",
            balloons=(
                QuoteBalloon("Fermies", "WE ALL KNOW HOW MUCH MONEY IS WORTH!"),
                QuoteBalloon("Fermies", "THEY TRY TO GIVE IT AWAY ON THEIR RADIO PROGRAMS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SMOKE_WRITER_IN_THE_SKY, page="5",
            setting="he does not know what smog is",
            balloons=(
                QuoteBalloon("Scrooge", "NO! I HAVEN'T BOUGHT A PAPER SINCE THE PRICE JUMPED A CENT IN 1950!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_CROWN_OF_GENGHIS_KHAN_THE, page="9",
            setting="Scrooge will wait all night for his dollar watch to run down, because its ticking scares the Snowman",
            balloons=(
                QuoteBalloon("Donald", "WHAT A SOLUTION! WITH A MILLION-DOLLAR CROWN AT STAKE, HE LOSES A WHOLE NIGHT TO SAVE A BUCK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="7",
            setting="the two richest ducks in the world meet",
            balloons=(
                QuoteBalloon("Flintheart Glomgold", "DID YOU SEND THE CABLE C.O.D?"),
                QuoteBalloon("Scrooge", "YES! I NEVER PAY FOR CABLES THAT I SEND!"),
                QuoteBalloon("Flintheart Glomgold", "AND I NEVER PAY FOR CABLES THAT I GET! ... SO I DIDN'T KNOW YOU WERE COMING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_LONG_AGO, page="1",
            setting="a tenant owes him ninety dollars",
            balloons=(
                QuoteBalloon("Scrooge", "SUPPOSE ALL OF MY TENANTS STOPPED PAYING THEIR RENT — IN TWO THOUSAND YEARS I'D BE BROKE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_LONG_AGO, page="4",
            setting="Scrooge is paying for nine minutes of hypnotism",
            balloons=(
                QuoteBalloon("other:Mesmer J. Spellcaster", "NOW YOU ARE GROWING SLEEPY ...... SOO-O-O SLEEPY ......"),
                QuoteBalloon("Scrooge", "DOES THIS PART COUNT ON THE NINE MINUTES?"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, page="3",
            setting="everything has been going well",
            balloons=(
                QuoteBalloon("other:the accountant", "MR. McDUCK, I HAVE BAD NEWS! YOU'VE MADE TOO MUCH MONEY THIS YEAR!"),
                QuoteBalloon("Scrooge", "I NEVER THOUGHT I COULD MAKE ENOUGH! HOW COME TOO MUCH?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TENDERFOOT_TRAP_THE, page="1",
            setting="he hears that Uncle Scrooge means to catch wild burros",
            balloons=(
                QuoteBalloon("Donald", "YOU MUST BE BADLY OUT OF PRACTICE! HAVE YOU DONE ANYTHING EXCEPT COUNT MONEY FOR THE LAST FIFTY YEARS?"),
                QuoteBalloon("Scrooge", "NOPE! BUT I STILL REMEMBER HOW TO CATCH BURROS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TENDERFOOT_TRAP_THE, page="2",
            setting="why the old prospectors will not compete for a uranium mine",
            balloons=(
                QuoteBalloon("other:an old prospector", "WE MAKE SO MUCH MONEY POSING FOR PICTURES, WE DON'T NEED URANIUM MINES ANYMORE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MINES_OF_KING_SOLOMON_THE, page="28",
            setting="he cannot resist a bargain sale",
            balloons=(
                QuoteBalloon("Donald", "NOW, LOOK AT THIS EASTER EGG POLISHER I BOUGHT JUST BECAUSE IT WAS CHEAP! I DIDN'T NEED THAT ANYMORE THAN I NEEDED MEASLES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="1",
            setting="why Uncle Scrooge could not get rich nowadays",
            balloons=(
                QuoteBalloon("Donald", "BECAUSE THE CHANCES ARE FEWER! THE WORLD IS FULL OF PEOPLE WHO ARE JUST AS SMART AS YOU ARE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PERSISTENT_POSTMAN_THE, page="4",
            setting="he sees a helicopter that would make his mail route easy",
            balloons=(
                QuoteBalloon("Donald", "AND IT'S CHEAP! WHY, IT WOULD ONLY COST ME THREE YEARS' SALARY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="2",
            setting="Uncle Scrooge will not pay ten dollars for new glasses",
            balloons=(
                QuoteBalloon("Donald", "WELL, WHAT'S TEN DOLLARS TO A DUCK WITH TEN TRAINLOADS OF MONEY?"),
                QuoteBalloon("Scrooge", "IT'S THE PRINCIPLE OF THE THING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="2",
            setting="he needs new glasses",
            balloons=(
                QuoteBalloon("Scrooge", "I PAID ONLY ONE DOLLAR FOR THESE GLASSES IN SCOTLAND IN 1885! WHY SHOULD I PAY TEN DOLLARS NOW?"),
                QuoteBalloon("Donald", "TIMES HAVE CHANGED! THAT'S WHY!"),
                QuoteBalloon("Scrooge", "BUT I HAVEN'T CHANGED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="4",
            setting="Uncle Scrooge's electronic brain is at work",
            balloons=(
                QuoteBalloon("Donald", "NOW I SUPPOSE IT IS PONDERING THE ANSWER!"),
                QuoteBalloon("Scrooge", "YES! AND EVERY TIME IT GOES CA-RANK IT USES $298 WORTH OF ELECTRICITY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="22",
            setting="the Beagle Boys have his fortune, and ask why he wants to be their valet",
            balloons=(
                QuoteBalloon("Scrooge", "NO GAME! I JUST WANT TO BE NEAR THE SMELL OF MONEY! JUST TO BE ABLE TO OGLE PILES OF CASH — EVEN THOUGH IT ISN'T MINE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="1",
            setting="he wants some economy in the office",
            balloons=(
                QuoteBalloon("Scrooge", "STOP DRINKING SO MUCH OF THAT COSTLY WATER, YOU WASTEFUL CLERKS! ARE YOU TRYING TO PUT ME IN THE POORHOUSE?"),
                QuoteBalloon("Scrooge", "AND DON'T THROW AWAY PAPER THAT'S BEEN USED ON ONLY ONE SIDE! USE BOTH SIDES — AND THE EDGES, TOO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="2",
            setting="on the pencils and erasers his clerks use up",
            balloons=(
                QuoteBalloon("Scrooge", "I RAN A BANK IN THE KLONDIKE FOR THREE YEARS WITHOUT USING ONE ERASER OR ONE PENCIL!"),
                QuoteBalloon("other:a McDuck clerk", "THAT WAS WHEN HE DID HIS FIGURING WITH A WALRUS TUSK ON A BLOCK OF ICE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="3",
            setting="how he made his fortune",
            balloons=(
                QuoteBalloon("Scrooge", "ME, WHO NEVER HAS ANY FUN! ME, WHO DOESN'T GO DANCING AND GOLFING AND FISHING!"),
                QuoteBalloon("Scrooge", "THAT'S HOW I GOT THAT MONEY IN THERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="4",
            setting="he means to shame Uncle Scrooge into giving five dollars",
            balloons=(
                QuoteBalloon("Donald", "THIS BALLOON WILL FLOAT HERE TELLING PEOPLE WHAT A TIGHTWAD YOU ARE!"),
                QuoteBalloon("Scrooge", "WHY KEEP IT HERE?"),
                QuoteBalloon("Scrooge", "SEND IT UP WHERE EVERYBODY CAN SEE IT! I WANT PEOPLE TO KNOW I'M A TIGHTWAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="21",
            setting="he is dressed as a beggar, to get five dollars out of Uncle Scrooge",
            balloons=(
                QuoteBalloon("Donald", "OH, KIND SIR, I OWE MONEY FOR MY DANCING LESSONS, AND I HAD TO HOCK MY GOLF CLUBS TO PAY FOR MY NEW BOWLING BALL!"),
                QuoteBalloon("Scrooge", "YOU SURE HAVE IT TOUGH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THUMBS_UP, page=None,
            setting="they have just been to the butcher's",
            balloons=(
                QuoteBalloon("Donald", "WHILE YOU WERE RUBBERING AT THE WEIGHT NEEDLE, THAT BUTCHER WAS HOLDING HIS THUMB ON THE SCALES!"),
                QuoteBalloon("Scrooge", "I STILL THINK I DIDN'T DO BADLY!"),
                QuoteBalloon("Scrooge", "I WAS HOLDING MY THUMB UNDER THE SCALES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FABULOUS_TYCOON_THE, page="5",
            setting="a boastful tycoon has just shown him around his ranch",
            balloons=(
                QuoteBalloon("Scrooge", "I'M THE OLD DUCK WHO LOANED YOU THE MONEY TO BUY THIS EMPIRE OF YOURS!"),
                QuoteBalloon("Scrooge", "AND, SEEING THAT YOU'VE HAD A GOOD YEAR, MR. TALLGRASS, I'M HERE TO COLLECT THE FIRST INSTALLMENT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="1",
            setting="he visits his nephew to hear the free news on TV",
            balloons=(
                QuoteBalloon("Scrooge", "AS I LEFT MY MONEY BIN, I HEARD PEOPLE SHOUTING ABOUT A GREAT EVENT THAT TOOK PLACE TODAY! I WAS SO CURIOUS I ALMOST BOUGHT A PAPER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="11",
            setting="the Texas cattle king spots some gold nuggets in space",
            balloons=(
                QuoteBalloon("other:the Texas cattle king", "WAL! ... SOME SCRUBBY LITTLE NUGGETS UP HERE IN THE SKY! BACK IN TEXAS WE'D CALL SUCH STUFF COARSE DUST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="14",
            setting="on the bare moon of solid gold",
            balloons=(
                QuoteBalloon("Donald", "OF COURSE! HOW COULD PLANTS OR ANIMALS LIVE ON NOTHING BUT GOLD!"),
                QuoteBalloon("Scrooge", "I COULD! I'M THAT CRAZY ABOUT THE STUFF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FORBIDIUM_MONEY_BIN_THE, page="16",
            setting="his money bin has burst, and it is raining money",
            balloons=(
                QuoteBalloon("Scrooge", "OH, OH! I RECOGNIZE THAT DIME! IT'S ONE I DIDN'T SPEND AT THE WORLD'S FAIR IN 1907!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGIC_INK_THE, page="5",
            setting="he has just made Donald pay a debt",
            balloons=(
                QuoteBalloon("Scrooge", "I FEEL SO GOOD THIS MORNING THAT I THINK I'LL BUY A PEANUT AND GO FEED THE ELEPHANTS AT THE ZOO!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TRACKING_SANDY, page="1",
            setting="why bother to ask Uncle Scrooge for a donation",
            balloons=(
                QuoteBalloon("nephews", "HE'S AGAINST EVERYTHING THAT COSTS ANYTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IMMOVABLE_MISER, page=None,
            setting="Uncle Scrooge would not get off a park bench that was to be moved downtown",
            balloons=(
                QuoteBalloon("other:the truck driver", "THERE, OLD-TIMER! SEE WHERE YOUR STUBBORNNESS GOT YOU?"),
                QuoteBalloon("Scrooge", "YES! HEH! HEH! DOWNTOWN WITHOUT PAYING A TAXI FARE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FLOATING_ISLAND_THE, page="2",
            setting="Donald wants Uncle Scrooge to come and watch television",
            balloons=(
                QuoteBalloon("Donald", "COME ON, COME ON, UNCLE SCROOGE! YOU'RE NOT GOING TO MOULDER IN THIS OLD MONEY BIN TONIGHT!"),
                QuoteBalloon("Scrooge", "BUT I LIKE TO MOULDER, DONALD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CRAWLS_FOR_CASH, page=None,
            setting="the only words on the page",
            balloons=(
                QuoteBalloon("Scrooge", "I KNEW I HEARD A PENNY DROP!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BLACK_WEDNESDAY, page="2",
            setting="everybody else has left town for fear of a jinx",
            balloons=(
                QuoteBalloon("Scrooge", "I NEVER LEAVE TOWN ON BLACK WEDNESDAY, BOYS!"),
                QuoteBalloon("Scrooge", "IT'S THE ONE DAY OF THE YEAR THAT I CAN SAFELY OPEN THE WINDOWS OF MY MONEY BIN AND AIR THE PLACE OUT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="1",
            setting="he is asked if his aches come from the damp weather",
            balloons=(
                QuoteBalloon("Scrooge", "I DON'T GET RHEUMATISM FROM WEATHER, DONALD! I GET IT FROM BURGLARS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="6",
            setting="Scrooge has brought one more double handful to the bank",
            balloons=(
                QuoteBalloon("other:the bank cashier", "TAKE IT AWAY, McDUCK! WE HAVE SO MUCH OF YOUR MONEY HERE NOW WE CAN'T CLOSE THE SAFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FUN_WHATS_THAT, page="1",
            setting="they meet at the doctor's",
            balloons=(
                QuoteBalloon("Gyro", "BUT WEREN'T YOU WAITING HERE FIRST, UNCLE SCROOGE?"),
                QuoteBalloon("Scrooge", "I WAS WAITING FOR SOMEONE WITH MY AILMENTS TO COME ALONG!"),
                QuoteBalloon("Scrooge", "NOW I CAN SAVE THREE DOLLARS BY SEEING WHAT THE DOCTOR PRESCRIBES FOR YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLAND_IN_THE_SKY, page="5",
            setting="on a trip into space, with cans of fuel packed even in the beds",
            balloons=(
                QuoteBalloon("nephews", "YE CATS! ANY OTHER EXPLORER WOULD HAVE HIRED A TANKER ROCKET TO GO ALONG IF HE WERE SO SCARED OF RUNNING OUT OF GAS!"),
                QuoteBalloon("nephews", "BUT NOT UNCA SCROOGE! HE IS MORE SCARED OF RUNNING OUT OF MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLAND_IN_THE_SKY, page="10",
            setting="Uncle Scrooge wants to hide his money on an asteroid",
            balloons=(
                QuoteBalloon("Donald", "SEEMS TO ME THAT MONEY ISN'T WORTH THAT MUCH TROUBLE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_OF_THE_WHISKERVILLES, page="1",
            setting="he wonders why rich people never invite him to their parties",
            balloons=(
                QuoteBalloon("Scrooge", "I HAVE MONEY, A SILK HAT, AND I CARRY A CANE — BUT STILL THEY DON'T THINK I'M FIRST-CLASS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_OF_THE_WHISKERVILLES, page="1",
            setting="Uncle Scrooge wonders why rich people never invite him to their parties",
            balloons=(
                QuoteBalloon("nephews", "YES, AND BACKGROUND! PEOPLE WANT TO KNOW IF YOUR GRANDFATHER ALSO WORE A SILK HAT!"),
                QuoteBalloon("Scrooge", "MY GRANDFATHER WORE A MINER'S CAP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ALL_AT_SEA, page="16",
            setting="he is watching the Beagle Boys steal it",
            balloons=(
                QuoteBalloon("Scrooge", "I CAN'T HELP IT, DONALD! COMING OR GOING, I LIKE TO LOOK AT GOLD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_TROUBLE, page="9",
            setting="Gladstone has paid Donald fifty dollars to hunt turkeys on his land, and caught chickens",
            balloons=(
                QuoteBalloon("Donald", "I NEVER SAID THEY WERE TURKEYS!"),
                QuoteBalloon("Gladstone", "AND I DIDN'T ASK! YOU CHEATED ME FAIR AND SQUARE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MISSILE_FIZZLE, page="2",
            setting="Donald sweeps up after the rockets that blow up at the missile base",
            balloons=(
                QuoteBalloon("other:General Bragg", "YOU'LL HAVE TO MAKE THOSE BROOMS LAST LONGER, DUCK! CONGRESS IS YELLING THAT WE'RE WASTING MONEY HERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THATS_NO_FABLE, page="2",
            setting="Uncle Scrooge could have had the Fountain of Youth for forty dollars",
            balloons=(
                QuoteBalloon("Grandma Duck", "WHY, LANDS O' GOSHEN! THE FOUNTAIN OF YOUTH WOULD BE THE MOST VALUABLE PIECE OF PROPERTY ON EARTH! WHY DIDN'T HE BUY IT?"),
                QuoteBalloon("Scrooge", "BECAUSE THE PRICE WAS TOO HIGH! AND THAT'S NO FABLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CLOTHES_MAKE_THE_DUCK, page="1",
            setting="he is hoping that nobody invites him out",
            balloons=(
                QuoteBalloon("Scrooge", "ONE THING I HATE ABOUT THIS SEASON OF THE YEAR IS THE CONFOUNDED PARTIES PEOPLE FEEL THEY MUST GIVE!", THOUGHT),
                QuoteBalloon("Scrooge", "PARTIES WHICH REQUIRE INVITED GUESTS TO WEAR COSTLY NEW CLOTHES!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_IN_THE_HOLE, page="12",
            setting="a ray has shrunk him, and he is about to be eaten by ants",
            balloons=(
                QuoteBalloon("Scrooge", "OH, WELL! I'M SITTING HERE ON THE FIRST DIME I EVER OWNED AND HOLDING MY MONEY BIN BESIDE ME! WHAT COULD BE A BETTER TIME TO GO?"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHUGWAGON_DERBY, page="3",
            setting="why he hid his horseless carriage away in a barn",
            balloons=(
                QuoteBalloon("Scrooge", "YES, THERE IT IS, JUST AS I LEFT IT WHEN I DISCOVERED I COULD WALK PLACES CHEAPER THAN THIS CAR COULD HAUL ME!", THOUGHT),
                QuoteBalloon("Scrooge", "ALSO I COULD WALK PLACES FASTER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GIFT_LION, page="1",
            setting="the lock on his money bin is broken",
            balloons=(
                QuoteBalloon("Scrooge", "I CAN'T AFFORD TO HIRE GUARDS — AND, BESIDES, I DON'T TRUST GUARDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIDAS_TOUCH_THE, page="1",
            setting="Donald says that some people think his first dime is a lucky charm",
            balloons=(
                QuoteBalloon("Scrooge", "BAH! MERE SUPERSTITION! THRIFTINESS IS THE SECRET OF MY WEALTH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_CENT_VALENTINE, page="10",
            setting="he thinks his first dime is gone",
            balloons=(
                QuoteBalloon("Scrooge", "I'M TOO HEARTBROKEN TO EAT CAKE, BOYS — BUT AS LONG AS IT IS FREE —"),
            ),
        ),
        QuoteEntry(
            title=Titles.UNSAFE_SAFE_THE, page="5",
            setting="Uncle Scrooge has shown them the first dime he ever owned",
            balloons=(
                QuoteBalloon("Donald", "YOU'VE TOLD US ABOUT THAT DIME TWELVE HUNDRED AND ELEVEN TIMES, UNCLE SCROOGE!"),
                QuoteBalloon("nephews", "NO, UNCA DONALD — TWELVE HUNDRED AND TWELVE TIMES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.UNSAFE_SAFE_THE, page="9",
            setting="he is watching kangaroos, with his money bin locked up behind a new safe door",
            balloons=(
                QuoteBalloon("Scrooge", "PHOOEY! THEY CAN'T JUMP HALF AS HIGH AS I CAN! I'M SO HAPPY ABOUT MY MONEY BEING SAFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MUCH_LUCK_MCDUCK, page="1",
            setting="he is eating at Donald's house",
            balloons=(
                QuoteBalloon("Scrooge", "NO DOUBT YOU LADS HAVE OFTEN WONDERED HOW I BECAME SO RICH!"),
                QuoteBalloon("Donald", "BY EATING AT MY HOUSE IS ONE WAY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MUCH_LUCK_MCDUCK, page="1",
            setting="his nephews suppose that he has always been lucky",
            balloons=(
                QuoteBalloon("Scrooge", "I GOT RICH BECAUSE I ALWAYS MADE MY OWN LUCKY BREAKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPICY_TALE_A, page="10",
            setting="he is teaching a class in how to get rich",
            balloons=(
                QuoteBalloon("Scrooge", "THE FIRST STEP TOWARD GETTING RICH IS TO SAVE A FEW DOLLARS!"),
                QuoteBalloon("Scrooge", "YOUR SAVINGS WILL PLEASE THE BANKERS! THE BANKERS WILL LEND YOU MORE DOLLARS!"),
                QuoteBalloon("Scrooge", "WITH THE BORROWED MONEY, YOU BUY SOMETHING LOW AND SELL IT HIGH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.NEST_EGG_COLLECTOR, page=None,
            setting="a guest at a party for famous collectors has asked what he collects",
            balloons=(
                QuoteBalloon("Scrooge", "I'M AFRAID I'M JUST A NOBODY!"),
                QuoteBalloon("Scrooge", "ALL I COLLECT IS SOME DIRTY OLD MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RAVEN_MAD, page="2",
            setting="he is showing his first dime at a bazaar",
            balloons=(
                QuoteBalloon("Scrooge", "DUCKBURGIANS HAVE TERRIBLE TASTE! THEY'D RATHER WATCH HULA DANCERS THAN VIEW MY DIME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RAVEN_MAD, page="8",
            setting="a sorceress has sent Uncle Scrooge's dime into the sun",
            balloons=(
                QuoteBalloon("Magica De Spell", "HEE, HEE, HEE! THE SUN'S RAYS WILL BATHE ME WITH GOOD FORTUNE! I'LL GET EXTRA-RICH EVERY TIME I GET A SUNBURN!"),
                QuoteBalloon("Scrooge", "LAZIEST WAY TO MAKE MONEY I EVER HEARD OF!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUS_SEEKER_THE, page="1",
            setting="at the door of a party for important people",
            balloons=(
                QuoteBalloon("Porkman de Lardo", "WELL, IMPORTANT PEOPLE WHO OWN THINGS — THE SORT OF THINGS THAT GIVE THEM STATUS!"),
                QuoteBalloon("Scrooge", "I DON'T KNOW ABOUT THE STATUS, BUT I OWN THE HOTEL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_CHEERS, page="2",
            setting="the mayor wishes someone would pay for paving a street",
            balloons=(
                QuoteBalloon("other:a city councilman", "BUT PEOPLE DON'T GIVE MONEY TO CITIES, MAYOR! NOT EVEN SANTA CLAUS DOES THAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_CHEERS, page="2",
            setting="looking out at the season",
            balloons=(
                QuoteBalloon("Scrooge", "CHRISTMAS! BAH! THE SEASON WHEN EVERYBODY HAS THEIR HOPES UP AND THEIR HANDS OUT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CASE_OF_THE_STICKY_MONEY_THE, page="3",
            setting="the nephews have made a very strong glue",
            balloons=(
                QuoteBalloon("Scrooge", "THERE'S ONLY ONE CURE FOR WASTRELS LIKE YOU — SOMETHING THAT'LL MAKE MONEY STICK TO YOUR FINGERS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="17",
            setting="he has swum back for a jeweled crown",
            balloons=(
                QuoteBalloon("Scrooge", "I WENT BACK FOR THIS CROWN, BOYS! I GUESS I JUST CAN'T STOP BEING GREEDY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLE_OF_GOLDEN_GEESE, page="4",
            setting="he has found a gold one, and is not saying so",
            balloons=(
                QuoteBalloon("Scrooge", "I'LL BUY ALL THE GOOSE EGGS YOU'VE GOT, GROCER! I FIND THAT I LOVE THEM VERY MUCH!"),
                QuoteBalloon("other:the grocer", "THEN, THE PRICE IS TWO DOLLARS A DOZEN! LOVE, OLD CHAP, IS EXPENSIVE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="8",
            setting="he has lost his lucky dime",
            balloons=(
                QuoteBalloon("Scrooge", "I CAN'T GO ON LOSING MONEY LIKE THIS! IN TWO HUNDRED YEARS I'LL BE BROKE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THRIFTY_SPENDTHRIFT_THE, page="1",
            setting="his Christmas shopping list",
            balloons=(
                QuoteBalloon("Scrooge", "FOR MY NEPHEW, DONALD DUCK, ONE GOLF BALL! FOR MY GRANDNEPHEWS HUEY, LOUIE, AND DEWEY, ONE MARBLE EACH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THRIFTY_SPENDTHRIFT_THE, page="13",
            setting="he has found a partridge in a pear tree",
            balloons=(
                QuoteBalloon("Scrooge", "I'M ALWAYS SUSPICIOUS OF BARGAINS THAT GROW IN TREES, BUT I NEVER QUARREL WITH THAT WORD \"FREE\"!", THOUGHT),
            ),
        ),
    ),
    QuoteTheme.WORK: (
        QuoteEntry(
            title=Titles.SALESMAN_DONALD, page="2",
            setting="he has just sold an eggbeater by telling an old woman how young she looks",
            balloons=(
                QuoteBalloon("Donald", "GWAN! FLATTERY IS A SALESMAN'S BEST WEAPON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SALESMAN_DONALD, page="3",
            setting="he is selling from door to door, and the next house has a savage dog",
            balloons=(
                QuoteBalloon("Donald", "THEY KEEP THE DOG TO PROTECT THEM FROM THEIR OWN WEAKNESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_CENTS_WORTH_OF_TROUBLE, page="4",
            setting="Donald has asked a big man for a dime for a cup of coffee",
            balloons=(
                QuoteBalloon("other:the big man", "WHY DON'T YOU EARN YOUR OWN MONEY?"),
                QuoteBalloon("Donald", "I'M TOO SICK TO WORK, SIR!"),
                QuoteBalloon("other:the big man", "TOO SICK, HUH? THEN HERE'S A NICKEL TO BUY A SPOONFUL OF CASTOR OIL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAMP_STEAMER_THE, page="1",
            setting="to the nephews",
            balloons=(
                QuoteBalloon("Donald", "NEVER MIND BRINGING MY LUNCH TO THE FACTORY ANYMORE, BOYS! I'VE BEEN FIRED!"),
                QuoteBalloon("Donald", "THAT'S THE THIRD TIME THIS WEEK! I'LL HAVE TO GO INTO BUSINESS FOR MYSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.EYES_IN_THE_DARK, page="7",
            setting="he has set the nephews to trim the hedge",
            balloons=(
                QuoteBalloon("Donald", "HEY, YOU KIDS! SHOW SOME SPEED! WHY DO YOU SUPPOSE I'M PAYING YOU THREE CENTS A DAY?"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILL_COLLECTORS_THE, page="1",
            setting="Donald has a new job, and they are to help",
            balloons=(
                QuoteBalloon("Louie", "BILL COLLECTORS DIE YOUNG!"),
                QuoteBalloon("Huey", "THEY'RE NOTHING BUT BULLDOG BAIT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="1",
            setting="of the nephews, who are cleaning out his garage",
            balloons=(
                QuoteBalloon("Donald", "THEY WORK REAL HARD WHEN THEY THINK THEY'RE GOING TO GET PAID!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="19",
            setting="he has just been made a maharajah",
            balloons=(
                QuoteBalloon("Donald", "DUTIES? THEY BETTER BE LIGHT! I DIDN'T TAKE THIS JOB TO WORK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WATCHING_THE_WATCHMAN, page="2",
            setting="his first day as a night watchman",
            balloons=(
                QuoteBalloon("Donald", "I DON'T CARE IF IT'S NOON! I'VE GOT TO GET A FEW HOURS SACKTIME BEFORE I HAVE TO GET UP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WATCHING_THE_WATCHMAN, page="6",
            setting="Donald is a night watchman: before the shift, and an hour into it",
            balloons=(
                QuoteBalloon("Huey", "IT'LL MAKE HIM A BUNDLE OF NERVES!"),
                QuoteBalloon("Dewey", "YOUR BUNDLE OF NERVES SOUNDS MORE LIKE A SACK OF SNORES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WIRED, page="3",
            setting="a telegram boy riding to Millionaire Row while his nephews walk",
            balloons=(
                QuoteBalloon("Donald", "ALL IT TAKES TO GET AHEAD IN THIS WORLD IS A LITTLE CLEVER BRAINWORK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="8",
            setting="knocked out by a ghost, he comes round and is told to carry the treasure",
            balloons=(
                QuoteBalloon("Donald", "I WOULD REVIVE JUST IN TIME TO GET THIS JOB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPOIL_THE_ROD, page="3",
            setting="the nephews are being left to find their talents",
            balloons=(
                QuoteBalloon("Donald", "WHAT ARE YOU DOING IN THE ICEBOX? I THOUGHT YOU WERE GOING TO INVENT SOMETHING!"),
                QuoteBalloon("Louie", "I AM, UNCA' DONALD! I'M INVENTING THE WORLD'S MOST COLOSSAL SANDWICH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_RACE_TO_THE_MOON, page="2",
            setting="a professor needs a pilot for a moon rocket",
            balloons=(
                QuoteBalloon("other:Professor Cosmic", "YES! AND I DON'T HATE ANY MAN ENOUGH TO ASK HIM TO TAKE THE PILOT JOB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_RACE_TO_THE_MOON, page="10",
            setting="two rocket scientists whose rocket has blown up",
            balloons=(
                QuoteBalloon("other:Professor Cosmic", "AND NOW WE ARE BROKE, PROF. GAMMA! HAVE YOU ANY SUGGESTIONS?"),
                QuoteBalloon("other:Professor Gamma", "YES! GET A JOB, PROF. COSMIC!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_WORST_NIGHTMARE, page="3",
            setting="how to cure Donald's nightmares",
            balloons=(
                QuoteBalloon("other:the doctor", "EXERCISES TO RELAX HIS THINKING NERVE! HE MUST WORK AT SOMETHING THAT HE HATES VERY MUCH TO DO!"),
                QuoteBalloon("nephews", "HE HATES TO DO ANYTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RIVAL_BEACHCOMBERS, page="4",
            setting="the others are digging up a beach",
            balloons=(
                QuoteBalloon("Gladstone", "THAT MUST BE HARD WORK AND I DON'T LIKE HARD WORK! IN FACT, I'M TOO SMART FOR HARD WORK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_IN_THE_ANDES, page="1",
            setting="the fourth assistant janitor of a museum",
            balloons=(
                QuoteBalloon("Donald", "I HAVE TO DO ALL THE DIRTY WORK AROUND HERE! SOMEDAY I'LL BE THIRD ASSISTANT JANITOR AND GIVE SOME ORDERS MYSELF!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="1",
            setting="comparing families",
            balloons=(
                QuoteBalloon("Donald", "AMONG US DUCKS ARE GREAT LAWYERS, STATESMEN, DOCTORS —"),
                QuoteBalloon("Gladstone", "PHOOEY! MERE TOILERS! US GANDERS HAVE NEVER WORKED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="20",
            setting="on a swindle that failed",
            balloons=(
                QuoteBalloon("Gladstone", "I HAD A LITTLE BAD LUCK ON THAT DEAL I TRIED TO RIG ON DONALD — BUT THAT WAS BECAUSE CHEATING IS A FORM OF WORK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="21",
            setting="he has to stoop to pick up a pearl necklace",
            balloons=(
                QuoteBalloon("Gladstone", "IT'S A SHAME I HAVE TO EXERT MYSELF EVEN THIS MUCH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_OF_THE_TOTEM_POLES, page="7",
            setting="he has just taken the nephews' line of goods, and left them his",
            balloons=(
                QuoteBalloon("Donald", "PIPE DOWN! ALL'S FAIR IN LOVE, WAR, AND SALESMANSHIP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BIG_TOP_BEDLAM, page="15",
            setting="he has taken a job in the circus",
            balloons=(
                QuoteBalloon("Donald", "I'M THROUGH WITH CLOWN BUSINESS! IT'S ALL GRIEF AND NO GLORY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_GUESS, page="4",
            setting="the nephews offer to earn their Christmas present",
            balloons=(
                QuoteBalloon("Donald", "I DON'T MEAN YOU SHOULD HAVE TO WORK! YOU SHOULD HAVE TO WORRY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FINANCIAL_FABLE_A, page="4",
            setting="Donald is hoeing his uncle's farm",
            balloons=(
                QuoteBalloon("Gladstone", "WORK, WORK! WHAT'S IT GOING TO GET YOU, CUZ, BUT A LOT OF BLISTERS AND BACKACHES?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERROR_OF_THE_BEAGLE_BOYS, page="2",
            setting="he has hired Donald to do his worrying for him",
            balloons=(
                QuoteBalloon("Scrooge", "THAT'S BETTER! I PAY TEN CENTS AN HOUR TO SITTING-DOWN WORRIERS, TWENTY CENTS TO NAIL-BITING WORRIERS, BUT FOR THIRTY CENTS I DEMAND THE WORKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_TERRIBLE_SECRET, page="10",
            setting="why he keeps a dime locked in his safe",
            balloons=(
                QuoteBalloon("Gladstone", "ONCE, LONG AGO, IN A VERY WEAK MOMENT I TOOK A JOB!"),
                QuoteBalloon("Gladstone", "YES! I ACTUALLY WORKED — I EARNED THAT DIME!"),
                QuoteBalloon("Gladstone", "AND I'VE BEEN SO ASHAMED OF IT EVER SINCE THAT I HID IT IN THE SAFE AND NEVER LOOKED AT IT AGAIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="2",
            setting="he is a museum guard, looking at a Viking ship",
            balloons=(
                QuoteBalloon("Donald", "THOSE OLD VIKINGS FOUGHT WALRUSES AND WHALES AND SAVAGE TRIBES, AND I TELL GOGGLE-EYED NATURE BOYS WHERE TO FIND BUTTERFLIES!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SPENDING_MONEY, page="3",
            setting="Scrooge's bin is too full to hold any more",
            balloons=(
                QuoteBalloon("Donald", "OKAY! OKAY! I'M HIRED FOR THIRTY CENTS AN HOUR TO SPEND THIRTY TONS OF MONEY — MORE OR LESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HYPNO_GUN_THE, page="6",
            setting="hypnotized into thinking he is a bill collector",
            balloons=(
                QuoteBalloon("Donald", "SHOW ME A DEADBEAT! I'LL FILE THE FILLINGS OUT OF HIS TEETH!"),
                QuoteBalloon("Donald", "I'LL KICK WIDOWS OUT IN THE COLD! I'LL SNATCH TOYS FROM WEEPING CHILDREN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHARITABLE_CHORE_A, page="4",
            setting="how he got on a list of the needy",
            balloons=(
                QuoteBalloon("Gladstone", "THOSE DEAR OLD LADIES ACTUALLY WEPT WHEN I TOLD THEM I'D NEVER WORKED A DAY IN MY LIFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MY_LUCKY_VALENTINE, page="3",
            setting="a mailman, he has delivered a bill in a blizzard",
            balloons=(
                QuoteBalloon("Donald", "OH, WELL, A GUY'S BOUND TO MEET SOME INGRATITUDE ON THIS JOB!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FIX_UP_MIX_UP, page="6",
            setting="his fix-it guide, on the subject of vacuum cleaners",
            balloons=(
                QuoteBalloon("Donald", "AS USUAL, FEEBRUNKLE IS 100% RIGHT!"),
                QuoteBalloon("Donald", "NOW ALL I HAVE TO DO IS FIND WHICH PARTS ARE A'S AND WHICH ARE B'S!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_TROT_AT_ONE_WHISTLE, page="10",
            setting="he has saved Scrooge's gold from a train robber",
            balloons=(
                QuoteBalloon("Donald", "AND AFTER ONLY SIXTY YEARS OF THIS, UNCLE SCROOGE WILL LET ME RETIRE ON A PENSION OF $20 A MONTH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RAFFLE_REVERSAL, page="5",
            setting="the pearls he is after are under six feet of sand",
            balloons=(
                QuoteBalloon("Gladstone", "THAT'S A LOT OF DIGGING! AND DIGGING IS WORK! AND I NEVER WORK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.RANTS_ABOUT_ANTS, page="1",
            setting="Donald has found his nephews playing",
            balloons=(
                QuoteBalloon("nephews", "BUT, UNCA DONALD, THE WORK IS ALL DONE!"),
                QuoteBalloon("Donald", "NEVER MIND! THERE MUST BE MORE WORK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="5",
            setting="he needs a way to see Donald's map",
            balloons=(
                QuoteBalloon("Gladstone", "I'LL TRY TO THINK, EVEN THOUGH THINKING IS A FORM OF WORK! .....", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_INDEMNITY, page="1",
            setting="how to sell insurance",
            balloons=(
                QuoteBalloon("other:Mr. Brasshorn", "YOU LACK GUMPTION, DUCK! TO BE A SALESMAN, YOU HAVE TO CLIMB RIGHT UP ON PEOPLE'S CHESTS AND SCREAM YOUR SALES TALK IN THEIR FACES!"),
                QuoteBalloon("other:Mr. Brasshorn", "AND WHEN THEY COLLAPSE FROM SHOCK, YOU SHOVE A PEN IN THEIR LIMP FINGERS AND SCRAWL THEIR NAMES ON THE CONTRACT! IT'S AS SIMPLE AS THAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_INDEMNITY, page="6",
            setting="Donald has sold a policy that could ruin the company",
            balloons=(
                QuoteBalloon("other:Mr. Brasshorn", "I SHOULD FIRE YOU WITHOUT THE CUSTOMARY TEN SECONDS NOTICE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WHALE_OF_A_STORY_A, page="10",
            setting="they must dig a way out for the whale",
            balloons=(
                QuoteBalloon("Donald", "THIS IS GOING TO BE A LONG, UNPLEASANT TASK!"),
                QuoteBalloon("nephews", "WE'VE FORGOTTEN THERE'S ANY OTHER KIND!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GRANDMAS_PRESENT, page="3",
            setting="he sees how much work a cow is",
            balloons=(
                QuoteBalloon("Gyro", "WOULDN'T IT BE SIMPLER TO MAKE THE MILK DIRECTLY FROM THE HAY?"),
                QuoteBalloon("other:Gus Goose", "YOU MEAN WITHOUT HAVING A COW BETWEEN?"),
                QuoteBalloon("Gyro", "YES! ELIMINATE THE COW ALTOGETHER — AND ALL THAT WORK OF MILKING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GRANDMAS_PRESENT, page="3",
            setting="he is on Grandma's farm for a rest from inventing",
            balloons=(
                QuoteBalloon("Gyro", "SO I WAS! DOGGONED IF I'M NOT LIKE AN OLD FIRE HORSE THAT CAN'T HELP RUNNING TO FIRES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GRANDMAS_PRESENT, page="5",
            setting="he is inventing a machine to do the work of Grandma's farm",
            balloons=(
                QuoteBalloon("Gyro", "BUT I HAD NO IDEA THERE WAS SO MUCH NEEDLESS WORK DONE ON A FARM!"),
                QuoteBalloon("other:Gus Goose", "YOU LEAVE THAT NEEDLESS WORK BE, OR YOU'LL INVENT ME RIGHT OUT OF A JOB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RED_APPLE_SAP, page="8",
            setting="Donald is going to shoot pollen into his apple tree",
            balloons=(
                QuoteBalloon("Gladstone", "SO THOSE NOISY DUCKS ARE GOING TO DO SOME SHOOTING! AND ME TRYING TO GET IN AN HONEST DAY'S SLEEP!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SPECIAL_DELIVERY, page="10",
            setting="why the nephews have turned down steady work",
            balloons=(
                QuoteBalloon("nephews", "OUR UNCA DONALD! HE SAYS HE CAN MAKE MORE MONEY BY KEEPING US IDLE THAN HE CAN BY HELPING US WORK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SAGMORE_SPRINGS_HOTEL, page="1",
            setting="he asks Uncle Scrooge for something better than peeling the hotel's potatoes",
            balloons=(
                QuoteBalloon("Donald", "I'VE GONE TO NIGHT SCHOOL THREE NIGHTS NOW LEARNING THE HOTEL BUSINESS! I DESERVE A BETTER BREAK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TENDERFOOT_TRAP_THE, page="4",
            setting="handed a pick, in a prospecting contest",
            balloons=(
                QuoteBalloon("Gladstone", "HAVE I GOT TO USE ONE OF THESE THINGS?"),
                QuoteBalloon("Gladstone", "PHOOEY! THAT WOULD BE TOO MUCH LIKE WORK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MINES_OF_KING_SOLOMON_THE, page="8",
            setting="how he can talk to the villagers by the Red Sea",
            balloons=(
                QuoteBalloon("Scrooge", "I LEARNED THE LANGUAGE WHEN I SOLD LAWN MOWERS IN THE SAHARA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_RACE_AROUND_THE_WORLD, page="10",
            setting="their rocket has lost the race",
            balloons=(
                QuoteBalloon("Gyro", "WHAT SHALL WE DO, PROFESSOR? WE'RE BROKE, YOU KNOW!"),
                QuoteBalloon("other:Professor Sliderule", "I'LL ASK OUR 2,000,000 TUBE ELECTRONIC COMPUTER!"),
                QuoteBalloon("other:Professor Sliderule", "IT SUGGESTS WE GET A JOB FOR A FEW DAYS, GYRO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="5",
            setting="he has waited hours for the last selling job",
            balloons=(
                QuoteBalloon("Scrooge", "AFTER ALL THIS TROUBLE, I'D SELL SALT IN A SALT MINE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="6",
            setting="he has just heard bongo music on a tape recorder",
            balloons=(
                QuoteBalloon("Scrooge", "I-I HAVE GOTTEN OUT OF TUNE WITH THE TIMES! THINGS ARE DIFFERENT THAN WHEN I SOLD CONCERTINAS TO THE CZAR'S CAVALRY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="19",
            setting="how he can talk to the people of a hidden city",
            balloons=(
                QuoteBalloon("Scrooge", "IT'S ANCIENT BENGALI! I LEARNED IT WHEN I SOLD ROAD MAPS TO MARCO POLO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PERSISTENT_POSTMAN_THE, page="1",
            setting="on Donald's mail route",
            balloons=(
                QuoteBalloon("other:a fisherman", "CONFOUND IT! YOU BRING NOTHING BUT BILLS, BILLS, BILLS!"),
                QuoteBalloon("Donald", "BILLS — AND JOY TO LONELY LIVES! AND MAIL-ORDER HATS TO RUSTIC WIVES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HALF_BAKED_BAKER_THE, page="1",
            setting="the nephews, on Donald",
            balloons=(
                QuoteBalloon("Huey", "I WONDER IF HE STILL HAS HIS JOB SKIMMING SCUM OFF THE VATS AT THE VINEGAR WORKS?"),
                QuoteBalloon("Louie", "HE SHOULD! HE ONLY WENT TO WORK THERE THIS MORNING!"),
                QuoteBalloon("Huey", "WELL, FOUR HOURS IS ABOUT AS LONG AS HE EVER LASTS ON ANY JOB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HALF_BAKED_BAKER_THE, page="4",
            setting="he is in charge of a bakery, and a customer wants a chiffon layer cake",
            balloons=(
                QuoteBalloon("Donald", "ANY HALF-BAKED BAKER WOULD KNOW THAT CHIFFON LAYER CAKES SHOULD BE TALL AND FLUFFY! ... LET'S SEE! WHAT IS A CHIFFON LAYER CAKE?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MILKMAN_THE, page="7",
            setting="he is a milkman, and a customer has it in for him",
            balloons=(
                QuoteBalloon("Donald", "SOMETIMES IT'S HARD TO AGREE THAT THE CUSTOMER IS ALWAYS RIGHT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="10",
            setting="Uncle Scrooge is sent to the mountains for a rest",
            balloons=(
                QuoteBalloon("Dewey", "I'LL READ YOU A STORY, UNCA SCROOGE! TO HELP YOU PASS THE TIME!"),
                QuoteBalloon("Scrooge", "TO HELP ME WASTE MY TIME, YOU MEAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNOW_IT_ALL_MACHINE_THE, page="1",
            setting="he has built a machine that can answer any question",
            balloons=(
                QuoteBalloon("Gyro", "I DIDN'T WORK A WEEK TO INVENT A MACHINE THAT ANSWERS MAYBE! I WANT TO KNOW EXACTLY WHY THAT BIRD SINGS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_MOVER_THE, page="2",
            setting="the one thing the moving men could not move",
            balloons=(
                QuoteBalloon("other:the moving customer", "THERE! IT'S MY TEEN-AGE DAUGHTER! SHE'S ON THE PHONE AND CAN'T BE BUDGED!"),
                QuoteBalloon("Donald", "NOW SHE CAN KEEP RIGHT ON TALKING, EVEN IF WE MOVE HER TO CHINA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPRING_FEVER, page="9",
            setting="he is running from a game warden",
            balloons=(
                QuoteBalloon("Donald", "THAT WARDEN MUST BE WORKING FOR GLORY! NOBODY WOULD WORK THAT HARD FOR WAGES!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FLYING_DUTCHMAN_THE, page="2",
            setting="he can read some old Dutch records",
            balloons=(
                QuoteBalloon("Scrooge", "WHICH ISN'T DUTCH TO ME! I LEARNED THE LANGUAGE WHEN I SOLD WIND TO THE WINDMILL MAKERS ALONG THE ZUYDER ZEE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PRIZE_OF_PIZARRO_THE, page="9",
            setting="the Inca guards are still waiting for the Spaniards to come back",
            balloons=(
                QuoteBalloon("other:the Royal Guardian", "YOU'LL STAND READY UNTIL THE EMPEROR SENDS WORD THAT THE ALERT IS OVER!"),
                QuoteBalloon("other:a mine guard", "BAH! IT'S FOUR HUNDRED YEARS SINCE THE EMPEROR SENT EVEN A GREETING CARD TO THESE DIGGINGS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOVELORN_FIREMAN_THE, page="2",
            setting="the neighbors look after the people whose house burned",
            balloons=(
                QuoteBalloon("Donald", "BUT NOBODY PAMPERS THE VOLUNTEER FIREMEN!"),
                QuoteBalloon("Donald", "THEY DRIVE AWAY TIRED AND UNTHANKED AND FORGOTTEN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WAX_MUSEUM_THE, page="1",
            setting="he has just been fired three times",
            balloons=(
                QuoteBalloon("Donald", "OH, ME! I'M A FAILURE! EVERY JOB I FIND IS TOO HARD OR TOO SCIENTIFIC OR TOO SOMETHING!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GAB_MUFFER_THE, page="1",
            setting="he has had no customers for a week",
            balloons=(
                QuoteBalloon("Gyro", "IT ISN'T TRUE THAT IF YOU INVENT BETTER INVENTIONS, THE WORLD WILL BEAT A PATH TO YOUR DOOR!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.VILLAGE_BLACKSMITH_THE, page="2",
            setting="he is the village blacksmith",
            balloons=(
                QuoteBalloon("Donald", "BUSINESS HAS BEEN TERRIBLE! EVER SINCE I GOT THE SHOES BACKWARD ON THE MAYOR'S HORSE, PEOPLE HAVE SHUNNED MY SHOP LIKE A PLAGUE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VILLAGE_BLACKSMITH_THE, page="4",
            setting="Donald has taken a water pump apart to mend it",
            balloons=(
                QuoteBalloon("Huey", "AND, BESIDES, UNCA DONALD, DO YOU KNOW HOW TO PUT ALL THIS STUFF BACK TOGETHER?"),
                QuoteBalloon("Donald", "OF COURSE, I KNOW! I KNEW HOW TO TAKE IT APART, DIDN'T I?"),
            ),
        ),
        QuoteEntry(
            title=Titles.ALL_AT_SEA, page="1",
            setting="he pays Donald to do his griping for him",
            balloons=(
                QuoteBalloon("Scrooge", "WHEN I HIRE YOU TO GRIPE FOR ME, I EXPECT YOU TO PUT ON A SHOW!"),
                QuoteBalloon("Scrooge", "SINCE I'VE GOTTEN OLD I CAN'T DO MY OWN GRIPING! HAVE TO HIRE HELPERS WHO DON'T PUT SPIRIT INTO IT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.ALL_AT_SEA, page="8",
            setting="Uncle Scrooge, dressed as an old lady, wants to buy his corn",
            balloons=(
                QuoteBalloon("other:a bargeman", "OUI, MADAM! WE ARE DEALERS IN PRODUCE WHEN WE ARE NOT HIDING UNDER PIERS FROM PIRATES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BALLOONATICS, page="3",
            setting="the nephews' games keep scattering the leaves he has raked",
            balloons=(
                QuoteBalloon("Donald", "I WISH KIDS COULD MAKE UP GAMES AT CLEANING LAWNS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_MARINER_THE, page="6",
            setting="Gyro is wanted to invent a fish catcher at sea",
            balloons=(
                QuoteBalloon("Gyro", "I CAN'T! I CAN'T, DONALD! I'M TOO SICK TO INVENT ANYTHING!"),
                QuoteBalloon("Donald", "WELL, INVENT A CURE FOR YOURSELF!"),
                QuoteBalloon("Gyro", "I'M TOO SICK EVEN FOR THAT, DONALD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_MARINER_THE, page="6",
            setting="told to send a message to Uncle Scrooge",
            balloons=(
                QuoteBalloon("other:the radio man", "I CAN'T SEND MESSAGES, CAPTAIN! THE ONLY RADIO SIGNAL I KNOW IS S.O.S.!"),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_WIN, page="1",
            setting="she has met Gyro on his way to go fishing",
            balloons=(
                QuoteBalloon("other:a lady", "LAND SAKES! AN INVENTIVE GENIUS LIKE YOU WASTING HIS TIME FISHING — IT'S SCANDALOUS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BONGO_ON_THE_CONGO, page="1",
            setting="he is chasing Donald, to make him his heir",
            balloons=(
                QuoteBalloon("Scrooge", "THERE'S REALLY NO WORK TO BEING A TYCOON! THE DUTIES ARE FUN ALL THE TIME! DONALD, DO YOU HEAR ME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_HOUNDER, page="3",
            setting="he is one",
            balloons=(
                QuoteBalloon("Donald", "AH, ME! I SUPPOSE THE WORLD WILL NEVER LOVE A DOGCATCHER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="1",
            setting="he has called them in to tell them to work hard and get rich",
            balloons=(
                QuoteBalloon("Scrooge", "NOW, DONALD AND GLADSTONE, I'VE TOLD YOU MANY TIMES THAT YOU SHOULD HAVE SOCKED AWAY A FAT FORTUNE AT YOUR AGE! AND WHAT HAVE YOU GOT?"),
                QuoteBalloon("Donald", "I'VE GOT THREE WEEKS COMING ON MY JOBLESS PAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="3",
            setting="he has a pass to a television quiz, with a tour of Alaska for a prize",
            balloons=(
                QuoteBalloon("Gladstone", "PHOOEY! I WON'T EVEN TRY! ANSWERING QUESTIONS IS A FORM OF WORK — AND I NEVER WORK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="3",
            setting="asked on a television quiz whether he found gold in Alaska",
            balloons=(
                QuoteBalloon("Scrooge", "TONS OF IT! AND I WORKED TO FIND IT! I WORKED SIX MONTHS EVERY DAY AND SIX MONTHS EVERY NIGHT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="10",
            setting="he has three days to find the biggest gold nugget",
            balloons=(
                QuoteBalloon("Gladstone", "I'M NOT GOING PROSPECTING TILL SOME HOUR WHEN THE SUNSHINE IS SINGING LOVESONGS TO THE BUTTERCUPS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="12",
            setting="he is digging for gold in Alaska",
            balloons=(
                QuoteBalloon("Scrooge", "PULL THOSE WOLVES OFF MY BACK SO I CAN DIG! TIME IS GETTING SHORT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CANDY_KID_THE, page="3",
            setting="he has passed an aptitude test",
            balloons=(
                QuoteBalloon("Donald", "WHAT JOB DO I GET, SIR?"),
                QuoteBalloon("other:Mr. Stumble", "JOB, MY DEAR DUCK — YOU WILL GET A POSITION!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPICY_TALE_A, page="1",
            setting="he is about to have a cup of tea, and then go on counting",
            balloons=(
                QuoteBalloon("Scrooge", "AFTER SIXTEEN HOURS OF COUNTING MONEY, I'M BEAT! WE BILLIONAIRES SURE HAVE A HARD LIFE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SPICY_TALE_A, page="4",
            setting="Donald has volunteered for a job, and found out why nobody else did",
            balloons=(
                QuoteBalloon("Scrooge", "YOU'RE STUCK WITH THE JOB! MAKE YOURSELF LAST AT LEAST ONE PAYDAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STALWART_RANGER, page="1",
            setting="some beatniks want to be forest rangers",
            balloons=(
                QuoteBalloon("other:the chief ranger", "WHAT'S THE HARDEST WORK YOU GUYS EVER DID?"),
                QuoteBalloon("other:the old beatnik", "I SAT THROUGH THREE WHOLE MOVIES ONCE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ODDBALL_ODYSSEY, page="1",
            setting="Uncle Scrooge wants them to sail to Italy with him",
            balloons=(
                QuoteBalloon("Donald", "WE'D RATHER FISH, UNCLE SCROOGE!"),
                QuoteBalloon("Scrooge", "THIS TREASURE IS THE LOOT THAT ULYSSES TOOK WITH HIM FROM THE RUINS OF TROY!"),
                QuoteBalloon("Donald", "NOW WE'RE SURE WE'D RATHER FISH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.POSTHASTY_POSTMAN, page="1",
            setting="he has just been made a postman",
            balloons=(
                QuoteBalloon("Gyro", "NOT DOGS, RAIN, MUD, BOOGERMEN, NOR DARK OF NIGHT CAN KEEP ME FROM MY APPOINTED ROUNDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUS_SEEKER_THE, page="13",
            setting="the Beagle Boys want better pay",
            balloons=(
                QuoteBalloon("The Beagle Boys", "WE'RE UNION PIRATES! WE DEMAND THE UNION SCALE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.JINXED_JALOPY_RACE_THE, page="6",
            setting="the man who gave him a flat tire is up before him",
            balloons=(
                QuoteBalloon("other:the justice of the peace", "NEVER, NEVER HAVE I SO MUCH ENJOYED BEING A JUDGE BEFORE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="5",
            setting="he and his partner need some real relics",
            balloons=(
                QuoteBalloon("other:Foulcrook", "THAT MEANS WE MAY HAVE TO DIG WITH OUR OWN LILY-WHITE HANDS, SLYVIPER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="15",
            setting="stuck at the bottom of a well",
            balloons=(
                QuoteBalloon("Scrooge", "OH, ME! I SHOULD HAVE STAYED IN THE BANKING BUSINESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="15",
            setting="watching a workman with four arms",
            balloons=(
                QuoteBalloon("Scrooge", "IMAGINE A SHOP STEWARD LETTING A WORKMAN USE FOUR WRENCHES AT ONCE!"),
            ),
        ),
    ),
    QuoteTheme.DONALD: (
        QuoteEntry(
            title=Titles.RABBITS_FOOT_THE, page="8",
            setting="he has laughed at the nephews' lucky rabbit's foot, and now he wants to borrow it",
            balloons=(
                QuoteBalloon("Donald", "BAH! RANK SUPERSTITION! GIMME THAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LIFEGUARD_DAZE, page="1",
            setting="he is a lifeguard with nobody to guard",
            balloons=(
                QuoteBalloon("Donald", "NO PRETTY GIRLS AROUND, NO CHANCE FOR A GUY TO SHOW OFF — DOGGONE SUCH A LIFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LIMBER_W_GUEST_RANCH_THE, page="10",
            setting="he leads the nephews proudly to the wrong ranch",
            balloons=(
                QuoteBalloon("Donald", "THERE Y'ARE, BOYS — THE LIMBER W! Y'SEE, IF IT HADN'T BEEN FOR MY SENSE OF DIRECTION, WE'D NEVER HAVE FOUND OUR WAY BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIGHTY_TRAPPER_THE, page="1",
            setting="he boasts of his days as a trapper, and the nephews point out that armadillos have no hair",
            balloons=(
                QuoteBalloon("Donald", "ONE OF MY BEST WINTERS, THO', WAS IN TEXAS, TRAPPIN' CURLY-HAIRED ARMADILLOS —"),
                QuoteBalloon("Donald", "CERTAINLY THEY DON'T! NOT ANYMORE — I TRAPPED ALL THE HAIRY ONES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCK_AND_THE_MUMMYS_RING, page="7",
            setting="in the dark of the museum's mummy room, a moment before a mummy moves",
            balloons=(
                QuoteBalloon("Donald", "WHY CAN'T YOU BE LIKE ME? I'M NOT SCARED OF ANYTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TOO_MANY_PETS, page="3",
            setting="he has just shouted at the nephews",
            balloons=(
                QuoteBalloon("Donald", "MAYBE I WAS TOO HARD — I'M A DEMON WHEN I'M MAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SALESMAN_DONALD, page="4",
            setting="at the door of a hermit who roars",
            balloons=(
                QuoteBalloon("Donald", "I'M NOT AFRAID OF ANYTHING I CAN'T SEE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAD_CHEMIST_THE, page="2",
            setting="a bump on the head has made him a great chemist",
            balloons=(
                QuoteBalloon("Donald", "WILL YOU CHILDREN STOP TALKING? I MUST HAVE QUIET IF I AM TO USE MY VAST MENTAL POWERS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAD_CHEMIST_THE, page="9",
            setting="he is alone in a rocket, on his way to the moon",
            balloons=(
                QuoteBalloon("Donald", "I DON'T KNOW WHAT I DID TO DESERVE THIS — I'VE ALWAYS BEEN A GOOD BOY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FARRAGUT_THE_FALCON, page="1",
            setting="he has just been sent one",
            balloons=(
                QuoteBalloon("Donald", "THAT'S TO KEEP THE SUN OUT OF HIS EYES! I KNOW ALL ABOUT FALCONS — I SAW ONE IN A MOVIE ONCE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PURLOINED_PUTTY_THE, page="2",
            setting="to Neighbor Jones",
            balloons=(
                QuoteBalloon("Donald", "I DON'T GET MAD OFTEN, BUT I FEEL A SPELL COMIN' ON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HIGH_WIRE_DAREDEVILS, page="7",
            setting="he is learning to walk a tightrope",
            balloons=(
                QuoteBalloon("Donald", "I NEVER GIVE UP! I'LL LEARN HOW, EVEN IF IT TAKES A COUPLE OF HOURS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FROZEN_GOLD, page="1",
            setting="the nephews want him to swap the house for an airplane",
            balloons=(
                QuoteBalloon("Donald", "WHY, NOBODY BUT A FOOL WOULD MAKE A TRADE LIKE THAT!"),
                QuoteBalloon("Donald", "WONDER HOW FAST THAT PLANE CAN FLY?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FROZEN_GOLD, page="12",
            setting="he is alone in the snow, and can see nothing he knows",
            balloons=(
                QuoteBalloon("Donald", "WELL, ANYWAY, I'M NOT LOST! I KNOW I'M STILL SOMEWHERE IN ALASKA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LONG_RACE_TO_PUMPKINBURG_THE, page="4",
            setting="he is racing the nephews on ice, and has found a short cut",
            balloons=(
                QuoteBalloon("Donald", "AS LONG AS MY SKATES DON'T TOUCH GROUND, I WON'T BE BREAKING THE RULES — MUCH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PECKING_ORDER, page="6",
            setting="he is waiting inside a log to photograph a woodpecker",
            balloons=(
                QuoteBalloon("Donald", "I'LL HAVE TO BE PATIENT TILL HE COMES AROUND IN FRONT! AND I HATE TO BE PATIENT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TAMING_THE_RAPIDS, page="1",
            setting="the nephews have fallen onto a ledge, and say they can climb back by themselves",
            balloons=(
                QuoteBalloon("Donald", "STAY WHERE YOU ARE! IF I SAVE YOU, I'LL BE A HERO! SO I'M GOING TO SAVE YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SILENT_NIGHT, page="3",
            setting="his carol singing has just been answered with a lawn sprinkler",
            balloons=(
                QuoteBalloon("Donald", "FAR FROM IT! I'M MORE DETERMINED THAN EVER TO FORCE CHEER ONTO THE WORLD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_TAMES_HIS_TEMPER, page="1",
            setting="Daisy says he should correct his worst fault",
            balloons=(
                QuoteBalloon("Donald", "WHADDYA MEAN — MY WORST FAULT? I HAVEN'T ANY FAULTS, WOMAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_TAMES_HIS_TEMPER, page="7",
            setting="he has sworn never to lose his temper again, and the nephews have found out",
            balloons=(
                QuoteBalloon("Donald", "THEY DON'T RESPECT ME ANYMORE! I'M HARMLESS NOW, AND THEY KNOW IT! ...... SOB! SOB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_MONSTER_KITE, page="2",
            setting="the nephews have trampled his cabbage plants",
            balloons=(
                QuoteBalloon("Donald", "TO GET MAD, OR NOT GET MAD — THAT IS THE QUESTION!"),
                QuoteBalloon("Donald", "IT IS NO LONGER A QUESTION!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="9",
            setting="one nephew to another, on the houseboat",
            balloons=(
                QuoteBalloon("nephews", "UNCA' DONALD LEARNS THE HARD WAY, BUT WHAT HE LEARNS IS LEARNED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="15",
            setting="the sea serpent turns out to be rubber",
            balloons=(
                QuoteBalloon("Donald", "I KNEW ALL THE TIME THERE WAS NO SUCH FISH IN THE WHOLE ANIMAL KINGDOM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BICEPS_BLUES, page="8",
            setting="Daisy thinks he has moved a piano",
            balloons=(
                QuoteBalloon("Donald", "STOP, DAISY! DON'T ASK ME TO SEIZE YOU IN MY ARMS — I'M AFRAID I MIGHT CRUSH YOU LIKE AN EGG!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BICEPS_BLUES, page="8",
            setting="out walking with Daisy",
            balloons=(
                QuoteBalloon("Donald", "PEOPLE WOULD NEVER GUESS THAT I AM STRONGER THAN A POWERHOUSE! THEY NOTICE ME ONLY BECAUSE I AM HANDSOME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="14",
            setting="at the palace, waiting to hear what the Maharajah wants of them",
            balloons=(
                QuoteBalloon("nephews", "HIGH ADVENTURE, UNCA' DONALD! CAN'T YOU FEEL A TINGLE ALONG YOUR SPINE?"),
                QuoteBalloon("Donald", "YEAH! THE SAME KIND OF TINGLE THAT COMES JUST BEFORE MY HAIR STANDS ON END!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="20",
            setting="captured, and about to be dinner",
            balloons=(
                QuoteBalloon("Donald", "YOU WIN! BUT PLEASE COOK ME WITH LOTS OF SAGE! I LIKE SAGE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FIREMAN_DONALD, page="9",
            setting="the volunteer fireman has put out a fire of twigs",
            balloons=(
                QuoteBalloon("Donald", "IT'S OUT! WHO KNOWS? I MAY HAVE SAVED A THOUSAND LIVES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DARKEST_AFRICA, page="3",
            setting="hired to outwit every butterfly collector in the world",
            balloons=(
                QuoteBalloon("Donald", "I ADMIT I'M GOOD! BUT WHAT IF THEY OUTWIT ME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="3",
            setting="asked to spend the night in a haunted castle",
            balloons=(
                QuoteBalloon("Donald", "SO HAVE I! I MEAN I'M AFRAID THE DRAFTY AIR OF THAT OLD CASTLE WILL BE BAD FOR MY ASTHMA! I'D BETTER STAY HOME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="10",
            setting="both have got out of the castle rather fast",
            balloons=(
                QuoteBalloon("Donald", "I SEE WHERE OPEN AIR WILL DO MY ASTHMA GOOD!"),
                QuoteBalloon("Scrooge", "I AM! I FOUND THAT I HAVE ASTHMA, TOO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="32",
            setting="the nephews have cracked the case",
            balloons=(
                QuoteBalloon("other:Diamond Dick", "YES! COISES! IT TOOK ME SIX MONTHS TO FIND THAT MOLE HOLE, AND YOU KIDS FOUND IT IN SIX MINUTES!"),
                QuoteBalloon("Donald", "I WASN'T AROUND — THAT'S WHAT TOOK THEM SO LONG!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_RACE_TO_THE_MOON, page="8",
            setting="fighting a moon man who splits into many",
            balloons=(
                QuoteBalloon("Donald", "I HAVE TO GIVE UP! THAT GUY FINALLY OUTNUMBERED ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONE_RETURNS, page="3",
            setting="he is about to rob the nephews' piggy bank",
            balloons=(
                QuoteBalloon("Donald", "I SHOULD BE ASHAMED OF MYSELF, BUT THIS IS NO TIME FOR SCRUPLES!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="1",
            setting="Donald means to be a deputy",
            balloons=(
                QuoteBalloon("nephews", "YOU ARE! WHAT DO YOU KNOW ABOUT CAPTURING RUSTLERS?"),
                QuoteBalloon("Donald", "PLENTY! I'VE SEEN ENOUGH WESTERN MOVIES TO KNOW ALL THE ANGLES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="6",
            setting="the deputy on his favorite Western",
            balloons=(
                QuoteBalloon("Donald", "I BEGIN TO SMELL A PLOT! THERE WAS A MIX-UP LIKE THIS IN THE PICTURE \"FAGIN'S FANGS\"! HORACE MUSTANG JAILED HUNDREDS OF INNOCENT MEN BEFORE HE DISCOVERED THAT THE LEADER OF THE RUSTLERS WAS HIS KINDLY OLD GRANDMOTHER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="32",
            setting="the nephews did nearly all of it",
            balloons=(
                QuoteBalloon("Donald", "A JOB WELL DONE! IN A SINGLE DAY DEPUTY DUCK ROUNDS UP THE RUSTLER GANG! NOT EVEN TRIGGER TRUESHOT COULD DO BETTER! .... OF COURSE, I HAD A LITTLE HELP FROM MY NEPHEWS! COFF! COFF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LINKS_HIJINKS, page="1",
            setting="on the first tee",
            balloons=(
                QuoteBalloon("Donald", "I'M GOING TO BREAK 200 ON THIS COURSE TODAY, OR BREAK AN ARM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PLENTY_OF_PETS, page="1",
            setting="a policeman has come to the door, to warn him about a burglar",
            balloons=(
                QuoteBalloon("Donald", "I DEMAND A JURY TRIAL! I ALSO DEMAND A GOOD LAWYER! I HAVEN'T DONE ANYTHING, ANYWAY! SO WHAT ARE YOU GOING TO ARREST ME FOR?"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="28",
            setting="a witch doctor is about to shrink him",
            balloons=(
                QuoteBalloon("Donald", "THE MOON WILL BE AT THE ZENITH IN A FEW MINUTES! THEN I'LL BE SHRUNK TO A SIZE TO FIT MY BRAIN!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_LOVE_LETTERS, page="2",
            setting="rereading his love letters to Daisy",
            balloons=(
                QuoteBalloon("Donald", "GREAT GROANING GUZZARDS! DID I WRITE THAT KIND OF STUFF? I MUST HAVE BEEN OUT OF MY HEAD!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="6",
            setting="flying to India on Scrooge's orders",
            balloons=(
                QuoteBalloon("Donald", "IF I WERE GOING ANY FASTER, I'D MEET MYSELF COMING BACK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.DANGEROUS_DISGUISE, page="21",
            setting="his plan to trap a spy is working",
            balloons=(
                QuoteBalloon("Donald", "I'VE NEVER BEEN THIS LUCKY BEFORE IN MY LIFE! SOMETHING MUST BE WRONG!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.NO_SUCH_VARMINT, page="3",
            setting="the nephews want an uncle they can be proud of",
            balloons=(
                QuoteBalloon("Donald", "I ADMIT I HAVEN'T BEEN A SUCCESS AT ANYTHING — BUT THAT'S ALL OVER NOW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_OLD_CALIFORNIA, page="14",
            setting="he has just roped a charging bull",
            balloons=(
                QuoteBalloon("Donald", "GOTCHA, BULLIE BOY! I AIN'T SEEN A THOUSAND WESTERN MOVIES FOR NOTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTLY_RIVALS, page="1",
            setting="Daisy's drama club wants him for a play",
            balloons=(
                QuoteBalloon("Donald", "AN ACTOR! I'VE ALWAYS KNOWN I WAS BORN TO BE A HAMLET!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_LUCK, page="3",
            setting="he has locked himself in the broom closet for life",
            balloons=(
                QuoteBalloon("Donald", "GO AWAY AND LET ME ENJOY MY MISERY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_WING_SAVES_THE_DAY, page="3",
            setting="he is writing to Daisy",
            balloons=(
                QuoteBalloon("Donald", "HERE'S A LITTLE POEM THAT WILL MAKE HER HEART FLUTTER LIKE A MONDAY WASH! ..... \"STARS HAVE EYES LIKE THINE —\"", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="11",
            setting="the museum guard is off to Labrador",
            balloons=(
                QuoteBalloon("Donald", "LET THE SOFTIES STUDY THEIR BUTTERFLIES AND TAT THEIR TATTING! I'LL TAKE THE SALT SPRAY IN MY TEETH AND THE HOWL OF THE GALE IN THE RIGGING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GILDED_MAN_THE, page="20",
            setting="El Dorado, the Gilded Man, has caught him with his mail sack",
            balloons=(
                QuoteBalloon("Donald", "UH — PARDON US! WE THOUGHT YOU WERE OUT OF TOWN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_WITH_ALL_THE_SCHEMINGS, page="2",
            setting="he has paid for all his presents and cards",
            balloons=(
                QuoteBalloon("Donald", "AND, AS USUAL, I FINISH ON CHRISTMAS DAY FLAT-BUSTED BROKE, WITHOUT A DIME!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.HAMMY_CAMEL_THE, page="2",
            setting="his nephews have given him a camel for Christmas",
            balloons=(
                QuoteBalloon("Donald", "WHAT DID I EVER DO TO DESERVE SUCH A GRAND GIFT? I'LL HAVE TO BE CAREFUL AFTER THIS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FIX_UP_MIX_UP, page="1",
            setting="Donald has opened a fix-it shop",
            balloons=(
                QuoteBalloon("nephews", "WHEN DID YOU LEARN HOW TO FIX THINGS?"),
                QuoteBalloon("Donald", "YESTERDAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="5",
            setting="he has to spy on a ship's crew, for saying that they might be pirates",
            balloons=(
                QuoteBalloon("Donald", "I WOULD OPEN MY BIG MOUTH AND GET A JOB STUCK IN IT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.RAFFLE_REVERSAL, page="1",
            setting="the nephews tell him that he has no use for the prize, an old chair",
            balloons=(
                QuoteBalloon("Donald", "I KNOW! BUT IT'D MAKE ME FEEL SO GOOD TO WIN IT — TO WIN ANYTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FLOUR_FOLLIES, page="2",
            setting="Donald is to show the world how easy Scrooge's new flour is to use",
            balloons=(
                QuoteBalloon("Scrooge", "DIRECTIONS ARE PRINTED RIGHT HERE ON THE BOX! IF YOU CAN READ THEM AND UNDERSTAND THEM, THEN ANYBODY CAN! GET IT?"),
                QuoteBalloon("Donald", "I THINK I'VE JUST BEEN INSULTED, BUT I DON'T CARE — AS LONG AS I'VE GOT A JOB!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.PRICE_OF_FAME_THE, page="4",
            setting="trying for a high note",
            balloons=(
                QuoteBalloon("Donald", "THE SOUND CRACKED THE MIRROR! — BROTHER! THAT'S QUALITY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.PRICE_OF_FAME_THE, page="6",
            setting="back from an audition",
            balloons=(
                QuoteBalloon("Donald", "THE TV GUYS SAID THE PUBLIC IS TOO IGNORANT TO APPRECIATE MY SINGING, SO I'M GOING TO BE A MUSICIAN INSTEAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAVELLING_TRUANTS, page="10",
            setting="he and the nephews are lost",
            balloons=(
                QuoteBalloon("Donald", "TO TELL THE TRUTH, I PLAYED HOOKY FROM SCHOOL SO MANY TIMES WHEN I WAS A KID, I'M A LITTLE WEAK ON GEOGRAPHY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_RESOLUTIONS, page="6",
            setting="he is about to change his New Year's resolution in secret",
            balloons=(
                QuoteBalloon("Donald", "THIS ISN'T EXACTLY HONEST, BUT IT'S BETTER THAN GOING TO A HOSPITAL WITH DYSPEPSIA!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.ICE_TAXIS_THE, page="10",
            setting="chased by a crowd of angry fishermen",
            balloons=(
                QuoteBalloon("Donald", "I'M OUTNUMBERED IN MEN, FISH, AND FURY! HERE'S WHERE THIS DUCK TURNS CHICKEN!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.OLYMPIC_HOPEFUL_THE, page="2",
            setting="the nephews doubt that he is an athlete",
            balloons=(
                QuoteBalloon("Donald", "AND DON'T BE TOO SURE THAT I'M NOT AN ATHLETE! I FINISHED FOURTH IN THE SACK RACE AT KINDERGARTEN THREE YEARS RUNNING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CAMPING_CONFUSION, page="7",
            setting="he set out to find the nephews, and they found him",
            balloons=(
                QuoteBalloon("Donald", "SOMETIMES I FEEL DOWNRIGHT UNNECESSARY AROUND HERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_CROWN_OF_GENGHIS_KHAN_THE, page="7",
            setting="asked to climb a mountain after the Abominable Snowman",
            balloons=(
                QuoteBalloon("Donald", "WE'RE LEVEL GROUND COWARDS, NOT MOUNTAIN GOATS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RUNAWAY_TRAIN_THE, page="2",
            setting="he is watching a crime show on television",
            balloons=(
                QuoteBalloon("Donald", "WHY CAN'T YOU SIT AND IMPROVE YOUR MINDS, LIKE I'M DOING?"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUES_OF_LIMITATIONS, page="9",
            setting="his good deed has made the mayor angry",
            balloons=(
                QuoteBalloon("Donald", "I FEEL VERY MUCH MISUNDERSTOOD!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="1",
            setting="on what Donald does with his money",
            balloons=(
                QuoteBalloon("Scrooge", "I'M ASHAMED OF YOU, DONALD! YOU ARE A WASTREL AND A SPENDTHRIFT!"),
                QuoteBalloon("Donald", "I KNOW, BUT IT'S THE ONLY WAY I CAN GET SODAS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FEARSOME_FLOWERS, page="2",
            setting="he could not name five flowers",
            balloons=(
                QuoteBalloon("Donald", "ALL OF A SUDDEN I FEEL SO IGNORANT I HURT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, page="4",
            setting="Scrooge must not make any more money tonight",
            balloons=(
                QuoteBalloon("Donald", "CONFIDE IN ME! I KNOW ALL THE WAYS OF NOT MAKING MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FORBIDDEN_VALLEY, page="1",
            setting="he bumps into his nephew, with his head in the newspaper",
            balloons=(
                QuoteBalloon("Donald", "HEY! WHY DON'T YOU LOOK WHERE I'M GOING?"),
            ),
        ),
        QuoteEntry(
            title=Titles.HALF_BAKED_BAKER_THE, page="5",
            setting="his nephews ask if the hot biscuits are ready",
            balloons=(
                QuoteBalloon("Donald", "I'M NOT ANSWERING ANY QUESTIONS WITHOUT FIRST CONSULTING MY LAWYER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LITTLEST_CHICKEN_THIEF_THE, page="6",
            setting="he is going to hypnotize a coyote",
            balloons=(
                QuoteBalloon("Donald", "I KNOW ALL ABOUT HYPNOSIS! I SAW IT DONE ON T.V. ONE TIME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_ROASTED_CHRISTMAS_TURKEY, page="5",
            setting="he has mixed an explosive out of a chemistry set",
            balloons=(
                QuoteBalloon("Donald", "I MUST REPORT THIS INVENTION TO THE ARMY! NO DUCK CAN BE TRUSTED WITH SUCH A POWERFUL EXPLOSIVE — NOT EVEN I!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PRIZE_OF_PIZARRO_THE, page="14",
            setting="he looks over an old Inca mine",
            balloons=(
                QuoteBalloon("Scrooge", "JUST AS I SUSPECTED! THE GOLD IS IN SAND FISSURES LACED THROUGH THIS VERTICAL STRATIFICATION!"),
                QuoteBalloon("Donald", "I WOULDN'T KNOW! I LEFT MY DICTIONARY AT HOME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOVELORN_FIREMAN_THE, page="8",
            setting="Daisy wonders if he would save her from the flames",
            balloons=(
                QuoteBalloon("Donald", "I'D BATTLE THROUGH BLAZING BRIMSTONE TO SAVE YOU, DAISY! .... UH, OH!"),
                QuoteBalloon("Donald", "YOU HAVE AN OPEN WASTEBASKET HERE FILLED WITH INFLAMMABLE MATERIAL IN VIOLATION OF SECTION 23 OF THE DUCKBURG FIRE LAWS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS_THE, page="1",
            setting="Donald is asked what he has against the man next door",
            balloons=(
                QuoteBalloon("nephews", "WHY ARE YOU THROWING THOSE LEAVES INTO MR. PUPP'S YARD, UNCA DONALD?"),
                QuoteBalloon("Donald", "BECAUSE I LIKE TO SEE HOW VIOLENT HE CAN GET WHEN HE'S MAD, BOYS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS_THE, page="5",
            setting="he has spent the day trying to be good",
            balloons=(
                QuoteBalloon("Donald", "DOING BAD DEEDS GOT ME SHOT WITH A CANNON! DOING GOOD DEEDS NEARLY GOT ME DROWNED! I'M A LONE WOLF DUCK FROM NOW ON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WATCHFUL_PARENTS_THE, page="5",
            setting="Donald has just been pulled out of a river",
            balloons=(
                QuoteBalloon("nephews", "AND WE'RE TOO TIRED TO SWIM!"),
                QuoteBalloon("Donald", "LUCKY YOU KIDS HAVE ME WITH YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLAND_IN_THE_SKY, page="11",
            setting="he is told not to show fear",
            balloons=(
                QuoteBalloon("Donald", "I CAN LOOK BRAVE WITH MY FACE, BUT MY KNEES KNOCK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.UNDER_THE_POLAR_ICE, page="4",
            setting="he has ten sacks of potatoes to peel, and the nephews are off to the North Pole",
            balloons=(
                QuoteBalloon("Donald", "I WONDER WHAT'S WRONG WITH ME! DON'T I LIVE RIGHT?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTS_OF_THE_FLYING_SLEDS, page="3",
            setting="his nephews have been reading about the knights of the Round Table",
            balloons=(
                QuoteBalloon("Donald", "I'LL HAVE TO LOOK INTO THIS AND SEE IF IT'S THE SORT OF READING THAT IS GOOD FOR LITTLE BOYS!"),
                QuoteBalloon("Donald", "WOW! RUN ALONG AND PLAY, BOYS! I THINK I'M GOING TO LIKE THIS KNIGHTLY DERRING-DO, MYSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WANT_TO_BUY_AN_ISLAND, page="3",
            setting="he dreams at home in his chair",
            balloons=(
                QuoteBalloon("Donald", "I'M TIRED OF CITIES AND NOISES AND PEOPLE AND GARDENS! I WISH I LIVED ON AN ISLAND!", THOUGHT),
                QuoteBalloon("Donald", "I'D HAVE NO LAWN TO MOW, NO GAS BILLS TO PAY —", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.WANT_TO_BUY_AN_ISLAND, page="4",
            setting="he has bought an island that he has never seen",
            balloons=(
                QuoteBalloon("Donald", "NOW, LOOK HERE, SQUARES! NOBODY CAN GO WRONG BUYING AN ISLAND FOR TEN DOLLARS — NOT EVEN IF IT'S INFESTED WITH CANNIBALS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_LOCH, page="7",
            setting="he ran from the sea serpent he had come to photograph",
            balloons=(
                QuoteBalloon("Donald", "I'M SORRY, BOYS! I MADE A MISTAKE ABOUT MY BRAVERY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_LOCH, page="8",
            setting="the nephews have bought him a haggis",
            balloons=(
                QuoteBalloon("Donald", "IS THIS SOMETHING I'M SUPPOSED TO EAT, OR JUST VIEW FROM A DISTANCE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKS_TO_RICHES, page="3",
            setting="he is hunting for gems in the desert",
            balloons=(
                QuoteBalloon("Donald", "TO A GREENHORN, THAT ROCK WOULD LOOK LIKE ANY OTHER ROCK, BUT TO MY TRAINED EYE, IT REVEALS ITS HIDDEN SPLENDOR!", THOUGHT),
                QuoteBalloon("Donald", "I WENT TO NIGHT SCHOOL TWO NIGHTS TO LEARN ALL ABOUT ROCKS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BALLOONATICS, page="10",
            setting="the balloon that Donald was riding in has burst",
            balloons=(
                QuoteBalloon("nephews", "ARE YOU HURT, UNCA DONALD?"),
                QuoteBalloon("Donald", "YES! ... TO THE BOTTOM OF MY SOUL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MISSILE_FIZZLE, page="2",
            setting="he thinks there is a spy at the missile base",
            balloons=(
                QuoteBalloon("Donald", "THE GENERAL IS ONE OF THE SEVEN HUNDRED MEN ON THE BASE I THINK COULD BE THE SPY!"),
                QuoteBalloon("Huey", "HOW MANY MEN WORK ON THE BASE, UNCA DONALD?"),
                QuoteBalloon("Donald", "SEVEN HUNDRED AND TWO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SITTING_HIGH, page="2",
            setting="why he will never be famous",
            balloons=(
                QuoteBalloon("Donald", "BECAUSE OF NATURE, BOYS! SOME PEOPLE ARE JUST BORN TO BE NOBODIES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYTHTIC_MYSTERY, page="8",
            setting="a damsel of Valhalla has called him a handsome duck",
            balloons=(
                QuoteBalloon("Donald", "AW, I'M NOT REALLY HANDSOME! I JUST LOOK THAT WAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MR_PRIVATE_EYE, page="2",
            setting="asked to solve a crime before it happens",
            balloons=(
                QuoteBalloon("Donald", "I'M FAST — BUT I DON'T KNOW IF I'M THAT FAST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BOAT_BUSTER, page="5",
            setting="the map has blown into his face",
            balloons=(
                QuoteBalloon("Donald", "THEY SHOULD PRINT MAPS ON GLASS SO A GUY COULD SEE THROUGH THEM!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_CENT_VALENTINE, page="6",
            setting="Donald has just been drawn into a race with a stranger",
            balloons=(
                QuoteBalloon("Huey", "UNCA DONALD GOES THROUGH LIFE WITH A CHIP ON HIS SHOULDER!"),
                QuoteBalloon("Louie", "SOMEDAY HE'LL GET HIS BLOCK KNOCKED OFF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.JUNGLE_BUNGLE, page="1",
            setting="with a bow and arrow",
            balloons=(
                QuoteBalloon("Donald", "WILLIAM TELL AND ROBIN HOOD WERE JUST LUCKY THAT THEY DIDN'T HAVE ME TO BEAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WAY_OUT_YONDER, page="1",
            setting="looking for something to sell",
            balloons=(
                QuoteBalloon("Dewey", "WE'VE TRIED THESE WILD WEST FORTUNE HUNTS BEFORE, UNCA DONALD, AND HAVEN'T MADE A PROFIT YET!"),
                QuoteBalloon("Donald", "THAT'S BECAUSE WE NEVER GOT FAR ENOUGH INTO THE WILDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WAY_OUT_YONDER, page="7",
            setting="after a bad fall in a motorbike race",
            balloons=(
                QuoteBalloon("Donald", "I'VE GOT THIS RACE WON! I CAN FEEL VICTORY IN EVERY BONE I HAVE LEFT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="11",
            setting="at the edge of a dark, deep well",
            balloons=(
                QuoteBalloon("Donald", "UNCLE SCROOGE, YOU, AS DISCOVERER OF THIS CITY, SHALL HAVE THE HONOR OF DIVING FIRST!"),
                QuoteBalloon("Scrooge", "I'LL BE UNSELFISH, DONALD, YOU GO FIRST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="16",
            setting="about to be melted down",
            balloons=(
                QuoteBalloon("Donald", "WE'RE NOT SCRAP IRON! WE'RE ONLY BUNDLES OF FUSS AND FEATHERS!"),
            ),
        ),
    ),
    QuoteTheme.WORLD: (
        QuoteEntry(
            title=Titles.GOOD_DEEDS, page="1",
            setting="the nephews ask why he is throwing old cans into Neighbor Jones's yard",
            balloons=(
                QuoteBalloon("Donald", "BECAUSE I LOVE TO HEAR HIM RAVE WHEN HE THROWS THEM BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS, page="1",
            setting="on Neighbor Jones",
            balloons=(
                QuoteBalloon("Huey", "WHY NOT DO HIM FAVORS INSTEAD OF HURTS?"),
                QuoteBalloon("Donald", "WHY DON'T YOU ASK ME TO GROW WINGS?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_NEIGHBORS, page="8",
            setting="Donald and Neighbor Jones, in the middle of a battle",
            balloons=(
                QuoteBalloon("Donald", "NICE LEAKY ROOF YAH GOT THERE, JONESIE, OL' SNAKE!"),
                QuoteBalloon("Neighbor Jones", "NO LEAKIER THAN YOURS, DUCKIE, OL' LOUSE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PURLOINED_PUTTY_THE, page="1",
            setting="Neighbor Jones has a can of putty that both of them claim",
            balloons=(
                QuoteBalloon("Donald", "THAT JONES GUY! WHY DOESN'T HE RETURN THINGS WHEN HE BORROWS 'EM?"),
                QuoteBalloon("Dewey", "THAT'S WHAT MR. JONES SAID ABOUT YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_SWAMP, page="4",
            setting="to a thief who has emptied his camp and left no tracks",
            balloons=(
                QuoteBalloon("Donald", "COME OUT, WHEREVER YOU ARE, AND STEAL LIKE A MAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WEBFOOTED_WRANGLER, page="2",
            setting="Donald picks a horse at his cousin's ranch",
            balloons=(
                QuoteBalloon("Donald", "I LIKE TO TAKE TOUGH PONIES AND BREAK THEIR SPIRITS!"),
                QuoteBalloon("other:Cousin Coot", "OL' RATTLESNAKE, THERE, LIKES TO TAKE TOUGH COWPUNCHERS AN' BREAK THEIR BONES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_BEST_CHRISTMAS, page="5",
            setting="he is frozen stiff on Christmas Eve",
            balloons=(
                QuoteBalloon("Donald", "IF ANYBODY IS HAVING A WORSE CHRISTMAS THAN I AM, I'D LIKE TO SEE THE COLOR OF THEIR HAIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_TAMES_HIS_TEMPER, page="1",
            setting="Daisy, whom Donald has called a wildcat",
            balloons=(
                QuoteBalloon("Daisy", "I'M A WILDCAT, AM I? TAKE THAT! .. AND THAT! .. HOW DARE YOU SUGGEST THAT I LOSE MY TEMPER!!!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PEACEFUL_HILLS_THE, page="2",
            setting="up a tree, with a bear below",
            balloons=(
                QuoteBalloon("Donald", "WHAT A CHOICE! JUMP AND BREAK A LEG, OR STAY UP HERE AND HAVE IT CHEWED OFF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOLCANO_VALLEY, page="30",
            setting="he stopped a volcano, and buried the country in popcorn",
            balloons=(
                QuoteBalloon("Donald", "ONE MINUTE I'M A NATIONAL HERO, THE NEXT I'M A NATIONAL MENACE AGAIN! I'LL NEVER GET OUT OF VOLCANOVIA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_MINES_HIS_OWN_BUSINESS, page="9",
            setting="the Army is firing a rocket at the spot he is standing on",
            balloons=(
                QuoteBalloon("Donald", "A V-2 COMING FOR THIS TARGET! OF ALL THE SILLY THINGS! NO WONDER TAXES ARE SO HIGH!"),
                QuoteBalloon("Donald", "WHAT AM I ARGUING ABOUT? FEET, DO YOUR STUFF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERRIBLE_TURKEY_THE, page="1",
            setting="outside a butcher's shop, before Thanksgiving",
            balloons=(
                QuoteBalloon("Donald", "WHAT! SEVENTY CENTS A POUND FOR TURKEY! I WOULDN'T PAY THAT MUCH FOR DIAMONDS!"),
                QuoteBalloon("Donald", "THE IDEA OF CHARGING SUCH PRICES! WHY DON'T BUTCHERS CARRY A BLACKJACK AND BE DONE WITH IT?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.WINTERTIME_WAGER, page="2",
            setting="Christmas Day, and it is freezing out",
            balloons=(
                QuoteBalloon("Donald", "BRRR! THERE AREN'T ENOUGH WILD HORSES IN THE WORLD TO DRAG ME OUT OF THIS COZY CHAIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="14",
            setting="asked what he has learned about the ghost",
            balloons=(
                QuoteBalloon("Donald", "YES! THAT HE HAS THE SOLIDEST FOOT I'VE EVER BEEN KICKED WITH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_WORST_NIGHTMARE, page="9",
            setting="hiding from Daisy and her needlework club, he has fallen in a shark pool",
            balloons=(
                QuoteBalloon("Donald", "I'M TRAPPED! I EITHER HAVE TO GIVE THAT TALK ON CROCHETING OR THROW MYSELF TO THE SHARKS!", THOUGHT),
                QuoteBalloon("Donald", "ONE SIDE, YOU HANKERING HERRINGS! I KNOW WHICH DEAL IS THE LEAST WORST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TUNNEL_VISION, page=None,
            setting="the nephews want to watch television",
            balloons=(
                QuoteBalloon("Donald", "FIGHT! SQUAWK! BEEF! GRIPE! LIFE IS JUST ONE BIG WAR AROUND HERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="7",
            setting="a boat race with Gladstone",
            balloons=(
                QuoteBalloon("Donald", "ANYTHING CAN HAPPEN TO US, BUT ONLY GOOD THINGS CAN HAPPEN TO HIM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="12",
            setting="Scrooge has given him the fare to Africa",
            balloons=(
                QuoteBalloon("Donald", "WELL, IF I DON'T EAT ON THE WAY, AND IF I DON'T MIND WALKING THE LAST TWO THOUSAND MILES, I GOT ENOUGH TO TAKE ME TO AFRICA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LUCK_OF_THE_NORTH, page="27",
            setting="Gladstone has taken the Viking gold",
            balloons=(
                QuoteBalloon("Donald", "OH, WHAT DID I EVER DO TO DESERVE THESE AWFUL BREAKS!"),
                QuoteBalloon("Gladstone", "YOU DREW A PHONY MAP! REMEMBER, COUSIN?"),
            ),
        ),
        QuoteEntry(
            title=Titles.WILD_ABOUT_FLOWERS, page="2",
            setting="introducing himself, as usual",
            balloons=(
                QuoteBalloon("Gladstone", "YESSIR! BESIDES BEING HANDSOME AND INTERESTING, I'M ALSO THE LUCKIEST GUY THAT EVER LIVED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WILD_ABOUT_FLOWERS, page="7",
            setting="a day in the country with Daisy and his cousin",
            balloons=(
                QuoteBalloon("Donald", "I'M ABOUT READY TO MOVE TO MARS! THIS WORLD ISN'T BIG ENOUGH FOR GLADSTONE AND ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PIXILATED_PARROT_THE, page="10",
            setting="a parrot is out at the end of a flagpole",
            balloons=(
                QuoteBalloon("Donald", "OUT THERE? MY STARS, MAN! THIS IS THE THIRTEENTH FLOOR!"),
                QuoteBalloon("Scrooge", "THIS IS NO TIME TO BE SUPERSTITIOUS! GET OUT THERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGIC_HOURGLASS_THE, page="26",
            setting="dying of thirst, they have run to a lake",
            balloons=(
                QuoteBalloon("nephews", "A LAKE OF DIAMONDS!"),
                QuoteBalloon("Donald", "NOTHING BUT OLD, HARD, DRY DIAMONDS!"),
                QuoteBalloon("Donald", "OF ALL THE DIRTY, PETRIFIED LUCK IN THE WORLD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.POOL_SHARKS, page="1",
            setting="in his vegetable garden",
            balloons=(
                QuoteBalloon("Donald", "DOGGONE SOW BUGS AND LEAF HOPPERS! I SPEND HALF MY TIME SPRAYING!", THOUGHT),
                QuoteBalloon("Donald", "AND THE OTHER HALF OF MY TIME SWATTING CABBAGE MOTHS!", THOUGHT),
                QuoteBalloon("Donald", "AND THE OTHER HALF OF MY TIME CUTTING WEEDS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_LUCK, page="2",
            setting="Gladstone has just found a watch",
            balloons=(
                QuoteBalloon("Donald", "YOUR BRAND OF LUCK WOULDN'T BE SO GOOD, IF MINE WASN'T SO BAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR, page="4",
            setting="he holds forty-nine tickets in a raffle, and Gladstone has one",
            balloons=(
                QuoteBalloon("Donald", "I'VE GOT TO DO SOMETHING TO WIN THAT TURKEY! FORTY-NINE-TO-ONE IS ONLY AN EVEN CHANCE AGAINST GLADSTONE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR, page="7",
            setting="Donald means to spoil Gladstone's ticket in a raffle",
            balloons=(
                QuoteBalloon("Louie", "SO WHAT? BEING DISHONEST AGAINST GLADSTONE IS ONLY SELF-DEFENSE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_TERRIBLE_SECRET, page="5",
            setting="they have followed Gladstone on a shopping trip",
            balloons=(
                QuoteBalloon("Louie", "OH, WHY ARE GUYS LIKE GLADSTONE EVER BORN?"),
                QuoteBalloon("Donald", "THEY MAKE THE REST OF US FEEL SO FUTILE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WORM_WEARY, page="2",
            setting="he hears that the best fishermen raise their own worms",
            balloons=(
                QuoteBalloon("Donald", "THE IDEA OF WORMS MASTERMINDING THE ART OF FISHING IS REPUGNANT, TO SAY THE LEAST!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="2",
            setting="the nephews are talking of rainbows",
            balloons=(
                QuoteBalloon("nephews", "IF YOU FOUND A POT OF GOLD AT THE END OF THE RAINBOW, UNCA DONALD, WHAT WOULD YOU DO WITH IT?"),
                QuoteBalloon("Donald", "I'D KEEL OVER FROM SURPRISE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BEE_BUMBLES, page="6",
            setting="the bees that stung him are for a Junior Woodchuck project",
            balloons=(
                QuoteBalloon("Donald", "I'M SO GLAD IT'S FOR SOMETHING IMPORTANT! IT MAKES MY STINGS FEEL SO MUCH BETTER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WISPY_WILLIE, page="9",
            setting="the nephews have made a pet of the horror he sent to scare them",
            balloons=(
                QuoteBalloon("Scrooge", "THE ONLY EXPLANATION IS THAT I WAS BORN A HUNDRED YEARS TOO LATE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="26",
            setting="they have climbed a mountain to light a fire, and brought no matches",
            balloons=(
                QuoteBalloon("Scrooge", "MAYBE WE COULD START A BLAZE BY RUBBING TWO STICKS TOGETHER!"),
                QuoteBalloon("Donald", "YOU COULD START ONE WITH MY BLOOD PRESSURE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHELTENHAMS_CHOICE, page="4",
            setting="the nephews' pet chipmunk has taken the keys, and it is starting to rain",
            balloons=(
                QuoteBalloon("Donald", "ALL THIS GOOD LUCK COMES FROM HAVING A MASCOT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DESCENT_INTERVAL_A, page="6",
            setting="three miles down in a diving globe, with a shark outside",
            balloons=(
                QuoteBalloon("Donald", "FOR SOME REASON, I SUDDENLY FEEL LIKE A WORM ON THE END OF A FISHING LINE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="3",
            setting="a big reward for an easy job",
            balloons=(
                QuoteBalloon("nephews", "WE DUCKS JUST CAN'T BE THAT LUCKY WITHOUT SOMETHING GOING WRONG!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DOGCATCHER_DUCK, page="1",
            setting="driving out of Duckburg, very fast",
            balloons=(
                QuoteBalloon("nephews", "DID YOU BREAK THE LAW OR SOMETHING?"),
                QuoteBalloon("Donald", "I DIDN'T BREAK ANY LAWS! DON'T GET ME WRONG! I WAS THE LAW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THREE_UN_DUCKS, page="7",
            setting="outside the nephews' snow fort",
            balloons=(
                QuoteBalloon("Donald", "I WONDER IF OTHER PEOPLE HAVE THIS MUCH TROUBLE GETTING THEIR KIDS INTO A BATHTUB?"),
            ),
        ),
        QuoteEntry(
            title=Titles.SMOKE_WRITER_IN_THE_SKY, page="10",
            setting="his smoke has covered the airport",
            balloons=(
                QuoteBalloon("Donald", "I FOUND THE WRENCH — BUT NOW I CAN'T FIND THE PLANE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_PEG_LEG_MINE_THE, page="9",
            setting="the pack rats still have his car key",
            balloons=(
                QuoteBalloon("Donald", "HOW DOES A PERSON GO ABOUT GETTING EVEN WITH A RAT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.DAY_DUCKBURG_GOT_DYED_THE, page="10",
            setting="first the water was red, and now it has no color at all",
            balloons=(
                QuoteBalloon("Donald", "LIFE IN DUCKBURG IS BECOMING TOO COMPLEX!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RED_APPLE_SAP, page="2",
            setting="Gladstone has a fine crop of apples, and he has one",
            balloons=(
                QuoteBalloon("Donald", "I'LL SAW UP MY APPLE TREE AND MAKE A BOAT OF IT AND SAIL AWAY TO MADAGASCAR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_RACE_AROUND_THE_WORLD, page="7",
            setting="in a rocket race against his lucky cousin",
            balloons=(
                QuoteBalloon("Donald", "GLADSTONE'S GOOD LUCK ISN'T HIS ONLY POWER! THE BAD LUCK HE CAUSES OTHERS IS EVEN MORE POWERFUL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DRAMATIC_DONALD, page="6",
            setting="Gladstone has won the part of the prince",
            balloons=(
                QuoteBalloon("Donald", "NEVER HAS THE THEATER SUNK SO LOW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STRANGE_SHIPWRECKS_THE, page="5",
            setting="his best detective has quit",
            balloons=(
                QuoteBalloon("Scrooge", "ALL RIGHT, BY THUNDER! I'M DESPERATE ENOUGH TO HIRE EVEN DONALD! THAT MYSTERY MUST BE SOLVED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRACKING_SANDY, page="2",
            setting="Uncle Scrooge will pay for a science hall, if they find a secret gold mine",
            balloons=(
                QuoteBalloon("Donald", "I KNEW THERE'D BE AN IMPOSSIBLE CATCH IN THIS DEAL SOMEWHERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_MOVER_THE, page="4",
            setting="he has a box of animals to move",
            balloons=(
                QuoteBalloon("Donald", "A BEAR! NATURALLY THERE'D BE A BEAR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.UNDER_THE_POLAR_ICE, page="2",
            setting="he has a punishment to work off for his lodge, and the nephews have tests to take for theirs",
            balloons=(
                QuoteBalloon("Donald", "THIS DUCK FAMILY BELONGS TO TOO MANY LODGES!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.BEAR_TAMER_THE, page="4",
            setting="Gladstone is looking for the bear repellent",
            balloons=(
                QuoteBalloon("Gyro", "HURRY WHILE MOST OF ME IS STILL OUTSIDE THE BEAR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.YOICKS_THE_FOX, page="2",
            setting="Uncle Scrooge is going to risk his neck on a horse",
            balloons=(
                QuoteBalloon("Donald", "WE CAN'T AFFORD TO LOSE OUR RICH UNCLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DOG_SITTER_THE, page="6",
            setting="he is out after dark, chasing a dog that he was meant to be minding",
            balloons=(
                QuoteBalloon("Donald", "THERE'S NO USE TRYING TO ESCAPE ME! I'M SO MAD I CAN SEE IN THE DARK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_LOCH, page="4",
            setting="he has dived with a camera, to look for a sea serpent",
            balloons=(
                QuoteBalloon("Donald", "THE LOCH IS SO FULL OF PHOTOGRAPHERS THERE'S NO ROOM FOR MONSTERS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_TROUBLE, page="1",
            setting="Daisy's club is meeting",
            balloons=(
                QuoteBalloon("Donald", "EVERY TIME THOSE WOMEN GET TOGETHER THEY DREAM UP SOME WACKY BUSINESS FOR DUCKBURG'S MEN TO DO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_MARINER_THE, page="7",
            setting="captain of a fishing boat with no nets",
            balloons=(
                QuoteBalloon("Donald", "BLINKIN' BRINE-BUNGLED, SALT PICKLED, SALT-KIPPERED LUCK!"),
                QuoteBalloon("Louie", "CAREFUL, UNCA DONALD! THAT'S PRETTY SALTY LANGUAGE YOU'RE USING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STRANGER_THAN_FICTION, page="9",
            setting="he has been stuck halfway through a matter transmitter",
            balloons=(
                QuoteBalloon("Donald", "GYRO, I'VE BUILT UP A WHOLE BACKLOG OF PEOPLE I WANT TO GET EVEN WITH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BOXED_IN, page="2",
            setting="Daisy wants to be taken to a box social",
            balloons=(
                QuoteBalloon("Donald", "A FORM OF GRAFT, BOYS, THAT MAKES MEN ANTISOCIAL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DUCK_LUCK, page="6",
            setting="he has fallen in a swamp",
            balloons=(
                QuoteBalloon("Donald", "I DON'T NEED YOUR HELP, BOYS! BUT THE GUY I'M STANDING ON COULD SURE USE IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DUCK_LUCK, page="7",
            setting="a grateful man has given Donald a car, sunk in the mud",
            balloons=(
                QuoteBalloon("Huey", "OF ALL THE DUCKS IN DUCKBURG, YOU WERE THE ONLY ONE UNLUCKY ENOUGH TO DO THAT GUY A FAVOR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="9",
            setting="Gladstone has just won every prize in an Alaskan town",
            balloons=(
                QuoteBalloon("Scrooge", "DRAG ME AWAY TO THE SLAG DUMP, BOYS! THE WORSE I TREAT THAT GANDER, THE LUCKIER HE BECOMES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DEEP_DOWN_DOINGS, page="7",
            setting="he tied his pearls to the tails of some salmon, and does not know where they are going",
            balloons=(
                QuoteBalloon("Scrooge", "I GUESS I WAS TOO SMART FOR MY OWN GOOD! I'VE GONE AND FRUSTRATED MYSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRICKY_EXPERIMENT, page="7",
            setting="Uncle Scrooge's money has just been stolen",
            balloons=(
                QuoteBalloon("Donald", "UNCLE SCROOGE, YOU'RE THE GUY WHO BRAGGED A WHILE AGO THAT HE NO LONGER NEEDED THE POLICE!"),
                QuoteBalloon("Scrooge", "I NEED 'EM NOW! WHERE'S MY MONEY TANK? WHERE ARE THE COPS? ... COPS ARE NEVER AROUND WHEN YOU NEED 'EM!", page="8"),
            ),
        ),
        QuoteEntry(
            title=Titles.STALWART_RANGER, page="5",
            setting="waiting in the desert for some sheep to count",
            balloons=(
                QuoteBalloon("Donald", "OH, ME! BOILING IN MY OWN STEAM! EATEN BY BUGS! DEAFENED BY SILENCE! WHAT A PRICE TO PAY FOR A CHANCE TO BE A RANGER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.THRIFTY_SPENDTHRIFT_THE, page="19",
            setting="disguised as a partridge, and about to be cooked",
            balloons=(
                QuoteBalloon("Donald", "OH, MY MISSPENT LIFE!", THOUGHT),
            ),
        ),
    ),
    QuoteTheme.INSULTS: (
        QuoteEntry(
            title=Titles.GOOD_DEEDS, page="1",
            setting="Neighbor Jones finds old cans in his yard, and Donald listens with pleasure",
            balloons=(
                QuoteBalloon("Neighbor Jones", "YOU MISERABLE MALLARD! YOU WEB-FOOTED, SHOVEL-NOSED, POISONOUS REPTILE! YOU PEST! YOU SNAKE! YOU — YOU SCORPION! WHY DON'T YOU FADE?"),
                QuoteBalloon("Donald", "BEAUTIFUL, ISN'T IT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_NEIGHBORS, page="5",
            setting="Neighbor Jones, after a football comes through his house",
            balloons=(
                QuoteBalloon("Neighbor Jones", "I BELIEVE THAT WEB-FOOTED DISEASE GERM WAS TRYIN' TO HURT ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DUCK_IN_THE_IRON_PANTS_THE, page="6",
            setting="he comes out to a snowball fight in a suit of armor",
            balloons=(
                QuoteBalloon("Donald", "HO, VARLETS! THINKETH THY PUNY BUFFOONERY CAN STOP ME NOW?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_SKI_RACE_THE, page="6",
            setting="Donald has run into an old man while water-skiing",
            balloons=(
                QuoteBalloon("other:Pappy", "YOUNG FELLER, I'M THE PARK COMMISSIONER IN CHARGE OF THIS LAKE! SO I MIGHT ASK WHAT YOU'RE DOIN' HERE THAT A PIG COULDN'T DO BETTER?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_SKI_RACE_THE, page="9",
            setting="an old man, judging a race that Donald is in",
            balloons=(
                QuoteBalloon("other:Pappy", "WHAT I THINK OF THAT LOVABLE DUCK WOULD FILL LIBRARIES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SINGAPORE_JOE, page="8",
            setting="a milkman, whose milk has been called whitewash",
            balloons=(
                QuoteBalloon("other:the milkman", "IF I GOT ANY MADDER, I'D MAKE YOU DRINK SOME OF IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_MONSTER_KITE, page="3",
            setting="to the nephews, who have trampled his cabbage plants",
            balloons=(
                QuoteBalloon("Donald", "STOP, YOU MURDEROUS MOLECULES! I WANT TO SEPARATE YOU INTO ATOMS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEALS_ARE_SO_SMART, page="6",
            setting="the zoo keeper, of a seal",
            balloons=(
                QuoteBalloon("other:the zoo keeper", "HE'S SMARTER THAN HOUDINI ... AND MEANER THAN A TARANTULA'S MOTHER-IN-LAW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="28",
            setting="the crowd, when the tigers walk past Donald",
            balloons=(
                QuoteBalloon("other:the crowd", "TIGERS WON'T EVEN EAT HIM!"),
                QuoteBalloon("other:the crowd", "HE'S THE WORST WE EVER HAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOLCANO_VALLEY, page="21",
            setting="the one juror awake",
            balloons=(
                QuoteBalloon("other:Texas Tex", "IS YOU-ALL FRUM TEXAS, PODNER?"),
                QuoteBalloon("other:Texas Tex", "HE AIN'T FRUM TEXAS, SUH! SO I'D SAY THE VARMINT COULD BE GUILTY OF ANYTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGICAL_MISERY, page="2",
            setting="the nephews have fooled him with a card trick",
            balloons=(
                QuoteBalloon("Donald", "THOSE KIDS! THOSE QUARTER-PINT SPECKS OF UNTUTORED IGNORANCE! THEY'VE MADE A MONKEY OUTA ME, AND I DON'T KNOW HOW THEY DID IT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="14",
            setting="to a kangaroo that wants to adopt him",
            balloons=(
                QuoteBalloon("Donald", "BACK OFF, YOU GALLOPING BRIEFCASE! I'M NOT ONE OF YOUR KINFOLKS!"),
                QuoteBalloon("Donald", "I'M DONALD DUCK, AND YOU CAN'T MAKE A POGOSTICK OUT OF ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DARKEST_AFRICA, page="14",
            setting="he had left Donald to die in the jungle",
            balloons=(
                QuoteBalloon("Argus McFiendy", "YOU! HOW-HOW DID YOU GET HERE?"),
                QuoteBalloon("Donald", "I TOOK THE BUS!"),
                QuoteBalloon("Argus McFiendy", "WELL, YOU'LL TAKE THE HEARSE BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WIRED, page="6",
            setting="to a boy with a singing telegram for somebody else",
            balloons=(
                QuoteBalloon("other:Angina Arthritis", "MY NAME IS ANGINA ARTHRITIS, AND NOBODY SENDS ME TELEGRAMS! GET OUT OF MY YARD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_OF_THE_COAST_GUARD, page="3",
            setting="the man is building a hot dog stand on an empty beach",
            balloons=(
                QuoteBalloon("Donald", "I'M GETTING AWAY FROM HERE! SUCH DUMBNESS MIGHT BE CATCHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="14",
            setting="a rustler, pleading for Donald's life",
            balloons=(
                QuoteBalloon("other:Double X rider", "NIX, BLACKSNAKE, THAT LITTLE GUY'S SO DUMB HE'S USEFUL! LET HIM LIVE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="30",
            setting="a gunfight",
            balloons=(
                QuoteBalloon("other:Blacksnake McQuirt", "STAND STILL SO I CAN HIT YOU!"),
                QuoteBalloon("Donald", "MOVE AROUND SO YOU'LL GET IN THE WAY OF MY BULLETS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FOXY_RELATIONS, page="1",
            setting="Scrooge needs a favor",
            balloons=(
                QuoteBalloon("Scrooge", "FOX HUNTING! OF ALL THE ASININE, STUPID, CRAZY, USELESS SPORTS IN THE WORLD, FOX HUNTING IS THE WORST!"),
                QuoteBalloon("Scrooge", "THAT'S WHY I THOUGHT OF YOU! IF THERE IS ANY MEMBER OF THE DUCK FAMILY THAT IS IDEALLY SUITED FOR FOX HUNTING, YOU'RE IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_WORST_NIGHTMARE, page="6",
            setting="the nephews wake him from a nightmare with a bear skin",
            balloons=(
                QuoteBalloon("Donald", "SCRAM, BRUIN! TO A GUY WHO'S JUST BEEN EATEN BY A LION YOU'RE NOT EVEN A GOOD SHUDDER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RIVAL_BEACHCOMBERS, page="2",
            setting="cousins divide the beach between them",
            balloons=(
                QuoteBalloon("Gladstone", "LOOK! I FOUND A BEAUTIFUL BUTTON!"),
                QuoteBalloon("Donald", "SWELL! USE IT TO BUTTON YOUR BIG FACE SHUT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="1",
            setting="two cousins compare families",
            balloons=(
                QuoteBalloon("Donald", "LISTEN, COUSIN GLADSTONE GANDER, MY SIDE OF THE FAMILY HAS ALWAYS BEEN BETTER THAN YOUR SIDE!"),
                QuoteBalloon("Gladstone", "HOW WOULD I KNOW? US GANDERS HAVE NEVER SUNK LOW ENOUGH TO ASSOCIATE WITH YOU DUCKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="2",
            setting="the lawyer reads out why Scrooge is giving Gladstone a sailboat",
            balloons=(
                QuoteBalloon("other:Sylvester Shyster", '"WHEREAS THE SAID GLADSTONE GANDER IS SO FULL OF WIND HE CAN SAIL A BOAT ON A STILL DAY, I AM PRESENTING HIM THIS TWENTY-FOOT SAILING CRAFT!"'),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="14",
            setting="two islanders, on having Gladstone to stay",
            balloons=(
                QuoteBalloon("other:an islander", "THAT GUEST EATS MUCH AND LINGERS LONG!"),
                QuoteBalloon("other:an islander", "VERILY, HE WEARS THE WELCOME MAT THIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="22",
            setting="Gladstone has tracked him to his secret island",
            balloons=(
                QuoteBalloon("Scrooge", "I'LL LEAVE MY FORTUNE TO DONALD DUCK, WHO WAS KIND ENOUGH TO KEEP HIS LONG-NOSED FACE OUT OF MY SIGHT! NOW GIT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="4",
            setting="the neighbors hear that Donald is under a voodoo curse",
            balloons=(
                QuoteBalloon("other:the woman in the orange dress", "THEY SAY DONALD DUCK IS TURNING TO BRASS!"),
                QuoteBalloon("other:the woman in the blue dress", "SNIFF! HE HASN'T FAR TO GO! HE WAS ALREADY SOLID FROM THE NECK UP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDILOCKS_GAMBIT_THE, page="5",
            setting="the camp guard turns out to be Gladstone",
            balloons=(
                QuoteBalloon("Donald", "YOU, THE GUARD? YOU — MY NO-GOOD COUSIN, GLADSTONE GANDER!"),
                QuoteBalloon("Gladstone", "NEVER MIND THE FLATTERY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="22",
            setting="both have been pretending to be Santa Claus",
            balloons=(
                QuoteBalloon("Scrooge", "YOU MADE A MIGHTY POOR IMITATOR, IF YOU ASK ME!"),
                QuoteBalloon("Donald", "OH, SO? YOU WEREN'T NO BARRYMORE, YOURSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LUCK_OF_THE_NORTH, page="1",
            setting="cousins meet in the street",
            balloons=(
                QuoteBalloon("Gladstone", "WELL, WELL, COUSIN DONALD DUCK! HAVEN'T SEEN YOU FOR AGES!"),
                QuoteBalloon("Donald", "THAT'S BECAUSE I'VE BEEN LUCKY ENOUGH TO SEE YOU FIRST, COUSIN GLADSTONE GANDER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_LOVE_LETTERS, page="6",
            setting='a "termite inspector" is asked for his credentials',
            balloons=(
                QuoteBalloon("Donald", "I-I — UH — TERMITES GOT INTO MY CLOTHES ON MY LAST JOB AND ATE UP ALL MY PAPERS!"),
                QuoteBalloon("Gladstone", "DIDN'T THEY GET INTO YOUR HEAD, TOO?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="7",
            setting="the fakir is Gladstone in disguise",
            balloons=(
                QuoteBalloon("Gladstone", "I AM MUSTAPHA HANDOUT, THE GREAT FAKIR! I KNOW ALL! I SEE ALL! I TELL ALL!"),
                QuoteBalloon("Donald", "THEN TELL YOURSELF YOU NEED A BATH, AND GO JUMP IN THE RIVER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAIL_OF_THE_UNICORN, page="10",
            setting="on the nephews",
            balloons=(
                QuoteBalloon("Donald", "THOSE BLASTED KIDS ARE THE BIGGEST NUISANCE SINCE MEASLES WERE INVENTED!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_GUESS, page="16",
            setting="Gladstone has promised to buy Donald a new car",
            balloons=(
                QuoteBalloon("nephews", "THAT WINDY GLADSTONE COULDN'T BUY THE CLANK OUT OF AN OLD FENDER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTLY_RIVALS, page="6",
            setting="Daisy has ordered the two of them to be knightly",
            balloons=(
                QuoteBalloon("Donald", "NOW MAYST I PUNCH THEE IN THE EYE, SIR GLADSTONE?"),
                QuoteBalloon("Gladstone", "FAIN WOULDST I TREAT THEE LIKEWISE, SIR DONALD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUESQUE_SPENDTHRIFTS, page="1",
            setting="the mayor wants money for a statue of the founder of the city",
            balloons=(
                QuoteBalloon("Scrooge", "THE ONLY THING THAT FLOWERS IN THIS TOWNSITE IS PANHANDLERS LIKE YOU! GET SOME OTHER SUCKER TO PAY THE DEBT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRICK_OR_TREAT, page="21",
            setting="there is an ogre on his doorstep",
            balloons=(
                QuoteBalloon("Donald", "GET AWAY FROM MY DOOR, YOU FIGMENT OF THE IMAGINATION!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OMELET, page="5",
            setting="Donald's chickens have tarred and feathered the town",
            balloons=(
                QuoteBalloon("other:Mr. Kolb", "THE ONLY THING YOU CAN BUY IN PLEASANT VALLEY IS A TICKET OUT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="7",
            setting="Scrooge has worked out what an old flame owes him",
            balloons=(
                QuoteBalloon("Donald", "LET'S GO EAT, KIDS! FOR JUST A MINUTE, THERE, I THOUGHT UNCLE SCROOGE WAS HUMAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="9",
            setting="Donald is carrying him over the pass",
            balloons=(
                QuoteBalloon("Scrooge", "STOP GRIPING! WHEN I WAS YOUR AGE, I CROSSED THIS PASS WITH TWO HUNDRED POUNDS ON MY BACK!"),
                QuoteBalloon("Donald", "IF YOU WERE AS FULL OF HOT AIR THEN AS YOU ARE NOW, YOU PROBABLY FLOATED OVER LIKE A BALLOON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="13",
            setting="the young Scrooge has come back for his stolen gold",
            balloons=(
                QuoteBalloon("Scrooge", "WEAKLINGS AND COWARDS HAVE TEN SECONDS TO CLEAR OUT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.EASTER_ELECTION_THE, page="3",
            setting="Donald is giving the voters even more candy",
            balloons=(
                QuoteBalloon("Gladstone", "THAT BOMBASTIC DEMAGOGUE! THE QUACKSALVING SLANDERER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="1",
            setting="who should inherit his fortune?",
            balloons=(
                QuoteBalloon("Scrooge", "MY ONLY RELATIVES ARE MY NEPHEW, DONALD, AND HIS NEPHEWS, HUEY, DEWEY, AND LOUIE, AND MY DISTANT NEPHEW, GLADSTONE GANDER ... WHAT A COLLECTION!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MENEHUNE_MYSTERY_THE, page="18",
            setting="Donald is too tired to climb a mountain at night",
            balloons=(
                QuoteBalloon("Scrooge", "THE MODERN GENERATION IS A BUNCH OF SOFTIES! AND, WHAT'S MORE, I THINK THEY'RE TIMID!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="1",
            setting="going over his unpaid bills",
            balloons=(
                QuoteBalloon("Scrooge", "I THINK THE DUCKING STOOL SHOULD BE REVIVED FOR DEAD-BEATS THAT NEVER PAY THEIR DEBTS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="3",
            setting="the debtor he was sent to find is himself",
            balloons=(
                QuoteBalloon("Donald", "THAT OLD SKINFLINT! THAT GREEDY OLD TURNIP-SQUEEZER! HE SENT ME OUT HERE TO COLLECT A DIME FROM MYSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SALMON_DERBY, page="1",
            setting="on vacation, far from home",
            balloons=(
                QuoteBalloon("Donald", "YOU BET! AND WHAT MAKES IT MORE BEAUTIFUL IS THAT IT'S A THOUSAND MILES FROM COUSIN GLADSTONE GANDER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHELTENHAMS_CHOICE, page="5",
            setting="is he still mad at the nephews' chipmunk?",
            balloons=(
                QuoteBalloon("Donald", "I HATE HIM WITH A COLD, UNBRIDLED FURY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEARCH_FOR_THE_CUSPIDORIA, page="2",
            setting="the nephews are late, because they stopped to look at toys",
            balloons=(
                QuoteBalloon("Scrooge", "I HATE CHRISTMAS! EVERY YEAR PEOPLE GO LOONEY OVER TOYS AND PRESENTS! BAH! WHAT JUGHEADS!"),
                QuoteBalloon("Scrooge", "LET SANTA CLAUS FURNISH THE PRESENTS! HE'S THE GUY THAT INVENTED THE CUSTOM! (SNORT!)"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEARCH_FOR_THE_CUSPIDORIA, page="6",
            setting="the nephews are in tears, and Scrooge has told them to be quiet",
            balloons=(
                QuoteBalloon("Donald", "IT MUST BE WONDERFUL TO BE AS HARD-HEARTED AS UNCLE SCROOGE! HE NEVER FEELS SORRY FOR ANYBODY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TUCKERED_TIGER_THE, page="8",
            setting="on a rajah who is slimming before he must pay out his weight in diamonds",
            balloons=(
                QuoteBalloon("Scrooge", "THAT CHEAP SKATE! THAT TIGHTWAD! THAT WEASLING SNAKE-IN-WOLF'S CLOTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TUCKERED_TIGER_THE, page="8",
            setting="his racehorse has eaten too much",
            balloons=(
                QuoteBalloon("Scrooge", "LIGHTNING! LIGHTNING! YOU UNGRATEFUL HAY BAG! HOW CAN YOU DO THIS TO ME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="1",
            setting="Scrooge has a job for him",
            balloons=(
                QuoteBalloon("Donald", "THAT'S THE UNCIVILIZED PART OF HONDORICA YOU'RE POINTING AT!"),
                QuoteBalloon("Scrooge", "YES! THAT'S WHAT MADE ME THINK OF YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="8",
            setting="Gladstone has been telling him about his luck",
            balloons=(
                QuoteBalloon("Donald", "I COULD GO ON LISTENING TO YOU FOR HOURS, BUT YOUR BRAGGING MAKES ME SICK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="19",
            setting="must he really save Gladstone?",
            balloons=(
                QuoteBalloon("Donald", "BESIDES, RESCUING GLADSTONE WILL BE LIKE HITTING OUR HEADS WITH A HAMMER — AFTER HAVING BEEN CURED OF A HEADACHE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_CANOES_AND_BAD_CANOES, page="1",
            setting="the canoe contest calls for great skill, says the announcer",
            balloons=(
                QuoteBalloon("Gladstone", "OR LUCK! JUST TAG ALONG, CUZ, AND WATCH ME WIN!"),
                QuoteBalloon("Donald", "WIN WHAT — THE ALIBI CONTEST?"),
            ),
        ),
        QuoteEntry(
            title=Titles.ICE_TAXIS_THE, page="9",
            setting="the mayor wouldn't pay for his ride",
            balloons=(
                QuoteBalloon("Donald", "I'LL GET EVEN WITH HIM! I WON'T VOTE FOR HIM AT THE NEXT ELECTION!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_THE, page="6",
            setting="Donald has said that he is an expert",
            balloons=(
                QuoteBalloon("other:the boss", "YOU'RE NOT EVEN AN EXPERT BUNGLER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SMOKE_WRITER_IN_THE_SKY, page="1",
            setting="Donald's smoke-writing has made people angry",
            balloons=(
                QuoteBalloon("Louie", "AW, SOME PEOPLE WOULD GRIPE ABOUT THE SMOKE FROM A FIREFLY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_CROWN_OF_GENGHIS_KHAN_THE, page="15",
            setting="on the Abominable Snowman, who has been wearing his hat",
            balloons=(
                QuoteBalloon("Scrooge", "MY HAT HAS NEVER SAT ON A SMALLER BRAIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BUFFO_OR_BUST, page=None,
            setting="he wants a bust of himself by a great sculptor",
            balloons=(
                QuoteBalloon("Scrooge", "I'LL GIVE YOU A DOLLAR TO CHISEL MY BUST, BUFFO!"),
                QuoteBalloon("other:Buffo", "I AM INSULT! YOU ARE GREATER CHISELER THAN I, CHEAPSKATE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHT_IN_SHINING_ARMOR, page="5",
            setting="Donald has come to her party in a suit of armor",
            balloons=(
                QuoteBalloon("other:Mrs. Van Snootley", "GOODNESS! I'M GLAD THAT HAS BEEN EXPLAINED! I THOUGHT HE WAS A STOVE SOME TRADESMAN HAD DELIVERED HERE BY MISTAKE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLOSSALEST_SURPRISE_QUIZ_SHOW_THE, page="6",
            setting="Scrooge has answered every question with \"I don't know\"",
            balloons=(
                QuoteBalloon("other:the quizmaster", "MR. McDUCK, FOR BEING THE MOST STUPID, THE MOST BLOCK-HEADED IGNORANT DOLT EVER TO APPEAR ON TELEVISION, WE PRESENT YOU OUR COLOSSALEST SURPRISE PRIZE OF $120,000!"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLD_BARGAIN_A, page="23",
            setting="he wants to know where the bombastium is",
            balloons=(
                QuoteBalloon("other:the Brutopian agent", "MUST I DO A BRUTOPIAN FOLK DANCE ON YOUR THICK HEAD TO TEACH YOU THAT I AM BOSS HERE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="7",
            setting="Uncle Scrooge wants a salesman's job",
            balloons=(
                QuoteBalloon("other:the factory manager", "JUST WHO DO YOU THINK YOU ARE, GRANDPA?"),
                QuoteBalloon("Scrooge", "I'M SCROOGE McDUCK! AND IF YOU DON'T LET ME HAVE THE JOB, I'LL BUY THIS FACTORY AND FIRE YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGIC_INK_THE, page="1",
            setting="a salesman says that his magic ink makes people pay their bills",
            balloons=(
                QuoteBalloon("other:the ink salesman", "WHY, THIS INK COULD GET MONEY OUT OF A TURNIP!"),
                QuoteBalloon("Scrooge", "I'LL TRY IT! I HAVE A NEPHEW WHO IS SOMETHING OF A TURNIP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_ROASTED_CHRISTMAS_TURKEY, page="6",
            setting="Donald has called him an admiral",
            balloons=(
                QuoteBalloon("other:the general", "I'M A GENERAL! WRITE THAT IN YOUR LITTLE BOOK, SIR!"),
                QuoteBalloon("Donald", "AND I'M A TAXPAYER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_MOVER_THE, page="5",
            setting="a talking mynah bird offers his advice, for a price",
            balloons=(
                QuoteBalloon("Donald", "ANY TIME I NEED THE ADVICE OF A COMMON BIRD, I'LL SEND YOU A WIRE!"),
                QuoteBalloon("other:the mynah bird", "I CAN READ IT, BUSTER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FLYING_DUTCHMAN_THE, page="7",
            setting="he was told not to fish, and has hooked a whale",
            balloons=(
                QuoteBalloon("Donald", "SEE, UNCLE SCROOGE, IT WASN'T A FISH! IT WAS A MAMMAL!"),
                QuoteBalloon("Scrooge", "A SWIFT KICK ISN'T A FISH, EITHER, BUT IT'S WHAT YOU'RE GOING TO CATCH NEXT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FLYING_DUTCHMAN_THE, page="13",
            setting="they are lost at sea in a fog, with no compass",
            balloons=(
                QuoteBalloon("Donald", "I MIGHT CATCH A MACKEREL AND SEE WHAT DIRECTION HE'S SWIMMING!"),
                QuoteBalloon("Scrooge", "YOU DO ANY MORE FISHING ON THIS BOAT, AND THE MACKEREL WILL HAVE A CHANCE TO SEE WHAT DIRECTION YOU'RE SWIMMING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_CHAMP_THE, page="2",
            setting="he has just slapped Uncle Scrooge with a glove",
            balloons=(
                QuoteBalloon("Flintheart Glomgold", "YOU SHOULD KNOW THAT WHEN ONE GENTLEMAN SMACKS ANOTHER GENTLEMAN WITH A GLOVE, IT IS A CHALLENGE!"),
                QuoteBalloon("Scrooge", "I'D NEVER GUESS YOU WERE A GENTLEMAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_CHAMP_THE, page="3",
            setting="a prisoner says that he had no time to explain",
            balloons=(
                QuoteBalloon("other:the judge", "I'LL GIVE YOU TIME, SIR — MAYBE TEN DAYS IF I DON'T LIKE YOUR STORY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_CHAMP_THE, page="13",
            setting="he and Uncle Scrooge have piled up all their money, to see who is richer",
            balloons=(
                QuoteBalloon("Flintheart Glomgold", "WHY, SCROOGE, WHY? ANYBODY CAN SEE THAT MY PILE IS TWICE AS BIG AS YOURS!"),
                QuoteBalloon("Scrooge", "YES, BUT NOT ANYBODY CAN SEE HOW MUCH OF YOUR PILE IS HOT AIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS_THE, page="1",
            setting="Donald has just shoveled leaves into his yard",
            balloons=(
                QuoteBalloon("other:Old Pupp", "YOU MALICIOUS MALLARD! YOU SHOVEL-NOSED SEA-GOING SCORPION, I'LL GET EVEN WITH YOU!"),
                QuoteBalloon("Donald", "HE MAKES SUCH BEAUTIFUL SPEECHES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADBALL_PITCHER_THE, page="3",
            setting="the baseball team has found that it cannot hit a straight pitch",
            balloons=(
                QuoteBalloon("Donald", "HAVE YOU ANY IDEAS, GYRO?"),
                QuoteBalloon("Gyro", "NONE THAT I WOULD MENTION OUT LOUD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PIPELINE_TO_DANGER, page="12",
            setting="he has been taken prisoner by some tiny people in the desert",
            balloons=(
                QuoteBalloon("Scrooge", "YOU HAVE MY WORD! I AM FAMED IN EVERY CAPITAL OF THE WORLD AS HONORABLE SCROOGE McDUCK!"),
                QuoteBalloon("other:the sheik", "NEVER HEARD OF YOU IN THIS CAPITAL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKS_TO_RICHES, page="8",
            setting="Donald's rock polisher has ground his diamonds down to the size of peas",
            balloons=(
                QuoteBalloon("Scrooge", "YOU BRIGAND! YOU OUTLAW! YOUR MACHINE RUINED MY FORTUNE IN DIAMONDS! I'LL SUE YOU FOR YOUR BACK TEETH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ALL_AT_SEA, page="14",
            setting="the Beagle Boys want to know where his gold is",
            balloons=(
                QuoteBalloon("Scrooge", "I WOULDN'T SHOW YOU SCURVY SCUM WHERE I'VE HIDDEN A TOOTHPICK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MISSILE_FIZZLE, page="6",
            setting="of a professor who sends fruit flies into space",
            balloons=(
                QuoteBalloon("Louie", "I WOULDN'T TRUST HIM AS FAR AS A FRUIT FLY COULD THROW HIM BY HIS WHISKERS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERRIBLE_TOURIST, page="4",
            setting="being serenaded by Donald",
            balloons=(
                QuoteBalloon("other:the senorita", "IF MY FACE ATTRACTS THIS SORT OF ATTENTION, I SHOULD HAVE IT LOWERED!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_FRONTIER, page="1",
            setting="on the star of the nephews' favorite TV show",
            balloons=(
                QuoteBalloon("Donald", "THAT CAPTAIN GADABOUT IS A TWO-BIT FRAUD! A PERNICIOUS PREVARICATOR! A PRINCE OF HOKUM, AND HIGH HIPSTER OF HOGWASH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BOXED_IN, page="6",
            setting="he has four flat tires",
            balloons=(
                QuoteBalloon("Donald", "SOMETHING'S FUNNY HERE! THE CAR SITS AWFULLY LOW TO THE GROUND!"),
                QuoteBalloon("Daisy", "SMALL WONDER! LOOK AT THE LOW PERSON WHO OWNS IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_HOUNDER, page="8",
            setting="to a dog that he cannot catch",
            balloons=(
                QuoteBalloon("Donald", "THE TROUBLE WITH YOU, HOUND, IS YOU'VE HAD TOO MUCH EDUCATION!"),
            ),
        ),
        QuoteEntry(
            title=Titles.NORTHEASTER_ON_CAPE_QUACK, page="1",
            setting="of a lighthouse",
            balloons=(
                QuoteBalloon("nephews", "SOME PEOPLE SAY THE OLD LIGHT ISN'T NEEDED ANYMORE!"),
                QuoteBalloon("Donald", "SOME PEOPLE'S HEADS ARE FULL OF ROCKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_INVENTORS, page="1",
            setting="Gyro has just made a plum tree bear breadfruit",
            balloons=(
                QuoteBalloon("other:the neighbor", "I'D SAY THAT WAS QUITE AN INVENTION, NEIGHBOR, IF I HADN'T SEEN BETTER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_INVENTORS, page="2",
            setting="his new neighbor invents things too",
            balloons=(
                QuoteBalloon("Gyro", "A MASTER, IS HE? .. OF ALL THE WORLD'S PEOPLE, INVENTORS ARE THE ONES I CAN'T STAND!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.STALWART_RANGER, page="1",
            setting="looking over some new recruits",
            balloons=(
                QuoteBalloon("other:the chief ranger", "LOOK AT THAT CROP OF FLABBY-MUSCLED, WEAK-BONED, SLACK-JAWED SKINFULS OF NOTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE, page="17",
            setting="to a sorceress who has him cornered",
            balloons=(
                QuoteBalloon("Scrooge", "I WOULDN'T DARE TALK RIGHT NOW, LADY!"),
                QuoteBalloon("Scrooge", "THERE AREN'T WORDS HOT ENOUGH TO SAY WHAT I'M THINKING!"),
            ),
        ),
    ),
    QuoteTheme.NEPHEWS: (
        QuoteEntry(
            title=Titles.MIGHTY_TRAPPER_THE, page="1",
            setting="on their uncle's stories of his days as a trapper",
            balloons=(
                QuoteBalloon("Huey", "HE'S BEGINNIN' TO BELIEVE HIS OWN STORIES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIGHTY_TRAPPER_THE, page="9",
            setting="their first trap has caught Donald",
            balloons=(
                QuoteBalloon("Huey", "WE ONLY FIGURED HOW TO CATCH ANIMALS,"),
                QuoteBalloon("Louie", "NOT HOW TO LET 'EM LOOSE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TOO_MANY_PETS, page="6",
            setting="they are bringing a monkey home to an uncle who has banned all pets",
            balloons=(
                QuoteBalloon("Dewey", "HE DIDN'T SAY WE COULDN'T HAVE A MONKEY!"),
                QuoteBalloon("Louie", "NO, BUT HE SORT OF HINTED IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_NEIGHBORS, page="9",
            setting="on Donald and Neighbor Jones",
            balloons=(
                QuoteBalloon("Huey", "WHY BOTHER? THEY'LL QUIT WHEN THEY GET TIRED!"),
                QuoteBalloon("Dewey", "YEAH, AND START FIGHTIN' AGAIN AS SOON AS THEY'VE RESTED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SALESMAN_DONALD, page="2",
            setting="Donald is flattering an old woman at her door",
            balloons=(
                QuoteBalloon("Louie", "IS UNCA' DONALD SELLIN' EGG BEATERS OR PROPOSIN' MARRIAGE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.THREE_DIRTY_LITTLE_DUCKS, page="3",
            setting="they are hiding from a bath",
            balloons=(
                QuoteBalloon("nephews", "IT'S OUR DIRT THAT MAKES US SMART!"),
                QuoteBalloon("nephews", "SOAP SOFTENS THE BRAIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WEBFOOTED_WRANGLER, page="5",
            setting="at a ranch, where Donald is showing how to rope a calf",
            balloons=(
                QuoteBalloon("other:Cousin Coot", "HOW'S YOUR UNCLE DONALD DOIN', BOYS?"),
                QuoteBalloon("nephews", "SO FAR HE HAS ONLY ROPED AND THROWN HIS OWN HORSE!"),
                QuoteBalloon("nephews", "BUT GIVE HIM TIME!"),
                QuoteBalloon("nephews", "HE'LL DO SOMETHING REALLY BAD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ICEBOX_ROBBER_THE, page="2",
            setting="one of them wonders who robbed the icebox",
            balloons=(
                QuoteBalloon("nephews", "DON'T ASK ME! I ONLY LIVE HERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_BEST_CHRISTMAS, page="4",
            setting="Donald has taken them out in a blizzard",
            balloons=(
                QuoteBalloon("Donald", "I'M BEGINNING TO THINK THIS SLEIGH RIDE WAS A STINKER OF AN IDEA!"),
                QuoteBalloon("Louie", "CHEER UP, UNCA' DONALD!"),
                QuoteBalloon("nephews", "THE WORST IS STILL TO COME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.JET_RESCUE, page="6",
            setting="Donald, who is off for a walk in the woods, finds them playing with jet engines",
            balloons=(
                QuoteBalloon("Donald", "YOU LITTLE ROUGHNECKS WOULD IMPROVE YOURSELVES IF YOU WOULD HUNT COWSLIPS INSTEAD OF WASTING YOUR TIME AND MONEY WITH JET ENGINES!"),
                QuoteBalloon("Dewey", "SUPPOSE THE WRIGHT BROTHERS HAD SPENT THEIR TIME HUNTING COWSLIPS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="11",
            setting="on the houseboat",
            balloons=(
                QuoteBalloon("Donald", "THERE ARE NO SUCH THINGS AS SEA SERPENTS, ANYWHERE! THEY ARE FIGMENTS OF THE IMAGINATION!"),
                QuoteBalloon("nephews", "UNCA' DONALD, LOOK AT THE BIG FIGMENT BEHIND YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BICEPS_BLUES, page="10",
            setting="their help has ended badly, again",
            balloons=(
                QuoteBalloon("nephews", "WHEN WILL WE EVER LEARN"),
                QuoteBalloon("nephews", "TO MIND OUR OWN BUSINESS?"),
            ),
        ),
        QuoteEntry(
            title=Titles.PLAYIN_HOOKEY, page="5",
            setting="playing hookey in a boxcar",
            balloons=(
                QuoteBalloon("Huey", "IF YOU LOOK REAL HARD, YOU CAN SEE THE SCHOOLHOUSE BACK THERE ON THE HILL!"),
                QuoteBalloon("Louie", "WHO WANTS TO SEE IT?"),
                QuoteBalloon("Dewey", "NOT ME — I'VE GRADUATED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILL_COLLECTORS_THE, page="8",
            setting="a stout stranger has come out of their uncle's house",
            balloons=(
                QuoteBalloon("Huey", "THAT GUY IS TOO ROUND TO BE ON THE SQUARE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_RAFFLE, page="6",
            setting="Donald asks if he hit a target",
            balloons=(
                QuoteBalloon("Huey", "NO, BUT SEVERAL PEOPLE"),
                QuoteBalloon("Dewey", "ON THAT GOLF COURSE"),
                QuoteBalloon("Louie", "DOVE INTO A SAND TRAP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="2",
            setting="the nephews' pay for clearing out his garage",
            balloons=(
                QuoteBalloon("Donald", "WELL, THERE'S ONLY THIS OLD STUB OF A PENCIL LEFT! IT'S NOT WORTH A THING! YOU CAN HAVE IT!"),
                QuoteBalloon("Louie", "DON'T ROB YOURSELF, UNCA' DONALD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CANTANKEROUS_CAT_THE, page="7",
            setting="a stray cat is keeping them all awake",
            balloons=(
                QuoteBalloon("Donald", "ANYONE WHO'D CHASE A CAT IS A CRUEL, INHUMAN MONSTER ... A BLACK-HEARTED WRETCH OF THE FOULEST VINTAGE!"),
                QuoteBalloon("nephews", "YEAH, BUT HE'D GET SOME SLEEP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PICNIC_TRICKS, page="1",
            setting="their uncle is composing out loud",
            balloons=(
                QuoteBalloon("nephews", "EVERY SPRING UNCA' DONALD WRITES POETRY!"),
                QuoteBalloon("nephews", "AND EVERY SPRING IT GETS WORSE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_POSY_PATCH, page="6",
            setting="Donald is safe from his beehive",
            balloons=(
                QuoteBalloon("nephews", "BEES WON'T STING HIM!"),
                QuoteBalloon("nephews", "WELL, AFTER ALL, A BEE MUST DRAW THE LINE SOMEWHERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THREE_GOOD_LITTLE_DUCKS, page="1",
            setting="why Donald may not be giving them presents",
            balloons=(
                QuoteBalloon("nephews", "HE'S HAD A GLUM LOOK EVER SINCE WE PUT THAT AXLE GREASE IN HIS TOOTHPASTE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GHOST_OF_THE_GROTTO_THE, page="19",
            setting="a captive to his captor, a man in armor",
            balloons=(
                QuoteBalloon("Dewey", "YOU SURE MADE YOURSELF A MESS OF TROUBLE WHEN YOU KIDNAPED ME, HUH, JINGLE JOINTS?"),
                QuoteBalloon("other:the armored man", "VERILY, THEE SAYETH A BOOKFUL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTERS_OF_MELODY_THE, page="1",
            setting="Donald has been holding forth on Brahms, Schubert and Sibelius",
            balloons=(
                QuoteBalloon("Huey", "WHAT'S UNCA' DONALD TALKING ABOUT?"),
                QuoteBalloon("Louie", "I DON'T KNOW!"),
                QuoteBalloon("Dewey", "DOES HE KNOW? THAT'S WHAT WORRIES ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERRIBLE_TURKEY_THE, page="2",
            setting="Donald is off to shoot a turkey, dressed as a Pilgrim",
            balloons=(
                QuoteBalloon("nephews", "IF THAT OUTFIT DOESN'T GET YOU INTO A PADDED CELL, HUNTING WILD TURKEYS WILL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WINTERTIME_WAGER, page="6",
            setting="Donald has gone through the ice",
            balloons=(
                QuoteBalloon("Dewey", "WELL, ANYWAY, WE SAVED THE TRACTOR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WATCHING_THE_WATCHMAN, page="10",
            setting="Donald has scared off a gang of thieves by talking in his sleep",
            balloons=(
                QuoteBalloon("nephews", "WELL, GENTS, THAT PROVES WHAT I'VE ALWAYS SAID!"),
                QuoteBalloon("nephews", "WHAT'S THAT?"),
                QuoteBalloon("nephews", "THAT WHEN THE HORSESHOES WERE BEING HANDED OUT, UNCA' DONALD WAS THERE WITH THE CAVALRY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DARKEST_AFRICA, page="19",
            setting="on the hunt for a rare butterfly",
            balloons=(
                QuoteBalloon("nephews", "HAS UNCA' DONALD GONE LOONEY?"),
                QuoteBalloon("nephews", "HE HAS BUTTERFLIES IN HIS BELFRY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="25",
            setting="in a secret passage of the castle",
            balloons=(
                QuoteBalloon("nephews", "WOW! IT'S DAMP IN HERE AND FULL OF SPIDERS!"),
                QuoteBalloon("nephews", "WHAT DID YOU EXPECT — AIR CONDITIONING?"),
            ),
        ),
        QuoteEntry(
            title=Titles.ROCKET_RACE_TO_THE_MOON, page="3",
            setting="Donald is off to the moon",
            balloons=(
                QuoteBalloon("Dewey", "UNCA' DONALD CAN'T GET HIMSELF KILLED WITHOUT OUR HELP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PEARLS_OF_WISDOM, page="5",
            setting="the last one sent Donald diving for more",
            balloons=(
                QuoteBalloon("Dewey", "YES! THAT THE NEXT TIME WE FIND A PEARL WE'LL GIVE IT BACK TO THE OYSTER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PEARLS_OF_WISDOM, page="7",
            setting="Donald is under water, and no air is being pumped",
            balloons=(
                QuoteBalloon("Dewey", "I'VE SEEN HIM TALK FIVE MINUTES WITHOUT TAKING A BREATH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_IN_THE_ANDES, page="31",
            setting="coming home with the square chickens",
            balloons=(
                QuoteBalloon("Donald", "WELL, THE EXPEDITION IS A SUCCESS! THANKS TO THE COURAGE AND BRAINS OF ONE DONALD DUCK!"),
                QuoteBalloon("nephews", "AND A FEW WADS OF BUBBLE GUM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="9",
            setting="Captain Donald is out to sea in more ways than one",
            balloons=(
                QuoteBalloon("Donald", "RUN UP THE FOREGALLANT MAINBRACE — AND CALL ME SIR!"),
                QuoteBalloon("nephews", "YOU'RE DRIFTING ONTO A SANDBAR, SIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MANAGING_THE_ECHO_SYSTEM, page="2",
            setting="Donald tries out an echo; the nephews are being paid to be it",
            balloons=(
                QuoteBalloon("Donald", "HUEY, DEWEY, AND LOUIE ARE PANTYWAISTS!"),
                QuoteBalloon("nephews", "HUEY, DEWEY, AND LOUIE ARE (CHOKE!) PANTYWAISTS! GRRR!", page="3"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="23",
            setting="they have learned that a zombie recovers after several centuries",
            balloons=(
                QuoteBalloon("Dewey", "WELL, WELL, BOMBIE! WE THOUGHT YOU WERE HOPELESS, BUT YOU TURN OUT TO BE A MAN WITH A FUTURE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SUPER_SNOOPER, page="10",
            setting="Donald has been thinking he was a comic-book hero",
            balloons=(
                QuoteBalloon("nephews", "KIDS SHOULD KNOW BETTER THAN TO LEAVE FANTASTIC STORIES LYING AROUND WHERE THEIR PARENTS CAN READ THEM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE, page="2",
            setting="frogs' legs are three dollars a serving",
            balloons=(
                QuoteBalloon("Donald", "PHOOEY! I GOT MY MOUTH ALL SET FOR FROGS' LEGS, AND I'M GOING TO HAVE FROGS' LEGS!"),
                QuoteBalloon("nephews", "AREN'T YOU FORGETTING THAT YOUR MOUTH IS BIGGER THAN YOUR BANK ROLL?"),
            ),
        ),
        QuoteEntry(
            title=Titles.VACATION_TIME, page="6",
            setting="the first morning of a camping trip",
            balloons=(
                QuoteBalloon("Donald", "RISE AND SHINE, KIDS! IT'S LATE! FOUR O'CLOCK IN THE MORNING!"),
                QuoteBalloon("nephews", "WHAT'S DOING — AN ECLIPSE OF THE MOON?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_STAR_GENERALS, page="4",
            setting="Donald has made what he calls an early-American log canoe",
            balloons=(
                QuoteBalloon("Dewey", "FIRST GUY THAT RIDES IN IT WILL BE A LATE AMERICAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRUANT_NEPHEWS_THE, page="1",
            setting="the last day of the holidays",
            balloons=(
                QuoteBalloon("Huey", "KIDS HAVE TO GO TO SCHOOL TO LEARN HOW TO BE SMART! THEY TELL US!"),
                QuoteBalloon("Louie", "BUT WE'RE ALREADY SMART!"),
                QuoteBalloon("Dewey", "SO WHY WASTE OUR TIME GOING TO SCHOOL?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRUANT_NEPHEWS_THE, page="3",
            setting="the bus barn, their uncle and their teacher are all in sight",
            balloons=(
                QuoteBalloon("Dewey", "FIVE MINUTES WE'VE BEEN PLAYING HOOKEY, AND ALREADY WE'RE SURROUNDED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GILDED_MAN_THE, page="1",
            setting="their uncle won't take them to a movie",
            balloons=(
                QuoteBalloon("nephews", "YOU'RE ALWAYS WORKING ON THAT OLD COLLECTION! WHY DON'T YOU FIND A BETTER WAY TO WASTE YOUR TIME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRICK_OR_TREAT, page="9",
            setting="a witch needs whiskers from a billy goat",
            balloons=(
                QuoteBalloon("Louie", "I REGRET THAT I HAVE BUT ONE SHIRTTAIL TO GIVE TO MY COUNTRY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BEE_BUMBLES, page="8",
            setting="reporting on their beehive",
            balloons=(
                QuoteBalloon("nephews", "AND THEY'VE BEEN GOOD BEES! THEY HAVEN'T STUNG ANYBODY BUT THE PEOPLE ON THIS BLOCK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HAMMY_CAMEL_THE, page="2",
            setting="the nephews have given him a camel for Christmas",
            balloons=(
                QuoteBalloon("Donald", "BUT DIDN'T HE COST A LOT OF MONEY?"),
                QuoteBalloon("nephews", "ONLY FIFTY CENTS! IF WE'D HAD TWO DOLLARS, WE COULD HAVE BOUGHT AN ELEPHANT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PRICE_OF_FAME_THE, page="2",
            setting="the nephews would like Donald to be more than a delivery boy",
            balloons=(
                QuoteBalloon("Dewey", "WE HAVEN'T BEEN ABLE TO INSULT HIM INTO IMPROVING HIS WAY OF LIFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PRICE_OF_FAME_THE, page="8",
            setting="Donald has tried singing, the tuba and the drums",
            balloons=(
                QuoteBalloon("nephews", "I'M SURE UNCA DONALD HAS WHAT IT TAKES TO BE GREAT!"),
                QuoteBalloon("nephews", "THAT'S RIGHT — BUT WHAT AT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIDGETS_MADNESS, page="5",
            setting="Donald's first day as a racing driver",
            balloons=(
                QuoteBalloon("Dewey", "IT LOOKS LIKE UNCA DONALD'S GOING TO BE THE FIRST DRIVER THAT STARTED IN MIDGETS AND WORKED DOWN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="18",
            setting="the villagers have dropped everything to wait for bottle caps",
            balloons=(
                QuoteBalloon("Scrooge", "PURSUING FALSE WEALTH! MEN HAVE DONE THAT STUPID THING SINCE THE BEGINNING OF TIME!"),
                QuoteBalloon("Dewey", "YOU'VE PURSUED A LITTLE WEALTH IN YOUR TIME, TOO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRAVELLING_TRUANTS, page="1",
            setting="school starts tomorrow",
            balloons=(
                QuoteBalloon("Louie", "WHAT A WASTE OF TIME, WHEN WE ALREADY KNOW MORE THAN MOST TEACHERS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RANTS_ABOUT_ANTS, page="2",
            setting="Donald told them to learn from the ants, which are asleep for the winter",
            balloons=(
                QuoteBalloon("Dewey", "YEAH! WE WORK ALL YEAR! ANTS LOAF ALL WINTER!"),
                QuoteBalloon("Louie", "YET WE CALL THEM INDUSTRIOUS!"),
                QuoteBalloon("Huey", "THE ANTS MUST LAUGH AND LAUGH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="7",
            setting="the man has been marooned for months",
            balloons=(
                QuoteBalloon("Scrooge", "WHAT DO YOU MEAN — POOR, POOR SAILOR?"),
                QuoteBalloon("nephews", "THINK OF BEING RESCUED BY SOMEONE WHO HAS NOTHING TO EAT BUT CABBAGE!"),
                QuoteBalloon("Scrooge", "WELL, IF HE DOESN'T LIKE MY COOKING, HE CAN WAIT FOR THE NEXT BOAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="8",
            setting="landing on a dangerous island",
            balloons=(
                QuoteBalloon("Donald", "YOU KIDS STAY AND GUARD THE BOAT! THIS IS A JOB FOR STRONG, BRAVE MEN!"),
                QuoteBalloon("Huey", "IN THAT CASE, YOU'RE BOTH IMPOSTORS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GHOST_SHERIFF_OF_LAST_GASP_THE, page="5",
            setting="Donald is off to look for a ghost's headquarters",
            balloons=(
                QuoteBalloon("Huey", "YOU GO! WE'LL STAY HERE AND CHEER YOU ON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_STEAMBOAT_RACE_THE, page="14",
            setting="the steamboat race",
            balloons=(
                QuoteBalloon("Scrooge", "LOUIE, THAT BOILER IS LEAKING BADLY! DOES THE JUNIOR WOODCHUCKS' GUIDE BOOK SAY WHAT TO DO ABOUT BOILERS IN THAT CONDITION?"),
                QuoteBalloon("Louie", "IT SAYS TO JUMP OVERBOARD AND SWIM FOR YOUR LIFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RICHES_RICHES_EVERYWHERE, page="8",
            setting="there are footprints at the water hole",
            balloons=(
                QuoteBalloon("Huey", "IF THERE'S NOBODY BUT US HERE, SOME OF THE KANGAROOS HAVE TAKEN TO WEARING SHOES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THREE_UN_DUCKS, page="1",
            setting="they have taken their last bath",
            balloons=(
                QuoteBalloon("Huey", "DIRT IS GOOD FOR PEOPLE!"),
                QuoteBalloon("Dewey", "YES! LOOK AT WHAT IT DOES FOR PLANTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THREE_UN_DUCKS, page="1",
            setting="they have sworn never to wash again",
            balloons=(
                QuoteBalloon("Huey", "SHOULDN'T WE HAVE DELAYED THIS DEATHLESS VOW UNTIL AFTER CHRISTMAS?"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLYMPIC_HOPEFUL_THE, page="1",
            setting="Donald wants to try out for the Olympic team",
            balloons=(
                QuoteBalloon("Louie", "YOU'RE NO GOOD AT ANYTHING — UNLESS IT'S EATING!"),
                QuoteBalloon("Dewey", "AND YOU'RE NOT EVEN A STAR AT THAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_FLEECING_THE, page="28",
            setting="Scrooge has walked into the dragon's mouth",
            balloons=(
                QuoteBalloon("Donald", "GREAT CAESAR'S GHOST! UNCLE SCROOGE DISAPPEARED INTO THIN AIR!"),
                QuoteBalloon("Dewey", "NOPE! THAT ISN'T WHAT HE DISAPPEARED INTO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOPHER_GOOF_UPS, page="1",
            setting="he is planting a very small tree",
            balloons=(
                QuoteBalloon("Donald", "A TREE! WHAT ELSE WOULD YOU CALL THIS SPREADING SAPLING?"),
                QuoteBalloon("Louie", "A HAT RACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOPHER_GOOF_UPS, page="4",
            setting="the gophers have won again",
            balloons=(
                QuoteBalloon("nephews", "DON'T THROW SUCH A TANTRUM, UNCA DONALD! AFTER ALL, THEY ONLY OUTSMARTED YOU BADLY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_THE, page="1",
            setting="he is reading a book by a great thinker",
            balloons=(
                QuoteBalloon("Donald", "LISTEN A MINUTE TO THESE WORDS OF WISDOM BY PROF. BLABAWAY UTTERBUNK!"),
                QuoteBalloon("nephews", "CAN YOU MAKE IT HALF A MINUTE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.FAULTY_FORTUNE, page="2",
            setting="Scrooge is the owner of one square inch of land",
            balloons=(
                QuoteBalloon("Dewey", "IF I HAD A SQUARE INCH OF LAND, I'D BUILD A HOUSE ON IT AND RENT ROOMS TO BOLL WEEVILS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FAULTY_FORTUNE, page="7",
            setting="he sent the nephews around the country, buying",
            balloons=(
                QuoteBalloon("Scrooge", "YOU EAGER BEAVERS! YOU'VE SPENT TWO MILLION DOLLARS! YOU'RE FIRED!"),
                QuoteBalloon("nephews", "GOLLY! AND WE WANTED TO SEE IDAHO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHT_IN_SHINING_ARMOR, page="3",
            setting="he has rented a suit of armor",
            balloons=(
                QuoteBalloon("Donald", "A KNIGHT IN FULL REGALIA WAS A SIGHT TO RAISE MEN'S HEARTS!"),
                QuoteBalloon("nephews", "IN THIS DAY AND AGE HE'D RAISE MEN'S EYEBROWS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHT_IN_SHINING_ARMOR, page="4",
            setting="Donald is going to a party in a suit of armor",
            balloons=(
                QuoteBalloon("Huey", "YOU'RE A METAL MISFIT IN A WORLD THAT'S GONE NYLON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FEARSOME_FLOWERS, page="5",
            setting="Donald has taken up gardening",
            balloons=(
                QuoteBalloon("nephews", "THERE'S NOTHING WORSE IN A GARDEN THAN A GREENHORN WITH A GREEN THUMB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FEARSOME_FLOWERS, page="10",
            setting="a plant has caught Donald",
            balloons=(
                QuoteBalloon("nephews", "AFTER ALL THESE YEARS OF SMELLING FLOWERS YOU'VE JUST MET A FLOWER THAT WANTS TO SMELL YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_OF_THE_PYGMY_INDIANS, page="4",
            setting="he came to the wilds to get away from factories",
            balloons=(
                QuoteBalloon("Scrooge", "I'M SORRY, BOYS! I LOOK AT ALL THESE RAW MATERIALS AND FORGET MYSELF!"),
                QuoteBalloon("nephews", "WELL, REMEMBER WHAT RAW MATERIALS DID TO DUCKBURG!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FORBIDDEN_VALLEY, page="11",
            setting="Donald will not turn back from the jungle, with the pickle crop to save",
            balloons=(
                QuoteBalloon("nephews", "YOU WON'T BE ALONE, UNCA DONALD! WE'RE WITH YOU TO THE LAST CUCUMBER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TENDERFOOT_TRAP_THE, page="1",
            setting="he means to win a contest for catching wild burros",
            balloons=(
                QuoteBalloon("Donald", "THEY HAVEN'T A CHANCE! I'VE BEEN READING EXPERT ADVICE ON HOW TO CATCH BURROS!"),
                QuoteBalloon("Louie", "WHILE YOU'VE BEEN READING, THE DESERT RATS HAVE BEEN PRACTICING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WISHING_STONE_ISLAND, page="5",
            setting="their April Fool joke has led Donald to sell the house",
            balloons=(
                QuoteBalloon("nephews", "LET'S JUST STAND HERE A MINUTE AND LET THE CALAMITY SINK IN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HALF_BAKED_BAKER_THE, page="2",
            setting="they see smoke coming out of the bakery",
            balloons=(
                QuoteBalloon("Huey", "I'LL SAVE THE CHOCOLATE ECLAIRS!"),
                QuoteBalloon("Dewey", "I'LL SAVE THE BANANA CREAM PIES!"),
                QuoteBalloon("Louie", "HOLD ON! ISN'T ANY OF US GOING TO SAVE THE PEOPLE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.DRAMATIC_DONALD, page="1",
            setting="he wants to go on the stage",
            balloons=(
                QuoteBalloon("Donald", "ALL I NEED IS A CHANCE TO PROVE THAT I CAN ACT!"),
                QuoteBalloon("nephews", "YOU COULD HIRE A HALL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.NOBLE_PORPOISES, page="9",
            setting="during a day's fishing for porpoises",
            balloons=(
                QuoteBalloon("nephews", "I NEVER KNEW ONE DUCK COULD CAUSE SO MUCH TROUBLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PRIZE_OF_PIZARRO_THE, page="2",
            setting="the mayor and the councilmen all want to climb aboard an old Spanish galleon",
            balloons=(
                QuoteBalloon("nephews", "IF KIDS ARE EVER GOING TO SEE THIS GALLEON, THEY'LL HAVE TO FENCE IT OFF FROM THE GROWNUPS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WAX_MUSEUM_THE, page="2",
            setting="Donald has found a job as a night watchman",
            balloons=(
                QuoteBalloon("Huey", "WHO IS THE OTHER WATCHMAN, UNCA DONALD?"),
                QuoteBalloon("Donald", "NO OTHER! WHY WOULD THERE BE ANOTHER WATCHMAN?"),
                QuoteBalloon("nephews", "TO KEEP YOU AWAKE! HA! HA! HA! HA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WAX_MUSEUM_THE, page="4",
            setting="Donald reports for work as a night watchman",
            balloons=(
                QuoteBalloon("other:the museum manager", "YOU DON'T LOOK VERY ALERT TO ME, DUCK!"),
                QuoteBalloon("nephews", "THAT'S JUST HIS MANNER, SIR! HE ISN'T THE NERVOUS TYPE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="12",
            setting="he has hidden his money inside some trees",
            balloons=(
                QuoteBalloon("Scrooge", "I'VE GOT TO PIN A MEDAL ON MYSELF! THIS TREE-BORING IDEA IS THE CLEVEREST STUNT SINCE THE INVENTION OF BANKING!"),
                QuoteBalloon("Louie", "WOODPECKERS THOUGHT OF IT THOUSANDS OF YEARS AGO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FROGGY_FARMER, page="2",
            setting="Donald is raising frogs, to sell their legs",
            balloons=(
                QuoteBalloon("nephews", "IT TAKES OUR UNCA DONALD TO GET RICH THE SLOW WAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_LOCH, page="3",
            setting="Donald has taken them abroad, to photograph a wonder of the world",
            balloons=(
                QuoteBalloon("Dewey", "I FORGOT TO ASK THE CUSTOMS OFFICER WHAT COUNTRY THIS IS WE'VE LANDED IN!"),
                QuoteBalloon("Huey", "IT DOESN'T MATTER! WE'RE STUCK WITH IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CLOTHES_MAKE_THE_DUCK, page="3",
            setting="Daisy wants Uncle Scrooge to come to her club party, in formal clothes",
            balloons=(
                QuoteBalloon("Dewey", "IMAGINE UNCA SCROOGE BUYING A COSTLY CUT-AWAY COAT TO GO TO A PARTY!"),
                QuoteBalloon("Louie", "IT WOULD SPOIL HIS WHOLE EVENING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STRANGER_THAN_FICTION, page="9",
            setting="cured of science fiction, by Donald coming home with an alligator's teeth",
            balloons=(
                QuoteBalloon("nephews", "WE'RE CURED, UNCA DONALD! WE'LL NEVER READ SCIENCE FICTION STORIES AGAIN!"),
                QuoteBalloon("nephews", "NEVER, NEVER, NEVER! THEY'RE TOO TAME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BOAT_BUSTER, page="1",
            setting="Uncle Scrooge and a rival are shouting at each other",
            balloons=(
                QuoteBalloon("Donald", "I LIKE THE SPIRITED WAY THESE OIL BILLIONAIRES ARGUE THEIR DIFFERENCES!"),
                QuoteBalloon("Huey", "LIKE GENTLEMEN OF THE OLD SCHOOL — THE PRE-STONE AGE SCHOOL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIDAS_TOUCH_THE, page="16",
            setting="Magica is about to melt Uncle Scrooge's first dime, and he and Donald are in danger",
            balloons=(
                QuoteBalloon("Dewey", "PHOOEY ON A DIME! WE'VE GOT KINFOLKS TO SAVE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MOVIE_MAD, page="3",
            setting="their uncle and his movie camera",
            balloons=(
                QuoteBalloon("nephews", "HE WOULDN'T FILM US WHEN WE LOOKED GOOD! BUT THE MINUTE WE'RE DISGRACED, HE'S AFTER US, GRINDING FILM BY THE YARD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOG_JOCKEY, page="3",
            setting="Donald is doing a cousin a favor",
            balloons=(
                QuoteBalloon("Donald", "I-I GUESS MAYBE COUSIN WHITEWATER WOULD HELP ME IF I WAS IN A JAM!"),
                QuoteBalloon("Huey", "SOMEHOW, YOUR COUSINS ARE NEVER AROUND AT SUCH TIMES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLE_OF_GOLDEN_GEESE, page="23",
            setting="he has a flock of golden geese",
            balloons=(
                QuoteBalloon("Scrooge", "I'LL HAVE QUITE A PROBLEM STORING ALL THE MONEY I'LL MAKE WITH THESE GEESE!"),
                QuoteBalloon("nephews", "YOU SURE HAVE AWFUL TROUBLES, UNCA SCROOGE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="13",
            setting="they cannot make the ship's radio work",
            balloons=(
                QuoteBalloon("nephews", "I BEGIN TO SEE WHY RADIO OPERATORS GO TO SCHOOL FOR TWO YEARS!"),
            ),
        ),
    ),
    QuoteTheme.ROGUES: (
        QuoteEntry(
            title=Titles.DONALDS_BAY_LOT, page="1",
            setting="he has bought a house by the sea without looking at it",
            balloons=(
                QuoteBalloon("Donald", "AW, I'M SURE THE PLACE IS EVERYTHING HE SAYS IT IS! DIDN'T YOU NOTICE THAT HIS NAME IS HONEST HAL?"),
            ),
        ),
        QuoteEntry(
            title=Titles.FROZEN_GOLD, page="10",
            setting="a claim jumper leaves Donald tied to a tree in the Alaskan snow",
            balloons=(
                QuoteBalloon("other:Foxy Pete", "GOOD LUCK, BRIGHT EYES! I HOPE YOU DON'T FROSTBITE BADLY — OR DO I?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="22",
            setting="asked why he frightens people off the river",
            balloons=(
                QuoteBalloon("other:the man in the submarine", "WHY? .. WHY DO PEOPLE DANCE? BECAUSE THEY LIKE TO! IT AMUSES THEM! ... I LIKE TO SCARE PEOPLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SWIMMING_SWINDLERS, page="1",
            setting="his advice to the nephews on winning a race",
            balloons=(
                QuoteBalloon("other:Butch", "CHEATIN'! DAT'S WHAT DUMB JOES CALL IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SWIMMING_SWINDLERS, page="6",
            setting="the nephews have tried cheating, and lost",
            balloons=(
                QuoteBalloon("other:Butch", "DA TROUBLE WIT YOUSE JOES IS DAT YUH AIN'T MEAN ENOUGH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="3",
            setting="Donald rides out",
            balloons=(
                QuoteBalloon("other:townsman", "HO HUM! ANOTHER DEPITTY GOIN' AFTER THE RUSTLERS!"),
                QuoteBalloon("other:townsman", "HE'S THE FIFTH! THE OTHER FOUR NEVER CAME BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="5",
            setting="a rustler, on the lawmen sent after him",
            balloons=(
                QuoteBalloon("other:Blacksnake McQuirt", "THERE'S SOMETHING FUNNY ABOUT THE DEPUTIES THAT SHERIFF APPOINTS! I'VE CAUGHT EVERY ONE OF 'EM STEALIN' MY CALVES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_CHRISTMAS_TREE_THE, page="9",
            setting="a witch who blows up Christmas trees",
            balloons=(
                QuoteBalloon("other:the witch", "CHRISTMAS TREES ARE THE GATHERING PLACES OF HAPPY PEOPLE — AND I HATE HAPPY PEOPLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PLENTY_OF_PETS, page="9",
            setting="a burglar has met the nephews' pets",
            balloons=(
                QuoteBalloon("Black Mask Burglar", "TRAPPED! CORNERED LIKE I WUZ A DERNED CRIMINAL, OR SOMETHIN'!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_ANCIENT_PERSIA, page="6",
            setting="a mad scientist is flying them to Persia",
            balloons=(
                QuoteBalloon("The Mad Scientist", "AND I WILL KNOW THE ANSWER TO THE WEIRDEST RIDDLE OF THE ANCIENT WORLD! I WILL BE THE FIRST MAN TO TURN THE HEREAFTER INTO LAST WEEK!"),
                QuoteBalloon("Dewey", "I WISH HE'D TURN TODAY INTO YESTERDAY! I SURE MISS MY SUPPER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_ANCIENT_PERSIA, page="21",
            setting="he has found the stuff that turns people to dust",
            balloons=(
                QuoteBalloon("The Mad Scientist", "AT LAST I CAN DO AWAY WITH EVERYBODY, AND HAVE THE WHOLE WORLD TO BE ALONE IN — YAAAAAAAA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="30",
            setting="about to dive into Scrooge's money",
            balloons=(
                QuoteBalloon("The Beagle Boys", "LAST ONE IN'S AN HONEST MAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="7",
            setting="his client has just claimed North America",
            balloons=(
                QuoteBalloon("other:Sharky", 'HOCUS, LOCUS, JOCUS! WHICH MEANS, "TO THE LANDLORD BELONG THE DOORKNOBS!"'),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="19",
            setting="his client can't find the Golden Helmet",
            balloons=(
                QuoteBalloon("other:Sharky", "I SUGGEST THAT YOU SUE SOMEBODY — ANYBODY — FOR MILLIONS OF DOLLARS DAMAGES FOR YOUR DISAPPOINTMENT, SIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="27",
            setting="what Donald will do when he owns North America",
            balloons=(
                QuoteBalloon("Donald", "THE AIR! I'LL OWN THE ONE THING THAT NOBODY CAN DO WITHOUT!"),
                QuoteBalloon("Donald", "I'LL MAKE PEOPLE WEAR METERS ON THEIR CHESTS! AND EVERY BREATH THEY TAKE WILL COST 'EM MONEY!", page="28"),
                QuoteBalloon("other:Sharky", "AN EXCELLENT IDEA, SIR! A SIGH COULD COST A NICKEL — A GASP, A DIME!", page="28"),
            ),
        ),
        QuoteEntry(
            title=Titles.HYPNO_GUN_THE, page="5",
            setting="Scrooge has come to collect a dollar",
            balloons=(
                QuoteBalloon("Scrooge", "BUT I LOANED YOU A DOLLAR TO BUY A BOOK! DON'T YOU REMEMBER?"),
                QuoteBalloon("Rockjaw Bumrisk", "SURE, I REMEMBER! BUT I'VE READ THE BOOK! I DON'T NEED TO PAY YOU NOW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HORSERADISH_STORY_THE, page="15",
            setting="he hopes to take all that Scrooge owns",
            balloons=(
                QuoteBalloon("Chisel McSue", "HE CAN'T CHEAT ME OUT OF HIS FORTUNE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HORSERADISH_STORY_THE, page="17",
            setting="he has been told that sinking ships is illegal",
            balloons=(
                QuoteBalloon("Chisel McSue", "THE LAW! HAA! HAA! ... I OBEY THE LAW ONLY WHEN IT'S ON MY SIDE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WISPY_WILLIE, page="6",
            setting="Donald will not sell him his house",
            balloons=(
                QuoteBalloon("Scrooge", "FIRES AND FLOODS ARE AGAINST THE LAW! SCARING DONALD IS MY ONLY COURSE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="12",
            setting="asking for welfare",
            balloons=(
                QuoteBalloon("The Beagle Boys", "SINCE BANKS PUT IN BURGLAR ALARMS WE'VE HAD A HARD TIME MAKING ENDS MEET!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="17",
            setting="dying of thirst in the desert",
            balloons=(
                QuoteBalloon("The Beagle Boys", "I'M AT THE END OF MY ROPE! HOW ABOUT YOU?"),
                QuoteBalloon("The Beagle Boys", "I'VE BEEN AT THE END OF OTHER ROPES — BUT LET'S CHANGE THE SUBJECT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="26",
            setting="the Beagle Boys have found the Seven Cities",
            balloons=(
                QuoteBalloon("The Beagle Boys", "I WANT THAT STATUE FOR THE GARDEN OF MY MANSION!"),
                QuoteBalloon("The Beagle Boys", "YOU HAVEN'T GOT A MANSION!"),
                QuoteBalloon("The Beagle Boys", "I KNOW, BUT I'M GOING TO BUILD ONE — WITH DIAMOND DOORKNOBS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="25",
            setting="they are about to be rulers of the world",
            balloons=(
                QuoteBalloon("The Beagle Boys", "WE WILL HAVE ONE THOUSAND MANSIONS — WITH TWO THOUSAND BATHTUBS!"),
                QuoteBalloon("The Beagle Boys", "WHY THE BATHTUBS? WE BEAGLE BOYS NEVER TAKE BATHS!"),
                QuoteBalloon("The Beagle Boys", "THEY'RE TO HOLD OUR JEWELS, YOU UNCOUTH RUFFIAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="25",
            setting="they are planning to be rulers of the world",
            balloons=(
                QuoteBalloon("The Beagle Boys", "AND WHEN WE WANT PRUNES FOR BREAKFAST —"),
                QuoteBalloon("The Beagle Boys", "SHUT UP! WE HAD PRUNES FOR BREAKFAST EVERY MORNING IN PRISON! ARE YOU GETTING HOMESICK?"),
                QuoteBalloon("The Beagle Boys", "BUT I LIKE PRUNES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SMOKE_WRITER_IN_THE_SKY, page="9",
            setting="running for office",
            balloons=(
                QuoteBalloon("Scrooge", "AND I PROMISE, IF I'M ELECTED, TO BANISH SMOG FROM DUCKBURG, AND TO BE GOOD TO TAXPAYERS AND KIND TO LITTLE CHILDREN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="18",
            setting="Scrooge is about to jiggle his rival's ball of string out of a tree",
            balloons=(
                QuoteBalloon("Dewey", "UNCA SCROOGE! DON'T YOU DARE! THAT'S CHEATING!"),
                QuoteBalloon("Scrooge", "I KNOW! BUT, DOGGONE IT! THIS IS FOR A TITLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIGRATING_MILLIONS, page="3",
            setting="a new road is to go through the land under his money bin",
            balloons=(
                QuoteBalloon("Scrooge", "OKAY! I'LL BUY DUCKBURG AND MOVE THE WHOLE CITY FORTY MILES DOWN THE CREEK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_LONG_AGO, page="4",
            setting="as a sea captain of Queen Elizabeth's day, with a chest to bury",
            balloons=(
                QuoteBalloon("Scrooge", "WAG A CIVIL TONGUE, BO'SN PINTAIL! HER MAJESTY'S CAPTAINS NEVER TAKE LOOT — THEY TAKE WAR PRIZES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_BOOK_THE, page=None,
            setting="Scrooge is selling a book with a secret in it",
            balloons=(
                QuoteBalloon("other:the bookseller", "WAIT! WHERE'S THE SECRET? THERE'S NOTHING IN HERE BUT BLANK PAGES!"),
                QuoteBalloon("Scrooge", "NATURALLY! IF I TOLD YOU ANYTHING IT WOULDN'T BE A SECRET!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_KAKIMAW_COUNTRY, page="3",
            setting="Donald is taking him, at his expense, to meet some rain makers",
            balloons=(
                QuoteBalloon("Scrooge", "DOESN'T IT RAIN THERE WITHOUT ANY EXPERTS COAXING?"),
                QuoteBalloon("Donald", "I WOULDN'T BELIEVE SUCH WILD RUMORS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLD_BARGAIN_A, page="3",
            setting="bidding for the world's only bombastium",
            balloons=(
                QuoteBalloon("other:the Brutopian agent", "BUT I AM NOT THROUGH! MY COUNTRY, BRUTOPIA, BIDS ONE TRILLION DOLLARS AND ALL OF THE KITCHEN SINKS OF ITS HAPPY PEOPLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLD_BARGAIN_A, page="13",
            setting="he has come for Scrooge's bombastium",
            balloons=(
                QuoteBalloon("other:the Brutopian agent", "WHAT BRUTOPIA WANTS, BRUTOPIA TAKES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_OF_THE_PYGMY_INDIANS, page="2",
            setting="he wants to get away from the smoke of Duckburg",
            balloons=(
                QuoteBalloon("Scrooge", "I'M THROUGH WITH IT — EVEN THOUGH I AM THE GUY THAT STARTED ALL OF THOSE SMELLY INDUSTRIES!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MINES_OF_KING_SOLOMON_THE, page="23",
            setting="Uncle Scrooge is held up in the desert",
            balloons=(
                QuoteBalloon("Scrooge", "YOU ROUGHNECK HOBOES! WHAT DO YOU NEED MONEY FOR? WHAT WOULD YOU DO WITH IT?"),
                QuoteBalloon("other:El Jackal", "HA! HE THINKS WE HAVE NO TASTES!"),
                QuoteBalloon("other:a Bedouin", "ME — I'VE GOT EXPENSIVE TASTES! I'D TRAVEL! I'VE ALWAYS WANTED TO SEE THE CHICAGO STOCKYARDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MINES_OF_KING_SOLOMON_THE, page="24",
            setting="the bandit chief's men have all left him, to see the world",
            balloons=(
                QuoteBalloon("other:El Jackal", "THAT'S WHAT COMES OF KEEPING BAD COMPANY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="17",
            setting="they think there is oil under their land",
            balloons=(
                QuoteBalloon("The Beagle Boys", "WOULDN'T IT SHOCK GRANDPA IF WE BEAGLES GOT RICHER AT HONEST WORK THAN WE EVER DID AT OUR REGULAR TRADE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="24",
            setting="the Beagle Boys have found a fortune on their grandpa's land",
            balloons=(
                QuoteBalloon("other:Grandpa Beagle", "I NEVER OWNED IT! I JUST SQUATTED HERE AND RAN EVERYBODY ELSE AWAY!"),
                QuoteBalloon("The Beagle Boys", "OH, NO! NO! JUST FOR ONCE, GRANDPA, WE WISH YOU'D BEEN HONEST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STRANGE_SHIPWRECKS_THE, page="12",
            setting="they have taken over a lighthouse, to wreck ships",
            balloons=(
                QuoteBalloon("The Beagle Boys", "FIRST LEGAL JOB WE EVER HAD!"),
                QuoteBalloon("The Beagle Boys", "YESSIR! AND WE'RE JUST ABOUT TO MAKE IT PAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STRANGE_SHIPWRECKS_THE, page="15",
            setting="they plan how to spend the gold they are about to steal",
            balloons=(
                QuoteBalloon("The Beagle Boys", "I'M GOING TO BUILD A GOLD CHAIR WITH MINE! ONE I CAN FINISH MY DAYS IN — WARM AND COMFY!"),
                QuoteBalloon("The Beagle Boys", "YOU'LL FINISH YOUR DAYS IN A WARM CHAIR, ALL RIGHT — WITH A BUILT-IN HEATING SYSTEM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="3",
            setting="they mean to be first to a moon made of solid gold",
            balloons=(
                QuoteBalloon("The Beagle Boys", "THERE WON'T BE ANY COPS IN OUTER SPACE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_CHAMP_THE, page="16",
            setting="he has cheated, and may still lose",
            balloons=(
                QuoteBalloon("Flintheart Glomgold", "I'VE BETRAYED MY DEAR OLD MOTHER'S FONDEST HOPES! I'VE TURNED MYSELF INTO A SCOUNDREL — ALL TO WIN THE TITLE OF WORLD'S RICHEST DUCK! I'VE GOT TO WIN!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.HIS_HANDY_ANDY, page="1",
            setting="a millionaire at the start of a yacht race",
            balloons=(
                QuoteBalloon("other:Commodore Leadpipe J. Cinch", "I CAN'T MISS! EVERY MEMBER OF THE TIMING COMMITTEE OWES A NOTE AT MY BANK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="13",
            setting="they have a machine that can turn trees into anything",
            balloons=(
                QuoteBalloon("The Beagle Boys", "AND WITH THE MACHINERY IN THE AFTER SECTION WE COULD MAKE THE LUMBER INTO THINGS WE NEED!"),
                QuoteBalloon("The Beagle Boys", "YES! THINGS LIKE COOPS FOR STEALING CHICKENS!"),
                QuoteBalloon("The Beagle Boys", "AND PRY BARS FOR TIPPING OVER JAILS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="21",
            setting="they are off to jail again",
            balloons=(
                QuoteBalloon("The Beagle Boys", "OH, ME! I HOPE WE GET OUR OLD CELLS BACK AGAIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_OF_THE_WHISKERVILLES, page="7",
            setting="the last of an old Scottish family tells how he got on",
            balloons=(
                QuoteBalloon("other:Angus McWhisker", "THE WHISKERVILLES HAD ALWAYS BEEN POACHERS AND SHEEP THIEVES, SO I CHANGED MY NAME TO McWHISKER, AND BECAME A GENTLEMAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ALL_AT_SEA, page="7",
            setting="he is in disguise, and has run into a Beagle Boy in the dark",
            balloons=(
                QuoteBalloon("Scrooge", "(GULP!) I — I MEAN A — A POLICEMAN!"),
                QuoteBalloon("The Beagle Boys", "THERE'S ONE TIED UP IN THE ALLEY BACK THERE! BUT HE AIN'T RECEIVING VISITORS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THATS_NO_FABLE, page="2",
            setting="he wants cheap land in Florida, to build a city on",
            balloons=(
                QuoteBalloon("Scrooge", "IN A SWAMP! FORTY MILES FROM THE NEAREST ROAD!"),
                QuoteBalloon("other:J. Slick", "SURE! BUT WHO WANTS ROADS? IN FLORIDA PEOPLE USE BOATS!", page="3"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_MARINER_THE, page="9",
            setting="Gyro has caught a shipload of cod by ringing a school bell",
            balloons=(
                QuoteBalloon("Dewey", "WHAT WILL THEY LEARN IN YOUR SCHOOL?"),
                QuoteBalloon("Gyro", "HEH! THAT ONE SHOULDN'T TRUST EVERY GUY IN A MORTARBOARD HAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_IN_THE_HOLE, page="3",
            setting="there is a new janitor at his satellite factory",
            balloons=(
                QuoteBalloon("Scrooge", "WHY, HE HAS PAROLE PAPERS FROM FIVE DIFFERENT PRISONS SAYING HE'S JUST A WONDERFULLY GOOD BOY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILLIONS_IN_THE_HOLE, page="14",
            setting="to the ants that are about to eat them",
            balloons=(
                QuoteBalloon("The Beagle Boys", "WE'VE GOT TO REPORT TO OUR PROBATION OFFICER TOMORROW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MR_PRIVATE_EYE, page="10",
            setting="the Beagle Boys are hiding in a hot pie",
            balloons=(
                QuoteBalloon("The Beagle Boys", "OKAY! OKAY! WE DONE IT! WE'LL BE GLAD TO GO TO THE COOLER!"),
                QuoteBalloon("The Beagle Boys", "AND THE COOLER THE BETTER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GIFT_LION, page="2",
            setting="they have tapped the telephone at the money bin",
            balloons=(
                QuoteBalloon("The Beagle Boys", "AFTER TEN YEARS OF LISTENING TO SCROOGE'S PHONE CALLS WE FINALLY HEAR SOMETHING USEFUL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GIFT_LION, page="3",
            setting="they are on their way into the money bin",
            balloons=(
                QuoteBalloon("The Beagle Boys", "SHALL WE TAKE A BILLION DOLLARS OR JUST A FEW TRILLION?"),
                QuoteBalloon("The Beagle Boys", "WHICH IS THE MOST?"),
            ),
        ),
        QuoteEntry(
            title=Titles.NORTHEASTER_ON_CAPE_QUACK, page="2",
            setting="he wants to pull a lighthouse down",
            balloons=(
                QuoteBalloon("other:the chief", "WHAT NAVIGATORS? THE FEW OLD SALTHEADS WHO STILL STEER BY SHORE LIGHTS DESERVE TO GET WRECKED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DEEP_DOWN_DOINGS, page="7",
            setting="the treasure box that they dived for is empty",
            balloons=(
                QuoteBalloon("The Beagle Boys", "MAYBE OYSTERS CAME AND GOBBLED THEM UP!"),
                QuoteBalloon("The Beagle Boys", "OYSTERS DON'T LIKE POILS! OYSTERS HATE THEM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.UNSAFE_SAFE_THE, page="7",
            setting="they have been told to stop blowing up Uncle Scrooge's safe",
            balloons=(
                QuoteBalloon("other:Chief O'Teal", "BECAUSE A LITTLE OLD LADY ACROSS THE STREET HAS COMPLAINED ABOUT THE NOISE!"),
                QuoteBalloon("The Beagle Boys", "OUR UNION RULES WON'T LET US DISTURB LITTLE OLD LADIES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.UNSAFE_SAFE_THE, page="10",
            setting="Magica has asked to borrow every instrument in a music shop",
            balloons=(
                QuoteBalloon("other:the music merchant", "I DON'T LEND INSTRUMENTS TO JUST ANYBODY, MISS! WHAT'S YOUR NAME?"),
                QuoteBalloon("Magica De Spell", "MAGICA DE SPELL! SEE IF YOU CAN REMEMBER THAT WHEN YOU COME TO!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRICKY_EXPERIMENT, page="5",
            setting="they have cornered a tank full of million-dollar bills",
            balloons=(
                QuoteBalloon("The Beagle Boys", "NEVER HAVE WE BEAGLE BOYS BEEN NEARER TO HAVING GIANTISM OF THE POCKET BOOK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ODDBALL_ODYSSEY, page="6",
            setting="Magica, in disguise, is pretending to have a treasure for sale",
            balloons=(
                QuoteBalloon("Donald", "YOU SURE LOOK ENCHANTING MAM'SELLE."),
                QuoteBalloon("Magica De Spell", "I WORK AT IT, SIGNORS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUS_SEEKER_THE, page="5",
            setting="he wants a ruby that Uncle Scrooge is after",
            balloons=(
                QuoteBalloon("Porkman de Lardo", "IN THE CUTTHROAT GAME OF STATUS SEEKING, THERE ARE NO RULES! THAT OLD DUCK IS BUYING HIMSELF TROUBLE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FOR_OLD_DIMES_SAKE, page="5",
            setting="trying out her new weapon",
            balloons=(
                QuoteBalloon("Magica De Spell", "I, MAGICA DE SPELL, HAVE BECOME SO ORNERY THE WORLD WILL TREMBLE AT MY SLIGHTEST SCOWL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FOR_OLD_DIMES_SAKE, page="15",
            setting="she has turned herself into Uncle Scrooge",
            balloons=(
                QuoteBalloon("Magica De Spell", "POOF! LIKE THAT, I BECOME MY OWN WORST ENEMY! WHAT A GAG!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CASE_OF_THE_STICKY_MONEY_THE, page="18",
            setting="their supply of money has just been cut off",
            balloons=(
                QuoteBalloon("The Beagle Boys", "I WISH WE HADN'T SPENT SO MUCH OF WHAT WE'VE STOLEN!"),
                QuoteBalloon("The Beagle Boys", "I WISH WE HADN'T SPENT SO MUCH MORE THAN WE'VE STOLEN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CASE_OF_THE_STICKY_MONEY_THE, page="20",
            setting="the Beagle Boys are caught",
            balloons=(
                QuoteBalloon("The Beagle Boys", "(BOO, HOO, HOO!) NOW WE'LL BE SENT BACK TO PRISON TO BE REHABILITATED AGAIN! (BOO, HOO, HOO!)"),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="5",
            setting="they have been thrown out of a club after two weeks",
            balloons=(
                QuoteBalloon("other:Slyviper", "EVEN A SHORT FLING IN HIGH SOCIETY BEATS NOTHING, FOULCROOK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLE_OF_GOLDEN_GEESE, page="10",
            setting="to her crew",
            balloons=(
                QuoteBalloon("Magica De Spell", "AND WHEN WE GET THERE WE'LL DIVIDE THE LOOT EVENLY! SEE?"),
                QuoteBalloon("Magica De Spell", "ONE GOLDEN EGG FOR YOU SWABS, AND SIX GOLDEN EGGS FOR ME! HEE! HEE! HEE!"),
            ),
        ),
    ),
    QuoteTheme.WORDS: (
        QuoteEntry(
            title=Titles.RABBITS_FOOT_THE, page="1",
            setting="he reads aloud from a book on luck",
            balloons=(
                QuoteBalloon("Donald", '"GOOD LUCK IS A GIFT — NO MAN CAN SELL IT, AND NO MAN CAN BUY IT" ..... GREAT STUFF! GREAT STUFF!'),
            ),
        ),
        QuoteEntry(
            title=Titles.RABBITS_FOOT_THE, page="9",
            setting="a fireman, turning his hose on an escaped gorilla",
            balloons=(
                QuoteBalloon("other:a fireman", "NOTHING TAMES MAN OR BEAST LIKE A GOOD STREAM OF COLD WATER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS, page="4",
            setting="he has sworn to do good deeds, and the first two have gone badly",
            balloons=(
                QuoteBalloon("Donald", "LET'S GO INTO THE COUNTRY, WHERE CHANCES TO DO GOOD DEEDS WON'T COME SO CLOSE TOGETHER"),
            ),
        ),
        QuoteEntry(
            title=Titles.TOO_MANY_PETS, page="10",
            setting="to the nephews, who may keep their monkey after all",
            balloons=(
                QuoteBalloon("Donald", "NOW, DON'T THINK LIFE'S A SONG AND DANCE! GO TO THE BACK YARD AND THROW THOSE CANS INTO THE SALVAGE BOX!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_NEIGHBORS, page="1",
            setting="he and Neighbor Jones have just made peace",
            balloons=(
                QuoteBalloon("Donald", "IT'S A WONDERFUL FEELING TO BE ON FRIENDLY TERMS WITH ONE'S NEIGHBORS! WONDERFUL! WONDERFUL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAD_CHEMIST_THE, page="9",
            setting="he is flying past it in a rocket",
            balloons=(
                QuoteBalloon("Donald", "IF PEOPLE COULD SEE THIS VIEW OF THE MOON, THEY WOULDN'T SING SONGS ABOUT IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_SWAMP, page="2",
            setting="an old fisherman, to Donald, who won't waste his time on the Everglades",
            balloons=(
                QuoteBalloon("other:the old fisherman", "SUIT YOURSELF, SON! BUT HOW FAR WOULD COLUMBUS HAVE GONE IF HE'D BEEN AFRAID OF WASTING HIS TIME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_SWAMP, page="18",
            setting="one of the little men of the Everglades",
            balloons=(
                QuoteBalloon("Gneezles", "MEN MAY COME AND MEN MAY GO, BUT US GNEEZLES GO ON FOREVER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DAYS_AT_THE_LAZY_K, page="2",
            setting="on a wild colt that has just knocked him down",
            balloons=(
                QuoteBalloon("Donald", "WELL, HE'S GOIN' TO BE SLIGHTLY SURPRISED TO LEARN THAT THERE IS SWEETNESS AND LIGHT IN THIS OLD WORLD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_DOLLAR_DITHER, page="4",
            setting="he has found some money, and is going to ask a neighbor if it is hers",
            balloons=(
                QuoteBalloon("Donald", "PHOOEY! DOGS NEVER BITE BEARERS OF GOOD NEWS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_MONSTER_KITE, page="4",
            setting="he is about to shoot down the nephews' three kites with rockets",
            balloons=(
                QuoteBalloon("Donald", "REVENGE IS SWEET, BUT TRIPLE VENGEANCE IS CARAMEL SUNDAE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TERROR_OF_THE_RIVER_THE, page="12",
            setting="told of a sea serpent in his county",
            balloons=(
                QuoteBalloon("other:the sheriff", "OH, SURE! I RECKON YOU DID SEE A SEA SERPENT! BUT JUST SUPPOSE I SPENT THE TAXPAYERS' MONEY LOOKIN' FER HIM — AND I DIDN'T SEE HIM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BICEPS_BLUES, page="2",
            setting="Daisy has been admiring a weight lifter",
            balloons=(
                QuoteBalloon("Donald", "YOU'D THINK BRAINS DON'T MEAN A THING! ALL WOMEN WANT IS A MAN WITH THE STRENGTH OF A TRUCK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SANTAS_STORMY_VISIT, page="7",
            setting="a ship's captain has found the nephews' letter to Santa",
            balloons=(
                QuoteBalloon("other:the ship's captain", "COME ABOUT AND HEAD FOR LONELY ROCK LIGHTHOUSE! WE CAN'T LET SANTA CLAUS DOWN ON A NIGHT LIKE THIS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BILL_COLLECTORS_THE, page="2",
            setting="a bill collector, on his way to a gangster's door",
            balloons=(
                QuoteBalloon("Donald", "THE WAY TO DEAL WITH TOUGH GUYS IS TO BE JUST AS TOUGH AS THEY ARE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_ATOM_BOMB, page="10",
            setting="Donald has had enough of atom bombs",
            balloons=(
                QuoteBalloon("other:Professor Mollicule", "SURELY YOU'RE JOKING, PROF. DUCK! ... YOU CAN'T QUIT NOW! ALL MANKIND IS WAITING FOR YOUR NEXT BOMB!"),
                QuoteBalloon("Donald", "LET 'EM WAIT! IT'S A DANGEROUS BUSINESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PEACEFUL_HILLS_THE, page="1",
            setting="the nephews want to see a western",
            balloons=(
                QuoteBalloon("Donald", "BLOOD AND THUNDER MOVIES! BLAZING SIXGUNS! THUNDERING HOOVES! JUST ANOTHER REASON WHY PADDED CELLS ARE FULL OF NERVOUS WRECKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THREE_GOOD_LITTLE_DUCKS, page="1",
            setting="the nephews have not been good, and it is Christmas Eve",
            balloons=(
                QuoteBalloon("nephews", "OUR PAST HAS RUINED OUR FUTURE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RIVAL_BEACHCOMBERS, page="4",
            setting="he is watching the others dig",
            balloons=(
                QuoteBalloon("Gladstone", "ALL THINGS COME TO HIM WHO SITS AND WAITS! THAT'S MY SLOGAN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_IN_THE_ANDES, page="31",
            setting="on the people of Plain Awful, who have never seen the sun",
            balloons=(
                QuoteBalloon("nephews", "THEY GET THEIR WARMTH FROM VOLCANOES!"),
                QuoteBalloon("Donald", "AND FROM THEIR HEARTS! THEY HAD SO LITTLE OF ANYTHING, YET THEY WERE THE HAPPIEST PEOPLE WE HAVE EVER KNOWN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MANAGING_THE_ECHO_SYSTEM, page="10",
            setting="asked in public for seventy cents he owes his nephews",
            balloons=(
                QuoteBalloon("Donald", "I SEE THAT ECHOES AREN'T THE ONLY THINGS THAT COME BACK! BILL COLLECTORS, CATS, AND SINS COME BACK, TOO!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_ANCIENT_PERSIA, page="24",
            setting="he had warned them that curiosity killed the cat",
            balloons=(
                QuoteBalloon("Donald", "THE RIGHT KIND OF CURIOSITY PROBABLY SAVES A LOT OF CATS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.NO_SUCH_VARMINT, page="1",
            setting="on a street corner, watching the town go by",
            balloons=(
                QuoteBalloon("Louie", "SOME PEOPLE ARE GREAT PEOPLE, AND SOME ARE BUMS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_OLD_CALIFORNIA, page="2",
            setting="on the days of the great ranchos",
            balloons=(
                QuoteBalloon("Donald", "YES! THERE WAS PLENTY FOR EVERYBODY, AND NOBODY WANTED MUCH!"),
                QuoteBalloon("nephews", "WHY ISN'T IT STILL LIKE THAT, UNCA DONALD?"),
                QuoteBalloon("Donald", "WELL — IN 1848 GOLD WAS DISCOVERED IN CALIFORNIA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TROUBLE_WITH_DIMES_THE, page="8",
            setting="Donald has brought him ten thousand rare dimes",
            balloons=(
                QuoteBalloon("other:the coin dealer", "MY BOY, RARE COINS ARE LIKE POTATOES — THEY'RE ONLY VALUABLE WHEN THEY'RE SCARCE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THINK_BOX_BOLLIX_THE, page="4",
            setting="Donald says that people will laugh at them for helping Gyro",
            balloons=(
                QuoteBalloon("nephews", "PEOPLE SOON STOPPED TEASING EDISON AND MARCONI!"),
                QuoteBalloon("Donald", "BUT GYRO'S NO EDISON! HE'S JUST A HARMLESS CRACKPOT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="30",
            setting="adrift and starving, with the deed to North America",
            balloons=(
                QuoteBalloon("Donald", "SHARKY, I WONDER IF THERE ISN'T SUCH A THING AS PUNISHMENT!"),
                QuoteBalloon("other:Sharky", "NOT WITH A SMART LAWYER, SIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUSEBOAT_HOLIDAY, page="8",
            setting="his safe, quiet vacation on a houseboat",
            balloons=(
                QuoteBalloon("Donald", "MANKIND'S GENTLE DREAMS! HOW QUICKLY THEY TURN INTO NIGHTMARES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOBBLIN_GOBLINS, page="2",
            setting="he has invented a machine to outwit goblins",
            balloons=(
                QuoteBalloon("Gyro", "ALL TROUBLES ARE CAUSED BY GOBLINS — AND ON HALLOWEEN THEY WORK OVERTIME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FLIP_DECISION, page="2",
            setting="reading from his new book on Flipism",
            balloons=(
                QuoteBalloon("Donald", 'QUOTE: "LIFE IS BUT A GAMBLE! LET FLIPISM CHART YOUR RAMBLE." UNQUOTE!', THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FLIP_DECISION, page="7",
            setting="Donald chose his road by tossing a coin",
            balloons=(
                QuoteBalloon("other:the judge", "BUT I AM GOING TO FINE YOU FIFTY DOLLARS FOR LETTING A DIME DO YOUR THINKING FOR YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SOMETHIN_FISHY_HERE, page="2",
            setting="he believes his money has become worthless overnight",
            balloons=(
                QuoteBalloon("Scrooge", "WELL, THERE'S NO USE CRYING OVER BAD LUCK! I'LL GET A JOB AND START LIFE ALL OVER AGAIN!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.EASTER_ELECTION_THE, page="3",
            setting="Gladstone is giving candy to the voters",
            balloons=(
                QuoteBalloon("Donald", "I WAS GOING TO MAKE SPEECHES, BUT I SEE THAT I'LL HAVE TO CONDUCT MY CAMPAIGN ON A LOW LEVEL!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="7",
            setting="he wanted a raffle ticket, and has found one that somebody lost",
            balloons=(
                QuoteBalloon("Gladstone", "ISN'T THAT JUST MY LUCK! WHATEVER I WANT IS ALWAYS WAITING AROUND FOR ME TO PICK IT UP!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_STAIRS_THE, page="2",
            setting="he has tried to be friendly to strangers",
            balloons=(
                QuoteBalloon("Donald", "BRR! PEOPLE ARE SURE CRANKY THIS MORNING!"),
                QuoteBalloon("Scrooge", "THEY'RE ALWAYS CRANKY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HORSERADISH_STORY_THE, page="16",
            setting="adrift in a hurricane",
            balloons=(
                QuoteBalloon("Scrooge", "AT ANY RATE, WE'RE SAFE TILL THIS TUB SINKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HORSERADISH_STORY_THE, page="19",
            setting="on a raft in a hurricane, with a delivery to make",
            balloons=(
                QuoteBalloon("Scrooge", "YOU'RE RIGHT, NEPHEW! MY CASE IS HOPELESS! ... BUT I JUST HAVEN'T THE STRENGTH TO GIVE UP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_TROT_AT_ONE_WHISTLE, page="4",
            setting="he asked for turkey feed, and coconuts are all that he can get",
            balloons=(
                QuoteBalloon("Donald", "TEN THOUSAND TURKEYS PECKING COCONUTS! .... LET'S NOT THINK OF IT TILL WE HAVE TO FACE IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SALMON_DERBY, page="6",
            setting="Gladstone has just cost him a sixty-pound salmon",
            balloons=(
                QuoteBalloon("Donald", "OH, PHOOEY! WHAT'S THE USE OF TRYING TO EXPLAIN DISAPPOINTMENT TO A GUY WHO'S NEVER LOST ANYTHING IN HIS LIFE?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="19",
            setting="the villagers now have more bottle caps than they want",
            balloons=(
                QuoteBalloon("Scrooge", "SEE! THEY'VE DISCOVERED THAT THE REAL RICHES WERE THE ONES THEY'D HAD ALL ALONG!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="24",
            setting="on the people who built the Seven Cities",
            balloons=(
                QuoteBalloon("Donald", "POOR GUYS! ALL THEIR GOLD AND JEWELS COULDN'T BUY THEIR GOOD HEALTH BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="5",
            setting="he has been made the ship's cook",
            balloons=(
                QuoteBalloon("Scrooge", "SOME DAYS IT JUST DOESN'T PAY TO GET OUT OF BED!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERIOUS_STONE_RAY_THE, page="24",
            setting="an inventor who wants only to take the smell out of cabbage",
            balloons=(
                QuoteBalloon("Scrooge", "YOU'RE WASTING YOUR TIME WITH SCENTLESS CABBAGE, WHEN THAT RAY WOULD MAKE YOU MASTER OF THE WORLD!"),
                QuoteBalloon("The Cabbage Professor", "SURE! BUT THERE ARE TOO MANY MASTERS IN THE WORLD ALREADY, AND NOT ENOUGH FRIENDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="21",
            setting="Scrooge has lost his whole fortune",
            balloons=(
                QuoteBalloon("Donald", "CHEER UP, UNCLE SCROOGE! EVERYTHING WILL TURN OUT ALL RIGHT!"),
                QuoteBalloon("Scrooge", "YES! IN A HUNDRED YEARS, I WON'T CARE MORE OR LESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="19",
            setting="they must give up a reward to rescue Gladstone",
            balloons=(
                QuoteBalloon("Huey", "LIFE CAN BE VERY UNKIND!"),
            ),
        ),
        QuoteEntry(
            title=Titles.RICHES_RICHES_EVERYWHERE, page="4",
            setting="ninety miles from water",
            balloons=(
                QuoteBalloon("Scrooge", "CHEER UP! THE RICHEST TREASURES ARE ALWAYS IN THE POOREST PLACES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ICE_TAXIS_THE, page="4",
            setting="he has been spun around the ice on a sofa",
            balloons=(
                QuoteBalloon("other:the mayor", "IF I WERE SMART, I'D HAVE STAYED HOME IN BED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOPHER_GOOF_UPS, page="10",
            setting="on the back yard",
            balloons=(
                QuoteBalloon("nephews", "YOU LEAVE IT ALONE, AND IT WILL TAKE CARE OF ITSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="22",
            setting="from the Junior Woodchucks' Guide Book",
            balloons=(
                QuoteBalloon("Dewey", "AH! HERE IT IS UNDER \"DESPERATE DILEMMAS\"! IT SAYS, \"WHEN YOU CAN'T CLIMB OVER AN OBSTACLE, GO UNDER IT!\""),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="23",
            setting="crawling uphill under a blanket of moss",
            balloons=(
                QuoteBalloon("Scrooge", "I'VE JUST LEARNED WHY MOLES DON'T WEAR HIGH SILK HATS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WHALE_OF_A_STORY_A, page="7",
            setting="he has just poured a bucket of water down a whale's spout",
            balloons=(
                QuoteBalloon("Dewey", "HIGH ADVENTURE SOMETIMES HAS ITS BAD MOMENTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="1",
            setting="Donald wants to spend his money on an ice-cream soda",
            balloons=(
                QuoteBalloon("Scrooge", "YOU SHOULD NEVER PUT YOUR STOMACH AHEAD OF YOUR PURSE, MY BOY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="13",
            setting="he gave his rival a cup of coffee",
            balloons=(
                QuoteBalloon("Scrooge", "SEE HOW IT HELPS TO BE NICE TO PEOPLE — EVEN TO YOUR ENEMIES!"),
                QuoteBalloon("Scrooge", "THAT COFFEE I GAVE OLD FLINTY WAS LOADED WITH SLEEPING POWDER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIGRATING_MILLIONS, page="3",
            setting="the nephews want him to move with the times",
            balloons=(
                QuoteBalloon("Scrooge", "CHANGING TIMES! PROGRESS! FUTURE PLANNING! MALARKEY! I'M SICK OF THE TERMS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIGRATING_MILLIONS, page="5",
            setting="will Scrooge's money be safe on a mountain peak?",
            balloons=(
                QuoteBalloon("nephews", "WE DON'T KNOW, UNCA SCROOGE! BUT WE'RE SURE THAT IN THESE CHANGING DAYS YOU CAN NEVER GUESS WHAT WILL BE ALONG TOMORROW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHT_IN_SHINING_ARMOR, page="10",
            setting="Donald, in armor, has driven the lions back",
            balloons=(
                QuoteBalloon("other:a party guest", "THERE SEEMS TO BE MORE TO KNIGHTLINESS THAN JUST WEARING A SUIT OF BOILER IRON! THERE HAS TO BE SOMETHING INSIDE THE SUIT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PICNIC, page="2",
            setting="his first picnic",
            balloons=(
                QuoteBalloon("Gyro", "THE FIRST THING PICNICKERS DO, I SUPPOSE, IS SPREAD A CLOTH FOR THE PICNIC LUNCH!", THOUGHT),
                QuoteBalloon("Gyro", "NOPE! THE FIRST THING TO DO IS CLEAN UP THE MESS LEFT BY THE LAST PICNICKERS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SPECIAL_DELIVERY, page="3",
            setting="advice to the nephews on their first job",
            balloons=(
                QuoteBalloon("Donald", "LET NO GRASS GROW ON YOUR SIDEWALKS, NOR MOSS BETWEEN YOUR EARS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_OF_THE_PYGMY_INDIANS, page="18",
            setting="he will not believe that Scrooge has bought the land",
            balloons=(
                QuoteBalloon("other:the Peeweegah chief", "DID THE WINDS THAT BEND THE PINE TREES? DID THE SNOWS THAT FALL IN WINTER? DID THE RAIN SHOWER OR THE LIGHTNING SIGN AWAY THESE FORESTS TO YOU?"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="3",
            setting="he wants to be first in line for a job",
            balloons=(
                QuoteBalloon("Scrooge", "THERE'S MORE WAYS OF GETTING TO THE HEAD OF A LINE THAN STARTING AT THE TAIL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TITANIC_ANTS_THE, page="18",
            setting="the nephews have read out what a giant mole's greatest strength is",
            balloons=(
                QuoteBalloon("Donald", "NEVER MIND HIS GREATEST STRENGTH! WHAT'S HIS GREATEST WEAKNESS?"),
            ),
        ),
        QuoteEntry(
            title=Titles.PERSISTENT_POSTMAN_THE, page="4",
            setting="a miner has had the first letter of his life, an advertisement",
            balloons=(
                QuoteBalloon("other:Mr. Rockdust", "I HEV NEVER USED SOAP, BUT, SEEIN' AS THEY WERE GOOD ENOUGH TO WRITE, I'LL ORDER SOME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_WELL_THE, page="20",
            setting="the Beagle Boys have struck Uncle Scrooge's money, which he buried in the wrong place for want of new glasses",
            balloons=(
                QuoteBalloon("The Beagle Boys", "WHO SAID THAT HONESTY DOESN'T PAY?"),
                QuoteBalloon("Donald", "AND WHO SAID THAT STINGINESS DOES PAY? ... COME ON, UNCLE SCROOGE! ARE YOU WILLING TO BUY THOSE NEW GLASSES NOW?"),
            ),
        ),
        QuoteEntry(
            title=Titles.MILKMAN_THE, page="3",
            setting="a poor widow on his milk route cannot pay",
            balloons=(
                QuoteBalloon("Donald", "BUT LITTLE SICK DAUGHTERS NEED LOTS OF MILK — SO I GUESS THE TREATS ARE ON ME!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_FROGGIE_CATAPULT, page="2",
            setting="somebody is knocking at the door, in the storm",
            balloons=(
                QuoteBalloon("Donald", "BUT THIS IS A HURRICANE NIGHT, BOYS, AND EVERY HOUSE IS A PLACE OF REFUGE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="3",
            setting="the nephews want five dollars for a playground",
            balloons=(
                QuoteBalloon("Scrooge", "THAT'S WHAT'S WRONG WITH THE WORLD TODAY! TOO MANY PEOPLE SPEND ALL THEIR TIME HAVING FUN!"),
                QuoteBalloon("Donald", "FUN IS GOOD FOR KIDS!"),
                QuoteBalloon("Scrooge", "AND BESIDES THAT, THEY SPEND ALL THEIR MONEY HAVING FUN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="12",
            setting="on a fairy tale about an unselfish boy",
            balloons=(
                QuoteBalloon("Scrooge", "IN REAL LIFE, BEING UNSELFISH IS THE FASTEST WAY TO GO BROKE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FORBIDIUM_MONEY_BIN_THE, page="4",
            setting="he is locked out of his money bin, and Gyro has only a guess to offer",
            balloons=(
                QuoteBalloon("Scrooge", "A GUESS TO A MAN IN MY MESS IS AS GOOD AS A ROAD MAP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAGIC_INK_THE, page="1",
            setting="a salesman calls with some magic ink",
            balloons=(
                QuoteBalloon("other:the ink salesman", "BESIDES, I'M GOING TO LET YOU HAVE A FREE SAMPLE ON TRIAL!"),
                QuoteBalloon("Scrooge", "THERE'S A CATCH IN IT! THERE ALWAYS IS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LITTLEST_CHICKEN_THIEF_THE, page="2",
            setting="he wants to tame a coyote pup",
            balloons=(
                QuoteBalloon("Donald", "PLEASE, GRANDMA! I WANT TO SEE IF SWEETNESS AND PATIENCE WON'T DO WHAT THE BOOKS SAY THEY WILL DO!"),
                QuoteBalloon("Grandma Duck", "THE BOOK WRITERS NEVER TRIED THEIR IDEAS ON A COYOTE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_MOVER_THE, page="10",
            setting="a mynah bird has picked a fight with some eagles",
            balloons=(
                QuoteBalloon("other:the mynah bird", "I GUESS I HAD ONE PRUNE TOO MANY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FLYING_DUTCHMAN_THE, page="20",
            setting="they have found out how the Flying Dutchman sails against the wind",
            balloons=(
                QuoteBalloon("Huey", "SORT OF TAKES THE GLAMOR OUT OF AN OLD LEGEND, DOESN'T IT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.KRANKENSTEIN_GYRO, page="2",
            setting="he is trying to make a living thing out of chemicals",
            balloons=(
                QuoteBalloon("Gyro", "FUNNY HOW MANY OF THE THINGS THAT MAKE PEOPLE ALSO MAKE PLANTS AND INSECTS AND EVEN POTLIDS!", THOUGHT),
                QuoteBalloon("Gyro", "IT'S JUST A MATTER OF THE WAY THOSE THINGS ARE PUT TOGETHER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_CHAMP_THE, page="16",
            setting="he has been offered a way to shrink his rival's money",
            balloons=(
                QuoteBalloon("Scrooge", "I'LL WIN THE MONEY CHAMPIONSHIP FAIR, OR I WON'T WIN IT AT ALL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FIREFLY_TRACKER_THE, page="3",
            setting="nobody liked his latest invention",
            balloons=(
                QuoteBalloon("Gyro", "I'M BURNED OUT — LIKE THAT METEOR SHOOTING PAST IN THE SKY!", THOUGHT),
                QuoteBalloon("Gyro", "I WONDER WHERE OLD METEORS GO WHEN THEY'RE ALL BURNED OUT?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FLOATING_ISLAND_THE, page="1",
            setting="a satellite is going to show the world on television",
            balloons=(
                QuoteBalloon("nephews", "WHAT A TREAT TO BE ABLE TO SEE THINGS LIKE THAT FROM OUR EASY CHAIRS!"),
                QuoteBalloon("nephews", "WE'RE LUCKY, LUCKY DUCKS TO BE LIVING IN 1959!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS_THE, page="2",
            setting="Donald hopes for a favor in return",
            balloons=(
                QuoteBalloon("nephews", "YOU MUSTN'T THINK OF PAYMENT WHEN YOU DO GOOD DEEDS, UNCA DONALD! THAT MAKES THE DEEDS LOANS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS_THE, page="4",
            setting="he helped an old man across a bridge who did not want to cross it",
            balloons=(
                QuoteBalloon("Donald", "WELL, WE LIVE AND LEARN — TO MIND OUR OWN BUSINESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FUN_WHATS_THAT, page="6",
            setting="he and Uncle Scrooge are trying to have fun",
            balloons=(
                QuoteBalloon("Gyro", "IS THAT ALL THERE IS TO FISHING?"),
                QuoteBalloon("Scrooge", "NO! AFTER CATCHING THE FISH, YOU HAVE THE FUN OF CLEANING THEM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FUN_WHATS_THAT, page="6",
            setting="the country air has cured him",
            balloons=(
                QuoteBalloon("Scrooge", "SO ARE MINE, GYRO! WE MUST BE HAVING FUN WITHOUT KNOWING IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GAB_MUFFER_THE, page="2",
            setting="Gyro offers him a lawn mower that pushes itself",
            balloons=(
                QuoteBalloon("other:the grouch", "I DON'T WANT A LAWN MOWER, MISTER! A HAND SICKLE WAS GOOD ENOUGH FOR MY GRANDFATHER — IT'S GOOD ENOUGH FOR ME!"),
                QuoteBalloon("Gyro", "MAYBE I COULD INVENT A LONGER HANDLE, SIR, SO YOU WOULDN'T GET A BACKACHE STOOPING OVER!"),
                QuoteBalloon("other:the grouch", "A BACKACHE WAS GOOD ENOUGH FOR MY GRANDFATHER — IT'S GOOD ENOUGH FOR ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_OF_THE_WHISKERVILLES, page="1",
            setting="Uncle Scrooge wants to get into society",
            balloons=(
                QuoteBalloon("Donald", "TALK WINDILY ABOUT MODERN ART, AND PEOPLE THINK YOU HAVE CULTURE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTS_OF_THE_FLYING_SLEDS, page="2",
            setting="they are playing at knights, and Donald is being blamed for something they did",
            balloons=(
                QuoteBalloon("nephews", "NO! IF WE'RE GOING TO BE KNIGHTS PART OF THE TIME, WE'VE GOT TO BE KNIGHTS ALL OF THE TIME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTS_OF_THE_FLYING_SLEDS, page="6",
            setting="the nephews, as knights, are running away",
            balloons=(
                QuoteBalloon("Huey", "ISN'T THIS COWARDLY FLEEING A LITTLE UNKNIGHTLY?"),
                QuoteBalloon("Louie", "OF COURSE! BUT EVEN KNIGHTS HAVE TO DRAW THE LINE SOMEWHERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WANT_TO_BUY_AN_ISLAND, page="2",
            setting="a kindergarten teacher, on how to be a big business man",
            balloons=(
                QuoteBalloon("other:the teacher", "AND THAT IS THE LESSON YOU MUST REMEMBER AS YOU BECOME BIG BUSINESS MEN — NEVER BUY ANYTHING YOU CAN'T SEE FROM SOMEONE YOU DON'T KNOW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BEAR_TAMER_THE, page="2",
            setting="Gladstone needs help to win a title at his lodge",
            balloons=(
                QuoteBalloon("Gladstone", "THE ROYAL ORDER OF HORSESHOE KIDS IS CHOOSING A NEW KING OF LUCK, AND THE WINNER WILL BE THE FIRST MEMBER TO SUBDUE A BEAR BAREHANDED!"),
                QuoteBalloon("Gyro", "I'D JOIN ANOTHER LODGE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FRAIDY_FALCON_THE, page="3",
            setting="a gentle young falcon has been put out of falcon school",
            balloons=(
                QuoteBalloon("Huey", "THAT TRAINER TOSSED THIS LITTLE FELLOW OUT INTO THE CRUEL WORLD FOR MERELY BEING PLEASANT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWO_WAY_LUCK, page="1",
            setting="he drops in on his uncle",
            balloons=(
                QuoteBalloon("Donald", "HI, UNCLE SCROOGE! DID YOU READ THE PAPER THIS MORNING?"),
                QuoteBalloon("Scrooge", "NO, NEPHEWS — ONLY THE DATE LINE AND THE HOROSCOPE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SITTING_HIGH, page="6",
            setting="Donald has given up on fame",
            balloons=(
                QuoteBalloon("Louie", "DON'T GIVE UP, MEN! IT'S GIVING UP THAT MAKES NOBODIES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SITTING_HIGH, page="7",
            setting="he got his start as a flagpole sitter",
            balloons=(
                QuoteBalloon("other:Gasmore Gravytrain", "PEOPLE ELECTED ME TO THE SENATE! THEY FIGURED I WAS USED TO SITTING IN HIGH PLACES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_WIN, page="1",
            setting="Gyro would rather go fishing",
            balloons=(
                QuoteBalloon("other:a lady", "LOOK AT THE TREES AROUND THE LIBRARY, FOR INSTANCE! SURELY YOU CAN INVENT WAYS TO MAKE THEM LOOK BETTER!"),
                QuoteBalloon("Gyro", "THEY LOOK FINE TO ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYTHTIC_MYSTERY, page="13",
            setting="two strangers from a quiet little planet are shown Duckburg",
            balloons=(
                QuoteBalloon("other:Vulcan", "WHAT NOISE! WHAT SMOKE! WHAT CONFUSION!"),
                QuoteBalloon("other:Thor", "ADZOOKS! WHAT TRAFFIC JAMS! IS IT LIKE THIS ALL THE TIME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="11",
            setting="he can find no gold in hills that others have picked over",
            balloons=(
                QuoteBalloon("Scrooge", "COME ON, BOYS! THERE HAS TO BE SOME COUNTRY AHEAD SO WILD NOBODY'S CAUGHT UP TO IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="12",
            setting="he has dug for days where he once struck it rich, and found nothing",
            balloons=(
                QuoteBalloon("Scrooge", "I'VE GOT TO STOP AND REST, BOYS! I-I GUESS I'M NOT AS TOUGH AS I USED TO BE!"),
                QuoteBalloon("Scrooge", "OR AS GOOD A PROSPECTOR! MAYBE WHEN I FOUND MY FORTUNE, ANYBODY COULD GET RICH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="17",
            setting="his nephews had secretly buried some gold for him to find",
            balloons=(
                QuoteBalloon("Scrooge", "I DON'T MIND LOSING THE GOLD BOAT OR THE CONTEST, BOYS! IT'S THE FACT THAT YOU HAD TO HELP ME THAT HURTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MIDAS_TOUCH_THE, page="2",
            setting="a sorceress has come to his office",
            balloons=(
                QuoteBalloon("Scrooge", "OF COURSE! ANYONE WACKY ENOUGH TO THINK HERSELF A SORCERESS IS BOUND TO BE HARMLESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DUCKBURGS_DAY_OF_PERIL, page="2",
            setting="a giant robot is heading for town, and someone has called for a cannon",
            balloons=(
                QuoteBalloon("other:a crewman", "IT'S UNLAWFUL TO SHOOT CANNONS IN THE CITY LIMITS! HE'LL DESTROY DUCKBURG BEFORE WE CAN GET THE LAW REPEALED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CAVE_OF_ALI_BABA, page="2",
            setting="he has been told that the hill they are on was once a city",
            balloons=(
                QuoteBalloon("Dewey", "GOLLY! THIS MOUND OF DUST WAS HOUSES AND PALACES THAT PEOPLE LIVED IN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MERRY_FERRY, page="2",
            setting="the skipper of a small ferry",
            balloons=(
                QuoteBalloon("Donald", "MOTORBOATS! LIKE AUTOMOBILES PUT STREETCARS OUT OF BUSINESS, SO MOTORBOATS ARE PUTTING FERRIES IN THE JUNKYARD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MUCH_LUCK_MCDUCK, page="7",
            setting="Uncle Scrooge has found the makings of cement under the field where they play",
            balloons=(
                QuoteBalloon("nephews", "WE END UP WITH A CEMENT FACTORY ON OUR ONE-TIME PLAYGROUND!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_INVENTORS, page="1",
            setting="a publisher has sent him a book to try",
            balloons=(
                QuoteBalloon("Gyro", '"HOW TO GET ALONG WITH YOUR ENEMIES"! HA! I HAVE NO ENEMIES!', THOUGHT),
                QuoteBalloon("Gyro", "I'M TOO BUSY INVENTING THINGS TO EVEN HAVE FRIENDS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.WAY_OUT_YONDER, page="4",
            setting="everyone else is on a motorbike",
            balloons=(
                QuoteBalloon("Dewey", "THE DAYS OF FOOT-POWER PROSPECTING ARE GONE WITH THE DODOES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOG_JOCKEY, page="1",
            setting="Donald wants to look up a cousin",
            balloons=(
                QuoteBalloon("nephews", "AND, REMEMBER, WHEN MOST RELATIVES GREET YOU WITH THEIR HAND OUT, THEY EXPECT YOU TO PUT SOMETHING IN IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ODDBALL_ODYSSEY, page="16",
            setting="Magica has taken his first dime, and turned his nephews into animals",
            balloons=(
                QuoteBalloon("Scrooge", "MY NEPHEWS ARE LOST — ALL THAT I VALUED IN THE WORLD IS LOST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUS_SEEKER_THE, page="2",
            setting="of a guest in rags who owns a famous painting",
            balloons=(
                QuoteBalloon("Porkman de Lardo", "SOLD HIS MOTHER'S GOLD TEETH TO BUY THE PAINTING!"),
                QuoteBalloon("Scrooge", "AND NOW HE'S A PAUPER WITH A PAINTING — WHICH MAKES HIM IMPORTANT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.JINXED_JALOPY_RACE_THE, page="6",
            setting="he has a flat tire, and has fallen among the cans",
            balloons=(
                QuoteBalloon("other:the justice of the peace", "WIRE, CANS, BOTTLES, OLD TIRES, SHOES, JUNK! I NEVER REALIZED BEFORE HOW MUCH LITTER PEOPLE TOSS OUT ON THE HIGHWAY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="9",
            setting="to two rivals he has just forced down",
            balloons=(
                QuoteBalloon("Scrooge", "LET THAT BE A WARNING TO YOU CHISELERS — ALL'S FAIR IN LOVE AND ARCHEOLOGY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="9",
            setting="Donald is a reporter, with a story about Uncle Scrooge",
            balloons=(
                QuoteBalloon("Huey", "UNCA DONALD, UNCA SCROOGE MAY NOT WANT HIS STORY BALLYHOOED IN THE NEWSPAPERS!"),
                QuoteBalloon("Donald", "THAT'S JUST THE KIND OF STORIES THE READERS LIKE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAN_VERSUS_MACHINE, page="1",
            setting="an inventor who has had enough",
            balloons=(
                QuoteBalloon("Gyro", "MAN WAS MUCH BETTER OFF BEFORE HE HAD MECHANICAL HELPERS! I'M GOING TO ZOOM AWAY AND LIVE THE SIMPLE LIFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAN_VERSUS_MACHINE, page="4",
            setting="he has two robots to help him",
            balloons=(
                QuoteBalloon("other:the prospector", "I'M A SCIENTIST WHO CAME TO THE DESERT TO ESCAPE FROM MACHINES!"),
                QuoteBalloon("other:the prospector", "BUT I FOUND THE SIMPLE LIFE IS TOO HARD TO HANDLE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE, page="1",
            setting="his money bin has stood up to an earthquake",
            balloons=(
                QuoteBalloon("Scrooge", "IT ISN'T THE NATURAL MENACES THAT I FEAR, DONALD!"),
                QuoteBalloon("Scrooge", "IT'S THE SUPERNATURAL THAT GIVES ME DUCK PIMPLES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE, page="6",
            setting="told that a sorceress is robbing birds' nests",
            balloons=(
                QuoteBalloon("Scrooge", "FROM ROBBING BIRDS' NESTS TO ROBBING MONEY BINS IS ONLY A STEP!"),
            ),
        ),
    ),
    QuoteTheme.BLUE: (
        QuoteEntry(
            title=Titles.LIMBER_W_GUEST_RANCH_THE, page="1",
            setting="he has asked a dude ranch for its two liveliest horses",
            balloons=(
                QuoteBalloon("Donald", "ARE THOSE HORSES OR HAT RACKS?"),
                QuoteBalloon("other:the wrangler", "THEY'RE THE BEST WE HAVE, PODNER. THE ARMY DRAFTED ALL OUR MOUNTS UNDER 28 YEARS OF AGE"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCK_AND_THE_MUMMYS_RING, page="24",
            setting="the Bey of El Dagga works out that there are live people in his mummy cases",
            balloons=(
                QuoteBalloon("other:the Bey", "I DIDN'T ATTEND YARVARD UNIVERSITY WITHOUT LEARNING SOMETHING! MUMMIES DON'T EAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SNOW_FUN, page="4",
            setting="Donald has bought himself a pair of skis",
            balloons=(
                QuoteBalloon("Donald", "AH, SNOW! TO THEE AN ODE WE OWE! THY GLISTEN MAKES SPARKLES WHERE DIRT USED TO SHOW!"),
                QuoteBalloon("Louie", "STOP MAKING UP THAT AWFUL POETRY, AND COME ALONG!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PURLOINED_PUTTY_THE, page="5",
            setting="Neighbor Jones sits down to his dinner",
            balloons=(
                QuoteBalloon("Neighbor Jones", "I HATE DUCKS, BUT I LOVE CHICKEN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_CENTS_WORTH_OF_TROUBLE, page="3",
            setting="a doctor X-rays a boy who has swallowed a coin",
            balloons=(
                QuoteBalloon("other:Dr. Peek", "I SEE A MARBLE, SOME BUTTONS, A DIME, AND A VERY BAD SCHOOL REPORT CARD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_SWAMP, page="18",
            setting="one of the little men of the swamp looks at Donald and the nephews",
            balloons=(
                QuoteBalloon("Gneezles", "FIRST HUMANS I'VE SEEN SINCE PONCE DE LEON WAS THROUGH HERE IN 1513! MY! HOW THEY'VE CHANGED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ICEBOX_ROBBER_THE, page="3",
            setting="he is walking in his sleep, and is at his own icebox",
            balloons=(
                QuoteBalloon("Donald", "SUCH EXCELLENT FARE, HOGAN! I HAVE NEVER EATEN BETTER — EVEN IN MY WILDEST DREAMS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SILENT_NIGHT, page="1",
            setting="he has been reading old books about Christmas",
            balloons=(
                QuoteBalloon("Donald", "THIS SHOULD BE THE SEASON WHEN THE VALVES OF MEN'S HEARTS FLUTTER OPEN AND DRENCH ALL KINDRED BEINGS WITH TYPHOONS OF GOOD CHEER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLD_FINDER_THE, page="1",
            setting="how he knows that his gold-finder works",
            balloons=(
                QuoteBalloon("Louie", "WELL, YOU SEE IT WON'T POINT TO IRON OR SILVER OR LEAD OR COPPER, SO THERE'S ONLY GOLD LEFT FOR IT TO POINT AT!"),
                QuoteBalloon("Huey", "STICK YOUR HEAD UP THERE AND SEE IF IT'LL POINT TO BONE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="12",
            setting="he shows his guests around the palace",
            balloons=(
                QuoteBalloon("other:the Maharajah of Hoopadoola", 'THIS IS THE "GOLD ROOM"! I SLEEP MY ENEMIES HERE! EVERYTHING IS SOLID GOLD ... EVEN THE MATTRESS! THEY SPEND A HARD NIGHT!'),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_DUCKS_ATOM_BOMB, page="1",
            setting="mixing an atom bomb in his workshop",
            balloons=(
                QuoteBalloon("Donald", "ONE JIGGER OF MASHED METEORS ... TWO SPOONS OF COMET DUST ... JUICE OF ONE LIGHTNING BOLT .... STIR IN TEN CAT HAIRS ..."),
            ),
        ),
        QuoteEntry(
            title=Titles.GOING_BUGGY, page="4",
            setting="he has called out the press to see giant bugs",
            balloons=(
                QuoteBalloon("Donald", "GONE! THE BUGS ARE GONE!"),
                QuoteBalloon("other:a reporter", "PROBABLY GREW SO BIG THEY HAD TO MOVE TO TEXAS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_POSY_PATCH, page="2",
            setting="a book for the nephews, who wanted to play outside",
            balloons=(
                QuoteBalloon("Donald", "HERE'S A BOOK ON \"REMOVING MUSTY SMELLS FROM DRIED DODO FEATHERS\"! READ IT AND IMPROVE YOUR MINDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ADVENTURE_DOWN_UNDER, page="7",
            setting="just landed in Sydney",
            balloons=(
                QuoteBalloon("Donald", "YOU CAN'T HAVE ANY FUN IN AUSTRALIA! THE COUNTRY IS TOO CIVILIZED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GHOST_OF_THE_GROTTO_THE, page="11",
            setting="on a mysterious man in armor",
            balloons=(
                QuoteBalloon("Donald", "A GUY THAT RUNS AROUND IN TIN PANTS IN A HOT CLIMATE LIKE THIS IS CAPABLE OF ANYTHING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GHOST_OF_THE_GROTTO_THE, page="19",
            setting="the man in armor walks in and out past an octopus",
            balloons=(
                QuoteBalloon("nephews", "WHY DOESN'T THE OCTOPUS EAT HIM?"),
                QuoteBalloon("Donald", "WELL, I SUPPOSE THAT EVEN AN OCTOPUS KNOWS WHAT IT CAN DIGEST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FIREMAN_DONALD, page="2",
            setting="the volunteer fireman is woken by the alarm",
            balloons=(
                QuoteBalloon("Donald", "A FLIRE! A FRIER! I MUST SHAVE THE WOMEN AND CHILDREN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_ON_BEAR_MOUNTAIN, page="1",
            setting="Uncle Scrooge, in the first story he was ever in",
            balloons=(
                QuoteBalloon("Scrooge", "HERE I SIT IN THIS BIG LONELY DUMP, WAITING FOR CHRISTMAS TO PASS! BAH! THAT SILLY SEASON WHEN EVERYBODY LOVES EVERYBODY ELSE! A CURSE ON IT!", THOUGHT),
                QuoteBalloon("Scrooge", "ME — I'M DIFFERENT! EVERYBODY HATES ME, AND I HATE EVERYBODY!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GOING_APE, page="9",
            setting="the screams are the nephews, in a cave next to the buffet",
            balloons=(
                QuoteBalloon("other:Mayor Stiff-Shirt", "UM! HORS D'OEUVRES AND CAKES! NEVER MIND THE SCREAMS! LET'S EAT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOING_APE, page="10",
            setting="the mayor, at Donald's society party",
            balloons=(
                QuoteBalloon("other:Mayor Stiff-Shirt", "IF I, THE MAYOR, MUST BE HIT WITH A BOWL OF JELLY, WHY CAN'T IT BE ORANGE?"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLD_CASTLES_SECRET_THE, page="5",
            setting="reading the family tombstones",
            balloons=(
                QuoteBalloon("Huey", "HERE'S ONE FROM 1205! SIR ROAST McDUCK! DIED FROM OVEREATING AFTER ROBBING THE KING'S PANTRY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="32",
            setting="the sheriff's prisoner is shown the view",
            balloons=(
                QuoteBalloon("Donald", "LOOK AT THAT SUNSET, BLACKSNAKE! ROSE! VIOLET! RED, YELLOW, BRONZE, BRASS, ORANGE, AND POMEGRANATE!"),
                QuoteBalloon("other:Blacksnake McQuirt", "BAH! EVERYTHING LOOKS MAGENTA TO ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_IN_THE_ANDES, page="5",
            setting="the ship's doctor; they have all eaten a very old egg",
            balloons=(
                QuoteBalloon("other:the ship's doctor", "ACUTE PTOMAINE PTOSIS OF THE PTUMMY! AN AILMENT IN WHICH THE GASTRIC DUCTS TIE THEMSELVES INTO SQUARE KNOTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="15",
            setting="the grand prize question, put to a zombie who cannot talk",
            balloons=(
                QuoteBalloon("other:the quiz show announcer", "HERE IT IS — IF YOU WERE A CLAM, WHAT WOULD YOU SAY TO THE POSTMAN?"),
                QuoteBalloon("other:the quiz show announcer", "TIME'S UP! YOU WIN! ... YOU DIDN'T SAY ANYTHING, AND THAT IS WHAT THE CLAM WOULD SAY! CLAMS DON'T TALK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_LOVE_LETTERS, page="6",
            setting="he will be anybody, to get into Gladstone's house",
            balloons=(
                QuoteBalloon("Donald", "I'M ALSO THE TERMITE INSPECTOR! LET ME IN! I MUST EXAMINE YOUR TERMITES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_OF_THE_TOTEM_POLES, page="9",
            setting="a salesman, to a hermit who wants nothing",
            balloons=(
                QuoteBalloon("Donald", "THEN, HOW ABOUT SOME LUMINOUS EYEBROW PAINT TO MAKE YOUR SCOWL GLOW IN THE DARK?"),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_ANCIENT_PERSIA, page="15",
            setting="Donald is being married to a princess against his will",
            balloons=(
                QuoteBalloon("other:King Nevvawaza", "ANYBODY BESIDES THE GROOM HAVE ANY OBJECTIONS TO THIS WEDDING?"),
            ),
        ),
        QuoteEntry(
            title=Titles.VACATION_TIME, page="4",
            setting="on the way to camp",
            balloons=(
                QuoteBalloon("Donald", "THE FOREST PRIMEVAL, KIDS — WHERE THE HAND OF MAN HAS NEVER TOSSED A CIGARETTE BUTT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_STAR_GENERALS, page="7",
            setting="testing a canoe that Donald made",
            balloons=(
                QuoteBalloon("other:the Exalted Grand Marshal", "IT STEERS LIKE A PLOW AND LEAKS LIKE A HOLE —"),
            ),
        ),
        QuoteEntry(
            title=Titles.SCREAMING_COWBOY_THE, page="1",
            setting="the song he has sold",
            balloons=(
                QuoteBalloon("Donald", "OH, BURY ME THAR WITH MY BATTERED GIT-TAR A-SCREAMIN' MY HEART OUT FER YEW"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="6",
            setting="the Beagle Boys have moved in next door to the money bin",
            balloons=(
                QuoteBalloon("Scrooge", "OH, HOW MUCH TROUBLE CAN A MAN HAVE?"),
                QuoteBalloon("Donald", "YOU WERE TELLING ME WHAT A COMFORT YOUR MONEY IS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="26",
            setting="he has made up his mind to own North America himself",
            balloons=(
                QuoteBalloon("other:the museum curator", "I'LL RUN THE COUNTRY FOR THE BENEFIT OF THE MUSEUMS! EVERYBODY WILL HAVE TO GO TO A MUSEUM TWICE A DAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GILDED_MAN_THE, page="24",
            setting="the mail sack was stolen in 1856",
            balloons=(
                QuoteBalloon("other:the postal inspector", "HIS MAJESTY'S MAIL IS DELIVERED, EVEN IF IT IS NINETY-SIX YEARS LATE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRICK_OR_TREAT, page="5",
            setting="Donald has just played a mean trick on his nephews",
            balloons=(
                QuoteBalloon("other:Witch Hazel", "OH, BLESS THEIR LITTLE BLACK HEARTS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.OMELET, page="6",
            setting="Donald is driving ten thousand chickens through the town",
            balloons=(
                QuoteBalloon("other:a townsman", "WAITER! WE ORDERED OUR CHICKEN FRIED — NOT WALKING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OMELET, page="10",
            setting="the town has been set on fire, to get rid of a million eggs",
            balloons=(
                QuoteBalloon("other:the mayor", "I NEVER DREAMED THAT I, THE MAYOR, WOULD BURN DOWN THE CITY HALL!"),
                QuoteBalloon("other:a townsman", "OH, WELL, IT'S INSURED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="3",
            setting="Scrooge has started to forget things",
            balloons=(
                QuoteBalloon("Donald", "YOU OUGHT TO SEE A DOCTOR! MAYBE THERE'S A SCREW LOOSE IN YOUR HEAD!"),
                QuoteBalloon("Scrooge", "NOT THAT LOOSE! DOCTORS COST MONEY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="6",
            setting="he remembers Glittering Goldie",
            balloons=(
                QuoteBalloon("Scrooge", "SHE WAS SPANGLED AND FLASHY, AND HER HEART WAS AS HARD AS THE ICE ON THE TUNDRA .... THE ONLY LIVE ONE I EVER KNEW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="28",
            setting="Scrooge is about to meet Goldie again",
            balloons=(
                QuoteBalloon("Donald", "SURE! SURE! BUT IS IT NECESSARY TO COMB YOUR WHISKERS WHEN YOU COLLECT AN I.O.U.?"),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="29",
            setting="Goldie has told him he is as handsome as ever",
            balloons=(
                QuoteBalloon("Scrooge", "YOU AND YOUR SOFT SOAP! IF YOU WEREN'T SO PRETTY, I WOULDN'T LISTEN TO YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.EASTER_ELECTION_THE, page="3",
            setting="running for grand marshal of the Easter parade",
            balloons=(
                QuoteBalloon("Donald", "A VOTE FOR ME IS A VOTE FOR THE KINDLY, GENEROUS SOUL THAT LOVES YOU LIKE A CAT LOVES FISH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TALKING_DOG_THE, page="7",
            setting="all that Gyro's talking dog ever says",
            balloons=(
                QuoteBalloon("other:Gabby the dog", "TIMES ARE TOUGH, HUH, BUD?"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_RAINMAKER_THE, page="5",
            setting="is the rain that Donald made slow enough?",
            balloons=(
                QuoteBalloon("other:Farmer Pumpkindew", "YEP! THEM DROPS EVEN STOP AND LOOK AROUND BEFORE LANDING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HORSERADISH_STORY_THE, page="2",
            setting="Captain Seafoam McDuck signs a contract, in 1753",
            balloons=(
                QuoteBalloon("other:Captain Seafoam McDuck", "I MISPLACED MY SPECTACLES! WHAT DOES THAT SMALL PRINT SAY? ... OH, WELL, NEVER MIND!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="3",
            setting="overworked, Scrooge has run off to the park and up a tree",
            balloons=(
                QuoteBalloon("Donald", "COME DOWN, UNCLE SCROOGE! YOU'RE NOT A SQUIRREL!"),
                QuoteBalloon("Scrooge", "I KNOW IT! BUT I CAN WANT TO BE ONE, CAN'T I?"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="5",
            setting="in a village at the foot of the Himalayas",
            balloons=(
                QuoteBalloon("Scrooge", "CAN ANYBODY TELL US THE WAY TO TRALLA LA?"),
                QuoteBalloon("other:a villager", "HA! IF WE KNEW, WE'D GO THERE OURSELVES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHELTENHAMS_CHOICE, page="10",
            setting="a chipmunk that Donald threw out is asked to come back and help",
            balloons=(
                QuoteBalloon("other:Cheltenham the chipmunk", "HA! DOES THAT DUCK THINK I HAVEN'T LEARNED WHICH SIDE OF MY BUTTER THE BREAD IS ON?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.LEMMING_WITH_THE_LOCKET_THE, page="12",
            setting="told that the rat was a lemming",
            balloons=(
                QuoteBalloon("Scrooge", "LEMMINGS OR ORANGES! THEY'RE ALL RATS TO ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_HONDORICA, page="6",
            setting="setting off to find a treasure",
            balloons=(
                QuoteBalloon("Gladstone", "I DON'T KNOW WHETHER HONDORICA IS NORTH OF ALASKA OR SOUTH OF PHILADELPHIA, SO I'LL HAVE TO DEPEND ON MY SUPER GOOD LUCK TO GET ME THERE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_RAUCOUS_ROLE, page="3",
            setting="the new neighbors are very quiet",
            balloons=(
                QuoteBalloon("Donald", "THAT OLD GUY UPSTAIRS MUST CHEW HIS CHEESES WITH RUBBER TEETH!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_RAUCOUS_ROLE, page="10",
            setting="a retired cheese-taster takes down his alpenhorn",
            balloons=(
                QuoteBalloon("other:the cheese-taster", "AND I MUST BLOW IT! I, WHOSE LOUDEST SOUND TO DATE WAS MADE ONCE WHEN MY TEETH CRUNCHED A CARAWAY SEED IN A BIT OF SPICED GRUYERE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.UNORTHODOX_OX_THE, page="10",
            setting="after his borrowed bull has been through the fair",
            balloons=(
                QuoteBalloon("Donald", "WHAT I DREAMED ABOUT LAST NIGHT! ..... I DREAMED I OWNED A BULL, AND HE GOT INTO A CHINA SHOP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CUSTARD_GUN_THE, page="2",
            setting="on Donald's new gun, which shoots custard",
            balloons=(
                QuoteBalloon("nephews", "WHAT WOULD HAPPEN IF YOU WERE HUNTING LIONS WITH THIS CUSTARD GUN — AND YOU MISSED?"),
                QuoteBalloon("Donald", "THE SAME THING THAT WOULD HAPPEN IF I WERE HUNTING LIONS WITH A CANNON — AND MISSED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_FLEECING_THE, page="5",
            setting="invited to Colchis",
            balloons=(
                QuoteBalloon("Scrooge", "KOLL-KIS? I NEVER HEARD OF IT! IS IT NEAR HOLLYWOOD?"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_FLEECING_THE, page="7",
            setting="they have seen a harpy",
            balloons=(
                QuoteBalloon("Louie", "A BIG BIRD CAME OUT ON DECK AND SAW US AND DARTED BACK — A BIRD WITH A FUNNY HEAD!"),
                QuoteBalloon("Donald", "ALL BIRDS HAVE FUNNY HEADS!", page="8"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOPHER_GOOF_UPS, page="8",
            setting="shopping for a tree",
            balloons=(
                QuoteBalloon("Donald", "HELLO! I WANT A TREE SO TOUGH THAT WORMS CAN'T BITE IT, BIRDS CAN'T BREAK IT, AND GOPHERS CAN'T CHEW IT!"),
                QuoteBalloon("other:the tree store man", "THERE'S NO SUCH TREE, SON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="11",
            setting="deep under the ground, looking at some round rocks",
            balloons=(
                QuoteBalloon("Scrooge", "OHO! .... SOMETHING'S NOT RIGHT HERE! THIS ROCK IS WEARING A NECKTIE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_THE, page="3",
            setting="his first day as an expert at a salmon hatchery",
            balloons=(
                QuoteBalloon("Donald", "I'M MAKING NESTS FOR THESE POOR, BEWILDERED SALMON, OF COURSE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUES_OF_LIMITATIONS, page="7",
            setting="judging a snow statue by a famous sculptor",
            balloons=(
                QuoteBalloon("other:the mayor", "SUCH BEAUTY! SUCH GRACE! SUCH FLOW OF LINE AND SWOOP OF RYTHM!"),
                QuoteBalloon("other:the mayor", "WHAT DO YOU SUPPOSE THE GHASTLY THING IS, ANYWAY?"),
            ),
        ),
        QuoteEntry(
            title=Titles.CAT_BOX_THE, page="3",
            setting="he listens to two tomcats quarrel over a girl, through a translating machine",
            balloons=(
                QuoteBalloon("Gyro", "GRACIOUS! THEY HAVE NO MORE COURTLINESS THAN HUMAN SWAINS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.POUND_FOR_SOUND, page=None,
            setting="they hid among the instruments to hear a concert",
            balloons=(
                QuoteBalloon("Donald", "I HAD A WONDERFUL EXPERIENCE! I HEARD THE CONCERT FROM A SPOT INSIDE THE WINGS!"),
                QuoteBalloon("Scrooge", "YOU'RE LUCKY! I HEARD IT FROM INSIDE A KETTLEDRUM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_PEG_LEG_MINE_THE, page="2",
            setting="asked what was on an old map",
            balloons=(
                QuoteBalloon("Scrooge", "T-THAT WAS FIFTY YEARS AGO! WHAT DO YOU THINK I AM — AN ELEPHANT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.DAY_DUCKBURG_GOT_DYED_THE, page="7",
            setting="there is red dye in Duckburg's water",
            balloons=(
                QuoteBalloon("other:the woman with the canary", "I GAVE MY CANARY A BATH, AND HE TURNED INTO A CARDINAL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLD_BARGAIN_A, page="19",
            setting="walking in line through an Antarctic blizzard",
            balloons=(
                QuoteBalloon("Scrooge", "WELL, IF I AM BEHIND ALL OF YOU, WHO IS THIS BEHIND ME?"),
            ),
        ),
        QuoteEntry(
            title=Titles.COLD_BARGAIN_A, page="25",
            setting="asked to remember his latitude and longitude",
            balloons=(
                QuoteBalloon("Scrooge", "REMEMBER THAT MANY FIGURES? I CAN'T EVEN REMEMBER WHICH POLE WE'RE AT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CODE_OF_DUCKBURG_THE, page="8",
            setting="there is a live reindeer behind the wall",
            balloons=(
                QuoteBalloon("nephews", "HEE! HEE! YOU MAKE THE FUNNIEST JOKES, UNCA DONALD!"),
                QuoteBalloon("Donald", "WELL, MAYBE I DIDN'T HEAR IT! BUT, DOGGONE, THAT HEAD SURE LOOKED GUILTY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_OF_THE_PYGMY_INDIANS, page="27",
            setting="Scrooge wakes up at home in Duckburg",
            balloons=(
                QuoteBalloon("Scrooge", "WHAT IS THAT WONDERFUL SMELL I SMELL?"),
                QuoteBalloon("Donald", "COULDN'T BE THE AIR!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="6",
            setting="Donald shows Uncle Scrooge his tape recorder",
            balloons=(
                QuoteBalloon("Donald", "AND MUSIC COMES OUT HERE!"),
                QuoteBalloon("Scrooge", "ODD STATIC! WHEN DOES THE MUSIC START?"),
            ),
        ),
        QuoteEntry(
            title=Titles.CITY_OF_GOLDEN_ROOFS, page="9",
            setting="he gets off the boat in Indo-China",
            balloons=(
                QuoteBalloon("Donald", "IS IT ALWAYS THIS HOT HERE, MISTER?"),
                QuoteBalloon("other:the dock porter", "HOT? MAN! WE'RE HAVING A COLD WAVE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TITANIC_ANTS_THE, page="5",
            setting="he has borrowed some salt and pepper, at a house on the hill",
            balloons=(
                QuoteBalloon("Scrooge", "VERY CHARMING ANT THAT HANDED ME THESE SHAKERS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TITANIC_ANTS_THE, page="16",
            setting="giant ants have overrun the billionaires' picnic",
            balloons=(
                QuoteBalloon("other:a picnic guest", "DON'T BE MAD AT ME, ANTS! I NEVER STEPPED ON ONE OF YOUR LITTLE BROTHERS IN MY LIFE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PERSISTENT_POSTMAN_THE, page="3",
            setting="a naturalist explains why he lives upside down, among the eagles",
            balloons=(
                QuoteBalloon("Donald", "BUT THE GIANT EAGLES THAT LIVE IN THESE MOUNTAINS NEVER COME CLOSE UP TO ANYBODY!"),
                QuoteBalloon("other:Mr. Birdmind", "OH, BUT THEY DO! I MAKE THEM SO CURIOUS THAT THEY COME CLOSE TO STUDY ME!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FABULOUS_TYCOON_THE, page="2",
            setting="he shows off his ranch",
            balloons=(
                QuoteBalloon("Longhorn Tallgrass", "SEE THAT OLD MAN, THERE? HE JUST GOT IN FROM RIDING AROUND MY OUTSIDE FENCE!"),
                QuoteBalloon("Donald", "GREAT SCOTT! DID HE START WHEN HE WAS A BOY?"),
                QuoteBalloon("Longhorn Tallgrass", "NO! BUT HIS GRANDFATHER DID!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="17",
            setting="a man from Venus, on what he misses most",
            balloons=(
                QuoteBalloon("other:Muchkale", "ON VENUS, SKUNK CABBAGE IS THE SUPREME DISH OF THE MOST ELEGANT GOURMETS!"),
                QuoteBalloon("nephews", "EVERY PLANET TO ITS TASTE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_MOVER_THE, page="5",
            setting="a naturalist sets his tame animals free",
            balloons=(
                QuoteBalloon("other:the naturalist", "I'M FREEING THESE GENTLE CREATURES WITH A SUPPLY OF FOOD ON THE MESA TOP TO SEE HOW LONG IT TAKES THEM TO LOSE THEIR ESTEEM FOR PEOPLE!"),
                QuoteBalloon("nephews", "IT TOOK THE BEAR THREE SECONDS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PRIZE_OF_PIZARRO_THE, page="5",
            setting="they look down from a high trail in the Andes",
            balloons=(
                QuoteBalloon("Scrooge", "YES! IT'S \"THE RIVER OF NO RETURN\"!"),
                QuoteBalloon("Donald", "GOOD NAME! I'D NEVER RETURN TO IT, EITHER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOOD_DEEDS_THE, page="4",
            setting="a man has brought her on a picnic to talk, and she will not turn off the radio",
            balloons=(
                QuoteBalloon("other:Gwendolyn", "QUIET! ALVIS LESSLY IS SINGING A BALLAD!"),
                QuoteBalloon("other:a picnicker", "ALVIS LESSLY IS ALWAYS SINGING BALLADS — AND I HATE EVERY ONE OF THEM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PAUL_BUNYAN_MACHINE_THE, page="15",
            setting="Uncle Scrooge walks into the sheriff's office",
            balloons=(
                QuoteBalloon("other:the sheriff", "SAY! YOU MUST BE THE MISSING SCROOGE McDUCK!"),
                QuoteBalloon("Scrooge", "I AM, BUT I'M NOT MISSING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FUN_WHATS_THAT, page="5",
            setting="they are trying to find out what people do for fun",
            balloons=(
                QuoteBalloon("Gyro", "YOU MEAN TO SAY THAT'S ALL THERE IS TO BOWLING?"),
                QuoteBalloon("Scrooge", "YOU ROLL A BALL DOWN A SIDEWALK AND KNOCK OVER SOME WOODEN VASES?"),
            ),
        ),
        QuoteEntry(
            title=Titles.ODD_ORDER_THE, page=None,
            setting="Gyro has ordered a flashlight battery with his steak",
            balloons=(
                QuoteBalloon("other:the waiter", "GUY OUT THERE ORDERED A FLASHLIGHT BATTERY, AND HE ORDERED IT LIKE IT WAS SOMETHING TO EAT!"),
                QuoteBalloon("other:the chef", "WELL, IF HE'S THE KIND OF GUY THAT EATS FLASHLIGHT BATTERIES, SERVE IT TO HIM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_OF_THE_WHISKERVILLES, page="6",
            setting="they hear the hound that haunted Uncle Scrooge's ancestors",
            balloons=(
                QuoteBalloon("Huey", "NOW, WAIT A MINUTE, UNCA SCROOGE! THIS CAN'T BE THE SAME HOUND THAT RIPPED THE SHIRTTAILS OF YOUR ANCESTORS HUNDREDS OF YEARS AGO!"),
                QuoteBalloon("Scrooge", "I-I WON'T ASK TO SEE HIS BIRTH CERTIFICATE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADBALL_PITCHER_THE, page="8",
            setting="a ball that cannot be hit has met a bat that cannot miss",
            balloons=(
                QuoteBalloon("other:the umpire", "IT'S A STRIKE! IT'S A BALL! IT'S A MESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.YOICKS_THE_FOX, page="2",
            setting="Uncle Scrooge says that he is to ride to the hounds",
            balloons=(
                QuoteBalloon("Donald", "DOES THAT MEAN A STYLISH WAY OF GOING TO THE DOGS?"),
                QuoteBalloon("Scrooge", "NO! IT'S SOMETHING EVEN SILLIER — IT'S FOX-HUNTING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VILLAGE_BLACKSMITH_THE, page="8",
            setting="the mayor has said that the town's last cannon will be made into plowshares",
            balloons=(
                QuoteBalloon("other:a voice in the crowd", "BUT WHO WANTS TO PLOW?"),
            ),
        ),
        QuoteEntry(
            title=Titles.FRAIDY_FALCON_THE, page="2",
            setting="he runs a school for falcons",
            balloons=(
                QuoteBalloon("other:the falcon trainer", "WE EXPECT ALL OF OUR GRADUATE BIRDS TO BE KEEN OF EYE, STRONG OF WING, AND MEAN AS SUMMER LIGHTNING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TWO_WAY_LUCK, page="2",
            setting="he has lost a contest for the biggest emerald",
            balloons=(
                QuoteBalloon("Scrooge", "ON FRIDAY, THE THIRTEENTH? HA!"),
                QuoteBalloon("Scrooge", "BUT AGAINST THAT EMERALD I COULDN'T HAVE WON ON FRIDAY, THE FOURTEENTH!", page="3"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_MARINER_THE, page="3",
            setting="Donald's ship has hit something in the night",
            balloons=(
                QuoteBalloon("other:a crewman", "ICE FLOES, CAPTAIN! YOU'RE IN A FIELD OF ICEBERGS!"),
                QuoteBalloon("Donald", "THANK OLD DAVY JONES! FOR A MINUTE THERE, I THOUGHT WE MIGHT BE IN DANGER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MADCAP_MARINER_THE, page="4",
            setting="full speed at an iceberg",
            balloons=(
                QuoteBalloon("Donald", "HEAVE BACK ON THE GAFFLE BRACES! LOWER THE BINNACLES! TAKE IN THE WASHING!"),
                QuoteBalloon("Donald", "I MEAN MAKE A U-TURN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.YOU_CANT_WIN, page="4",
            setting="Gyro has invented a tree that grows into a house",
            balloons=(
                QuoteBalloon("other:a buyer", "IT'S QUITE A DEAL, ALL RIGHT, MR. GEARLOOSE! BUT —"),
                QuoteBalloon("other:a buyer", "IT DOESN'T SEEM TO COME WITH WALL-TO-WALL CARPETS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_NUGGET_BOAT_THE, page="3",
            setting="asked on a television quiz how cold it was in Alaska",
            balloons=(
                QuoteBalloon("Scrooge", "ONCE WHEN I WAS ATTACKED BY WOLVES IT WAS SO COLD NONE OF US DARED STOP FIGHTING LEST WE FREEZE STIFF!"),
                QuoteBalloon("Scrooge", "WE FOUGHT TILL SPRING, AND, EVEN THEN, THE FIRST WOLF THAT STOPPED FROZE SOLID, AND THE OTHERS HAD TO HUFF AT HIM ALL SUMMER TO THAW HIM OUT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_BENEATH_THE_SEA, page="11",
            setting="Uncle Scrooge, on the sea bed, finds where ships were dragged away",
            balloons=(
                QuoteBalloon("Scrooge", "ALL GO TOWARD A POINT IN THE SOUTHEAST!"),
                QuoteBalloon("other:the captain", "THEN, WE'RE GOING NORTHWEST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THRIFTY_SPENDTHRIFT_THE, page="12",
            setting="he is shopping for three of them",
            balloons=(
                QuoteBalloon("Scrooge", "HEY, MISTER, CAN YOU TELL ME WHAT ARE FRENCH HENS?"),
                QuoteBalloon("other:a snow shoveler", "WHY, HENS THAT CACKLE IN FRENCH, OF COURSE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MANY_FACES_OF_MAGICA_DE_SPELL_THE, page="12",
            setting="hiding in an unknown valley",
            balloons=(
                QuoteBalloon("Scrooge", "HERE WHERE MAN'S EYES HAVE NEVER SET FOOT THERE ARE NO TELEGRAPHS, NEWSPAPERS, OR GOSSIPY, TWO-FACED PEOPLE TO TATTLE ON MY BEING HERE!"),
            ),
        ),
    ),
    QuoteTheme.LAST_WORDS: (
        QuoteEntry(
            title=Titles.CAMERA_CRAZY, page="10",
            setting="he has spent the day risking his neck for newspaper pictures",
            balloons=(
                QuoteBalloon("Donald", "I DIDN'T HAVE ANY FILM IN THE CAMERA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FARRAGUT_THE_FALCON, page="10",
            setting="he has at last thought what to do with a troublesome falcon",
            balloons=(
                QuoteBalloon("Donald", "YOU SAID IT! UNTIL I GET MAD I DON'T KNOW MY OWN BRAINS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.THIEVERY_AFOOT, page="10",
            setting="he has won a war with a pack of rats, and there is not much left of his house",
            balloons=(
                QuoteBalloon("Donald", "WELL, ANYWAY, WE PROVED THAT MAN IS MIGHTIER THAN THE BEASTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MYSTERY_OF_THE_SWAMP, page="24",
            setting="he has just escaped from a lost tribe, who gave him doped apples",
            balloons=(
                QuoteBalloon("Donald", "WE COMBED THOSE EVERGLADES FROM END TO END AND DIDN'T SEE ONE THING THAT WAS NEW OR ODD OR DIFFERENT —"),
                QuoteBalloon("Donald", "— UNLESS IT WAS SOME LITTLE THING WE'VE ALREADY FORGOTTEN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_DOLLAR_DITHER, page="10",
            setting="they have given a little girl back her ten dollars, and won't take a reward",
            balloons=(
                QuoteBalloon("nephews", "AND ALL OUR LIVES WE'LL REMEMBER"),
                QuoteBalloon("nephews", "THAT SOMETIMES THE THINGS YOU FIND ARE WORTH MORE TO THE PERSON THAT LOST THEM"),
                QuoteBalloon("nephews", "THAN THEY COULD EVER BE WORTH TO YOU!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_TAMES_HIS_TEMPER, page="10",
            setting="a policeman reports, on the night that Donald gives up holding his temper",
            balloons=(
                QuoteBalloon("other:a cop", "ALL QUIET ON OAK STREET, EXCEPT DONALD DUCK'S HOUSE — WHICH IS AS USUAL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SWIMMING_SWINDLERS, page="10",
            setting="the nephews, sorry for cheating, make some promises",
            balloons=(
                QuoteBalloon("Louie", "WE'LL BE SO GOOD WE WON'T EVEN FIGHT!"),
                QuoteBalloon("Huey", "IT'S A LITTLE EARLY FOR THAT LAST PROMISE!"),
                QuoteBalloon("Donald", "DUCKS WILL BE DUCKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TURKEY_RAFFLE, page="10",
            setting="two turkeys have just been at the table",
            balloons=(
                QuoteBalloon("Donald", "SO THAT'S THE STORY! WE GOT THESE TURKS FOR THANKSGIVING DINNER, AND INSTEAD THEY EAT OURS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALD_MINES_HIS_OWN_BUSINESS, page="10",
            setting="the nephews drew the map themselves, for a game",
            balloons=(
                QuoteBalloon("Donald", "I KNEW ALL THE TIME THAT OLD MAP I FOUND WOULD LEAD ME TO GOLD!"),
                QuoteBalloon("Donald", "WELL, WHY DON'T YOU KIDS SAY SOMETHING?"),
                QuoteBalloon("nephews", "WE CAN'T, UNCA' DONALD! WE CAN'T THINK OF ONE SINGLE, DOGGONE THING TO SAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GHOST_OF_THE_GROTTO_THE, page="26",
            setting="Donald asks for the gold he found",
            balloons=(
                QuoteBalloon("other:the mayor", "SORRY, MISTER DUCK, BUT THE LAW SAYS THAT GOLD BELONGS TO THE MAN THAT WAS GUARDING IT!"),
                QuoteBalloon("Donald", "A RASH ON YE WHOLE BUSINESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GHOST_OF_THE_GROTTO_THE, page="26",
            setting="the man in armor has been set free",
            balloons=(
                QuoteBalloon("other:the armored man", "ANOTHER OF YE HAMBURGERS, SCULLERY KNAVE! THEY TASTE MIGHTYE GOODE AFTER AN HALF CENTURY OF YE FISH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_ON_BEAR_MOUNTAIN, page="20",
            setting="he gave Donald a bearskin, head and all, and Donald has fainted",
            balloons=(
                QuoteBalloon("Scrooge", "BUT FOR JUST A MINUTE THERE I THOUGHT HE WAS SCARED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOING_APE, page="10",
            setting="Donald's society party was in the newspaper",
            balloons=(
                QuoteBalloon("nephews", "SO WE'RE LEAVING TOWN FOR GOOD, UNCA' DONALD! WHERE ARE WE GOING?"),
                QuoteBalloon("Donald", "TO LITTLE AMERICA, WHERE THE ONLY SOCIAL FIGURES ARE PENGUINS — AND THEY CAN'T READ!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPOIL_THE_ROD, page="10",
            setting="the professor believed children should be allowed to do anything",
            balloons=(
                QuoteBalloon("Donald", "BUT, PROFESSOR, YOU SAID THAT CHILDREN SHOULD BE ALLOWED —"),
                QuoteBalloon("Pulpheart Clabberhead", "I KNOW! I KNOW! BUT BLOWING PROFESSOR PULPHEART CLABBERHEAD SKYHIGH WITH AN ATOMIC BOMB IS STRICTLY AGAINST THE RULES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="32",
            setting="Donald is the sheriff now",
            balloons=(
                QuoteBalloon("other:townsman", "SHERIFF! SHERIFF! COME QUICK! ROBBERS ARE TAKIN' THE BANK APART!"),
                QuoteBalloon("nephews", "SIMMER DOWN! SIMMER DOWN! UNCA' DONALD WILL TAKE CARE OF THEM RIGHT AFTER THE SHOW!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GENUINE_ARTICLE_THE, page=None,
            setting="he has bought an antique",
            balloons=(
                QuoteBalloon("Donald", "STOP CALLING THAT WIG CABINET A PIECE OF JUNK! IT'S A GENUINE ANTIQUE, AND THOSE WOODPECKER HOLES PROVE IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FOXY_RELATIONS, page="10",
            setting="he has just lost Scrooge an oil field",
            balloons=(
                QuoteBalloon("Donald", "SPORTSMAN! THERE ISN'T A SPORTSMAN IN THE WHOLE DUCK FAMILY!"),
                QuoteBalloon("Scrooge", "YOU SAID IT, NEPHEW! AND YOU PROVED IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.TRUANT_OFFICER_DONALD, page="10",
            setting="Truant Officer Donald has caught them",
            balloons=(
                QuoteBalloon("Donald", 'I COMMAND YOU TO WRITE ONE HUNDRED TIMES ON THE BLACKBOARD, THE WORDS "CRIME DOES NOT PAY"!'),
                QuoteBalloon("Donald", "AND, BY THE WAY, HUEY! CRIME IS SPELLED WITH AN 'E'!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_IN_THE_ANDES, page="32",
            setting="the square chickens Donald brought home have just crowed",
            balloons=(
                QuoteBalloon("other:the diner cook", "WHAT'LL IT BE, GENTS? HAM AND EGGS? CHEESE OMELET? ROAST CHICKEN?"),
                QuoteBalloon("other:the police dispatcher", "CALLING ALL CARS! CALLING ALL CARS! ANGRY DUCK WRECKING DINING CAR AT SIXTH AND 'D' STREETS! THAT IS ALL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SUNKEN_YACHT_THE, page="10",
            setting="Scrooge has got his yacht raised, and his money back",
            balloons=(
                QuoteBalloon("nephews", "DO YOU THINK WE'LL EVER BE RICH, UNCA' DONALD?"),
                QuoteBalloon("Donald", "SHUT UP AND SWING THAT HAUL OF OLD BOOTS OVER THE SIDE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PLENTY_OF_PETS, page="10",
            setting="the pets have the house now, and the nephews eat in the yard",
            balloons=(
                QuoteBalloon("nephews", "WHAT DO YOU THINK, LOUIE?"),
                QuoteBalloon("Louie", "I AIN'T THINKIN'! I'M TOO BUSY PICKIN' ANTS OUT OF MY PANCAKES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="32",
            setting="on the life of a zombie",
            balloons=(
                QuoteBalloon("Dewey", "YEAH! ZOMBIES DON'T GET HUNGRY OR THIRSTY OR TIRED! THEY REALLY HAVE SOMETHING!"),
                QuoteBalloon("Donald", "THEY CAN HAVE IT! I'LL TAKE VANILLA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GREAT_DUCKBURG_FROG_JUMPING_CONTEST_THE, page="10",
            setting="back in the restaurant, after their frog has won them a fortune",
            balloons=(
                QuoteBalloon("Donald", "FROGS' LEGS! WHAT DO YOU THINK WE ARE — CANNIBALS?"),
                QuoteBalloon("Donald", "BRING US FOUR HOT DOGS AND A QUART OF BUMBLEBEES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="24",
            setting="the letter to Santa Claus was in his pocket all the time",
            balloons=(
                QuoteBalloon("Donald", "YES, SANTA! I'D LIKE A BOOK ON HOW TO REMEMBER TO MAIL A LETTER!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BIG_TOP_BEDLAM, page="28",
            setting="Donald had hoped to miss the museum club banquet",
            balloons=(
                QuoteBalloon("other:the banquet lecturer", "REGIONAL ARTIFACTS OF THE EARLY RHUBARBIAN ERA CONTAIN THE MOST INTERESTING WORM HOLES — BLAH — BLAH!"),
            ),
        ),
        QuoteEntry(
            title=Titles.NO_SUCH_VARMINT, page="28",
            setting="Donald is a snake charmer again",
            balloons=(
                QuoteBalloon("Dewey", "PEOPLE ARE FUNNY! SOME ARE GREAT-"),
                QuoteBalloon("nephews", "AND SOME ARE LIKE UNCA DONALD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="32",
            setting="a toy train is bringing out his fortune",
            balloons=(
                QuoteBalloon("Scrooge", "AT THE RATE THAT DOGGONED, DINKY TOY TRAIN HAULS MY MONEY OUT —"),
                QuoteBalloon("Scrooge", "I'LL BE HERE FOR TWO HUNDRED AND SEVENTY-TWO YEARS, ELEVEN MONTHS, THREE WEEKS, AND FOUR DAYS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUESQUE_SPENDTHRIFTS, page="10",
            setting="Scrooge has just ruined a maharajah by outspending him",
            balloons=(
                QuoteBalloon("Donald", "UNCLE SCROOGE, WHY DON'T YOU BE BIG-HEARTED AND GIVE THE MAHARAJAH A DIME FOR A CUP OF COFFEE?"),
                QuoteBalloon("Scrooge", "A DIME? WHAT DO YOU THINK I AM — A DOGGONED SPENDTHRIFT?"),
            ),
        ),
        QuoteEntry(
            title=Titles.ONLY_A_POOR_OLD_MAN, page="32",
            setting="at the end of it all",
            balloons=(
                QuoteBalloon("Donald", "YOU MAY NOT KNOW IT, UNCLE SCROOGE, BUT YOUR BILLIONS ARE A PAIN IN THE NECK! YOU'RE ONLY A POOR OLD MAN! GOOD-BYE!"),
                QuoteBalloon("Scrooge", "BAH! KID TALK! NO MAN IS POOR WHO CAN DO WHAT HE LIKES TO DO ONCE IN A WHILE!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_HELMET_THE, page="32",
            setting="he is back at the museum after his adventure",
            balloons=(
                QuoteBalloon("Donald", "UH — THIRD SECTION BEYOND THE — NEVER MIND!"),
                QuoteBalloon("Donald", "I'LL TAKE YOU THERE! DARNED IF I AIN'T GETTING INTERESTED IN EMBROIDERED LAMP SHADES, MYSELF!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GEMSTONE_HUNTERS, page="10",
            setting="the diamond he swindled Gladstone out of is a zircon",
            balloons=(
                QuoteBalloon("Donald", "WELL, ANYWAY, THAT'S A NICE SUNSET!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MY_LUCKY_VALENTINE, page="10",
            setting="the nephews have come home with four new ranks",
            balloons=(
                QuoteBalloon("Donald", "I WAS WONDERING WHEN THOSE CONFOUNDED JUNIOR WOODCHUCKS ARE GOING TO RUN OUT OF TITLES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_STAIRS_THE, page="10",
            setting="how he knew that it was all a dream",
            balloons=(
                QuoteBalloon("Donald", "UNCLE SCROOGE HAD FIFTEEN CENTS LEFT OVER, AND WHEN HE OFFERED TO SPEND IT FOR A SODA, I KNEW I WAS DREAMING!"),
            ),
        ),
        QuoteEntry(
            title=Titles.BEE_BUMBLES, page="10",
            setting="the nephews have saved him some of their prize honey",
            balloons=(
                QuoteBalloon("Donald", "AH! WE PARENTS! ... WHAT RICH REWARDS WE REAP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WISPY_WILLIE, page="10",
            setting="Scrooge and Donald have fallen out over twenty-five cents",
            balloons=(
                QuoteBalloon("nephews", "TENS OF MILLIONS OF DUCKS IN THE WORLD, AND WE GET THOSE TWO FOR RELATIVES!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SEVEN_CITIES_OF_CIBOLA_THE, page="28",
            setting="he has forgotten finding, and losing, seven cities of gold",
            balloons=(
                QuoteBalloon("Scrooge", "WELL, LET 'EM GO! .. I'M TOO TIRED TO DIG BACK UNDER THAT PILE OF RUBBLE FOR TWO BUCKS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FABULOUS_PHILOSOPHERS_STONE_THE, page="24",
            setting="he has been cured of turning into gold",
            balloons=(
                QuoteBalloon("Scrooge", "YOU KNOW, I'VE BEEN THINKING! SUPPOSE I HAD TURNED TO GOLD!"),
                QuoteBalloon("Scrooge", "I BET I COULD HAVE SOLD MY WHISKERS FOR FIVE DOLLARS APIECE EVERY TIME I SHAVED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_RAUCOUS_ROLE, page="10",
            setting="after a war of noise with the neighbors",
            balloons=(
                QuoteBalloon("Donald", "I CAN'T MAKE OUT A WORD YOU'RE SAYING! THERE'S SO DOGGONED MUCH STATIC IN THIS HEARING AID!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHICKADEE_CHALLENGE_THE, page="10",
            setting='on "International Twelve-Star Admiral and Deputy Custodian of the Fountain of Inexhaustible Knowledge"',
            balloons=(
                QuoteBalloon("Donald", "ONE THING ABOUT THOSE JUNIOR WOODCHUCKS' TITLES ... THEY SURE MAKE A POOR, PLAIN DUCK LIKE ME FEEL LIKE NOBODY AT ALL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.ICE_TAXIS_THE, page="10",
            setting="the nephews ask how he likes their taxi",
            balloons=(
                QuoteBalloon("Donald", "SHUT UP! FOR FIVE DOLLARS I SHOULD BE ENTITLED TO RIDE IN SILENCE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.OLYMPIC_HOPEFUL_THE, page="10",
            setting="he will not be going to the Olympics, but the nephews have a cup for him",
            balloons=(
                QuoteBalloon("Donald", '"IT IS NOT TO WIN, BUT TO TRY THAT IS IMPORTANT!"'),
                QuoteBalloon("Donald", "DOGGONE! YOU KIDS MAKE ME FEEL LIKE I'M REALLY SOMEBODY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_FLEECING_THE, page="32",
            setting="he has his golden coat at last",
            balloons=(
                QuoteBalloon("Scrooge", "THIS DOGGONED, GLITTERING, GOLDEN MACKINTOSH IS THE COLDEST CONTRAPTION I EVER HAD ON MY BACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LAND_BENEATH_THE_GROUND, page="29",
            setting="Scrooge knows that the Terries and Fermies make the earthquakes",
            balloons=(
                QuoteBalloon("other:the professor", "WHY, UH — GAS THAT BUILDS UP IN FISSURES AS THE EARTH SHRINKS!"),
                QuoteBalloon("Scrooge", "HE SHORE AIN'T BEEN AROUND, HAS HE, PODNERS?"),
            ),
        ),
        QuoteEntry(
            title=Titles.CAMPING_CONFUSION, page="10",
            setting="a woman with no compass has led them all back to camp",
            balloons=(
                QuoteBalloon("Louie", "YES, WE LEARN THAT TO BE A WOODSMAN YOU DON'T NEED A MESS OF GADGETS!"),
                QuoteBalloon("Dewey", "ALL YOU NEED IS A BRAIN LIKE A PIGEON!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WHALE_OF_A_STORY_A, page="10",
            setting="the school bell has rung, and the nephews have left him to dig",
            balloons=(
                QuoteBalloon("Donald", "THOSE LUCKY, LUCKY LITTLE BOWLEGGED DUCKS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUES_OF_LIMITATIONS, page="10",
            setting="they have been spoiling each other's good deeds",
            balloons=(
                QuoteBalloon("other:Donald and the nephews", "BOY! DO WE EVER NEED LESSONS ON HOW TO KEEP OUR NOSES OUT OF OTHER PEOPLE'S BUSINESS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SECOND_RICHEST_DUCK_THE, page="20",
            setting="Scrooge has proved that he is the richest duck in the world",
            balloons=(
                QuoteBalloon("Scrooge", "YOU SEE, DONALD, WHAT JOYS SAVING CAN BRING TO A PERSON! WHAT POWER! WHAT SATISFACTION! WHAT STIRRING VICTORIES!"),
                QuoteBalloon("Donald", "MAYBE SO, UNCLE SCROOGE! BUT I'LL STILL TAKE A TALL, COOL SODA!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CAT_BOX_THE, page="4",
            setting="he has translated his own singing for some cats, and they have fled",
            balloons=(
                QuoteBalloon("Gyro", "THAT FIXED 'EM! .... BUT GOLLY! I HAD NO IDEA MY SINGING WAS THAT BAD!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FEARSOME_FLOWERS, page="10",
            setting="the nephews have some more homework",
            balloons=(
                QuoteBalloon("Donald", "LOOK IT UP IN YOUR JUNIOR WOODCHUCKS' GUIDE BOOK! I DON'T KNOW THE ANSWERS TO ANYTHING!"),
                QuoteBalloon("Donald", "AND I'M GOING TO KEEP IT THAT WAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_PET_SERVICE, page="10",
            setting="they have spent the day feeding other people's pets",
            balloons=(
                QuoteBalloon("nephews", "WORSE STILL — THERE'S AN EXTRA PET NOW THAT WE HAVE TO FEED AND PAMPER!"),
                QuoteBalloon("nephews", "UNCA DONALD — WHO IS THE HUNGRIEST AND CRANKIEST OF THE WHOLE PACK!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FORECASTING_FOLLIES, page="4",
            setting="to a fortune teller, after some trouble with a machine that predicts",
            balloons=(
                QuoteBalloon("Gyro", "YOU MAY KNOW ALL THE ANSWERS, SONNY, BUT I'VE JUST DISCOVERED I COULD NEVER THINK OF ALL THE QUESTIONS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_PEG_LEG_MINE_THE, page="10",
            setting="all the nuggets are lost again",
            balloons=(
                QuoteBalloon("Donald", "DO YOU SUPPOSE THAT SOUND WE HEARD AS WE DROVE AWAY WAS OLD PEG LEG'S GHOST CHUCKLING?"),
                QuoteBalloon("Scrooge", "NOPE! IT WAS JUST THOSE CONFOUNDED PACK RATS CRUNCHING THEIR PEANUTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOSING_FACE, page="10",
            setting="the giant stone head has lost its nose",
            balloons=(
                QuoteBalloon("Donald", "EVEN THOUGH I AM THE FIRST GUY IN HISTORY TO MAKE A MONKEY OUT OF A MOUNTAIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.PICNIC, page="6",
            setting="he has taken his inventing shop on a picnic",
            balloons=(
                QuoteBalloon("Gyro", "I'VE INVENTED A STORM-PROOF LITTLE HOUSE —"),
                QuoteBalloon("Gyro", "BUT HOUSES ARE WHAT PEOPLE MOST WANT TO GET AWAY FROM WHEN THEY GO OPEN-AIR PICNICKING!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.RED_APPLE_SAP, page="10",
            setting="the last prize at the fair",
            balloons=(
                QuoteBalloon("Huey", "HERE, GLADSTONE, IS A BLUE RIBBON AND A TEN CENT CHECK FROM THE FAIR FOR BEING THE LAZIEST CHARACTER IN DUCKBURG!"),
                QuoteBalloon("Gladstone", "WELL, WHAT D'YOU KNOW? I EVEN MAKE IT PAY!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SURE_FIRE_GOLD_FINDER_THE, page="4",
            setting="his gold finder has found some gold, on the other side of the earth",
            balloons=(
                QuoteBalloon("Gyro", "WHICH PROVES CONFUCIUS WAS RIGHT WHEN HE SAID \"NOBODY CAN MAKE A MACHINE SO SMART THAT SOME JERK WON'T BE TOO DUMB TO RUN IT!\"", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.SAGMORE_SPRINGS_HOTEL, page="10",
            setting="his career as a hotel manager is over",
            balloons=(
                QuoteBalloon("Donald", "NOPE! NOT THE ONE PEELING POTATOES! UNCLE SCROOGE GAVE ME A JOB HE SAID BETTER SUITED MY ABILITIES!"),
                QuoteBalloon("Donald", "I'M TRAMPING THE PEELINGS INTO THE TRASH CANS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GYRO_BUILDS_A_BETTER_HOUSE, page="4",
            setting="the soft house he made is as hard as flint",
            balloons=(
                QuoteBalloon("Gyro", "I DON'T UNDERSTAND IT! BUT I GUESS EVERY INVENTOR IS ENTITLED TO A BOO-BOO ONCE IN A WHILE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GYRO_GOES_FOR_A_DIP, page="4",
            setting="he cannot swim, and did not want the neighbors to know",
            balloons=(
                QuoteBalloon("Gyro", "AT LAST IT DAWNS ON ME WHAT IS THE BEST WAY OF ALL TO SWIM IN MY POOL!", THOUGHT),
                QuoteBalloon("Gyro", "IT'S TO USE A DERRICK AND CABLE AND WATER WINGS, AND PHOOEY ON WHAT THE NEIGHBORS THINK!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.TWENTY_FOUR_CARAT_MOON_THE, page="20",
            setting="he has traded a handful of dirt for a moon made of gold",
            balloons=(
                QuoteBalloon("Scrooge", "HE GOT THE DIRT, AND I GOT THIS FABULOUS TWENTY-FOUR CARAT MOON!"),
                QuoteBalloon("Scrooge", "FIVE HUNDRED MILES THICK! OF SOLID GOLD!"),
                QuoteBalloon("Scrooge", "BUT DOGGONED IF I DON'T THINK HE GOT THE BEST OF THE BARGAIN!"),
            ),
        ),
        QuoteEntry(
            title=Titles.SPRING_FEVER, page="10",
            setting="the first day of spring has worn them out",
            balloons=(
                QuoteBalloon("nephews", "I'M DREAMING ABOUT ANOTHER DAY NOW — A RESTFUL, WONDERFUL DAY!"),
                QuoteBalloon("nephews", "WHAT DAY IS THAT?"),
                QuoteBalloon("nephews", "WHAT DAY COULD IT BE, BROTHER, BUT THE FIRST DAY OF WINTER?"),
            ),
        ),
        QuoteEntry(
            title=Titles.PYRAMID_SCHEME, page="6",
            setting="he has dug up a pyramid, and reads what the king left in it",
            balloons=(
                QuoteBalloon("Scrooge", 'IT SAYS, "KING NUTMOST THE RASH REGRETS THAT HE HAS NO TREASURE TO LEAVE IN THIS TREASURE ROOM! HE SPENT ALL OF HIS FORTUNE BUILDING THIS PYRAMID!"'),
                QuoteBalloon("Scrooge", "LIKE I'VE ALWAYS SAID, A COBBLER SHOULD STICK TO HIS LAST!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOVELORN_FIREMAN_THE, page="10",
            setting="Donald has missed his chance to be Daisy's hero",
            balloons=(
                QuoteBalloon("nephews", "UNCA DONALD MAY NOT SEEM ROMANTIC TO SOME PEOPLE, BUT DARNED IF THIS TOWN WOULDN'T BURN DOWN WITHOUT GUYS LIKE HIM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.GAB_MUFFER_THE, page="10",
            setting="his latest invention has burned up his cart",
            balloons=(
                QuoteBalloon("Gyro", "SOME DAYS AN INVENTOR SHOULD JUST STAY IN BED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.LOST_RABBIT_FOOT_THE, page="7",
            setting="a false rabbit's foot has led Gladstone to a box of coins",
            balloons=(
                QuoteBalloon("Gyro", "BUT I DID PROVE SOMETHING!", THOUGHT),
                QuoteBalloon("Gyro", "THAT ANY OLD RABBIT'S FOOT IS LUCKY IF GLADSTONE IS CARRYING IT!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.MADBALL_PITCHER_THE, page="8",
            setting="he invented one team's bats and the other team's ball, and has spoiled the game",
            balloons=(
                QuoteBalloon("Gyro", "I FEEL THAT I WASN'T SO HOT AS A PITCHER, BUT I'M JUST BEGINNING TO WARM UP AS A RUNNER!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.FROGGY_FARMER, page="10",
            setting="he runs a café, and has just caught Donald, who was wearing a frog suit",
            balloons=(
                QuoteBalloon("other:Buck", "WHAT YOU NEED IS A GOOD FEED, DONALD — SOMETHING NOURISHING!"),
                QuoteBalloon("other:Buck", "HOW ABOUT DEEP-FRIED FROG LEGS?"),
            ),
        ),
        QuoteEntry(
            title=Titles.MISSILE_FIZZLE, page="10",
            setting="he was a sweeper at the missile base, until a spy strapped him into a rocket",
            balloons=(
                QuoteBalloon("Donald", "PROF. SLYRAT HAD NO IDEA HOW MUCH MUSCLE I'D BUILT UP PUSHING THAT DOGGONED BROOM!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CLOTHES_MAKE_THE_DUCK, page="8",
            setting="Daisy's club took him for a hobo, and dressed him up to be its guest",
            balloons=(
                QuoteBalloon("Scrooge", "I'M IN DEEPEST DISGRACE! DAISY SAYS SHE'LL NEVER INVITE ME TO A PARTY AGAIN!", THOUGHT),
                QuoteBalloon("Scrooge", "AND BESIDES HAVING THAT TO BE THANKFUL FOR, I'VE ALSO ENDED UP WITH THIS RITZY SUIT OF THREADS!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.DUCK_LUCK, page="10",
            setting="the fortune cookie told him to go home to bed",
            balloons=(
                QuoteBalloon("Donald", "HOME, BOYS! HOME TO BED! ... I KNOW AT LAST WHEN I'M LICKED!"),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUND_HOUNDER, page="10",
            setting="to keep their medal they must round up thirty dogs",
            balloons=(
                QuoteBalloon("nephews", "OH, WELL, HONORS NEVER COME CHEAP!"),
            ),
        ),
        QuoteEntry(
            title=Titles.FAST_AWAY_CASTAWAY, page="4",
            setting="his survival kit for castaways has buried him in ice cream",
            balloons=(
                QuoteBalloon("Gyro", "FIRST ONE I EVER INVENTED THAT FAILED ITS TEST BY BEING TOO MUCH OF A SUCCESS! ZZZZZZZ"),
            ),
        ),
        QuoteEntry(
            title=Titles.GIFT_LION, page="4",
            setting="the lion that he was given was a Beagle Boy",
            balloons=(
                QuoteBalloon("Scrooge", "I IGNORED THE ADVICE ABOUT GIFT HORSES,"),
                QuoteBalloon("Scrooge", 'AND LOOKED THIS GIFT "LION" IN THE MOUTH!'),
            ),
        ),
        QuoteEntry(
            title=Titles.BOAT_BUSTER, page="10",
            setting="Donald's boat came in first, with the other man's motor",
            balloons=(
                QuoteBalloon("Scrooge", "YOU FEATHER-BRAIN! I KNEW YOU'D LOSE THE RACE THE MINUTE MY PEBBLE HIT YOU BACK THERE IN DUCKBURG! BUT I NEVER GUESSED YOU'D LOSE IT BY WINNING IT!"),
            ),
        ),
        QuoteEntry(
            title=Titles.MERRY_FERRY, page="10",
            setting="of a cow, to a boatload of bankers",
            balloons=(
                QuoteBalloon("Donald", "MY STEADIEST AND MOST VALUED CUSTOMER, SIRS!"),
                QuoteBalloon("Donald", "AND YOU SOMETIMES CUSTOMERS WILL JUST HAVE TO WAIT WHILE SHE PAYS HER FARE!"),
            ),
        ),
        QuoteEntry(
            title=Titles.WAY_OUT_YONDER, page="10",
            setting="of a vacation that their uncle meant to make pay",
            balloons=(
                QuoteBalloon("nephews", "UNCA DONALD'S HAPPY! HE MADE A PROFIT ON OUR VACATION!"),
                QuoteBalloon("nephews", "AFTER PAYING FOR THE WRECKED BIKES AND THE DOCTORS AND THE FREIGHT BILL —"),
                QuoteBalloon("nephews", "HE SOLD THAT DINOSAUR BONE FOR ENOUGH TO CLEAR FIVE CENTS!"),
            ),
        ),
        QuoteEntry(
            title=Titles.STALWART_RANGER, page="10",
            setting="he has got the job",
            balloons=(
                QuoteBalloon("Donald", "I'VE BEEN MADE A RANGER! I GET PAID TO STROLL AROUND THIS GIRL-INFESTED PARK LOOKING STALWART! HOW SUCCESSFUL CAN A GUY GET?", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.POSTHASTY_POSTMAN, page="4",
            setting="Gyro the postman has delivered a special letter to the main post office",
            balloons=(
                QuoteBalloon("other:a post office clerk", "YOU WANT ME TO READ THIS LETTER, MISTER INVENTOR GEARLOOSE? IT SAYS, \"YOU'RE FIRED!\""),
                QuoteBalloon("Gyro", "GOLLY! THE POST OFFICE PEOPLE EVEN GIVE THEIR EX-POSTMEN A BIG SEND-OFF, TOO!", THOUGHT),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUS_SEEKER_THE, page="20",
            setting="society people, of Uncle Scrooge",
            balloons=(
                QuoteBalloon("other:a society lady", "TOO OFTEN! HE'S STINGY, DOWDY, AND DREADFULLY BORING!"),
                QuoteBalloon("other:a society lady", "BUT HE OWNS THE CANDY-STRIPED RUBY — THE MOST FABULOUS STATUS SYMBOL IN EXISTENCE!"),
                QuoteBalloon("other:a society lady", "SO WE HAVE TO INVITE HIM TO ALL THE PARTIES — AND I MEAN ALL!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_CHEERS, page="10",
            setting="the wrong rock went to the crusher",
            balloons=(
                QuoteBalloon("Donald", "WE'D BETTER BE FAR, FAR OUT OF SIGHT WHEN KIND, GENEROUS, OLD UNCLE SCROOGE FINDS HE'S PAVED QUACK STREET WITH GOLD!"),
            ),
        ),
        QuoteEntry(
            title=Titles.CROWN_OF_THE_MAYAS, page="21",
            setting="on the way home from finding a lost city",
            balloons=(
                QuoteBalloon("Louie", "WE WERE SUPPOSED TO HAVE AN ADVENTURE TO TELL ABOUT AT THE MEETING!"),
                QuoteBalloon("nephews", "BUT WE WON'T HAVE TIME NOW TO DO ANYTHING INTERESTING, SO WE'LL JUST SIT AND LISTEN! (SIGH!)"),
            ),
        ),
        QuoteEntry(
            title=Titles.ISLE_OF_GOLDEN_GEESE, page="23",
            setting="she has sold some yellow geese to Uncle Scrooge",
            balloons=(
                QuoteBalloon("other:Fanny Featherbrain", "AND WHY? .. THE STRINGY GEESE WERE TOO TOUGH TO BAKE, THEIR FEATHERS WERE TOO HARD TO MAKE PILLOWS,"),
                QuoteBalloon("other:Fanny Featherbrain", "AND THEIR YELLOW EGGS TOO GRITTY TO EAT! ... I GUESS PEOPLE OUT IN THE MAIN WORLD ARE JUST PLAIN DUMB!"),
            ),
        ),
        QuoteEntry(
            title=Titles.JONAH_GYRO, page="4",
            setting="he has been inside a whale",
            balloons=(
                QuoteBalloon("Gyro", "NO! YOU GUYS CAN HAVE 'EM ALL! IN THE LAST TEN MINUTES I'VE SORT OF LOST MY TASTE FOR FISH!"),
            ),
        ),
    ),
    QuoteTheme.NARRATOR: (
        QuoteEntry(
            title=Titles.MIGHTY_TRAPPER_THE, page="10",
            setting="Donald and the nephews are hanging in the trees, caught in each other's traps",
            balloons=(
                QuoteBalloon("narrator", "TIME PASSES AND OUR HEROES' PLIGHT IS DISCOVERED BY PICNICKERS, WHO NOTIFY THE POLICE, WHO NOTIFY THE FIRE DEPARTMENT, WHO BRING LADDERS AND RESCUE THE MIGHTY TRAPPERS TO THE EMBARRASSING CHEERS OF HUNDREDS OF SPECTATORS! WE PICK THEM UP AGAIN IN THEIR OWN HOME!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.HARD_LOSER_THE, page="10",
            setting="Donald has just learned that the last horse wins",
            balloons=(
                QuoteBalloon("narrator", "THE NEXT TWO MINUTES ARE TOO PAINFUL TO RECORD", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.TEN_DOLLAR_DITHER, page="7",
            setting="Donald has let in a mob who all claim the ten-dollar bill he found",
            balloons=(
                QuoteBalloon("narrator", "THIS PANEL DELETED AT THE REQUEST OF THE AMERICAN ANTI-AGONY SOCIETY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.SWIMMING_SWINDLERS, page="4",
            setting="a race in which both sides are cheating",
            balloons=(
                QuoteBalloon("narrator", "SO, WITH CHEATERS BEING CHEATED BY A WORSE CHEATER, THE RACE IS OFF TO A CROOKED START! MAY THE WORST MAN WIN!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MAHARAJAH_DONALD, page="14",
            setting="a maharajah has given Donald new silks to wear",
            balloons=(
                QuoteBalloon("narrator", "MORNING CLOTHES MAKE THE MAN — BUT DONALD IN A TURBAN IS STILL SOMETHING OUT OF THE FUNNY PAPERS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.CANTANKEROUS_CAT_THE, page="7",
            setting="after a night with a howling cat",
            balloons=(
                QuoteBalloon("narrator", "MORNING COMES, AS IT SOMETIMES DOES!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTERS_OF_MELODY_THE, page="10",
            setting="Donald is hanging from a ceiling with a machine that plays one chord",
            balloons=(
                QuoteBalloon("narrator", "SO ALL IS WELL THAT ENDS SOMETIME!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.SHERIFF_OF_BULLET_VALLEY, page="26",
            setting="the hero rides into rustler country",
            balloons=(
                QuoteBalloon("narrator", "THE BADLANDS! SKULKING PLACE OF BIRDS OF PREY, OF THE VICIOUS SIDEWINDER AND SNARLING COYOTE! ITS DANK CAVES THE BREEDING PLACES OF FEAR AND HATE, AND ITS UGLY ROCKS DARK WITH THE STAIN OF CRIMES FOREVER UNRECORDED!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.LINKS_HIJINKS, page="9",
            setting="Donald has bet Gladstone ten dollars on a hole-in-one",
            balloons=(
                QuoteBalloon("narrator", "GLADSTONE MAY BE A DOPE SIX DAYS OF THE WEEK, BUT THIS IS MONDAY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.FOXY_RELATIONS, page="3",
            setting="the fox hunt",
            balloons=(
                QuoteBalloon("narrator", "AT LORD TWEEKSDALE'S, THE ELITE OF SOCIETY SET FORTH TO SEE IF ONE AMONG THEM HAS MORE ON THE BALL THAN A FOX!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.FOXY_RELATIONS, page="3",
            setting="a fox hunt, at the first fence",
            balloons=(
                QuoteBalloon("narrator", "THEN OVER COME THE RIDERS! PICTURES OF GRACE AND POISE AND INSOUCIANT DARING!", NARRATION),
                QuoteBalloon("narrator", "THEN OVER COMES DONALD DUCK!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.RACE_TO_THE_SOUTH_SEAS, page="16",
            setting="a storm-swept archipelago",
            balloons=(
                QuoteBalloon("narrator", "BROODING, MYSTERIOUS EXPANSE OF SEA-SWEPT CORAL ATOLLS, ONE OF EARTH'S LEAST-KNOWN PLACES, HERE UNCLE SCROOGE McDUCK DISAPPEARED! HE WOULD!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.VOODOO_HOODOO, page="17",
            setting="the ducks reach a rubber plantation",
            balloons=(
                QuoteBalloon("narrator", "SCROOGE'S PLANT MANAGER IS A MAN OF FEW WORDS — ALL BAD!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.LETTER_TO_SANTA, page="9",
            setting="Donald and Scrooge at the levers",
            balloons=(
                QuoteBalloon("narrator", "FIGHTING WITH STEAM SHOVELS IS AWFUL, UNLAWFUL, ESPECIALLY ON CHRISTMAS EVE!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.PIXILATED_PARROT_THE, page="19",
            setting="the ducks are home, with the parrot",
            balloons=(
                QuoteBalloon("narrator", "HOWEVER, THE WORST STORMS HAVE THE PRETTIEST RAINBOWS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.DANGEROUS_DISGUISE, page="23",
            setting="Donald is about to go into it",
            balloons=(
                QuoteBalloon("narrator", "THE BULL RING AT CHILIBURGERIA, WHERE THE ART OF GETTING KILLED HAS BEEN BALLYHOOED INTO A RIP-ROARING SHOW!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.OPERATION_ST_BERNARD, page="4",
            setting="the nephews are training theirs to rescue travelers",
            balloons=(
                QuoteBalloon("narrator", "THERE ARE TWO KINDS OF ST. BERNARDS! THE VALOROUS KIND — AND BORNWORTHY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTLY_RIVALS, page="1",
            setting="how the story opens",
            balloons=(
                QuoteBalloon("narrator", "SUMMER! THE SEASON OF FLEAS, LOCUSTS, AND NUMEROUS OTHER PLAGUES, INCLUDING LITTLE THEATER GROUPS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHTLY_RIVALS, page="9",
            setting="Donald and Gladstone meet for a duel",
            balloons=(
                QuoteBalloon("narrator", "BEHIND THE BRASS WORKS, CIVILIZATION TURNS BACK A THOUSAND YEARS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.CHRISTMAS_FOR_SHACKTOWN_A, page="1",
            setting="how the story opens",
            balloons=(
                QuoteBalloon("narrator", "MOST EVERYWHERE, KIDS LOOK FORWARD TO CHRISTMAS WITH GOGGLE-EYED GLEE, BUT IN SHACKTOWN, CHRISTMAS PROMISES TO BE JUST ANOTHER BARE, COLD, HUNGRY DAY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.GLADSTONES_USUAL_VERY_GOOD_YEAR, page="10",
            setting="Gladstone has been winning raffles",
            balloons=(
                QuoteBalloon("narrator", "WELL, THERE IS SUCH A THING AS BEING TOO LUCKY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.STATUESQUE_SPENDTHRIFTS, page="8",
            setting="two rich men are putting up statues",
            balloons=(
                QuoteBalloon("narrator", "DUCKBURG IS BY NOW AGOG — WHATEVER THAT MEANS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.HOUSEBOAT_HOLIDAY, page="9",
            setting="the nephews have thrown a barrel overboard, and Donald is in it",
            balloons=(
                QuoteBalloon("narrator", "AFTER A WHILE, DONALD COMES TO! HE PUSHES THE BUNG OUT OF THE BARREL AND LOOKS AROUND! HIS COMMENTS CANNOT BE PRINTED HERE!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.BACK_TO_THE_KLONDIKE, page="9",
            setting="off to the Klondike on foot",
            balloons=(
                QuoteBalloon("narrator", "THE CHILCOOT HASN'T CHANGED SINCE THE DAYS OF THE SOURDOUGHS, BUT THE SOURDOUGHS HAVE!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.SOME_HEIR_OVER_THE_RAINBOW, page="4",
            setting="enter Gladstone",
            balloons=(
                QuoteBalloon("narrator", "AT THIS MOMENT GLADSTONE GANDER, LOAFER, BUM, CHISELER, AND CONNOISSEUR OF THE FAST BUCK, COMES ALONG!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MONEY_STAIRS_THE, page="3",
            setting="Donald and Scrooge are going to race up a mountain",
            balloons=(
                QuoteBalloon("narrator", "ONLY ONE MAN HAS EVER CLIMBED OLD DEMON TOOTH — AND HE HAS BEEN IN A REST HOME EVER SINCE!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.ROUND_MONEY_BIN_THE, page="6",
            setting="Scrooge's new bin was going to be safe from the Beagle Boys",
            balloons=(
                QuoteBalloon("narrator", "SO GO THE BEST-LAID PLANS OF MICE AND DUCKS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.RAFFLE_REVERSAL, page="1",
            setting="how the story opens",
            balloons=(
                QuoteBalloon("narrator", "THE TROUBLE WITH LUCKY PEOPLE IS THAT THEY GO RIGHT ON BEING LUCKY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.SECRET_OF_ATLANTIS_THE, page="12",
            setting="Scrooge and Donald are at war with a bakery",
            balloons=(
                QuoteBalloon("narrator", "THERE IS NO BETTER FIGHT THAN A PIE FIGHT!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.TRALLA_LA, page="1",
            setting="how the story opens",
            balloons=(
                QuoteBalloon("narrator", "EVERYONE SOMETIMES DREAMS OF GETTING AWAY FROM THE CARES OF LIFE, OF FINDING A PLACE WHERE HE CAN BE AT EASE! EVEN UNCLE SCROOGE WOULD HAVE SUCH A DREAM — IF HE HAD TIME TO DREAM!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.DONALDS_RAUCOUS_ROLE, page="1",
            setting="how the story opens",
            balloons=(
                QuoteBalloon("narrator", "AMONG LIFE'S GREATEST BLESSINGS IS A QUIET NIGHT'S SLEEP!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.IN_THE_SWIM, page="9",
            setting="as Donald plans to cheat in a swimming race",
            balloons=(
                QuoteBalloon("narrator", "BUT THE BEST LAID PLANS OF MICE AND VILLAINS GO OFT ASKEW!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.WHALE_OF_A_STORY_A, page="6",
            setting="Donald's plan to catch a whale is working",
            balloons=(
                QuoteBalloon("narrator", "AND, FOR ONCE IN HIS LIFE, DONALD IS RIGHT!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MIGRATING_MILLIONS, page="1",
            setting="as men with machines come near Scrooge's money bin",
            balloons=(
                QuoteBalloon("narrator", 'THIS IS AN AGE OF CHANGE, OF LITTLE MEN WITH BIG MACHINES MAKING OVER THE FACE OF THE EARTH! IT IS HARD FOR OLD-TIMERS TO LIKE THIS, ESPECIALLY THOSE LIKE UNCLE SCROOGE, WHO ARE "SOT" IN THEIR WAYS!', NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.KNIGHT_IN_SHINING_ARMOR, page="9",
            setting="Donald, in armor, gets up to face the lions",
            balloons=(
                QuoteBalloon("narrator", "HE MAY BE OUT OF HIS AGE HERE — A TIN-SUITED THROWBACK IN A NYLON WORLD — BUT HE IS NEEDED!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.FORBIDDEN_VALLEY, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "BY FAR THE FIERCEST BATTLE EVER WAGED IS MAN'S BATTLE WITH THE BUGS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.PERSISTENT_POSTMAN_THE, page="1",
            setting="the opening line, of a story about a postman",
            balloons=(
                QuoteBalloon("narrator", "OF ALL THE WORLD'S UNSUNG HEROES, NONE IS MORE UNSUNG THAN THE MAILMAN!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.HALF_BAKED_BAKER_THE, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "SOMETIMES HUEY, LOUIE, AND DEWEY DUCK WONDER IF THEIR UNCLE DONALD WILL EVER AMOUNT TO MUCH!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.DODGING_MISS_DAISY, page="10",
            setting="Daisy has caught Donald, for her spring cleaning",
            balloons=(
                QuoteBalloon("narrator", "AND SO THE MOST DREADFUL DAY OF THE YEAR ENDS, AS USUAL, IN MAN'S INGLORIOUS DEFEAT!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.GOLDEN_RIVER_THE, page="9",
            setting="after Uncle Scrooge's money bin bursts",
            balloons=(
                QuoteBalloon("narrator", "WELL, THE DUCK MIND CAN TAKE ONLY SO MUCH!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.HIS_HANDY_ANDY, page="4",
            setting="the end of a yacht race",
            balloons=(
                QuoteBalloon("narrator", "THE GUY WHO GOES HOME WITH THE WHOLE POT IS UNCLE SCROOGE McDUCK, PEDDLER, SALVAGER, FINAGLER — SKIPPER OF THAT STURDY CRAFT, THE HANDY ANDY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.BLACK_WEDNESDAY, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "THE THIRD WEDNESDAY AFTER RED MONDAY IS ALWAYS BLACK WEDNESDAY IN DUCKBURG!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.WAX_MUSEUM_THE, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "THERE ARE JOBS AND JOBS IN THE WORLD, BUT DONALD NEVER SEEMS TO FIND ONE THAT HE CAN DO!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MADBALL_PITCHER_THE, page="4",
            setting="Gyro has invented a baseball bat that cannot miss",
            balloons=(
                QuoteBalloon("narrator", "LIFE WOULD BE SWEET IF ALL ITS PROBLEMS COULD BE SOLVED SO SIMPLY!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.VILLAGE_BLACKSMITH_THE, page="10",
            setting="the end of Donald's day as a blacksmith",
            balloons=(
                QuoteBalloon("narrator", "AS TOILING, REJOICING, BUNGLING, ONWARD THROUGH LIFE HE THUMPS! EACH MORNING SEES SOME TASK BEGUN THAT ENDS UP IN THE DUMPS! SOMETHING ATTEMPTED, NOTHING DONE, HE HAS EARNED HIS DAILY LUMPS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.ALL_AT_SEA, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "UNCLE SCROOGE HAS JUST MADE TEN MILLION DOLLARS — AND HE'S FUMING ABOUT IT!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MISSILE_FIZZLE, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "AT DUCKBURG'S BUSY MISSILE BASE, TIRED, BEFUDDLED MEN TEST TOWERING ROCKETS WHICH NEVER SEEM TO GET OFF THE GROUND!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.THATS_NO_FABLE, page="1",
            setting="the opening line",
            balloons=(
                QuoteBalloon("narrator", "THROUGHOUT THE AGES THE DREAM OF EVERY DUCK HAS BEEN TO HAVE ETERNAL YOUTH!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.BOAT_BUSTER, page="2",
            setting="Uncle Scrooge has bet on a boat race",
            balloons=(
                QuoteBalloon("narrator", "SO IT GOES WHEN HOT WORDS SHAPE HOT DEALS!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.NORTHEASTER_ON_CAPE_QUACK, page="8",
            setting="a storm has come up, and the light is out",
            balloons=(
                QuoteBalloon("narrator", "SOON IT DAWNS ON DUCKBURG THAT OLD LIGHTHOUSES ARE SORT OF NECESSARY, AFTER ALL!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_WRECKER, page="1",
            setting="Donald is a wrecker",
            balloons=(
                QuoteBalloon("narrator", "BOOKS ARE WRITTEN ABOUT THE MIGHT OF MEN WHO BUILD HOUSES, BUT, CONSIDER THE MIGHT OF THOSE WHO WRECK THEM!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.MASTER_WRECKER, page="10",
            setting="Donald, the wrecker, has misread an address",
            balloons=(
                QuoteBalloon("narrator", "SO, THE MIGHTIEST CITIZEN OF DUCKBURG IS HUMBLED BY THE FEEBLEST — A TINY GNAT!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.STONES_THROW_FROM_GHOST_TOWN_A, page="1",
            setting="a man is selling ranches on the radio",
            balloons=(
                QuoteBalloon("narrator", "WHO, BUT WHO, DOESN'T YEARN TO OWN A LITTLE BIT OF THIS EARTH'S SURFACE?", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.SPARE_THAT_HAIR, page="1",
            setting="Donald has a barbershop",
            balloons=(
                QuoteBalloon("narrator", "WHERE WOULD MANKIND BE WITHOUT BARBERS? ... STILL BACK IN THE BUSHES — THAT'S WHERE!", NARRATION),
            ),
        ),
        QuoteEntry(
            title=Titles.THRIFTY_SPENDTHRIFT_THE, page="1",
            setting="the start of a Christmas story",
            balloons=(
                QuoteBalloon("narrator", "EVERY YEAR ABOUT THIS TIME UNCLE SCROOGE HAS TO BUILD UP HIS COURAGE FOR THE TERRORS OF CHRISTMAS SHOPPING!", NARRATION),
            ),
        ),
    ),
}
# fmt: on

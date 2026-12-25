# Plan: more character tags, from the OCR

> Status: **review drafted 2026-12-26**, for the maintainer to mark. Nothing is applied yet.
> When the rows are marked, the accepted ones go into the tag tables in one change, as the
> place tags did (`docs/plans/atlas-place-tags.md`).

The character tags say which named characters are in which story. There are 51 of them
today, in four groups (primary, secondary, one-off and the pig villains), and they mark
about 620 stories. Barks drew hundreds more: villains, kings, professors, mayors, animals
with names. The OCR now says who speaks each line, in all 31 volumes, so the rest can be
found from it rather than by rereading the comics.

More tags do three things:

- **Tag search and the tree** find the stories of many more characters.
- **A wall of characters**, as the wall of sound effects, can stand on them. A tag's marked
  page is the page its tile would be cut from.
- **The speaker pass in `barks-ocr`** is handed each story's tagged characters as a closed
  list, so a new tag turns a free-text speaker (`other:Gus Goose`) into a name it chooses
  from. See "After the marks".

## The evidence

Counted on 2026-12-26, from the prelim OCR and the search index built from it on
2026-12-25.

- **Who speaks.** Every speech group carries a speaker call: Donald, a nephew, Scrooge, Daisy,
  Gladstone, Gyro, a story's tagged character, or free text behind `other:`. Of 1,911
  different speakers, 372 are proper names and 1,527 are descriptions ("the policeman", "a
  crowd"). 38 of the proper names are tags already.
- **Who is named.** The index has the person names said or printed in each group (716 of
  them). A name said three times or more in a story where nobody of that name speaks is in
  section D: some are characters who never speak, most are mentions.
- **The wiki** has 35 character pages; a row says so where the character has one.

Two things to know about the numbers:

- **Lines** is the number of speech groups the character speaks in that story, and **Named**
  the number where the name is said or printed. A character with one line, never named, is
  the likeliest to be a wrong speaker call.
- **First page** is the story page of the first line. A page in Roman numerals (*extra
  page*) is a gag page filed inside another story's pages, not part of that story: a row
  whose only evidence is such a page is probably about the gag page.
- A **one-pager's** page is its page in the volume (*035*), as the OCR files it.

**The proposals are mine, made from that evidence and what I know of the stories, not from
rereading the comics.** Sections A to C list what the OCR found with notes; only section D
has a guess on every row, because most of it is not characters at all.

## The rules (proposed)

1. A story gets a character's tag when the character is **named and drawn** in it: speaks,
   or is seen. A mention does not count, nor a portrait or statue. A drawn flashback does.
2. **Disney characters from outside the ducks** (Mickey, Goofy, Clara Cluck, Dumbo) are
   tagged like any other.
3. **Real and legendary people** (Santa Claus, Thor, Paul Bunyan) are tagged where they are
   drawn as characters.
4. **Named animals and robots** are characters: Bolivar is a tag already.
5. **A troop that acts as one** (the Harpies of *The Golden Fleecing*) may be one tag, as the
   Terries and the Fermies are. Mark which.
6. **The tag's name** is the fullest name the story letters: *Professor*, not *Prof.*.
7. **Its group** follows from its stories: in two or more, *Secondary Characters*; in one,
   *One-off Characters*. A pig villain goes in *Pig Villains* as well, as now.
8. **The marked page** is the first page the character speaks on, or, for section D, is first
   named on. It is a hint, to be checked when a tile is cut.

## How to mark it

Fill in **Your call** on each row: `y` to accept, `n` to reject, or what you want instead
(another name for the tag, "same as X", another page). A row left empty is undecided and is
not applied. A rule you want changed can be marked in the list above.

## A. Existing tags: stories where they speak but are not tagged

Daisy's rows are many because the speaker pass knew her by name from the start. A row with
one line is the likeliest to be another duck.

<!-- cspell:disable -->
| Tag | Story | Vol | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|---|
| Daisy Duck | *Singapore Joe* | 3 | 3 | 9 | 3 |  |  |
| Daisy Duck | *Christmas on Bear Mountain* | 5 | 1 | ii *(extra page)* | 1 | Only on an extra page filed with the story. |  |
| Daisy Duck | *Fashion in Flight* | 5 | 1 | 002 | 0 | One line, and never named: check. |  |
| Daisy Duck | *Vacation Misery* | 5 | 1 | 9 | 2 |  |  |
| Daisy Duck | *Fractious Fun* | 7 | 5 | 035 | 0 |  |  |
| Daisy Duck | *Lost in the Andes!* | 7 | 3 | v *(extra page)* | 1 | Only on an extra page filed with the story. |  |
| Daisy Duck | *Too Fit to Fit* | 7 | 3 | 002 | 0 |  |  |
| Daisy Duck | *Voodoo Hoodoo* | 7 | 5 | 33 | 2 |  |  |
| Daisy Duck | *Christmas Kiss* | 11 | 5 | 035 | 0 |  |  |
| Daisy Duck | *Frightful Face* | 13 | 8 | 036 | 0 |  |  |
| Daisy Duck | *Trick or Treat* | 13 | 8 | 33 | 1 |  |  |
| Daisy Duck | *Kitty-Go-Round* | 22 | 2 | 103 | 0 |  |  |
| Daisy Duck | *The Flying Dutchman* | 22 | 2 | 23 | 0 |  |  |
| Daisy Duck | *Mighty but Miserable* | 28 | 4 | 5 | 2 |  |  |
| Daisy Duck | *Seeing is Believing* | 28 | 1 | 035 | 2 |  |  |
| Daisy Duck | *The Status Seeker* | 30 | 1 | 5 | 0 | One line, and never named: check. |  |
| Gladstone Gander | *The Golden River* | 20 | 1 | iii *(extra page)* | 1 | Only on an extra page filed with the story. |  |
| Gladstone Gander | *The Flying Dutchman* | 22 | 1 | 23 | 0 | One line, and never named: check. |  |
| Grandma Duck | *The Lost Crown of Genghis Khan!* | 16 | 1 | iii *(extra page)* | 0 | Only on an extra page filed with the story. |  |
<!-- cspell:enable -->

## B. New characters in two stories or more

A first name alone across stories (Joe, Butch) is usually a different character in each.
Where the second story's page is an extra page, the character is probably a one-off.

<!-- cspell:disable -->
| Character | Stories (lines, first page) | Wiki | Note | Your call |
|---|---|---|---|---|
| Gus Goose | *Donald's Grandma Duck* (35, page 1); *Grandma's Present* (24, page 3); *The Sheepish Cowboys* (3, page 2); *The Weather Watchers* (2, page 3); *Free Ski Spree* (1, page 2); *The Beauty Queen* (2, page 2); *Milktime Melodies* (5, page 3); *On the Dream Planet* (29, page 1); *The Day the Farm Stood Still* (4, page 2); *The Training Farm Fuss* (7, page 5); *Too Much Help* (2, page 2); *The Cube* (7, page 2) | yes | Grandma Duck's farmhand. |  |
| Joe | *Maharajah Donald* (1, page 3); *Pool Sharks* (1, page 6); *The Horseradish Story* (5, page 15); *The Black Forest Rescue* (2, page 2); *The Wax Museum* (1, page 7); *The Fraidy Falcon* (3, page 7); *Mechanized Mess* (1, page 145) |  | A first name: likely a different Joe in each story. |  |
| Butch | *Ten-Dollar Dither* (6, page 8); *Swimming Swindlers* (9, page 1); *Truant Officer Donald* (3, page 1); *The Pixilated Parrot* (10, page 7); *Pool Sharks* (1, page 5) |  | A first name: likely a different Butch in each story. |  |
| Pedro | *The Tramp Steamer* (1, page 4); *The Ghost of the Grotto* (1, page 2); *The Gilded Man* (1, page 8); *That's No Fable!* (11, page 12) |  | A first name: likely a different Pedro in each story. |  |
| Farmer Bumpkin | *Touche Toupee* (20, page 2); *The Day the Farm Stood Still* (4, page 5); *The Training Farm Fuss* (2, page 5) |  |  |  |
| Tony | *The Ghost of the Grotto* (1, page 2); *Somethin' Fishy Here* (1, page 3); *The Golden River* (3, page 7) |  | A first name: likely a different Tony in each story. |  |
| Bossy | *The Day the Farm Stood Still* (2, page 4); *Merry Ferry* (3, page 3) |  | A cow's name: one cow, or two? |  |
| Buffo | *Buffo or Bust* (2, page 002); *The Second-Richest Duck* (2, page iii *(extra page)*) |  | The second story's page (iii) is an extra page filed with that story, not the story: likely a one-off. |  |
| Bulgewallet | *Dueling Tycoons* (3, page 030); *The Case of the Sticky Money* (3, page ii *(extra page)*) |  | The second story's page (ii) is an extra page filed with that story, not the story: likely a one-off. |  |
| Clerkly | *A Spicy Tale* (1, page 18); *Lost Beneath the Sea* (3, page 1) |  |  |  |
| Dobbin | *The Sheepish Cowboys* (3, page 2); *The Whole Herd of Help* (4, page 4) |  | A horse's name: one horse, or two? |  |
| Gypo | *A Prank Above* (3, page 002); *Trick or Treat* (3, page v *(extra page)*) |  | The second story's page (v) is an extra page filed with that story, not the story: likely a one-off. |  |
| Leo | *Gift Lion* (6, page 3); *Medaling Around* (1, page 9) |  | A lion's name: one lion, or two? |  |
| Miss Quackfaster | *The Pied Piper of Duckburg* (3, page 6); *A Spicy Tale* (3, page 1) |  |  |  |
| Miss Twidley | *Land of the Pygmy Indians* (1, page 29); *Relative Reaction* (1, page 035) |  |  |  |
| Mrs. McMooch | *Cash on the Brain* (5, page 002); *The Mysterious Stone Ray* (5, page iv *(extra page)*) |  | The second story's page (iv) is an extra page filed with that story, not the story: likely a one-off. |  |
| Mrs. Van Richgilt | *Come as You are* (1, page 035); *The Great Steamboat Race* (1, page iv *(extra page)*) |  | The second story's page (iv) is an extra page filed with that story, not the story: likely a one-off. |  |
| Ratface | *Isle of Golden Geese* (9, page 6); *The Many Faces of Magica De Spell* (14, page 2) |  |  |  |
| Santa Claus | *Toyland* (11, page 1); *Letter to Santa* (14, page 21) |  | Speaks in both. |  |
<!-- cspell:enable -->

## C. New one-off characters, by volume

314 characters who speak in one story. *One name only* marks a name that could be a
first name or a nickname; *an ordinary word* one that may not be a name at all.

<!-- cspell:disable -->
**Volume 1**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Red Eye | *Donald Duck Finds Pirate Gold* | 12 | 14 | 0 |  |  |
| Yellow Beak | *Donald Duck Finds Pirate Gold* | 85 | 4 | 0 |  |  |
| Jazzbo | *Good Deeds* | 2 | 8 | 0 | One name only. |  |
| Minnie Mudhen | *Lifeguard Daze* | 3 | 5 | 0 |  |  |
| S. McPooch | *The Mighty Trapper* | 1 | 5 | 0 | One line, and never named. |  |
| Schnapps | *The Mighty Trapper* | 1 | 7 | 0 | An ordinary word: a name here? One line, and never named. |  |

**Volume 2**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Honest Hal | *Donald's Bay Lot* | 6 | 1 | 0 |  |  |
| Farragut | *Farragut the Falcon* | 4 | 3 | 0 | One name only. |  |
| Smith | *Farragut the Falcon* | 7 | 4 | 0 | An ordinary word: a name here? |  |
| Foxy Pete | *Frozen Gold* | 30 | 7 | 0 |  |  |
| Klondike Joe | *Frozen Gold* | 2 | 24 | 0 |  |  |
| Mayor Fizzlebudget | *Frozen Gold* | 8 | 2 | 0 |  |  |
| Scarface | *Frozen Gold* | 5 | 3 | 0 | One name only. |  |
| J.P. Diamondtubs | *Rival Boatmen* | 32 | 1 | 2 |  |  |
| Dr. Peek | *Ten Cents' Worth of Trouble* | 2 | 3 | 0 |  |  |
| Poochley | *Ten Cents' Worth of Trouble* | 2 | 9 | 2 | One name only. |  |
| Hamilton | *The Hard Loser* | 3 | 7 | 14 | One name only. |  |
| Dr. U. Qwik | *The Mad Chemist* | 4 | 7 | 1 |  |  |
| Jingo | *Too Many Pets* | 2 | 25 | 39 | One name only. |  |

**Volume 3**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Miss Swansdown-Swoonsudden | *Jet Rescue* | 9 | 6 | 0 |  |  |
| Gnapoleon | *Mystery of the Swamp* | 5 | 12 | 3 | One name only. |  |
| Gnostradamus | *Mystery of the Swamp* | 2 | 18 | 1 | One name only. |  |
| Singapore Joe | *Singapore Joe* | 18 | 1 | 1 |  |  |
| Tabby | *Singapore Joe* | 3 | 6 | 1 | An ordinary word: a name here? |  |
| Esmeralda | *Ten-Dollar Dither* | 2 | 5 | 1 | One name only. |  |
| Miss Moosey | *Ten-Dollar Dither* | 8 | 4 | 0 |  |  |
| Doctor Quackfaster | *The Firebug* | 2 | 3 | 0 | Not Miss Quackfaster (section B). |  |
| Pappy | *The Great Ski Race* | 8 | 4 | 0 | One name only. |  |
| Doctor Quackwak | *The Icebox Robber* | 5 | 9 | 0 |  |  |
| Clarabelle | *The Riddle of the Red Hat* | 3 | 1 | 2 | Clarabelle Cow, a Disney star. One name only. |  |
| Goofy | *The Riddle of the Red Hat* | 29 | 4 | 10 | A Disney star from outside the ducks. An ordinary word: a name here? |  |
| Harvey Whoosit | *The Riddle of the Red Hat* | 9 | 8 | 1 |  |  |
| Mickey Mouse | *The Riddle of the Red Hat* | 64 | 1 | 2 | A Disney star from outside the ducks. |  |
| Minnie Mouse | *The Riddle of the Red Hat* | 19 | 1 | 1 | A Disney star from outside the ducks. |  |
| Cousin Coot | *Webfooted Wrangler* | 11 | 2 | 0 |  |  |

**Volume 4**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Deltoid Biceppa | *Biceps Blues* | 9 | 8 | 2 |  |  |
| Susy | *Biceps Blues* | 8 | 9 | 0 | One name only. |  |
| Professor Mollicule | *Donald Duck's Atom Bomb* | 32 | 3 | 0 |  |  |
| Professor Sleezy | *Donald Duck's Atom Bomb* | 18 | 3 | 0 |  |  |
| Throckmorton | *Going Buggy* | 1 | 10 | 1 | One name only. |  |
| Clipski | *Jam Robbers* | 2 | 1 | 3 | One name only. |  |
| J. Pluto Cratt | *Jam Robbers* | 3 | 5 | 1 |  |  |
| Piggy | *Maharajah Donald* | 1 | 2 | 0 | An ordinary word: a name here? One line, and never named. |  |
| Scarpuss McKnucks | *The Bill Collectors* | 2 | 2 | 0 |  |  |
| Tagalong | *The Smugsnorkle Squattie* | 1 | 6 | 4 | One name only. |  |
| Hogan | *The Terror of the River!!* | 6 | 4 | 0 | An ordinary word: a name here? |  |
| Raffles | *Turkey Raffle* | 1 | 3 | 0 | An ordinary word: a name here? One line, and never named. |  |

**Volume 5**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Fate | *Adventure Down Under* | 1 | 2 | 0 | An ordinary word: a name here? One line, and never named. |  |
| Professor Argus Gimleteye | *Adventure Down Under* | 5 | 1 | 0 |  |  |
| Edgerton | *Christmas on Bear Mountain* | 4 | 2 | 1 | One name only. |  |
| James | *Christmas on Bear Mountain* | 2 | 4 | 3 | One name only. |  |
| Franchy | *The Ghost of the Grotto* | 1 | 2 | 1 | One name only. |  |
| Montmorency | *The Ghost of the Grotto* | 6 | 21 | 0 | One name only. |  |
| Senator Soapbox | *Vacation Misery* | 1 | 3 | 0 | One line, and never named. |  |
| Pablo Mañana | *Volcano Valley* | 40 | 3 | 0 |  |  |
| Texas Tex | *Volcano Valley* | 7 | 19 | 0 |  |  |

**Volume 6**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Fuzzy Wuzzy | *Darkest Africa* | 1 | 6 | 0 | One line, and never named. |  |
| Sir Gnatbugg-Mothley | *Darkest Africa* | 7 | 3 | 0 |  |  |
| Madame X | *Donald of the Coast Guard* | 3 | 7 | 0 |  |  |
| Frank Bucko | *Foxy Relations* | 3 | 3 | 2 |  |  |
| Lord Tweeksdale | *Foxy Relations* | 7 | 10 | 1 |  |  |
| Mayor Stiff-Shirt | *Going Ape* | 2 | 9 | 0 |  |  |
| Mr. Van Astorbilt | *Going Ape* | 1 | 9 | 0 | One line, and never named. |  |
| Mrs. Stiff-Shirt | *Going Ape* | 1 | 8 | 0 | One line, and never named. |  |
| Mrs. Van Astorbilt | *Going Ape* | 3 | 8 | 0 |  |  |
| Baron De Sleezy | *Rocket Race to the Moon* | 12 | 4 | 2 |  |  |
| Professor Cosmic | *Rocket Race to the Moon* | 11 | 1 | 0 |  |  |
| Professor Gamma | *Rocket Race to the Moon* | 8 | 1 | 0 |  |  |
| Blacksnake McQuirt | *Sheriff of Bullet Valley* | 53 | 4 | 0 |  |  |
| Old Jim Diamond | *Sheriff of Bullet Valley* | 34 | 7 | 0 |  |  |
| Diamond Dick | *The Old Castle's Secret* | 9 | 31 | 1 |  |  |
| Scottie McTerrier | *The Old Castle's Secret* | 13 | 4 | 0 |  |  |
| Angina Arthritis | *Wired* | 7 | 6 | 0 |  |  |
| Senorita Casaba Cantaloupa | *Wired* | 5 | 4 | 0 |  |  |

**Volume 7**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Mrs. Gobblechin | *Donald Duck's Worst Nightmare* | 6 | 7 | 0 |  |  |
| Professor McArchives | *Lost in the Andes!* | 3 | 3 | 0 |  |  |
| Tombsbury | *Lost in the Andes!* | 6 | 3 | 3 | One name only. |  |
| Wormsley | *Lost in the Andes!* | 8 | 3 | 4 | One name only. |  |
| Mr. Buckboard | *Pizen Spring Dude Ranch* | 5 | 1 | 0 |  |  |
| Pete | *Pizen Spring Dude Ranch* | 3 | 1 | 0 | One name only. |  |
| Sylvester Shyster | *Race to the South Seas!* | 9 | 1 | 0 |  |  |
| Finnegan | *Truant Officer Donald* | 3 | 2 | 2 | One name only. |  |

**Volume 8**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Herman the Hermit | *Land of the Totem Poles* | 6 | 8 | 0 |  |  |
| Herman | *Letter to Santa* | 1 | 9 | 0 | One name only. One line, and never named. |  |
| Noble X. Ample | *Serum to Codfish Cove* | 7 | 6 | 0 |  |  |
| Governor Hawg | *The Goldilocks Gambit* | 7 | 8 | 0 |  |  |

**Volume 9**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Zippo | *Big-Top Bedlam* | 47 | 7 | 12 | One name only. |  |
| King Nevvawaza | *In Ancient Persia* | 24 | 12 | 0 |  |  |
| Prince Cad Ali Cad | *In Ancient Persia* | 19 | 16 | 0 |  |  |
| Madame de Crepit | *You Can't Guess!* | 7 | 8 | 0 |  |  |
| Professor Orville Orb | *You Can't Guess!* | 9 | 12 | 0 |  |  |

**Volume 10**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Miss Lily de la Field | *Billions to Sneeze At* | 5 | 9 | 0 |  |  |
| Mr. O'Dope | *Billions to Sneeze At* | 4 | 8 | 0 |  |  |
| Cloakan Dagger | *Dangerous Disguise* | 1 | 4 | 0 | One line, and never named. |  |
| F.B. McEye | *Dangerous Disguise* | 1 | 4 | 0 | One line, and never named. |  |
| Gaston | *Dangerous Disguise* | 3 | 16 | 1 | One name only. |  |
| Madame Triple-X | *Dangerous Disguise* | 45 | 5 | 0 |  |  |
| Operator Minus-X | *Dangerous Disguise* | 5 | 9 | 0 |  |  |
| Operator X | *Dangerous Disguise* | 1 | 4 | 0 | One line, and never named. |  |
| Operator XX | *Dangerous Disguise* | 7 | 3 | 0 |  |  |
| Pierre | *Dangerous Disguise* | 2 | 16 | 1 | One name only. |  |
| Scotland X. McYard | *Dangerous Disguise* | 2 | 13 | 0 |  |  |
| Don Gaspar | *In Old California!* | 6 | 11 | 6 |  |  |
| Ezry | *In Old California!* | 11 | 21 | 8 | One name only. |  |
| Panchita | *In Old California!* | 11 | 11 | 19 | One name only. |  |
| Rolando | *In Old California!* | 8 | 15 | 22 | One name only. |  |
| Sairy | *In Old California!* | 1 | 22 | 1 | One name only. |  |
| Tina | *In Old California!* | 5 | 11 | 5 | One name only. |  |
| Professor McDome | *No Such Varmint* | 11 | 7 | 0 |  |  |
| Bratley | *Pool Sharks* | 2 | 8 | 1 | One name only. |  |
| Pudge | *Pool Sharks* | 1 | 6 | 0 | One name only. One line, and never named. |  |

**Volume 11**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Mr Murphy | *Gladstone's Terrible Secret* | 1 | 2 | 0 | One line, and never named. |  |
| Mrs Murphy | *Gladstone's Terrible Secret* | 2 | 2 | 0 |  |  |
| Snake-in-the-Grass | *Spending Money* | 1 | 8 | 0 | One name only. One line, and never named. |  |
| Maria | *The Gilded Man* | 2 | 8 | 1 | An ordinary word: a name here? |  |
| Philo T. Ellic | *The Gilded Man* | 28 | 5 | 9 |  |  |
| Sprigley | *The Gilded Man* | 2 | 5 | 0 | One name only. |  |
| Sharky | *The Golden Helmet* | 38 | 6 | 2 | One name only. |  |

**Volume 12**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Captain Seafoam McDuck | *The Horseradish Story* | 4 | 2 | 0 | Scrooge's forebear. |  |
| Swindle McSue | *The Horseradish Story* | 6 | 2 | 0 |  |  |
| Opu Nui | *The Menehune Mystery* | 17 | 20 | 0 |  |  |
| Hop Sing | *Tralla La* | 7 | 13 | 0 |  |  |

**Volume 13**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Professor Batty | *Flip Decision* | 8 | 1 | 0 | Also named as Prof. Batty. |  |
| Monsieur Le Blade | *Hobblin' Goblins* | 3 | 9 | 0 |  |  |
| Mr. Winterbeard | *Much Ado about Quackly Hall* | 30 | 2 | 0 |  |  |
| Mr. Kolb | *Omelet* | 1 | 5 | 0 | One line, and never named. |  |
| Farmer Pumpkindew | *The Master Rainmaker* | 2 | 5 | 0 |  |  |
| Mr. Cornsilk | *The Master Rainmaker* | 1 | 10 | 0 | One line, and never named. |  |
| Beelzebub | *Trick or Treat* | 2 | 18 | 13 | One name only. |  |
| Smorgie | *Trick or Treat* | 2 | 21 | 7 | One name only. |  |
| Witch Hazel | *Trick or Treat* | 113 | 1 | 1 | Her only Barks story. Has a wiki page. |  |
| Old Bombastro | *Worm Weary* | 2 | 6 | 0 |  |  |

**Volume 14**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Digger | *Riches, Riches, Everywhere!* | 10 | 3 | 0 | An ordinary word: a name here? |  |
| Punter | *Riches, Riches, Everywhere!* | 13 | 3 | 0 | An ordinary word: a name here? |  |
| Monsieur Mattressface | *The Fabulous Philosopher's Stone* | 29 | 5 | 1 |  |  |
| Eiprah Ali | *The Golden Fleecing* | 29 | 2 | 2 |  |  |
| Harpie Agnes | *The Golden Fleecing* | 26 | 20 | 0 |  |  |
| Harpie Bessie | *The Golden Fleecing* | 1 | 21 | 0 | One line, and never named. |  |
| Harpie Fay | *The Golden Fleecing* | 2 | 21 | 0 |  |  |
| Harpie Inez | *The Golden Fleecing* | 1 | 21 | 0 | One line, and never named. |  |
| Horseshoe Hogg | *The Great Steamboat Race* | 13 | 1 | 2 |  |  |
| Lubricated Lightning | *The Tuckered Tiger* | 1 | 9 | 4 |  |  |

**Volume 15**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Professor Quahog | *A Descent Interval* | 16 | 3 | 0 |  |  |
| Professor Squid | *A Descent Interval* | 3 | 3 | 0 |  |  |
| Miss Penny Wise | *Flour Follies* | 10 | 9 | 0 |  |  |
| Mrs. Heartless | *Flour Follies* | 8 | 6 | 0 |  |  |
| Mrs. McChain | *Flour Follies* | 1 | 5 | 0 | One line, and never named. Also lettered McChain. |  |
| Mrs. Goldbrick | *The Daffy Taffy Pull* | 3 | 5 | 0 |  |  |
| Wild Bill Trueshot | *The Ghost Sheriff of Last Gasp* | 36 | 3 | 2 |  |  |
| Hairy Harry | *Turkey Trot at One Whistle* | 18 | 6 | 4 | Has a wiki page. |  |
| Dr. Superthink | *Wispy Willie* | 14 | 6 | 1 |  |  |
| Jeems | *Wispy Willie* | 1 | 2 | 0 | One name only. One line, and never named. |  |

**Volume 16**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Mesmer J. Spellcaster | *Back to Long Ago!* | 16 | 1 | 3 |  |  |
| Sidewalk Sam | *Land of the Pygmy Indians* | 6 | 1 | 1 |  |  |
| Blackheart Beagle | *The Fantastic River Race* | 12 | 2 | 0 | The Beagle Boys' grandfather: the Grandpa Beagle of *The Money Well* too? |  |
| Ratchet Gearloose | *The Fantastic River Race* | 34 | 3 | 0 | Gyro's grandfather. |  |

**Volume 17**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Porkmuscle J. Hamfat | *Good Canoes and Bad Canoes* | 1 | 5 | 1 |  |  |
| Mrs. Murphy | *Searching for a Successor* | 2 | 8 | 0 |  |  |
| Don Pedro | *Secret of Hondorica* | 10 | 9 | 2 |  |  |
| Chief Bounding Rabbit | *The Olympic Hopeful* | 2 | 4 | 0 |  |  |
| Fulldrip Pulpbugle | *The Olympic Hopeful* | 5 | 6 | 1 |  |  |
| Whirlman Dervish | *The Olympic Hopeful* | 2 | 7 | 1 |  |  |
| Mr. Brasshorn | *Trouble Indemnity* | 22 | 1 | 0 |  |  |
| Mugger Jones | *Trouble Indemnity* | 2 | 8 | 0 |  |  |

**Volume 18**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Puppy | *Donald's Pet Service* | 1 | 3 | 0 | An ordinary word: a name here? One line, and never named. |  |
| Mrs. Van Snootley | *Knight in Shining Armor* | 5 | 5 | 0 |  |  |
| Reggie de Pyster | *Knight in Shining Armor* | 4 | 7 | 0 |  |  |
| Angelboy | *Special Delivery* | 7 | 5 | 3 | One name only. |  |
| Mr. Faraway | *Special Delivery* | 13 | 1 | 0 |  |  |
| Mr. Jinglepurse | *Special Delivery* | 6 | 9 | 0 |  |  |
| Roscoe | *The Code of Duckburg* | 1 | 8 | 14 | One name only. |  |
| Mrs. Hogby | *The Day Duckburg Got Dyed* | 1 | 10 | 0 | One line, and never named. |  |
| Prof. Brainwhiz | *The Runaway Train* | 2 | 6 | 10 |  |  |

**Volume 19**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Mozo | *Forbidden Valley* | 6 | 8 | 5 | One name only. |  |
| Catapult | *Old Froggie Catapult* | 15 | 2 | 0 | An ordinary word: a name here? |  |
| Comet Tail | *Old Froggie Catapult* | 1 | 5 | 0 | One line, and never named. |  |
| Professor Missilebug | *Rocket Race Around the World* | 3 | 3 | 0 |  |  |
| Professor Sliderule | *Rocket Race Around the World* | 11 | 1 | 0 |  |  |
| Mr. Birdmind | *The Persistent Postman* | 8 | 3 | 0 |  |  |
| Mr. Rockdust | *The Persistent Postman* | 9 | 3 | 0 |  |  |
| Doctor Thinknoble | *The Titanic Ants!* | 23 | 9 | 1 |  |  |
| Mrs. Goldwad | *The Titanic Ants!* | 1 | 17 | 0 | One line, and never named. |  |

**Volume 20**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Shoeless Pashly | *City of Golden Roofs* | 13 | 6 | 0 |  |  |
| Old Blackie | *Getting Thor* | 2 | 3 | 0 |  |  |
| Speedy | *Inventor of Anything* | 10 | 2 | 0 | An ordinary word: a name here? |  |
| Jocko | *September Scrimmage* | 6 | 3 | 2 | One name only. |  |
| Mr. Clerkmore | *The Golden River* | 3 | 2 | 0 |  |  |
| El Jackal | *The Mines of King Solomon* | 19 | 11 | 5 |  |  |
| Grandpa Beagle | *The Money Well* | 10 | 23 | 0 | Blackheart Beagle (*The Fantastic River Race*)? Then he is recurring. |  |

**Volume 21**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Eggetha | *A Honey of a Hen* | 3 | 5 | 0 | One name only. |  |
| Porgie | *A Honey of a Hen* | 2 | 1 | 0 | One name only. |  |
| Ollie Eiderduck | *Christmas in Duckburg* | 27 | 5 | 0 |  |  |
| Brer Fox | *The Flying Farmhand* | 20 | 2 | 0 | A Disney star from outside the ducks. Has a wiki page. |  |
| Dumbo | *The Flying Farmhand* | 12 | 1 | 0 | A Disney star from outside the ducks. One name only. Has a wiki page. |  |
| Chief Feathergoose | *The Lovelorn Fireman* | 11 | 1 | 0 |  |  |
| Zeke Wolf | *The Sheepish Cowboys* | 15 | 4 | 2 |  |  |
| Dread Valley Sandy | *Tracking Sandy* | 21 | 3 | 0 |  |  |

**Volume 22**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Captain Seabug | *His Handy Andy* | 2 | 2 | 0 |  |  |
| Colonel Rawcuss Yellowpress | *His Handy Andy* | 1 | 1 | 1 |  |  |
| Commodore Leadpipe J. Cinch | *His Handy Andy* | 1 | 1 | 0 | One line, and never named. |  |
| Cornwell Mushmore | *His Handy Andy* | 1 | 1 | 0 | One line, and never named. |  |
| Lord Taffrail | *His Handy Andy* | 2 | 1 | 0 |  |  |
| Cluckery Cluck | *Krankenstein Gyro* | 8 | 2 | 0 |  |  |
| Manager Coot | *The Money Champ* | 5 | 7 | 0 |  |  |
| Captain Stalwart | *The Strange Shipwrecks* | 3 | 3 | 0 |  |  |
| Saltwind McSpray | *The Strange Shipwrecks* | 11 | 7 | 0 |  |  |
| Muchkale | *The Twenty-four Carat Moon* | 31 | 15 | 1 | One name only. |  |

**Volume 23**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Blubber Face | *Black Wednesday* | 5 | 4 | 0 |  |  |
| Clarabelle Cow | *Donald's Party* | 5 | 3 | 0 | A Disney star from outside the ducks. |  |
| Cora Crane | *Donald's Party* | 4 | 3 | 1 |  |  |
| Mr. Growl | *Knights of the Flying Sleds* | 4 | 1 | 0 |  |  |
| Mrs. Growl | *Knights of the Flying Sleds* | 1 | 1 | 0 | One line, and never named. |  |
| Chief Brass Eagle | *Riding the Pony Express* | 9 | 3 | 0 |  |  |
| Chief Scissor Bill | *Riding the Pony Express* | 9 | 3 | 0 |  |  |
| Sam Buckwheat | *The Beauty Queen* | 11 | 3 | 1 |  |  |
| Silas Shoat | *The Beauty Queen* | 8 | 3 | 1 |  |  |
| Miss Hawg | *The Christmas Cha Cha* | 1 | 12 | 0 | One line, and never named. |  |
| Mr. Grouch | *The Christmas Cha Cha* | 1 | 3 | 0 | One line, and never named. |  |
| Mrs. De Fox | *The Christmas Cha Cha* | 1 | 9 | 0 | One line, and never named. |  |
| Mrs. Jay | *The Christmas Cha Cha* | 1 | 7 | 0 | One line, and never named. |  |
| Mrs. Kess | *The Christmas Cha Cha* | 2 | 3 | 0 |  |  |
| Mrs. Van Kow | *The Christmas Cha Cha* | 1 | 11 | 0 | One line, and never named. |  |
| Rosita | *The Christmas Cha Cha* | 2 | 12 | 6 | One name only. |  |
| Clara Cluck | *The Double Date* | 11 | 1 | 0 | A Disney star from outside the ducks. |  |
| Rockhead Rooster | *The Double Date* | 16 | 2 | 0 |  |  |
| Gwendolyn | *The Good Deeds* | 1 | 4 | 1 | One name only. |  |
| Old Pupp | *The Good Deeds* | 3 | 1 | 0 |  |  |
| Miss De Wak | *The Librarian* | 6 | 1 | 0 |  |  |
| Mrs. Snootmore | *The Master Glasser* | 7 | 1 | 0 |  |  |
| Poopsie | *The Master Glasser* | 1 | 2 | 5 | One name only. |  |
| Bossy Cow | *The Snow Chaser* | 8 | 3 | 0 |  |  |
| Ike | *The Wax Museum* | 5 | 7 | 1 | One name only. |  |
| Brave Eagle | *Trail Tycoon* | 9 | 3 | 0 |  |  |

**Volume 24**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Dr. Quacker | *Fun? What's That?* | 4 | 2 | 0 |  |  |
| Yogi Wisenik | *Fun? What's That?* | 1 | 5 | 0 | One line, and never named. |  |
| Angus McWhisker | *Hound of the Whiskervilles* | 9 | 7 | 0 |  |  |
| Ben | *On the Dream Planet* | 1 | 5 | 1 | One name only. |  |
| Googie | *On the Dream Planet* | 3 | 3 | 2 | One name only. |  |
| Orville | *On the Dream Planet* | 1 | 5 | 1 | One name only. |  |
| Tom | *On the Dream Planet* | 1 | 5 | 0 | An ordinary word: a name here? One line, and never named. |  |
| Von Brawn | *On the Dream Planet* | 1 | 5 | 0 | One line, and never named. |  |
| Samuel Goldfinch | *War Paint* | 12 | 1 | 1 |  |  |
| McGonnigle | *Yoicks! The Fox!* | 3 | 2 | 1 | One name only. |  |

**Volume 25**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Buck | *Froggy Farmer* | 12 | 3 | 1 | An ordinary word: a name here? |  |
| General Bragg | *Missile Fizzle* | 8 | 1 | 0 |  |  |
| Prof. Slyrat | *Missile Fizzle* | 22 | 4 | 0 |  |  |
| Old Grouchy | *Peril of the Black Forest* | 4 | 4 | 0 |  |  |
| Roger | *The Day the Farm Stood Still* | 10 | 4 | 12 | An ordinary word: a name here? |  |
| Steady Heddy | *The Day the Farm Stood Still* | 12 | 3 | 0 |  |  |
| Baby | *The Dog-sitter* | 1 | 10 | 0 | An ordinary word: a name here? One line, and never named. |  |
| Mr. Snootley | *The Dog-sitter* | 3 | 2 | 0 |  |  |
| Mrs. Snootley | *The Dog-sitter* | 9 | 2 | 0 |  |  |
| Castaway | *The Fraidy Falcon* | 9 | 2 | 0 | An ordinary word: a name here? |  |
| Billy Goat | *The Reversed Rescue* | 2 | 5 | 1 |  |  |
| Angus | *The Training Farm Fuss* | 2 | 4 | 17 | One name only. |  |
| Mayor Hog | *The Village Blacksmith* | 7 | 6 | 0 |  |  |
| Packy | *The Whole Herd of Help* | 4 | 3 | 0 | One name only. |  |
| I.M. Slick | *Turkey Trouble* | 6 | 4 | 1 |  |  |
| Muddy Dick | *Whale of a Good Deed* | 1 | 5 | 10 |  |  |
| Sandy McCinder | *Whale of a Good Deed* | 8 | 8 | 0 |  |  |

**Volume 26**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Boogerbooboo | *Bongo on the Congo* | 3 | 8 | 0 | One name only. |  |
| Goliath | *Duckburg's Day of Peril* | 3 | 1 | 9 | One name only. |  |
| Mr. Horrorstuff | *Duckburg's Day of Peril* | 8 | 1 | 0 |  |  |
| Balder | *Mythtic Mystery* | 9 | 4 | 0 | An ordinary word: a name here? |  |
| Hercules | *Mythtic Mystery* | 4 | 10 | 0 | One name only. |  |
| Odin | *Mythtic Mystery* | 11 | 5 | 8 | One name only. |  |
| Thor | *Mythtic Mystery* | 11 | 4 | 12 | One name only. |  |
| Vulcan | *Mythtic Mystery* | 11 | 9 | 14 | One name only. |  |
| Charley | *That's No Fable!* | 2 | 18 | 1 | One name only. |  |
| J. Slick | *That's No Fable!* | 10 | 2 | 0 |  |  |
| Pablo | *That's No Fable!* | 8 | 12 | 8 | One name only. |  |
| Knuckleball Noogan | *The Madball Pitcher* | 3 | 4 | 3 |  |  |
| Mr. Giltfilcher | *Wily Rival* | 1 | 4 | 0 | One line, and never named. |  |
| Mr. Ipsquiggle | *Wily Rival* | 2 | 4 | 0 |  |  |

**Volume 27**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Doctor Yardbird | *Bottled Battlers* | 2 | 9 | 0 |  |  |
| Gussie Fussy | *Daringly Different* | 3 | 1 | 0 |  |  |
| Captain Gadabout | *Lost Frontier* | 4 | 2 | 0 |  |  |
| Auntie Chickadee | *Maple Sugar Time (How Sweet It Is!)* | 6 | 9 | 0 |  |  |
| King Notraks | *Mr. Private Eye* | 7 | 8 | 0 |  |  |
| Foots Diamond | *Ring Leader Roundup* | 5 | 4 | 0 |  |  |
| Wormley | *Ruling the Roost* | 1 | 7 | 0 | One name only. One line, and never named. |  |
| Gasmore Gravytrain | *Sitting High* | 3 | 7 | 0 |  |  |
| Snarlin Grando | *Sitting High* | 3 | 3 | 3 |  |  |
| Tallin De Saddle | *Sitting High* | 4 | 5 | 0 |  |  |

**Volume 28**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Mr. Quacksoap | *Buffaloed by Buffaloes* | 15 | 1 | 0 |  |  |
| Prof. Dustdiver | *Cave of Ali Baba* | 33 | 5 | 0 |  |  |
| Ludwig Von Drake | *Flowers Are Flowers* | 2 | 083 | 0 | Barks did not draw him: page 083 to check. |  |
| Mr. Sarrpuss | *Much Luck McDuck* | 21 | 2 | 0 |  |  |
| Chief O'Teal | *The Unsafe Safe* | 8 | 7 | 0 |  |  |

**Volume 29**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| John D. Rockerduck | *Boat Buster* | 13 | 1 | 1 | His only Barks story. |  |
| Senator Birdfriend | *Eagle Savers* | 15 | 1 | 0 |  |  |
| Pruneface | *Hound Hounder* | 1 | 4 | 0 | One name only. One line, and never named. |  |
| Dr. Livingstump | *Jungle Bungle* | 22 | 2 | 0 |  |  |
| Mrs. Ramrodd | *Merry Ferry* | 3 | 5 | 0 |  |  |
| Mrs. Storkly | *Movie Mad* | 4 | 3 | 0 |  |  |
| Mr. Gales | *Northeaster on Cape Quack* | 14 | 3 | 0 |  |  |
| Weasel | *Northeaster on Cape Quack* | 5 | 2 | 0 | An ordinary word: a name here? |  |
| Miss Chalkdust | *Storm Dancers* | 4 | 12 | 0 |  |  |
| Mr. Stumble | *The Candy Kid* | 26 | 2 | 0 |  |  |
| Pluto | *The Day the Mountain Shook* | 6 | 2 | 0 | A Disney star from outside the ducks. One name only. |  |

**Volume 30**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| Foulcrook | *Crown of the Mayas* | 29 | 5 | 1 | One name only. Has a wiki page. |  |
| Slyviper | *Crown of the Mayas* | 24 | 5 | 1 | One name only. Has a wiki page. |  |
| Fanny Featherbrain | *Isle of Golden Geese* | 20 | 14 | 1 |  |  |
| Sir Surelock | *The Invisible Intruder* | 11 | 4 | 0 |  |  |
| King Fulla Cola | *The Status Seeker* | 7 | 15 | 0 |  |  |
| Bruto | *The Thrifty Spendthrift* | 7 | 4 | 5 | One name only. |  |

**Volume 31**

| Character | Story | Lines | First page | Named | Note | Your call |
|---|---|---|---|---|---|---|
| King Oscar | *A Matter of Factory* | 3 | 9 | 0 |  |  |
| Tiny | *A Matter of Factory* | 3 | 4 | 0 | An ordinary word: a name here? |  |
| Boaregard Swinely | *A Stone's Throw from Ghost Town* | 20 | 2 | 0 |  |  |
| Mr. Squaredumb | *A Stone's Throw from Ghost Town* | 9 | 7 | 0 |  |  |
| Black Pierre | *Log Jockey* | 22 | 1 | 0 |  |  |
| Whitewater Duck | *Log Jockey* | 17 | 1 | 0 |  |  |
| Horrendo | *Spare That Hair* | 6 | 7 | 0 | One name only. |  |
| Murphy | *Spare That Hair* | 3 | 8 | 1 | One name only. |  |
<!-- cspell:enable -->

## D. Named often, never speaking

150 names said three times or more in a story where nobody of that name speaks, less
the ducks' own names and words with no vowel. Most are places, mentions and sounds. The few
characters are the ones who never speak: robots, monsters, animals.

<!-- cspell:disable -->
**Volume 1**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Henry | *Donald Duck Finds Pirate Gold* | 3 | 9 | a mention: Henry Morgan, the pirate |  |
| Morgan | *Donald Duck Finds Pirate Gold* | 12 | 9 | a mention: Henry Morgan, the pirate |  |
| Bey Of El Dagga | *Donald Duck and the Mummy's Ring* | 7 | 1 | a character? |  |

**Volume 2**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Eskimos | *Frozen Gold* | 3 | 5 | a people, not one character |  |
| Jonesie | *Good Neighbors* | 7 | 1 | Neighbor Jones (a tag): his story? |  |

**Volume 3**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Tee Hee | *Jet Rescue* | 3 | 6 | a laugh |  |
| Gnossy | *Mystery of the Swamp* | 4 | 18 | a character? |  |
| Joe From | *Singapore Joe* | 5 | 1 | a misreading |  |
| Casey | *The Firebug* | 3 | 9 | ? |  |

**Volume 4**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Santa Claus | *Santa's Stormy Visit* | 6 | 1 | a character where drawn; else a mention |  |
| Siwash | *The Smugsnorkle Squattie* | 18 | 3 | a place |  |
| Squattie | *The Smugsnorkle Squattie* | 4 | 2 | the creature of the title: a character? |  |

**Volume 5**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Francis Drake | *The Ghost of the Grotto* | 4 | 24 | a mention |  |

**Volume 6**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Skeek | *Going Ape* | 4 | 6 | ? |  |
| Remington | *Sheriff of Bullet Valley* | 4 | 3 | ? |  |
| Rimfire | *Sheriff of Bullet Valley* | 4 | 3 | ? |  |
| Trigger Trueshot | *Sheriff of Bullet Valley* | 4 | 2 | ? |  |
| Swamphole | *The Old Castle's Secret* | 10 | 12 | a place (the castle) |  |
| Bang Bang Bang | *Watching the Watchman* | 3 | 10 | a sound |  |
| July | *Wintertime Wager* | 4 | 2 | a month |  |

**Volume 7**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Aigs | *Lost in the Andes!* | 3 | 22 | a word in dialect |  |
| Bummin'ham | *Lost in the Andes!* | 4 | 21 | a place |  |
| Evah | *Lost in the Andes!* | 3 | 20 | a word in dialect |  |
| Yoo Hoo | *Managing the Echo System* | 4 | 9 | a call |  |
| Knut | *The Crazy Quiz Show* | 3 | 3 | ? |  |

**Volume 8**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Blitzen | *Letter to Santa* | 3 | 12 | a reindeer: a character where drawn |  |
| Donner | *Letter to Santa* | 3 | 12 | a reindeer: a character where drawn |  |
| Santa | *New Toys* | 3 | 1 | a character where drawn; else a mention |  |
| Rip Van | *Rip Van Donald* | 3 | 2 | a mention: Rip Van Winkle |  |
| Goldilocks | *The Goldilocks Gambit* | 10 | 1 | ? |  |

**Volume 9**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Samson | *The Magic Hourglass* | 4 | 9 | ? |  |
| Cluk | *You Can't Guess!* | 5 | 12 | a sound |  |
| Santa | *You Can't Guess!* | 4 | 2 | a character where drawn; else a mention |  |

**Volume 10**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Bruto | *Dangerous Disguise* | 5 | 27 | a character? |  |
| Donaldo | *In Old California!* | 7 | 15 | Donald, as the story calls him |  |
| Ramona | *In Old California!* | 3 | 3 | ? |  |
| Snorf | *No Such Varmint* | 3 | 20 | the creature: a character? |  |
| Bernard | *Operation St. Bernard* | 5 | 2 | a St. Bernard: Bolivar (a tag)? |  |
| Bernards | *Operation St. Bernard* | 3 | 2 | St. Bernards: a breed |  |
| Booneheads | *Ten-Star Generals* | 8 | 2 | ? |  |
| Bumblehead | *The Truant Nephews* | 3 | 2 | ? |  |

**Volume 11**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Francisco | *The Gilded Man* | 3 | 29 | ? |  |
| Susiebelle Swan | *The Gilded Man* | 4 | 25 | a character? |  |
| Olaf The Blue | *The Golden Helmet* | 8 | 5 | a character, if drawn (in a flashback) |  |
| Edison | *The Think Box Bollix* | 4 | 4 | a mention |  |

**Volume 12**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Dawson | *Back to the Klondike* | 5 | 4 | a place |  |
| Glittering Goldie | *Back to the Klondike* | 7 | 4 | Goldie O'Gilt (a tag): another name for her |  |

**Volume 13**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Squanderbilt | *A Charitable Chore* | 3 | 7 | ? |  |
| Prof. Batty | *Flip Decision* | 3 | 1 | Professor Batty (a speaker, section C) |  |
| Cherk | *The Hypno-Gun* | 4 | 4 | a sound |  |
| Haah | *Trick or Treat* | 3 | 20 | a sound |  |
| Petrolio | *Turkey with All the Schemings* | 8 | 4 | ? |  |

**Volume 14**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Petruccio | *Million Dollar Pigeon* | 5 | 2 | ? |  |
| Theseus | *The Fabulous Philosopher's Stone* | 3 | 10 | a mention |  |
| Argo | *The Golden Fleecing* | 11 | 5 | a ship |  |
| Caesar | *The Golden Fleecing* | 4 | 10 | a mention |  |
| Jason | *The Golden Fleecing* | 7 | 6 | a mention |  |
| Senga | *The Golden Fleecing* | 3 | 6 | ? |  |
| Jockey Room | *The Tuckered Tiger* | 3 | 7 | not a name |  |

**Volume 15**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Davy | *A Descent Interval* | 3 | 4 | a mention: Davy Jones |  |
| Jones | *A Descent Interval* | 3 | 4 | a mention: Davy Jones |  |
| Santa Claus | *Search for the Cuspidoria* | 10 | 2 | a character where drawn; else a mention |  |
| Bill Hiccup | *The Ghost Sheriff of Last Gasp* | 3 | 7 | ? |  |
| Haaah | *Turkey Trot at One Whistle* | 4 | 6 | a sound |  |

**Volume 16**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Pintail | *Back to Long Ago!* | 16 | 4 | Pintail Duck, Donald's forebear: a character |  |
| Hiawatha | *Land of the Pygmy Indians* | 3 | 9 | a mention |  |
| Genghis Khan | *The Lost Crown of Genghis Khan!* | 5 | 1 | a mention |  |

**Volume 17**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Rak Rak | *Donald's Raucous Role* | 4 | 7 | a sound |  |
| Sidney | *Good Canoes and Bad Canoes* | 4 | 8 | ? |  |

**Volume 18**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Dong | *A Whale of a Story* | 3 | 10 | a sound |  |
| Annie | *Donald's Pet Service* | 6 | 6 | ? |  |
| Spinderella | *Donald's Pet Service* | 3 | 5 | ? |  |
| Ajax | *In Kakimaw Country* | 3 | 2 | a character? |  |
| Kakimaw | *In Kakimaw Country* | 10 | 1 | a place, or a people |  |
| Senator Snoggin | *Losing Face* | 6 | 1 | a character? |  |
| Prof. Utterbunk | *The Master* | 8 | 1 | a character? |  |
| Bang Bang | *The Runaway Train* | 6 | 1 | a sound |  |

**Volume 19**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Hyeh | *Forbidden Valley* | 4 | 4 | a sound |  |
| Stickarees | *Forbidden Valley* | 8 | 15 | a people? |  |
| Yoo Hoo | *Mocking Bird Ridge* | 3 | 3 | a call |  |
| Sagmore | *Sagmore Springs Hotel* | 11 | 2 | a place (the hotel) |  |
| Yonson | *The Half-Baked Baker* | 6 | 3 | a character? |  |
| Charley | *The Tenderfoot Trap* | 7 | 8 | ? |  |
| Annie | *The Titanic Ants!* | 4 | 4 | ? |  |
| Tiva | *Wishing Stone Island* | 6 | 3 | ? |  |

**Volume 20**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Robert Fulton | *August Accident* | 3 | 1 | a mention |  |
| Likee Bom-Bom | *City of Golden Roofs* | 3 | 19 | a word in dialect |  |
| Tradee | *City of Golden Roofs* | 3 | 20 | a word in dialect |  |
| Thor | *Getting Thor* | 5 | 1 | ? |  |
| Meson | *Gyro Builds a Better House* | 3 | 3 | a word: a particle |  |
| Roscoe | *Roscoe the Robot* | 11 | 1 | the robot of the title: a character |  |
| Quackers | *September Scrimmage* | 5 | 1 | ? |  |
| Gluck | *The Golden River* | 7 | 11 | ? |  |
| King Solomon | *The Mines of King Solomon* | 8 | 1 | a mention |  |

**Volume 21**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Dobbin | *A Honey of a Hen* | 3 | 5 | a horse: Dobbin (section B)? |  |
| Alphonse | *Christmas in Duckburg* | 5 | 9 | ? |  |
| Pierre | *Christmas in Duckburg* | 6 | 9 | ? |  |
| Gloomgruntle | *Dramatic Donald* | 3 | 5 | ? |  |

**Volume 22**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Andy | *His Handy Andy* | 8 | 1 | the robot of the title: a character |  |
| Krankenstein | *Krankenstein Gyro* | 5 | 1 | Gyro, as the title calls him? |  |
| King Nutmost The Rash | *Pyramid Scheme* | 5 | 5 | a character, if drawn |  |
| Fliegende Hollander | *The Flying Dutchman* | 12 | 2 | the Flying Dutchman, in German |  |
| Flying Dutchman | *The Flying Dutchman* | 15 | 1 | a ship, or its ghost |  |
| Inca | *The Prize of Pizarro* | 7 | 1 | a people |  |
| Incas | *The Prize of Pizarro* | 8 | 1 | a people |  |
| Pizarro | *The Prize of Pizarro* | 6 | 1 | a mention |  |
| Doomgurgle | *The Strange Shipwrecks* | 3 | 2 | ? |  |
| Raider Nick | *The Strange Shipwrecks* | 3 | 8 | ? |  |

**Volume 23**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Wednesday | *Black Wednesday* | 17 | 1 | a day |  |
| Matterhorn | *Mastering the Matterhorn* | 8 | 1 | a place |  |
| Ajax | *The Christmas Cha Cha* | 22 | 2 | a character? |  |
| Cha Cha | *The Christmas Cha Cha* | 3 | 1 | a dance |  |
| Santa | *The Christmas Cha Cha* | 3 | 7 | a character where drawn; else a mention |  |
| Alvis Lessly | *The Good Deeds* | 4 | 4 | a character? |  |
| Dracula | *The Wax Museum* | 3 | 4 | a wax figure |  |
| Napoleon | *The Wax Museum* | 8 | 5 | a wax figure |  |
| Dobbin | *Touche Toupee* | 4 | 2 | a horse: Dobbin (section B)? |  |
| Friday | *Under the Polar Ice* | 4 | 4 | a day |  |
| Lord Fatwallet | *Want to Buy an Island?* | 6 | 1 | a character? |  |

**Volume 24**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Cootley | *All at Sea* | 11 | 6 | a character? |  |
| Jump Jump Jump | *The Gab-Muffer* | 5 | 1 | words |  |
| Paul Bunyan | *The Paul Bunyan Machine* | 11 | 8 | the machine's name, or the legend |  |
| Talltree | *The Paul Bunyan Machine* | 11 | 8 | a character? |  |
| Friday | *Two-Way Luck* | 6 | 1 | a day |  |
| Crankenshaft | *Yoicks! The Fox!* | 7 | 1 | a character? |  |

**Volume 25**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Colosso | *Let Sleeping Bones Lie* | 3 | 5 | ? |  |
| Lessie | *Mystery of the Loch* | 4 | 3 | the monster of the loch: a character? |  |
| Snootleys | *The Dog-sitter* | 6 | 1 | Mr. and Mrs. Snootley (section C) |  |

**Volume 26**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Maus | *Bongo on the Congo* | 5 | 6 | ? |  |
| Qwak | *Bongo on the Congo* | 9 | 6 | ? |  |
| Qwaks | *Bongo on the Congo* | 3 | 6 | ? |  |
| Pip Pip Pip Pip | *Chugwagon Derby* | 3 | 7 | a sound |  |
| Hu Du | *That Small Feeling* | 3 | 1 | ? |  |
| Friday | *That's No Fable!* | 4 | 3 | a day |  |
| Poncey | *That's No Fable!* | 15 | 1 | a character? |  |
| Gyroburger | *The Bear Tamer* | 8 | 1 | a word |  |
| Gina | *The Midas Touch* | 6 | 6 | ? |  |
| McDock | *The Midas Touch* | 3 | 6 | ? |  |

**Volume 27**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Girlsfield | *Sitting High* | 3 | 1 | Jayne Girlsfield (a tag): her story? |  |
| Juanita | *Terrible Tourist* | 3 | 5 | ? |  |

**Volume 28**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Ali Baba | *Cave of Ali Baba* | 3 | 2 | a mention |  |
| Ka-Zow | *The Unsafe Safe* | 3 | 15 | a sound |  |

**Volume 29**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Mudhen | *Merry Ferry* | 9 | 1 | ? |  |

**Volume 30**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Davy | *Lost Beneath the Sea* | 3 | 11 | a mention: Davy Jones |  |
| Jones | *Lost Beneath the Sea* | 3 | 11 | a mention: Davy Jones |  |
| Kerwawk | *The Many Faces of Magica De Spell* | 3 | 14 | a sound |  |
| James | *The Thrifty Spendthrift* | 3 | 18 | ? |  |

**Volume 31**

| Name | Story | Named | First page | My guess | Your call |
|---|---|---|---|---|---|
| Blitzen | *Christmas Cheers* | 4 | 5 | a reindeer: a character where drawn |  |
| Quack St. | *Christmas Cheers* | 3 | 8 | a street |  |
| Santa Claus | *Christmas Cheers* | 3 | 2 | a character where drawn; else a mention |  |
<!-- cspell:enable -->

## After the marks

- **Applied in one change**, with a dry run first, by `scripts/add_tags.py`, to the tables in
  `src/barks-fantagraphics/src/barks_fantagraphics/barks_tags_data.py` and the names in
  `src/barks-fantagraphics/src/barks_fantagraphics/barks_tags_enums.py`. Each new tag goes in
  its group, and its marked page into the tagged pages.
- **`barks-ocr`.** Its speaker pass reads the tags, so a story's new characters join the list
  it chooses from. Lines already stored as `other:Gus Goose` then read as not canonical in
  its speaker census until they are rewritten as the tag's name: a change in that repo, to
  be made there.
- **The wiki's** table of tags is generated from these files, by the wiki's own sessions, not
  from this repo.

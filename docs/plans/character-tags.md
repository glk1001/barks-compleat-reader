# Plan: more character tags, from the OCR

<!-- cspell:ignore unticked untick -->

> Status: **applied 2026-12-26.** The maintainer marked every row; the ticked ones are in
> the tag tables, as the place tags were (`docs/plans/atlas-place-tags.md`). See "Applied"
> at the end for what went in, and what was left for later.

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

- **Lines** are the speech groups the character speaks in that story, and **named** the
  number where the name is said or printed. A character with one line, never named, is
  the likeliest to be a wrong speaker call.
- **First page** is the story page of the first line.
- **A one-pager printed among a story's pages** is filed under both titles: in the story
  as a page in Roman numerals (*Too Fit to Fit* is page v of *Lost in the Andes!*), or as
  the page after its last (*Kitty-Go-Round* is page 23 of *The Flying Dutchman*). Such a
  page is counted under the one-pager only: 112 of them, found as scan pages filed under a
  story and a title of that one page, and one more, *Luncheon Lament* in *The Lost Crown
  of Genghis Khan!*, that `barks-ocr` knows as a reprinted page.
- **Off-panel** is how the speaker pass says it knew a voice it could not see. A row whose
  every line is off-panel is marked *heard only?* (12 stories).
- A **one-pager's** page is its page in the volume (*035*), as the OCR files it.

**The proposals are mine, made from that evidence and what I know of the stories, not from
rereading the comics.** Sections A to C list what the OCR found with notes; only section D
has a guess on every row, because most of it is not characters at all.

## The rules (proposed)

1. A story gets a character's tag when the character **takes part** in it: is seen, or is
   heard (on the telephone, over the radio, from outside the picture). A mention does not
   count, nor a portrait or statue. A drawn flashback does. A story where the character is
   **heard only** is marked so, in a small table keyed by tag and story as the place tags'
   captions are: tag search and the story lists can say "(heard only)", and a wall of
   characters takes no picture from it. Rows whose every line is off-panel say *heard
   only?*: the speaker pass's evidence, to be checked, since one heard from outside a panel
   may be drawn in another.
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
9. **A walk-on is tagged** as any other character, when named and drawn: a line or two is
   enough. **Different characters of one name** get a tag each, named with their story in
   brackets: *Butch (The Pixilated Parrot)*. The same character in several stories (Bossy
   the cow?) gets one tag, as any recurring character.
10. **One-off Characters is split by first letter** in the tree, as it grows from 25 to some
    300: *A–C*, *D–F* and so on, each a group of about 30, so the remote steps through no
    long list. Tag search lists them all, as now.

## How to mark it

Each row is a box to tick, in Obsidian's reading view as well as in an editor. **Ticked is
yes**, and unticked is no.

- **Ticked to start with** are the rows with no warning note. In A to C, a row is left
  unticked when it rests on one line never named, or on an ordinary
  word. In D, only the names I guess are
  characters are ticked. Untick what you reject, and tick what you want after all.
- **A correction** (another name for the tag, "same as X", another page) goes at the end of
  its line, after an arrow: `→ Professor Batty`. That needs the editor, not reading view.
  A ticked row with a correction is applied as corrected.
- **A rule** you want changed can be marked in the list above.

## A. Existing tags: stories where they speak but are not tagged

Daisy's rows are many because the speaker pass knew her by name from the start. A row with
one line is the likeliest to be another duck.

<!-- cspell:disable -->
*9 of 10 ticked to start with.*

- [x] **Daisy Duck**, *Singapore Joe* (vol. 3): 3 lines, first on page 9, named 3 times. Every line off-panel: heard only?
- [x] **Daisy Duck**, *Fashion in Flight* (vol. 5): 1 line, first on page 002. One line, and never named: check.
- [x] **Daisy Duck**, *Vacation Misery* (vol. 5): 1 line, first on page 9, named 2 times. Every line off-panel: heard only?
- [x] **Daisy Duck**, *Fractious Fun* (vol. 7): 5 lines, first on page 035.
- [x] **Daisy Duck**, *Too Fit to Fit* (vol. 7): 3 lines, first on page 002.
- [x] **Daisy Duck**, *Christmas Kiss* (vol. 11): 5 lines, first on page 035.
- [x] **Daisy Duck**, *Frightful Face* (vol. 13): 8 lines, first on page 036.
- [x] **Daisy Duck**, *Kitty-Go-Round* (vol. 22): 2 lines, first on page 103.
- [x] **Daisy Duck**, *Mighty but Miserable* (vol. 28): 4 lines, first on page 5, named 2 times.
- [x] **Daisy Duck**, *Seeing is Believing* (vol. 28): 1 line, first on page 035, named 2 times.
<!-- cspell:enable -->

## B. New characters in two stories or more

Joe, Butch, Pedro and Tony, a different character in each story by rule 9, are in section C,
a row for each story.

<!-- cspell:disable -->
*6 of 9 ticked to start with.*

- [x] **Gus Goose**: *Donald's Grandma Duck* (35 lines, page 1); *Grandma's Present* (24 lines, page 3); *The Sheepish Cowboys* (3 lines, page 2); *The Weather Watchers* (2 lines, page 3); *Free Ski Spree* (1 line, page 2); *The Beauty Queen* (2 lines, page 2); *Milktime Melodies* (5 lines, page 3); *On the Dream Planet* (29 lines, page 1); *The Day the Farm Stood Still* (4 lines, page 2); *The Training Farm Fuss* (7 lines, page 5); *Too Much Help* (2 lines, page 2); *The Cube* (7 lines, page 2). Has a wiki page. Grandma Duck's farmhand.
- [x] **Farmer Bumpkin**: *Touche Toupee* (20 lines, page 2); *The Day the Farm Stood Still* (4 lines, page 5); *The Training Farm Fuss* (2 lines, page 5).
- [ ] **Bossy**: *The Day the Farm Stood Still* (2 lines, page 4); *Merry Ferry* (3 lines, page 3). A cow's name: one cow, or two?
- [x] **Clerkly**: *A Spicy Tale* (1 line, page 18); *Lost Beneath the Sea* (3 lines, page 1).
- [ ] **Dobbin**: *The Sheepish Cowboys* (3 lines, page 2); *The Whole Herd of Help* (4 lines, page 4). A horse's name: one horse, or two?
- [x] **Leo**: *Gift Lion* (6 lines, page 3); *Medaling Around* (1 line, page 9). A lion's name: one lion, or two?
- [x] **Miss Quackfaster**: *The Pied Piper of Duckburg* (3 lines, page 6); *A Spicy Tale* (3 lines, page 1).
- [x] **Ratface**: *Isle of Golden Geese* (9 lines, page 6); *The Many Faces of Magica De Spell* (14 lines, page 2).
- [x] **Santa Claus**: *Toyland* (11 lines, page 1); *Letter to Santa* (14 lines, page 21). Speaks in both.
<!-- cspell:enable -->

## C. New one-off characters, by volume

340 characters who speak in one story. *One name only* marks a name that could be a
first name or a nickname; *an ordinary word* one that may not be a name at all.

<!-- cspell:disable -->
*280 of 340 ticked to start with.*

**Volume 1**

- [x] **Red Eye**, *Donald Duck Finds Pirate Gold*: 12 lines, first on page 14.
- [x] **Yellow Beak**, *Donald Duck Finds Pirate Gold*: 85 lines, first on page 4.
- [ ] **Jazzbo**, *Good Deeds*: 2 lines, first on page 8. One name only.
- [x] **Minnie Mudhen**, *Lifeguard Daze*: 3 lines, first on page 5.
- [x] **S. McPooch**, *The Mighty Trapper*: 1 line, first on page 5. One line, and never named.
- [x] **Schnapps**, *The Mighty Trapper*: 1 line, first on page 7. An ordinary word: a name here? One line, and never named.

**Volume 2**

- [x] **Honest Hal**, *Donald's Bay Lot*: 6 lines, first on page 1.
- [x] **Farragut**, *Farragut the Falcon*: 4 lines, first on page 3. One name only.
- [x] **Smith**, *Farragut the Falcon*: 7 lines, first on page 4. An ordinary word: a name here?
- [x] **Foxy Pete**, *Frozen Gold*: 30 lines, first on page 7. → same as Black Pete 
- [x] **Klondike Joe**, *Frozen Gold*: 2 lines, first on page 24.
- [x] **Mayor Fizzlebudget**, *Frozen Gold*: 8 lines, first on page 2.
- [x] **Scarface**, *Frozen Gold*: 5 lines, first on page 3. One name only.
- [x] **J.P. Diamondtubs**, *Rival Boatmen*: 32 lines, first on page 1, named 2 times. → same as Black Pete
- [x] **Dr. Peek**, *Ten Cents' Worth of Trouble*: 2 lines, first on page 3.
- [x] **Poochley**, *Ten Cents' Worth of Trouble*: 2 lines, first on page 9, named 2 times. One name only.
- [x] **Hamilton**, *The Hard Loser*: 3 lines, first on page 7, named 14 times. One name only.
- [x] **Dr. U. Qwik**, *The Mad Chemist*: 4 lines, first on page 7, named 1 time.
- [x] **Jingo**, *Too Many Pets*: 2 lines, first on page 25, named 39 times. One name only.

**Volume 3**

- [x] **Miss Swansdown-Swoonsudden**, *Jet Rescue*: 9 lines, first on page 6.
- [x] **Gnapoleon**, *Mystery of the Swamp*: 5 lines, first on page 12, named 3 times. One name only.
- [x] **Gnostradamus**, *Mystery of the Swamp*: 2 lines, first on page 18, named 1 time. One name only.
- [x] **Singapore Joe**, *Singapore Joe*: 18 lines, first on page 1, named 1 time.
- [x] **Tabby**, *Singapore Joe*: 3 lines, first on page 6, named 1 time. An ordinary word: a name here?
- [x] **Butch (Ten-Dollar Dither)**, *Ten-Dollar Dither*: 6 lines, first on page 8. One of 5 characters called Butch, each in his own story.
- [x] **Esmeralda**, *Ten-Dollar Dither*: 2 lines, first on page 5, named 1 time. One name only.
- [x] **Miss Moosey**, *Ten-Dollar Dither*: 8 lines, first on page 4.
- [x] **Doctor Quackfaster**, *The Firebug*: 2 lines, first on page 3. Not Miss Quackfaster (section B).
- [x] **Pappy**, *The Great Ski Race*: 8 lines, first on page 4. One name only.
- [x] **Doctor Quackwak**, *The Icebox Robber*: 5 lines, first on page 9.
- [x] **Clarabelle**, *The Riddle of the Red Hat*: 3 lines, first on page 1, named 2 times. Clarabelle Cow, a Disney star. One name only.
- [x] **Goofy**, *The Riddle of the Red Hat*: 29 lines, first on page 4, named 10 times. A Disney star from outside the ducks. One name only.
- [x] **Harvey Whoosit**, *The Riddle of the Red Hat*: 9 lines, first on page 8, named 1 time.
- [x] **Mickey Mouse**, *The Riddle of the Red Hat*: 64 lines, first on page 1, named 2 times. A Disney star from outside the ducks.
- [x] **Minnie Mouse**, *The Riddle of the Red Hat*: 19 lines, first on page 1, named 1 time. A Disney star from outside the ducks.
- [x] **Pedro (The Tramp Steamer)**, *The Tramp Steamer*: 1 line, first on page 4, named 1 time. One of 4 characters called Pedro, each in his own story.
- [x] **Cousin Coot**, *Webfooted Wrangler*: 11 lines, first on page 2.

**Volume 4**

- [x] **Deltoid Biceppa**, *Biceps Blues*: 9 lines, first on page 8, named 2 times.
- [x] **Susy**, *Biceps Blues*: 8 lines, first on page 9. One name only.
- [x] **Professor Mollicule**, *Donald Duck's Atom Bomb*: 32 lines, first on page 3.
- [x] **Professor Sleezy**, *Donald Duck's Atom Bomb*: 18 lines, first on page 3.
- [x] **Throckmorton**, *Going Buggy*: 1 line, first on page 10, named 1 time. One name only.
- [x] **Clipski**, *Jam Robbers*: 2 lines, first on page 1, named 3 times. One name only. Every line off-panel: heard only?
- [x] **J. Pluto Cratt**, *Jam Robbers*: 3 lines, first on page 5, named 1 time.
- [x] **Joe (Maharajah Donald)**, *Maharajah Donald*: 1 line, first on page 3, named 1 time. One of 7 characters called Joe, each in his own story.
- [x] **Piggy**, *Maharajah Donald*: 1 line, first on page 2. An ordinary word: a name here? One line, and never named.
- [x] **Butch (Swimming Swindlers)**, *Swimming Swindlers*: 9 lines, first on page 1, named 1 time. One of 5 characters called Butch, each in his own story.
- [x] **Scarpuss McKnucks**, *The Bill Collectors*: 2 lines, first on page 2.
- [x] **Tagalong**, *The Smugsnorkle Squattie*: 1 line, first on page 6, named 4 times. One name only.
- [x] **Hogan**, *The Terror of the River!!*: 6 lines, first on page 4. An ordinary word: a name here?
- [x] **Raffles**, *Turkey Raffle*: 1 line, first on page 3. An ordinary word: a name here? One line, and never named.

**Volume 5**

- [ ] **Fate**, *Adventure Down Under*: 1 line, first on page 2. An ordinary word: a name here? One line, and never named.
- [x] **Professor Argus Gimleteye**, *Adventure Down Under*: 5 lines, first on page 1.
- [x] **Edgerton**, *Christmas on Bear Mountain*: 4 lines, first on page 2, named 1 time. One name only.
- [x] **James**, *Christmas on Bear Mountain*: 2 lines, first on page 4, named 3 times. One name only.
- [x] **Franchy**, *The Ghost of the Grotto*: 1 line, first on page 2, named 1 time. One name only.
- [x] **Montmorency**, *The Ghost of the Grotto*: 6 lines, first on page 21. One name only.
- [x] **Pedro (The Ghost of the Grotto)**, *The Ghost of the Grotto*: 1 line, first on page 2, named 1 time. One of 4 characters called Pedro, each in his own story.
- [x] **Tony (The Ghost of the Grotto)**, *The Ghost of the Grotto*: 1 line, first on page 2, named 2 times. One of 3 characters called Tony, each in his own story.
- [ ] **Senator Soapbox**, *Vacation Misery*: 1 line, first on page 3. One line, and never named. Every line off-panel: heard only?
- [x] **Pablo Mañana**, *Volcano Valley*: 40 lines, first on page 3.
- [x] **Texas Tex**, *Volcano Valley*: 7 lines, first on page 19.

**Volume 6**

- [x] **Fuzzy Wuzzy**, *Darkest Africa*: 1 line, first on page 6. One line, and never named.
- [x] **Sir Gnatbugg-Mothley**, *Darkest Africa*: 7 lines, first on page 3.
- [x] **Madame X**, *Donald of the Coast Guard*: 3 lines, first on page 7.
- [x] **Frank Bucko**, *Foxy Relations*: 3 lines, first on page 3, named 2 times.
- [x] **Lord Tweeksdale**, *Foxy Relations*: 7 lines, first on page 10, named 1 time.
- [x] **Mayor Stiff-Shirt**, *Going Ape*: 2 lines, first on page 9.
- [x] **Mr. Van Astorbilt**, *Going Ape*: 1 line, first on page 9. One line, and never named.
- [x] **Mrs. Stiff-Shirt**, *Going Ape*: 1 line, first on page 8. One line, and never named.
- [x] **Mrs. Van Astorbilt**, *Going Ape*: 3 lines, first on page 8.
- [x] **Baron De Sleezy**, *Rocket Race to the Moon*: 12 lines, first on page 4, named 2 times.
- [x] **Professor Cosmic**, *Rocket Race to the Moon*: 11 lines, first on page 1.
- [x] **Professor Gamma**, *Rocket Race to the Moon*: 8 lines, first on page 1.
- [x] **Blacksnake McQuirt**, *Sheriff of Bullet Valley*: 53 lines, first on page 4. → same as Black Pete
- [x] **Old Jim Diamond**, *Sheriff of Bullet Valley*: 34 lines, first on page 7.
- [x] **Diamond Dick**, *The Old Castle's Secret*: 9 lines, first on page 31, named 1 time.
- [x] **Scottie McTerrier**, *The Old Castle's Secret*: 13 lines, first on page 4.
- [x] **Angina Arthritis**, *Wired*: 7 lines, first on page 6.
- [x] **Senorita Casaba Cantaloupa**, *Wired*: 5 lines, first on page 4.

**Volume 7**

- [x] **Mrs. Gobblechin**, *Donald Duck's Worst Nightmare*: 6 lines, first on page 7.
- [x] **Professor McArchives**, *Lost in the Andes!*: 3 lines, first on page 3.
- [x] **Tombsbury**, *Lost in the Andes!*: 6 lines, first on page 3, named 3 times. One name only.
- [x] **Wormsley**, *Lost in the Andes!*: 8 lines, first on page 3, named 4 times. One name only.
- [x] **Mr. Buckboard**, *Pizen Spring Dude Ranch*: 5 lines, first on page 1.
- [x] **Pete**, *Pizen Spring Dude Ranch*: 3 lines, first on page 1. One name only.
- [x] **Sylvester Shyster**, *Race to the South Seas!*: 9 lines, first on page 1.
- [x] **Butch (Truant Officer Donald)**, *Truant Officer Donald*: 3 lines, first on page 1. One of 5 characters called Butch, each in his own story.
- [x] **Finnegan**, *Truant Officer Donald*: 3 lines, first on page 2, named 2 times. One name only.

**Volume 8**

- [x] **Herman the Hermit**, *Land of the Totem Poles*: 6 lines, first on page 8.
- [x] **Herman**, *Letter to Santa*: 1 line, first on page 9. One name only. One line, and never named.
- [x] **Noble X. Ample**, *Serum to Codfish Cove*: 7 lines, first on page 6.
- [x] **Governor Hawg**, *The Goldilocks Gambit*: 7 lines, first on page 8.

**Volume 9**

- [x] **Zippo**, *Big-Top Bedlam*: 47 lines, first on page 7, named 12 times. One name only.
- [x] **King Nevvawaza**, *In Ancient Persia*: 24 lines, first on page 12.
- [x] **Prince Cad Ali Cad**, *In Ancient Persia*: 19 lines, first on page 16.
- [x] **Butch (The Pixilated Parrot)**, *The Pixilated Parrot*: 10 lines, first on page 7. One of 5 characters called Butch, each in his own story.
- [x] **Madame de Crepit**, *You Can't Guess!*: 7 lines, first on page 8.
- [x] **Professor Orville Orb**, *You Can't Guess!*: 9 lines, first on page 12.

**Volume 10**

- [x] **Miss Lily de la Field**, *Billions to Sneeze At*: 5 lines, first on page 9.
- [x] **Mr. O'Dope**, *Billions to Sneeze At*: 4 lines, first on page 8.
- [x] **Cloakan Dagger**, *Dangerous Disguise*: 1 line, first on page 4. One line, and never named.
- [x] **F.B. McEye**, *Dangerous Disguise*: 1 line, first on page 4. One line, and never named.
- [x] **Gaston**, *Dangerous Disguise*: 3 lines, first on page 16, named 1 time. One name only.
- [x] **Madame Triple-X**, *Dangerous Disguise*: 45 lines, first on page 5.
- [x] **Operator Minus-X**, *Dangerous Disguise*: 5 lines, first on page 9.
- [x] **Operator X**, *Dangerous Disguise*: 1 line, first on page 4. One line, and never named.
- [x] **Operator XX**, *Dangerous Disguise*: 7 lines, first on page 3.
- [x] **Pierre**, *Dangerous Disguise*: 2 lines, first on page 16, named 1 time. One name only.
- [x] **Scotland X. McYard**, *Dangerous Disguise*: 2 lines, first on page 13.
- [x] **Don Gaspar**, *In Old California!*: 6 lines, first on page 11, named 6 times.
- [x] **Ezry**, *In Old California!*: 11 lines, first on page 21, named 8 times. One name only.
- [x] **Panchita**, *In Old California!*: 11 lines, first on page 11, named 19 times. One name only.
- [x] **Rolando**, *In Old California!*: 8 lines, first on page 15, named 22 times. One name only.
- [x] **Sairy**, *In Old California!*: 1 line, first on page 22, named 1 time. One name only.
- [x] **Tina**, *In Old California!*: 5 lines, first on page 11, named 5 times. One name only.
- [x] **Professor McDome**, *No Such Varmint*: 11 lines, first on page 7.
- [x] **Bratley**, *Pool Sharks*: 2 lines, first on page 8, named 1 time. One name only.
- [x] **Butch (Pool Sharks)**, *Pool Sharks*: 1 line, first on page 5. One of 5 characters called Butch, each in his own story. One line, and never named.
- [x] **Joe (Pool Sharks)**, *Pool Sharks*: 1 line, first on page 6, named 1 time. One of 7 characters called Joe, each in his own story.
- [x] **Pudge**, *Pool Sharks*: 1 line, first on page 6. One name only. One line, and never named.

**Volume 11**

- [ ] **Mr Murphy**, *Gladstone's Terrible Secret*: 1 line, first on page 2. One line, and never named. Every line off-panel: heard only?
- [ ] **Mrs Murphy**, *Gladstone's Terrible Secret*: 2 lines, first on page 2. Every line off-panel: heard only?
- [x] **Snake-in-the-Grass**, *Spending Money*: 1 line, first on page 8. One name only. One line, and never named.
- [x] **Maria**, *The Gilded Man*: 2 lines, first on page 8, named 1 time. An ordinary word: a name here?
- [x] **Pedro (The Gilded Man)**, *The Gilded Man*: 1 line, first on page 8, named 1 time. One of 4 characters called Pedro, each in his own story.
- [x] **Philo T. Ellic**, *The Gilded Man*: 28 lines, first on page 5, named 9 times.
- [x] **Sprigley**, *The Gilded Man*: 2 lines, first on page 5. One name only.
- [x] **Sharky**, *The Golden Helmet*: 38 lines, first on page 6, named 2 times. One name only.

**Volume 12**

- [x] **Tony (Somethin' Fishy Here)**, *Somethin' Fishy Here*: 1 line, first on page 3. One of 3 characters called Tony, each in his own story. One line, and never named.
- [x] **Captain Seafoam McDuck**, *The Horseradish Story*: 4 lines, first on page 2. Scrooge's forebear.
- [x] **Joe (The Horseradish Story)**, *The Horseradish Story*: 5 lines, first on page 15, named 2 times. One of 7 characters called Joe, each in his own story.
- [x] **Swindle McSue**, *The Horseradish Story*: 6 lines, first on page 2.
- [x] **Opu Nui**, *The Menehune Mystery*: 17 lines, first on page 20.
- [x] **Hop Sing**, *Tralla La*: 7 lines, first on page 13.

**Volume 13**

- [x] **Gypo**, *A Prank Above*: 3 lines, first on page 002. One name only.
- [x] **Professor Batty**, *Flip Decision*: 8 lines, first on page 1. Also named as Prof. Batty.
- [x] **Monsieur Le Blade**, *Hobblin' Goblins*: 3 lines, first on page 9.
- [x] **Mr. Winterbeard**, *Much Ado about Quackly Hall*: 30 lines, first on page 2.
- [x] **Mr. Kolb**, *Omelet*: 1 line, first on page 5. One line, and never named.
- [x] **Farmer Pumpkindew**, *The Master Rainmaker*: 2 lines, first on page 5.
- [x] **Mr. Cornsilk**, *The Master Rainmaker*: 1 line, first on page 10. One line, and never named.
- [x] **Beelzebub**, *Trick or Treat*: 2 lines, first on page 18, named 13 times. One name only.
- [x] **Smorgie**, *Trick or Treat*: 2 lines, first on page 21, named 7 times. One name only.
- [x] **Witch Hazel**, *Trick or Treat*: 113 lines, first on page 1, named 1 time. Her only Barks story. Has a wiki page.
- [x] **Old Bombastro**, *Worm Weary*: 2 lines, first on page 6.

**Volume 14**

- [x] **Mrs. McMooch**, *Cash on the Brain*: 5 lines, first on page 002.
- [x] **Mrs. Van Richgilt**, *Come as You are*: 1 line, first on page 035. One line, and never named. Every line off-panel: heard only?
- [x] **Digger**, *Riches, Riches, Everywhere!*: 10 lines, first on page 3. An ordinary word: a name here?
- [x] **Punter**, *Riches, Riches, Everywhere!*: 13 lines, first on page 3. An ordinary word: a name here?
- [x] **Monsieur Mattressface**, *The Fabulous Philosopher's Stone*: 29 lines, first on page 5, named 1 time.
- [x] **Eiprah Ali**, *The Golden Fleecing*: 29 lines, first on page 2, named 2 times.
- [x] **Harpie Agnes**, *The Golden Fleecing*: 26 lines, first on page 20.
- [x] **Harpie Bessie**, *The Golden Fleecing*: 1 line, first on page 21. One line, and never named.
- [x] **Harpie Fay**, *The Golden Fleecing*: 2 lines, first on page 21.
- [x] **Harpie Inez**, *The Golden Fleecing*: 1 line, first on page 21. One line, and never named.
- [x] **Horseshoe Hogg**, *The Great Steamboat Race*: 13 lines, first on page 1, named 2 times.
- [x] **Lubricated Lightning**, *The Tuckered Tiger*: 1 line, first on page 9, named 4 times.

**Volume 15**

- [x] **Professor Quahog**, *A Descent Interval*: 16 lines, first on page 3.
- [x] **Professor Squid**, *A Descent Interval*: 3 lines, first on page 3.
- [x] **McChain**, *Flour Follies*: 11 lines, first on page 2, named 3 times. Lettered only McChain: Mr. McChain, owner of the Endless McChain food stores, who speaks of "my wife" (Mrs. McChain). Tag him as Mr. McChain? One name only.
- [x] **Miss Penny Wise**, *Flour Follies*: 10 lines, first on page 9.
- [x] **Mrs. Heartless**, *Flour Follies*: 8 lines, first on page 6.
- [x] **Mrs. McChain**, *Flour Follies*: 1 line, first on page 5. One line, and never named.
- [x] **Mrs. Goldbrick**, *The Daffy Taffy Pull*: 3 lines, first on page 5.
- [x] **Wild Bill Trueshot**, *The Ghost Sheriff of Last Gasp*: 36 lines, first on page 3, named 2 times.
- [x] **Hairy Harry**, *Turkey Trot at One Whistle*: 18 lines, first on page 6, named 4 times. Has a wiki page.
- [x] **Dr. Superthink**, *Wispy Willie*: 14 lines, first on page 6, named 1 time.
- [x] **Jeems**, *Wispy Willie*: 1 line, first on page 2. One name only. One line, and never named. Every line off-panel: heard only?

**Volume 16**

- [x] **Mesmer J. Spellcaster**, *Back to Long Ago!*: 16 lines, first on page 1, named 3 times.
- [x] **Buffo**, *Buffo or Bust*: 2 lines, first on page 002. One name only.
- [x] **Sidewalk Sam**, *Land of the Pygmy Indians*: 6 lines, first on page 1, named 1 time.
- [x] **Miss Twidley**, *Relative Reaction*: 1 line, first on page 035. One line, and never named. Every line off-panel: heard only?
- [x] **Blackheart Beagle**, *The Fantastic River Race*: 12 lines, first on page 2. The Beagle Boys' grandfather: the Grandpa Beagle of *The Money Well* too?
- [x] **Ratchet Gearloose**, *The Fantastic River Race*: 34 lines, first on page 3. Gyro's grandfather.

**Volume 17**

- [x] **Porkmuscle J. Hamfat**, *Good Canoes and Bad Canoes*: 1 line, first on page 5, named 1 time.
- [x] **Mrs. Murphy**, *Searching for a Successor*: 2 lines, first on page 8.
- [x] **Don Pedro**, *Secret of Hondorica*: 10 lines, first on page 9, named 2 times.
- [x] **Chief Bounding Rabbit**, *The Olympic Hopeful*: 2 lines, first on page 4.
- [x] **Fulldrip Pulpbugle**, *The Olympic Hopeful*: 5 lines, first on page 6, named 1 time.
- [x] **Whirlman Dervish**, *The Olympic Hopeful*: 2 lines, first on page 7, named 1 time.
- [x] **Mr. Brasshorn**, *Trouble Indemnity*: 22 lines, first on page 1.
- [x] **Mugger Jones**, *Trouble Indemnity*: 2 lines, first on page 8.

**Volume 18**

- [x] **Puppy**, *Donald's Pet Service*: 1 line, first on page 3. An ordinary word: a name here? One line, and never named.
- [x] **Mrs. Van Snootley**, *Knight in Shining Armor*: 5 lines, first on page 5.
- [x] **Reggie de Pyster**, *Knight in Shining Armor*: 4 lines, first on page 7.
- [x] **Angelboy**, *Special Delivery*: 7 lines, first on page 5, named 3 times. One name only.
- [x] **Mr. Faraway**, *Special Delivery*: 13 lines, first on page 1.
- [x] **Mr. Jinglepurse**, *Special Delivery*: 6 lines, first on page 9.
- [x] **Roscoe**, *The Code of Duckburg*: 1 line, first on page 8, named 14 times. One name only. Every line off-panel: heard only?
- [x] **Mrs. Hogby**, *The Day Duckburg Got Dyed*: 1 line, first on page 10. One line, and never named.
- [x] **Prof. Brainwhiz**, *The Runaway Train*: 2 lines, first on page 6, named 10 times.

**Volume 19**

- [x] **Mozo**, *Forbidden Valley*: 6 lines, first on page 8, named 5 times. One name only.
- [x] **Catapult**, *Old Froggie Catapult*: 15 lines, first on page 2. An ordinary word: a name here?
- [x] **Comet Tail**, *Old Froggie Catapult*: 1 line, first on page 5. One line, and never named.
- [x] **Professor Missilebug**, *Rocket Race Around the World*: 3 lines, first on page 3.
- [x] **Professor Sliderule**, *Rocket Race Around the World*: 11 lines, first on page 1.
- [x] **Mr. Birdmind**, *The Persistent Postman*: 8 lines, first on page 3.
- [x] **Mr. Rockdust**, *The Persistent Postman*: 9 lines, first on page 3.
- [x] **Doctor Thinknoble**, *The Titanic Ants!*: 23 lines, first on page 9, named 1 time.
- [x] **Mrs. Goldwad**, *The Titanic Ants!*: 1 line, first on page 17. One line, and never named.

**Volume 20**

- [x] **Shoeless Pashly**, *City of Golden Roofs*: 13 lines, first on page 6. Every line off-panel: heard only?
- [x] **Old Blackie**, *Getting Thor*: 2 lines, first on page 3.
- [x] **Speedy**, *Inventor of Anything*: 10 lines, first on page 2. An ordinary word: a name here?
- [x] **Jocko**, *September Scrimmage*: 6 lines, first on page 3, named 2 times. One name only.
- [x] **Mr. Clerkmore**, *The Golden River*: 3 lines, first on page 2.
- [x] **Tony (The Golden River)**, *The Golden River*: 3 lines, first on page 7, named 1 time. One of 3 characters called Tony, each in his own story.
- [x] **El Jackal**, *The Mines of King Solomon*: 19 lines, first on page 11, named 5 times.
- [x] **Grandpa Beagle**, *The Money Well*: 10 lines, first on page 23. Blackheart Beagle (*The Fantastic River Race*)? Then he is recurring.

**Volume 21**

- [x] **Eggetha**, *A Honey of a Hen*: 3 lines, first on page 5. One name only.
- [x] **Porgie**, *A Honey of a Hen*: 2 lines, first on page 1. One name only.
- [x] **Ollie Eiderduck**, *Christmas in Duckburg*: 27 lines, first on page 5.
- [x] **Joe (The Black Forest Rescue)**, *The Black Forest Rescue*: 2 lines, first on page 2, named 3 times. One of 7 characters called Joe, each in his own story.
- [x] **Brer Fox**, *The Flying Farmhand*: 20 lines, first on page 2. A Disney star from outside the ducks. Has a wiki page.
- [x] **Dumbo**, *The Flying Farmhand*: 12 lines, first on page 1. A Disney star from outside the ducks. One name only. Has a wiki page.
- [x] **Chief Feathergoose**, *The Lovelorn Fireman*: 11 lines, first on page 1.
- [x] **Zeke Wolf**, *The Sheepish Cowboys*: 15 lines, first on page 4, named 2 times.
- [x] **Dread Valley Sandy**, *Tracking Sandy*: 21 lines, first on page 3.

**Volume 22**

- [x] **Captain Seabug**, *His Handy Andy*: 2 lines, first on page 2.
- [x] **Colonel Rawcuss Yellowpress**, *His Handy Andy*: 1 line, first on page 1, named 1 time.
- [x] **Commodore Leadpipe J. Cinch**, *His Handy Andy*: 1 line, first on page 1. One line, and never named.
- [x] **Cornwell Mushmore**, *His Handy Andy*: 1 line, first on page 1. One line, and never named.
- [x] **Lord Taffrail**, *His Handy Andy*: 2 lines, first on page 1.
- [x] **Cluckery Cluck**, *Krankenstein Gyro*: 8 lines, first on page 2.
- [x] **Manager Coot**, *The Money Champ*: 5 lines, first on page 7.
- [x] **Captain Stalwart**, *The Strange Shipwrecks*: 3 lines, first on page 3.
- [x] **Saltwind McSpray**, *The Strange Shipwrecks*: 11 lines, first on page 7.
- [x] **Muchkale**, *The Twenty-four Carat Moon*: 31 lines, first on page 15, named 1 time. One name only.

**Volume 23**

- [x] **Blubber Face**, *Black Wednesday*: 5 lines, first on page 4.
- [x] **Clarabelle Cow**, *Donald's Party*: 5 lines, first on page 3. A Disney star from outside the ducks.
- [x] **Cora Crane**, *Donald's Party*: 4 lines, first on page 3, named 1 time.
- [x] **Mr. Growl**, *Knights of the Flying Sleds*: 4 lines, first on page 1.
- [x] **Mrs. Growl**, *Knights of the Flying Sleds*: 1 line, first on page 1. One line, and never named.
- [x] **Chief Brass Eagle**, *Riding the Pony Express*: 9 lines, first on page 3.
- [x] **Chief Scissor Bill**, *Riding the Pony Express*: 9 lines, first on page 3.
- [x] **Sam Buckwheat**, *The Beauty Queen*: 11 lines, first on page 3, named 1 time.
- [x] **Silas Shoat**, *The Beauty Queen*: 8 lines, first on page 3, named 1 time.
- [x] **Miss Hawg**, *The Christmas Cha Cha*: 1 line, first on page 12. One line, and never named.
- [x] **Mr. Grouch**, *The Christmas Cha Cha*: 1 line, first on page 3. One line, and never named.
- [x] **Mrs. De Fox**, *The Christmas Cha Cha*: 1 line, first on page 9. One line, and never named.
- [x] **Mrs. Jay**, *The Christmas Cha Cha*: 1 line, first on page 7. One line, and never named.
- [x] **Mrs. Kess**, *The Christmas Cha Cha*: 2 lines, first on page 3.
- [x] **Mrs. Van Kow**, *The Christmas Cha Cha*: 1 line, first on page 11. One line, and never named.
- [x] **Rosita**, *The Christmas Cha Cha*: 2 lines, first on page 12, named 6 times. One name only.
- [x] **Clara Cluck**, *The Double Date*: 11 lines, first on page 1. A Disney star from outside the ducks.
- [x] **Rockhead Rooster**, *The Double Date*: 16 lines, first on page 2.
- [x] **Gwendolyn**, *The Good Deeds*: 1 line, first on page 4, named 1 time. One name only.
- [x] **Old Pupp**, *The Good Deeds*: 3 lines, first on page 1.
- [x] **Miss De Wak**, *The Librarian*: 6 lines, first on page 1.
- [x] **Mrs. Snootmore**, *The Master Glasser*: 7 lines, first on page 1.
- [x] **Poopsie**, *The Master Glasser*: 1 line, first on page 2, named 5 times. One name only.
- [x] **Bossy Cow**, *The Snow Chaser*: 8 lines, first on page 3.
- [x] **Ike**, *The Wax Museum*: 5 lines, first on page 7, named 1 time. One name only.
- [x] **Joe (The Wax Museum)**, *The Wax Museum*: 1 line, first on page 7, named 1 time. One of 7 characters called Joe, each in his own story.
- [x] **Brave Eagle**, *Trail Tycoon*: 9 lines, first on page 3.

**Volume 24**

- [x] **Dr. Quacker**, *Fun? What's That?*: 4 lines, first on page 2.
- [x] **Yogi Wisenik**, *Fun? What's That?*: 1 line, first on page 5. One line, and never named.
- [x] **Angus McWhisker**, *Hound of the Whiskervilles*: 9 lines, first on page 7.
- [x] **Ben**, *On the Dream Planet*: 1 line, first on page 5, named 1 time. One name only.
- [x] **Googie**, *On the Dream Planet*: 3 lines, first on page 3, named 2 times. One name only.
- [x] **Orville**, *On the Dream Planet*: 1 line, first on page 5, named 1 time. One name only.
- [x] **Tom**, *On the Dream Planet*: 1 line, first on page 5. An ordinary word: a name here? One line, and never named.
- [x] **Von Brawn**, *On the Dream Planet*: 1 line, first on page 5. One line, and never named.
- [x] **Samuel Goldfinch**, *War Paint*: 12 lines, first on page 1, named 1 time.
- [x] **McGonnigle**, *Yoicks! The Fox!*: 3 lines, first on page 2, named 1 time. One name only.

**Volume 25**

- [x] **Buck**, *Froggy Farmer*: 12 lines, first on page 3, named 1 time. An ordinary word: a name here?
- [x] **General Bragg**, *Missile Fizzle*: 8 lines, first on page 1.
- [x] **Prof. Slyrat**, *Missile Fizzle*: 22 lines, first on page 4.
- [x] **Old Grouchy**, *Peril of the Black Forest*: 4 lines, first on page 4.
- [x] **Roger**, *The Day the Farm Stood Still*: 10 lines, first on page 4, named 12 times. An ordinary word: a name here?
- [x] **Steady Heddy**, *The Day the Farm Stood Still*: 12 lines, first on page 3.
- [x] **Baby**, *The Dog-sitter*: 1 line, first on page 10. An ordinary word: a name here? One line, and never named.
- [x] **Mr. Snootley**, *The Dog-sitter*: 3 lines, first on page 2.
- [x] **Mrs. Snootley**, *The Dog-sitter*: 9 lines, first on page 2.
- [x] **Castaway**, *The Fraidy Falcon*: 9 lines, first on page 2. An ordinary word: a name here?
- [x] **Joe (The Fraidy Falcon)**, *The Fraidy Falcon*: 3 lines, first on page 7, named 1 time. One of 7 characters called Joe, each in his own story.
- [x] **Billy Goat**, *The Reversed Rescue*: 2 lines, first on page 5, named 1 time.
- [x] **Angus**, *The Training Farm Fuss*: 2 lines, first on page 4, named 17 times. One name only.
- [x] **Mayor Hog**, *The Village Blacksmith*: 7 lines, first on page 6.
- [x] **Packy**, *The Whole Herd of Help*: 4 lines, first on page 3. One name only.
- [x] **I.M. Slick**, *Turkey Trouble*: 6 lines, first on page 4, named 1 time.
- [x] **Muddy Dick**, *Whale of a Good Deed*: 1 line, first on page 5, named 10 times.
- [x] **Sandy McCinder**, *Whale of a Good Deed*: 8 lines, first on page 8.

**Volume 26**

- [x] **Boogerbooboo**, *Bongo on the Congo*: 3 lines, first on page 8. One name only.
- [x] **Goliath**, *Duckburg's Day of Peril*: 3 lines, first on page 1, named 9 times. One name only.
- [x] **Mr. Horrorstuff**, *Duckburg's Day of Peril*: 8 lines, first on page 1.
- [x] **Balder**, *Mythtic Mystery*: 9 lines, first on page 4. An ordinary word: a name here?
- [x] **Hercules**, *Mythtic Mystery*: 4 lines, first on page 10. One name only.
- [x] **Odin**, *Mythtic Mystery*: 11 lines, first on page 5, named 8 times. One name only.
- [x] **Thor**, *Mythtic Mystery*: 11 lines, first on page 4, named 12 times. One name only.
- [x] **Vulcan**, *Mythtic Mystery*: 11 lines, first on page 9, named 14 times. One name only.
- [x] **Charley**, *That's No Fable!*: 2 lines, first on page 18, named 1 time. One name only.
- [x] **J. Slick**, *That's No Fable!*: 10 lines, first on page 2.
- [x] **Pablo**, *That's No Fable!*: 8 lines, first on page 12, named 8 times. One name only.
- [x] **Pedro (That's No Fable!)**, *That's No Fable!*: 11 lines, first on page 12, named 6 times. One of 4 characters called Pedro, each in his own story.
- [x] **Knuckleball Noogan**, *The Madball Pitcher*: 3 lines, first on page 4, named 3 times.
- [x] **Mr. Giltfilcher**, *Wily Rival*: 1 line, first on page 4. One line, and never named.
- [x] **Mr. Ipsquiggle**, *Wily Rival*: 2 lines, first on page 4.

**Volume 27**

- [x] **Doctor Yardbird**, *Bottled Battlers*: 2 lines, first on page 9.
- [x] **Gussie Fussy**, *Daringly Different*: 3 lines, first on page 1.
- [x] **Captain Gadabout**, *Lost Frontier*: 4 lines, first on page 2.
- [x] **Auntie Chickadee**, *Maple Sugar Time (How Sweet It Is!)*: 6 lines, first on page 9.
- [x] **King Notraks**, *Mr. Private Eye*: 7 lines, first on page 8.
- [x] **Foots Diamond**, *Ring Leader Roundup*: 5 lines, first on page 4.
- [x] **Wormley**, *Ruling the Roost*: 1 line, first on page 7. One name only. One line, and never named.
- [x] **Gasmore Gravytrain**, *Sitting High*: 3 lines, first on page 7.
- [x] **Snarlin Grando**, *Sitting High*: 3 lines, first on page 3, named 3 times.
- [x] **Tallin De Saddle**, *Sitting High*: 4 lines, first on page 5.

**Volume 28**

- [x] **Mr. Quacksoap**, *Buffaloed by Buffaloes*: 15 lines, first on page 1.
- [x] **Prof. Dustdiver**, *Cave of Ali Baba*: 33 lines, first on page 5.
- [x] **Ludwig Von Drake**, *Flowers Are Flowers*: 2 lines, first on page 083. Barks did not draw him: page 083 to check.
- [x] **Joe (Mechanized Mess)**, *Mechanized Mess*: 1 line, first on page 145, named 2 times. One of 7 characters called Joe, each in his own story.
- [x] **Mr. Sarrpuss**, *Much Luck McDuck*: 21 lines, first on page 2.
- [x] **Chief O'Teal**, *The Unsafe Safe*: 8 lines, first on page 7.

**Volume 29**

- [x] **John D. Rockerduck**, *Boat Buster*: 13 lines, first on page 1, named 1 time. His only Barks story.
- [x] **Senator Birdfriend**, *Eagle Savers*: 15 lines, first on page 1.
- [x] **Pruneface**, *Hound Hounder*: 1 line, first on page 4. One name only. One line, and never named.
- [x] **Dr. Livingstump**, *Jungle Bungle*: 22 lines, first on page 2.
- [x] **Mrs. Ramrodd**, *Merry Ferry*: 3 lines, first on page 5.
- [x] **Mrs. Storkly**, *Movie Mad*: 4 lines, first on page 3.
- [x] **Mr. Gales**, *Northeaster on Cape Quack*: 14 lines, first on page 3.
- [x] **Weasel**, *Northeaster on Cape Quack*: 5 lines, first on page 2. An ordinary word: a name here?
- [x] **Miss Chalkdust**, *Storm Dancers*: 4 lines, first on page 12.
- [x] **Mr. Stumble**, *The Candy Kid*: 26 lines, first on page 2.
- [x] **Pluto**, *The Day the Mountain Shook*: 6 lines, first on page 2. A Disney star from outside the ducks. One name only.

**Volume 30**

- [x] **Foulcrook**, *Crown of the Mayas*: 29 lines, first on page 5, named 1 time. One name only. Has a wiki page.
- [x] **Slyviper**, *Crown of the Mayas*: 24 lines, first on page 5, named 1 time. One name only. Has a wiki page.
- [x] **Bulgewallet**, *Dueling Tycoons*: 3 lines, first on page 030. One name only.
- [x] **Fanny Featherbrain**, *Isle of Golden Geese*: 20 lines, first on page 14, named 1 time.
- [x] **Sir Surelock**, *The Invisible Intruder*: 11 lines, first on page 4.
- [x] **King Fulla Cola**, *The Status Seeker*: 7 lines, first on page 15.
- [x] **Bruto**, *The Thrifty Spendthrift*: 7 lines, first on page 4, named 5 times. One name only.

**Volume 31**

- [x] **King Oscar**, *A Matter of Factory*: 3 lines, first on page 9.
- [x] **Tiny**, *A Matter of Factory*: 3 lines, first on page 4. An ordinary word: a name here?
- [x] **Boaregard Swinely**, *A Stone's Throw from Ghost Town*: 20 lines, first on page 2.
- [x] **Mr. Squaredumb**, *A Stone's Throw from Ghost Town*: 9 lines, first on page 7.
- [x] **Black Pierre**, *Log Jockey*: 22 lines, first on page 1.
- [x] **Whitewater Duck**, *Log Jockey*: 17 lines, first on page 1.
- [x] **Horrendo**, *Spare That Hair*: 6 lines, first on page 7. One name only.
- [x] **Murphy**, *Spare That Hair*: 3 lines, first on page 8, named 1 time. One name only.
<!-- cspell:enable -->

## D. Named often, never speaking

150 names said three times or more in a story where nobody of that name speaks, less
the ducks' own names and words with no vowel. Most are places, mentions and sounds. The few
characters are the ones who never speak: robots, monsters, animals.

<!-- cspell:disable -->
*23 of 150 ticked to start with.*

**Volume 1**

- [ ] **Henry**, *Donald Duck Finds Pirate Gold*: named 3 times, first on page 9. My guess: a mention: Henry Morgan, the pirate.
- [ ] **Morgan**, *Donald Duck Finds Pirate Gold*: named 12 times, first on page 9. My guess: a mention: Henry Morgan, the pirate.
- [x] **Bey Of El Dagga**, *Donald Duck and the Mummy's Ring*: named 7 times, first on page 1. My guess: a character?

**Volume 2**

- [ ] **Eskimos**, *Frozen Gold*: named 3 times, first on page 5. My guess: a people, not one character.
- [x] **Jonesie**, *Good Neighbors*: named 7 times, first on page 1. My guess: Neighbor Jones (a tag): his story? → same as Neighbor Jones

**Volume 3**

- [ ] **Tee Hee**, *Jet Rescue*: named 3 times, first on page 6. My guess: a laugh.
- [x] **Gnossy**, *Mystery of the Swamp*: named 4 times, first on page 18. My guess: a character?
- [x] **Joe From**, *Singapore Joe*: named 5 times, first on page 1. My guess: a misreading.
- [x] **Casey**, *The Firebug*: named 3 times, first on page 9. My guess: ?

**Volume 4**

- [ ] **Santa Claus**, *Santa's Stormy Visit*: named 6 times, first on page 1. My guess: a character where drawn; else a mention.
- [x] **Siwash**, *The Smugsnorkle Squattie*: named 18 times, first on page 3. My guess: a place.
- [x] **Squattie**, *The Smugsnorkle Squattie*: named 4 times, first on page 2. My guess: the creature of the title: a character?

**Volume 5**

- [ ] **Francis Drake**, *The Ghost of the Grotto*: named 4 times, first on page 24. My guess: a mention.

**Volume 6**

- [ ] **Skeek**, *Going Ape*: named 4 times, first on page 6. My guess: ?
- [x] **Remington**, *Sheriff of Bullet Valley*: named 4 times, first on page 3. My guess: ? → same as Rimfire Remington (heard only)
- [x] **Rimfire**, *Sheriff of Bullet Valley*: named 4 times, first on page 3. My guess: ? → same as Rimfire Remington (heard only)
- [x] **Trigger Trueshot**, *Sheriff of Bullet Valley*: named 4 times, first on page 2. My guess: ? (heard only)
- [x] **Swamphole**, *The Old Castle's Secret*: named 10 times, first on page 12. My guess: a place (the castle).  → same as Swamphole McDuck (heard only)
- [ ] **Bang Bang Bang**, *Watching the Watchman*: named 3 times, first on page 10. My guess: a sound.
- [ ] **July**, *Wintertime Wager*: named 4 times, first on page 2. My guess: a month.

**Volume 7**

- [ ] **Aigs**, *Lost in the Andes!*: named 3 times, first on page 22. My guess: a word in dialect.
- [ ] **Bummin'ham**, *Lost in the Andes!*: named 4 times, first on page 21. My guess: a place.
- [ ] **Evah**, *Lost in the Andes!*: named 3 times, first on page 20. My guess: a word in dialect.
- [ ] **Yoo Hoo**, *Managing the Echo System*: named 4 times, first on page 9. My guess: a call.
- [ ] **Knut**, *The Crazy Quiz Show*: named 3 times, first on page 3. My guess: ?

**Volume 8**

- [x] **Blitzen**, *Letter to Santa*: named 3 times, first on page 12. My guess: a reindeer: a character where drawn.
- [x] **Donner**, *Letter to Santa*: named 3 times, first on page 12. My guess: a reindeer: a character where drawn.
- [x] **Santa**, *New Toys*: named 3 times, first on page 1. My guess: a character where drawn; else a mention.→  same as Santa Claus
- [ ] **Rip Van**, *Rip Van Donald*: named 3 times, first on page 2. My guess: a mention: Rip Van Winkle.
- [ ] **Goldilocks**, *The Goldilocks Gambit*: named 10 times, first on page 1. My guess: ?

**Volume 9**

- [x] **Samson**, *The Magic Hourglass*: named 4 times, first on page 9. My guess: ?
- [ ] **Cluk**, *You Can't Guess!*: named 5 times, first on page 12. My guess: a sound.
- [x] **Santa**, *You Can't Guess!*: named 4 times, first on page 2. My guess: a character where drawn; else a mention.→  same as Santa Claus (heard only)

**Volume 10**

- [x] **Bruto**, *Dangerous Disguise*: named 5 times, first on page 27. My guess: a character?
- [ ] **Donaldo**, *In Old California!*: named 7 times, first on page 15. My guess: Donald, as the story calls him.
- [ ] **Ramona**, *In Old California!*: named 3 times, first on page 3. My guess: ?
- [x] **Snorf**, *No Such Varmint*: named 3 times, first on page 20. My guess: the creature: a character?
- [ ] **Bernard**, *Operation St. Bernard*: named 5 times, first on page 2. My guess: a St. Bernard: Bolivar (a tag)?
- [ ] **Bernards**, *Operation St. Bernard*: named 3 times, first on page 2. My guess: St. Bernards: a breed.
- [ ] **Booneheads**, *Ten-Star Generals*: named 8 times, first on page 2. My guess: ?
- [x] **Bumblehead**, *The Truant Nephews*: named 3 times, first on page 2. My guess: ? → same as Mr. Bumblehead

**Volume 11**

- [ ] **Francisco**, *The Gilded Man*: named 3 times, first on page 29. My guess: ?
- [x] **Susiebelle Swan**, *The Gilded Man*: named 4 times, first on page 25. My guess: a character?
- [x] **Olaf The Blue**, *The Golden Helmet*: named 8 times, first on page 5. My guess: a character, if drawn (in a flashback).
- [ ] **Edison**, *The Think Box Bollix*: named 4 times, first on page 4. My guess: a mention.

**Volume 12**

- [ ] **Dawson**, *Back to the Klondike*: named 5 times, first on page 4. My guess: a place.
- [x] **Glittering Goldie**, *Back to the Klondike*: named 7 times, first on page 4. My guess: Goldie O'Gilt (a tag): another name for her.→  same as Goldie O'Gilt 

**Volume 13**

- [ ] **Squanderbilt**, *A Charitable Chore*: named 3 times, first on page 7. My guess: ?
- [ ] **Prof. Batty**, *Flip Decision*: named 3 times, first on page 1. My guess: Professor Batty (a speaker, section C). → same as Professor Batty
- [ ] **Cherk**, *The Hypno-Gun*: named 4 times, first on page 4. My guess: a sound.
- [ ] **Haah**, *Trick or Treat*: named 3 times, first on page 20. My guess: a sound.
- [ ] **Petrolio**, *Turkey with All the Schemings*: named 8 times, first on page 4. My guess: ?

**Volume 14**

- [x] **Petruccio**, *Million Dollar Pigeon*: named 5 times, first on page 2. My guess: ?
- [ ] **Theseus**, *The Fabulous Philosopher's Stone*: named 3 times, first on page 10. My guess: a mention.
- [ ] **Argo**, *The Golden Fleecing*: named 11 times, first on page 5. My guess: a ship.
- [ ] **Caesar**, *The Golden Fleecing*: named 4 times, first on page 10. My guess: a mention.
- [ ] **Jason**, *The Golden Fleecing*: named 7 times, first on page 6. My guess: a mention.
- [x] **Senga**, *The Golden Fleecing*: named 3 times, first on page 6. My guess: ? → same as Harpie Agnes
- [ ] **Jockey Room**, *The Tuckered Tiger*: named 3 times, first on page 7. My guess: not a name.

**Volume 15**

- [ ] **Davy**, *A Descent Interval*: named 3 times, first on page 4. My guess: a mention: Davy Jones.
- [ ] **Jones**, *A Descent Interval*: named 3 times, first on page 4. My guess: a mention: Davy Jones.
- [x] **Santa Claus**, *Search for the Cuspidoria*: named 10 times, first on page 2. My guess: a character where drawn; else a mention. (heard only)
- [x] **Bill Hiccup**, *The Ghost Sheriff of Last Gasp*: named 3 times, first on page 7. My guess: ? → same as Wild Bill Hiccup
- [ ] **Haaah**, *Turkey Trot at One Whistle*: named 4 times, first on page 6. My guess: a sound.

**Volume 16**

- [x] **Pintail**, *Back to Long Ago!*: named 16 times, first on page 4. My guess: Pintail Duck, Donald's forebear: a character.
- [ ] **Hiawatha**, *Land of the Pygmy Indians*: named 3 times, first on page 9. My guess: a mention.
- [ ] **Genghis Khan**, *The Lost Crown of Genghis Khan!*: named 5 times, first on page 1. My guess: a mention.

**Volume 17**

- [ ] **Rak Rak**, *Donald's Raucous Role*: named 4 times, first on page 7. My guess: a sound.
- [x] **Sidney**, *Good Canoes and Bad Canoes*: named 4 times, first on page 8. My guess: ?

**Volume 18**

- [ ] **Dong**, *A Whale of a Story*: named 3 times, first on page 10. My guess: a sound.
- [ ] **Annie**, *Donald's Pet Service*: named 6 times, first on page 6. My guess: ?
- [ ] **Spinderella**, *Donald's Pet Service*: named 3 times, first on page 5. My guess: ?
- [x] **Ajax**, *In Kakimaw Country*: named 3 times, first on page 2. My guess: a character?
- [ ] **Kakimaw**, *In Kakimaw Country*: named 10 times, first on page 1. My guess: a place, or a people.
- [x] **Senator Snoggin**, *Losing Face*: named 6 times, first on page 1. My guess: a character?
- [x] **Prof. Utterbunk**, *The Master*: named 8 times, first on page 1. My guess: a character?
- [ ] **Bang Bang**, *The Runaway Train*: named 6 times, first on page 1. My guess: a sound.

**Volume 19**

- [ ] **Hyeh**, *Forbidden Valley*: named 4 times, first on page 4. My guess: a sound.
- [x] **Stickarees**, *Forbidden Valley*: named 8 times, first on page 15. My guess: a people?
- [ ] **Yoo Hoo**, *Mocking Bird Ridge*: named 3 times, first on page 3. My guess: a call.
- [ ] **Sagmore**, *Sagmore Springs Hotel*: named 11 times, first on page 2. My guess: a place (the hotel).
- [x] **Yonson**, *The Half-Baked Baker*: named 6 times, first on page 3. My guess: a character?
- [x] **Charley**, *The Tenderfoot Trap*: named 7 times, first on page 8. My guess: ?
- [x] **Annie**, *The Titanic Ants!*: named 4 times, first on page 4. My guess: ?
- [ ] **Tiva**, *Wishing Stone Island*: named 6 times, first on page 3. My guess: ?

**Volume 20**

- [ ] **Robert Fulton**, *August Accident*: named 3 times, first on page 1. My guess: a mention.
- [ ] **Likee Bom-Bom**, *City of Golden Roofs*: named 3 times, first on page 19. My guess: a word in dialect.
- [ ] **Tradee**, *City of Golden Roofs*: named 3 times, first on page 20. My guess: a word in dialect.
- [ ] **Thor**, *Getting Thor*: named 5 times, first on page 1. My guess: ?
- [ ] **Meson**, *Gyro Builds a Better House*: named 3 times, first on page 3. My guess: a word: a particle.
- [x] **Roscoe**, *Roscoe the Robot*: named 11 times, first on page 1. My guess: the robot of the title: a character.
- [ ] **Quackers**, *September Scrimmage*: named 5 times, first on page 1. My guess: ?
- [ ] **Gluck**, *The Golden River*: named 7 times, first on page 11. My guess: ?
- [ ] **King Solomon**, *The Mines of King Solomon*: named 8 times, first on page 1. My guess: a mention.

**Volume 21**

- [ ] **Dobbin**, *A Honey of a Hen*: named 3 times, first on page 5. My guess: a horse: Dobbin (section B)?
- [ ] **Alphonse**, *Christmas in Duckburg*: named 5 times, first on page 9. My guess: ?
- [ ] **Pierre**, *Christmas in Duckburg*: named 6 times, first on page 9. My guess: ?
- [ ] **Gloomgruntle**, *Dramatic Donald*: named 3 times, first on page 5. My guess: ?

**Volume 22**

- [x] **Andy**, *His Handy Andy*: named 8 times, first on page 1. My guess: the robot of the title: a character.
- [ ] **Krankenstein**, *Krankenstein Gyro*: named 5 times, first on page 1. My guess: Gyro, as the title calls him?
- [x] **King Nutmost The Rash**, *Pyramid Scheme*: named 5 times, first on page 5. My guess: a character, if drawn.
- [ ] **Fliegende Hollander**, *The Flying Dutchman*: named 12 times, first on page 2. My guess: the Flying Dutchman, in German.
- [ ] **Flying Dutchman**, *The Flying Dutchman*: named 15 times, first on page 1. My guess: a ship, or its ghost.
- [ ] **Inca**, *The Prize of Pizarro*: named 7 times, first on page 1. My guess: a people.
- [ ] **Incas**, *The Prize of Pizarro*: named 8 times, first on page 1. My guess: a people.
- [ ] **Pizarro**, *The Prize of Pizarro*: named 6 times, first on page 1. My guess: a mention.
- [ ] **Doomgurgle**, *The Strange Shipwrecks*: named 3 times, first on page 2. My guess: ?
- [ ] **Raider Nick**, *The Strange Shipwrecks*: named 3 times, first on page 8. My guess: ?

**Volume 23**

- [ ] **Wednesday**, *Black Wednesday*: named 17 times, first on page 1. My guess: a day.
- [ ] **Matterhorn**, *Mastering the Matterhorn*: named 8 times, first on page 1. My guess: a place.
- [x] **Ajax**, *The Christmas Cha Cha*: named 22 times, first on page 2. My guess: a character?
- [ ] **Cha Cha**, *The Christmas Cha Cha*: named 3 times, first on page 1. My guess: a dance.
- [ ] **Santa**, *The Christmas Cha Cha*: named 3 times, first on page 7. My guess: a character where drawn; else a mention.
- [x] **Alvis Lessly**, *The Good Deeds*: named 4 times, first on page 4. My guess: a character?
- [ ] **Dracula**, *The Wax Museum*: named 3 times, first on page 4. My guess: a wax figure.
- [ ] **Napoleon**, *The Wax Museum*: named 8 times, first on page 5. My guess: a wax figure.
- [ ] **Dobbin**, *Touche Toupee*: named 4 times, first on page 2. My guess: a horse: Dobbin (section B)?
- [ ] **Friday**, *Under the Polar Ice*: named 4 times, first on page 4. My guess: a day.
- [x] **Lord Fatwallet**, *Want to Buy an Island?*: named 6 times, first on page 1. My guess: a character?

**Volume 24**

- [x] **Cootley**, *All at Sea*: named 11 times, first on page 6. My guess: a character?
- [ ] **Jump Jump Jump**, *The Gab-Muffer*: named 5 times, first on page 1. My guess: words.
- [ ] **Paul Bunyan**, *The Paul Bunyan Machine*: named 11 times, first on page 8. My guess: the machine's name, or the legend.
- [x] **Talltree**, *The Paul Bunyan Machine*: named 11 times, first on page 8. My guess: a character?
- [ ] **Friday**, *Two-Way Luck*: named 6 times, first on page 1. My guess: a day.
- [x] **Crankenshaft**, *Yoicks! The Fox!*: named 7 times, first on page 1. My guess: a character?

**Volume 25**

- [ ] **Colosso**, *Let Sleeping Bones Lie*: named 3 times, first on page 5. My guess: ?
- [x] **Lessie**, *Mystery of the Loch*: named 4 times, first on page 3. My guess: the monster of the loch: a character?
- [x] **Snootleys**, *The Dog-sitter*: named 6 times, first on page 1. My guess: Mr. and Mrs. Snootley (section C).

**Volume 26**

- [ ] **Maus**, *Bongo on the Congo*: named 5 times, first on page 6. My guess: ?
- [ ] **Qwak**, *Bongo on the Congo*: named 9 times, first on page 6. My guess: ?
- [ ] **Qwaks**, *Bongo on the Congo*: named 3 times, first on page 6. My guess: ?
- [ ] **Pip Pip Pip Pip**, *Chugwagon Derby*: named 3 times, first on page 7. My guess: a sound.
- [ ] **Hu Du**, *That Small Feeling*: named 3 times, first on page 1. My guess: ?
- [ ] **Friday**, *That's No Fable!*: named 4 times, first on page 3. My guess: a day.
- [x] **Poncey**, *That's No Fable!*: named 15 times, first on page 1. My guess: a character?
- [ ] **Gyroburger**, *The Bear Tamer*: named 8 times, first on page 1. My guess: a word.
- [ ] **Gina**, *The Midas Touch*: named 6 times, first on page 6. My guess: ?
- [ ] **McDock**, *The Midas Touch*: named 3 times, first on page 6. My guess: ?

**Volume 27**

- [ ] **Girlsfield**, *Sitting High*: named 3 times, first on page 1. My guess: Jayne Girlsfield (a tag): her story?
- [ ] **Juanita**, *Terrible Tourist*: named 3 times, first on page 5. My guess: ?

**Volume 28**

- [ ] **Ali Baba**, *Cave of Ali Baba*: named 3 times, first on page 2. My guess: a mention.
- [ ] **Ka-Zow**, *The Unsafe Safe*: named 3 times, first on page 15. My guess: a sound.

**Volume 29**

- [ ] **Mudhen**, *Merry Ferry*: named 9 times, first on page 1. My guess: ?

**Volume 30**

- [ ] **Davy**, *Lost Beneath the Sea*: named 3 times, first on page 11. My guess: a mention: Davy Jones.
- [ ] **Jones**, *Lost Beneath the Sea*: named 3 times, first on page 11. My guess: a mention: Davy Jones.
- [ ] **Kerwawk**, *The Many Faces of Magica De Spell*: named 3 times, first on page 14. My guess: a sound.
- [ ] **James**, *The Thrifty Spendthrift*: named 3 times, first on page 18. My guess: ?

**Volume 31**

- [ ] **Blitzen**, *Christmas Cheers*: named 4 times, first on page 5. My guess: a reindeer: a character where drawn.
- [ ] **Quack St.**, *Christmas Cheers*: named 3 times, first on page 8. My guess: a street.
- [ ] **Santa Claus**, *Christmas Cheers*: named 3 times, first on page 2. My guess: a character where drawn; else a mention.
<!-- cspell:enable -->

## After the marks

- **Applied in one change**, with a dry run first, by `scripts/add_tags.py`, to the tables in
  `src/barks-fantagraphics/src/barks_fantagraphics/barks_tags_data.py` and the names in
  `src/barks-fantagraphics/src/barks_fantagraphics/barks_tags_enums.py`. Each new tag goes in
  its group, and its marked page into the tagged pages. One-off Characters gets its
  letter groups (rule 10) in the same change.
- **`barks-ocr`.** Its speaker pass reads the tags, so a story's new characters join the list
  it chooses from. Lines already stored as `other:Gus Goose` then read as not canonical in
  its speaker census until they are rewritten as the tag's name: a change in that repo, to
  be made there.
- **The wiki's** table of tags is generated from these files, by the wiki's own sessions, not
  from this repo.

## Applied

- **375 new tags and 411 stories**, by `scripts/add_tags.py`: 366 one-offs and 9 recurring
  characters (Gus Goose, Santa Claus, Farmer Bumpkin, Blackheart Beagle, Clarabelle Cow,
  Clerkly, Leo, Miss Quackfaster, Ratface), and new stories for Daisy (10) and Black Pete
  (3). A one-pager has no marked page, its story being one page.
- **"Same as"** rows went to the tag named. Also folded at the last review: Clarabelle into
  Clarabelle Cow, Grandpa Beagle into Blackheart Beagle, and the Snootleys into Mrs.
  Snootley; "Joe From" was a misreading.
- **A role** is a name a character goes by in one story, as an actor plays a part
  (`BARKS_ROLE_NAMES`): Foxy Pete, J.P. Diamondtubs and Blacksnake McQuirt are Black Pete
  in *Frozen Gold*, *Rival Boatmen* and *Sheriff of Bullet Valley*; Grandpa Beagle is
  Blackheart Beagle in *The Money Well*; Glittering Goldie is Goldie O'Gilt in *Back to the
  Klondike*. The Harpies of *The Golden Fleecing* go disguised under their names
  backwards, Eiprah Senga for Harpie Agnes; Eiprah Ali, who does the talking, is Harpie
  Ila ("ALI IS ILA"). Tag search finds a role by its name, with its one story; the story's
  row says "(as Foxy Pete)" under the tag; the Main Index has an entry for each, which
  opens the story at the role's first page. A disguise's pages are the tag's marked
  pages too: the four Harpies are drawn as Eiprah Senga and her "brothers" from p6, and
  are marked there before p20 and p21, where they are themselves. A short form of a tag's name, the same character anywhere (Santa,
  Jonesie, Bumblehead), is a search name only (`BARKS_TAG_EXTRA_ALIASES`), and where a
  reader would look it up alone, a Main Index "See" (`SEE_REFERENCES`).
- **Different characters of one name** are tagged with their story (rule 9), the split
  names and Ajax, Bruto, Charley, Roscoe, and the Pete of *Pizen Spring Dude Ranch*, whose
  plain name is Black Pete's. The speaker lettered McChain is Mr. McChain.
- **One-off Characters** is fifteen letter groups (`ONE_OFF_CHARACTER_LETTERS`), filed by
  the name without its title, S in two: *A* to *V–Z*, 13 to 40 each. Tag search and the
  Main Index leave the groups out and list the characters.
- **Heard only** (`BARKS_HEARD_ONLY`): the 13 stories marked so, or ticked with every line
  off-panel. Such a story says "(heard only)" after its issue in the character's list in
  the tree, in tag search and in the Main Index.
- **Done since, by 2026-12-27:** the Main Index's headings for the new names
  (`docs/plans/main-index-headings.md`), the `barks-ocr` knock-on above, and the data pack's
  Statistics charts, redrawn for the review.
- **The one-offs with no line were checked** on 2026-12-27, and 20 tags taken off, so the counts
  and some of the names above are of before that. Three heard-only marks went with a character who
  is drawn, and Alvis Lessly got one. It is stage 1 of the wall of characters
  (`docs/plans/character-wall.md`), which lists them.
- **Left for later:** the pig villains among the new one-offs (rule 7).

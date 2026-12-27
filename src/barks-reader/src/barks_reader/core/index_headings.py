"""How the Main Index heads a tag or tag group, after the usual book-index conventions.

The tags' own names serve the search, the wiki joins and the sibling repos, so they stay
as they are; the index writes them its own way:

- People are filed by surname ("Glomgold, Flintheart"), a rank or title after the name
  ("McSwine, Mr."). A name known whole stays whole: the core cast ("Daisy Duck", "Gyro
  Gearloose"), nicknames ("Black Pete") and puns that only work whole ("Hassan Ben Jaild").
- A "first" is filed under its subject, beside the subject's own heading ("Daisy Duck:
  first appearance"), not under F.
- Common nouns are lower case, proper nouns with capitals, and a subject heading has no
  leading article ("Beagle Boys"; titles keep theirs, moved to the end).
- A reader's other name for an entry is a "See" cross-reference to it, and so is the name
  of anyone filed by surname, as the stories letter it ("Chief Feathergoose. See
  Feathergoose, Chief"), a "Mr." or "Mrs." included: a reader may know them by no other
  name.
- Sorting is word by word, ignoring case and punctuation ("O'Gilt" files as "ogilt").

Kivy-free, so the headings can be tested without the screen.
"""

from __future__ import annotations

import unicodedata

from barks_fantagraphics.barks_tags import TagGroups, Tags
from barks_fantagraphics.speech_markup import escape_markup

# The people filed by surname, in the index's order. Each is also listed by name, with a
# "See" to the heading here (`SEE_REFERENCES`).
PEOPLE_BY_SURNAME: dict[Tags, str] = {
    Tags.BENZENE_BANZOONY: "Banzoony, Benzene",
    Tags.PROFESSOR_BATTY: "Batty, Professor",
    Tags.CARVER_BEAKOFF: "Beakoff, Doctor Carver",
    Tags.SENATOR_BIRDFRIEND: "Birdfriend, Senator",
    Tags.MR_BIRDMIND: "Birdmind, Mr.",
    Tags.MONSIEUR_LE_BLADE: "Blade, Monsieur le",
    Tags.AZURE_BLUE: "Blue, Azure",
    Tags.CHIEF_BOUNDING_RABBIT: "Bounding Rabbit, Chief",
    Tags.GENERAL_BRAGG: "Bragg, General",
    Tags.PROFESSOR_BRAINWHIZ: "Brainwhiz, Professor",
    Tags.CHIEF_BRASS_EAGLE: "Brass Eagle, Chief",
    Tags.MR_BRASSHORN: "Brasshorn, Mr.",
    Tags.MR_BUCKBOARD: "Buckboard, Mr.",
    Tags.FRANK_BUCKO: "Bucko, Frank",
    Tags.SAM_BUCKWHEAT: "Buckwheat, Sam",
    Tags.MR_BUMBLEHEAD: "Bumblehead, Mr.",
    Tags.FARMER_BUMPKIN: "Bumpkin, Farmer",
    Tags.ROCKJAW_BUMRISK: "Bumrisk, Rockjaw",
    Tags.PRINCE_CAD_ALI_CAD: "Cad Ali Cad, Prince",
    Tags.SENORITA_CASABA_CANTALOUPA: "Cantaloupa, Senorita Casaba",
    Tags.MISS_CHALKDUST: "Chalkdust, Miss",
    Tags.AUNTIE_CHICKADEE: "Chickadee, Auntie",
    Tags.COMMODORE_LEADPIPE_J_CINCH: "Cinch, Commodore Leadpipe J.",
    Tags.PULPHEART_CLABBERHEAD: "Clabberhead, Pulpheart",
    Tags.MR_CLERKMORE: "Clerkmore, Mr.",
    Tags.CORNELIUS_COOT: "Coot, Cornelius",
    Tags.COUSIN_COOT: "Coot, Cousin",
    Tags.MANAGER_COOT: "Coot, Manager",
    Tags.MR_CORNSILK: "Cornsilk, Mr.",
    Tags.PROFESSOR_COSMIC: "Cosmic, Professor",
    Tags.CORA_CRANE: "Crane, Cora",
    Tags.MADAME_DE_CREPIT: "Crepit, Madame de",
    Tags.MRS_DE_FOX: "De Fox, Mrs.",
    Tags.FOOTS_DIAMOND: "Diamond, Foots",
    Tags.PROFESSOR_DUSTDIVER: "Dustdiver, Professor",
    Tags.OLLIE_EIDERDUCK: "Eiderduck, Ollie",
    Tags.MR_FARAWAY: "Faraway, Mr.",
    Tags.LORD_FATWALLET: "Fatwallet, Lord",
    Tags.FANNY_FEATHERBRAIN: "Featherbrain, Fanny",
    Tags.CHIEF_FEATHERGOOSE: "Feathergoose, Chief",
    Tags.MISS_LILY_DE_LA_FIELD: "Field, Miss Lily de la",
    Tags.MAYOR_FIZZLEBUDGET: "Fizzlebudget, Mayor",
    Tags.KING_FULLA_COLA: "Fulla Cola, King",
    Tags.GUSSIE_FUSSY: "Fussy, Gussie",
    Tags.CAPTAIN_GADABOUT: "Gadabout, Captain",
    Tags.MR_GALES: "Gales, Mr.",
    Tags.PROFESSOR_GAMMA: "Gamma, Professor",
    Tags.DON_GASPAR: "Gaspar, Don",
    Tags.MR_GILTFILCHER: "Giltfilcher, Mr.",
    Tags.J_MORGANBILT_GILTWHISKERS: "Giltwhiskers, J. Morganbilt",
    Tags.PROFESSOR_ARGUS_GIMLETEYE: "Gimleteye, Professor Argus",
    Tags.JAYNE_GIRLSFIELD: "Girlsfield, Jayne",
    Tags.FLINTHEART_GLOMGOLD: "Glomgold, Flintheart",
    Tags.SIR_GNATBUGG_MOTHLEY: "Gnatbugg-Mothley, Sir",
    Tags.MRS_GOBBLECHIN: "Gobblechin, Mrs.",
    Tags.MRS_GOLDBRICK: "Goldbrick, Mrs.",
    Tags.SAMUEL_GOLDFINCH: "Goldfinch, Samuel",
    Tags.MRS_GOLDWAD: "Goldwad, Mrs.",
    Tags.SNARLIN_GRANDO: "Grando, Snarlin",
    Tags.GASMORE_GRAVYTRAIN: "Gravytrain, Gasmore",
    Tags.MR_GROUCH: "Grouch, Mr.",
    Tags.MR_GROWL: "Growl, Mr.",
    Tags.MRS_GROWL: "Growl, Mrs.",
    Tags.PORKMUSCLE_J_HAMFAT: "Hamfat, Porkmuscle J.",
    Tags.GOVERNOR_HAWG: "Hawg, Governor",
    Tags.MISS_HAWG: "Hawg, Miss",
    Tags.MRS_HEARTLESS: "Heartless, Mrs.",
    Tags.MAYOR_HOG: "Hog, Mayor",
    Tags.MRS_HOGBY: "Hogby, Mrs.",
    Tags.HORSESHOE_HOGG: "Hogg, Horseshoe",
    Tags.MR_HORRORSTUFF: "Horrorstuff, Mr.",
    Tags.MR_IPSQUIGGLE: "Ipsquiggle, Mr.",
    Tags.MRS_JAY: "Jay, Mrs.",
    Tags.MR_JINGLEPURSE: "Jinglepurse, Mr.",
    Tags.JUGHEAD_JONES: "Jones, Jughead",
    Tags.MUGGER_JONES: "Jones, Mugger",
    Tags.MRS_KESS: "Kess, Mrs.",
    Tags.MR_KOLB: "Kolb, Mr.",
    Tags.PORKMAN_DE_LARDO: "Lardo, Porkman de",
    Tags.PORKO_DE_LARDO: "Lardo, Porko de",
    Tags.DR_LIVINGSTUMP: "Livingstump, Dr.",
    Tags.PABLO_MANANA: "Mañana, Pablo",
    Tags.MONSIEUR_MATTRESSFACE: "Mattressface, Monsieur",
    Tags.PROFESSOR_MCARCHIVES: "McArchives, Professor",
    Tags.P_J_MC_BRINE: "McBrine, P.J.",
    Tags.MR_MCCHAIN: "McChain, Mr.",
    Tags.MRS_MCCHAIN: "McChain, Mrs.",
    Tags.SANDY_MCCINDER: "McCinder, Sandy",
    Tags.CORNELIUS_MC_COBB: "McCobb, Cornelius",
    Tags.PROFESSOR_MCDOME: "McDome, Professor",
    Tags.CAPTAIN_SEAFOAM_MCDUCK: "McDuck, Captain Seafoam",
    Tags.ARGUS_MCFIENDY: "McFiendy, Argus",
    Tags.SCARPUSS_MCKNUCKS: "McKnucks, Scarpuss",
    Tags.MRS_MCMOOCH: "McMooch, Mrs.",
    Tags.S_MCPOOCH: "McPooch, S.",
    Tags.SALTWIND_MCSPRAY: "McSpray, Saltwind",
    Tags.CHISEL_MC_SUE: "McSue, Chisel",
    Tags.SWINDLE_MCSUE: "McSue, Swindle",
    Tags.MR_MC_SWINE: "McSwine, Mr.",
    Tags.SCOTTIE_MCTERRIER: "McTerrier, Scottie",
    Tags.ANGUS_MCWHISKER: "McWhisker, Angus",
    Tags.PROFESSOR_MISSILEBUG: "Missilebug, Professor",
    Tags.PROFESSOR_MOLLICULE: "Mollicule, Professor",
    Tags.MISS_MOOSEY: "Moosey, Miss",
    Tags.MINNIE_MUDHEN: "Mudhen, Minnie",
    Tags.MRS_MURPHY: "Murphy, Mrs.",
    Tags.CORNWELL_MUSHMORE: "Mushmore, Cornwell",
    Tags.KING_NEVVAWAZA: "Nevvawaza, King",
    Tags.KNUCKLEBALL_NOOGAN: "Noogan, Knuckleball",
    Tags.KING_NOTRAKS: "Notraks, King",
    Tags.KING_NUTMOST_THE_RASH: "Nutmost the Rash, King",
    Tags.MR_ODOPE: "O'Dope, Mr.",
    Tags.GOLDIE_OGILT: "O'Gilt, Goldie",
    Tags.PROFESSOR_ORVILLE_ORB: "Orb, Professor Orville",
    Tags.KING_OSCAR: "Oscar, King",
    Tags.CHIEF_OTEAL: "O'Teal, Chief",
    Tags.SHOELESS_PASHLY: "Pashly, Shoeless",
    Tags.DON_PEDRO: "Pedro, Don",
    Tags.DR_PEEK: "Peek, Dr.",
    Tags.FULLDRIP_PULPBUGLE: "Pulpbugle, Fulldrip",
    Tags.FARMER_PUMPKINDEW: "Pumpkindew, Farmer",
    Tags.REGGIE_DE_PYSTER: "Pyster, Reggie de",
    Tags.DR_QUACKER: "Quacker, Dr.",
    Tags.DOCTOR_QUACKFASTER: "Quackfaster, Doctor",
    Tags.MISS_QUACKFASTER: "Quackfaster, Miss",
    Tags.MR_QUACKSOAP: "Quacksoap, Mr.",
    Tags.DOCTOR_QUACKWAK: "Quackwak, Doctor",
    Tags.PROFESSOR_QUAHOG: "Quahog, Professor",
    Tags.MRS_RAMRODD: "Ramrodd, Mrs.",
    Tags.RIMFIRE_REMINGTON: "Remington, Rimfire",
    Tags.MR_ROCKDUST: "Rockdust, Mr.",
    Tags.TALLIN_DE_SADDLE: "Saddle, Tallin de",
    Tags.MR_SARRPUSS: "Sarrpuss, Mr.",
    Tags.PETER_SCHILLING_FAVOURITES: "Schilling, Peter",
    Tags.CHIEF_SCISSOR_BILL: "Scissor Bill, Chief",
    Tags.CAPTAIN_SEABUG: "Seabug, Captain",
    Tags.SILAS_SHOAT: "Shoat, Silas",
    Tags.SYLVESTER_SHYSTER: "Shyster, Sylvester",
    Tags.BARON_DE_SLEEZY: "Sleezy, Baron de",
    Tags.PROFESSOR_SLEEZY: "Sleezy, Professor",
    Tags.IM_SLICK: "Slick, I.M.",
    Tags.J_SLICK: "Slick, J.",
    Tags.SOAPY_SLICK: "Slick, Soapy",
    Tags.PROFESSOR_SLIDERULE: "Sliderule, Professor",
    Tags.PROFESSOR_SLYRAT: "Slyrat, Professor",
    Tags.SENATOR_SNOGGIN: "Snoggin, Senator",
    Tags.MR_SNOOTLEY: "Snootley, Mr.",
    Tags.MRS_SNOOTLEY: "Snootley, Mrs.",
    Tags.MRS_SNOOTMORE: "Snootmore, Mrs.",
    Tags.MESMER_J_SPELLCASTER: "Spellcaster, Mesmer J.",
    Tags.MR_SQUAREDUMB: "Squaredumb, Mr.",
    Tags.PROFESSOR_SQUID: "Squid, Professor",
    Tags.CAPTAIN_STALWART: "Stalwart, Captain",
    Tags.MAYOR_STIFF_SHIRT: "Stiff-Shirt, Mayor",
    Tags.MRS_STIFF_SHIRT: "Stiff-Shirt, Mrs.",
    Tags.MRS_STORKLY: "Storkly, Mrs.",
    Tags.MR_STUMBLE: "Stumble, Mr.",
    Tags.DR_SUPERTHINK: "Superthink, Dr.",
    Tags.SIR_SURELOCK: "Surelock, Sir",
    Tags.SUSIEBELLE_SWAN: "Swan, Susiebelle",
    Tags.MISS_SWANSDOWN_SWOONSUDDEN: "Swansdown-Swoonsudden, Miss",
    Tags.BOAREGARD_SWINELY: "Swinely, Boaregard",
    Tags.LORD_TAFFRAIL: "Taffrail, Lord",
    Tags.LONGHORN_TALLGRASS: "Tallgrass, Longhorn",
    Tags.APPLECHEEKS_TEENGIGGLE: "Teengiggle, Applecheeks",
    Tags.DOCTOR_THINKNOBLE: "Thinknoble, Doctor",
    Tags.TRIGGER_TRUESHOT: "Trueshot, Trigger",
    Tags.WILD_BILL_TRUESHOT: "Trueshot, Wild Bill",
    Tags.LORD_TWEEKSDALE: "Tweeksdale, Lord",
    Tags.MISS_TWIDLEY: "Twidley, Miss",
    Tags.PROFESSOR_UTTERBUNK: "Utterbunk, Professor",
    Tags.MR_VAN_ASTORBILT: "Van Astorbilt, Mr.",
    Tags.MRS_VAN_ASTORBILT: "Van Astorbilt, Mrs.",
    Tags.MRS_VAN_KOW: "Van Kow, Mrs.",
    Tags.MRS_VAN_RICHGILT: "Van Richgilt, Mrs.",
    Tags.MRS_VAN_SNOOTLEY: "Van Snootley, Mrs.",
    Tags.MISS_DE_WAK: "Wak, Miss de",
    Tags.HARVEY_WHOOSIT: "Whoosit, Harvey",
    Tags.MR_WINTERBEARD: "Winterbeard, Mr.",
    Tags.YOGI_WISENIK: "Wisenik, Yogi",
    Tags.DOCTOR_YARDBIRD: "Yardbird, Doctor",
    Tags.COLONEL_RAWCUSS_YELLOWPRESS: "Yellowpress, Colonel Rawcuss",
}

# The tags the index heads otherwise than by their names.
TAG_INDEX_HEADINGS: dict[Tags, str] = {
    **PEOPLE_BY_SURNAME,
    # Firsts, under their subjects.
    Tags.FIRST_BEAGLE_BOYS: "Beagle Boys: first appearance",
    Tags.FIRST_BOLIVAR: "Bolivar: first appearance",
    Tags.FIRST_CAR_313: "313: first appearance",
    Tags.FIRST_DAISY: "Daisy Duck: first appearance",
    Tags.FIRST_DUCKBURG: "Duckburg: first mention",
    Tags.FIRST_FLINTHEART: "Glomgold, Flintheart: first appearance",
    Tags.FIRST_GARE_INK: "Garé: first inked story",
    Tags.FIRST_GLADSTONE: "Gladstone Gander: first appearance",
    Tags.FIRST_GYRO_NOT_IN_GG: "Gyro Gearloose: first appearance",
    Tags.FIRST_HERBERT: "Herbert: first appearance",
    Tags.FIRST_LITTLE_HELPER: "Little Helper: first appearance",
    Tags.FIRST_MAGICA: "Magica De Spell: first appearance",
    Tags.FIRST_MONEY_BIN: "Money Bin: first appearance",
    Tags.FIRST_MONEY_SWIM: "Uncle Scrooge: first money swim",
    Tags.FIRST_NEIGHBOR_JONES: "Jones, Mr.: first appearance",
    Tags.FIRST_NUMBER_ONE_DIME: "number one dime: first appearance",
    Tags.FIRST_PIG_VILLAIN: "pig villains: first",
    Tags.FIRST_REAL_NEIGHBOR_JONES: "Neighbor Jones: first real appearance",
    Tags.FIRST_UNCLE_SCROOGE: "Uncle Scrooge: first appearance",
    Tags.FIRST_WORRY_ROOM: "worry room: first appearance",
    # Wording.
    Tags.WIKI_NOTABLE_STORIES: "notable stories (wiki)",
    Tags.SCROOGE_NOT_IN_US: "Uncle Scrooge: outside the Uncle Scrooge series",
    Tags.GYRO_IN_GG: "Gyro Gearloose: in his own series",
    Tags.GYRO_NOT_IN_GG: "Gyro Gearloose: outside his own series",
}

# The headings the index shows with Kivy markup; each reads as its plain heading.
# Mr. Jones first appeared earlier, but only became Neighbor Jones in "Good Neighbors".
TAG_INDEX_HEADING_MARKUP: dict[Tags, str] = {
    Tags.FIRST_REAL_NEIGHBOR_JONES: "Neighbor Jones: first [i]real[/i] appearance",
}

# The tag groups the index heads otherwise than by their names.
TAG_GROUP_INDEX_HEADINGS: dict[TagGroups, str] = {
    TagGroups.ONE_OFF_CHARACTERS: "one-off characters",
    TagGroups.OTHER_PLACES: "other places",
    TagGroups.PIG_VILLAINS: "pig villains",
    TagGroups.PRIMARY_CHARACTERS: "primary characters",
    TagGroups.SECONDARY_CHARACTERS: "secondary characters",
}

# A reader's other names for a tag, each listed as "<name>. See <the tag's heading>".
# Not a name that would sit beside its entry ("Bombie", "Utopia"), nor a first name a
# reader would not look up alone ("Argus"); the search knows those (BARKS_TAG_ALIASES).
# The names of the people filed by surname are added to those listed here.
SEE_REFERENCES: dict[str, Tags] = {
    "Bill Hiccup": Tags.WILD_BILL_HICCUP,
    "car 313": Tags.CAR_313,
    "De Spell": Tags.MAGICA_DE_SPELL,
    "driving car": Tags.HDL_DRIVING_CAR,
    "Gearloose": Tags.GYRO_GEARLOOSE,
    "Helper": Tags.LITTLE_HELPER,
    "Jones": Tags.NEIGHBOR_JONES,
    "Jonesie": Tags.NEIGHBOR_JONES,
    "Mount Demon Tooth": Tags.OLD_DEMON_TOOTH,
    "Pete": Tags.BLACK_PETE,
    "Scrooge": Tags.SCROOGE_NOT_IN_US,
    "Snozzie": Tags.GENERAL_SNOZZIE,
    "South Pole": Tags.ANTARCTICA,
    "Woodchucks": Tags.JUNIOR_WOODCHUCKS,
    "Zombie": Tags.BOMBIE_THE_ZOMBIE,
    **{tag.value: tag for tag in PEOPLE_BY_SURNAME},
}


def tag_heading(tag: Tags) -> str:
    """Return the Main Index heading for `tag`.

    Args:
        tag: The tag.

    Returns:
        Its heading in `TAG_INDEX_HEADINGS`, else its name without a leading "The".

    """
    return TAG_INDEX_HEADINGS.get(tag) or _without_leading_article(tag.value)


def tag_heading_markup(tag: Tags) -> str:
    """Return the Main Index heading for `tag` as Kivy markup.

    Args:
        tag: The tag.

    Returns:
        Its markup in `TAG_INDEX_HEADING_MARKUP`, else its heading, escaped.

    """
    return TAG_INDEX_HEADING_MARKUP.get(tag) or escape_markup(tag_heading(tag))


def tag_group_heading(tag_group: TagGroups) -> str:
    """Return the Main Index heading for `tag_group`.

    Args:
        tag_group: The tag group.

    Returns:
        Its heading in `TAG_GROUP_INDEX_HEADINGS`, else its name.

    """
    return TAG_GROUP_INDEX_HEADINGS.get(tag_group) or tag_group.value


def index_sort_key(text: str) -> str:
    """Return the key an index entry sorts by: word by word, ignoring case and punctuation.

    Args:
        text: The entry as the index shows it.

    Returns:
        The text lower-cased and without accents, with only its letters, digits and
        spaces: "Garé" sorts with "Gare", not after "Garfield".

    """
    return "".join(c for c in without_accents(text).lower() if c.isalnum() or c == " ")


def without_accents(text: str) -> str:
    """Return `text` with the accents taken off its letters: "Éclair" is "Eclair".

    Args:
        text: Any text.

    Returns:
        The text with each letter's combining marks dropped. A letter that has no
        unaccented form (such as "Ø" or "ß") is kept as it is.

    """
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _without_leading_article(text: str) -> str:
    return text.removeprefix("The ")

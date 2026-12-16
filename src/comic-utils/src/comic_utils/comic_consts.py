from __future__ import annotations

import zipfile
from pathlib import Path

PanelPath = Path | zipfile.Path

ZIP_FILE_EXT = ".zip"
CBZ_FILE_EXT = ".cbz"
JPG_FILE_EXT = ".jpg"
PNG_FILE_EXT = ".png"
SVG_FILE_EXT = ".svg"
JSON_FILE_EXT = ".json"
TEXT_FILE_EXT = ".txt"

# Hand-made panel bounds fixes live in the "bounded" fixes dir as "NNN.jpg" plus these variants.
OVERALL_BOUNDS_ONLY_SUFFIX = "-overall-bounds-only"
PANEL_ORDER_SUFFIX = "-panel-order"
OUTLINES_SUFFIX = "-outlines"

JAN = 1
FEB = 2
MAR = 3
APR = 4
MAY = 5
JUN = 6
JUL = 7
AUG = 8
SEP = 9
OCT = 10
NOV = 11
DEC = 12

MONTH_AS_SHORT_STR: dict[int, str] = {
    JAN: "Jan",
    FEB: "Feb",
    MAR: "Mar",
    APR: "Apr",
    MAY: "May",
    JUN: "Jun",
    JUL: "Jul",
    AUG: "Aug",
    SEP: "Sep",
    OCT: "Oct",
    NOV: "Nov",
    DEC: "Dec",
}

MONTH_AS_LONG_STR: dict[int, str] = {
    JAN: "January",
    FEB: "February",
    MAR: "March",
    APR: "April",
    MAY: "May",
    JUN: "June",
    JUL: "July",
    AUG: "August",
    SEP: "September",
    OCT: "October",
    NOV: "November",
    DEC: "December",
}

ROMAN_NUMERALS = {
    1: "i",
    2: "ii",
    3: "iii",
    4: "iv",
    5: "v",
    6: "vi",
    7: "vii",
    8: "viii",
    9: "ix",
    10: "x",
}

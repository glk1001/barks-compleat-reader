"""add_tags.py: the enum names it makes, and the module it writes them to."""

from __future__ import annotations

import pytest
from add_tags import BARKS_TAGS_ENUMS_FILE, tag_term_to_enum_name


@pytest.mark.parametrize(
    ("term", "name"),
    [
        ("Mr. McChain", "MR_MCCHAIN"),
        ("P.J. McBrine", "PJ_MCBRINE"),
        ("Goldie O'Gilt", "GOLDIE_OGILT"),
        ("Butch (Pool Sharks)", "BUTCH_POOL_SHARKS"),
        ("Pablo Mañana", "PABLO_MANANA"),
    ],
)
def test_a_term_s_enum_name(term: str, name: str) -> None:
    assert tag_term_to_enum_name(term) == name


def test_the_tags_enum_is_where_it_adds_its_members() -> None:
    assert "class Tags(Enum):" in BARKS_TAGS_ENUMS_FILE.read_text()

"""Tests for the filling in of the walls' review pages."""

from __future__ import annotations

import json

from wall_review_page import fill_review_page


def test_the_data_is_put_in_its_script_element_and_cannot_end_it() -> None:
    data = {"word": "CRASH", "from": "</script><b>"}

    page = fill_review_page("<!-- WALL_DATA --><script>WALL_DATA</script>", data)

    before, inside = page.removesuffix("</script>").split("<script>")
    assert before == "<!-- WALL_DATA -->"  # what is said of it is let be
    assert "</" not in inside
    assert json.loads(inside) == data

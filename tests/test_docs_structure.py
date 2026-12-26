#!/usr/bin/env python3
"""The short pages stay short (owner's rules: the README must not grow, 2026-11-11;
docs/performance.md is short on purpose, 2026-11-16). Plan
AI_tools/261201_Fable_plan_docs-architecture.md, section 12.

A guide (docs/guide_*.md) not written yet is simply not there to measure.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent

LIMITS = [("README.md", 270), ("docs/performance.md", 240)]
GUIDE_LIMIT = 300


def _lines(path):
    return len(path.read_text(encoding="utf-8").splitlines())


@pytest.mark.parametrize("doc,limit", LIMITS, ids=[d for d, _ in LIMITS])
def test_short_pages_stay_short(doc, limit):
    n = _lines(REPO / doc)
    assert n <= limit, f"{doc} has {n} lines; at most {limit} (move the detail to a page of docs/)"


def test_the_readme_has_one_whats_new():
    heads = [l for l in (REPO / "README.md").read_text(encoding="utf-8").splitlines()
             if re.match(r"^#{1,6}\s.*what'?s new", l, re.IGNORECASE)]
    assert len(heads) == 1, ("README.md keeps the What's new of the current release only "
                             f"(docs/whats_new.md has the others); found {heads}")


def test_guides_stay_short():
    long_ = {p.name: _lines(p) for p in sorted((REPO / "docs").glob("guide_*.md"))}
    long_ = {k: v for k, v in long_.items() if v > GUIDE_LIMIT}
    assert not long_, f"guides over {GUIDE_LIMIT} lines: {long_}"


def test_every_page_is_in_one_of_the_two_tables():
    root = Path(__file__).resolve().parents[1]
    main = (root / "README.md").read_text(encoding="utf-8").split("## Documentation\n")[1]
    scripts = (root / "docs" / "python.md").read_text(encoding="utf-8").split("## Documentation\n")[1]
    rows = [[x for x in part.splitlines() if x.startswith("| ")] for part in (main, scripts)]
    for p in (root / "docs").glob("*.md"):
        if p.name in ("README.md", "python.md", "performance_details.md"):      # the last: from the top of performance.md
            continue
        found = [any(f"({pre}{p.name})" in x for x in r) for pre, r in zip(("docs/", ""), rows)]
        assert sum(found) == 1, (p.name, found)
    assert "docs/python.md#documentation" in main and "../README.md#documentation" in scripts


def test_on_this_page_names_every_part_in_order():
    seen = 0
    for p in (Path(__file__).resolve().parents[1] / "docs").glob("*.md"):
        text = p.read_text(encoding="utf-8")
        line = [x for x in text.splitlines() if x.startswith("**On this page:**")]
        if not line:
            continue
        seen += 1
        bare = re.sub(r"^ *```.*?^ *```", "", text, flags=re.DOTALL | re.MULTILINE)
        parts = [re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in re.findall(r"^## (.+)$", bare, re.MULTILINE)]
        assert re.findall(r"\]\(#([^)]+)\)", line[0]) == parts, p.name
    assert seen >= 16


WINDOW_PAGES = ["window.md", "window_compare.md", "window_convert.md", "window_sync.md",
                "window_lists.md", "window_free_space.md"]


def _what_is_read(text):
    """Without comments, code, and the addresses of links."""
    return re.sub(r"```.*?```|<!--.*?-->|`[^`\n]*`|\]\([^)]*\)", "", text, flags=re.DOTALL)


def test_the_pages_of_the_window_say_jxl_photo():
    """People read "JXL Photo" there; "jxl-photo" is a file, a folder, a command
    or an address (the owner, 2026-12-24)."""
    root = Path(__file__).resolve().parents[1]
    assert (root / "README.md").read_text(encoding="utf-8").startswith("# JXL Photo\n")
    for name in WINDOW_PAGES:
        text = (root / "docs" / name).read_text(encoding="utf-8")
        assert "jxl-photo" not in _what_is_read(text), name
        assert len(text.splitlines()) <= 150, name

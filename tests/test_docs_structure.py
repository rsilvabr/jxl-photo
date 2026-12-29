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


def test_every_page_is_in_one_of_the_three_tables():
    """The window's pages in the README's table, the scripts' in python.md's, how it
    works inside and the history in the map of the folder, docs/README.md."""
    root = Path(__file__).resolve().parents[1]
    main = (root / "README.md").read_text(encoding="utf-8").split("## Documentation\n")[1]
    scripts = (root / "docs" / "python.md").read_text(encoding="utf-8").split("## Documentation\n")[1]
    inside = (root / "docs" / "README.md").read_text(encoding="utf-8").split("## You want to know how it works, or what happened\n")[1]
    rows = [[x for x in part.splitlines() if x.startswith("| ")] for part in (main, scripts, inside)]
    for p in (root / "docs").glob("*.md"):
        if p.name in ("README.md", "python.md", "performance_details.md"):      # the last: from the top of performance.md
            continue
        found = [any(f"({pre}{p.name})" in x for x in r) for pre, r in zip(("docs/", "", ""), rows)]
        assert sum(found) == 1, (p.name, found)
    assert "docs/python.md#documentation" in main and "../README.md#documentation" in scripts
    assert len(rows[0]) - 1 <= 8, "the README's table: eight pages at most (the owner, 2026-12-28)"      # one row is its head


# What a new user reads (the owner, 2026-12-28: "um usuario, mesmo avancado, precisa ler
# tudo isso?"). Counted in words: a limit in lines is kept by longer lines.
USER_PAGES = [("README.md", 1800), ("docs/start.md", 800), ("docs/your_originals.md", 1400), ("docs/troubleshooting.md", 1400)]
INSIDE = ("metadata_written.md", "file_sizes.md", "performance.md", "performance_details.md", "design_notes.md",
          "jxl_color_internals.md", "version_history.md", "bug_tracking_since_v1.0.md", "bug_tracking_archive.md",
          "new_features_since_v1.0.md", "prerelease_archive.md", "code_quality_refactoring.md")


@pytest.mark.parametrize("doc,limit", USER_PAGES, ids=[d for d, _ in USER_PAGES])
def test_what_a_new_user_reads_stays_short(doc, limit):
    text = (REPO / doc).read_text(encoding="utf-8")
    assert len(text.split()) <= limit, f"{doc}: at most {limit} words"
    if doc != "README.md":
        long_ = [len(x.split()) for x in text.splitlines() if not x.startswith("|") and len(x.split()) > 120]
        assert not long_, f"{doc}: a paragraph of {long_} words; at most 120"


@pytest.mark.parametrize("doc,limit", [("docs/why_jxl.md", 700), ("docs/distances.md", 620)])
def test_the_pages_about_quality_stay_short(doc, limit):
    """The measurements are in file_sizes.md (the owner, 2026-12-28: "a pessoa so quer ter
    uma ideia do tamanho")."""
    lines = (REPO / doc).read_text(encoding="utf-8").splitlines()
    n = sum(len(x.split()) for x in lines if not re.match(r"<sub>.* ISO \d|▶|\[!\[", x))   # the camera's data, a picture and its links are not read
    assert n <= limit, f"{doc} has {n} words; at most {limit}"


def test_the_pictures_of_the_distances():
    """WebP without loss (a lossy picture would show its own faults), below 1 MB, 1376 wide (the
    bars of the sky 900: made narrower by GitHub, the JPEG's blocks would be lost); each leads
    to its animation, which is not shown in the page."""
    text = (REPO / "docs/distances.md").read_text(encoding="utf-8")
    shown = re.findall(r"^\[!\[[^\]]+\]\(images/(distances_\w+)\.webp\)\]\(images/(\w+)\.webp\)$", text, re.MULTILINE)
    assert text.count("distances_summary.webp") == 2 and len((REPO / "docs/images/distances_summary.webp").read_bytes()) < 1_500_000      # the whole page in one picture (the owner, 2026-12-29)
    assert text.count("distances_levels.webp") == 2 and len((REPO / "docs/images/distances_levels.webp").read_bytes()) < 2_000_000
    shown = [x for x in shown if x[0] not in ("distances_summary", "distances_levels")]
    assert len(shown) == 7 == text.count("![") - 2 == text.count("<details>") and all(moving == still.replace("_bars", "") + "_moving" for still, moving in shown)
    raw = (REPO / "docs/images/one_photo_stops.webp").read_bytes()      # the README's: the best lossy file of each kind
    assert raw[8:16] == b"WEBPVP8L" and len(raw) < 1_200_000 and (REPO / "README.md").read_text(encoding="utf-8").count("one_photo_stops.webp") == 2
    for still, moving in shown:
        assert f"](images/{moving}.webp)**" in text, still
        assert still.endswith("_bars") or f"](images/{still}.webp)</sub>" in text, still
        raw = (REPO / "docs/images" / f"{still}.webp").read_bytes()
        assert raw[:4] == b"RIFF" and raw[8:16] == b"WEBPVP8L", still
        assert (int.from_bytes(raw[21:23], "little") & 0x3FFF) + 1 == (900 if still.endswith("_bars") else 1376), still
        assert len(raw) < 1_000_000, still
        raw = (REPO / "docs/images" / f"{moving}.webp").read_bytes()
        assert b"ANIM" in raw[:64] and b"VP8 " not in raw[:200] and len(raw) < 3_000_000, moving


def test_the_page_for_everybody_stays_short():
    """What to export and which distance, for people who read nothing else (the owner,
    2026-12-28): the answer first, no word of the scripts."""
    text = (REPO / "docs/two_choices.md").read_text(encoding="utf-8")
    n = len(re.sub(r"!\[[^\]]*\]", "", text).split())
    assert n <= 400, f"docs/two_choices.md has {n} words without the alt texts; at most 400"
    assert text.index("The short answer") < text.index("## 1.") < text.index("## 2.")
    for word in ("--", "cjxl", "ICC", ".py", "SSIMULACRA", " mode"):
        assert word not in re.sub(r"\|[-|]+\|", "", text), word


@pytest.mark.parametrize("doc", [d for d, _ in USER_PAGES] + ["docs/two_choices.md"])
def test_what_a_new_user_reads_leads_to_no_page_about_the_inside(doc):
    """But in a line that says for whom: "for the curious"."""
    for line in (REPO / doc).read_text(encoding="utf-8").splitlines():
        if "curious" in line:
            continue
        assert not [n for n in INSIDE if f"{n})" in line or f"{n}#" in line], line[:120]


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

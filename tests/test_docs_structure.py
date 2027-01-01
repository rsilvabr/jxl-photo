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


BACK = "← [JXL Photo]("      # the line that leads back, at the head and the end of a page: nobody has to read it


def _lines(path):
    """How long a page is: its lines, without the lines that lead back and the empty line each of them brings."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return len(lines) - 2 * sum(x.startswith(BACK) for x in lines)


def _read(path):
    """A page's text without its two lines that lead back."""
    return "\n".join(x for x in path.read_text(encoding="utf-8").splitlines() if not x.startswith(BACK))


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


# Two pages that moved to docs/developers/ on 2027-01-01: other repositories link to their old addresses.
LEAD_ON = ("version_history.md", "bug_tracking_since_v1.0.md")


def test_every_page_is_in_one_of_the_three_tables():
    """The window's pages in the README's table, the scripts' in python.md's, how it
    works inside in the map of the folder, docs/README.md; the developers' in their own index."""
    root = Path(__file__).resolve().parents[1]
    main = (root / "README.md").read_text(encoding="utf-8").split("## Documentation\n")[1]
    scripts = (root / "docs" / "python.md").read_text(encoding="utf-8").split("## Documentation\n")[1]
    inside = (root / "docs" / "README.md").read_text(encoding="utf-8").split("## You want to know how it works, or what happened\n")[1]
    rows = [[x for x in part.splitlines() if x.startswith("| ")] for part in (main, scripts, inside)]
    for p in (root / "docs").glob("*.md"):
        if p.name in ("README.md", "python.md", *LEAD_ON):
            continue
        if p.name.endswith(tuple(f".{lang}.md" for lang, _ in OTHER_LANGUAGES)):      # from the head of its English page
            continue
        found = [any(f"({pre}{p.name})" in x for x in r) for pre, r in zip(("docs/", "", ""), rows)]
        assert sum(found) == 1, (p.name, found)
    assert "docs/python.md#documentation" in main and "../README.md#documentation" in scripts
    assert "(developers/README.md)" in inside
    assert len(rows[0]) - 1 <= 8, "the README's table: eight pages at most (the owner, 2026-12-28)"      # one row is its head



def _back(path):
    """The line that leads back from this page: the README of its language, the map, and the page it hangs under."""
    name, deep = path.name, path.parent.name == "developers"
    if deep:
        return BACK + "../../README.md) · [All pages](../README.md)" + ("" if name == "README.md" else " · [For developers](README.md)")
    if name == "README.md":
        return BACK + "../README.md)"
    for lang, words in (("pt-BR", "Todas as páginas (em inglês)"), ("ja", "全ページ一覧 (英語)")):
        if name.endswith(f".{lang}.md"):
            return BACK + f"../README.{lang}.md) · [{words}](README.md)"
    text = path.read_text(encoding="utf-8")
    under = (" · [The window](window.md)" if re.fullmatch(r"window_\w+\.md", name) else
             " · [Menu and scripts](python.md)" if re.match(r"\*(This page is about|A page for looking something up, written for) the menu and the scripts", text.splitlines()[4]) or name == "modes.md" else "")
    return BACK + "../README.md) · [All pages](README.md)" + under


def test_every_page_leads_back():
    """On a phone GitHub's own "back" leads to the start of the repository (the owner, 2027-01-01: "senti
    falta no mobile"). So every page names the way back itself, right under its title (under the line of
    the languages, where it has one) and again as its last line. The short pages at old addresses only lead on."""
    pages = [p for p in (REPO / "docs").glob("*.md") if p.name not in LEAD_ON] + list((REPO / "docs/developers").glob("*.md"))
    assert len(pages) > 50
    for p in pages:
        lines = p.read_text(encoding="utf-8").splitlines()
        want, rel = _back(p), p.relative_to(REPO).as_posix()
        at = 4 if re.match(r"(\*\*English\*\*|\[English\]\()", lines[2]) else 2
        assert lines[0].startswith("# ") and lines[at] == want, f"{rel}: line {at + 1} should be {want}"
        assert lines[-1] == want and lines[-2] == "", f"{rel}: the last line should be {want}"
        assert sum(x.startswith("←") for x in lines) == 2, f"{rel}: the line that leads back stands twice, no more"
        for target in re.findall(r"\]\(([^)]+)\)", want):
            assert (p.parent / target).is_file(), f"{rel}: {target} is not there"


@pytest.mark.parametrize("name", LEAD_ON)
def test_the_short_page_at_an_old_address_leads_on(name):
    """It says where its page is now, and nothing else: no other page leads to it."""
    docs = REPO / "docs"
    text = (docs / name).read_text(encoding="utf-8")
    assert f"(developers/{name})" in text and (docs / "developers" / name).is_file()
    assert len(text.split()) <= 40 and not re.search(r"^\||^## ", text, re.MULTILINE), "the page itself is in docs/developers/"
    others = [REPO / "AGENTS.md", *REPO.glob("README*.md"), *docs.glob("*.md")]
    assert not [p.name for p in others if re.search(rf"\]\((docs/)?{re.escape(name)}[#)]", p.read_text(encoding="utf-8"))]
    assert not [p.name for p in (docs / "developers").glob("*.md") if f"](../{name}" in p.read_text(encoding="utf-8")]


def test_every_page_of_the_developers_folder_is_in_its_index():
    """docs/developers/README.md names each page of its folder once, in a table; the README and
    the map of the folder above lead to it (the owner, 2027-01-01: what only helps whoever changes
    the program lies apart)."""
    folder = REPO / "docs" / "developers"
    rows = [x for x in (folder / "README.md").read_text(encoding="utf-8").splitlines() if x.startswith("| ")]
    pages = [p.name for p in folder.glob("*.md") if p.name != "README.md"]
    assert len(pages) >= 7
    for name in pages:
        assert sum(x.count(f"({name})") for x in rows) == 1, name
    for doc in ("README.md", "README.pt-BR.md", "README.ja.md"):
        assert "(docs/developers/README.md)" in (REPO / doc).read_text(encoding="utf-8"), doc


# What a new user reads (the owner, 2026-12-28: "um usuario, mesmo avancado, precisa ler
# tudo isso?"). Counted in words: a limit in lines is kept by longer lines.
USER_PAGES = [("README.md", 1800), ("docs/start.md", 800), ("docs/your_originals.md", 1400), ("docs/troubleshooting.md", 1400)]
INSIDE = ("metadata_written.md", "file_sizes.md", "performance.md", "performance_details.md", "design_notes.md",
          "jxl_color_internals.md", "version_history.md", "bug_tracking_since_v1.0.md", "bug_tracking_archive.md",
          "new_features_since_v1.0.md", "prerelease_archive.md", "code_quality_refactoring.md")


@pytest.mark.parametrize("doc,limit", USER_PAGES, ids=[d for d, _ in USER_PAGES])
def test_what_a_new_user_reads_stays_short(doc, limit):
    text = _read(REPO / doc)
    assert len(text.split()) <= limit, f"{doc}: at most {limit} words"
    if doc != "README.md":
        long_ = [len(x.split()) for x in text.splitlines() if not x.startswith("|") and len(x.split()) > 120]
        assert not long_, f"{doc}: a paragraph of {long_} words; at most 120"


@pytest.mark.parametrize("doc,limit", [("docs/why_jxl.md", 700), ("docs/distances.md", 820)])
def test_the_pages_about_quality_stay_short(doc, limit):
    """The measurements are in file_sizes.md (the owner, 2026-12-28: "a pessoa so quer ter
    uma ideia do tamanho")."""
    lines = _read(REPO / doc).splitlines()
    n = sum(len(x.split()) for x in lines if not re.match(r"<sub>.* ISO \d|▶|\[!\[|\*\*English\*\* · \[", x))   # the camera's data, a picture and its links, the line of the languages are not read
    assert n <= limit, f"{doc} has {n} words; at most {limit}"


OTHER_LANGUAGES = [("pt-BR", "_pt"), ("ja", "_ja")]      # how a page in that language ends, and its stills


def _line_of_languages(page, me=None):
    """The line at the head of a page that is there in three languages: its own name bold, the
    two others as links."""
    names = {None: ("English", f"{page}.md"), "pt-BR": ("Português", f"{page}.pt-BR.md"), "ja": ("日本語", f"{page}.ja.md")}
    return " · ".join(f"**{word}**" if key == me else f"[{word}]({file})" for key, (word, file) in names.items())


def _still(name):
    """A still of the distances, in any language: WebP without loss, as wide as the page shows
    it, below the limit of its kind."""
    kind = re.sub(r"_(pt|ja)$", "", name)
    raw = (REPO / "docs/images" / f"{name}.webp").read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:16] == b"WEBPVP8L", name
    assert (int.from_bytes(raw[21:23], "little") & 0x3FFF) + 1 == (900 if kind.endswith("_bars") else 1376), name
    assert len(raw) < {"distances_summary": 1_500_000, "distances_levels": 2_000_000}.get(kind, 1_000_000), name


def test_the_pictures_of_the_distances():
    """WebP without loss (a lossy picture would show its own faults), below 1 MB, 1376 wide (the
    bars of the sky 900: made narrower by GitHub, the JPEG's blocks would be lost); each leads
    to its animation, which is not shown in the page."""
    text = (REPO / "docs/distances.md").read_text(encoding="utf-8")
    shown = re.findall(r"^\[!\[[^\]]+\]\(images/(distances_\w+)\.webp\)\]\(images/(\w+)\.webp\)$", text, re.MULTILINE)
    assert text.count("distances_summary.webp") == 2 and _still("distances_summary") is None      # the whole page in one picture (the owner, 2026-12-29)
    assert text.count("distances_levels.webp") == 2 and _still("distances_levels") is None
    shown = [x for x in shown if x[0] not in ("distances_summary", "distances_levels")]
    assert len(shown) == 7 == text.count("![") - 2 == text.count("<details>") and all(moving == still.replace("_bars", "") + "_moving" for still, moving in shown)
    raw = (REPO / "docs/images/one_photo_stops.webp").read_bytes()      # the README's: the best lossy file of each kind
    assert raw[8:16] == b"WEBPVP8L" and len(raw) < 1_200_000 and (REPO / "README.md").read_text(encoding="utf-8").count("one_photo_stops.webp") == 2
    for still, moving in shown:
        assert f"](images/{moving}.webp)**" in text, still
        assert still.endswith("_bars") or f"](images/{still}.webp)</sub>" in text, still
        _still(still)
        raw = (REPO / "docs/images" / f"{moving}.webp").read_bytes()
        assert b"ANIM" in raw[:64] and b"VP8 " not in raw[:200] and len(raw) < 3_000_000, moving


def _distances(lang=None):
    """What the pages of the distances share, whatever their language."""
    text = (REPO / "docs" / ("distances.md" if lang is None else f"distances.{lang}.md")).read_text(encoding="utf-8")
    number = r"\d+(?:[.,]\d+)?"      # 0.1, and 0,1 in Portuguese
    return {
        "head": text.splitlines()[2],
        "table": [[n.replace(",", ".") for n in re.findall(number, row)] for row in text.splitlines() if row.startswith("|")][2:],      # without its head and the rule
        "photos": re.findall(r"^<summary><b>(?:\+(\d) )?.*“(.+)”</b></summary>$", text, re.MULTILINE),      # the stops, and the photo's name, which stays English
        "camera": re.findall(r"^<sub>(.+ ISO \d+)", text, re.MULTILINE),
        "pictures": re.findall(r"^\[!\[[^\]]+\]\(images/(\w+)\.webp\)\]\(images/(\w+)\.webp\)$", text, re.MULTILINE),
        "animations": [(name, size.replace(",", ".")) for name, size in
                       re.findall(rf"^▶ \*\*\[[^\]]+\]\(images/(\w+)\.webp\)\*\* \(.*?({number}) MB\)", text, re.MULTILINE)],
        "stills": re.findall(r"<sub>\[[^\]]+\]\(images/(\w+)\.webp\)</sub>$", text, re.MULTILINE),
    }


@pytest.mark.parametrize("lang,ending", OTHER_LANGUAGES, ids=[lang for lang, _ in OTHER_LANGUAGES])
def test_the_distances_in_another_language_show_the_same(lang, ending):
    """The page is written anew in each language, not translated (the owner, 2026-12-31): its
    sentences and their order are free. The numbers of the table, the photos, the pictures and
    the animations are the English page's, in its order. A still has the words of its language
    (the same format and limits); the animations are shared."""
    en, page = _distances(), _distances(lang)
    assert len(en["table"]) == 7 and page["table"] == en["table"]
    assert len(en["photos"]) == 7 and page["photos"] == en["photos"] and page["camera"] == en["camera"]
    assert len(en["animations"]) == 7 and page["animations"] == en["animations"]
    own = lambda name: name if name.endswith("_moving") else name + ending
    assert len(en["pictures"]) == 9 and page["pictures"] == [(own(shown), own(leads_to)) for shown, leads_to in en["pictures"]]
    assert len(en["stills"]) == 6 and page["stills"] == [own(name) for name in en["stills"]]
    for shown, leads_to in page["pictures"]:
        _still(shown)
        assert (REPO / "docs/images" / f"{leads_to}.webp").is_file(), leads_to
    # every page names the others at its head, and the README of a language leads to its own page
    assert en["head"] == _line_of_languages("distances") and page["head"] == _line_of_languages("distances", lang)
    readme = (REPO / f"README.{lang}.md").read_text(encoding="utf-8")
    assert f"(docs/distances.{lang}.md)" in readme and "(docs/distances.md)" not in readme


def test_the_page_for_everybody_stays_short():
    """What to export and which distance, for people who read nothing else (the owner,
    2026-12-28): the answer first, no word of the scripts. Which ProPhoto stands here too, where
    the picture makes one want it (the owner, 2026-12-30)."""
    text = _read(REPO / "docs/two_choices.md")
    n = len(re.sub(r"!\[[^\]]*\]|^\*\*English\*\* · .*$", "", text, flags=re.MULTILINE).split())
    assert n <= 510, f"docs/two_choices.md has {n} words without the alt texts and the line of the languages; at most 510"
    assert text.index("The short answer") < text.index("## 1.") < text.index("## 2.")
    for word in ("--", "cjxl", "ICC", ".py", "SSIMULACRA", " mode"):
        assert word not in re.sub(r"\|[-|]+\|", "", text), word


def _two_choices(lang=None):
    """What the pages of the two choices share, whatever their language."""
    text = (REPO / "docs" / ("two_choices.md" if lang is None else f"two_choices.{lang}.md")).read_text(encoding="utf-8")
    rows = [[cell.strip() for cell in row.strip("|").split("|")] for row in text.splitlines() if row.startswith("|")][2:]      # without the head and the rule
    written_out = {"two thirds": "2/3", "a ninth": "1/9", "dois terços": "2/3", "um nono": "1/9"}

    def shares(cell):      # "a ninth to a 15th", "de um nono a 1/15", "1/9〜1/15": the same shares of the TIFF
        for words, share in written_out.items():
            cell = cell.replace(words, share)
        return re.findall(r"\d+/\d+", re.sub(r"(\d+)th", r"1/\1", cell))

    return {
        "text": text,
        "head": text.splitlines()[2],
        "table": [(re.findall(r"\d+(?:\.\d+)?", row[0].replace(",", ".")), shares(row[-1])) for row in rows],
        "pictures": re.findall(r"!\[[^\]]+\]\(images/([\w.]+)\)", text),
        "outside": re.findall(r"\]\((https?://[^)\s]+)\)", text),
    }


def _kind_and_size(raw):
    """What a picture's bytes are: a WebP without loss or a JPEG, and how wide and high."""
    if raw[:4] == b"RIFF" and raw[8:16] == b"WEBPVP8L":
        bits = int.from_bytes(raw[21:25], "little")
        return "webp without loss", (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    assert raw[:2] == b"\xff\xd8", "neither a WebP without loss nor a JPEG"
    at = 2
    while raw[at + 1] not in (0xC0, 0xC1, 0xC2):      # on to the head of the frame
        at += 2 + int.from_bytes(raw[at + 2:at + 4], "big")
    return f"jpeg, frame {raw[at + 1]:02x}", int.from_bytes(raw[at + 7:at + 9], "big"), int.from_bytes(raw[at + 5:at + 7], "big")


@pytest.mark.parametrize("lang,ending", OTHER_LANGUAGES, ids=[lang for lang, _ in OTHER_LANGUAGES])
def test_the_two_choices_in_another_language_show_the_same(lang, ending):
    """Written anew like the distances, with the room it takes to say why (the owner,
    2026-12-31: these two pages hold what is technical and not intuitive; the film scans
    joined them on 2027-01-01, no other page is put into other languages). The table, the
    pictures and the links to other sites are the English page's. A picture has the words of
    its language and is of the same kind and size; "which ProPhoto" can be linked to in all
    three; the distances are those of the language."""
    en, page = _two_choices(), _two_choices(lang)
    assert len(en["table"]) == 3 and all(distances and shares for distances, shares in en["table"]) and page["table"] == en["table"]
    assert len(en["outside"]) == 2 and page["outside"] == en["outside"]
    own = lambda name: name.replace(".", ending + ".")
    assert len(en["pictures"]) == 3 and page["pictures"] == [own(name) for name in en["pictures"]]
    for mine, theirs in zip(page["pictures"], en["pictures"]):
        a, b = ((REPO / "docs/images" / name).read_bytes() for name in (mine, theirs))
        assert _kind_and_size(a) == _kind_and_size(b) and len(a) < 1.05 * len(b), mine
    for text in (en["text"], page["text"]):
        assert '<a id="which-prophoto"></a>' in text and "](#which-prophoto)" in text
    assert en["text"].count("(distances.md)") == 2 == page["text"].count(f"(distances.{lang}.md)") and "(distances.md)" not in page["text"]
    assert en["head"] == _line_of_languages("two_choices") and page["head"] == _line_of_languages("two_choices", lang)
    # the README and the distances of a language lead to its own page
    for other in (f"README.{lang}.md", f"docs/distances.{lang}.md"):
        text = (REPO / other).read_text(encoding="utf-8")
        assert f"two_choices.{lang}.md)" in text and "two_choices.md)" not in text, other


def _film_scans(lang=None):
    """What the pages of the film scans share, whatever their language."""
    text = (REPO / "docs" / ("film_scans.md" if lang is None else f"film_scans.{lang}.md")).read_text(encoding="utf-8")
    numbers = [[n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", row)] for row in text.splitlines() if row.startswith("|")]
    return {
        "head": text.splitlines()[2],
        "tables": [row for row in numbers if row],      # the heads and the rules have no number
        "pictures": re.findall(r"!\[[^\]]+\]\(images/([\w.]+)\)", text),
        "other pages": sorted(re.findall(r"\]\((\w+\.md#[\w-]+)\)", text)),
        "options": sorted(re.findall(r"`(--[^`]+)`", text)),
    }


@pytest.mark.parametrize("lang,ending", OTHER_LANGUAGES, ids=[lang for lang, _ in OTHER_LANGUAGES])
def test_the_film_scans_in_another_language_show_the_same(lang, ending):
    """Written anew like the two others. The numbers of both tables, the two figures, the
    scripts' options and the links to the pages that are only in English are the English
    page's. A figure has the words of its language and is of the same kind and size."""
    en, page = _film_scans(), _film_scans(lang)
    assert len(en["tables"]) == 6 and page["tables"] == en["tables"]
    assert len(en["other pages"]) == 3 and page["other pages"] == en["other pages"]
    assert len(en["options"]) == 3 and page["options"] == en["options"]
    own = lambda name: name.replace(".", ending + ".")
    assert len(en["pictures"]) == 2 and page["pictures"] == [own(name) for name in en["pictures"]]
    for mine, theirs in zip(page["pictures"], en["pictures"]):
        a, b = ((REPO / "docs/images" / name).read_bytes() for name in (mine, theirs))
        assert _kind_and_size(a) == _kind_and_size(b) and len(a) < 1.05 * len(b), mine
    assert en["head"] == _line_of_languages("film_scans") and page["head"] == _line_of_languages("film_scans", lang)
    # the README and the two other pages of a language lead to its own page
    for other in (f"README.{lang}.md", f"docs/two_choices.{lang}.md", f"docs/distances.{lang}.md"):
        text = (REPO / other).read_text(encoding="utf-8")
        assert f"film_scans.{lang}.md)" in text and "film_scans.md)" not in text, other


@pytest.mark.parametrize("doc", [d for d, _ in USER_PAGES] + ["docs/two_choices.md"])
def test_what_a_new_user_reads_leads_to_no_page_about_the_inside(doc):
    """But in a line that says for whom: "for the curious"."""
    for line in (REPO / doc).read_text(encoding="utf-8").splitlines():
        if "curious" in line:
            continue
        assert not [n for n in INSIDE if f"{n})" in line or f"{n}#" in line], line[:120]


def test_on_this_page_names_every_part_in_order():
    seen = 0
    docs = Path(__file__).resolve().parents[1] / "docs"
    for p in [*docs.glob("*.md"), *(docs / "developers").glob("*.md")]:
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
        assert _lines(root / "docs" / name) <= 150, name

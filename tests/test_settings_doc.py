#!/usr/bin/env python3
"""docs/settings.md and the "Settings" tables of the four script pages agree
with the code (plan AI_tools/261201_Fable_plan_docs-architecture.md, 8.2).

The page is written by hand; tools/settings_doc.py reads what the code says
(every setting of each backend's settings block, its default with no settings
file, overlay / safety / script, the flags of each parser) and these tests
compare. A setting added without its row, a default changed in the script
and not on the page, a setting that moves into or out of the settings file, a
flag that is gone: the suite fails the same day.

docs/settings.md does not exist until the docs rewrite writes it: until then
its test is skipped, and so is a script page whose "## Settings" has no table
yet. The tests on a page made in tmp_path always run: they prove the check
catches what it is there to catch.
"""

import ast
import importlib.util
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def _load_tool():
    name = "settings_doc_tool"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / "settings_doc.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sd = _load_tool()
BACKENDS = sd.BACKENDS


def test_settings_page_matches_the_code():
    if not sd.SETTINGS_PAGE.exists():
        pytest.skip("docs/settings.md is not written yet (docs rewrite, batch 1)")
    problems = sd.check_settings_page(sd.SETTINGS_PAGE.read_text(encoding="utf-8"))
    assert not problems, ("docs/settings.md differs from the code "
                          "(python tools/settings_doc.py --check):\n" + "\n".join(problems))


@pytest.mark.parametrize("letter,module,page", BACKENDS, ids=[b[1] for b in BACKENDS])
def test_script_page_settings_table_matches_the_code(letter, module, page):
    text = (REPO / page).read_text(encoding="utf-8")
    if not sd.script_page_has_table(text):
        pytest.skip(f"{page} has no table under \"## Settings\" yet (docs rewrite)")
    problems = sd.check_script_page(letter, text, page)
    assert not problems, f"{page} Settings table:\n" + "\n".join(problems)


@pytest.mark.parametrize("letter,module,page", BACKENDS, ids=[b[1] for b in BACKENDS])
def test_every_overlay_setting_is_in_the_settings_block(letter, module, page):
    """The page lists the settings block (up to _SETTINGS_OVERLAY_FILE): a name
    the settings file takes, or never takes, defined anywhere else would be
    left out of the page without a word."""
    f = sd.facts()[letter]
    block = set(f["settings"])
    missing = sorted(set(f["overlay"]) - block)
    assert not missing, f"{module}: in _OVERLAY_SETTINGS, not in the settings block: {missing}"
    tree = ast.parse((REPO / f"{module}.py").read_text(encoding="utf-8"))
    top = {t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign))
           for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
           if isinstance(t, ast.Name)}
    misplaced = sorted(n for n in set(f["safety"]) & top if n not in block)
    assert not misplaced, (f"{module}: a safety setting defined after the settings "
                           f"block: {misplaced}")
    assert {i["where"] for i in f["settings"].values()} <= {"overlay", "safety", "script"}


# --- The check catches what it is there to catch (a page in tmp_path) --------

def _page_from_skeleton(tmp_path):
    """The skeleton is a page the check accepts as it is."""
    page = tmp_path / "settings.md"
    page.write_text(sd.skeleton(), encoding="utf-8")
    return page


def _row_of(text, name, letter):
    for line in text.splitlines():
        cells = sd._split_row(line) if line.startswith("|") else []
        if cells and cells[0] == f"`{name}`" and letter in cells[2].split():
            return line, cells
    raise AssertionError(f"no row for {name} ({letter})")


def _other_value(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + 1
    if isinstance(value, str):
        return value + "_x"
    return "x"


def _a_setting(where):
    f = sd.facts()["E"]["settings"]
    return next(n for n, i in sorted(f.items())
                if i["where"] == where and not isinstance(i["value"], tuple))


def test_the_skeleton_passes_the_check(tmp_path):
    page = _page_from_skeleton(tmp_path)
    assert sd.check_settings_page(page.read_text(encoding="utf-8"), str(page)) == []


def test_a_wrong_default_is_caught(tmp_path):
    page = _page_from_skeleton(tmp_path)
    text = page.read_text(encoding="utf-8")
    name = _a_setting("overlay")
    value = sd.facts()["E"]["settings"][name]["value"]
    line, cells = _row_of(text, name, "E")
    wrong = f"`{sd.fmt(_other_value(value))}`"
    bad = line.replace(f"| {cells[3]} |", f"| {wrong} |", 1)
    assert bad != line
    page.write_text(text.replace(line, bad), encoding="utf-8")
    problems = sd.check_settings_page(page.read_text(encoding="utf-8"), str(page))
    assert any(name in p and "default" in p for p in problems), problems


def test_a_default_in_words_is_caught(tmp_path):
    page = _page_from_skeleton(tmp_path)
    text = page.read_text(encoding="utf-8")
    name = _a_setting("overlay")
    line, cells = _row_of(text, name, "E")
    page.write_text(text.replace(line, line.replace(f"| {cells[3]} |", "| the usual |", 1)),
                    encoding="utf-8")
    problems = sd.check_settings_page(page.read_text(encoding="utf-8"), str(page))
    assert any(name in p and "backticked" in p for p in problems), problems


def test_a_safety_row_not_marked_is_caught(tmp_path):
    page = _page_from_skeleton(tmp_path)
    text = page.read_text(encoding="utf-8")
    name = _a_setting("safety")
    line, _cells = _row_of(text, name, "E")
    page.write_text(text.replace(line, line.replace("**safety**", "overlay", 1)),
                    encoding="utf-8")
    problems = sd.check_settings_page(page.read_text(encoding="utf-8"), str(page))
    assert any(name in p and "`safety`" in p for p in problems), problems


def test_a_missing_overlay_setting_is_caught(tmp_path):
    page = _page_from_skeleton(tmp_path)
    text = page.read_text(encoding="utf-8")
    name = _a_setting("overlay")
    line, _cells = _row_of(text, name, "E")
    page.write_text(text.replace(line + "\n", ""), encoding="utf-8")
    problems = sd.check_settings_page(page.read_text(encoding="utf-8"), str(page))
    assert any(f"no row for {name}" in p for p in problems), problems


def test_an_invented_flag_and_a_missing_flag_are_caught(tmp_path):
    page = _page_from_skeleton(tmp_path)
    text = page.read_text(encoding="utf-8")
    flag = sorted(sd.facts()["D"]["flags"])[0]
    lines = []
    for line in text.splitlines():
        cells = sd._split_row(line) if line.startswith("|") else []
        if len(cells) == 7 and flag in sd._flags_in(cells[1]) and "D" in cells[2].split():
            # the decoder's flag leaves this row; a row left with no script goes
            cells[2] = " ".join(x for x in cells[2].split() if x != "D")
            if not cells[2]:
                continue
            line = "| " + " | ".join(cells) + " |"
        lines.append(line)
    at = next(i for i, l in enumerate(lines) if l.startswith("| — |"))
    lines.insert(at, "| — | `--no-such-flag` | D | off |  | flag |  |")
    page.write_text("\n".join(lines) + "\n", encoding="utf-8")
    problems = sd.check_settings_page(page.read_text(encoding="utf-8"), str(page))
    assert any("--no-such-flag" in p for p in problems), problems
    assert any(f"no row names {flag}" in p for p in problems), problems


def test_a_script_page_table_is_checked(tmp_path):
    f = sd.facts()["E"]["settings"]
    rows = [f"| `{n}` | `{sd.fmt(i['value'])}` | x |" for n, i in sorted(f.items())]
    good = "\n".join(["# Encoder", "", "## Settings", "",
                      "| Setting | Default | What it does |", "|---|---|---|",
                      *rows, "", "## Options", ""])
    assert sd.script_page_has_table(good)
    assert sd.check_script_page("E", good, "page") == []
    name = _a_setting("overlay")
    value = f[name]["value"]
    bad = good.replace(f"| `{name}` | `{sd.fmt(value)}` |",
                       f"| `{name}` | `{sd.fmt(_other_value(value))}` |")
    assert bad != good
    problems = sd.check_script_page("E", bad, "page")
    assert any(name in p and "default" in p for p in problems), problems
    dropped = good.replace(f"| `{name}` | `{sd.fmt(value)}` | x |\n", "")
    assert any(f"no row for {name}" in p for p in sd.check_script_page("E", dropped, "page"))
    assert not sd.script_page_has_table(re.sub(r"(?m)^\|.*\n", "", good))

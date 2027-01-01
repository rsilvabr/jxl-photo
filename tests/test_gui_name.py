"""The program is called "JXL Photo" where people read its name: the title of the window, its words in both
languages, the properties of the two programs, the README of the package. It is "jxl-photo" where the name is a
place or a command: files, folders, addresses, the marks in photos, the scripts with their menu and their logs."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import news, parts, paths, shell, stopping, work  # noqa: E402

OLD, NAME = "jxl-photo", "JXL Photo"
# Words of the window that name a folder, and which: nothing else of them may say it.
PLACES = {"photos.aside": paths.ASIDE, "exp.yes": paths.ASIDE, "ev.older": paths.ASIDE, "work.picked": work.NAME, "go.apart": paths.ASIDE, "go.apart_n": paths.ASIDE, "go.apart_n.one": paths.ASIDE, "today.new_exports": paths.ASIDE, "today.new_exports.one": paths.ASIDE, "today.put_back.look": paths.ASIDE, "today.put_back.look.one": paths.ASIDE, "why.cut_another_file": paths.ASIDE, "why.cut_busy": paths.ASIDE, "why.cut_folder_gone": paths.ASIDE, "why.cut_journal": paths.ASIDE, "why.cut_jpeg_unread": paths.ASIDE, "why.cut_landing": paths.ASIDE, "why.cut_refused": paths.ASIDE}


def test_the_words_of_the_window():
    words = parts.words()
    quoted = lambda folder, s: "“%s”" % folder in s or "「%s」" % folder in s       # (as Japanese quotes)
    said = {k: [s for s in w.values() if re.search(r"jxl[- ]?photo", s, re.I)] for k, w in words.items()}
    for k, all_ in said.items():
        for s in all_:
            rest = s.replace(f"“{PLACES[k]}”", "").replace(f"「{PLACES[k]}」", "") if k in PLACES else s
            assert OLD not in rest and not re.search(r"jxl-?photo", re.sub(r"JXLPHOTO_[A-Z]+", "", rest), re.I), (k, s)      # one spelling, and no other
    for k, folder in PLACES.items():
        assert all(quoted(folder, s) for s in words[k].values()), k
    assert sum(any(NAME in s for s in v) for v in said.values()) > 90                  # it is said, and in both languages alike
    assert [k for k, w in words.items() if (NAME in w["en"]) != (NAME in w["pt"])] == []


def code(file):
    """Without what only a programmer reads."""
    s = file.read_text("utf-8")
    return re.sub(r"<!--.*?-->", "", s, flags=re.S) if file.suffix == ".html" else "\n".join(re.sub(r"(^|\s)//.*", "", x) for x in s.splitlines())


def test_the_pages():
    for f in [*paths.WEB_DIR.rglob("*.html"), *paths.WEB_DIR.glob("*.js")]:
        left = code(f).replace("/chosen in jxl-photo/", "")                            # words of a log line, looked for in it (gui/programs.py: Gone)
        assert OLD not in left, f.name
    page = parts.index()
    assert f"<title>{NAME}</title>" in page and f'<p class="brand">{NAME} <span' in page and f'aria-label="{NAME}"' in page
    assert f'programName = () => ["{NAME}"' in (paths.WEB_DIR / "core.js").read_text("utf-8")


def test_the_title_of_the_window():
    assert shell.title() == f"{NAME} {paths.version()}" and shell.title("44%") == f"44% - {NAME} {paths.version()}"
    assert f'MessageBoxW(None, text, "{NAME}"' in (ROOT / "jxl_photo_gui.pyw").read_text("utf-8")


def test_the_properties_of_the_programs(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "gui" / "package"))
    import build
    monkeypatch.setattr(build, "WORK", tmp_path)
    build.version_info("3.0.0")
    for name, says in ((paths.WINDOW, NAME), (paths.MENU, f"{NAME}, the menu")):
        s = (tmp_path / f"{name}.version.txt").read_text("utf-8")
        assert f"StringStruct('ProductName', '{NAME}')" in s and f"StringStruct('FileDescription', '{says}')" in s and f"StringStruct('OriginalFilename', '{name}.exe')" in s
    assert build.NAME == OLD                                                           # the folder in the zip


def test_the_readme_of_the_package():
    s = (ROOT / "gui" / "package" / "README.txt").read_text("utf-8")
    assert s.startswith(NAME + "\n")
    left = [m[0] for m in re.finditer(r"\S*jxl-photo\S*", s)]
    assert left == ["jxl-photo.exe", r"%LOCALAPPDATA%\jxl-photo-gui", r"%LOCALAPPDATA%\jxl-photo\Logs", "jxl-photo", "jxl-photo-2.31.2-exe1-x64,"]
    assert "copy what is IN the new folder jxl-photo over" in s


def test_what_is_a_place_or_a_command_stays():
    assert (paths.WINDOW, paths.MENU) == ("jxl-photo", "jxl-photo-cui")
    assert (paths.ASIDE, work.NAME, work.MARK) == ("jxl-photo set aside", "jxl-photo temporary files", "made by jxl-photo.txt")
    assert work.FIRST.startswith("jxl-photo made this folder") and shell.APP_ID == "rsilvabr.jxl-photo.window"
    assert "/jxl-photo/releases/" in news.HOME and "/jxl-photo/releases" in news.LIST
    s = stopping.Stop()
    s.close()
    assert s.name.startswith("Local\\jxl-photo-stop-")
    if not os.environ.get("JXLGUI_DATA"):
        assert paths.data_dir().name == "jxl-photo-gui"
    # The scripts, their menu, their logs and what they write into photos know the one name only.
    for f in ROOT.glob("jxl_*.py"):
        assert NAME not in f.read_text("utf-8"), f.name
    assert json.dumps(paths.menu_command()).count(NAME) == 0

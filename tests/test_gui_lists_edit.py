"""Folder lists that are there: opened, changed, made into another one (gui/lists.py, L2b), state by state.

  state                                                  what happens                                           test
  a list of the user's own is opened                     only shown; nothing walks over a disk; Sync's counts   test_opened_only_shown
  a line of it, looked at                                is planned with every cell it has                      test_a_line_with_columns_the_page_does_not_know
  changed without a yes                                  refused, by the window and by jxl-photo                test_no_change_without_a_yes
  after the yes                                          only that line's bytes; a dated copy; asked once       test_only_the_changed_line_is_written
  lines and recipe of it at once                         two saves; if the second fails, that is said           test_lines_and_recipe_of_the_users_list
  a list that a program writes; a job that deletes       never changed; the first can become another list       test_lists_that_are_never_changed
  saved as another list                                  the old file untouched, the same lines and options     test_as_another_list
  ours: a line changed, added, taken out; the recipe     the file under its name; only what changed             test_a_list_made_here_is_changed
  nothing changed                                        nothing to save                                        test_a_list_made_here_is_changed
  changed elsewhere meanwhile                            nothing written; read again                            test_changed_somewhere_else
  a line that is off gets another way                    stays off; also in another list made from it           test_what_is_off_stays_off
  what is off can't be written down                      nothing is saved                                       test_off_that_cannot_be_noted
  `;` between the columns                                shown, and saved right on a press                      test_a_list_as_excel_saves_it
  file gone, old code page                               said, nothing opened                                   test_files_that_cannot_be_opened
  many lines ticked                                      one way for all it fits; undo; what they share         test_many_at_once
  the window closed before the save                      it is offered by the next one; another window's not    test_not_saved_when_the_window_closes
  another jxl-photo folder is chosen meanwhile           the draft waits for its own folder                    test_another_jxl_photo_folder
  a save cut after jxl-photo had written                 brought to its end, never made twice                   test_a_save_that_was_cut_is_ended, test_the_program_ended_after_it_had_written
  another distance, nothing made yet                     the name of the folder follows                          test_another_distance_as_long_as_nothing_was_made
  another distance, something was made                   not here: another list of these folders                test_the_distance_of_a_list_that_made_something_stays
  copies of masters                                      lines where the masters lie                            test_copies_of_masters
  "keep it up to date" after Convert                     a list of one line in that way, of the plain kinds     test_from_a_conversion
"""
import csv
import json
import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import calls, lists, made, make, server, shell, switches, toolkit  # noqa: E402
from test_gui_lists import NEW, kit, real, why  # noqa: E402, F401
from test_gui_make import there  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]
JOB = {"last_output_mode": "99", "last_origin_format": "tiff", "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder", "last_distance": 0.05, "last_effort": 7, "last_workers": 8,
       "last_input_dir": "D:\\x", "last_mode_config": {}, "last_expert_flags": "", "last_advanced_options": {"overwrite": False, "sync": True}, "last_staging": "E:\\staging", "saved_at": "2026-01-01 10:00"}


class Mine:
    """A list the user made by hand, with all that a page does not know: a comment, LF, no BOM, own columns."""

    def __init__(self, kit, name="MASTERS", text=None, **job):
        self.kit, self.name, self.file = kit, name, kit.tmp / "hand" / f"{name}.csv"
        self.file.parent.mkdir(exist_ok=True)
        L = kit.lib
        self.text = text or (f"Source,Destination,Mode,Direction,ExportMarker,ExportSubfolder\n# the years\n{L}\\2024,,7,tiff2jxl,_FINAL,TIFF16\n\"{L}\\2025\" ,,3,tiff2jxl\n{L}\\2026,{L}\\out,2,tiff2jxl")
        self.file.write_bytes(self.text.encode("utf-8"))
        kit.write({**json.loads((kit.own / toolkit.CONFIG).read_text("utf-8")), "presets": {**kit.presets, name: {**JOB, "last_manifest_path": str(self.file), **job}}})
        kit.app.today.use(str(kit.own), read=False)
        kit.app.today.read()

    @property
    def now(self):
        return self.file.read_bytes().decode("utf-8")

    @property
    def copies(self):
        return sorted(f.name for f in self.file.parent.iterdir() if f != self.file)


@pytest.fixture
def mine(kit):  # noqa: F811
    kit.photos("2024/x/_FINAL/TIFF16/a.tif", "2024/x/_FINAL/Web/b.tif", "2024/x/_EXPORT/TIFF16/no.tif", "2025/c.tif", "2025/in/d.tif", "2026/e.tif")
    return Mine(kit)


def rows(file):
    return list(csv.reader(Path(file).read_text("utf-8-sig").splitlines()))


# --- somebody's own list ---------------------------------------------------------------------------------

def test_opened_only_shown(kit, mine, monkeypatch):  # noqa: F811
    asked = []
    ask = kit.app.lists.planner.ask
    monkeypatch.setattr(kit.app.lists.planner, "ask", lambda folder, **q: asked.append(q["op"]) or ask(folder, **q))
    monkeypatch.setattr(kit.app.today, "lines_now", lambda name: [{"was": {"s": "todo", "todo": 4, "same": 9}}, {"was": {"s": "never"}}, {"was": {"s": "empty"}}])
    kit.app.today.switch([("MASTERS", [kit.app.today.keys_of(kit.app.today.by_name("MASTERS"))[1]], False)])
    kit.ask(do="open", name="MASTERS")
    d = kit.d
    assert (d["mode"], d["may"], d["ready"], d["dirty"], d["name"]) == ("view", True, False, False, "MASTERS")
    assert d["opts"] == {"d": 0.05, "e": 7} and d["base"]["kept"] == ["staging"] and not d["base"]["ours"] and d["base"]["form"] == "ok"
    assert [(x["way"], x["n"], x.get("lazy"), x.get("off"), x.get("kept")) for x in d["lines"]] == [({"n": 7, "sub": "TIFF16"}, 13, True, None, ["ExportMarker"]), ({"n": 3, "sub": ""}, None, True, True, None), ({"n": 2, "sub": ""}, 0, True, None, None)]
    assert asked == []                                                                     # sixty folders are not walked over to show a list
    kit.ask(do="begin")                                                                    # a page that found nothing yet comes too late
    assert kit.d["name"] == "MASTERS"
    for b in ({"do": "way", "ids": [1], "n": 6}, {"do": "out", "ids": [1]}, {"do": "set", "opts": {"d": 1}}, {"do": "pick"}):
        with pytest.raises(calls.Problem, match="not_ours"):
            kit.ask(**b)
    assert mine.now == mine.text and mine.copies == []


def test_a_line_with_columns_the_page_does_not_know(kit, mine):  # noqa: F811
    """The tree of a line is that of its own command: here another export marker, which no word of the page says."""
    kit.ask(do="open", name="MASTERS")
    kit.row(kit.line("2024"))
    until(lambda: kit.line("2024")["n"] is not None and not kit.line("2024").get("lazy"))
    r = kit.row(kit.line("2024"))
    assert (r["todo"], r["of"], r["kept"]) == (1, 3, ["ExportMarker"]) and [x["name"] for x in r["tree"] if x["fresh"]] == ["16B_JXL\\"]
    r = kit.row(kit.line("2026"))
    until(lambda: not kit.row(kit.line("2026"))["waiting"])
    assert kit.row(kit.line("2026"))["out"] == str(kit.lib / "out")


def test_no_change_without_a_yes(kit, mine):  # noqa: F811
    kit.ask(do="open", name="MASTERS")
    with pytest.raises(calls.Problem, match="not_ours"):
        kit.ask(do="change")
    a = kit.app.lists.judge.ask(str(kit.own), {"do": "save", "preset": "MASTERS", "lists": str(made.own_lists()), "was": kit.app.lists.draft.base["was"], "rows": [{"n": 1}, {"n": 2}], "without": [3]})
    assert a["done"] is False and a["why"] == "not_ours" and mine.now == mine.text


def test_only_the_changed_line_is_written(kit, mine):  # noqa: F811
    saved = kit.presets
    kit.ask(do="open", name="MASTERS")
    kit.ask(do="change", yes=True)
    kit.settled()
    assert not kit.d["ready"]                                                              # nothing is other: there is nothing to save
    kit.way("2025", 8)
    s = kit.save()
    assert s["name"] == "MASTERS" and s["changed"]
    was, now = mine.text.split("\n"), mine.now.split("\n")
    assert [i for i, (a, b) in enumerate(zip(was, now, strict=True)) if a != b] == [3] and [c.strip() for c in rows(mine.file)[3][:4]] == [str(kit.lib / "2025"), str(kit.lib / "2025"), "8", "tiff2jxl"]
    assert len(mine.copies) == 1 and (mine.file.parent / mine.copies[0]).read_text("utf-8") == mine.text and kit.presets == saved
    assert made.known(str(kit.own))[0]["steps"] == []                                      # whether it runs from here is another question
    kit.ask(do="open", name="MASTERS")
    assert kit.d["mode"] == "change"                                                       # one yes for this list
    Mine(kit, "OTHER")
    kit.ask(do="open", name="OTHER")
    assert kit.d["mode"] == "view"                                                         # and for no other


def test_lines_and_recipe_of_the_users_list(kit, mine):  # noqa: F811
    kit.ask(do="open", name="MASTERS")
    kit.ask(do="change", yes=True)
    kit.way("2025", 8)
    kit.ask(do="set", opts={"d": 0.1})
    assert kit.save()["name"] == "MASTERS"
    assert rows(mine.file)[3][2] == "8" and kit.presets["MASTERS"]["last_distance"] == 0.1 and kit.presets["MASTERS"]["last_manifest_path"] == str(mine.file) and kit.presets["MASTERS"]["last_staging"] == "E:\\staging"
    # The second half fails: the first is there, and that is said.
    kit.ask(do="open", name="MASTERS")
    kit.way("2025", 1)
    kit.ask(do="set", opts={"d": 0.2})
    d, write = kit.settled(), kit.app.lists._write
    kit.app.lists._write = lambda folder, words, do="save": {"done": False, "why": "busy", "error": "x"} if do == "save" and "distance" in words else write(folder, words, do)
    kit.ask(do="save", sign=d["sign"], look=False)
    until(lambda: not kit.s["doing"])
    assert kit.d["trouble"]["key"] == "ls.half" and rows(mine.file)[3][2] == "1" and kit.presets["MASTERS"]["last_distance"] == 0.1
    kit.app.lists._write = write
    kit.settled()
    assert kit.d["ready"] and kit.save() and kit.presets["MASTERS"]["last_distance"] == 0.2      # and the rest can be pressed again


def test_lists_that_are_never_changed(kit, mine):  # noqa: F811
    (kit.own / "my_program.py").write_text("open('MASTERS.csv')", "utf-8")
    kit.app.today.read()
    kit.ask(do="open", name="MASTERS")
    d = kit.d
    assert (d["mode"], d["may"], d["base"]["by"]) == ("view", False, "my_program.py")
    with pytest.raises(calls.Problem, match="not_ours"):
        kit.ask(do="change", yes=True)
    kit.ask(do="like")
    kit.settled()
    assert kit.save()["name"] == "MASTERS 2" and mine.now == mine.text
    Mine(kit, "GONE", last_advanced_options={"sync": True, "delete_source": True})
    kit.ask(do="open", name="GONE")
    assert kit.d["base"]["locked"] == ["deletes"] and not kit.d["may"]
    for do in ("like", "change"):
        with pytest.raises(calls.Problem, match="not_ours"):
            kit.ask(do=do, yes=True)


def test_as_another_list(kit, mine):  # noqa: F811
    saved = kit.presets
    kit.ask(do="open", name="MASTERS")
    kit.ask(do="like")
    kit.ask(do="name", name="EVENTS")
    kit.photos("2027/z.tif")
    kit.picks.append([kit.lib / "2027"])
    kit.ask(do="pick")
    kit.settled()
    kit.way("2027", 3)
    assert kit.save()["name"] == "EVENTS"
    assert mine.now == mine.text and mine.copies == [] and kit.presets["MASTERS"] == saved["MASTERS"]
    new = kit.presets["EVENTS"]
    f = Path(new["last_manifest_path"])
    assert f.parent == made.own_lists() and {k: v for k, v in new.items() if k not in ("last_manifest_path", "saved_at", "job", "version", "schema")}.items() >= {k: v for k, v in JOB.items() if k not in ("saved_at", "last_mode_config")}.items()
    L, r = str(kit.lib), rows(f)
    assert r[1] == ["# the years"] or r[1][0] == "# the years"
    assert [x[:6] for x in r[2:]] == [[L + "\\2024", "", "7", "tiff2jxl", "_FINAL", "TIFF16"], [L + "\\2025", "", "3", "tiff2jxl", "", ""], [L + "\\2026", L + "\\out", "2", "tiff2jxl", "", ""], [L + "\\2027", L + "\\2027\\JXL_16bits", "3", "tiff2jxl", "", ""]]
    a, b = (kit.app.today.by_name(n) for n in ("MASTERS", "EVENTS"))
    assert a["rows"] == b["rows"][:3] and b["ours"] == "archive_tiff" and not b["why"] and made.known(str(kit.own))[0]["steps"] == [{"preset": "EVENTS"}]


# --- one made here ------------------------------------------------------------------------------------------

@pytest.fixture
def ours(kit):  # noqa: F811
    kit.photos("a/1.tif", "b/2.tif", "c/3.tif", "d/_EXPORT/T/4.tif").add("a", "b", "c")
    kit.name = kit.save()["name"]
    kit.file = Path(kit.presets[kit.name]["last_manifest_path"])
    return kit


def test_a_list_made_here_is_changed(ours):
    k, was = ours, ours.file.read_bytes()
    k.ask(do="open", name=k.name)
    assert k.d["mode"] == "change" and k.d["base"]["ours"] and not k.settled()["ready"]
    k.way("b", 3)
    k.way("b", None)
    assert not k.d["dirty"] and not k.d["ready"]                                           # as it was
    k.way("b", 3)
    k.save()
    now = k.file.read_bytes()
    assert [i for i, (x, y) in enumerate(zip(was.split(b"\r\n"), now.split(b"\r\n"), strict=True)) if x != y] == [2] and Path(k.presets[k.name]["last_manifest_path"]) == k.file      # its path stays, or Sync would call every line changed
    k.ask(do="open", name=k.name)
    k.ask(do="out", ids=[k.line("a")["id"]])
    k.add("d")
    k.save()
    assert [Path(r[0]).name for r in rows(k.file)[1:]] == ["b", "c", "d"] and rows(k.file)[3][2] == "7"
    k.ask(do="open", name=k.name)
    k.ask(do="set", opts={"e": 9})
    csv_ = k.file.read_bytes()
    k.settled()
    k.save()
    assert k.file.read_bytes() == csv_ and k.presets[k.name]["last_effort"] == 9
    assert made.known(str(k.own))[0]["steps"] == [{"preset": k.name}]


def test_changed_somewhere_else(ours):
    k = ours
    k.ask(do="open", name=k.name)
    k.way("b", 3)
    other = k.file.read_bytes().replace(b"\\c,", b"\\cc,")
    k.file.write_bytes(other)
    k.ask(do="save", sign=k.settled()["sign"], look=False) if k.d["ready"] else None
    until(lambda: not k.s["doing"])
    assert k.d["trouble"]["key"] == "ls.why.changed" and k.file.read_bytes() == other
    k.ask(do="reread")
    assert [x["name"] for x in k.d["lines"]] == ["a", "b", "cc"] and not k.d["dirty"]


def off_now(k, name):
    p = k.app.today.by_name(name)
    return [Path(r["src"]).name for key, r in zip(k.app.today.keys_of(p), p["rows"]) if key in k.app.today.off_keys(p)]


def test_what_is_off_stays_off(ours):
    k, t = ours, ours.app.today
    t.switch([(k.name, [t.keys_of(t.by_name(k.name))[1]], False)])
    assert off_now(k, k.name) == ["b"]
    k.ask(do="open", name=k.name)
    assert k.line("b")["off"] and "off" not in k.line("a")
    for n in (3, 0, 6, 2, None):
        if n == 2:
            k.picks.append(k.lib / "flat")
            k.ask(do="flat", ids=[k.line("b")["id"]])
            k.settled()
        else:
            k.way("b", n)
        k.save()
        assert off_now(k, k.name) == ["b"], n
        assert len(t.entry(k.name)["off"]) == 1, n                                         # and what it was called before is gone
        k.ask(do="open", name=k.name)
    k.ask(do="like")
    k.settled()
    k.way("b", 8)
    two = k.save()["name"]
    assert two != k.name and off_now(k, two) == ["b"] == off_now(k, k.name)


def test_off_that_cannot_be_noted(ours, monkeypatch):
    k, t = ours, ours.app.today
    t.switch([(k.name, [t.keys_of(t.by_name(k.name))[1]], False)])
    was = k.file.read_bytes()

    def full(*a):
        raise switches.NotWritten("x")
    k.ask(do="open", name=k.name)
    k.way("b", 3)
    monkeypatch.setattr(switches.Switches, "change", full)
    k.ask(do="save", sign=k.settled()["sign"], look=False)
    until(lambda: not k.s["doing"])
    assert k.d["trouble"]["key"] == "ls.why.off" and k.file.read_bytes() == was


def test_a_list_as_excel_saves_it(kit, mine):  # noqa: F811
    bad = Mine(kit, "EXCEL", "\n".join(";".join(r) for r in rows(mine.file)))
    kit.ask(do="open", name="EXCEL")
    d = kit.d
    assert d["base"]["form"] == "semicolon" and not d["may"] and [x["name"] for x in d["lines"]] == ["2024", "2025", "2026"]
    kit.ask(do="like")
    kit.settled()
    name = kit.save()["name"]
    assert [r[0] for r in rows(kit.presets[name]["last_manifest_path"])[2:]] == [str(kit.lib / y) for y in ("2024", "2025", "2026")] and bad.now == bad.text and not kit.app.today.by_name(name)["why"]
    # One of this window's own, spoilt by Excel, is mended under its own name.
    f = Path(kit.presets[name]["last_manifest_path"])
    f.write_text("\n".join(";".join(r) for r in rows(f)), "utf-8")
    kit.app.today.read()
    kit.ask(do="open", name=name)
    assert kit.d["mode"] == "change" and kit.d["base"]["form"] == "semicolon"
    assert kit.settled()["ready"] and kit.save()["name"] == name
    assert not kit.app.today.by_name(name)["why"] and len(kit.app.today.by_name(name)["rows"]) == 3


def test_files_that_cannot_be_opened(kit, mine):  # noqa: F811
    mine.file.write_bytes("Source,Destination,Mode,Direction\nD:\\São,,3,tiff2jxl\n".encode("cp1252"))
    assert kit.ask(do="open", name="MASTERS")["trouble"]["key"] == "ls.why.letters" and kit.d is None and not kit.s["doing"]
    mine.file.rename(mine.file.with_suffix(".old"))
    assert kit.ask(do="open", name="MASTERS")["trouble"]["key"] == "ls.why.gone"
    kit.add("2025")
    with pytest.raises(calls.Problem, match="unsaved"):
        kit.ask(do="open", name="MASTERS")
    assert len(kit.d["lines"]) == 1


# --- many at once ---------------------------------------------------------------------------------------------

def test_many_at_once(kit):  # noqa: F811
    kit.photos("a/_EXPORT/T/1.tif", "a/raw/x.tif", "b/_EXPORT/T/2.tif", "c/3.tif", "d/4.tif").add("a", "b", "c", "d")
    ids = [kit.line(n)["id"] for n in ("a", "b", "c")]
    r = kit.app.call("lists_many", {"ids": ids})
    assert (r["n"], r["todo"], r["of"], r["same"], r["left_n"], r["info"]["subs"]) == (3, 3, 4, False, 1, {"T": 2})
    kit.ask(do="way", ids=ids, n=6)
    d = kit.settled()
    assert {x["name"]: x["way"]["n"] for x in d["lines"]} == {"a": 6, "b": 6, "c": None, "d": None} and d["undo"]["unfit"] == ["c"]
    kit.ask(do="undo")
    kit.picks.append(kit.lib / "place")
    kit.ask(do="to", ids=ids)
    kit.settled()
    assert [kit.row(kit.line(n))["out"] for n in ("a", "b", "c")] == [str(kit.lib / "place" / f"{n} - JXL masters") for n in ("a", "b", "c")]
    assert kit.app.call("lists_many", {"ids": ids})["same"]


# --- nothing is lost -------------------------------------------------------------------------------------------

def test_not_saved_when_the_window_closes(ours):
    k = ours
    k.ask()                                                                                # the tab was opened
    k.ask(do="open", name=k.name)
    k.way("b", 3)
    k.ask(do="more", id=k.line("b")["id"], leave=["x"])
    d = k.settled()
    second = server.App(shell.NoShell())                                                   # a window beside it does not take it away
    try:
        assert second.call("lists", {})["draft"] is None
    finally:
        second.close()
    k.begin()
    a = k.ask()["draft"]
    assert a["restored"] and a["dirty"] and a["sign"] == d["sign"] and [x["way"] for x in a["lines"]] == [x["way"] for x in d["lines"]]
    k.settled()
    assert k.save()["name"] == k.name and rows(k.file)[2][2] == "3" and rows(k.file)[2][4] == "x"
    left = made.lists_dir() / "drafts"
    until(lambda: not list(left.glob("*.json")))                                           # saved: nothing is offered again
    k.begin()
    assert k.ask()["draft"] is None
    k.add("d")
    k.begin()
    assert [x["name"] for x in k.ask()["draft"]["lines"]] == ["d"]
    k.ask(do="drop_draft")
    k.begin()
    assert k.ask()["draft"] is None
    (left / ("0" * 32 + ".json")).write_text('{"schema": 1, "kit": "own", "kind": "new", "lines": [{}]}', "utf-8")      # one that is broken stops nobody
    k.begin()
    assert k.ask()["draft"] is None


def test_another_jxl_photo_folder(ours, tmp_path):
    """What is being changed belongs to the folder it was opened from: it waits there."""
    k = ours
    k.ask()
    k.ask(do="open", name=k.name)
    k.way("b", 3)
    other = tmp_path / "other"
    shutil.copytree(k.own, other)
    k.app.today.use(str(other), read=False)
    k.app.today.read()
    assert k.ask()["draft"] is None and k.s["folder"] == str(other)
    k.add("d")
    k.app.today.use(str(k.own), read=False)
    k.app.today.read()
    a = k.ask()["draft"]
    assert a["mode"] == "change" and a["base"]["preset"] == k.name and [x["way"]["n"] for x in a["lines"]] == [None, 3, None]


@pytest.mark.parametrize("change", [False, True])
def test_a_save_that_was_cut_is_ended(ours, change, monkeypatch):
    """The window ended when jxl-photo had written and nothing was noted yet."""
    k, t = ours, ours.app.today
    t.switch([(k.name, [t.keys_of(t.by_name(k.name))[1]], False)])
    k.ask()
    k.ask(do="open", name=k.name)
    if not change:
        k.ask(do="like")
        k.ask(do="name", name="NEW")
    k.settled()
    k.way("b", 3)
    ended = []
    monkeypatch.setattr(lists.Lists, "_finish", lambda self, *a: ended.append(1) or __import__("threading").Event().wait(20))
    k.ask(do="save", sign=k.settled()["sign"], look=False)
    until(lambda: ended)
    monkeypatch.undo()
    monkeypatch.setattr(lists.others, "commands", lambda: [])
    k.app.lists.shelf.free()                                                               # as Windows does it for a process that is gone
    app, k.app = k.app, None
    monkeypatch.setenv("JXLGUI_DATA", str(k.tmp / "data")), monkeypatch.setenv("JXLGUI_PRESETS", "beside"), monkeypatch.setattr(lists.paths, "SCRIPTS_DIR", k.own)
    k.begin()
    s = k.ask()
    name = k.name if change else "NEW"
    assert s["draft"] is None and s["saved"]["name"] == name and set(k.presets) == {k.name, name}
    assert {"preset": name} in made.known(str(k.own))[0]["steps"] and off_now(k, name) == ["b"]
    app.close()


def test_the_program_ended_after_it_had_written(kit, monkeypatch):  # noqa: F811
    kit.photos("a/1.tif").add("a")
    ask = kit.app.lists.judge.ask

    def dies(folder, words, tell=lambda x: None):
        a = ask(folder, words, tell)
        return {"done": False, "why": "failed", "error": "it ended"} if words["do"] == "save" else a
    monkeypatch.setattr(kit.app.lists.judge, "ask", dies)
    kit.ask(do="save", sign=kit.d["sign"], look=False)
    until(lambda: not kit.s["doing"])
    assert kit.s["saved"]["name"] == "a - JXL masters" and list(kit.presets) == ["a - JXL masters"] and made.known(str(kit.own))[0]["steps"] == [{"preset": "a - JXL masters"}]
    # And one that ended before is no such thing.
    monkeypatch.setattr(kit.app.lists.judge, "ask", lambda folder, words, *a: {"done": False, "why": "failed", "error": "it ended"} if words["do"] == "save" else ask(folder, words))
    kit.photos("b/1.tif").add("b")
    kit.ask(do="save", sign=kit.d["sign"], look=False)
    until(lambda: not kit.s["doing"])
    assert kit.s["saved"] is None and len(kit.d["lines"]) == 1


# --- what follows from another choice ------------------------------------------------------------------------------

def test_another_distance_as_long_as_nothing_was_made(ours):
    k = ours
    names = lambda: [Path(r[1]).name for r in rows(k.presets[k.name]["last_manifest_path"])[1:]]
    (k.lib / "a - JXL masters").mkdir()
    (k.lib / "a - JXL masters" / ".DS_Store").write_bytes(b"x")                            # (no file of ours)
    for d, name in ((0.05, "JXL masters"), (0.5, "JXL copies"), (0.31, "JXL copies"), (0.3, "JXL masters"), (0.2, "JXL masters"), (0.1, "JXL masters")):
        k.ask(do="open", name=k.name)
        until(lambda: k.d["locked"] is False)
        k.ask(do="set", opts={"d": d})
        k.settled()
        assert k.row(k.line("a"))["out"].endswith(f"a - {name}")                           # the name is true
        k.save()
        assert k.presets[k.name]["last_distance"] == d and names() == [f"{n} - {name}" for n in "abc"]


@pytest.mark.parametrize("where", ["in a new folder", "in another way", "of a line that was taken out", "nobody can say"])
def test_the_distance_of_a_list_that_made_something_stays(ours, where):
    """Two distances never lie in one folder, and no line has a former folder: the way there is another list."""
    k = ours
    k.ask(do="open", name=k.name)
    k.way("b", 3)
    k.save()
    if where == "nobody can say":
        shutil.rmtree(k.lib / "b")                                                         # (its results lay in it)
    else:
        f = k.lib / ("b/JXL_16bits/2.jxl" if where == "in another way" else "a - JXL masters/1.jxl")
        f.parent.mkdir()
        f.write_bytes(b"")
    k.ask(do="open", name=k.name)
    if "taken out" in where:
        k.ask(do="out", ids=[k.line("a")["id"]])
    until(lambda: k.d["locked"])
    with pytest.raises(calls.Problem, match="ls.fixed"):
        k.ask(do="set", opts={"d": 0.05})
    k.ask(do="set", opts={"e": 9})                                                         # the effort of a master changes nothing that is there
    assert k.d["opts"] == {"d": 0.1, "e": 9}
    k.ask(do="set", opts={"e": 7})
    k.ask(do="like")                                                                       # another list of these folders: all of it in folders of its own
    k.ask(do="set", opts={"d": 0.05})
    k.settled()
    assert [Path(k.row(x)["out"]).name for x in k.d["lines"] if x["way"]["n"] is None] == [f"{n} - JXL masters 0.05" for n in ("c" if "taken out" in where else "ac")]
    k.ask(do="set", opts={"d": 0.1})
    assert k.row(k.line("c"))["out"].endswith("c - JXL masters")                           # the same recipe: the same folders
    # A line that writes into the photos' own folders has no other name to give way to: it has to get a new folder.
    assert "why" not in k.line("b")
    k.ask(do="set", opts={"d": 0.05})
    d = k.settled()
    assert k.line("b")["why"] == [{"k": "crowded", "a": k.name}] and not d["ready"]
    k.way("b", None)
    assert "why" not in k.line("b") and k.settled()["ready"] and Path(k.row(k.line("b"))["out"]).name == "b - JXL masters 0.05"


def test_made_while_the_page_is_open(ours):
    """A distance was chosen as long as nothing was made; then the list runs. The press writes nothing, and says so."""
    k = ours
    k.ask(do="open", name=k.name)
    until(lambda: k.d["locked"] is False)
    k.ask(do="set", opts={"d": 0.05})
    k.settled()
    (k.lib / "a - JXL masters").mkdir()
    (k.lib / "a - JXL masters" / "1.jxl").write_bytes(b"")
    k.ask(do="save", sign=k.d["sign"], look=False)
    until(lambda: not k.s["doing"], 60)
    assert k.s["trouble"]["key"] == "make.why.other" and k.presets[k.name]["last_distance"] == 0.1
    assert k.settled()["locked"] and k.d["opts"]["d"] == 0.1 and not k.d["dirty"]


def test_copies_of_masters(kit):  # noqa: F811
    kit.photos("a/1.tif", "b/_EXPORT/T/2.tif", "c/3.tif").add("a", "b", "c")
    kit.way("c", 3)
    name = kit.save()["name"]
    kit.photos("a - JXL masters/1.jxl", "b/_EXPORT/16B_JXL/2.jxl", "c/JXL_16bits/3.jxl")
    kit.ask(do="copies", name=name)
    d = kit.settled()
    assert d["mode"] == "new" and d["task"] == "derive_jxl"
    assert {x["name"]: (x["way"]["n"], x["way"]["sub"], x["n"]) for x in d["lines"]} == {"a - JXL masters": (None, "", 1), "b": (7, "16B_JXL", 1), "c": (None, "", 1)}
    assert kit.row(kit.line("a - JXL masters"))["out"].endswith("a - Smaller copies")
    assert kit.save()["name"] != name


@pytest.mark.parametrize("task,opts,kind,way,want", [
    ("masters", {"d": 0.05, "e": 7}, "tiff", {"n": 7, "sub": "T"}, ("archive_tiff", (7, "T"))), ("masters", {"d": 0.1, "e": 7}, "tiff", None, None), ("pack", {"e": 7}, "jpeg", {"n": 3, "sub": ""}, ("archive_jpeg", (3, ""))),
    ("phone", {"d": 1.0, "e": 7, "format": "jxl", "long": 2048, "sharpen": "screen", "icc": "srgb"}, "jxl", None, None), ("srgb", {"d": 1.0, "e": 7, "format": "jxl", "long": 0, "sharpen": "none", "icc": "srgb"}, "jxl", None, ("derive_jxl", (None, ""))),
    ("tiff", {"bits": 8}, "jxl", None, None), ("tiff", {"pack": "none"}, "jxl", None, None), ("jpeg", {}, "jxl", {"n": 3, "sub": ""}, None), ("srgb", {"format": "jpeg", "quality": 92, "long": 0, "sharpen": "none"}, "jxl", {"n": 8, "sub": ""}, ("export_jpeg", (8, ""))),
    ("srgb", {"format": "jpeg"}, "tiff", None, None), ("tiff", {}, "jxl", {"n": 3, "sub": ""}, ("restore_tiff", (3, "")))])
def test_from_a_conversion(kit, task, opts, kind, way, want):  # noqa: F811
    kit.photos("Trip/_EXPORT/T/1" + {"tiff": ".tif", "jpeg": ".jpg", "jxl": ".jxl"}[kind])
    items = [SimpleNamespace(id=1, kind=kind)]
    kit.app.run = SimpleNamespace(busy=False, outputs={1: "x"}, plan=SimpleNamespace(way=way, task=task, opts=opts, whole=True, made=None, items=items, source=str(kit.lib / "Trip"), out=str(kit.lib / "Trip - x")))
    o = make.offer(kit.app)
    if want is None:
        assert not (o or {}).get("list")                                                   # the plain new folder has its routine; copies of a TIFF have no list
        with pytest.raises(calls.Problem):
            kit.ask(do="from_run")
        return
    assert o["list"]
    kit.ask(do="from_run")
    d = kit.settled()
    assert kit.row(d["lines"][0])["stands"]                                                # (what lies there is of this very conversion)
    assert (d["task"], (d["lines"][0]["way"]["n"], d["lines"][0]["way"]["sub"])) == want and {k: v for k, v in opts.items() if k in d["opts"]}.items() <= d["opts"].items()
    if way is None:
        assert kit.row(d["lines"][0])["out"] == str(kit.lib / "Trip - x")                  # the very folder it has filled
    kit.ask(do="drop_draft")
    # Not where the list would take more than Convert did, nor for a folder that a list looks after.
    p = kit.app.run.plan
    for k, v in (("left", [1]), ("notfor", [1]), ("clash", [1]), ("whole", False)):
        kit.app.run.plan = SimpleNamespace(**{**vars(p), k: v})
        assert make.offer(kit.app) is None, k
    kit.app.run.plan = p
    kit.app.run.kept = [1]
    assert make.offer(kit.app) is None
    kit.app.run.kept = []
    kit.ask(do="from_run")
    kit.save()
    assert make.offer(kit.app) is None
    kit.app.run = None

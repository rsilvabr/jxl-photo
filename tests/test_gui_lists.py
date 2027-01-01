"""Folder lists made in the window (gui/lists.py, gui/rows.py, gui/whose.py), state by state.

A list steers runs over a whole library: nothing is written that jxl-photo's own command did not
check, no line goes without a word, and nobody else's list is touched. L2a, new lists:

  state                                                  what happens                                           test
  folders dropped or picked                              a line each, once; what is left out is said             test_folders_become_lines
  a photo, a whole drive, the folder for passing files   no line, and why                                        test_folders_become_lines
  one line for each folder inside another                those with such photos; the rest is named               test_one_line_for_each_folder_inside
  a new line, nothing else in the list                   Auto Mode's way for export folders, else a new folder   test_a_line_proposes_its_way
  a new line beside others of one way                    their way, where it takes photos                        test_a_line_does_as_its_neighbours
  the tree and the counts                                from the line's own command, with left-out folders      test_what_a_line_says_is_its_own_commands_plan
  a result that is there already                         is no new one                                           test_what_a_line_says_is_its_own_commands_plan
  a way that was changed this instant                    no count, until it is of this way                      test_a_count_is_of_the_choice_there_is
  a check that got no answer                             once more by itself, then said                         test_a_check_without_an_answer_is_made_once_more
  a reason this window does not know                     the command's own sentence                             test_a_word_of_a_later_jxl_photo
  folder gone, or no answer                              "gone"/"unread", never 0; it stays, and saving works    test_a_folder_that_is_not_here
  one folder twice (a junction), one in another          named on both lines, no save                            test_what_stands_against_a_list
  two photos on one name, in one line or two             both named, no save: found by the save's walk           test_two_photos_on_one_name
  a line reads what another makes                        named, no save                                          test_a_line_that_reads_what_another_makes
  TIFFs back in 0, 4, 8; copies as JXL in 0, 8           not to be chosen; refused by the server too             test_ways_that_would_replace_a_photo
  a way for all, where some have no such photos          these keep theirs and are named; undo                   test_a_way_for_all
  a save                                                 the list and the preset, what the wizard writes         test_saved_as_the_wizard_writes_it
  and then                                               it may run from here, and is looked at                  test_from_nothing_to_a_library_that_is_up_to_date
  something changed since the page was drawn             nothing is saved                                        test_a_press_is_for_what_the_page_says
  a run goes on, here or elsewhere                       saving waits                                            test_saving_waits_for_a_run
  the name is taken                                      "X 2", said before                                      test_a_name_that_is_taken
  the window goes in the middle of a save; a kill        as before, or the new list whole, once, ended            test_killed_while_it_saves
  what may run from here can't be noted                  saved, and said                                         test_saved_but_not_noted
  a jxl-photo without the command                        lists are shown, none is made                           test_an_older_jxl_photo
  every kind of work in every way                        the tree says what the run makes                       test_the_tree_says_what_a_run_makes
  somebody's JXL where the list would replace one        the step does not start, in every way                   test_somebodys_jxl_is_never_replaced
  whose it is can't be told                              the step does not start                                test_whose_a_jxl_is_that_cannot_be_told
  a save that failed for the moment                      may be pressed again                                   test_a_save_that_failed_can_be_pressed_again
  the same in a line that is off                         does not stand in the way                               test_somebodys_jxl_in_a_line_that_is_off
  forgotten                                              the preset and its word go, photos and JXLs stay        test_forgotten
  a list of the user's own                               is not touched                                          test_a_list_of_the_users_own_is_only_shown
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import calls, drafts, engine, lists, made, others, paths, routine, server, shell, toolkit  # noqa: E402
from test_gui_make import jpg, jxls, there, tif  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]
HEAD = "Source,Destination,Mode,Direction,ExcludeFolders"
NEW = {"n": None, "sub": ""}


class Kit:
    """The program's own scripts with their presets beside them, a library, and the window."""

    def __init__(self, tmp, monkeypatch, real=False):
        self.tmp, self.own, self.lib = tmp, tmp / "program" / "scripts", tmp / "Fotos 写真 [x] 100%"
        self.own.mkdir(parents=True)
        self.lib.mkdir()
        copy_scripts(self.own)
        self.write({})
        monkeypatch.setattr(paths, "SCRIPTS_DIR", self.own)
        monkeypatch.setenv("JXLGUI_DATA", str(tmp / "data"))
        monkeypatch.setenv("JXLGUI_PRESETS", "beside")
        monkeypatch.delenv("JXLPHOTO_LOG_DIR", raising=False)
        self.make, self.app = tif if real else self._empty, None
        self.begin()

    def begin(self):
        if self.app:
            self.app.close()
        self.app, self.picks = server.App(shell.NoShell()), []
        self.app.shell.pick_files = lambda title, kind="files": [str(p) for p in self.picks.pop(0)] if self.picks and kind == "folders" else []
        self.app.shell.pick_folder = lambda title: str(self.picks.pop(0)) if self.picks else ""

    @staticmethod
    def _empty(f, *a):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"")

    def photos(self, *names):
        for n, f in enumerate(names):
            self.make(self.lib / f, 60 + n * 7)
        return self

    def write(self, d):
        (self.own / toolkit.CONFIG).write_text(json.dumps(d), "utf-8")

    @property
    def presets(self):
        return json.loads((self.own / toolkit.CONFIG).read_text("utf-8")).get("presets") or {}

    def ask(self, **b):
        return self.app.call("lists", b)

    def row(self, x, **more):
        return self.app.call("lists_row", {"id": x["id"], **more})

    @property
    def s(self):
        return self.app.lists.public()

    @property
    def d(self):
        return self.s["draft"]

    def settled(self):
        """Every line is counted, and the check has said its word."""
        def ok():
            d = self.d
            return not self.s["doing"] and (not d["lines"] or not d["checking"] and all(x.get("lazy") or x["s"] in ("gone", "unread") or x["n"] is not None for x in d["lines"]))
        until(ok, 60)
        return self.d

    def add(self, *names):
        self.picks.append([self.lib / n for n in names])
        self.ask(do="pick")
        return self.settled()

    def line(self, name):
        return next(x for x in self.d["lines"] if x["name"] == name)

    def way(self, name, n, sub="", **more):
        self.ask(do="way", ids=[self.line(name)["id"]], n=n, sub=sub, **more)
        return self.settled()

    def save(self, look=False):
        d = self.settled()
        assert d["ready"], d
        self.ask(do="save", sign=d["sign"], look=look)
        until(lambda: not self.s["doing"], 300)
        return self.s["saved"]

    def rows(self, name):
        f = Path(self.presets[name]["last_manifest_path"])
        return list(csv.reader(f.read_text("utf-8-sig").splitlines()))

    def run(self, *names):
        s = self.app.today.public()
        ps = [p for p in s["presets"] if p["name"] in names]
        assert {p["name"] for p in ps} == set(names) <= set(s["steps"])
        self.app.call("routine", {"steps": {p["name"]: p["of"] for p in ps}, "switches": {p["name"]: p["switches"] for p in ps}, "sure": {p["name"]: p["most"]["n"] for p in ps if p["most"]},
                                  "held": [p["name"] for p in ps if p["theirs"]]})
        until(lambda: not self.app.today.busy, 600)
        return self.app.today.public()["routine"]

    def look(self, *names):
        self.app.call("look", {"names": list(names)})
        until(lambda: not self.app.today.busy, 600)
        r = self.app.today.public()["results"]
        return [r[n]["total"] and {k: r[n]["total"][k] for k in ("todo", "over", "same", "err")} for n in names]


@pytest.fixture
def kit(tmp_path, monkeypatch):
    monkeypatch.setattr(others, "commands", lambda: [])                                   # (other tests run beside this one)
    k = Kit(tmp_path, monkeypatch)
    yield k
    k.app.close()


@pytest.fixture
def real(tmp_path, monkeypatch):
    """The same, with photos that can be converted."""
    monkeypatch.setattr(others, "commands", lambda: [])
    k = Kit(tmp_path, monkeypatch, real=True)
    yield k
    k.app.close()


def tree(r):
    return [(x["in"] + x["name"], x["n"], x["new"]) for x in r["tree"]]


# --- how lines come --------------------------------------------------------------------------------------

def test_folders_become_lines(kit, monkeypatch):
    kit.photos("2024/a.tif", "2025/b.tif", "2026/c.tif")
    assert kit.s["draft"] is None
    d = kit.add("2025", "2024")
    assert [(x["name"], x["s"], x["n"], x["of"], x["way"]) for x in d["lines"]] == [("2024", "ok", 1, 1, NEW), ("2025", "ok", 1, 1, NEW)]
    assert d["ready"] and not kit.presets and not made.own_lists().exists()       # no list is written before the press
    from gui import work
    passing = kit.tmp / "passing"
    passing.mkdir()
    monkeypatch.setattr(work, "inside", lambda p: str(p).startswith(str(passing)))
    kit.picks.append([kit.lib / "2024", kit.lib / "2024" / "a.tif", Path(kit.lib.anchor), passing, kit.lib / "2026"])
    kit.ask(do="pick")
    d = kit.settled()
    assert [x["name"] for x in d["lines"]] == ["2024", "2025", "2026"]
    assert sorted(o["k"] for o in kit.s["said"]["out"]) == ["drive_root", "files", "passing", "there"]
    kit.app.shell.dropped = lambda names: [str(kit.lib / "2024" / "x")] if names == ["x"] else []
    (kit.lib / "2024" / "x").mkdir()
    assert [x["name"] for x in kit.ask(do="pick", names=["x"])["draft"]["lines"]] == ["2024", "2025", "2026", "x"]
    with pytest.raises(calls.Problem, match="err.drop"):
        kit.ask(do="pick", names=["y"])
    kit.ask(do="out", ids=[kit.line("x")["id"], kit.line("2025")["id"]])
    assert [x["name"] for x in kit.settled()["lines"]] == ["2024", "2026"]


def test_one_line_for_each_folder_inside(kit):
    kit.photos("2024/a.tif", "2024/a2.tif", "2025/deep/b.tif", "loose.tif", "Papers/x.jpg").add("2024")
    (kit.lib / "Empty").mkdir()
    kit.picks.append(kit.lib)
    kit.ask(do="each")
    d, e = kit.settled(), kit.s["said"]["each"]
    assert [(x["name"], x["n"]) for x in d["lines"]] == [("2024", 2), ("2025", 1)]
    assert (e["new"], e["loose"], e["in"], e["empty"], [o["k"] for o in e["out"]]) == (1, 1, kit.lib.name, ["Empty", "Papers"], ["there"])
    kit.picks.append(Path(kit.lib.anchor))
    with pytest.raises(calls.Problem, match="drive_root"):                               # (nobody waits for a walk over a whole drive)
        kit.ask(do="each")
    assert not kit.s["doing"]


def test_a_line_proposes_its_way(kit):
    kit.photos("one/x/_EXPORT/TIFF16/a.tif", "one/raw/b.tif", "two/_EXPORT/A/c.tif", "two/_EXPORT/B/d.tif", "none/e.tif", "none/deep/f.tif", "empty/_EXPORT/Web/g.jpg")
    d = kit.add("one", "two", "none", "empty")
    assert {x["name"]: (x["way"]["n"], x["way"]["sub"], x["n"], x["of"], x.get("auto", False)) for x in d["lines"]} == {
        "one": (7, "TIFF16", 1, 2, True), "two": (6, "", 2, 2, True), "none": (None, "", 2, 2, False), "empty": (None, "", 0, 0, False)}
    # Another kind of work asks anew, but for what was chosen by hand and can be done there.
    kit.way("none", 3)
    kit.ask(do="task", task="archive_jpeg")
    assert {x["name"]: (x["way"]["n"], x["way"]["sub"], x["n"]) for x in kit.settled()["lines"]} == {"one": (None, "", 0), "two": (None, "", 0), "none": (3, "", 0), "empty": (7, "Web", 1)}


def test_a_line_does_as_its_neighbours(kit):
    kit.photos("a/_EXPORT/TIFF16/1.tif", "b/_EXPORT/TIFF16/2.tif", "b/_EXPORT/TIFF16/3.tif", "c/_EXPORT/Other/4.tif", "d/5.tif")
    kit.add("a")
    kit.way("a", 6)
    d = kit.add("b")
    assert (kit.line("b")["way"]["n"], kit.line("b")["n"]) == (6, 2)                       # not 7, as Auto Mode would say
    kit.way("a", 7, "TIFF16"), kit.way("b", 7, "TIFF16")
    d = kit.add("c", "d")
    assert {x["name"]: (x["way"]["n"], x["way"]["sub"]) for x in d["lines"]} == {"a": (7, "TIFF16"), "b": (7, "TIFF16"), "c": (7, "Other"), "d": (None, "")}
    kit.photos("e/6.tif", "f/7.tif")
    kit.ask(do="out", ids=[x["id"] for x in d["lines"] if x["name"] != "d"])
    kit.way("d", 3)
    kit.picks.append([kit.lib / "e"])
    kit.ask(do="another", id=kit.line("d")["id"])                                          # "another folder in this way" is a word, not a guess
    assert kit.settled() and kit.line("e")["way"]["n"] == 3


# --- what a line says -------------------------------------------------------------------------------------

def test_what_a_line_says_is_its_own_commands_plan(kit, monkeypatch):
    monkeypatch.setattr(lists.whose, "all_of", lambda *a: True)                            # (whose they are: test_gui_lists_owns.py)
    monkeypatch.setattr(lists.whose, "says", lambda files: ["own"] * len(files))
    kit.photos("T/x/_EXPORT/TIFF16/a.tif", "T/x/_EXPORT/TIFF16/b.tif", "T/x/_EXPORT/Web/c.tif", "T/raw/d.tif", "T/TIFF_16bits/e.tif", "T - JXL masters/raw/d.jxl")
    kit.add("T")
    r = kit.row(kit.line("T"))
    assert (r["todo"], r["left_n"], [(x["why"], x["n"]) for x in r["left"]]) == (3, 2, [("outside", 2)]) and tree(r) == [
        ("T\\", 0, 0), ("└ x\\_EXPORT\\", 0, 0), ("  ├ TIFF16\\", 2, 0), ("  ├ Web\\", 1, 0), ("  └ 16B_JXL\\", 0, 3)]
    # The pointer on a line shows what it would do; the choice stays.
    peek = kit.row(kit.line("T"), way={"n": 3})
    assert peek["way"] == {"n": 3, "sub": ""} and peek["todo"] == 5 and kit.line("T")["way"]["n"] == 6
    kit.way("T", None)
    r = kit.row(kit.line("T"))
    assert (r["todo"], r["there"], r["back"]) == (5, 1, {"TIFF_16bits": 1}) and r["out"].endswith("T - JXL masters")
    assert [x for x in tree(r) if x[0] == "└ raw\\" or x[0] == "├ raw\\"] == [("├ raw\\", 0, 0)]      # its file is there already: no new one
    # What the page has no way for counts too: folders left out by name, another folder of results.
    kit.ask(do="more", id=kit.line("T")["id"], leave=["TIFF_16bits", " raw "])
    kit.settled()
    r = kit.row(kit.line("T"))
    assert (r["todo"], [(x["why"], x["n"]) for x in r["left"]], r["leave"]) == (3, [("named", 2)], ["TIFF_16bits", "raw"])
    kit.way("T", 6)
    kit.ask(do="more", id=kit.line("T")["id"], folder="Meus JXL")
    kit.settled()
    assert ("  └ Meus JXL\\", 0, 3) in tree(kit.row(kit.line("T")))
    for bad in ("a\\b", "x:y", "..", "-", 'q"'):
        with pytest.raises(calls.Problem, match="bad_name"):
            kit.ask(do="more", id=kit.line("T")["id"], leave=[bad])
    assert kit.save()
    assert kit.rows("T - JXL masters")[1] == [str(kit.lib / "T"), str(kit.lib / "T"), "6", "tiff2jxl", "TIFF_16bits;raw", "", "", "Meus JXL"]


def test_a_count_is_of_the_choice_there_is(kit):
    kit.photos("T/a.tif", "T/in/b.tif").add("T")
    with kit.app.lists.lock:                                                               # nobody can have counted anew
        kit.ask(do="way", ids=[kit.line("T")["id"]], n=0)
        assert kit.line("T")["n"] is None and kit.row(kit.line("T"))["waiting"] and not kit.d["ready"]
    kit.settled()
    assert kit.line("T")["n"] == 1


def test_a_check_without_an_answer_is_made_once_more(kit, monkeypatch):
    kit.photos("a/1.tif").add("a")
    send, n = kit.app.lists.judge.send, []

    def ends(folder, words, done, tell=None):
        n.append(1)
        done({"done": False, "why": "failed", "error": "it ended"}) if len(n) in (1, 3, 4) else send(folder, words, done)
    monkeypatch.setattr(kit.app.lists.judge, "send", ends)
    kit.ask(do="again", ids=[])
    assert kit.settled()["ready"] and len(n) == 2
    kit.ask(do="again", ids=[])
    assert not kit.settled()["ready"] and len(n) == 4 and kit.d["trouble"]["key"] == "make.why.failed"      # twice: then it is said


def test_a_word_of_a_later_jxl_photo(kit, monkeypatch):
    """A reason this window has no sentence for is told in the command's own, on its line or for the whole."""
    kit.photos("a/1.tif", "b/2.tif").add("a", "b")
    for answer in ({"why": "list", "error": "said of all", "problems": [{"why": "back_home", "rows": [2]}]}, {"why": "flags", "error": "a flag undoes it"}):
        monkeypatch.setattr(kit.app.lists.judge, "send", lambda folder, words, done, tell=None, a=answer: done({"done": False, **a}))
        kit.ask(do="again", ids=[])
        d = kit.settled()
        assert not d["ready"]
        if "problems" in answer:
            assert kit.line("b")["why"] == [{"k": "wizard", "a": "said of all"}] and "why" not in kit.line("a") and d["trouble"] is None
        else:
            assert (d["trouble"]["key"], d["trouble"]["what"]) == ("ls.why.wizard", "a flag undoes it")


def test_every_reason_of_the_command_has_a_sentence():
    import re
    from gui import parts
    text, words = (ROOT / "jxl_photo.py").read_text("utf-8").split("# === FOLDER LISTS FOR A PROGRAM")[1], parts.words()
    said = set(re.findall(r'_PresetRefused\(\s*"([a-z_]+)"', text))
    assert len(said) > 12
    for why in said:
        x = lists._told({"why": why, "error": "in its own words"}, "E:\\kit")
        assert x["key"] in words and (x["key"] != "ls.why.wizard" or x["what"] == "in its own words"), why
    assert all(f"ls.why.{k}" in words for k in (*lists.ON_LINE, *lists.WHOLE, "around", "no_answer", "wizard", "alone", "none"))


def test_none_in_the_one_folder(kit):
    kit.photos("T/_EXPORT/AdobeRGB/a.tif", "T/_EXPORT/AdobeRGB/b.tif").add("T")
    kit.way("T", 7, "TIFF16")
    x = kit.line("T")
    assert (x["n"], x["of"], x["else"]) == (0, 2, {"a": "_EXPORT\\TIFF16", "sub": "AdobeRGB", "n": 2, "c": "_EXPORT\\AdobeRGB"})


def test_a_folder_that_is_not_here(kit, monkeypatch):
    kit.photos("2024/a.tif", "2025/b.tif").add("2024", "2025")
    shutil.rmtree(kit.lib / "2025")
    kit.ask(do="again", ids=[kit.line("2025")["id"]])
    d = kit.settled()
    x = kit.line("2025")
    assert (x["s"], x["n"], x["of"]) == ("gone", None, None) and d["ready"] and d["away"]
    kit.photos("2025/b.tif", "2025/c.tif")
    kit.ask(do="again", ids=[x["id"]])
    assert kit.settled() and kit.line("2025")["n"] == 2
    # A program that says nothing: nobody knows, and no line says 0.
    ask = kit.app.lists.planner.ask

    def broken(folder, **q):
        if "2025" in json.dumps(q) and (q["op"] != "room" or silent):
            raise lists.Ended("x")
        return ask(folder, **q)
    silent = []
    monkeypatch.setattr(kit.app.lists.planner, "ask", broken)
    kit.ask(do="again", ids=[x["id"]])
    until(lambda: kit.line("2025")["s"] == "unread")
    assert kit.line("2025")["n"] is None and kit.line("2025")["way"] == NEW
    shutil.rmtree(kit.lib / "2025")
    # Nor does anybody know whether its new folder is free: the line waits, and nothing is saved until it can be told.
    silent.append(1)
    kit.ask(do="again", ids=[x["id"]])
    until(lambda: why(kit, "2025") == ["no_answer"])
    assert not kit.d["ready"]
    silent.clear()
    kit.ask(do="again", ids=[x["id"]])
    assert kit.save() and len(kit.rows(next(iter(kit.presets)))) == 3                    # both lines are in it


# --- what stands against it ---------------------------------------------------------------------------------

def why(kit, name):
    return [w["k"] for w in kit.line(name).get("why", ())]


def test_what_stands_against_a_list(kit):
    import _winapi
    kit.photos("2024/in/a.tif", "2025/b.tif")
    _winapi.CreateJunction(str(kit.lib / "2025"), str(kit.lib / "same"))
    d = kit.add("2024", "2024/in", "2025", "same")
    assert [why(kit, n) for n in ("2024", "in", "2025", "same")] == [["around"], ["inside"], ["twice"], ["twice"]] and not d["ready"]
    assert kit.line("in")["why"][0]["a"] == str(kit.lib / "2024")
    with pytest.raises(calls.Problem):
        kit.ask(do="save", sign=d["sign"], look=False)
    kit.ask(do="out", ids=[kit.line("in")["id"], kit.line("same")["id"]])
    assert kit.settled()["ready"] and not any("why" in x for x in kit.d["lines"]) and not kit.presets


def test_two_photos_on_one_name(kit):
    kit.photos("2024/a.tif", "2024/x/a.tif", "2025/b.tif")
    kit.add("2024", "2025")
    kit.picks.append(kit.lib / "all")
    kit.ask(do="flat", ids=[kit.line("2024")["id"]])
    d = kit.settled()
    assert d["ready"]                                                                      # (only a walk finds it: the save's)
    kit.ask(do="save", sign=d["sign"], look=True)
    until(lambda: not kit.s["doing"])
    w = kit.line("2024")["why"][0]
    assert (w["k"], w["a"], w["b"], w["c"]) == ("one_output", "a.tif", "a.tif", str(kit.lib / "all")) and not kit.presets and kit.s["saved"] is None
    assert not kit.d["ready"] and "why" not in kit.line("2025") and not kit.app.today.busy and made.known(str(kit.own))[0]["steps"] == []
    (kit.lib / "2024" / "x" / "a.tif").rename(kit.lib / "2024" / "x" / "z.tif")             # put right outside: read again, and it can be saved
    kit.ask(do="again", ids=[kit.line("2024")["id"]])
    assert kit.settled()["ready"] and kit.save()


def test_a_save_that_failed_can_be_pressed_again(kit):
    kit.photos("a/1.tif").add("a")
    ask = kit.app.lists.judge.ask
    kit.app.lists.judge.ask = lambda folder, words, tell=None: {"done": False, "why": "busy", "error": "x"}
    d = kit.d
    kit.ask(do="save", sign=d["sign"], look=False)
    until(lambda: not kit.s["doing"])
    assert kit.d["trouble"]["key"] == "make.why.busy" and kit.d["ready"] and not kit.presets
    kit.app.lists.judge.ask = ask
    assert kit.save()


def test_a_line_that_reads_what_another_makes(kit):
    kit.photos("A - JXL masters/a.jxl", "B/b.jxl")
    kit.ask(do="task", task="derive_jxl")
    kit.add("A - JXL masters", "B")
    kit.ask(do="way", ids=[kit.line("B")["id"]], n=None)
    kit.picks.append(kit.lib / "A - JXL masters" / "from B")
    kit.ask(do="to", ids=[kit.line("B")["id"]])
    d = kit.settled()
    if d["ready"]:
        kit.ask(do="save", sign=d["sign"], look=False)
        until(lambda: not kit.s["doing"])
    assert why(kit, "A - JXL masters") == ["feeds"] and not kit.presets


@pytest.mark.parametrize("task,never", [("restore_tiff", (0, 4, 8)), ("derive_jxl", (0, 8))])
def test_ways_that_would_replace_a_photo(kit, task, never):
    kit.photos("M/a.jxl")
    kit.ask(do="task", task=task)
    kit.add("M")
    assert sorted(kit.row(kit.line("M"))["info"]["no"]) == list(never)
    for n in never:
        with pytest.raises(ValueError):
            kit.ask(do="way", ids=[kit.line("M")["id"]], n=n)
    # And if the page or this program ever sent one, jxl-photo's command refuses it.
    x = kit.app.lists.draft.lines[0]
    x.way = {"n": never[0], "sub": "", "to": ""}
    with kit.app.lists.lock:
        kit.app.lists._change(kit.app.lists.draft)
    until(lambda: not kit.d["checking"])
    assert why(kit, "M") == ["way"] and not kit.d["ready"]


def test_a_way_for_all(kit):
    kit.photos("a/_EXPORT/T/1.tif", "b/_EXPORT/T/2.tif", "c/3.tif")
    kit.add("a", "b", "c")
    kit.way("b", 3)
    (kit.lib / "gone").mkdir()
    kit.add("gone")
    shutil.rmtree(kit.lib / "gone")
    kit.ask(do="again", ids=[kit.line("gone")["id"]])
    kit.settled()
    before = {x["name"]: x["way"] for x in kit.d["lines"]}
    kit.ask(do="all", id=kit.line("a")["id"])
    d = kit.settled()
    assert {x["name"]: x["way"]["n"] for x in d["lines"]} == {"a": 7, "b": 7, "c": None, "gone": None}       # c has no such photos: it keeps its way, and says so
    assert d["undo"] == {"changed": [{"n": 1, "from": {"n": 3, "sub": ""}, "to": {"n": 7, "sub": "T"}}], "unfit": ["c", "gone"], "n": 2, "held": [], "held_n": 0}
    kit.ask(do="undo")
    assert {x["name"]: x["way"] for x in kit.settled()["lines"]} == before and kit.d["undo"] is None


# --- saving ---------------------------------------------------------------------------------------------------

def test_saved_as_the_wizard_writes_it(kit):
    kit.photos("a/_EXPORT/T/1.tif", "b/_EXPORT/T/2.tif", "b/_EXPORT/U/3.tif", "c/4.tif", "d/5.tif")
    before = there(kit.lib)
    kit.add("a", "b", "c", "d")
    kit.way("d", 3)
    s = kit.save()
    name = f"{kit.lib.name} - JXL masters"
    assert s == {"name": name, "folders": 4, "photos": 5, "look": False, "changed": False} and kit.s["draft"] is None
    L = str(kit.lib)
    assert kit.rows(name) == [(HEAD + ",ExportMarker,ExportSubfolder,ExportJxlFolder,KeepFolders").split(","), [L + "\\a", L + "\\a", "7", "tiff2jxl", "", "", "T", "", ""], [L + "\\b", L + "\\b", "6", "tiff2jxl", "", "", "", "", ""],
                              [L + "\\c", L + "\\c - JXL masters", "2", "tiff2jxl", "", "", "", "", "yes"], [L + "\\d", L + "\\d\\JXL_16bits", "3", "tiff2jxl", "", "", "", "", ""]]
    f = Path(kit.presets[name]["last_manifest_path"])
    assert f.parent == kit.tmp / "data" / "lists" / "own" and f.read_bytes().startswith(b"\xef\xbb\xbf") and f.read_bytes().endswith(b"\r\n")
    p = kit.presets[name]
    assert (p["last_distance"], p["last_effort"], p["last_expert_flags"], p["last_advanced_options"]["overwrite"]) == (0.1, 7, "--verify-roundtrip", False)
    assert made.known(str(kit.own))[0]["steps"] == [{"preset": name}] and not made.known(str(kit.own))[0]["made"]
    t = kit.app.today.public()["presets"][0]
    assert t["ours"] == "archive_tiff" and not t["made"] and len(t["lines"]) == 4 and not t["fixed"]      # each line has its switch
    assert there(kit.lib) == before


def test_the_recipe(kit):
    kit.photos("M/a.jxl")
    kit.ask(do="task", task="export_jpeg")
    kit.add("M")
    kit.ask(do="set", opts={"quality": 300, "long": 100, "sharpen": "?", "icc": "own", "d": 5})
    assert kit.settled()["opts"] == {"quality": 100, "long": 320, "sharpen": "none", "icc": "own"}
    kit.ask(do="set", opts={"long": 2048, "sharpen": "screen", "icc": "srgb"})
    kit.save()
    head, row = kit.rows("M - JPEG copies")
    assert {k: v for k, v in zip(head, row) if k in ("OutputICC", "Resize", "Sharpen", "Direction")} == {"OutputICC": "sRGB", "Resize": "long:2048", "Sharpen": "screen", "Direction": "jxl2jpeg"}
    kit.ask(do="new")
    kit.add("M")
    kit.ask(do="task", task="archive_tiff")
    kit.ask(do="set", opts={"d": 0.5})
    assert kit.settled()["name"] == "M - JXL copies" and kit.row(kit.line("M"))["out"].endswith("M - JXL copies")     # above 0.3 it is no master


def test_a_press_is_for_what_the_page_says(kit):
    kit.photos("a/1.tif", "b/2.tif").add("a")
    old = kit.d["sign"]
    kit.add("b")
    with pytest.raises(calls.Problem, match="other"):
        kit.ask(do="save", sign=old, look=False)
    assert not kit.presets and not kit.s["doing"] and kit.save()


def test_saving_waits_for_a_run(kit, monkeypatch):
    kit.photos("a/1.tif").add("a")
    sign, lock = kit.d["sign"], routine.Lock()
    assert lock.take()                                                                     # another window at work
    with pytest.raises(calls.Problem, match="run_on"):
        kit.ask(do="save", sign=sign, look=False)
    lock.free()
    monkeypatch.setattr(others, "running", lambda *a, **k: {"pid": 1, "what": "x"})        # the .bat, or a task
    with pytest.raises(calls.Problem, match="run_on"):
        kit.ask(do="save", sign=sign, look=False)
    monkeypatch.undo()
    lock = routine.Lock()
    assert lock.take(0)                                                                    # what was taken to ask is free again
    lock.free()


def test_a_name_that_is_taken(kit):
    kit.photos("a/1.tif")
    kit.write({"presets": {"A - jxl MASTERS": {"last_output_mode": "0", "last_input_dir": "D:\\x"}}})
    d = kit.add("a")
    assert (d["name"], d["free"]) == ("a - JXL masters", "a - JXL masters 2")
    kit.ask(do="name", name="  Meus \"eventos\"\n ")
    d = kit.settled()
    assert d["mine"] and d["name"] == 'Meus "eventos' and not d["free"]                  # as jxl-photo takes it
    kit.ask(do="name", name="")
    assert kit.settled()["free"] == "a - JXL masters 2"
    assert kit.save()["name"] == "a - JXL masters 2" and set(kit.presets) == {"A - jxl MASTERS", "a - JXL masters 2"}


def test_saved_but_not_noted(kit, monkeypatch):
    kit.photos("a/1.tif").add("a")

    def full(*a):
        raise made.NotWritten("x")
    monkeypatch.setattr(made, "change", full)
    s = kit.save(look=True)
    assert s["look"] is False and kit.s["trouble"]["key"] == "ls.not_noted" and not kit.app.today.busy
    assert "a - JXL masters" in kit.presets and kit.app.today.public()["presets"][0]["may"]       # Sync offers to let it run


def test_an_older_jxl_photo(kit, tmp_path, monkeypatch):
    old = tmp_path / "old"
    shutil.copytree(kit.own, old)
    f = old / "jxl_photo.py"
    f.write_text("import sys\nTOOLKIT_VERSION = " + repr(paths.version_of(str(f))) + "\nsys.exit('usage: jxl_photo.py')\n", "utf-8")
    kit.app.today.use(str(old), read=False)
    assert kit.s["can"] is None
    until(lambda: kit.s["can"] is not None)
    assert kit.s["can"] is False and kit.s["folder"] == str(old)


KILLS = ("list", "presets", "noted")


@pytest.mark.parametrize("at", KILLS)
def test_killed_while_it_saves(kit, at, tmp_path):
    """A window of its own is ended, with all it started, at a write of the save."""
    kit.photos("a/1.tif", "b/2.tif")
    kit.app.close()
    code = f"""
import os, sys, time, pathlib
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / "tests")!r}]
from gui import paths, others, lists, made, server, shell, engine
paths.SCRIPTS_DIR = pathlib.Path({str(kit.own)!r}); others.commands = lambda: []
a = server.App(shell.NoShell())
a.shell.pick_files = lambda title, kind='files': [{str(kit.lib / "a")!r}, {str(kit.lib / "b")!r}]
if {at!r} == 'noted':
    def stop(*x): print('here', flush=True); time.sleep(600)
    made.change = stop
a.call('lists', {{'do': 'pick'}})
while not a.lists.public()['draft']['ready']: time.sleep(.02)
print('ready', flush=True)
a.call('lists', {{'do': 'save', 'sign': a.lists.public()['draft']['sign'], 'look': False}})
time.sleep(600)
"""
    wizard = kit.own / "jxl_photo.py"
    if at != "noted":                                                                      # the scripts of this library stop at that write
        text = wizard.read_text("utf-8")
        spot = {"list": "            try:\n                if ours:\n                    _write_note(list_path, data if moved", "presets": "                config.save_config()\n            finally:\n                there = "}[at]
        assert text.count(spot) == 1
        wait = "print('{\"at\": \"row\", \"n\": 77, \"of\": 2}', file=sys.__stdout__, flush=True); time.sleep(600)\n"
        new = {"list": "            " + wait + spot, "presets": "                config.save_config()\n                " + wait + spot.split("\n", 1)[1]}[at]
        wizard.write_text(text.replace(spot, new), "utf-8")
        code = code.replace("time.sleep(600)\n\"\"\"", "").replace("a.call('lists', {'do': 'save'", "tell = a.lists.tell\na.lists.tell = lambda: (a.lists.at or {}).get('n') == 77 and print('here', flush=True) or tell()\na.call('lists', {'do': 'save'")
    p = engine.Child([sys.executable, "-c", code], env=dict(os.environ), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        assert p.p.stdout.readline().strip() == "ready"
        said = []
        t = threading.Thread(target=lambda: said.append(p.p.stdout.readline().strip()), daemon=True)
        t.start()
        t.join(60)
        assert said == ["here"]
    finally:
        p.kill()
        p.p.wait(10)
    # Windows lets go of a killed program's locks a moment after it is gone. A window that looks for a draft in that moment takes
    # it for somebody else's, and does not look again: the draft stays on the disk, and the window after that offers it.
    shelf = drafts.Shelf()
    until(lambda: all(shelf._hold(f.stem) for f in drafts.folder().glob("*.json")), 60)
    shelf.free()
    shutil.copy2(ROOT / "jxl_photo.py", wizard)
    name = f"{kit.lib.name} - JXL masters"
    assert set(kit.presets) == (set() if at == "list" else {name})
    if at != "list":
        assert len(kit.rows(name)) == 3
    kit.app = None
    kit.begin()                                                                            # the next window, when the tab is opened there
    s = {}
    until(lambda: s.update(kit.ask()) or s["draft"] or s["saved"], 60)                     # (while Sync still reads it waits, and the page asks again)
    if at == "list":                                                                       # nothing was written: the list is offered as it was
        assert s["draft"]["restored"] and [x["name"] for x in s["draft"]["lines"]] == ["a", "b"]
        assert kit.save()["name"] == name
    else:                                                                                  # it was: brought to its end, and not made twice
        assert s["draft"] is None and s["saved"]["name"] == name and set(kit.presets) == {name}
    assert made.known(str(kit.own))[0]["steps"] == [{"preset": name}] and not kit.app.today.by_name(name)["why"] and not kit.app.today.busy


# --- and then ---------------------------------------------------------------------------------------------------

def test_from_nothing_to_a_library_that_is_up_to_date(real):
    k = real
    k.photos("2024/a.tif", "2024/Praia/b.tif", "2025/x/_EXPORT/TIFF16/c.tif", "2025/x/raw/d.tif")
    before = there(k.lib)
    k.add("2024", "2025")
    name = k.save(look=True)["name"]
    assert k.s["saved"]["look"]
    until(lambda: not k.app.today.busy, 600)
    r = k.app.today.public()["results"][name]
    assert (r["total"]["todo"], r["total"]["over"], r["ran"]) == (3, 0, False) and there(k.lib) == before      # a look, and nothing else
    assert k.run(name)["word"] == "good"
    assert jxls(k.lib) == ["2024 - JXL masters\\Praia\\b.jxl", "2024 - JXL masters\\a.jxl", "2025\\x\\_EXPORT\\16B_JXL\\c.jxl"]
    assert {f: x for f, x in there(k.lib).items() if f in before} == before
    assert k.look(name) == [{"todo": 0, "over": 0, "same": 3, "err": 0}]


def jxl_of(f, folder, whole):
    """A JXL of a made photo: a master of its pixels, or a packed JPEG."""
    src = jpg(folder / "s.jpg") if whole else folder / "s.png"
    if not whole:
        import numpy as np
        from PIL import Image
        Image.fromarray((np.indices((60, 80)).sum(0)[..., None] * [1, 1, 1]).astype("uint8")).save(src)
    f.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([str(paths.tool("cjxl")), str(src), str(f), "-d", "0", "-e", "1"], capture_output=True, stdin=subprocess.DEVNULL)
    assert p.returncode == 0, p.stderr


@pytest.mark.parametrize("task", list(lists.TASKS))
def test_the_tree_says_what_a_run_makes(real, task):
    """Every kind of work in every way that is offered, in one list: each photo that the page said
    is taken has its file, in the folder that was said, and there is no other new file."""
    k, kind = real, lists.TASKS[task][0]
    ways = [n for n in (None, 8, 0, 3, 1, 5, 4, 2, 6, 7) if n not in lists.cannot(task)]
    for w in ways:
        for i, d in enumerate(("", "in", "_EXPORT/T", "_EXPORT/U")):
            f = k.lib / f"W{w}" / d / f"p{w}_{i}{ {'tiff': '.tif', 'jpeg': '.jpg', 'jxl': '.jxl'}[kind]}"
            tif(f, 40 + i) if kind == "tiff" else jpg(f, i) if kind == "jpeg" else jxl_of(f, k.tmp, task == "recover_jpeg")
    before = there(k.lib)
    k.ask(do="task", task=task)
    k.add(*(f"W{w}" for w in ways))
    for w in ways:
        if w == 2:
            k.picks.append(k.lib / "flat")
            k.ask(do="flat", ids=[k.line("W2")["id"]])
        else:
            k.way(f"W{w}", w, "T" if w == 7 else "")
    k.settled()
    said = {(os.path.normcase(folder), Path(a).stem) for x in k.app.lists.draft.lines for a, folder, _ in x.plan["at"]}
    assert len(said) > 2 * len(ways) and {x["name"]: x["n"] for x in k.d["lines"] if x["way"]["n"] in (0, 1, 6, 7)} == {f"W{n}": m for n, m in ((0, 1), (1, 1), (6, 2), (7, 1)) if n in ways}
    name = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 600)
    assert k.run(name)["word"] == "good", k.app.today.public()["results"][name]
    now = there(k.lib)
    assert {f: x for f, x in now.items() if f in before} == before
    made_ = {(os.path.normcase(str((k.lib / f).parent)), Path(f).stem) for f in now if f not in before and Path(f).name != "checksums.md5"}
    assert made_ == said


def test_somebodys_jxl_is_never_replaced(real):
    """In every way: a JXL that is older than the photo and does not say that it was made here of it."""
    k = real
    k.photos("new/a.tif", "sub/b.tif", "beside/c.tif", "exp/_EXPORT/T/d.tif")
    k.add("new", "sub", "beside", "exp")
    k.way("sub", 3), k.way("beside", 8)
    name = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 600)
    k.run(name)
    outs = ["new - JXL masters/a.jxl", "sub/JXL_16bits/b.jxl", "beside/c.jxl", "exp/_EXPORT/16B_JXL/d.jxl"]
    sources = ["new/a.tif", "sub/b.tif", "beside/c.tif", "exp/_EXPORT/T/d.tif"]
    for f in sources:                                                                      # exported again: ours are replaced without a word
        tif(k.lib / f, 33)
    assert k.look(name)[0]["over"] == 4 and not k.app.today.theirs(name)
    good = subprocess.run([str(paths.tool("cjxl")), str(jpg(k.tmp / "x.jpg")), str(k.tmp / "their.jxl"), "-d", "1", "--lossless_jpeg=0"], capture_output=True, stdin=subprocess.DEVNULL)
    assert good.returncode == 0
    kept = {f: (k.lib / f).read_bytes() for f in outs}
    for f in outs:
        shutil.copyfile(k.tmp / "their.jxl", k.lib / f)
        os.utime(k.lib / f, (time.time() - 5000,) * 2)
    k.look(name)
    assert k.app.today.public()["presets"][0]["theirs"] == {"n": 4, "names": sorted(str(k.lib / f) for f in outs), "unread": ""}
    their = (k.tmp / "their.jxl").read_bytes()
    assert k.run(name)["word"] != "good" and all((k.lib / f).read_bytes() == their for f in outs)
    for f, data in kept.items():
        (k.lib / f).write_bytes(data)
        os.utime(k.lib / f, (time.time() - 5000,) * 2)
    k.look(name)
    assert k.app.today.public()["presets"][0]["theirs"] is None and k.run(name)["word"] == "good"


def test_somebodys_jxl_in_a_line_that_is_off(real):
    k = real
    k.photos("a/1.tif", "b/2.tif")
    k.add("a", "b")
    name = k.save()["name"]
    (k.lib / "b - JXL masters").mkdir()                                                    # (it came there after the save: before, the new folder would have got another name)
    (k.lib / "b - JXL masters" / "2.jxl").write_bytes(b"\xff\x0anot ours")
    os.utime(k.lib / "b - JXL masters" / "2.jxl", (1e9, 1e9))
    k.look(name)
    p = k.app.today.public()["presets"][0]
    assert p["theirs"]
    k.app.call("lines", {"set": [{"name": name, "keys": [p["lines"][1]["key"]], "on": False}]})
    k.look(name)
    assert k.app.today.public()["presets"][0]["theirs"] is None and k.run(name)["word"] == "some"
    assert (k.lib / "a - JXL masters" / "1.jxl").exists() and (k.lib / "b - JXL masters" / "2.jxl").read_bytes() == b"\xff\x0anot ours"


def test_whose_a_jxl_is_that_cannot_be_told(kit, monkeypatch):
    """No answer about the results is no yes: the step waits."""
    kit.photos("a/1.tif").add("a")
    kit.save()

    def broken(self, folder, **q):
        raise lists.Ended("x")
    monkeypatch.setattr(lists.Planner, "ask", broken)
    t = kit.app.today
    assert t.somebodys(t.presets[0]) == {"n": 0, "files": [], "unread": str(kit.lib / "a")}


def test_forgotten(kit):
    kit.photos("a/1.tif").add("a")
    name = kit.save()["name"]
    f = Path(kit.presets[name]["last_manifest_path"])
    before = there(kit.lib)
    a = kit.ask(do="forget", name=name)
    assert a["trouble"] is None and a["saved"] is None and kit.presets == {} and made.known(str(kit.own))[0]["steps"] == [] and f.exists()       # (its file goes a day later)
    assert there(kit.lib) == before
    # One that can't go now stays, and may still run.
    kit.add("a")
    name = kit.save()["name"]
    kit.app.lists.judge.ask = lambda folder, words, tell=None: {"done": False, "why": "busy", "error": "x"} if words["do"] == "forget" else {"done": True, "sum": "x", "list": {"sum": "y"}}
    assert kit.ask(do="forget", name=name)["trouble"]["key"] == "make.why.busy" and made.known(str(kit.own))[0]["steps"] == [{"preset": name}]


def test_a_list_of_the_users_own_is_only_shown(kit):
    kit.photos("a/1.tif")
    f = kit.tmp / "mine.csv"
    f.write_text(f"Source,Destination,Mode,Direction\n{kit.lib / 'a'},,3,tiff2jxl\n", "utf-8")
    kit.write({"presets": {"MASTERS": {"last_output_mode": "99", "last_origin_format": "tiff", "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder", "last_manifest_path": str(f), "last_advanced_options": {"sync": True}}}})
    kit.app.today.use(str(kit.own), read=False)
    kit.app.today.read()
    p = kit.app.today.public()["presets"][0]
    assert p["ours"] == "" and p["list"]["at"]
    was, saved = f.read_bytes(), kit.presets
    with pytest.raises(calls.Problem):
        kit.ask(do="forget", name="MASTERS")
    d = kit.add("a")
    kit.way("a", 3)
    assert kit.row(kit.line("a"))["also"] == ["MASTERS"]                                    # it writes into the same folders: said, and allowed
    kit.save()
    assert f.read_bytes() == was and kit.presets["MASTERS"] == saved["MASTERS"] and len(kit.presets) == 2, d

"""Folder lists: what the check of L2a found, each hole with its test, and the reasons that came
with the mended `list --json`.

  the scripts' settings or the export marker change      every line is asked anew by itself; a press before      test_other_settings_while_the_page_is_open,
    while the window is open, new list or opened one       that is refused; the run goes where the panel says      test_the_run_goes_where_the_panel_says
  packed JPEGs back beside the originals that are there  byte for byte the same: they stay, with their date      test_the_originals_stay_when_their_jpegs_come_back
  2,500 folders dropped; 25 names to leave out           all of them                                             test_nothing_is_cut_without_a_word
  a list of a name that was deleted in the menu          begins with nothing off                                 test_a_new_list_begins_clean
  a list that a second preset runs is to be forgotten    said, in the page's language                            test_a_list_that_two_presets_run
  two folders of one name, one place                     each its own new folder, and that is said               test_two_folders_of_one_name, test_names_while_lines_get_their_ways_one_by_one
  folders this window filled itself                      left out of "one line for each", named; by hand: asked  test_folders_this_window_filled
  "get the JPEGs back" over masters                      those are named, not promised                           test_no_jpeg_in_a_master
  a file there that is older than its photo              is not called "there already"                           test_older_than_its_photo
  TIFFs back where another list has its originals        refused, with that list's name; the other side is told  test_where_another_list_has_its_originals
  a flag of the job that undoes what was chosen          refused, with both values                               test_an_option_that_decides_otherwise
  a job that only simulates                              is only shown                                           test_an_option_that_decides_otherwise
"""
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import calls, lists, parts, toolkit  # noqa: E402
from test_gui_lists import jxl_of, kit, real, tree  # noqa: E402, F401
from test_gui_lists_edit import JOB, Mine, off_now  # noqa: E402
from test_gui_make import jpg, there, tif  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]


def settings(k, d):
    (k.own / toolkit.SETTINGS).write_text(json.dumps(d), "utf-8")


def marker(k, m):
    k.write({**json.loads((k.own / toolkit.CONFIG).read_text("utf-8")), "export_marker": m})


def names(k, line):
    return [n for n, a, b in tree(k.row(k.line(line)))]


@pytest.mark.parametrize("opened", [False, True])
def test_other_settings_while_the_page_is_open(kit, opened, monkeypatch):  # noqa: F811
    monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
    settings(kit, {"jxl_tiff_encoder": {}})
    kit.photos("B/x/_EXPORT/T/c.tif", "B/x/Saida/T/d.tif")
    if opened:
        Mine(kit, text=f"Source,Destination,Mode,Direction\n{kit.lib}\\B,,6,tiff2jxl\n")
        kit.ask(do="open", name="MASTERS")
        kit.ask(do="change", yes=True)
        kit.row(kit.line("B"))
        until(lambda: not kit.row(kit.line("B"))["waiting"])
        kit.settled()
    else:
        kit.add("B")
        kit.way("B", 6)
    assert "  └ 16B_JXL\\" in "\n".join(names(kit, "B")) or any("16B_JXL" in n for n in names(kit, "B"))
    sign = kit.d["sign"]
    with kit.app.lists.lock:                                                               # (nobody else can have noticed before the press)
        settings(kit, {"jxl_tiff_encoder": {"EXPORT_JXL_FOLDER": "JXL prontos"}})
        if not opened:
            with pytest.raises(calls.Problem, match="other"):                             # the press is for what the panel says
                kit.ask(do="save", sign=sign, look=False)
            assert not kit.s["doing"]
    until(lambda: any("JXL prontos" in n for n in names(kit, "B")), 30)                    # and nobody has to ask for it
    kit.settled()
    marker(kit, "Saida")
    until(lambda: any("Saida" in n for n in names(kit, "B")), 30)
    assert not any("_EXPORT" in n for n in names(kit, "B")) and kit.settled()["lines"][0]["n"] == 1


def test_the_run_goes_where_the_panel_says(real, monkeypatch):  # noqa: F811
    k = real
    monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
    settings(k, {"jxl_tiff_encoder": {}})
    k.photos("B/x/_EXPORT/T/c.tif", "B/x/Saida/T/d.tif").add("B")
    settings(k, {"jxl_tiff_encoder": {"EXPORT_JXL_FOLDER": "JXL prontos"}})
    marker(k, "Saida")
    until(lambda: any("Saida" in n for n in names(k, "B")) and any("JXL prontos" in n for n in names(k, "B")), 30)
    name = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 300)
    assert k.run(name)["word"] == "good"
    assert [str(f.relative_to(k.lib)) for f in k.lib.rglob("*.jxl")] == ["B\\x\\Saida\\JXL prontos\\d.jxl"]


@pytest.mark.parametrize("way", [8, 0, 2])
def test_the_originals_stay_when_their_jpegs_come_back(real, way):  # noqa: F811
    k = real
    for i in (1, 2):
        os.utime(jpg(k.lib / "2024" / f"{i}.jpg", i), (time.time() - 86400,) * 2)
    k.ask(do="task", task="archive_jpeg")
    k.add("2024")
    k.way("2024", 8)
    first = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 300)
    assert k.run(first)["word"] == "good"
    before = there(k.lib)
    k.ask(do="new")
    k.ask(do="task", task="recover_jpeg")
    k.add("2024")
    if way == 2:
        k.picks.append(k.lib / "2024")
        k.ask(do="flat", ids=[k.line("2024")["id"]])
    else:
        k.way("2024", way)
    k.settled()
    r = k.row(k.line("2024"))
    assert (r["todo"], r["there"], r["named"]) == (2, 0, 2)                                # (a JPEG names nobody: here it is the original)
    second = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 300)
    k.run(second)
    now = there(k.lib)
    assert {f: x for f, x in now.items() if not f.endswith(".md5")} == {f: x for f, x in before.items() if not f.endswith(".md5")}      # the same bytes, and the same date
    assert k.look(first)[0]["over"] == 0                                                   # so the first list has nothing to do again


def test_nothing_is_cut_without_a_word(kit, monkeypatch):  # noqa: F811
    monkeypatch.setattr(kit.app.lists, "_begin", lambda: None)                             # (only that they come, not their counts)
    kit.app.shell.dropped = lambda names: [str(kit.lib / n) for n in names]
    d = kit.ask(do="pick", names=[f"d{i:04}" for i in range(2000)])["draft"]
    assert len(d["lines"]) == 2000
    for some in (["x"], [f"e{i}" for i in range(2001)]):                                   # one more, or too many at once: none of them, and it is said
        s = kit.ask(do="pick", names=some)
        assert len(s["draft"]["lines"]) == 2000 and s["said"]["out"] == [{"k": "many", "a": "2000"}]
    assert len(kit.ask(do="pick", names=["d0001"])["draft"]["lines"]) == 2000 and [o["k"] for o in kit.s["said"]["out"]] == ["there"]
    kit.ask(do="more", id=d["lines"][0]["id"], leave=[f"n{i}" for i in range(25)])
    assert len(kit.app.lists.draft.lines[0].leave) == 25


def test_a_new_list_begins_clean(kit):  # noqa: F811
    k, t = kit, kit.app.today
    k.photos("a/1.tif", "b/2.tif").add("a", "b")
    name = k.save()["name"]
    t.switch([(name, [t.keys_of(t.by_name(name))[1]], False)])
    k.write({"presets": {}})                                                               # deleted in the menu
    t.read()
    k.ask(do="new")
    k.add("a", "b")
    assert k.save()["name"] == name and off_now(k, name) == [] and not t.entry(name)["off"]


def test_a_list_that_two_presets_run(kit):  # noqa: F811
    kit.photos("a/1.tif").add("a")
    name = kit.save()["name"]
    kit.write({"presets": {**kit.presets, "COPY": kit.presets[name]}})
    kit.app.today.read()
    s = kit.ask(do="forget", name=name)
    assert (s["trouble"]["key"], s["trouble"]["what"], s["trouble"]["said"]) == ("ls.why.shared", "COPY", "") and set(kit.presets) == {name, "COPY"}


def test_two_folders_of_one_name(kit):  # noqa: F811
    kit.photos("X/2024/a.tif", "Y/2024/b.tif", "Z/c.tif").add("X/2024", "Y/2024", "Z")
    kit.picks.append(kit.lib / "place")
    kit.ask(do="to", ids=[x["id"] for x in kit.d["lines"]])
    d = kit.settled()
    r = [kit.row(x) for x in d["lines"]]
    assert [Path(x["out"]).name for x in r] == ["2024 (X) - JXL masters", "2024 (Y) - JXL masters", "Z - JXL masters"] and [x["mixed"] for x in r] == ["2024 - JXL masters", "2024 - JXL masters", ""]
    assert len({r_[1] for r_ in kit.rows(kit.save()["name"])[1:]}) == 3
    # Also where the name is made shorter: copies of two folders of masters of one year.
    kit.photos("W/2024 - JXL masters/a.jxl", "W/2024 - JPEGs as JXL/b.jxl")
    kit.ask(do="new")
    kit.ask(do="task", task="derive_jxl")
    kit.add("W/2024 - JXL masters", "W/2024 - JPEGs as JXL")
    assert sorted(Path(kit.row(x)["out"]).name for x in kit.settled()["lines"]) == ["2024 - JPEGs as JXL - Smaller copies", "2024 - JXL masters - Smaller copies"]


@pytest.mark.parametrize("asked_between", [True, False])
def test_names_while_lines_get_their_ways_one_by_one(asked_between):
    """The new folders' names after each line are those of a list worked out anew, and whoever is
    called otherwise by a newcomer is asked again."""
    d = lists.Draft()
    srcs = [r"P:\a\X\2024", r"P:\Z", r"P:\Y\2024", r"P:\b\X\2024", r"P:\c\X\2024", r"P:\a\X\2024 - JXL masters", r"P:\Q"]
    d.lines = [lists.Line(i, s) for i, s in enumerate(srcs, 1)]
    d.turn = 5
    outs = lambda: {x.id: d.output(x) for x in d.lines if x.way}
    for x in d.lines:
        if asked_between:
            d.names()
        else:
            d.turn += 1                                                                    # nobody has asked since the last change
        before = outs()
        if not asked_between:
            d.turn += 1
        x.way = {"n": None, "sub": "", "to": "P:\\new"}
        again, now = d.proposed(x), outs()
        d.turn += 1
        assert now == outs() and len(set(now.values())) == len(now), x.src
        assert again or all(now[i] == o for i, o in before.items()), x.src
    assert Path(now[2]).name == "Z - JXL masters" and Path(now[7]).name == "Q - JXL masters"


def test_folders_this_window_filled(kit):  # noqa: F811
    kit.photos("2024/a.tif", "2024 - TIFFs/a.tif", "2025/x/2025 - TIFFs/b.tif", "2025/c.tif")
    kit.picks.append(kit.lib)
    kit.ask(do="each")
    d = kit.settled()
    assert [x["name"] for x in d["lines"]] == ["2024", "2025"] and kit.s["said"]["each"]["ours"] == ["2024 - TIFFs"]
    assert kit.row(kit.line("2025"))["back"] == {"2025 - TIFFs": 1} and not kit.row(kit.line("2024"))["made"]
    kit.add("2024 - TIFFs")
    assert kit.row(kit.line("2024 - TIFFs"))["made"]


def test_no_jpeg_in_a_master(real):  # noqa: F811
    k = real
    jxl_of(k.lib / "M" / "a.jxl", k.tmp, False)
    jxl_of(k.lib / "M" / "b.jxl", k.tmp, True)
    k.ask(do="task", task="recover_jpeg")
    k.add("M")
    r = k.row(k.line("M"))
    assert (r["todo"], [(x["why"], [i["name"] for i in x["items"]]) for x in r["left"]]) == (1, [("no_jpeg", ["a.jxl"])]) and "way.left.no_jpeg" in parts.words()


@pytest.mark.parametrize("own", ["own", ""])
def test_older_than_its_photo(kit, own, monkeypatch):  # noqa: F811
    """What is proven to be the photo's own is there, or is made again; of any other nothing is promised."""
    kit.photos("a/1.tif", "a/2.tif", "a/3.tif", "a - JXL masters/1.jxl", "a - JXL masters/2.jxl")
    os.utime(kit.lib / "a - JXL masters" / "1.jxl", (1e9, 1e9))
    monkeypatch.setattr(lists.whose, "all_of", lambda *a: True)
    monkeypatch.setattr(lists.whose, "says", lambda files: [own] * len(files))
    kit.add("a")
    r = kit.row(kit.line("a"))
    assert (r["todo"], r["there"], r["older"], r["named"]) == ((3, 1, 1, 0) if own else (3, 0, 0, 2)) and ("a - JXL masters\\", 0, 2 if own else 1) in tree(r)


# --- the reasons of the mended command --------------------------------------------------------------------------

def test_where_another_list_has_its_originals(kit):  # noqa: F811
    kit.photos("2024/a.tif", "2024/a.jxl", "M/b.jxl").add("2024")
    first = kit.save()["name"]
    kit.ask(do="new")
    kit.ask(do="task", task="restore_tiff")
    kit.add("M")
    kit.picks.append(kit.lib / "2024")
    kit.ask(do="flat", ids=[kit.line("M")["id"]])
    d = kit.settled()
    assert not d["ready"] and kit.line("M")["why"] == [{"k": "other_list", "a": first}]
    assert all(first and "{a}" in w for w in parts.words()["ls.why.other_list"].values())


def test_an_option_that_decides_otherwise(kit):  # noqa: F811
    kit.photos("2024/a.tif")
    Mine(kit, text=f"Source,Destination,Mode,Direction\n{kit.lib}\\2024,,3,tiff2jxl\n", last_expert_flags="--distance 0.3")
    kit.ask(do="open", name="MASTERS")
    assert kit.d["opts"]["d"] == 0.3                                                       # what the run does, not what the job says
    kit.ask(do="like")
    kit.ask(do="set", opts={"d": 0.05})
    kit.settled()
    w = kit.line("2024")["why"]                                                            # (and the first list puts its files there, too)
    assert [x["k"] for x in w] == ["crowded", "undone"] and (w[1]["a"], w[1]["b"]) == ("0.05", "0.3")
    kit.ask(do="drop_draft")
    Mine(kit, "DRY", text=f"Source,Destination,Mode,Direction\n{kit.lib}\\2024,,3,tiff2jxl\n", last_expert_flags="--dry-run")
    kit.ask(do="open", name="DRY")
    assert kit.d["base"]["locked"] == ["dry_run"] and not kit.d["may"] and JOB

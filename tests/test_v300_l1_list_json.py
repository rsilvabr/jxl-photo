#!/usr/bin/env python3
"""3.0.0-dev7 (L1): `jxl_photo.py list --json`, by which jxl-photo's window reads,
checks and saves folder lists.

The file it writes steers runs over a whole library. A list the wizard refuses
is never written, no line is lost without a word, and nobody else's list is
touched: each state of the plan's table has its test here, by names alone (the
photos are empty files). The runs with real photos, the kills and the pipe are
in test_v300_l1_list_runs.py.
"""
import contextlib
import csv
import io
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from test_v300_k2_preset_json import CONFIG, Kit, app, refused  # noqa: F401

D = {"archive_tiff": "tiff2jxl", "archive_jpeg": "jpeg2jxl", "derive_jxl": "jxl2jxl",
     "export_jpeg": "jxl2jpeg", "export_png": "jxl2png", "restore_tiff": "jxl2tiff",
     "recover_jpeg": "jxl2jpeg"}
HEAD = "Source,Destination,Mode,Direction"
# A preset the owner made in the menu: options this command has no word for.
MASTERS = {"last_output_mode": "99", "last_origin_format": "tiff", "last_dest_format": "jxl",
           "last_conversion_type": "jxl_tiff_encoder", "last_distance": 0.05, "last_effort": 7,
           "last_workers": 8, "last_staging": "E:\\staging 作業", "last_overwrite_guard": False,
           "last_input_dir": "D:\\写真", "last_mode_config": {}, "last_expert_flags": "",
           "last_advanced_options": {"overwrite": False, "sync": True}, "saved_at": "2026-01-01 10:00"}


class Lists(Kit):
    def __init__(self, *a):
        super().__init__(*a)
        self.own = self.tmp / "data" / "lists" / "own"
        self.hand = self.tmp / "hand"
        self.hand.mkdir()
        self.mp.setattr(self.w, "RICH_AVAILABLE", False)
        self.mp.setattr(self.w, "console", None)

    def photo(self, *names, text=b""):
        for n in names:
            f = self.lib / n
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(text)
        return self

    def at(self, name):
        return str(self.lib / name)

    def lines(self, raw):
        """Every line that comes out for these bytes, in this process."""
        out = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()) as loose:
            assert self.w._ListSession(io.BytesIO(raw), out).run() == 0
        assert out.getvalue().isascii() and not loose.getvalue()
        return [json.loads(x) for x in out.getvalue().splitlines()]

    def ask(self, **d):
        """(0 done / 2 refused / 1 failed, the answer), as Kit.raw gives it."""
        *_at, a = self.lines(json.dumps({"schema": 1, **d}).encode() + b"\n")
        assert a["schema"] == 1 and (a["done"] or a["why"] and a["error"]), a
        return 0 if a["done"] else 1 if a["why"] == "failed" else 2, a

    def new(self, rows, do="save", **d):
        d = {"name": "L", "task": "archive_tiff", "lists": str(self.own), "rows": rows, **d}
        return self.ask(do=do, **{k: v for k, v in d.items() if v is not Ellipsis})

    def made(self, rows, **d):
        rc, a = self.new(rows, **d)
        assert rc == 0, a
        return a

    def opened(self, name, **d):
        rc, a = self.ask(do="read", preset=name, **d)
        assert rc == 0, a
        return a

    def was(self, name):
        a = self.opened(name)
        return {"preset": a["sum"], "list": a["list"]["sum"]}

    def change(self, preset, rows, do="save", was=None, **d):
        return self.ask(do=do, preset=preset, was=was or self.was(preset), lists=str(self.own), rows=rows, **d)

    def by_hand(self, name, text, folder=None, **session):
        """A preset and its list as a person makes them: outside of `own`."""
        f = (folder or self.hand) / f"{name}.csv"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        had = self.presets() if self.config.exists() else {}
        self.write({**had, name: {**MASTERS, "last_manifest_path": str(f), **session}})
        return f

    def files(self):
        return {**super().files(), **{str(f): f.read_bytes() for f in self.hand.rglob("*") if f.is_file()}}

    def loaded(self, path, task="archive_tiff"):
        """The wizard's own reading of a list: (rows, options of each)."""
        o, d = D[task].split("2")
        opts = []
        with contextlib.redirect_stdout(io.StringIO()):
            return (self.w._PresetProbe(self.w._KeptConfig())._load_manifest_entries(
                str(path), o, d, row_options=opts), opts)


@pytest.fixture
def kit(tmp_path, app, monkeypatch, capsys):  # noqa: F811
    k = Lists(tmp_path, app, monkeypatch, capsys)
    return k.photo("2024/a.tif", "2025/deep/b.tif", "2026 京都 [final]/c.tif", "2026 京都 [final]/x/d.tif")


def words(a):
    return [(p["why"], p["rows"]) for p in a.get("problems", ())]


def table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


# ---- a new list ----------------------------------------------------------------

def test_a_new_list_is_the_wizards_file_and_a_preset(kit):
    y4, y5, y6 = map(kit.at, ("2024", "2025", "2026 京都 [final]"))
    a = kit.made([{"source": y4, "mode": 3}, {"source": y5 + "\\", "mode": 0},
                  {"source": y6, "mode": 2, "output": y6 + " - JXL masters", "keep_folders": True}],
                 name="Fotos - JXL masters", distance=0.1, effort=8, workers=3)
    f = Path(a["list"]["path"])
    assert f == kit.own / "Fotos - JXL masters.csv" and a["name"] == "Fotos - JXL masters"
    raw = f.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\r\n") == raw.count(b"\n") == 4
    assert table(f) == [[*HEAD.split(","), "ExcludeFolders", "KeepFolders"],
                        [y4, y4 + "\\JXL_16bits", "3", "tiff2jxl", "", ""],
                        [y5, y5, "0", "tiff2jxl", "", ""],
                        [y6, y6 + " - JXL masters", "2", "tiff2jxl", "", "yes"]]
    p = kit.presets()["Fotos - JXL masters"]
    assert p["schema"] == 2 and p["job"]["mode"] == 99 and p["job"]["manifest_path"] == str(f)
    assert (p["last_distance"], p["last_effort"], p["last_workers"]) == (0.1, 8, 3)
    assert p["last_expert_flags"] == "--verify-roundtrip"       # masters are always checked
    b = kit.opened("Fotos - JXL masters", lists=str(kit.own))
    times = {k: b["list"].pop(k) for k in ("changed", "made")}
    assert all(abs(t - time.time()) < 60 for t in times.values())
    assert (b["sum"], b["list"]) == (a["sum"], {**a["list"], "form": "ok"})
    assert b["ours"] is True and b["kept"] == b["locked"] == b["differ"] == []
    assert b["recipe"] == {"distance": 0.1, "effort": 8, "workers": 3} and b["task"] == "archive_tiff"
    assert b["rows"] == [{"n": 1, "source": y4, "mode": 3}, {"n": 2, "source": y5, "mode": 0},
                         {"n": 3, "source": y6, "mode": 2, "output": y6 + " - JXL masters",
                          "keep_folders": True}]


def test_keep_folders_is_a_column_only_where_a_line_needs_it(kit):
    """An older version refuses a list that has it."""
    a = kit.made([{"source": kit.at("2024"), "mode": 2, "output": kit.at("o"), "keep_folders": False}])
    assert "KeepFolders" not in table(a["list"]["path"])[0]


@pytest.mark.parametrize("task,words_,row,cells", [
    ("derive_jxl", {"size": 3072, "icc": "sRGB", "sharpen": "screen", "distance": 1.0},
     {"mode": 5}, ["sRGB", "long:3072", "screen", "", ""]),
    ("export_jpeg", {"quality": 90, "icc": "AdobeRGB"}, {"mode": 1}, ["AdobeRGB", "", "", "", ""]),
    ("export_png", {"sharpen": "none"}, {"mode": 3}, ["", "", "", "", ""]),
    ("restore_tiff", {"workers": 2}, {"mode": 3, "exclude": ["old", "x y"]}, ["old;x y"]),
    ("recover_jpeg", {}, {"mode": 8}, ["", "", "", "", ""]),
    ("archive_jpeg", {"effort": 9}, {"mode": 3}, []),
    ("archive_tiff", {}, {"mode": 7, "subfolder": "TIFF16", "folder": "MEU"}, ["", "", "TIFF16", "MEU"])])
def test_every_kind_of_work(kit, task, words_, row, cells):
    kit.photo("K/a.jxl", "K/_EXPORT/TIFF16/a.tif", "K/b.jpg")
    a = kit.made([{"source": kit.at("K"), **row}], task=task, **words_)
    head, line = table(a["list"]["path"])
    assert line[4:] == cells and line[3] == D[task] and len(head) == len(line)
    b = kit.opened("L")
    assert b["task"] == task and {**b["recipe"], **words_} == b["recipe"] and b["kept"] == []
    assert b["rows"] == [{"n": 1, "source": kit.at("K"), **row}]


def policies(kit, name):
    """What the runs of this list are told to do with a master that lost something before."""
    w, config = kit.w, kit.w._KeptConfig()
    b = w._ListSession(None, None)._base(config, kit.presets(), name)
    cmds, said = w._list_commands(config, name, b.saved, b.whole)
    assert cmds, said
    return {tuple(c[c.index(f) + 1] for f in ("--on-downgrade", "--on-regeneration") if f in c) for c in cmds}


def test_smaller_copies_are_made_of_masters_that_lost_something_before(kit):
    """The window's Convert makes them, so its list does, too; a copy in the whole size is left to the rules."""
    kit.photo("K/a.jxl", "M/b.jxl")
    rows = [{"source": kit.at("K"), "mode": 3}]
    kit.made(rows, name="SMALL", task="derive_jxl", size=2048, icc="sRGB")
    kit.made(rows, name="WHOLE", task="derive_jxl", size=0, icc="sRGB")
    kit.made(rows, name="UNSAID", task="derive_jxl", icc="sRGB")
    convert = {("convert", "convert")}
    assert policies(kit, "SMALL") == convert and convert.isdisjoint(policies(kit, "WHOLE") | policies(kit, "UNSAID"))
    for name in ("SMALL", "WHOLE", "UNSAID"):
        assert kit.opened(name)["kept"] == []               # it is what a new list has, and no option of somebody's
    # Another size, or a line more: as it was. From smaller to whole, and back: with it.
    assert kit.change("SMALL", [{"n": 1}, {"source": kit.at("M"), "mode": 3}])[0] == 0 and policies(kit, "SMALL") == convert
    rc, a = kit.change("SMALL", [{"n": 1}, {"n": 2}], size=1000)
    assert (rc, a["writes"]) == (0, ["list"]) and policies(kit, "SMALL") == convert
    assert kit.change("SMALL", [{"n": 1}, {"n": 2}], size=0)[0] == 0 and policies(kit, "SMALL") == policies(kit, "WHOLE")
    assert kit.change("WHOLE", [{"n": 1}], size=500)[0] == 0 and policies(kit, "WHOLE") == convert
    assert kit.ask(do="save", like="UNSAID", name="LIKE", was=kit.was("UNSAID"), lists=str(kit.own), size=500, rows=[{"n": 1}])[0] == 0
    assert policies(kit, "LIKE") == convert and convert.isdisjoint(policies(kit, "UNSAID"))


def test_the_policies_of_a_persons_preset_stay_theirs(kit):
    kit.photo("K/a.jxl", "M/b.jxl")
    job = {"last_origin_format": "jxl", "last_dest_format": "jxl", "last_conversion_type": "jxl_recompress",
           "last_advanced_options": {"sync": True, "on_downgrade": "skip"}}
    kit.by_hand("HIS", f"{HEAD},Resize\r\n{kit.at('K')},,3,jxl2jxl,long:2048\r\n", **job)
    was = kit.presets()["HIS"]
    assert kit.opened("HIS")["kept"] == ["on_downgrade", "overwrite_guard", "staging"]
    for more in ({"size": 1000}, {"size": 0}):
        rc, a = kit.change("HIS", [{"n": 1}], yes=True, **more)
        assert (rc, a["writes"]) == (0, ["list"]) and kit.presets()["HIS"] == was, a


def test_a_long_list_asks_the_disk_once_for_each_folder(kit, monkeypatch):
    """5,000 lines: each folder of them and of their results is looked up once in a check, not once for each pair of lines."""
    w, asked = kit.w, []
    monkeypatch.setattr(w._common, "_real_key", lambda p: asked.append(1) or os.path.normcase(str(p)))
    w._place.cache_clear()
    some = [f"P:\\x\\{i}" for i in range(5000)]
    for _ in range(3):
        for p in some:
            w._place(p)
    assert len(asked) == len(some)
    w._place.cache_clear()


def test_a_distance_of_0_is_the_wizards_lossless_kind(kit):
    kit.made([{"source": kit.at("2024"), "mode": 3}], distance=0)
    assert kit.presets()["L"]["last_conversion_type"] == "jxl_tiff_encoder_lossless"
    rc, a = kit.change("L", [{"n": 1}], distance=0.1)
    assert rc == 0 and a["writes"] == ["preset"]
    p = kit.presets()["L"]
    assert p["last_conversion_type"] == p["job"]["options"]["conversion_type"] == "jxl_tiff_encoder"


def test_a_taken_name_gets_a_number_and_is_said_by_check(kit):
    kit.by_hand("Masters", HEAD + "\r\n")
    rows = [{"source": kit.at("2024"), "mode": 3}]
    assert kit.new(rows, do="check", name="masters")[1]["name"] == "masters 2"
    a = kit.made(rows, name="masters")
    assert a["name"] == "masters 2" and set(kit.presets()) == {"Masters", "masters 2"}


@pytest.mark.parametrize("task,sub", [("archive_tiff", "TIFF16"), ("restore_tiff", "16B_JXL"),
                                      ("derive_jxl", "16B_JXL"), ("export_jpeg", "16B_JXL"),
                                      ("archive_jpeg", "JPEG")])
@pytest.mark.parametrize("mode", [1, 3, 4, 5, 6, 7])
def test_the_same_bytes_as_auto_mode(kit, monkeypatch, task, sub, mode):
    """Auto Mode's own list for a tree, and this command's for the same lines."""
    ext = {"archive_tiff": ".tif", "archive_jpeg": ".jpg"}.get(task, ".jxl")
    kit.photo(f"T/Praia/_EXPORT/{sub}/a{ext}", f"T/Vila, 1/b{ext}", f"T/旅 TIFF [x]/c{ext}")
    w = kit.w
    an = w.FolderAnalyzer(kit.lib / "T", *D[task].split("2"), "_EXPORT")
    menu = w._PresetProbe(w._KeptConfig())
    with monkeypatch.context() as m, contextlib.redirect_stdout(io.StringIO()):
        m.setattr(w, "SCRIPT_DIR", kit.tmp)
        theirs = Path(menu._generate_manifest(an, an.analyze(), mode))
    lines = table(theirs)[1:]
    assert lines
    if (task, mode) == ("restore_tiff", 4):
        return                              # never by this command
    a = kit.made([{"source": x[0], "mode": int(x[2])} for x in lines], task=task)
    assert Path(a["list"]["path"]).read_bytes() == theirs.read_bytes()


# ---- what is refused, and on which lines ------------------------------------------

@pytest.mark.parametrize("rows,want", [
    ([("2024", 3), ("2025", 3), ("2024", 6)], [("twice", [1, 3])]),
    ([("2025", 3), ("2024", 0), ("2025/deep", 3)], [("inside", [3, 1])]),
    ([("2025/deep", 3), ("2025", 3)], [("inside", [1, 2])]),
    ([("2024", 3), ("2024", 3), ("2025", 3), ("2025/deep", 0)], [("twice", [1, 2]), ("inside", [4, 3])]),
    ([("2024", 7)], [("subfolder", [1])]),
    ([("2024", 3), ("2025", 7, {"subfolder": "TIFF16", "folder": "TIFF16"})], [("folder_name", [2])]),
    ([("2024", 6, {"folder": "a_EXPORT"})], [("folder_name", [1])]),
    ([("2024", 6, {"folder": "a:b"})], [("folder_name", [1])]),
    ([("2025", 2, {"output": "2025/new", "keep_folders": True})], [("output_inside", [1])]),
    ([("2024", 2, {"output": "o"}), ("2026 京都 [final]", 2, {"output": "o"}), ("same", 2, {"output": "o"})],
     [("one_output", [1, 3])]),
    ([("same2", 2, {"output": "o"})], [("one_output", [1])]),
    ([("2025", 2, {"output": "o"}), ("o", 3)], [("feeds", [2, 1])])])
def test_the_wizards_refusals_have_a_word_and_their_lines(kit, rows, want):
    kit.photo("same/a.tif", "same2/x/a.tif", "same2/y/a.tif", "o/z.tif")
    rows = [{"source": kit.at(s), "mode": m, **{k: kit.at(v) if k == "output" else v
                                               for d in more for k, v in d.items()}}
            for s, m, *more in rows]
    before = kit.files()
    a = refused(kit, kit.new(rows), "list")
    assert words(a) == want and a["more"] == 0
    assert kit.files() == before
    # Without the walk over the folders the last two cannot be known, and the
    # answer says so.
    rc, a = kit.new(rows, do="check")
    if want[0][0] in ("one_output", "feeds"):
        assert rc == 0 and a["walk"] is False
        rc, a = kit.new(rows, do="check", walk=True)
    assert rc == 2 and words(a) == want and kit.files() == before


@pytest.mark.parametrize("task,mode,why", [
    ("restore_tiff", 0, "way"), ("restore_tiff", 4, "way"), ("restore_tiff", 8, "way"),
    ("derive_jxl", 0, "way"), ("derive_jxl", 8, "way"), ("restore_tiff", 3, ""), ("derive_jxl", 4, ""),
    ("export_jpeg", 0, ""), ("export_jpeg", 8, ""), ("archive_tiff", 8, "")])
def test_ways_that_would_replace_a_photo(kit, task, mode, why):
    """The wizard accepts a TIFF back beside its JXL; this command never does."""
    kit.photo("K JXL/a.jxl", "K JXL/a.tif", "J/b.jxl", "J/b.tif")
    rows = [{"source": kit.at("J"), "mode": 3}, {"source": kit.at("K JXL"), "mode": mode}]
    rc, a = kit.new(rows, task=task)
    assert (rc, words(a)) == ((2, [(why, [2])]) if why else (0, [])), a


def test_a_copy_into_its_own_folder(kit):
    """The wizard runs it once; the second time it would replace JXLs in place."""
    kit.photo("K/a.jxl")
    row = {"source": kit.at("K"), "mode": 2, "output": kit.at("K/small")}
    assert words(refused(kit, kit.new([row], task="derive_jxl", icc="sRGB"), "list")) == [
        ("output_inside", [1])]


def test_a_whole_drive(kit):
    root = kit.lib.anchor
    rows = [{"source": kit.at("2024"), "mode": 3}, {"source": root, "mode": 0},
            {"source": kit.at("2025"), "mode": 2, "output": root}]
    a = refused(kit, kit.new(rows), "list")
    assert [p for p in words(a) if p[0] == "drive_root"] == [("drive_root", [2]), ("drive_root", [3])]


def test_a_junction_is_the_folder_it_leads_to(kit):
    if os.name != "nt":
        pytest.skip("junctions are Windows'")
    subprocess.run(["cmd", "/c", "mklink", "/J", kit.at("link"), kit.at("2024")], check=True,
                   capture_output=True)
    rows = [{"source": kit.at("2024"), "mode": 3}, {"source": kit.at("link"), "mode": 3}]
    assert words(refused(kit, kit.new(rows), "list")) == [("twice", [1, 2])]
    os.rmdir(kit.at("link"))


def test_a_new_gate_of_the_wizard_counts_by_itself(kit, monkeypatch):
    w = kit.w
    monkeypatch.setattr(w, "_GATE_RULES", (*w._GATE_RULES, ("x", frozenset({"manifest"}),
                        lambda menu, wf, ctx: menu._print_error("not on a Friday") or True)))
    a = refused(kit, kit.new([{"source": kit.at("2024"), "mode": 3}]), "list")
    assert words(a) == [("wizard", [])] and a["error"] == "not on a Friday"
    assert not kit.config.exists() and not kit.own.exists()


def test_a_command_that_is_not_what_was_asked_for(kit, monkeypatch):
    build = kit.w._PresetProbe.build_child_cmd
    monkeypatch.setattr(kit.w.InteractiveMenu, "build_child_cmd",
                        lambda self, *a, **k: [*build(self, *a, **k), "--delete-source"])
    a = refused(kit, kit.new([{"source": kit.at("2024"), "mode": 3}]), "list")
    assert words(a) == [("wizard", [1])]


def test_a_folder_that_is_not_there_does_not_stop_a_save(kit):
    away = next(f"{c}:\\Fotos" for c in "QXYZWVUTSRPONMLKJ" if not os.path.exists(f"{c}:\\"))
    rows = [{"source": kit.at("1999"), "mode": 3}, {"source": kit.at("2024"), "mode": 3},
            {"source": away, "mode": 2, "output": kit.at("o")}]
    a = kit.made(rows)
    assert words(a) == [("gone", [1, 3])] and len(table(a["list"]["path"])) == 4
    a = kit.made([rows[0]], name="all gone")
    assert words(a) == [("gone", [1])]


def test_a_share_that_does_not_answer_changes_nothing_and_is_asked_once(kit, monkeypatch):
    w, go, asked = kit.w, threading.Event(), []
    monkeypatch.setattr(w, "_FOLDER_ANSWER_S", 0.4)
    exists = os.path.exists

    def slow(p):
        if str(p).upper().startswith("\\\\DEAD"):
            asked.append(p)
            go.wait(20)
        return exists(p)
    monkeypatch.setattr(w.os.path, "exists", slow)
    q = json.dumps({"schema": 1, "do": "save", "name": "L", "task": "archive_tiff", "lists": str(kit.own),
                    "rows": [{"source": kit.at("2024"), "mode": 3}, {"source": "\\\\dead\\p\\1", "mode": 3},
                             {"source": "\\\\DEAD\\p\\2", "mode": 3}]}).encode() + b"\n"
    before, began = kit.files(), time.monotonic()
    a, b = [x for x in kit.lines(q + q) if "done" in x]
    assert time.monotonic() - began < 5 and len(asked) == 1
    assert a["why"] == b["why"] == "no_answer" and a["rows"] == b["rows"] == [2, 3]
    assert a["drives"] == ["\\\\DEAD\\P"] and kit.files() == before
    go.set()


# ---- the question -----------------------------------------------------------------

def test_what_it_can_do(kit):
    a, = kit.lines(b'{"schema": 1}\n')
    assert a["do"] == ["read", "check", "save", "forget"] and set(a["tasks"]) == set(D)


@pytest.mark.parametrize("line", [b"\n", b"{\n", b"[]\n", b"null\n", b"\xff\n", b'{"a": NaN}\n',
                                  b'{"schema": 1, "schema": 1}\n', b"[" * 100000 + b"\n"])
def test_a_question_that_is_none_and_the_next_one(kit, line):
    a, b = kit.lines(line + b'{"schema": 1}\n')
    assert (a["done"], a["why"]) == (False, "request") and b["done"]


def test_a_question_of_8_mb_and_a_longer_one(kit):
    limit = kit.w._LIST_LIMIT
    long = b'{"schema": 1, "do": "' + b"x" * limit + b'"}\n'
    a, b = kit.lines(long + b'{"schema": 1}\n')
    assert a["why"] == "request" and "8 MB" in a["error"] and b["done"]
    a, b = kit.lines((b'{"schema": 1}' + b" " * limit)[:limit - 1] + b"\n" + b'{"schema": 1}\n')
    assert a["done"] and b["done"]


ROW = {"source": "{2024}", "mode": 3}


@pytest.mark.parametrize("change,why,word", [
    ({"do": "delete"}, "value", "do"), ({"do": None}, "value", "do"), ({"do": ["save"]}, "value", "do"),
    ({"schema": 2}, "value", "schema"), ({"schema": ...}, "missing", "schema"),
    ({"name": ...}, "missing", "name"), ({"lists": ...}, "missing", "lists"),
    ({"task": ...}, "missing", "task"), ({"rows": ...}, "missing", "rows"),
    ({"task": "reencode_jpeg"}, "value", "task"), ({"task": ["archive_tiff"]}, "value", "task"),
    ({"name": "-x"}, "value", "name"), ({"name": "x" * 41}, "value", "name"),
    ({"name": "\ud800"}, "value", "name"), ({"lists": "own"}, "value", "lists"),
    ({"distance": -1}, "value", "distance"), ({"distance": True}, "value", "distance"),
    ({"quality": 90}, "word", "quality"), ({"size": 100}, "word", "size"),
    ({"icc": "sRGB"}, "word", "icc"), ({"walk": False}, "word", "walk"),
    ({"without": [1]}, "word", "without"), ({"like": "L"}, "missing", "was"),
    ({"was": {"preset": "x"}, "like": "L"}, "value", "was"),
    ({"preset": "L", "like": "M", "was": {"preset": "", "list": ""}}, "word", "like"),
    ({"overwrite": True}, "word", "overwrite"), ({"expert_flags": ""}, "word", "expert_flags"),
    ({"delete_source": False}, "word", "delete_source"),
    ({"rows": {}}, "value", "rows"), ({"rows": [1]}, "value", "rows"),
    ({"rows": [ROW, {"mode": 3}]}, "missing", "source"), ({"rows": [ROW, {**ROW, "mode": ...}]}, "missing", "mode"),
    ({"rows": [ROW, {"n": 1}]}, "word", "n"), ({"rows": [ROW, {**ROW, "mode": 9}]}, "value", "mode"),
    ({"rows": [ROW, {**ROW, "mode": True}]}, "value", "mode"),
    ({"rows": [ROW, {**ROW, "source": "D:\\a\\..\\b"}]}, "value", "source"),
    ({"rows": [ROW, {**ROW, "source": "2024"}]}, "value", "source"),
    ({"rows": [ROW, {**ROW, "source": "D:\\a\nb"}]}, "value", "source"),
    ({"rows": [ROW, {**ROW, "output": "D:\\x"}]}, "word", "output"),
    ({"rows": [ROW, {**ROW, "mode": 2}]}, "missing", "output"),
    ({"rows": [ROW, {**ROW, "mode": 2, "output": "D:\\a?"}]}, "value", "output"),
    ({"rows": [ROW, {**ROW, "keep_folders": True}]}, "word", "keep_folders"),
    ({"rows": [ROW, {**ROW, "mode": 6, "subfolder": "x"}]}, "word", "subfolder"),
    ({"rows": [ROW, {**ROW, "folder": "x"}]}, "word", "folder"),
    ({"rows": [ROW, {**ROW, "exclude": ["a;b"]}]}, "value", "exclude"),
    ({"rows": [ROW, {**ROW, "exclude": "a"}]}, "value", "exclude"),
    ({"rows": [ROW, {**ROW, "marker": "x"}]}, "word", "marker"),
    ({"rows": []}, "empty", None)], ids=lambda c: ascii(c)[:60] if isinstance(c, dict) else None)
def test_a_wrong_word_or_value(kit, change, why, word):
    d = {"do": "save", "name": "L", "task": "archive_tiff", "lists": str(kit.own), "rows": [ROW], **change}
    if isinstance(d["rows"], list):
        d["rows"] = [{k: v.replace("{2024}", kit.at("2024")) if isinstance(v, str) else v
                      for k, v in r.items() if v is not ...} if isinstance(r, dict) else r for r in d["rows"]]
    if d["schema" if "schema" in d else "do"] is ...:
        line = {k: v for k, v in d.items() if v is not ...}
        a, = kit.lines(json.dumps(line).encode() + b"\n")
    else:
        a = kit.ask(**{k: v for k, v in d.items() if v is not ...})[1]
    assert (a["done"], a["why"], a.get("word")) == (False, why, word), a
    assert not isinstance(change.get("rows"), list) or len(change["rows"]) < 2 or a["rows"] == [2]
    assert not kit.config.exists() and not kit.own.exists()


def test_a_newer_question_ends_a_check_and_never_a_save(kit, monkeypatch):
    w = kit.w
    ask = {"schema": 1, "do": "check", "task": "archive_tiff", "rows": [{"source": kit.at("2024"), "mode": 3}]}
    save = {**ask, "do": "save", "name": "L", "lists": str(kit.own)}
    session = []
    make = w._ListSession.__init__
    monkeypatch.setattr(w._ListSession, "__init__", lambda s, *a: (make(s, *a), session.append(s))[0])
    build = w._ListProbe.build_child_cmd

    def slow(self, *a, **k):            # long enough for the next line to come
        end = time.monotonic() + 5
        while not session[-1].asked.qsize() and time.monotonic() < end:
            time.sleep(0.01)
        return build(self, *a, **k)
    monkeypatch.setattr(w._ListProbe, "build_child_cmd", slow)
    said = [x for x in kit.lines(b"".join(json.dumps(x).encode() + b"\n" for x in (ask, save, ask)))
            if "done" in x]
    assert [(x["done"], x.get("why")) for x in said] == [(False, "dropped"), (True, None), (True, None)]
    assert "L" in kit.presets()


def test_it_says_which_line_it_is_at(kit, monkeypatch):
    clock = iter(range(0, 10 ** 6))
    for i in range(5):
        kit.photo(f"many/{i}/x{i}.tif")
    monkeypatch.setattr(kit.w.time, "monotonic", lambda: next(clock))
    rows = [{"source": kit.at(f"many/{i}"), "mode": 2, "output": kit.at("o")} for i in range(5)]
    q = {"schema": 1, "do": "save", "name": "L", "task": "archive_tiff", "lists": str(kit.own), "rows": rows}
    *at, a = kit.lines(json.dumps(q).encode() + b"\n")
    assert a["done"] and at == [{"at": "row", "n": n, "of": 5} for n in range(1, 6)]


def test_the_window_goes_away_in_the_middle_of_a_save(kit, monkeypatch):
    """The first word of how far it is reaches nobody: nothing is written."""
    class Gone(io.StringIO):
        def write(self, _text):
            raise BrokenPipeError
    clock = iter(range(0, 10 ** 6))
    monkeypatch.setattr(kit.w.time, "monotonic", lambda: next(clock))
    q = {"schema": 1, "do": "save", "name": "L", "task": "archive_tiff", "lists": str(kit.own),
         "rows": [{"source": kit.at("2024"), "mode": 3}]}
    assert kit.w._ListSession(io.BytesIO(json.dumps(q).encode() + b"\n"), Gone()).run() == 1
    assert not kit.config.exists() and not kit.own.exists()


# ---- open ---------------------------------------------------------------------------

def test_a_list_of_the_menu_is_read_with_all_that_is_in_it(kit):
    y = kit.at("2024")
    f = kit.by_hand("MASTERS", f"SOURCE,destination,Mode,Direction,ExportMarker,ExportSubfolder,ExcludeFolders\r\n"
                    f"# the good ones\r\n{y},,7.0,TIFF2JXL,_OUT,TIFF16,\r\n\r\n,,,\r\n"
                    f"{kit.at('2025')},{kit.at('x')},0,tiff2jxl\r\nrel,,3,,,,a; b\r\n")
    a = kit.opened("MASTERS", lists=str(kit.own))
    assert a["rows"] == [
        {"n": 1, "source": y, "mode": 7, "subfolder": "TIFF16", "other": {"ExportMarker": "_OUT"}},
        {"n": 2, "source": kit.at("2025"), "mode": 0, "other": {"Destination": kit.at("x")}},
        {"n": 3, "source": str(kit.hand / "rel"), "mode": 3, "exclude": ["a", "b"]}]
    assert a["recipe"] == {"distance": 0.05, "effort": 7, "workers": 8}
    assert a["kept"] == ["overwrite_guard", "staging"] and a["ours"] is False and a["locked"] == []
    assert a["list"]["form"] == "old" and a["list"]["path"] == str(f)       # one Direction is missing


def test_lines_that_differ_in_size_keep_theirs(kit):
    kit.photo("A/a.jxl", "B/b.jxl")
    kit.by_hand("C", f"{HEAD},OutputICC,Resize,Sharpen\r\n{kit.at('A')},,3,jxl2jxl,srgb,long:2048,\r\n"
                f"{kit.at('B')},,3,jxl2jxl,sRGB,50%,none\r\n", last_origin_format="jxl",
                last_conversion_type="jxl_recompress")
    a = kit.opened("C")
    assert a["recipe"]["icc"] == "sRGB" and a["recipe"]["sharpen"] == "none" and a["differ"] == ["size"]
    assert [r["other"] for r in a["rows"]] == [{"Resize": "long:2048"}, {"Resize": "50%"}]
    rc, b = kit.ask(do="save", like="C", name="D", was=kit.was("C"), lists=str(kit.own), size=1000,
                    rows=[{"n": 1}, {"n": 2}, {"source": kit.at("2024"), "mode": 3}])
    assert rc == 0, b
    assert [x[5] for x in table(b["list"]["path"])[1:]] == ["long:2048", "50%", "long:1000"]


FORMS = {
    "semicolon": lambda t: t.replace(",", ";").encode("utf-8-sig"),
    "tab": lambda t: t.replace(",", "\t").encode("utf-8-sig"),
    "utf16": lambda t: t.replace(",", "\t").encode("utf-16"),
    "one_cell": lambda t: "".join(f'"{x}"\r\n' for x in t.splitlines()).encode("utf-8-sig"),
}


@pytest.mark.parametrize("header", [True, False])
@pytest.mark.parametrize("form", list(FORMS))
def test_what_excel_makes_of_a_list_is_read_and_mended(kit, form, header):
    """Refused by the wizard, or taken for folders that do not exist. Another list,
    or one of the window's own, is written in the right form."""
    y = kit.at("2024"), kit.at("2026 京都 [final]")
    text = (f"{HEAD}\r\n" if header else "") + "".join(f"{p},,3,tiff2jxl\r\n" for p in y)
    f = kit.by_hand("M", FORMS[form](text))
    a = kit.opened("M")
    assert a["list"]["form"] == form and [r["source"] for r in a["rows"]] == list(y)
    assert [r["mode"] for r in a["rows"]] == [3, 3]
    before = f.read_bytes()
    rc, b = kit.ask(do="save", like="M", name="N", was=kit.was("M"), lists=str(kit.own),
                    rows=[{"n": 1}, {"n": 2}])
    assert rc == 0 and f.read_bytes() == before
    assert [e[:3] for e in kit.loaded(b["list"]["path"])[0]] == [(p, p, 3) for p in y]
    f = kit.by_hand("OWN", FORMS[form](text), folder=kit.own)
    rc, b = kit.change("OWN", [{"n": 1}, {"n": 2}])
    assert rc == 0 and b["writes"] == ["list"] and Path(b["list"]["path"]) == f
    assert [e[0] for e in kit.loaded(f)[0]] == list(y) and kit.opened("OWN")["list"]["form"] == "ok"


def test_folders_with_commas_and_a_semicolon_are_no_other_form(kit):
    y = kit.photo("a;b, c/x.tif").at("a;b, c")
    kit.made([{"source": y, "mode": 3}])
    a = kit.opened("L")
    assert a["list"]["form"] == "ok" and a["rows"][0]["source"] == y


def test_an_old_code_page_is_refused_and_a_file_that_is_not_there(kit):
    kit.by_hand("A", f"{HEAD}\r\n{kit.at('São')},,3,tiff2jxl\r\n".encode("cp932", "replace") + b"\xe3\r\n")
    refused(kit, kit.ask(do="read", preset="A"), "letters")
    f = kit.by_hand("B", HEAD)
    f.unlink()
    a = refused(kit, kit.ask(do="read", preset="B"), "gone")
    assert a["file"] == str(f) and a["sum"] == kit.w._preset_sum("B", kit.presets()["B"])
    refused(kit, kit.ask(do="read", preset="b"), "no_preset")
    kit.write({"ONE": {**MASTERS, "last_output_mode": "3"}})
    refused(kit, kit.ask(do="read", preset="ONE"), "no_list")


@pytest.mark.parametrize("text,form", [
    ("Source,Destination,Mode,Direction,Resise\r\nD:\\a,,3,tiff2jxl,x\r\n", "refused"),
    ("Source,Destination,Mode,Direction\r\nD:\\a,,7.5,tiff2jxl\r\n", "refused"),
    ("\r\nSource,Destination,Mode,Direction\r\nD:\\a,,3,tiff2jxl\r\n", "refused"),
    ("Source,Destination,Mode,Direction\r\n# nothing\r\n", "empty"), ("", "empty"),
    ("sep=,\r\nSource,Destination,Mode,Direction\r\nD:\\a,,3,tiff2jxl\r\n", "ok"),
    ("D:\\a\r\n", "old")])
def test_the_form_is_the_wizards_reading(kit, text, form):
    kit.by_hand("X", text)
    a = kit.opened("X")
    assert a["list"]["form"] == form and bool(a["list"].get("said")) is (form == "refused")


@pytest.mark.parametrize("change,why", [
    ({"last_advanced_options": {"delete_source": True}}, "deletes"), ({"last_delete_skipped": True}, "deletes"),
    ({"last_expert_flags": "--effort 3 --delete-source"}, "deletes"),
    ({"last_advanced_options": {"move_originals": True}}, "moves"),
    ({"last_expert_flags": "--overwrite"}, "replaces"), ({"last_expert_flags": "--dry-run"}, "dry_run")])
def test_a_preset_that_deletes_is_shown_and_no_list_is_made_from_it(kit, change, why):
    f = kit.by_hand("M", f"{HEAD}\r\n{kit.at('2024')},,3,tiff2jxl\r\n", folder=kit.own, **change)
    assert why in kit.opened("M")["locked"]
    before = kit.files()
    refused(kit, kit.change("M", [{"n": 1, "mode": 6}]), why)
    refused(kit, kit.ask(do="save", like="M", name="N", was=kit.was("M"), lists=str(kit.own),
                         rows=[{"n": 1}]), why)
    assert kit.files() == before and f.exists()


# ---- save as another ------------------------------------------------------------------

ODD = [
    ("SOURCE,DESTINATION,MODE,DIRECTION,EXCLUDEFOLDERS\r\n{a},,3,tiff2jxl,old\r\n", "upper case"),
    ("Source,Destination,Mode,Direction\n# first\n{a},,3,tiff2jxl\n\n{b},,6,tiff2jxl", "LF, no end"),
    ("{a},,3,tiff2jxl\r\n#note,x,9.5\r\n,,,\r\n{b},,0,tiff2jxl\r\n", "no header"),
    ("Source,Destination,Mode,Direction,ExcludeFolders,ExportMarker\r\n{a},,3\r\n{b},,6,tiff2jxl,,_OUT\r\n", "short"),
    ("Source,Destination,Mode,Direction\r\nsub\\one,,3,tiff2jxl\r\nsub\\two,out,0,tiff2jxl\r\n", "relative"),
    ('Source,Destination,Mode,Direction,ExcludeFolders\r\n"{a}, x",,3,tiff2jxl,"a;b, c"\r\n', "a comma"),
    ("Source,Destination\r\n{a}\r\n{b}\r\n", "one column"), ("Source,Destination\r\n{a},{a}\\_EXPORT\r\n{b},\r\n", "old")]


@pytest.mark.parametrize("text", [t for t, _name in ODD], ids=[name for _t, name in ODD])
def test_saved_as_another_the_wizard_reads_the_same(kit, text):
    y = kit.at("2024"), kit.at("2025")
    f = kit.by_hand("M", text.format(a=y[0], b=y[1]))
    before = f.read_bytes()
    n = len(kit.opened("M")["rows"])
    old, opts = kit.loaded(f)
    rc, a = kit.ask(do="save", like="M", name="N", was=kit.was("M"), lists=str(kit.own),
                    rows=[{"n": i + 1} for i in range(n)])
    assert rc == 0, a
    new, opts2 = kit.loaded(a["list"]["path"])
    assert [e[:2] for e in new] == [e[:2] for e in old] and opts2 == opts
    assert all(m == (o if o is not None else m) and m is not None for (_s, _d, m), (_a, _b, o) in zip(new, old))
    raw = Path(a["list"]["path"]).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\n") == raw.count(b"\r\n")
    assert raw.count(b"#") == before.count(b"#") and f.read_bytes() == before
    # the preset is his, with another list and nothing else
    p, q = kit.presets()["M"], kit.presets()["N"]
    differ = {k for k in {*p, *q} if p.get(k) != q.get(k)}
    assert differ == {"last_manifest_path", "saved_at"} and q["last_overwrite_guard"] is False


def test_an_unknown_column_is_never_dropped_in_silence(kit):
    kit.by_hand("M", f"{HEAD},Resise\r\n{kit.at('2024')},,3,tiff2jxl,x\r\n")
    assert kit.opened("M")["rows"][0]["other"] == {"Resise": "x"}
    a = refused(kit, kit.ask(do="save", like="M", name="N", was=kit.was("M"), lists=str(kit.own),
                             rows=[{"n": 1}]), "list")
    assert words(a) == [("wizard", [])] and "Resise" in a["error"]


def test_options_of_the_job_a_new_column_would_take_away(kit):
    """The job makes sRGB copies, its list has no such column. A column of sizes
    says "none" for every line with an empty cell: the old ones get their own."""
    kit.photo("A/a.jxl", "B/b.jxl", "C/c.jxl")
    kit.by_hand("C", f"{HEAD}\r\n{kit.at('A')},,3,jxl2jxl\r\n{kit.at('B')},,3,jxl2jxl\r\n",
                last_origin_format="jxl", last_conversion_type="jxl_recompress",
                last_advanced_options={"sync": True, "output_icc": "sRGB", "resize_mode": "long",
                                       "resize_value": 2000})
    a = kit.opened("C")
    assert (a["recipe"]["icc"], a["recipe"]["size"], a["kept"]) == (
        "sRGB", 2000, ["output_icc", "overwrite_guard", "resize_mode", "staging"])

    def of(rows, **d):
        rc, a = kit.ask(do="save", like="C", name="D", was=kit.was("C"), lists=str(kit.own), rows=rows, **d)
        assert rc == 0, a
        b = kit.opened(a["name"])
        return b["recipe"].get("icc"), b["recipe"].get("size"), table(a["list"]["path"])[0][4:]
    three = [{"n": 1}, {"n": 2}, {"source": kit.at("C"), "mode": 3}]
    assert of(three) == ("sRGB", 2000, [])
    assert of(three, size=1000) == ("sRGB", 1000, ["Resize"])
    assert of(three, icc="", size=2000) == ("", 2000, ["OutputICC"])


def test_a_size_without_a_word_stays_with_the_old_lines(kit):
    """Half the size, said by the job: a new line with another size needs the column,
    and an empty cell in it would give the old lines their full size. In a person's
    list that would write lines nobody asked to change: refused."""
    kit.photo("A/a.jxl", "B/b.jxl")
    job = {"last_origin_format": "jxl", "last_conversion_type": "jxl_recompress",
           "last_advanced_options": {"sync": True, "resize_mode": "percent", "resize_value": 50.0}}
    text = f"{HEAD}\r\n{kit.at('A')},,3,jxl2jxl\r\n"
    rows = [{"n": 1}, {"source": kit.at("B"), "mode": 3}]
    f = kit.by_hand("OWN", text, folder=kit.own, **job)
    assert kit.opened("OWN")["differ"] == ["size"]
    assert kit.change("OWN", rows, size=1000)[0] == 0
    f = kit.presets()["OWN"]["last_manifest_path"]          # (smaller copies: the job changes too)
    assert [x[4] for x in table(f)] == ["Resize", "50%", "long:1000"]
    kit.by_hand("HIS", text, **job)
    before = kit.files()
    refused(kit, kit.change("HIS", rows, size=1000, yes=True), "column")
    assert kit.files() == before
    assert kit.change("HIS", rows, yes=True)[0] == 0        # the new one as the others are
    assert kit.opened("HIS")["differ"] == ["size"]


# ---- a job's own flags: what the run does, not what the fields say -----------------------

FLAGS = [       # (kind of work, the job's flags, words for all, words of line 1, what the run does)
    ("archive_tiff", "--distance 2", {"distance": 0.3}, {}, {"distance": 2.0}),
    ("archive_tiff", "--effort 3", {"effort": 8}, {}, {"effort": 3}),
    ("archive_tiff", "--workers 1", {"workers": 5}, {}, {"workers": 1}),
    ("archive_tiff", "--exclude-folders zz", {}, {"exclude": ["b"]}, {"exclude": ["zz"]}),
    ("archive_tiff", "--export-subfolder T", {}, {"mode": 7, "subfolder": "S"}, {"subfolder": "T"}),
    ("archive_tiff", "--export-jxl-folder X", {}, {"mode": 6, "folder": "Y"}, {"folder": "X"}),
    ("archive_tiff", "--keep-folders", {}, {"mode": 2, "output": "{o}", "keep_folders": False}, {"keep_folders": True}),
    ("derive_jxl", "--distance=3", {"distance": 0.3}, {}, {"distance": 3.0}),
    ("derive_jxl", "--output-icc AdobeRGB", {"icc": "sRGB"}, {}, {"icc": "AdobeRGB"}),
    ("derive_jxl", "--output-icc AdobeRGB", {"icc": ""}, {}, {"icc": "AdobeRGB"}),
    ("derive_jxl", "--resize-long 500", {"size": 100}, {}, {"size": 500}),
    ("derive_jxl", "--resize-long 500", {"size": 0}, {}, {"size": 500}),
    ("derive_jxl", "--resize-percent 50", {"size": 0}, {}, {"size": None}),
    ("derive_jxl", "--sharpen print", {"sharpen": "screen"}, {}, {"sharpen": "print"}),
    ("export_jpeg", "--quality 50", {"quality": 95}, {}, {"quality": 50}),
    ("export_jpeg", "--to-srgb", {"icc": "AdobeRGB"}, {}, {"icc": "sRGB"}),
    ("export_jpeg", "--icc-profile AdobeRGB", {"icc": "sRGB"}, {}, {"icc": "AdobeRGB"}),
    ("export_jpeg", "--export-jpeg-folder X", {}, {"mode": 6, "folder": "Y"}, {"folder": "X"}),
    ("restore_tiff", "--exclude-folders zz", {}, {"exclude": ["b"]}, {"exclude": ["zz"]}),
    ("archive_jpeg", "--effort 2", {"effort": 9}, {}, {"effort": 2})]


@pytest.mark.parametrize("task,flags,recipe,row,runs", FLAGS, ids=[f"{f[0]} {f[1]} {i}" for i, f in enumerate(FLAGS)])
def test_what_the_jobs_flags_decide_is_told_and_never_said_to_be_done(kit, task, flags, recipe, row, runs):
    ext = {"archive_tiff": "tif", "archive_jpeg": "jpg"}.get(task, "jxl")
    kit.photo(f"a/1.{ext}", f"a/_EXPORT/T/2.{ext}", f"b/2.{ext}")
    o, d = D[task].split("2")
    row = {k: kit.at("o") if v == "{o}" else v for k, v in row.items()}
    f = kit.by_hand("H", f"{HEAD}\r\n{kit.at('a')},,3,{D[task]}\r\n{kit.at('b')},,3,{D[task]}\r\n", last_origin_format=o,
                    last_dest_format=d, last_conversion_type=kit.w._TASK_BY_ID[task][4][0], last_expert_flags=flags)
    before = kit.files()
    r = kit.opened("H")
    assert r["flags"] == flags and "expert_flags" in r["kept"]
    word, held = next(iter(runs.items()))
    if word in ("icc", "size", "sharpen") and held is None:
        assert r["differ"] == [word]
    elif word in kit.w._LIST_RECIPE:
        assert r["recipe"][word] == held
    elif word == "exclude":
        assert all(x["exclude"] == held for x in r["rows"])
    for do in ("check", "save"):
        a = refused(kit, kit.change("H", [{"n": 1, **row}, {"n": 2}], do=do, yes=True, **recipe), "list")
        want = {**recipe, **row}[word]
        assert a["problems"] == [{"why": "undone", "rows": [1] if row else [1, 2], "word": word, "asked": want,
                                  "runs": held, "n": [1] if row else [1, 2]}], a
        rc, a = kit.ask(do=do, like="H", name="N", was=kit.was("H"), lists=str(kit.own),
                        rows=[{"n": 1, **row}, {"n": 2}], **recipe)
        assert rc == 2 and words(a) == [("undone", [1] if row else [1, 2])]
    assert kit.files() == before
    # What the run does already is no change, and what is not asked for no matter.
    if held is not None and word in kit.w._LIST_RECIPE:
        rc, a = kit.change("H", [{"n": 1}, {"n": 2}], yes=True, **runs)
        assert rc == 0 and a["changed"] is False and kit.files() == before, a
    rc, a = kit.change("H", [{"n": 1, "mode": 1}, {"n": 2}], yes=True)
    assert rc == 0 and f.read_bytes().count(b",1," + D[task].encode()) == 1, a


def test_every_word_that_can_be_asked_is_told_by_the_run(kit):
    w = kit.w
    kit.made([{"source": kit.at("2024"), "mode": 3}])
    config, presets = w._KeptConfig(), kit.presets()
    b = w._ListSession(None, None)._base(config, presets, "L")
    cmds, _said = w._list_commands(config, "L", b.saved, b.whole)
    told = set(w._run_words(cmds[0], b.run))
    assert told == (set(w._LIST_RECIPE) | set(w._LIST_ROW_WORDS)) - {"n"}
    assert set(w._LIST_WORDS) == set(w._LIST_RECIPE) | {
        "schema", "do", "preset", "lists", "was", "like", "name", "task", "rows", "without", "walk", "yes"}


def test_a_scripts_own_setting_decides_too(kit, monkeypatch):
    kit.photo("a/1.jxl")
    monkeypatch.setattr(sys.modules["jxl_recompressor"], "OUTPUT_ICC", "AdobeRGB")
    row = [{"source": kit.at("a"), "mode": 3}]
    a = refused(kit, kit.new(row, task="derive_jxl", icc=""), "list")
    assert [(p["why"], p["word"], p["runs"]) for p in a["problems"]] == [("undone", "icc", "AdobeRGB")]
    assert kit.new(row, task="derive_jxl", icc="sRGB")[0] == 0


def test_a_line_whose_folder_is_away_is_asked_too(kit):
    kit.by_hand("H", f"{HEAD}\r\n{kit.at('1999')},,3,tiff2jxl\r\n", last_expert_flags="--distance 2")
    assert kit.opened("H")["recipe"]["distance"] == 2.0
    assert words(refused(kit, kit.change("H", [{"n": 1}], distance=0.1, yes=True), "list")) == [("undone", [1])]


def test_a_size_that_a_line_did_not_take_is_said(kit):
    kit.photo("a/1.jxl", "b/1.jxl", "c/1.jxl")
    kit.by_hand("H", f"{HEAD},Resize\r\n{kit.at('a')},,3,jxl2jxl,50%\r\n{kit.at('b')},,3,jxl2jxl,50%\r\n",
                last_origin_format="jxl", last_conversion_type="jxl_recompress")
    for more in ([], [{"source": kit.at("c"), "mode": 3}]):
        for do in ("check", "save"):
            rc, a = kit.change("H", [{"n": 1}, {"n": 2}, *more], do=do, size=1000, yes=True)
            assert rc == 0 and a["kept_own"] == [{"word": "size", "rows": [1, 2]}], a
    assert [x[4] for x in table(kit.hand / "H.csv")[1:]] == ["50%", "50%", "long:1000"]


# ---- what comes back among the originals -------------------------------------------------

@pytest.mark.parametrize("out,keep,why", [
    ("M", False, "way"), ("M", True, "way"), ("M/back", False, "way"), ("M/back", True, "way"), (".", False, "way"),
    ("link", False, "way"), ("link/x", True, "way"), ("SUBST", False, "way"), ("back", True, ""), ("M back", False, "")])
def test_a_tiff_never_comes_back_into_its_jxls_folder(kit, out, keep, why):
    kit.photo("M/1.jxl", "M/x/2.jxl")
    if os.name != "nt" and out.startswith(("link", "SUBST")):
        pytest.skip("Windows' spellings")
    subprocess.run(["cmd", "/c", "mklink", "/J", kit.at("link"), kit.at("M")], check=True, capture_output=True)
    dest = "\\\\localhost\\" + kit.at("M").replace(":", "$", 1) if out == "SUBST" else os.path.normpath(kit.at(out))
    rows = [{"source": kit.at("2024"), "mode": 3}, {"source": kit.at("M"), "mode": 2, "output": dest, "keep_folders": keep}]
    try:
        for do in ("check", "save"):
            rc, a = kit.new(rows, do=do, task="restore_tiff")
            assert rc == (2 if why else 0) and (not why or (why, [2]) in words(a)), a
        # and by a relative line of a person's list, saved as another
        if why and not out.startswith(("link", "SUBST")):
            f = kit.by_hand("H", f"{HEAD}\r\nM,{out},2,jxl2tiff\r\n", folder=kit.lib, last_origin_format="jxl",
                            last_dest_format="tiff", last_conversion_type="jxl_tiff_decoder")
            assert words(refused(kit, kit.ask(do="save", like="H", name="N", was=kit.was("H"), rows=[{"n": 1}],
                                              lists=str(kit.own)), "list")) == [(why, [1])]
            f.unlink()
    finally:
        os.rmdir(kit.at("link"))


MASTER_LISTS = {    # the list of the masters: (mode, output or subfolder)
    "beside": "{P},,8,tiff2jxl,,", "in a subfolder": "{P},,3,tiff2jxl,,", "in a folder of its own": "{P},{M},2,tiff2jxl,,yes",
    "of the export folders": "{P},,7,tiff2jxl,TIFF16,"}


@pytest.mark.parametrize("masters", list(MASTER_LISTS))
def test_a_tiff_never_comes_back_where_another_list_reads(kit, masters):
    """The next run of that list would make a new master from it."""
    kit.photo("P/1.tif", "P/x/_EXPORT/TIFF16/2.tif", "M/1.jxl", "M/x/_EXPORT/TIFF16/2.jxl", "P/x/_EXPORT/16B_JXL/2.jxl")
    text = MASTER_LISTS[masters].format(P=kit.at("P"), M=kit.at("M"))
    kit.by_hand("MASTERS", f"{HEAD},ExportSubfolder,KeepFolders\r\n{text}\r\n")
    exports = masters == "of the export folders"

    def of(source, mode, out="", keep=True, **more):
        row = {"source": kit.at(source), "mode": mode, **({"output": kit.at(out), "keep_folders": keep} if out else {}), **more}
        rc, a = kit.new([{"source": kit.at("2025"), "mode": 1}, row], do="check", task="restore_tiff")
        return "" if rc == 0 else [(p["why"], p["rows"], p.get("preset")) for p in a["problems"]]
    hit = [("other_list", [2], "MASTERS")]
    assert of("M", 2, "P") == hit                                       # where they came from
    assert of("M", 2, "P/x/_EXPORT/TIFF16", keep=False) == hit
    assert of("M", 2, "P/new") == ("" if exports else hit)              # a folder that list reads
    assert of("M", 2, "P - back") == "" and of("M", 3) == "" and of("M", 5) == ""
    # In the decoder's own folders, which the encoder passes over
    assert of("P", 3) == "" and of("P/x", 6) == "" and of("P/x", 1) == ""


@pytest.mark.parametrize("masters,ways", [((3, "P"), (1, 3, 5, 6, 7)), ((8, "P"), (1, 3, 5, 6, 7)), ((0, "P/ev"), ()),
                                          ((7, "P"), ())])
def test_tiffs_that_come_back_below_a_masters_folder_are_said(kit, masters, ways):
    """In a folder of their own they replace no master; its next run makes a second JXL
    of each. Said, on both sides, and saved. (What really happens: the check's b2_pairs.)"""
    kit.photo("P/ev/1.tif", "P/ev/JXL_16bits/1.jxl", "P/ev/_EXPORT/16B_JXL/2.jxl")
    mode, source = masters
    kit.by_hand("MASTERS", f"{HEAD},ExportSubfolder\r\n{kit.at(source)},,{mode},tiff2jxl,{'TIFF16' if mode == 7 else ''}\r\n")
    at = kit.at("P/ev/JXL_16bits")
    for way in (1, 2, 3, 5, 6, 7):
        row = {"source": kit.at("P/ev") if way in (6, 7) else at, "mode": way,
               **({"output": kit.at("back"), "keep_folders": True} if way == 2 else {}),
               **({"subfolder": "16B_JXL"} if way == 7 else {})}
        rc, a = kit.new([{"source": kit.at("2025"), "mode": 3}, row], do="check", task="restore_tiff")
        assert rc == 0, a
        assert a["problems"] == ([{"why": "second", "rows": [2], "preset": "MASTERS"}] if way in ways else []), (way, a)


def test_a_folder_beside_each_of_the_jxls_is_below_too(kit):
    """Way 5 from the top: the TIFFs lie beside every folder of JXLs below it."""
    kit.photo("P/ev/1.tif", "P/ev/JXL_16bits/1.jxl")
    kit.by_hand("MASTERS", f"{HEAD}\r\n{kit.at('P')},,3,tiff2jxl\r\n")
    rc, a = kit.new([{"source": kit.at("P"), "mode": 5}], do="check", task="restore_tiff")
    assert rc == 0 and a["problems"] == [{"why": "second", "rows": [1], "preset": "MASTERS"}]


@pytest.mark.parametrize("mode,sub", [(6, ""), (7, "TIFF16"), (3, "")])
def test_below_the_export_marker_nothing_is_made_twice(kit, mode, sub):
    """Masters in 6 or 7, their JXLs brought back from _EXPORT or below: the encoder passes
    over the decoder's folders there. (In 3 it does not: the control.)"""
    kit.photo("P/ev/_EXPORT/TIFF16/1.tif", "P/ev/_EXPORT/16B_JXL/1.jxl")
    kit.by_hand("MASTERS", f"{HEAD},ExportSubfolder\r\n{kit.at('P')},,{mode},tiff2jxl,{sub}\r\n")
    for at in ("P/ev/_EXPORT", "P/ev/_EXPORT/16B_JXL", "P/ev", "P"):
        for way in (1, 3, 5, 6):
            rc, a = kit.new([{"source": kit.at(at), "mode": way}], do="check", task="restore_tiff")
            assert rc == 0 and ([p["why"] for p in a["problems"]] == ["second"]) is (mode == 3), (at, way, a)


def test_the_masters_hear_of_second_jxls_too(kit):
    kit.photo("P/1.tif", "P/JXL_16bits/1.jxl")
    kit.by_hand("BACK", f"{HEAD}\r\n{kit.at('P/JXL_16bits')},,3,jxl2tiff\r\n", last_origin_format="jxl",
                last_dest_format="tiff", last_conversion_type="jxl_tiff_decoder")
    rc, a = kit.new([{"source": kit.at("2024"), "mode": 3}, {"source": kit.at("P"), "mode": 3}])
    assert rc == 0 and a["problems"] == [{"why": "second", "rows": [2], "preset": "BACK"}]


def test_the_flags_of_the_other_job_count_too(kit):
    """Its list names no subfolder, its expert flags do: they are what it reads."""
    kit.photo("P/_EXPORT/TIFF16/1.tif", "P/_EXPORT/web/1.tif", "M/1.jxl")
    row = {"source": kit.at("M"), "mode": 2}
    for flags, hit in (("--export-subfolder TIFF16", True), ("--export-subfolder web", False),
                       ("--export-subfolder TIFF16 --export-marker _OUT", False)):
        kit.by_hand("MASTERS", f"{HEAD}\r\n{kit.at('P')},,7,tiff2jxl\r\n", last_expert_flags=flags)
        rc, a = kit.new([{**row, "output": kit.at("P/_EXPORT/TIFF16")}], do="check", task="restore_tiff")
        assert (words(a) == [("other_list", [1])]) is hit is (rc == 2), (flags, a)


def test_another_list_that_names_the_decoders_folder_itself(kit):
    kit.photo("M/1.jxl", "M/TIFF_16bits/1.tif", "E/_EXPORT/J/1.jxl")
    kit.by_hand("A", f"{HEAD}\r\n{kit.at('M/TIFF_16bits')},,0,tiff2jxl\r\n")
    kit.by_hand("B", f"{HEAD},ExportSubfolder\r\n{kit.at('E')},,7,tiff2jxl,16B_TIFF\r\n")
    rows = [{"source": kit.at("M"), "mode": 3}, {"source": kit.at("E"), "mode": 6}]
    a = refused(kit, kit.new(rows, task="restore_tiff"), "list")
    assert [(p["why"], p["rows"], p["preset"]) for p in a["problems"]] == [("other_list", [1], "A"), ("other_list", [2], "B")]


def test_a_preset_of_one_folder_and_one_that_cannot_be_read(kit):
    kit.photo("M/1.jxl")
    kit.write({"ONE": {**MASTERS, "last_output_mode": "8", "last_input_dir": kit.at("2024")},
               "LOST": {**MASTERS, "last_manifest_path": str(kit.hand / "gone.csv")}})
    row = {"source": kit.at("M"), "mode": 2, "keep_folders": True}
    a = refused(kit, kit.new([{**row, "output": kit.at("2024")}], task="restore_tiff"), "list")
    assert a["problems"] == [{"why": "other_list", "rows": [1], "preset": "ONE"}]
    rc, a = kit.new([{**row, "output": kit.at("back")}], task="restore_tiff")
    assert rc == 0 and a["unread"] == ["LOST"]


def test_copies_among_another_lists_masters_and_the_usual_chain(kit):
    kit.photo("P/1.tif", "M/1.jxl", "disk 2/1.jxl")
    a = kit.made([{"source": kit.at("P"), "mode": 2, "output": kit.at("M"), "keep_folders": True}], name="MASTERS")
    assert a["unread"] == []
    copy = {"source": kit.at("disk 2"), "mode": 2, "keep_folders": True}
    a = refused(kit, kit.new([{**copy, "output": kit.at("M")}], task="derive_jxl", size=100), "list")
    assert a["problems"] == [{"why": "other_list", "rows": [1], "preset": "MASTERS"}]
    kit.made([{**copy, "source": kit.at("M"), "output": kit.at("web")}], name="WEB", task="derive_jxl", size=100)
    assert kit.change("MASTERS", [{"n": 1}, {"source": kit.at("2025"), "mode": 3}])[0] == 0     # feeds WEB: as it should
    back = {**copy, "source": kit.at("web"), "output": kit.at("M")}
    assert words(refused(kit, kit.new([back], task="derive_jxl", size=50), "list")) == [("other_list", [1])] * 2


def test_a_list_of_masters_hears_that_tiffs_come_back_into_it(kit):
    """Both were saved in the menu, or the other one first: said, and not refused,
    or nobody could add a year to the masters."""
    kit.photo("P/1.tif", "P/JXL_16bits/1.jxl")
    kit.by_hand("BACK", f"{HEAD}\r\n{kit.at('P/JXL_16bits')},{kit.at('P')},2,jxl2tiff\r\n", last_origin_format="jxl",
                last_dest_format="tiff", last_conversion_type="jxl_tiff_decoder")
    rc, a = kit.new([{"source": kit.at("2024"), "mode": 3}, {"source": kit.at("P"), "mode": 3}])
    assert rc == 0 and a["problems"] == [{"why": "circle", "rows": [2], "preset": "BACK"}]


# ---- change one of the window's ------------------------------------------------------

@pytest.fixture
def mine(kit):
    """A list of the window's, with what a person's hand may have left in it."""
    y = [kit.at(n) for n in ("2024", "2025", "2026 京都 [final]")]
    kit.made([{"source": p, "mode": 3} for p in y], name="L", distance=0.1)
    f = kit.own / "L.csv"
    text = f.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    head, *lines = text.splitlines()
    f.write_text("\n".join([head.upper(), "# Japan", lines[0] + ",", "", "#two", lines[1], lines[2]]),
                 encoding="utf-8", newline="")
    kit.f = f
    return kit


def test_only_the_changed_line_of_the_file_differs(mine):
    was = mine.f.read_bytes().split(b"\n")
    preset = mine.presets()["L"]
    rc, a = mine.change("L", [{"n": 1, "mode": 3}, {"n": 2, "mode": 6}, {"n": 3}])
    assert rc == 0 and a["writes"] == ["list"] and Path(a["list"]["path"]) == mine.f, a
    now = mine.f.read_bytes().split(b"\n")
    assert [i for i, (x, y) in enumerate(zip(was, now)) if x != y] == [5] and len(was) == len(now)
    assert now[5].decode().startswith(f"{mine.at('2025')},{mine.at('2025')},6,tiff2jxl")
    assert mine.presets()["L"] == preset                    # the preset is not touched at all
    assert a["sum"] == mine.opened("L")["sum"]


def test_a_new_column_changes_the_header_and_its_line(mine):
    was = mine.f.read_bytes().split(b"\n")
    rc, a = mine.change("L", [{"n": 1}, {"n": 2, "mode": 7, "subfolder": "TIFF16"}, {"n": 3}])
    now = mine.f.read_bytes().split(b"\n")
    assert rc == 0 and [i for i, (x, y) in enumerate(zip(was, now)) if x != y] == [0, 5], a
    assert mine.opened("L")["rows"][1]["subfolder"] == "TIFF16"


def test_lines_come_go_and_change_places_and_no_comment_is_lost(mine):
    rc, a = mine.change("L", [{"n": 3}, {"source": mine.at("2027"), "mode": 3}, {"n": 2}], without=[1])
    assert rc == 0, a
    assert [r["source"] for r in mine.opened("L")["rows"]] == [
        mine.at(n) for n in ("2026 京都 [final]", "2027", "2025")]
    text = mine.f.read_text(encoding="utf-8")
    assert text.index("2027") < text.index("# Japan") < text.index("#two") < text.index("2025")


@pytest.mark.parametrize("rows,more,why,what", [
    ([{"n": 1}, {"n": 3}], {}, "lost", {"n": [2]}), ([], {"without": [1, 2, 3]}, "empty", {}),
    ([{"n": 1}, {"n": 1}, {"n": 2}, {"n": 3}], {}, "value", {"word": "n", "rows": [1, 2]}),
    ([{"n": 1}, {"n": 2}, {"n": 3}], {"without": [3]}, "value", {"word": "n", "rows": [3]}),
    ([{"n": 1}, {"n": 2}], {"without": [3, 4]}, "value", {"word": "without"}),
    ([{"n": 1}, {"n": 2}, {"n": 3}, {"n": 4}], {}, "value", {"word": "n", "rows": [4]}),
    ([{"n": 0}, {"n": 1}, {"n": 2}, {"n": 3}], {}, "value", {"word": "n", "rows": [1]}),
    ([{"n": 1, "source": "D:\\other"}, {"n": 2}, {"n": 3}], {}, "word", {"word": "source", "rows": [1]}),
    ([{"n": 1}, {"n": 2, "mode": 2}, {"n": 3}], {}, "missing", {"word": "output", "rows": [2]}),
    ([{"n": 1}, {"n": 2}, {"n": 3}], {"name": "M"}, "value", {"word": "name"}),
    ([{"n": 1}, {"n": 2}, {"n": 3}], {"task": "archive_jpeg"}, "value", {"word": "task"})])
def test_a_line_is_never_lost_by_a_slip_of_the_page(mine, rows, more, why, what):
    before = mine.files()
    for do in ("check", "save"):
        a = refused(mine, mine.change("L", rows, do=do, **more), why)
        assert {k: a[k] for k in what} == what
    assert mine.files() == before


def test_a_refusal_names_the_old_numbers_too(mine):
    a = refused(mine, mine.change("L", [{"n": 3}, {"source": mine.at("2025"), "mode": 3}, {"n": 2}],
                                  without=[1]), "list")
    assert a["problems"] == [{"why": "twice", "rows": [2, 3], "n": [None, 2]}]


def test_the_cells_a_new_mode_has_no_use_for_are_named(kit):
    kit.photo("K/_OUT/T/a.tif")
    kit.by_hand("L", f"{HEAD},ExportMarker,ExportSubfolder,ExportJxlFolder\r\n"
                f"{kit.at('K')},,7,tiff2jxl,_OUT,T,NEW\r\n{kit.at('2025')},,3,tiff2jxl,,,\r\n", folder=kit.own)
    rc, a = kit.change("L", [{"n": 1, "mode": 3}, {"n": 2}])
    assert rc == 0 and a["emptied"] == [{"rows": [1], "columns": [
        "ExportSubfolder", "ExportMarker", "ExportJxlFolder"]}]
    assert kit.opened("L")["rows"][0] == {"n": 1, "source": kit.at("K"), "mode": 3}


def test_only_the_recipe_leaves_the_list_as_it_is(mine):
    was, st = mine.f.read_bytes(), mine.f.stat().st_mtime_ns
    old = mine.presets()["L"]
    rc, a = mine.change("L", [{"n": 1}, {"n": 2}, {"n": 3}], distance=0.05, effort=9)
    assert rc == 0 and a["writes"] == ["preset"], a
    assert mine.f.read_bytes() == was and mine.f.stat().st_mtime_ns == st
    p = mine.presets()["L"]
    assert {k for k in p if p[k] != old.get(k)} - {"saved_at"} == {"last_distance", "last_effort", "job"}
    assert p["job"]["options"]["distance"] == 0.05 and p["job"]["manifest_path"] == str(mine.f)


def test_both_is_a_new_file_first(mine):
    was = mine.f.read_bytes()
    rc, a = mine.change("L", [{"n": 1}, {"n": 2, "mode": 6}, {"n": 3}], distance=0.05)
    new = Path(a["list"]["path"])
    assert rc == 0 and a["writes"] == ["list", "preset"] and new == mine.own / "L (2).csv", a
    assert mine.f.read_bytes() == was                       # a task that starts now still reads it
    p = mine.presets()["L"]
    assert p["last_manifest_path"] == p["job"]["manifest_path"] == str(new) and p["last_distance"] == 0.05
    assert [m for _s, _d, m in mine.loaded(new)[0]] == [3, 6, 3] and "# Japan" in new.read_text("utf-8-sig")


def test_nothing_changed_writes_nothing(mine):
    before = mine.files()
    rc, a = mine.change("L", [{"n": 1, "mode": 3}, {"n": 2}, {"n": 3}], distance=0.1, name="L")
    assert rc == 0 and a["changed"] is False and a["writes"] == [] and mine.files() == before
    assert (a["sum"], a["list"]["sum"]) == tuple(mine.was("L").values())


def test_the_version_before_is_kept_once(mine):
    first, preset = mine.f.read_bytes(), mine.presets()["L"]
    note = Path(f"{mine.f}.before")
    assert mine.change("L", [{"n": 1}, {"n": 2, "mode": 6}, {"n": 3}])[0] == 0
    n = json.loads(note.read_text(encoding="utf-8"))
    assert n["text"].encode() == first and n["preset"] == preset and n["list"] == str(mine.f)
    second = mine.f.read_bytes()
    assert mine.change("L", [{"n": 1}, {"n": 2, "mode": 0}, {"n": 3}])[0] == 0
    assert json.loads(note.read_text(encoding="utf-8"))["text"].encode() == second
    assert sorted(f.name for f in mine.own.iterdir()) == ["L.csv", "L.csv.before"]


@pytest.mark.parametrize("who", ["the list", "the preset", "between look and write", "in the last moment"])
def test_changed_by_another_while_it_was_open(mine, monkeypatch, who):
    was, rows = mine.was("L"), [{"n": 1}, {"n": 2, "mode": 6}, {"n": 3}]

    def other():
        if who == "the preset":
            p = mine.presets()
            p["L"]["last_workers"] = 9
            mine.write(p)
        else:
            mine.f.write_bytes(mine.f.read_bytes() + b"\n# mine\n")
        mine.then = mine.files()
    if who in ("the list", "the preset"):
        other()
    else:
        step = "_preset_lock" if who == "between look and write" else "_write_note"
        do = getattr(mine.w, step)
        monkeypatch.setattr(mine.w, step, lambda *a, **k: (other(), do(*a, **k))[1])
    a = refused(mine, mine.change("L", rows, was=was), "changed")
    assert a["what"] == ("preset" if who == "the preset" else "list")
    notes = {k: v for k, v in mine.files().items() if not k.endswith(".before")}
    assert notes == {k: v for k, v in mine.then.items() if not k.endswith(".before")}


@pytest.mark.parametrize("where", ["elsewhere", "shared"])
def test_nobody_elses_list_is_changed_without_a_yes(kit, where):
    """One that a person made, and one that another preset runs too."""
    text = f"{HEAD}\r\n{kit.at('2024')},,3,tiff2jxl\r\n"
    f = kit.by_hand("M", text, folder=None if where == "elsewhere" else kit.own)
    if where == "shared":
        kit.write({**kit.presets(), "NIGHT": {**MASTERS, "last_manifest_path": str(f).upper()}})
    before = kit.files()
    assert kit.opened("M")["also"] == (["NIGHT"] if where == "shared" else [])
    for answer in (kit.change("M", [{"n": 1, "mode": 6}]), kit.change("M", [{"n": 1}], distance=1),
                   kit.change("M", [{"n": 1, "mode": 6}], do="check"),
                   kit.ask(do="forget", preset="M", was=kit.was("M"), lists=str(kit.own))):
        a = refused(kit, answer, "not_ours")
        assert a["also"] == (["NIGHT"] if where == "shared" else []) and a["file"] == str(f)
    assert kit.files() == before and kit.opened("M", lists=str(kit.own))["ours"] is False


# ---- change one that a person made, after a yes ------------------------------------------

@pytest.fixture
def his(kit):
    """A list by hand, with all that hands and programs leave in one."""
    y = [kit.at(n) for n in ("2024", "2025", "2026 京都 [final]")]
    kit.photo("E 1/_EXPORT/TIFF16/a.tif")
    kit.f = kit.by_hand("MASTERS", (
        f"source, Destination ,Mode,Direction,ExcludeFolders\n"
        f"# Japan, 9.5\r\n"
        f'"{y[0]}" , ,"3",TIFF2JXL,\n'
        f"\n,,,\n"
        f"#two\n"
        f"  {y[1]},,3.0,tiff2jxl,old; x y ,\r\n"
        f"..\\none,,3,tiff2jxl\n".replace("..\\none", "sub\\rel") +
        f'"{y[2]}",,3,tiff2jxl').encode("utf-8"))
    return kit


def parts(raw):
    return raw.splitlines(keepends=True)


def other_lines(was, now):
    """The numbers of the lines whose bytes differ (as many lines before and after)."""
    a, b = parts(was), parts(now)
    assert len(a) == len(b), (a, b)
    return [i for i, (x, z) in enumerate(zip(a, b)) if x != z]


FOUR = [{"n": 1}, {"n": 2}, {"n": 3}, {"n": 4}]


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"])
@pytest.mark.parametrize("n,line,end", [(1, 2, b"\n"), (2, 6, b"\r\n"), (3, 7, b"\n"), (4, 8, b"")])
def test_of_a_persons_list_only_the_changed_line_is_written(his, n, line, end, bom):
    his.f.write_bytes(bom + his.f.read_bytes())
    was, preset = his.f.read_bytes(), his.presets()["MASTERS"]
    rows = [{**r, "mode": 0} if r["n"] == n else r for r in FOUR]
    rc, a = his.change("MASTERS", rows, yes=True)
    assert rc == 0 and a["writes"] == ["list"] and a["also"] == [], a
    now = his.f.read_bytes()
    assert other_lines(was, now) == [line] and now.startswith(bom)
    new = parts(now)[line]
    assert new.endswith(end) and len(new) - len(new.rstrip(b"\r\n")) == len(end) and b",0,tiff2jxl" in new.lower()
    copy = Path(a["copy"])
    assert copy.parent == his.f.parent and copy.name.startswith("MASTERS.csv.before-")
    assert copy.read_bytes() == was and his.presets()["MASTERS"] == preset
    assert sorted(f.name for f in his.hand.iterdir()) == ["MASTERS.csv", copy.name]
    assert [r["mode"] for r in his.opened("MASTERS")["rows"]] == [0 if i == n else 3 for i in (1, 2, 3, 4)]


def test_a_relative_line_stays_relative(his):
    rows = [{"n": 1}, {"n": 2}, {"n": 3, "mode": 2, "output": his.at("o")}, {"n": 4}]
    assert his.change("MASTERS", rows, yes=True)[0] == 0
    was = his.f.read_bytes()
    assert parts(was)[7].startswith(b"sub\\rel,")
    # and an output that is relative, sent back as it was read
    his.f.write_bytes(was.replace(his.at("o").encode(), b"new"))
    was, r = his.f.read_bytes(), his.opened("MASTERS")["rows"][2]
    assert r["output"] == str(his.hand / "new")
    rows[2]["output"] = r["output"]
    rc, a = his.change("MASTERS", rows, yes=True)
    assert rc == 0 and a["changed"] is False and his.f.read_bytes() == was


def test_a_new_column_is_added_at_the_end_for_all(his):
    """In the header alone: a shorter line has an empty cell there, which means
    what it did before."""
    was = his.f.read_bytes()
    old = his.opened("MASTERS")["rows"]
    rc, a = his.change("MASTERS", [{"n": 1}, {"n": 2}, {"n": 3}, {"n": 4, "mode": 7, "subfolder": "TIFF16"}], yes=True)
    now = his.f.read_bytes()
    assert rc == 0 and other_lines(was, now) == [0, 8], a
    assert parts(now)[0] == parts(was)[0][:-1] + b",ExportSubfolder\n"
    assert his.opened("MASTERS")["rows"][:3] == old[:3]


def test_a_list_without_a_header_gets_one_for_a_new_column(kit):
    y = kit.at("2024"), kit.at("2025")
    f = kit.by_hand("M", f"{y[0]},,3,tiff2jxl\n{y[1]},,3,tiff2jxl")
    was = f.read_bytes()
    assert kit.change("M", [{"n": 1}, {"n": 2, "mode": 0}], yes=True)[0] == 0
    assert other_lines(was, f.read_bytes()) == [1]
    was = f.read_bytes()
    assert kit.change("M", [{"n": 1}, {"n": 2, "mode": 7, "subfolder": "T"}], yes=True)[0] == 0
    head, first, second = parts(f.read_bytes())
    assert head == HEAD.encode() + b",ExportSubfolder\n" and first == parts(was)[0] and second.endswith(b",T")


def test_new_and_removed_lines_of_a_persons_list(his):
    was = his.f.read_bytes()
    rc, a = his.change("MASTERS", [*FOUR, {"source": his.at("E 1"), "mode": 6}], yes=True)
    now = his.f.read_bytes()
    assert rc == 0 and now.startswith(was + b"\n") and not now.endswith(b"\n"), a
    rc, a = his.change("MASTERS", [{"n": 1}, {"n": 3}, {"n": 4}], without=[2, 5], yes=True)
    assert rc == 0 and [x for x in parts(now) if x not in parts(his.f.read_bytes())] == [
        parts(now)[6], parts(now)[9]], a


def test_the_dated_copies_stay_all(his, monkeypatch):
    seen = [his.f.read_bytes()]
    for mode in (0, 6, 1):
        assert his.change("MASTERS", [{**FOUR[0], "mode": mode}, *FOUR[1:]], yes=True)[0] == 0
        seen.append(his.f.read_bytes())
    copies = [f for f in his.hand.iterdir() if ".before-" in f.name]
    assert {f.read_bytes() for f in copies} == set(seen[:3]) and len(copies) == 3


def test_the_recipe_of_a_persons_list(his):
    """The preset alone, with a dated copy of the presets file; his list is not
    touched. Both at once would leave his file behind: one after the other."""
    was, old = his.f.read_bytes(), his.config.read_bytes()
    rc, a = his.change("MASTERS", FOUR, distance=0.1, yes=True)
    assert rc == 0 and a["writes"] == ["preset"] and Path(a["copy"]).read_bytes() == old, a
    assert his.f.read_bytes() == was and [f.name for f in his.hand.iterdir()] == ["MASTERS.csv"]
    assert his.presets()["MASTERS"] == {**his.presets()["MASTERS"], "last_distance": 0.1,
                                        "last_manifest_path": str(his.f), "last_overwrite_guard": False}
    before = his.files()
    for do in ("check", "save"):
        refused(his, his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]], do=do, distance=1, yes=True), "both")
    assert his.files() == before


def test_another_preset_takes_the_windows_list_in_the_last_moment(mine, monkeypatch):
    """Judged as the window's own; under the lock it is somebody else's too."""
    lock, before = mine.w._preset_lock, mine.f.read_bytes()

    def taken(path):
        mine.write({**mine.presets(), "NIGHT": {**MASTERS, "last_manifest_path": str(mine.f)}})
        return lock(path)
    monkeypatch.setattr(mine.w, "_preset_lock", taken)
    rows = [{"n": 1, "mode": 0}, {"n": 2}, {"n": 3}]
    refused(mine, mine.change("L", rows), "not_ours")
    mine.write({k: v for k, v in mine.presets().items() if k == "L"})
    refused(mine, mine.change("L", rows, distance=1, yes=True), "again")
    assert mine.f.read_bytes() == before and set(mine.presets()) == {"L", "NIGHT"}
    assert [f.name for f in mine.own.iterdir()] == ["L.csv", "L.csv.before"]


@pytest.mark.skipif(os.name != "nt", reason="links of Windows")
def test_a_list_behind_a_link(his):
    """The file is replaced, never the link to it, and the copy lies beside the file."""
    real = his.tmp / "elsewhere" / "real.csv"
    real.parent.mkdir()
    his.f.replace(real)
    try:
        his.f.symlink_to(real)
    except OSError:
        pytest.skip("no right to make a symlink")
    raw = real.read_bytes()
    assert his.opened("MASTERS")["rows"][2]["source"] == str(real.parent / "sub" / "rel")
    assert his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]], yes=True)[0] == 0
    assert his.f.is_symlink() and other_lines(raw, real.read_bytes()) == [2]
    assert [f.read_bytes() for f in real.parent.iterdir() if ".before-" in f.name] == [raw]


def test_a_list_that_two_presets_run(his):
    his.write({**his.presets(), "NIGHT": {**MASTERS, "last_manifest_path": str(his.f)}})
    a = refused(his, his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]]), "not_ours")
    assert a["also"] == ["NIGHT"]
    rc, a = his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]], yes=True)
    assert rc == 0 and (a["name"], a["also"]) == ("MASTERS", ["NIGHT"])
    assert his.opened("NIGHT")["rows"][0]["mode"] == 0


@pytest.mark.parametrize("form", list(FORMS))
def test_a_persons_list_the_wizard_cannot_read_is_not_changed(kit, form):
    f = kit.by_hand("M", FORMS[form](f"{HEAD}\r\n{kit.at('2024')},,3,tiff2jxl\r\n"))
    before = kit.files()
    assert refused(kit, kit.change("M", [{"n": 1, "mode": 0}], yes=True), "form")["form"] == form
    f2 = kit.by_hand("N", f"{HEAD},Resise\n{kit.at('2024')},,3,tiff2jxl,\n")
    assert refused(kit, kit.change("N", [{"n": 1, "mode": 0}], yes=True), "form")["form"] == "refused"
    assert kit.files().items() >= {k: v for k, v in before.items() if "home" not in k}.items() and f2.exists() and f.exists()


@pytest.mark.parametrize("yes", [False, 1, "yes", None])
def test_only_a_yes_is_a_yes(his, yes):
    before = his.files()
    refused(his, his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]], yes=yes), "value")
    refused(his, his.ask(do="save", like="MASTERS", name="N", was=his.was("MASTERS"), lists=str(his.own),
                         rows=FOUR, yes=True), "word")
    refused(his, his.ask(do="forget", preset="MASTERS", was=his.was("MASTERS"), lists=str(his.own), yes=True), "word")
    assert his.files() == before


@pytest.mark.parametrize("step", ["_dated_copy", "_write_whole"])
def test_a_persons_list_changed_in_the_last_moment(his, monkeypatch, step):
    do = getattr(his.w, step)
    rows, was, seen = [{**FOUR[0], "mode": 0}, *FOUR[1:]], his.was("MASTERS"), his.f.read_bytes()

    def other(*a):
        if step == "_dated_copy":
            his.f.write_bytes(seen + b"\n# mine")
            return do(*a)
        raise his.w._list_held(his.f)
    monkeypatch.setattr(his.w, step, other)
    a = refused(his, his.change("MASTERS", rows, was=was, yes=True), "changed" if step == "_dated_copy" else "held")
    assert his.f.read_bytes() == seen + (b"\n# mine" if step == "_dated_copy" else b""), a
    assert [f.name for f in his.hand.iterdir()] == ["MASTERS.csv"]


@pytest.mark.skipif(os.name != "nt", reason="Windows holds an open file")
@pytest.mark.parametrize("how", ["held", "read_only"])
def test_a_persons_list_open_in_excel(his, how):
    was, before = his.was("MASTERS"), his.files()
    rows = [{**FOUR[0], "mode": 0}, *FOUR[1:]]
    h = open(his.f, "rb")
    if how == "read_only":
        h.close()
        his.f.chmod(0o444)
    try:
        refused(his, his.change("MASTERS", rows, was=was, yes=True), how)
    finally:
        h.close()
        his.f.chmod(0o644)
    assert his.files() == before
    assert his.change("MASTERS", rows, was=was, yes=True)[0] == 0


@pytest.mark.skipif(os.name != "nt", reason="Windows' sharing")
@pytest.mark.parametrize("hold", [0, 0.3, 1.0, 2.5])
def test_what_a_person_saves_after_the_last_look_stays(his, monkeypatch, hold):
    """Another program opens the list right after the last look, writes a line and
    keeps the file for a while: that line is never lost."""
    new, done, was = his.w._new_file_in, [], his.was("MASTERS")

    def later(folder, prefix, suffix):
        if prefix == ".list_" and not done:
            ready = threading.Event()

            def editor():
                with open(his.f, "r+b") as h:
                    h.seek(0, 2)
                    h.write(b"\n# mine")
                    h.flush()
                    ready.set()
                    time.sleep(hold)
            done.append(threading.Thread(target=editor))
            done[0].start()
            ready.wait()
        return new(folder, prefix, suffix)
    monkeypatch.setattr(his.w, "_new_file_in", later)
    rc, a = his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]], was=was, yes=True)
    done[0].join()
    assert rc == 2 and a["why"] == ("held" if hold > 2 else "changed"), a
    assert his.f.read_bytes().endswith(b"\n# mine")
    assert [f.name for f in his.hand.iterdir()] == ["MASTERS.csv"]


@pytest.mark.skipif(os.name != "nt", reason="Windows' sharing")
def test_nobody_writes_between_the_look_and_the_new_name(his, monkeypatch):
    """While its sum is asked the file is held: a writer is turned away, a reader
    not; and the new one takes its name without letting go."""
    tmp, said = his.hand / "x.tmp", []
    tmp.write_bytes(b"new")
    raw, look = his.f.read_bytes(), his.w._file_sum

    def looks(data):
        with pytest.raises(PermissionError):
            open(his.f, "r+b")
        said.append(his.f.read_bytes() == raw)
        return look(data)
    monkeypatch.setattr(his.w, "_file_sum", looks)
    monkeypatch.setattr(his.w.os, "replace", lambda *a: pytest.fail("the file was let go first"))
    assert his.w._replace_held(str(tmp), his.f, "0") is False and his.f.read_bytes() == raw
    assert his.w._replace_held(str(tmp), his.f, look(raw)) is True
    assert said == [True, True] and his.f.read_bytes() == b"new" and not tmp.exists()


@pytest.mark.parametrize("disk", ["the copy", "the list"])
def test_a_full_disk_and_a_persons_list(his, monkeypatch, disk):
    make, n = his.w._new_file_in, []

    def no_room(folder, *a):
        if Path(folder) == his.hand:
            n.append(1)
            if len(n) == (1 if disk == "the copy" else 2):
                raise OSError(28, "No space left on device")
        return make(folder, *a)
    was, before = his.was("MASTERS"), his.files()
    monkeypatch.setattr(his.w, "_new_file_in", no_room)
    refused(his, his.change("MASTERS", [{**FOUR[0], "mode": 0}, *FOUR[1:]], was=was, yes=True), "full")
    assert his.files() == before


# ---- held, full, swept -----------------------------------------------------------------

@pytest.mark.skipif(os.name != "nt", reason="Windows holds an open file")
@pytest.mark.parametrize("how", ["held", "read_only"])
def test_a_list_open_in_excel_or_read_only(mine, how):
    was, before = mine.was("L"), mine.files()
    h = open(mine.f, "rb")                  # Python shares reading and writing, no new name
    if how == "read_only":
        h.close()
        mine.f.chmod(0o444)
    try:
        a = refused(mine, mine.change("L", [{"n": 1}, {"n": 2, "mode": 6}, {"n": 3}], was=was), how)
    finally:
        h.close()
        mine.f.chmod(0o644)
    assert a["file"] == str(mine.f) and mine.files() == before
    assert mine.change("L", [{"n": 1}, {"n": 2, "mode": 6}, {"n": 3}], was=was)[0] == 0


@pytest.mark.parametrize("case", ["new", "lines", "both", "recipe"])
@pytest.mark.parametrize("disk", ["the list", "the presets"])
def test_a_full_disk_changes_nothing(mine, monkeypatch, case, disk):
    rows = [{"n": 1}, {"n": 2, "mode": 6 if case in ("lines", "both") else 3}, {"n": 3}]
    was, before = mine.was("L"), mine.files()
    if disk == "the presets":
        monkeypatch.setattr(mine.w.ConfigManager, "_write_config", lambda self, data: print("full"))
    else:
        make = mine.w._new_file_in

        def no_room(folder, *a):
            if Path(folder) == mine.own:
                raise OSError(28, "No space left on device")
            return make(folder, *a)
        monkeypatch.setattr(mine.w, "_new_file_in", no_room)
    rc, a = (mine.new([{"source": mine.at("2024"), "mode": 3}], name="N") if case == "new" else mine.change(
        "L", rows, was=was, **({} if case == "lines" else {"distance": 1})))
    if disk == "the presets" and case == "lines":
        assert rc == 0
        return
    assert a["why"] == ("full" if disk == "the list" else "not_written"), a
    assert {k: v for k, v in mine.files().items() if not k.endswith("L.csv.before")} == {
        k: v for k, v in before.items() if not k.endswith("L.csv.before")}


def test_a_list_of_another_jxl_photo_is_never_swept(kit, monkeypatch):
    """Another toolkit folder has presets of its own, and the same lists\\own."""
    kit.made([{"source": kit.at("2024"), "mode": 3}], name="Portable")
    there = kit.presets()
    kit.write({})                               # this one's presets do not name it
    note = kit.own / "Portable.csv.before"
    old = time.time() - 90000
    for says in (str(kit.tmp / "port" / CONFIG), None, 5):
        n = json.loads(note.read_text(encoding="utf-8"))
        n["for"] = says
        if says is None:
            del n["for"]
        note.write_text(json.dumps(n), encoding="utf-8")
        for f in kit.own.iterdir():
            os.utime(f, (old, old))
        before = kit.files()
        kit.made([{"source": kit.at("2025"), "mode": 3}], name="Another")
        assert before.items() <= {**kit.files(), str(kit.config.relative_to(kit.tmp)): kit.config.read_bytes(),
                                  **{k: v for k, v in before.items() if "home" in k}}.items()
        assert (kit.own / "Portable.csv").is_file() and note.is_file()
    assert "Portable" in there


def test_a_list_nobody_names_goes_after_a_day(kit):
    kit.made([{"source": kit.at("2024"), "mode": 3}], name="A")
    assert kit.change("A", [{"n": 1, "mode": 6}], distance=1)[0] == 0           # A.csv has no name now
    a = kit.made([{"source": kit.at("2024"), "mode": 3}], name="B")
    assert kit.ask(do="forget", preset="B", was={"preset": a["sum"], "list": a["list"]["sum"]},
                   lists=str(kit.own))[0] == 0
    (kit.own / "mine.csv").write_text("by hand")
    (kit.own / "mine2.csv").write_text("by hand")
    (kit.own / "mine2.csv.before").write_text("no note")
    (kit.own / ".list_1.tmp").write_text("x")
    kit.made([{"source": kit.at("2024"), "mode": 3}], name="C")
    names = {f.name for f in kit.own.iterdir()}
    assert {"A.csv", "A (2).csv", "B.csv", ".list_1.tmp"} <= names
    old = time.time() - 90000
    for f in kit.own.iterdir():
        os.utime(f, (old, old))
    (kit.own / "B.csv").write_text("changed since")
    os.utime(kit.own / "B.csv", (old, old))
    kit.made([{"source": kit.at("2024"), "mode": 3}], name="D")
    assert names - {f.name for f in kit.own.iterdir()} == {"A.csv", "A.csv.before", ".list_1.tmp"}


# ---- forget -------------------------------------------------------------------------

def test_forget_with_both_sums(mine):
    was = mine.was("L")
    for bad, what in (({**was, "preset": "0"}, "preset"), ({**was, "list": "0"}, "list"), ({**was, "list": ""}, "list")):
        a = refused(mine, mine.ask(do="forget", preset="L", was=bad, lists=str(mine.own)), "changed")
        assert a["what"] == what and "L" in mine.presets()
    raw, preset = mine.f.read_bytes(), mine.presets()["L"]
    rc, a = mine.ask(do="forget", preset="L", was=was, lists=str(mine.own))
    assert rc == 0 and a["list"]["path"] == str(mine.f) and mine.presets() == {}
    assert mine.f.read_bytes() == raw
    assert json.loads(Path(f"{mine.f}.before").read_text(encoding="utf-8"))["preset"] == preset


def test_forget_a_list_whose_file_is_gone(mine):
    was = mine.was("L")
    mine.f.unlink()
    refused(mine, mine.ask(do="forget", preset="L", was=was, lists=str(mine.own)), "gone")
    assert mine.ask(do="forget", preset="L", was={**was, "list": ""}, lists=str(mine.own))[0] == 0
    assert mine.presets() == {}


# ---- the presets file and the settings -------------------------------------------------

@pytest.mark.parametrize("raw,why", [(b'{"presets": {"MASTERS": {"last_wor', "unreadable"),
                                     (b'{"presets": {}, "pages": 2}', "newer")])
def test_a_presets_file_that_cannot_be_read_or_is_newer(kit, raw, why):
    kit.config.write_bytes(raw)
    for answer in (kit.new([{"source": kit.at("2024"), "mode": 3}]), kit.ask(do="read", preset="A")):
        refused(kit, answer, why)
    assert kit.config.read_bytes() == raw and not kit.own.exists()
    assert [f.name for f in kit.home.iterdir()] == [CONFIG]


def test_settings_that_delete_and_settings_changed_meanwhile(kit):
    kit.photo("2025/_EXPORT/T/a.tif")
    rows = [{"source": kit.at("2024"), "mode": 3}]
    kit.settings.write_text('{"jxl_tiff_encoder": {"DELETE_SOURCE": true}}')
    refused(kit, kit.new(rows), "settings_delete")
    # A folder's name is the scripts' setting; this process reads it anew.
    kit.settings.write_text("{}")
    q = {"schema": 1, "do": "save", "task": "archive_tiff", "lists": str(kit.own), "rows": rows}
    real, named = kit.w._ListSession._answer, iter(("A", "B"))

    def answer(self, line):
        name = next(named)
        if name == "B":
            kit.settings.write_text('{"jxl_tiff_encoder": {"JXL_FOLDER_NAME": "MEU"}}')
        return real(self, json.dumps({**q, "name": name}).encode())
    kit.mp.setattr(kit.w._ListSession, "_answer", answer)
    a, b = [x for x in kit.lines(b"{}\n{}\n") if "done" in x]
    assert [table(x["list"]["path"])[1][1] for x in (a, b)] == [
        kit.at("2024\\JXL_16bits"), kit.at("2024\\MEU")]
    kit.settings.unlink()
    kit.w._refresh_child_overlays()


def test_another_program_writes_the_presets_in_the_same_moment(kit, monkeypatch):
    kit.by_hand("M", HEAD)
    before = kit.files()
    write = kit.w.ConfigManager._write_config

    def overwritten(self, data):
        old = json.loads(self.config_path.read_bytes())
        write(self, data)
        old["presets"]["L"] = MASTERS
        self.config_path.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(kit.w.ConfigManager, "_write_config", overwritten)
    refused(kit, kit.new([{"source": kit.at("2024"), "mode": 3}]), "again")
    assert {k for k in kit.files() if "home" not in k} == {k for k in before if "home" not in k}


def test_the_wizard_reads_a_list_whose_first_line_is_empty(kit):
    """It ended with a traceback (IndexError) before the first check."""
    f = kit.hand / "x.csv"
    f.write_text(f"\r\n{kit.at('2024')},,3,tiff2jxl\r\n", encoding="utf-8", newline="")
    assert kit.loaded(f)[0] == [(kit.at("2024"), kit.at("2024"), 3)]

"""Today and the memory (gui/): which folder may be used, which presets may be
looked at, that a look writes nothing and counts what the toolkit counts."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import engine, memory, paths, progress, reveal, server, shell, stopping, today, toolkit  # noqa: E402

EXE = ROOT / "dist" / "jxl-photo" / "jxl-photo.exe"
needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))) or os.name != "nt",
                           reason="needs the tools")


def until(f, seconds=120):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.02)


def sums(folder):
    return {str(f.relative_to(folder)): (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_mtime_ns)
            for f in Path(folder).rglob("*") if f.is_file()}


def job(origin, dest, path, how="", **more):
    s = {"last_origin_format": origin, "last_dest_format": dest, "last_output_mode": "99", "last_effort": 1,
         "last_workers": 2, "last_manifest_path": str(path), "last_conversion_type": how,
         "last_advanced_options": {"overwrite": False, "sync": True}, "last_overwrite_guard": False}
    return {**s, **more}


def write_list(path, rows, head=("Source", "Destination", "Mode", "Direction", "ExportSubfolder", "ExportJxlFolder")):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([head, *rows])


@pytest.fixture
def kit(tmp_path):
    """A jxl-photo folder and a small library, shaped like the owner's."""
    k, lib = tmp_path / "jxl-photo LOCAL", tmp_path / "Fotos 写真"
    k.mkdir()
    copy_scripts(k)
    y, x = np.mgrid[0:120, 0:160]
    for year, names in (("2024", ("a", "b")), ("2025", ("c",))):
        d = lib / year / "Kyoto [final]" / "_EXPORT" / "TIFF16"
        d.mkdir(parents=True)
        for n in names:
            tifffile.imwrite(d / f"{n}.tif", np.stack([x * 300, y * 500, (x + y) * ord(n)], -1).astype(np.uint16),
                             photometric="rgb", software="Capture One")
    write_list(k / "m1.csv", [(lib / y, "", 7, "tiff2jxl", "TIFF16", "16B_JXL") for y in ("2024", "2025")])
    write_list(k / "m2.csv", [(lib / y, "", 7, "jxl2jxl", "16B_JXL", "sRGB") for y in ("2024", "2025")])
    return Kit(k, lib, {"SRGB": job("jxl", "jxl", k / "m2.csv", "jxl_recompress", last_distance=0.7),
                        "MASTERS": job("tiff", "jxl", k / "m1.csv", "jxl_tiff_encoder", last_distance=0.1)})


class Kit:
    def __init__(self, folder, lib, presets):
        self.folder, self.lib, self.presets = folder, lib, presets
        self.save()

    def save(self):
        (self.folder / toolkit.CONFIG).write_text(json.dumps({"presets": self.presets}), "utf-8")


@pytest.fixture
def app(tmp_path, monkeypatch, kit):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    monkeypatch.setattr(a.shell, "pick_folder", lambda t: str(kit.folder), raising=False)
    yield a
    a.close()


def choose(app):
    app.call("toolkit", {})
    until(lambda: not app.today.reading)
    assert not app.today.error, app.today.error
    return {p["name"]: p for p in app.today.public()["presets"]}


# --- the one command -----------------------------------------------------------------

def test_a_preset_is_started_by_its_name_and_nothing_else(kit):
    c = engine.preset_cmd(str(kit.folder), "MASTERS")
    assert c[1:] == [str(kit.folder / "jxl_photo.py"), "--run-preset", "MASTERS", "--dry-run"]
    for bad in ("", "  ", "--overwrite", "-x", None, 3):
        with pytest.raises(engine.Refused):
            engine.preset_cmd(str(kit.folder), bad)
        with pytest.raises(engine.Refused):
            engine.preset_cmd(str(kit.folder), bad, dry=False)
    assert engine.preset_cmd(str(kit.folder), "MASTERS", dry=False) == c[:4]
    for bad in (c[:3], c[:4] + ["--overwrite"], c + ["--overwrite"], c + ["--dry-run"],
                [c[0], str(kit.folder / "other.py"), *c[2:]], c[:2] + ["--delete-source", "MASTERS", "--dry-run"]):
        with pytest.raises(engine.Refused):
            engine.check_preset(bad)
    assert all(f in engine.FORBIDDEN for f in ("--delete", "--overwrite", "--sync", "--move-originals",
                                               "--no-overwrite-guard"))


# --- which folder ----------------------------------------------------------------------

def test_only_a_whole_folder_in_one_release(kit, tmp_path):
    assert toolkit.release(kit.folder)[1] == ""
    f = kit.folder / "jxl_recompressor.py"
    text = f.read_bytes()
    f.write_bytes(text.replace(b'TOOLKIT_VERSION = "', b'TOOLKIT_VERSION = "9', 1))
    assert toolkit.release(kit.folder) == ("", "tk.mixed")
    f.unlink()
    assert toolkit.release(kit.folder) == ("", "tk.not_one") == toolkit.release(tmp_path / "gone")


def test_a_presets_file_that_is_broken_is_never_given_to_the_scripts(app, kit):
    """They would set it aside and start a new one."""
    choose(app)
    f = kit.folder / toolkit.CONFIG
    f.write_text("{ not json", "utf-8")
    with pytest.raises(server.Problem):
        app.call("look", {"names": ["MASTERS"]})
    app.call("today", {})
    assert app.today.problem == "tk.config" and f.read_text("utf-8") == "{ not json"
    f.unlink()                                       # without one they would use the one of the user's profile
    app.call("today", {})
    assert app.today.problem == "tk.no_config" and not f.exists()
    with pytest.raises(server.Problem):
        app.call("toolkit", {})


def test_the_program_runs_the_chosen_folder_and_no_other(app, kit, tmp_path):
    script = kit.folder / "jxl_photo.py"
    assert not toolkit.may_run(script)                                 # nobody chose it
    choose(app)
    assert toolkit.may_run(script) and toolkit.may_run(kit.folder / "jxl_tiff_encoder.py")
    (kit.folder / "mine.py").write_text("print(1)", "utf-8")
    assert not toolkit.may_run(kit.folder / "mine.py")
    other = tmp_path / "other"
    shutil.copytree(kit.folder, other)
    assert not toolkit.may_run(other / "jxl_photo.py")
    app.call("toolkit", {"do": "forget"})
    assert not toolkit.may_run(script) and app.today.public()["presets"] == []


def test_the_page_cannot_name_the_folder(app, kit, tmp_path, monkeypatch):
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: "", raising=False)
    assert app.call("toolkit", {"folder": str(kit.folder), "path": str(kit.folder)}) == {"cancelled": True}
    app.call("settings", {"toolkit": str(kit.folder)})
    assert app.settings["toolkit"] == "" == toolkit.chosen()


# --- which presets -------------------------------------------------------------------------

def test_the_presets_in_plain_facts(app, kit):
    p = choose(app)
    assert list(p) == ["MASTERS", "SRGB"]                              # the one that feeds the other comes first
    assert p["SRGB"]["after"] == ["MASTERS"] and not p["MASTERS"]["after"]
    m = p["MASTERS"]
    assert (m["origin"], m["dest"], m["distance"], m["guard"], m["why"]) == ("tiff", "jxl", 0.1, False, [])
    assert [(r["src"], r["from"], r["to"]) for r in m["rows"]] == \
        [(str(kit.lib / y), "TIFF16", "16B_JXL") for y in ("2024", "2025")]
    deep = str(kit.lib / "2024" / "Kyoto [final]" / "_EXPORT")
    assert app.today.owners([deep + "\\TIFF16"]) == ["MASTERS"]
    assert app.today.owners([deep + "\\16B_JXL\\x"]) == ["MASTERS", "SRGB"]
    assert app.today.owners([str(kit.lib / "2024"), str(kit.lib), deep + "\\WEB"]) == []


@pytest.mark.parametrize("why,change", [
    ("today.why.deletes", {"last_advanced_options": {"delete_source": True, "sync": True}}),
    ("today.why.deletes", {"last_expert_flags": "--delete-source"}),
    ("today.why.deletes", {"last_delete_skipped": True}),
    ("today.why.moves", {"last_advanced_options": {"on_imperfect": "all", "move_originals": True}}),
    ("today.why.flags", {"last_expert_flags": "--overwrite"}),
    ("today.why.flags", {"last_expert_flags": "--overw"}),
    ("today.why.flags", {"last_expert_flags": "--no_overwrite_guard"}),
    ("today.why.flags", {"last_expert_flags": "--on-imperfect=all"}),
    ("today.why.flags", {"last_extra_options": {"restamp_then_sync": True}}),
    ("today.why.list_gone", {"last_manifest_path": "E:\\nowhere\\m.csv"})])
def test_what_is_greyed_out(app, kit, why, change):
    kit.presets["MASTERS"].update(change)
    kit.save()
    assert why in choose(app)["MASTERS"]["why"]
    with pytest.raises(server.Problem):
        app.call("look", {"names": ["MASTERS"]})
    assert app.today.look is None


def test_more_that_is_greyed_out(app, kit):
    write_list(kit.folder / "m3.csv", [(kit.lib / "2024", "", 8, "jxl2jxl")], ("Source", "Destination", "Mode", "Direction"))
    write_list(kit.folder / "m4.csv", [])
    write_list(kit.folder / "m5.csv", [("x", "", "7.5", "tiff2jxl")], ("Source", "Destination", "Mode", "Direction"))
    kit.presets.update({"PLACE": job("jxl", "jxl", kit.folder / "m3.csv"), "EMPTY": job("tiff", "jxl", kit.folder / "m4.csv"),
                        "ODD": job("tiff", "jxl", kit.folder / "m5.csv"), "-x": job("tiff", "jxl", kit.folder / "m1.csv"),
                        "HAND": {"schema": 2, "job": 7}, "GOOD": kit.presets["MASTERS"]})
    kit.save()
    p = choose(app)
    assert {n: p[n]["why"][:1] for n in ("PLACE", "EMPTY", "ODD", "-x", "GOOD")} == {
        "PLACE": ["today.why.in_place"], "EMPTY": ["today.why.empty"], "ODD": ["today.why.list"], "-x": ["today.why.name"],
        "GOOD": []}
    assert p["SRGB"]["after"] == ["GOOD", "MASTERS"] or p["SRGB"]["after"] == ["MASTERS", "GOOD"]
    kit.presets["GOOD"] = dict(kit.presets["GOOD"], last_delete_skipped=True)
    kit.save()
    assert choose(app)["SRGB"]["after"] == ["MASTERS"]                 # nobody waits for one that can't be used
    assert p["HAND"]["why"] and "Invalid Mode" in p["ODD"]["said"]


# --- a look -----------------------------------------------------------------------------------

def test_the_toolkits_summary_is_read_as_it_is():
    s = today.read_summary("""jxl_photo manifest run
===
[DRY RUN] Manifest complete: 4 entries - 1 ok, 2 with failures, 0 cancelled, 1 not started
  #  mode folder                           OK    ovw   skip corrupt    err
  1  7    E:\\Fotos 2024 10                12      3   8412       1      1
  2  2    E:\\Fotos...a 7 8 9 10            0      0      0       0      0
  3  7    E:\\gone                       (no summary - source not found)
  4  7    E:\\Fotos\\2026                 (no summary - not started)
---
  TOTAL files                              12      3   8412       1      1
---
  NOT A PERFECT OUTPUT (1):
    [1] E:\\Fotos\\x.tif

ENTRIES (full paths)
  [1] mode 7 | ok | E:\\Fotos 2024 10
  [2] mode 2 | failed | E:\\Fotos | a 7 8 9 10
  [3] mode 7 | source not found | E:\\gone
  [4] mode 7 | not started | E:\\Fotos\\2026

FULL LIST: NOT A PERFECT OUTPUT
  [1] damaged | E:\\Fotos\\x.tif
      -> cut short (not converted)
""")
    assert s["total"] == {"todo": 12, "over": 3, "same": 8412, "corrupt": 1, "err": 1}
    assert [(r["n"], r["state"], r.get("todo")) for r in s["rows"]] == \
        [(1, "ok", 12), (2, "failed", 0), (3, "source not found", None), (4, "not started", None)]
    assert s["rows"][1]["src"] == "E:\\Fotos | a 7 8 9 10"
    assert s["items"] == [{"row": 1, "class": "damaged", "file": "E:\\Fotos\\x.tif", "why": "cut short (not converted)"}]


@pytest.mark.parametrize("n", [1, 9, 10, 99, 100, 101, 999, 1000, 1200])
def test_a_list_of_any_length_is_read(n):
    """The rows as the wizard itself prints them: from 100 on nothing stands between a row's number and its mode."""
    import jxl_photo as wizard
    w = wizard.InteractiveMenu.__new__(wizard.InteractiveMenu)
    s = lambda i: None if i % 7 == 3 else {"ok": i, "overwritten": 2, "skipped": 3168, "unreadable": 0, "errors": 0}
    reports = [{"index": i, "mode": 7 if i % 2 else 2, "source": f"D:\\Fotos 2024 {i} 10\\a folder with a long name 7", "state": "ok" if s(i) else "source not found", "summary": s(i)} for i in range(1, n + 1)]
    total = {k: sum((r["summary"] or {}).get(k, 0) for r in reports) for k in ("ok", "overwritten", "skipped", "unreadable", "errors")}
    text = "\n".join(x for x, _ in w._build_manifest_summary_lines(reports, total, {}, [], [], [], n, 0, 0, False, False))
    text += "\nENTRIES (full paths)\n" + "\n".join(f"  [{r['index']}] mode {r['mode']} | {r['state']} | {r['source']}" for r in reports)
    got = today.read_summary(text)
    assert [(x["n"], x["src"], x.get("todo"), x.get("same")) for x in got["rows"]] == [(r["index"], r["source"], (r["summary"] or {}).get("ok"), (r["summary"] or {}).get("skipped")) for r in reports]
    assert got["total"]["todo"] == total["ok"]


def test_how_far_a_long_look_is(kit):
    look = today.Look.__new__(today.Look)
    look.row, look.found, look.step, look.errors, look.bar = 0, None, None, 0, progress.Progress(None, True)
    look.preset, look.past, look.wrong, look.dry = {"rows": []}, {}, set(), True
    for line, want in (("[2/3] 7 | E:\\Fotos → E:\\Fotos", (2, None, None)),
                       ("  00:46:43 | INFO | Files found: 3837", (2, 3837, None)),
                       ("  00:46:45 | INFO |   Analyzed 250/3837 TIFF(s)...", (2, 3837, [250, 3837])),
                       ("  00:47:27 | INFO |   Provenance markers: 400/3836 read (12s, ~2 min left)", (2, 3837, [400, 3836])),
                       ("  00:47:28 | INFO |  DRY | 12/15 a.tif page0 > E:\\x: 1/2 b.jxl", (2, 3837, [400, 3836])),
                       ("[3/3] 7 | E:\\b → E:\\b", (3, None, None))):
        look._news(line)
        assert (look.row, look.found, look.step) == want, line


def by_hand(kit, name, tmp, *more):
    """The same preset as the .bat starts it: a plain Python at a prompt."""
    e = dict(os.environ, JXLPHOTO_LOG_DIR=str(tmp / "by hand" / name), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(kit.folder / "jxl_photo.py"), "--run-preset", name, *more], env=e,
                       capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    log, = (tmp / "by hand" / name / "jxl_photo").glob("*.log")
    s = today.read_summary(log.read_text("utf-8"))
    shutil.rmtree(tmp / "by hand" / name)
    return r.returncode, s


@needs
def test_a_look_counts_what_the_toolkit_counts_and_writes_nothing(app, kit, tmp_path):
    choose(app)
    assert by_hand(kit, "MASTERS", tmp_path)[0] == 0
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
    shutil.copy2(d / "a.tif", d / "new.tif")
    (d / "broken.tif").write_bytes((d / "a.tif").read_bytes()[:5000])
    by_hand(kit, "MASTERS", tmp_path, "--dry-run")                     # (the wizard writes its tool paths down once)
    lib, folder = sums(kit.lib), {k: v[0] for k, v in sums(kit.folder).items()}
    app.call("look", {"names": ["SRGB", "MASTERS", "nothing of that name"]})
    with pytest.raises(server.Problem):
        app.call("look", {"names": ["MASTERS"]})                          # one at a time
    until(lambda: not app.today.busy)
    assert sums(kit.lib) == lib and {k: v[0] for k, v in sums(kit.folder).items()} == folder
    r = app.today.public()["results"]
    for n in ("MASTERS", "SRGB"):
        rc, s = by_hand(kit, n, tmp_path, "--dry-run")
        assert (r[n]["total"], r[n]["exit"]) == (s["total"], rc) and not r[n]["changed"]
        assert [{k: v for k, v in x.items()} for x in r[n]["rows"]] == s["rows"]
    assert r["MASTERS"]["total"]["todo"] == 1 and r["MASTERS"]["total"]["corrupt"] == 1
    assert r["SRGB"]["total"]["todo"] == 3                             # what is there; the new one comes after
    # remembered, with what needs a look
    m = memory.public()
    assert [x["task"] for x in m["runs"]] == ["SRGB", "MASTERS"]
    assert [(w["name"], w["class"]) for w in m["wait"]] == [("broken.tif", "damaged")]
    again = today.Today(lambda ev: None)
    again.use(str(kit.folder))
    until(lambda: not again.reading)
    assert again.public()["results"]["MASTERS"]["total"] == r["MASTERS"]["total"]
    # the list changes: the count is of before
    write_list(kit.folder / "m1.csv", [(kit.lib / "2025", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    again.refresh()
    until(lambda: not again.reading)
    assert again.public()["results"]["MASTERS"]["changed"] and not again.public()["results"]["SRGB"]["changed"]


@needs
def test_a_look_that_is_stopped_leaves_the_last_count(app, kit):
    write_list(kit.folder / "m1.csv", [(kit.lib / "2024" / "Kyoto [final]", "", 7, "tiff2jxl", "TIFF16", "16B_JXL"),
                                       (kit.lib / "2025", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    choose(app)
    app.today.results["MASTERS"] = old = {"at": 1.0, "rows": [], "total": None, "state": "ok", "of": ""}
    app.call("look", {"names": ["MASTERS", "SRGB"]})
    until(lambda: app.today.look and app.today.look.row == 1)
    look = app.today.look
    app.call("look", {"do": "stop"})
    until(lambda: not app.today.busy, 60)
    assert look.result["state"] == "stopped" and look.result["exit"] == 130 and look.child.job.running() == 0
    assert app.today.results["MASTERS"] is old and app.today.look is look        # and SRGB never began
    assert memory.public()["runs"][0]["state"] == "stopped" and memory.public()["runs"][0]["total"] is None


@needs
def test_a_missing_folder_is_named(app, kit):
    write_list(kit.folder / "m1.csv", [(kit.lib / "2027", "", 7, "tiff2jxl", "TIFF16", "16B_JXL"),
                                       (kit.lib / "2025", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    choose(app)
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: not app.today.busy)
    r = app.today.results["MASTERS"]
    assert r["state"] == "partly" and [x["state"] for x in r["rows"]] == ["source not found", "ok"]
    assert r["total"]["todo"] == 1


def test_an_order_with_a_ring_in_it_ends():
    p = [{"name": n, "after": a} for n, a in (("a", ["b"]), ("b", ["a"]), ("c", []), ("d", ["c", "gone"]))]
    assert sorted(x["name"] for x in today.in_order(p)) == ["a", "b", "c", "d"]


# --- the memory ----------------------------------------------------------------------------------

@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    return tmp_path


def past(kind="convert", task="masters", at=1.0, items=(), **more):
    return {"kind": kind, "task": task, "at": at, "spent": 1, "from": "E:\\x", "folder": "", "ok": 0, "items": [
        {"state": s, "name": f, "folder": "", "why": "", "key": "", "class": c, "log": "", "file": "E:\\x\\" + f, "out": o}
        for s, f, c, o in items], "logs": [], "state": "ok", **more}


def waiting():
    return sorted(w["name"] for w in memory.public()["wait"])


def test_what_needs_a_look_stays_until_it_is_solved(data):
    memory.add(past(items=[("failed", "a.tif", "damaged", str(data / "a.jxl")), ("kept", "k.jxl", "policy", ""),
                           ("note", "n.tif", "metadata_left_out", "")]))
    assert waiting() == ["a.tif", "n.tif"]                             # a rule left k alone: nothing to do
    memory.mark([(memory.public()["runs"][0]["id"], 2)])
    assert waiting() == ["a.tif"]
    (data / "a.jxl").write_bytes(b"made later")
    assert waiting() == []
    # of a preset only its last look counts; a stopped one says nothing
    memory.add(past("look", "M", 2.0, [("failed", "b.tif", "damaged", ""), ("failed", "c.tif", "damaged", "")]))
    memory.add(past("look", "M", 3.0, [("failed", "c.tif", "damaged", "")]))
    memory.add(past("look", "M", 4.0, state="stopped"))
    assert waiting() == ["c.tif"]
    memory.mark(None)
    memory.add(past("look", "M", 5.0, [("failed", "c.tif", "damaged", "")]))
    assert waiting() == []                                             # seen, and still for the same reason
    memory.add(past("look", "M", 6.0, [("failed", "c.tif", "environment", "")]))
    assert waiting() == ["c.tif"]


def test_the_memory_is_small_and_can_be_cleared(data):
    for n in range(memory.RUNS + 5):
        memory.add(past(at=float(n), items=[("failed", f"{i}.tif", "damaged", "") for i in range(memory.ITEMS + 3)]
                        if n == memory.RUNS + 4 else []))
    m = memory.public()
    assert len(m["runs"]) == memory.RUNS and m["runs"][0]["notes"] == memory.ITEMS + 3
    memory.clear()
    assert memory.public() == {"runs": [], "wait": [], "wait_n": 0, "calm_n": 0, "open": []}


def test_what_asks_for_nothing_is_counted_apart(data):
    """The PNGs of the second computer: a piece of their data stayed out, and the title asked for a look."""
    memory.add(past(items=[("failed", f"{n}.png", "metadata_left_out", "") for n in range(5)] + [("failed", "a.tif", "damaged", "")]))
    m = memory.public()
    assert (m["wait_n"], m["calm_n"]) == (6, 5)


@pytest.mark.parametrize("text", ["", "{", "[]", '{"runs": 3}', '{"runs": [1, {"id": 2}], "seen": 4}'])
def test_a_broken_memory_is_an_empty_one(data, text):
    memory.file().parent.mkdir(parents=True)
    memory.file().write_text(text, "utf-8")
    assert memory.public()["runs"] == []
    assert memory.add(past()) and len(memory.public()["runs"]) == 1


def test_the_page_opens_photos_and_logs_and_no_program(app, tmp_path, monkeypatch):
    opened = []
    until(lambda: app.about is not None)                                            # it asks the scripts at its start
    monkeypatch.setattr(reveal.os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(reveal.subprocess, "Popen", lambda c, *a, **k: opened.append(c))
    for n in ("run.exe", "a.jxl", "b.log", "c.txt"):
        (tmp_path / n).write_bytes(b"")
    r = past(items=[("note", "a", "", str(tmp_path / "run.exe")), ("note", "b", "", str(tmp_path / "a.jxl"))])
    r["items"][0]["log"], r["items"][1]["log"] = str(tmp_path / "c.txt"), str(tmp_path / "b.log")
    run = memory.add(r)
    for q in ({"what": "past_result", "n": 0}, {"what": "past_log", "n": 0}, {"what": "past_result", "n": 9},
              {"what": "past_result", "n": True}, {"what": "past_folder"}, {"what": "past_log", "run": "x"}):
        with pytest.raises(server.Problem):
            app.call("reveal", {"run": run, **q})
    assert not opened
    app.call("reveal", {"what": "past_result", "run": run, "n": 1})
    app.call("reveal", {"what": "past_log", "run": run, "n": 1})
    assert opened == [str(tmp_path / "a.jxl"), ["notepad.exe", str(tmp_path / "b.log")]]


# --- packed -----------------------------------------------------------------------------------------

@pytest.mark.skipif(not EXE.exists(), reason="not built")
class TestPacked:
    """The built program with no Python and no tool on PATH."""

    @pytest.fixture
    def env(self, tmp_path, kit):
        e = {k: v for k, v in os.environ.items() if k.upper() in
             ("SYSTEMROOT", "TEMP", "TMP", "LOCALAPPDATA", "USERPROFILE", "APPDATA", "PROGRAMDATA")}
        tools = EXE.parent / "tools"
        data = tmp_path / "data"
        data.mkdir()
        (data / "settings.json").write_text(json.dumps({"toolkit": str(kit.folder)}), "utf-8")
        e.update(PATH=";".join([r"C:\Windows\System32", *(str(tools / t) for t in ("libjxl", "exiftool", "imagemagick"))]),
                 JXLGUI_DATA=str(data), JXLPHOTO_LOG_DIR=str(tmp_path / "logs"), COLUMNS="2000", JXLGUI_CHILD="1")         # as the window starts it (paths.child_env)
        return e

    def test_a_preset_runs_in_it(self, env, kit, tmp_path):
        lib = sums(kit.lib)
        r = subprocess.run([str(EXE), str(kit.folder / "jxl_photo.py"), "--run-preset", "MASTERS", "--dry-run"], env=env,
                           capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=120)
        assert r.returncode == 0 and "[2/2] 7 | " in r.stdout, r.stdout + r.stderr
        log, = (tmp_path / "logs" / "jxl_photo").glob("*.log")
        assert today.read_summary(log.read_text("utf-8"))["total"]["todo"] == 3 and sums(kit.lib) == lib

    def test_it_reads_the_chosen_folder_only(self, env, kit, tmp_path):
        other = tmp_path / "other"
        shutil.copytree(kit.folder, other)
        for a in ([str(other / "jxl_photo.py"), "--version"], ["--child", "presets", str(other)],
                  ["--child", "probe", str(other)], ["--child", "pages", str(other), "x", "--serve"]):
            r = subprocess.run([str(EXE), *a], env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
            assert r.returncode == 2 and not r.stdout, a
        r = subprocess.run([str(EXE), "--child", "presets", str(kit.folder)], env=env, capture_output=True, timeout=60)
        assert [p["why"] for p in json.loads(r.stdout)["presets"]] == [[], []]

    def test_it_stops_after_the_photos_under_way(self, env, kit, tmp_path):
        """Not used by the window yet: the round that runs presets stands on it."""
        d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
        noise = np.random.default_rng(1).integers(0, 65535, (2400, 3600, 3), np.uint16)
        for n in range(10):
            tifffile.imwrite(d / f"n{n}.tif", np.roll(noise, n), photometric="rgb", software="Capture One")
        stop = stopping.Stop()
        p = subprocess.Popen([str(EXE), str(kit.folder / "jxl_photo.py"), "--run-preset", "MASTERS"],
                             env=dict(env, **{stopping.NAME: stop.name}), stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        out = ""
        for line in p.stdout:
            out += line
            if "] OK | " in line:
                stop.set()
        assert p.wait(60) == 130, out
        stop.close()
        made = list(d.parent.rglob("*.jxl"))
        assert 0 < len(made) < 12 and "not started" in out and not list(kit.lib.joinpath("2025").rglob("*.jxl")), out
        assert not [f for f in kit.lib.rglob("*") if ".tmp" in f.name]
        for f in made:
            r = subprocess.run([str(EXE.parent / "tools/libjxl/djxl.exe"), str(f), str(tmp_path / "x.ppm")], capture_output=True)
            assert r.returncode == 0, f

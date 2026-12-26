#!/usr/bin/env python3
"""3.0.0-dev7 (L1): the lists that `jxl_photo.py list --json` writes, run: every kind
of work in every way that is offered, on small real photos; the verdict beside
that of `--run-preset --dry-run`; a kill at every step of a save; two windows at
the same moment; and the pipe as a program sees it.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from _r128_helpers import needs_tools, run
from _r130_helpers import OLD, scene, set_date, write_jpeg, write_tiff
from test_v300_k2_preset_json import KILLER, app  # noqa: F401
from test_v300_l1_list_json import HEAD, kit, words  # noqa: F401


def go(kit, name, *more):  # noqa: F811
    r = subprocess.run([sys.executable, str(kit.app / "jxl_photo.py"), "--run-preset", name, *more],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=kit.env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


# ---- every kind of work in every way ------------------------------------------------

WORK = {        # task: (the kind of its photos, its own words, the modes it is offered in, its results)
    "archive_tiff": (".tif", {"distance": 0.1, "effort": 3}, range(9), ".jxl"),
    "archive_jpeg": (".jpg", {"effort": 3}, range(9), ".jxl"),
    "derive_jxl": (".jxl", {"distance": 1, "effort": 3, "size": 100, "icc": "sRGB", "sharpen": "screen"},
                   range(1, 8), ".jxl"),
    "export_jpeg": (".jxl", {"quality": 90, "size": 100, "icc": "sRGB"}, range(9), ".jpg"),
    "export_png": (".jxl", {}, range(9), ".png"),
    "restore_tiff": (".jxl", {}, (1, 2, 3, 5, 6, 7), ".tif"),
    "recover_jpeg": (".jxl", {}, range(9), ".jpg"),
}


def which(f):
    """Which photo a result of any kind and size holds."""
    import imagecodecs
    if f.suffix == ".jxl":
        a = imagecodecs.png_decode(subprocess.run(["djxl", str(f), "-", "--output_format", "png"],
                                                  capture_output=True).stdout)
    else:
        a = {".tif": imagecodecs.imread, ".png": imagecodecs.imread, ".jpg": imagecodecs.imread}[f.suffix](str(f))
    a = np.asarray(a, float) / (65535 if a.dtype == np.uint16 else 255)
    h, w = a.shape[:2]

    def small(s):
        return np.asarray(Image.fromarray((scene(s) * 255).astype(np.uint8)).resize((w, h)), float) / 255
    off = {s: np.abs(small(s) - a).mean() for s in (1, 2, 3)}
    best = min(off, key=off.get)
    assert off[best] < 0.06 and off[best] * 2 < min(v for s, v in off.items() if s != best), off
    return best


TOKEN = {".tif": "TIFF", ".jpg": "JPEG", ".jxl": "JXL"}


@needs_tools
@pytest.mark.parametrize("task", list(WORK))
def test_every_kind_of_work_in_every_way(kit, tmp_path, task):  # noqa: F811
    """One list, a line for each way, its photos of other scenes. Each result lies
    where the list says, and holds its own photo; the originals stay byte for byte
    with their date; a second run writes nothing."""
    ext, own, modes, made_ext = WORK[task]
    make = tmp_path / "make"
    first = {s: (write_jpeg if task in ("archive_jpeg", "recover_jpeg") else write_tiff)(
        make / f"{s}.{'jpg' if task in ('archive_jpeg', 'recover_jpeg') else 'tif'}", s) for s in (1, 2, 3)}
    photos = first
    if ext == ".jxl":
        script, how = (("jxl_jpeg_transcoder", "--force-transcode") if task == "recover_jpeg"
                       else ("jxl_tiff_encoder", "--distance=0.1"))
        rc, out = run(tmp_path, script, make, "--mode", 0, "--effort", 3, how)
        assert rc == 0, out[-2000:]
        photos = {s: make / f"{s}.jxl" for s in first}
    rows, seeds, lib = [], {}, kit.lib / f"旅 {task}"
    for i, mode in enumerate([*modes, "kept"]):
        folder = lib / f"w{mode}" / f"ev [1] {TOKEN[ext]}"
        source = folder.parent if mode in (6, 7, "kept") else folder
        if mode in (6, 7):
            folder = source / "_EXPORT" / f"{TOKEN[ext]}16"
        folder.mkdir(parents=True)
        photo = folder / f"DSC_{i} (2){ext}"
        shutil.copy(photos[i % 3 + 1], photo)
        set_date(photo, OLD)
        seeds[photo.stem] = i % 3 + 1
        rows.append({"source": str(source), "mode": 2 if mode == "kept" else mode, **(
            {"output": str(lib / f"new {mode}"), "keep_folders": mode == "kept"} if mode in (2, "kept") else
            {"subfolder": folder.name} if mode == 7 else {})})
    before = {f: (f.read_bytes(), f.stat().st_mtime_ns) for f in lib.rglob("*") if f.is_file()}
    a = kit.made(rows, task=task, workers=3, **own)
    assert a["problems"] == []
    rc, out = go(kit, a["name"])
    assert rc == 0, out[-5000:]
    now = {f: f.read_bytes() for f in lib.rglob("*") if f.is_file() and f.suffix != ".md5"}
    made = {f.stem: f for f in now if f not in before}
    assert set(made) == set(seeds) and len(now) == 2 * len(before), sorted(map(str, now))
    cells = kit.loaded(a["list"]["path"], task)[0]
    for (source, dest, mode), row, stem in zip(cells, rows, seeds):
        f, dest = made[stem], Path(dest)
        assert f.suffix == made_ext and which(f) == seeds[stem], (mode, f)
        if mode in (6, 7):
            assert f.parent.parent == Path(source) / "_EXPORT", (mode, f)
        else:
            assert f.parent == (dest / f"ev [1] {TOKEN[ext]}" if row.get("keep_folders") else dest), (mode, f)
        if task == "recover_jpeg":
            assert f.read_bytes() == first[seeds[stem]].read_bytes()
    rc, out = go(kit, a["name"])
    assert rc == 0, out[-5000:]
    assert {f: f.read_bytes() for f in lib.rglob("*") if f.is_file() and f.suffix != ".md5"} == now
    assert {f: (f.read_bytes(), f.stat().st_mtime_ns) for f in before} == before


# ---- the verdict beside the wizard's ---------------------------------------------------

O2 = f"{HEAD},ExportSubfolder,ExportJxlFolder,ExportMarker,KeepFolders"
LISTS = {       # name: (does the wizard run it?, header, lines; {x} is a folder of the library)
    "one of each way": (True, O2, ["{2024},,3,tiff2jxl", "{2025},,0,tiff2jxl", "{E},,6,tiff2jxl",
                                   "{c},{o},2,tiff2jxl,,,,yes"]),
    "7 with a subfolder": (True, O2, ["{E},,7,tiff2jxl,TIFF16"]),
    "7 at the subfolder": (True, HEAD, ["{E}\\_EXPORT\\TIFF16,,7,tiff2jxl"]),
    "7 with none there": (True, O2, ["{E},,7,tiff2jxl,NOPE"]),
    "7 above the marker": (False, HEAD, ["{E},,7,tiff2jxl"]),
    "twice": (False, HEAD, ["{2024},,3,tiff2jxl", "{2024},,6,tiff2jxl"]),
    "twice, flat": (False, HEAD, ["{2024},,0,tiff2jxl", "{2024}\\,,1,tiff2jxl"]),
    "inside": (False, HEAD, ["{2025},,3,tiff2jxl", "{2025}\\deep,,3,tiff2jxl"]),
    "inside a flat one": (True, HEAD, ["{2025},,0,tiff2jxl", "{2025}\\deep,,3,tiff2jxl"]),
    "two lines on one name": (False, HEAD, ["{s1},{o},2,tiff2jxl", "{s2},{o},2,tiff2jxl"]),
    "two lines in one folder": (True, HEAD, ["{s1},{o},2,tiff2jxl", "{2025},{o},2,tiff2jxl"]),
    "one line on one name": (False, HEAD, ["{s},{o},2,tiff2jxl"]),
    "one line, kept apart": (True, O2, ["{s},{o},2,tiff2jxl,,,,yes"]),
    "reads what another makes": (False, HEAD, ["{2024},{o2},2,tiff2jxl", "{o2},,3,tiff2jxl"]),
    "kept folders inside": (False, O2, ["{2025},{2025}\\new,2,tiff2jxl,,,,yes"]),
    "flat inside": (True, HEAD, ["{2025},{2025}\\new,2,tiff2jxl"]),
    "a folder's name that is none": (False, O2, ["{E},,6,tiff2jxl,,a_EXPORT"]),
    "the folder of the photos": (False, O2, ["{E},,7,tiff2jxl,TIFF16,TIFF16"]),
    "a cell of another mode": (False, O2, ["{2024},,3,tiff2jxl,TIFF16"]),
    "own marker": (True, O2, ["{E},,6,tiff2jxl,,,_OUT"]),
    "climbs": (False, HEAD, ["{2024}\\..\\2025,,3,tiff2jxl"]),
    "another direction": (False, HEAD, ["{2024},,3,jxl2tiff"]),
    "an unknown column": (False, f"{HEAD},Resise", ["{2024},,3,tiff2jxl,1"]),
    "no mode": (True, "Source,Destination,Mode", ["{2024}"]),
    "a mode that is none": (False, HEAD, ["{2024},,9,tiff2jxl"]),
    "gone": (None, HEAD, ["{gone},,3,tiff2jxl", "{2024},,3,tiff2jxl"]),
}


@needs_tools
@pytest.mark.parametrize("name", list(LISTS))
def test_the_verdict_is_that_of_a_run(kit, name):  # noqa: F811
    kit.photo("E/_EXPORT/TIFF16/a.tif", "c/x/a.tif", "s1/a.tif", "s2/a.tif", "s/p/a.tif", "s/q/a.tif",
              "o2/z.tif")
    runs, header, lines = LISTS[name]
    text = "\r\n".join([header, *lines])
    for key in ("2024", "2025", "E", "c", "o", "o2", "s", "s1", "s2", "gone"):
        text = text.replace("{%s}" % key, kit.at(key))
    kit.by_hand("M", text + "\r\n", last_staging="", last_effort=1)
    code, out = go(kit, "M", "--dry-run")
    # 2: refused before anything was started; 1: the empty files are no TIFFs,
    # or a folder is gone.
    assert (code == 2) is (runs is False), out[-3000:]
    n = len(lines)
    rc, a = kit.ask(do="save", like="M", name="N", was=kit.was("M"), lists=str(kit.own),
                    rows=[{"n": i + 1} for i in range(n)])
    assert (rc == 2) is (code == 2) and (rc == 0 or a["why"] == "list"), a
    assert rc or ("gone", [1]) == words(a)[0] if runs is None else rc or not a["problems"]


# ---- killed at every step ------------------------------------------------------------------

@pytest.mark.own_process
@pytest.mark.parametrize("case", ["new", "lines", "recipe", "both", "his lines", "his recipe"])
def test_killed_at_every_step_of_a_save(kit, tmp_path, case):  # noqa: F811
    """The old list with the old preset, or the new one with the new; at most a file
    nobody names. A photo's folder is never looked at by this."""
    kit.made([{"source": kit.at("2024"), "mode": 3}, {"source": kit.at("2025"), "mode": 3}], distance=0.1)
    his = case.startswith("his ")
    if his:
        case = case[4:]
        text = (kit.own / "L.csv").read_bytes()
        shutil.rmtree(kit.own)
        kit.by_hand("L", text, **{k: v for k, v in kit.presets()["L"].items() if k == "last_distance"})
        kit.own.mkdir()
    start = {f: f.read_bytes() for f in [kit.config, *kit.own.iterdir(), *kit.hand.iterdir()]}
    q = {"schema": 1, "do": "save", "lists": str(kit.own)}
    if case == "new":
        q.update(name="N", task="archive_tiff", rows=[{"source": kit.at("2024"), "mode": 6}])
    else:
        q.update(preset="L", was=kit.was("L"), rows=[
            {"n": 1}, {"n": 2, "mode": 3 if case == "recipe" else 6}])
        if case != "lines":
            q["distance"] = 0.05
        if his:
            q["yes"] = True
    old = (0.1, [3, 3])
    new = {"new": (0.1, [3, 3]), "lines": (0.1, [3, 6]), "recipe": (0.05, [3, 3]), "both": (0.05, [3, 6])}[case]
    f, states = tmp_path / "killer.py", set()
    f.write_text(KILLER)
    for n in range(1, 100):
        shutil.rmtree(kit.own)
        for x in [*kit.home.iterdir(), *kit.hand.iterdir()]:
            x.unlink()
        kit.own.mkdir()
        for path, data in start.items():
            path.write_bytes(data)
        r = subprocess.run([sys.executable, str(f), str(n), str(kit.tmp), str(kit.app / "jxl_photo.py"),
                            "list", "--json"], input=json.dumps(q).encode() + b"\n", capture_output=True,
                           env=kit.env)
        presets = kit.presets()                             # whole, whatever happened
        a = kit.opened("L")
        now = (a["recipe"]["distance"], [x["mode"] for x in a["rows"]])
        assert now in (old, new), (n, now)
        if "N" in presets:
            assert [x["mode"] for x in kit.opened("N")["rows"]] == [6]
        states.add("N" in presets if case == "new" else now == new)
        unnamed = {x.name for x in kit.own.glob("*.csv")} - {
            Path(p["last_manifest_path"]).name for p in presets.values()}
        assert len(unnamed) <= 1
        # A copy is whole, and it is there before what it is a copy of changes.
        copies = [x.read_bytes() for d in (kit.home, kit.hand) for x in d.iterdir() if ".before-" in x.name]
        assert all(c in start.values() for c in copies) and (not his or now == old or len(copies) == 1)
        if r.returncode == 0:
            assert json.loads(r.stdout.splitlines()[-1])["done"], r.stdout
            break
        assert r.returncode == 9 or r.returncode < 0, (r.returncode, r.stdout, r.stderr[-1500:])
        assert b'"done": true' not in r.stdout
    assert n > 5 and states == {True, False}, (n, states)


# ---- as a program sees it --------------------------------------------------------------------

def start(kit, *args):  # noqa: F811
    return subprocess.Popen([sys.executable, str(kit.app / "jxl_photo.py"), "list", *(args or ["--json"])],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=kit.env)


@pytest.mark.own_process
def test_a_conversation_and_the_exit_codes(kit):  # noqa: F811
    p = start(kit)

    def ask(**d):
        p.stdin.write(json.dumps({"schema": 1, **d}).encode() + b"\n")
        p.stdin.flush()
        while True:
            a = json.loads(p.stdout.readline())
            if "done" in a:
                return a
    try:
        assert ask()["do"] == ["read", "check", "save", "forget"]
        new = {"name": "旅 L", "task": "archive_tiff", "lists": str(kit.own),
               "rows": [{"source": kit.at("2026 京都 [final]"), "mode": 3}]}
        assert ask(do="check", **new)["done"] and not kit.own.exists()
        a = ask(do="save", **new)
        assert a["done"] and Path(a["list"]["path"]).name == "旅 L.csv"
        assert ask(do="read", preset="nobody's")["why"] == "no_preset"
        r = ask(do="read", preset="旅 L")
        assert r["rows"][0]["source"] == kit.at("2026 京都 [final]") and r["sum"] == a["sum"]
        p.stdin.close()
        assert p.wait(30) == 0 and p.stdout.read() == p.stderr.read() == b""
    finally:
        p.kill()
    p = start(kit, "--json", "--force")
    said, _ = p.communicate(b"")
    assert p.returncode == 2 and json.loads(said)["why"] == "command"
    r = subprocess.run([sys.executable, str(kit.app / "jxl_photo.py"), "--help"], capture_output=True,
                       text=True, encoding="utf-8", env=kit.env)
    assert "list --json" not in r.stdout


@pytest.mark.own_process
def test_nobody_reads_the_answers_any_more(kit):  # noqa: F811
    p = start(kit)
    p.stdout.close()
    p.stdin.write(b'{"schema": 1}\n')
    p.stdin.flush()
    assert p.wait(60) == 1
    p.stderr.close()


@pytest.mark.own_process
def test_two_windows_at_the_same_moment(kit):  # noqa: F811
    """One of them changes the list; the other hears that it is not as it was read.
    New lists land all, or say that they did not."""
    kit.made([{"source": kit.at("2024"), "mode": 3}])
    was = kit.was("L")
    q = [{"schema": 1, "do": "save", "lists": str(kit.own), "preset": "L", "was": was,
          "rows": [{"n": 1, "mode": m}]} for m in (0, 1, 6)]
    q += [{"schema": 1, "do": "save", "lists": str(kit.own), "name": "NEW", "task": "archive_tiff",
           "rows": [{"source": kit.at("2025"), "mode": 3}]}] * 3
    procs = [start(kit) for _ in q]
    for p, d in zip(procs, q):
        p.stdin.write(json.dumps(d).encode() + b"\n")
        p.stdin.close()
    said = [json.loads(p.stdout.read().splitlines()[-1]) for p in procs]
    for p in procs:
        assert p.wait(60) == 0
        p.stdout.close()
        p.stderr.close()
    changed = [i for i, a in enumerate(said[:3]) if a["done"]]
    assert len(changed) == 1, said[:3]
    assert all(a["why"] in ("changed", "busy") for i, a in enumerate(said[:3]) if i not in changed), said
    assert kit.opened("L")["rows"][0]["mode"] == (0, 1, 6)[changed[0]]
    assert all(a["done"] or a["why"] in ("busy", "again") for a in said[3:]) and any(a["done"] for a in said[3:])
    assert set(kit.presets()) == {"L"} | {a["name"] for a in said[3:] if a["done"]}

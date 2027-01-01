"""Photos at a time (gui/convert.py, share.py): as many as the computer has
cores, up to 16; fewer when the memory would not hold them, and then said; the
cores shared between the scripts, and the same file whatever the number."""
import hashlib
import json
import os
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
from gui import convert, engine, fits, library, others, parts, paths, server, shell  # noqa: E402

needs = pytest.mark.skipif(os.name != "nt" or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(fits, "free", lambda: (80 << 30, 80 << 30))


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.02)


def photos(d, n, w=320, h=240):
    d.mkdir(parents=True, exist_ok=True)
    a = np.random.default_rng(1).integers(9000, 40000, (h, w, 3), np.uint16)
    out = []
    for i in range(n):
        f = d / f"p{i:02}.tif"
        tifffile.imwrite(f, np.roll(a, i, 0), photometric="rgb", software="Capture One")
        it = library.Item(f.stem, str(f), "", f.stat().st_size)
        it.read_facts()
        out.append(it)
    return out


def picture(f):
    """The sum of the picture in a JXL, without the notes beside it."""
    b, at, h = Path(f).read_bytes(), 0, hashlib.sha256()
    while at < len(b):
        n, kind, k = int.from_bytes(b[at:at + 4], "big"), b[at + 4:at + 8], 8
        if n == 1:
            n, k = int.from_bytes(b[at + 8:at + 16], "big"), 16
        n = n or len(b) - at
        if kind in (b"jxlc", b"jxlp"):
            h.update(b[at + k:at + n])
        at += n
    return h.hexdigest()


# --- how many can be asked for ---------------------------------------------------------------

@pytest.mark.parametrize("cores,most", [(None, 1), (1, 1), (2, 2), (6, 6), (16, 16), (32, 16), (128, 16)])
def test_the_end_of_the_slider_follows_the_machine(monkeypatch, cores, most):
    monkeypatch.setattr(convert.os, "cpu_count", lambda: cores)
    assert convert.lanes_most() == most and 1 <= convert.lanes_default() <= min(8, most)
    for asked, got in ((500, most), (17, most), (1, 1), (-3, 1), (0, convert.lanes_default()), (None, convert.lanes_default())):
        for task in convert.DEFAULTS:
            assert convert.clean_options(task, {"lanes": asked})["lanes"] == got, (asked, task)


def test_page_and_server_have_one_number(monkeypatch):
    a = server.App(shell.NoShell())
    try:
        assert a.get_state({})["computer"]["most"] == convert.lanes_most()
        js = (paths.WEB_DIR / "pace.js").read_text("utf-8")
        assert 'x.n >= x.most' in js and "App.state.computer" in js
    finally:
        a.close()


# --- the memory --------------------------------------------------------------------------------

def test_as_many_as_the_memory_holds(tmp_path, monkeypatch):
    """The scripts' own estimates, and the memory there is now (test_gui_fits.py has the rest)."""
    items = photos(tmp_path / "in", 16)

    def most(mp, task="masters", **o):
        for i in items:
            i.w, i.h = int(mp * 1000), 1000
        return convert.lanes_that_fit(convert.Plan(items, task, {"d": 0.05, "e": 7, **o}, str(tmp_path / "out")), 16)
    monkeypatch.setattr(convert.pace, "cores", lambda: 8)
    monkeypatch.setattr(fits, "free", lambda: (32 << 30, 32 << 30))
    assert most(0.3) == 16 and most(20000) == 1                                      # small ones all, a giant alone
    assert most(45, d=1, e=9) < most(45, d=1) / 3                                    # an effort that takes the whole picture at once
    assert most(45, "phone", d=1, e=9, long=1200) > 2 * most(45, "srgb", format="jxl", d=1, e=9)      # a small copy of it takes little
    assert most(90) < most(45)


def run(items, out, task="masters", **opts):
    r = convert.Run(convert.Plan(items, task, {"d": 0.5, "e": 3, "verify": False, "lanes": 16, **opts}, str(out)), lambda e: None)
    return r


@needs
def test_fewer_than_asked_is_done_and_said(tmp_path, monkeypatch):
    items, ask, asked = photos(tmp_path / "in", 6), engine.probe.ask, []
    monkeypatch.setattr(convert.os, "cpu_count", lambda: 32)
    monkeypatch.setattr(engine.probe, "ask", lambda **q: (asked.append(q["op"]), ask(**q))[1])
    monkeypatch.setattr(convert.pace, "held", lambda pids: [0, 0])
    monkeypatch.setattr(fits, "free", lambda: (2500 << 20, 2500 << 20))              # two of them: most of it goes to the scripts themselves
    r = run(items, tmp_path / "out")
    most = 0
    while r.busy:
        most = max(most, len(r.active))
        time.sleep(0.01)
    p = r.public(True)
    assert (p["lanes"], p["asked"], p["ok"]) == (2, 6, 6) and most <= 2 and asked.count("lanes") == 1
    monkeypatch.setattr(engine.probe, "ask", lambda **q: (_ for _ in ()).throw(RuntimeError("no answer")))
    assert convert.lanes_that_fit(r.plan, 5) == 5                                    # not to be told: as the scripts do then


# --- the cores -------------------------------------------------------------------------------------

def told(tmp_path, lanes):
    """What a script that has one worker gives its cjxl, started by share.py."""
    d = tmp_path / "scripts 写真"
    d.mkdir(exist_ok=True)
    copy_scripts(d, ["jxl_photo_common.py"])
    (d / "asks.py").write_text("import sys, jxl_photo_common as c\nclass G: _CJXL_THREADS = None\nwith c._cjxl_threads_while(G, 1):\n"
                               "    print(c._cjxl_threads_flag(G), sys.argv[1:], __name__)\n", "utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "gui" / "share.py"), str(d), str(lanes), "asks.py", "--serve", "x"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_the_cores_are_shared_by_the_scripts_own_rule(tmp_path):
    import jxl_photo_common as common
    assert common._cjxl_threads_for(1) is None                                       # alone: every core
    for lanes in (1, 2, 8, 16):
        n = common._cjxl_threads_for(lanes)
        assert told(tmp_path, lanes) == f"{['--num_threads=%d' % n] if n else []} ['--serve', 'x'] __main__"


def test_only_what_has_the_rule_is_told(monkeypatch):
    c = engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7, icc="sRGB", lanes=16)
    alone = engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7, icc="sRGB")
    assert c[:2] == paths.child_command("share") and c[2:5] == [str(paths.SCRIPTS_DIR), "16", engine.RECOMPRESSOR]
    assert c[5:] == alone[2:] == engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7, icc="sRGB", lanes=1)[2:]
    with pytest.raises(engine.Refused):
        engine.Serve(engine.ENCODER, ["--delete-source"], lanes=16)


@needs
@pytest.mark.parametrize("task,opts", [("masters", {}), ("masters", {"d": 0}), ("srgb", {"format": "jxl", "d": 1})])
def test_the_same_file_with_any_number(tmp_path, monkeypatch, task, opts):
    monkeypatch.setattr(convert.os, "cpu_count", lambda: 32)
    items, made = photos(tmp_path / "in", 3, 900, 700), {}
    for lanes in (1, 3):
        r = run(items, tmp_path / f"out{lanes}", task, **{"lanes": lanes, **opts})
        r.wait(180)
        assert not r.failed and len(r.ok) == 3 and r.n == lanes, r.failed
        made[lanes] = [picture(f) for f in sorted((tmp_path / f"out{lanes}").glob("*.jxl"))]
    assert made[1] == made[3] and len(set(made[1])) == 3


# --- sixteen at once, stopped ---------------------------------------------------------------------------

@needs
def test_stopped_with_sixteen_under_way(tmp_path, monkeypatch):
    monkeypatch.setattr(convert.os, "cpu_count", lambda: 32)
    monkeypatch.setattr(convert, "lanes_that_fit", lambda plan, n: n)
    serves, start = [], engine.Serve.__init__
    monkeypatch.setattr(engine.Serve, "__init__", lambda s, *a, **k: (serves.append(s), start(s, *a, **k))[1])
    items = photos(tmp_path / "in", 40)
    before = {i.path: hashlib.sha256(Path(i.path).read_bytes()).hexdigest() for i in items}
    r = run(items, tmp_path / "out")
    until(lambda: len(r.active) == 16)
    r.cancel()
    r.cancel()                                                                       # twice is once
    begun = 40 - len(r.queue)
    r.wait(180)
    assert not r.busy and r.cancelled and not r.active and not r.failed, r.failed
    assert len(r.ok) == begun == 40 - len(r.queue) and 16 <= begun < 40               # what was begun is finished, nothing more began
    assert len(list((tmp_path / "out").glob("*.jxl"))) == begun
    for f in (tmp_path / "out").glob("*.jxl"):
        assert subprocess.run([paths.tool("djxl"), str(f), "--disable_output"], capture_output=True).returncode == 0
    assert len(serves) == 16 and all(s.child.p.poll() is not None and s.child.job.running() == 0 for s in serves)
    assert before == {i.path: hashlib.sha256(Path(i.path).read_bytes()).hexdigest() for i in items}


@needs
def test_nothing_lives_on_when_the_window_is_killed_with_sixteen(tmp_path):
    """Convert has no "stop now": this is what ends everything at once."""
    photos(tmp_path / "in", 96, 1200, 900)
    code = f"""
import sys, time
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'tests')!r}]
from pathlib import Path
from gui import convert, library
convert.os.cpu_count = lambda: 32
convert.lanes_that_fit = lambda plan, n: n
items = []
for f in sorted(Path({str(tmp_path / 'in')!r}).glob("*.tif")):
    i = library.Item(f.stem, str(f), "", f.stat().st_size); i.read_facts(); items.append(i)
r = convert.Run(convert.Plan(items, "masters", {{"d": 0.5, "e": 7, "verify": False, "lanes": 16}}, {str(tmp_path / 'out')!r}), lambda e: None)
while len(r.crew.all) < 16: time.sleep(.01)                      # (a photo is at work before its script has started)
print("sixteen", flush=True)
r.wait()
"""
    env = dict(os.environ, JXLGUI_DATA=str(tmp_path / "data"), PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=env)
    try:
        assert p.stdout.readline().strip() == "sixteen"
        kids = _children(p.pid)
        assert len(kids) == 16 and p.poll() is None
    finally:
        p.kill()
        p.wait()
    until(lambda: not [k for k in kids if k in {pid for pid, _ in others.commands()}], 20)
    for f in (tmp_path / "out").glob("*.jxl"):                                        # what is there is whole
        assert subprocess.run([paths.tool("djxl"), str(f), "--disable_output"], capture_output=True).returncode == 0


def _children(parent):
    """The scripts a process has started, asked in one go."""
    r = subprocess.run(["powershell", "-NoProfile", "-c", f"Get-CimInstance Win32_Process -Filter 'ParentProcessId={parent}' | ? {{ $_.CommandLine -like '*share.py*' }} | % {{ $_.ProcessId }}"],
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def test_the_words_are_there():
    words = parts.words()
    assert {"run.fewer", "run.fewer.one", "pace.few"} <= set(words)

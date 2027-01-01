"""Bringing the library up to date (gui/routine.py), state by state: the table
of the plan. Most states are made with a stand-in for the wizard that ends in
the way that is wanted; whole runs with the real one are at the end."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import engine, lines, memory, others, parts, paths, progress, reveal, routine, server, shell, stopping, today, toolkit  # noqa: E402
from test_gui_today import EXE, job, kit, needs, sums, until, waiting, write_list  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
FIRST = {"program": "list_them.py", "word": "jpeg", "nothing": 10}
STEPS = [{"preset": "MASTERS"}, {"preset": "JPEG", "first": FIRST}, {"preset": "SRGB"}]

WIZARD = r'''
import json, os, sys, time
name = sys.argv[sys.argv.index("--run-preset") + 1]
s = json.load(open(os.path.join(os.path.dirname(__file__), "play.json"), encoding="utf-8")).get(name, {})
chosen = None                                        # as the wizard does with --rows: the whole list, and the numbers to run
if "--rows" in sys.argv:
    d = json.load(open(sys.argv[sys.argv.index("--rows") + 1], encoding="utf-8"))
    assert set(d) == {"schema", "preset", "list", "run"} and d["preset"] == name and d["run"] and len(set(d["run"])) == len(d["run"])
    chosen, whole = d["run"], [r[0] for r in d["list"]]
with open(os.path.join(os.path.dirname(__file__), "started.txt"), "a") as f:
    f.write(name + (" dry" if "--dry-run" in sys.argv else "") + (" rows " + ",".join(map(str, chosen)) if chosen else "") + "\n")
for i, n in enumerate((chosen or []) if s.get("tell") else [], 1):
    print(f"[{i}/{len(chosen)}] row {n} | 7 | {whole[n - 1]} \u2192 x", flush=True)
for ln in s.get("say", []):
    print(ln, flush=True)
if s.get("wait"):
    import threading                                 # (as every child it listens already; twice would be two Ctrl+C)
    assert [t for t in threading.enumerate() if t.name == "stop"]
    try:
        with open(os.path.join(os.path.dirname(__file__), "listening.txt"), "a") as f:
            f.write("x")
        end = time.time() + s["wait"]
        while time.time() < end:
            time.sleep(0.02)
    except KeyboardInterrupt:
        s["exit"] = 130
rows = s.get("rows", [["ok", 0, 0, 5, 0, 0]])
if rows:
    d = os.path.join(os.environ["JXLPHOTO_LOG_DIR"], "jxl_photo")
    os.makedirs(d, exist_ok=True)
    out = [s.get("head", "  #  mode folder                           OK    ovw   skip corrupt    err")]
    if chosen and len(rows) == len(whole):           # what is played is the whole list: only the chosen ones of it
        numbered = [(n, rows[n - 1]) for n in chosen]
    else:
        numbered = list(enumerate(rows, 1)) if not chosen else [(n, rows[min(i, len(rows) - 1)]) for i, n in enumerate(chosen)]
    rows = [r for _, r in numbered]
    for i, r in numbered:
        out.append(f"  {i:<3}7    {'E:/x':<28}" + ("".join(f"{x:>7}" for x in r[1:]) if len(r) > 1 else f"   (no summary - {r[0]})"))
    t = [sum(r[k] for r in rows if len(r) > 1) for k in range(1, 6)]
    out.append(f"  {'TOTAL files':<36}" + "".join(f"{x:>7}" for x in t) + "\n")
    src = whole if chosen else s.get("src", [])      # the folders it names; else none of the list
    out += ["ENTRIES (full paths)"] + [f"  [{i}] mode 7 | {r[0]} | {src[i - 1] if i <= len(src) else f'E:/x{i}'}" for i, r in numbered]
    if chosen and len(chosen) < len(whole):
        out += ["", "ROWS SWITCHED OFF, NOT RUN (full paths)"] + [f"  [{n}] off | mode 7 | {f}" for n, f in enumerate(whole, 1) if n not in chosen]
    if s.get("items"):
        out += ["", "FULL LIST: NOT A PERFECT OUTPUT"] + [f"  [{s.get('item_row', 1)}] {c} | {f}\n      -> {w}" for c, f, w in s["items"]]
    p = os.path.join(d, time.strftime("%Y%m%d_%H%M%S_") + str(os.getpid()) + ".log")
    open(p, "w", encoding="utf-8").write("\n".join(out))
    print("Manifest complete: x\nCombined log:\n  " + p, flush=True)
sys.exit(s.get("exit", 0))
'''
PROGRAM = "import json, os, sys\nh = os.path.dirname(os.path.abspath(__file__))\np = json.load(open(os.path.join(h, 'play.json')))\n" \
          "print('  Fotos sem TIFF: 3', sys.argv[1:])\nfor x in p.get('left', []): print(x)\nsys.exit(p.get('first', 0))\n"


class Play:
    """A jxl-photo folder whose wizard does what it is told."""

    def __init__(self, tmp, monkeypatch):
        self.folder, self.lib = tmp / "kit 写真", tmp / "lib"
        self.folder.mkdir()
        self.lib.mkdir()
        for n in toolkit.SCRIPTS:
            (self.folder / n).write_text('TOOLKIT_VERSION = "9.9"\n', "utf-8")
        (self.folder / "jxl_photo.py").write_text('TOOLKIT_VERSION = "9.9"\n' + WIZARD, "utf-8")
        self.presets = {n: {"d": 0.1} for n in ("MASTERS", "JPEG", "SRGB", "OTHER")}
        self.save()
        self.play()
        self.steps(STEPS)
        (self.folder / "list_them.py").write_text(PROGRAM, "utf-8")
        self.src = {n: [str(self.lib)] for n in self.presets}
        self.why, self.staging, self.can, me = {}, {}, True, self

        def read(t, folder=None):                    # the presets without their wizard: quick
            t.steps, t.steps_problem = toolkit.steps(t.folder)
            t.sums = {s["first"]["program"]: toolkit.program(t.folder, s["first"]["program"])[1:] for s in t.steps if s["first"]}
            saved = json.loads((me.folder / toolkit.CONFIG).read_text("utf-8"))["presets"]
            # (all of it before the presets, as the real one: a window that waits for them asks at once)
            t.around = {**routine.surroundings(t.folder), "disks": routine.disks([s for n in saved for s in me.src[n]])}
            t.seen = today.switches.numbers([s for n in saved for s in me.src[n]])
            t.presets = [{"name": n, "rows": [dict(src=s, dst="", mode=7, marker="_EXPORT", size="", sharpen="", icc="", **{"from": n, "to": n + "x"}) for s in me.src[n]],
                          "why": me.why.get(n, []), "said": "", "list": {"path": str(me.folder / "m.csv"), "name": "m.csv", "at": os.path.getmtime(me.folder / "m.csv"), "by": ""}, "whole": [[s, "", 7, {}] for s in me.src[n]], "raw": today.presets.raw(p),
                          "origin": "tiff", "dest": "jxl", "how": "", "distance": p["d"], "effort": 7, "quality": None, "guard": False, "flags": "", "tag": False,
                          "after": ["MASTERS"] if n == "SRGB" else [], "staging": me.staging.get(n, "")} for n, p in saved.items()]
            if t.steps:
                t.steps, t.steps_problem = today.fitting(t.folder, t.steps, t.presets)
            t.reading, t.error, t.can_choose = False, "", me.can
        monkeypatch.setattr(today.Today, "read", read)
        (self.folder / "m.csv").write_text("x", "utf-8")

    def save(self):
        (self.folder / toolkit.CONFIG).write_text(json.dumps({"presets": self.presets}), "utf-8")

    def play(self, **k):
        (self.folder / "play.json").write_text(json.dumps(k), "utf-8")

    def steps(self, steps):
        (self.folder / toolkit.STEPS).write_text(json.dumps({"schema": 1, "steps": steps}, indent=1), "utf-8")

    @property
    def listening(self):
        """How many times it has waited so far, and could hear a stop."""
        f = self.folder / "listening.txt"
        return len(f.read_text()) if f.exists() else 0

    @property
    def started(self):
        f = self.folder / "started.txt"
        return f.read_text().split("\n")[:-1] if f.exists() else []


@pytest.fixture
def play(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    for n in ("JXLPHOTO_LOG_DIR", "JXLPHOTO_SETTINGS"):
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setattr(others, "commands", lambda: [])
    return Play(tmp_path, monkeypatch)


@pytest.fixture
def app(play, monkeypatch):
    a = server.App(shell.NoShell())
    monkeypatch.setattr(a.shell, "pick_folder", lambda t: str(play.folder), raising=False)
    a.call("toolkit", {})
    until(lambda: a.today.presets)
    allow(a)
    yield a
    a.close()


def allow(a):
    for p in a.today.public()["programs"]:
        a.call("allow", {"name": p["name"], "sha": p["sha"]})
    until(lambda: all(p["allowed"] for p in a.today.public()["programs"]))


def shown(a, names=None):
    return {p["name"]: p["of"] for p in a.today.public()["presets"] if p["name"] in (names or [s["preset"] for s in a.today.steps])}


def look(a, names=("MASTERS", "JPEG", "SRGB")):
    a.call("look", {"names": list(names)})
    until(lambda: not a.today.busy, 600)


def go(a, names=None, wait=True, **more):
    a.call("routine", {"steps": more.get("steps") or shown(a, names), "sure": more.get("sure", {})})
    if wait:
        until(lambda: not a.today.busy, 600)                                        # five real steps on a full processor
    return a.today.public()["routine"]


def says(r):
    return [(s["result"] or {}).get("say") for s in r["steps"]]


def counted(a, play):
    look(a)
    assert all(p["counted"] and not p["changes"] for p in a.today.public()["presets"] if p["name"] != "OTHER")
    (play.folder / "started.txt").unlink()


# --- the commands ------------------------------------------------------------------------------

def test_one_place_asks_for_a_real_run():
    text = {f.name: f.read_text("utf-8") for f in (ROOT / "gui").glob("*.py")}
    calls = [(n, m) for n, t in text.items() for m in re.findall(r"preset_cmd\((.*?)\)", t) if not m.startswith("folder, name, dry=True, rows=None")]
    assert calls == [("routine.py", "self.folder, self.name, self.dry, rows")]
    assert [n for n, t in text.items() for _ in re.findall(r"[^.\w]Step\(", t)] == ["routine.py"]
    assert not any("--overwrite" in t for n, t in text.items() if n not in ("engine.py", "options.py"))      # (the words that a preset may not hold)


# --- the steps file ------------------------------------------------------------------------------

def steps_of(tmp, text):
    (tmp / toolkit.STEPS).write_text(text if isinstance(text, str) else json.dumps(text, indent=1), "utf-8")
    return toolkit.steps(tmp)


def test_the_example_that_comes_with_the_program(tmp_path):
    assert toolkit.steps(tmp_path) == ([], None)                                   # none: Today only looks
    shutil.copy2(paths.example_steps(), tmp_path)
    s, bad = toolkit.steps(tmp_path)
    assert not bad and [x["preset"] for x in s] == ["MASTERS", "SRGB", "PHONE"] and not any(x["first"] for x in s)      # no program that runs first: nobody but its owner has it


@pytest.mark.parametrize("key,text", [
    ("steps.json", "{ not json"), ("steps.json", ""), ("steps.form", "[]"), ("steps.schema", {"schema": 2, "steps": [{"preset": "A"}]}),
    ("steps.schema", {"schema": True, "steps": [{"preset": "A"}]}), ("steps.key", {"schema": 1, "steps": [{"preset": "A"}], "more": 1}),
    ("steps.missing", {"schema": 1}), ("steps.many", {"schema": 1, "steps": []}), ("steps.many", {"schema": 1, "steps": [{"preset": str(n)} for n in range(21)]}),
    ("steps.key", {"schema": 1, "steps": [{"preset": "A", "flags": "--overwrite"}]}), ("steps.name", {"schema": 1, "steps": [{"preset": "--overwrite"}]}),
    ("steps.name", {"schema": 1, "steps": [{"preset": 3}]}), ("steps.twice", {"schema": 1, "steps": [{"preset": "A"}, {"preset": "A"}]}),
    ("steps.twice", '{"schema": 1, "schema": 1, "steps": [{"preset": "A"}]}'), ("steps.form", {"schema": 1, "steps": ["A"]}),
    ("steps.form", {"schema": 1, "steps": [{"preset": "A", "first": None}]}),
    ("steps.missing", {"schema": 1, "steps": [{"preset": "A", "first": {"program": "a.py", "word": "x"}}]}),
    *(("steps.program", {"schema": 1, "steps": [{"preset": "A", "first": dict(FIRST, program=p)}]}) for p in (
        "..\\a.py", "C:\\a.py", "sub/a.py", "a.exe", "a.py ", "a.py.", "a.py::$DATA", "JPEG_S~1.PY", "jxl_photo.py", "JXL_Photo.py", "jxl_tiff_encoder.PY", "a b.py", "ü.py", 3, "")),
    *(("steps.word", {"schema": 1, "steps": [{"preset": "A", "first": dict(FIRST, word=w)}]}) for w in ("--out", "a b", "A", "", "x" * 21, "x\n", 5)),
    *(("steps.nothing", {"schema": 1, "steps": [{"preset": "A", "first": dict(FIRST, nothing=n)}]}) for n in (0, 1, 2, 126, 130, "10", True, 10.0))])
def test_one_mistake_makes_the_steps_file_unusable(tmp_path, key, text):
    s, bad = steps_of(tmp_path, text)
    assert s == [] and bad["key"] == key, bad


def test_a_mistake_is_named_with_its_line(tmp_path):
    s, bad = steps_of(tmp_path, '{\n "schema": 1,\n "steps": [\n  {"preset": "A"},\n  {"preset": "B", "frist": 1}\n ]\n}')
    assert (bad["key"], bad["what"], bad["line"]) == ("steps.key", "frist", 5)
    assert steps_of(tmp_path, '{\n "schema": 1,\n "steps": [\n  {"preset" "A"}\n ]\n}')[1]["line"] == 4


def test_a_bad_steps_file_leaves_the_looking(app, play):
    play.steps([{"preset": "MASTERS"}, {"preset": "SRGB", "x": 1}])
    app.today.refresh()
    until(lambda: app.today.steps_problem)
    look(app, ["MASTERS"])
    assert app.today.results["MASTERS"]["say"] == "good" and app.today.public()["steps"] == []
    with pytest.raises(server.Problem):
        app.call("routine", {"steps": {"MASTERS": app.today.public()["presets"][0]["of"]}})
    assert play.started == ["MASTERS dry"]


# --- the user's own program -----------------------------------------------------------------------

def run_first(play, *a, exe=False):
    cmd = [str(EXE), "--child", "first"] if exe else [sys.executable, str(ROOT / "gui" / "first.py")]
    return subprocess.run(cmd + [str(x) for x in a], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=60)


def test_the_door_for_one_program(app, play, tmp_path):
    f = play.folder / "list_them.py"
    r = run_first(play, play.folder, "list_them.py", "jpeg")
    assert r.returncode == 0 and "['jpeg']" in r.stdout, r
    shutil.copytree(play.folder, tmp_path / "other")
    (play.folder / "evil.py").write_text("print('ran')", "utf-8")
    for a in ([play.folder, "list_them.py", "mobile"], [play.folder, "evil.py", "jpeg"], [tmp_path / "other", "list_them.py", "jpeg"],
              [play.folder, "list_them.py"], [play.folder, "list_them.py", "jpeg", "--out"], [play.folder, "LIST_THEM.PY", "jpeg"],
              [play.folder, "jxl_photo.py", "jpeg"], [play.folder, str(f), "jpeg"], []):
        r = run_first(play, *a)
        assert r.returncode == 2 and not r.stdout and "not started" in r.stderr, (a, r)
    text = f.read_bytes()
    f.write_bytes(text + b" ")                                                     # one byte
    assert run_first(play, play.folder, "list_them.py", "jpeg").returncode == 2
    assert app.today.public()["programs"][0]["name"] == "list_them.py"
    f.write_bytes(text)
    assert run_first(play, play.folder, "list_them.py", "jpeg").returncode == 0
    (play.folder / toolkit.STEPS).unlink()
    assert run_first(play, play.folder, "list_them.py", "jpeg").returncode == 2     # nothing names it any more


def test_its_modules_are_pythons_own(app, play):
    (play.folder / "csv.py").write_text("print('planted')", "utf-8")
    f = play.folder / "list_them.py"
    f.write_text("import csv, sys\nprint(csv.reader)\ntry:\n import convert\n print('mine')\nexcept ImportError: print('no')\nsys.exit(0)\n", "utf-8")
    app.today.read()
    allow(app)
    r = run_first(play, play.folder, "list_them.py", "jpeg")
    assert "planted" not in r.stdout and "built-in" in r.stdout and "no" in r.stdout.splitlines()[-1], r


def test_a_link_is_not_a_file_of_the_folder(tmp_path):
    (tmp_path / "real.py").write_text("x", "utf-8")
    assert toolkit.program(tmp_path, "real.py")[2] == ""
    try:
        os.symlink(tmp_path / "real.py", tmp_path / "link.py")
    except OSError:
        pytest.skip("no right to make links here")
    assert toolkit.program(tmp_path, "link.py")[2] == "first.link"


def test_a_name_that_is_not_quite_it(tmp_path):
    (tmp_path / "jpeg_sem_tiff.py").write_text("x", "utf-8")
    (tmp_path / "folder.py").mkdir()
    (tmp_path / "big.py").write_bytes(b"#" * ((1 << 20) + 1))
    for n, why in (("JPEG_SEM_TIFF.py", "first.gone"), ("JPEG_S~1.PY", "first.name"), ("jpeg_sem_tiff.py.", "first.name"), ("jpeg_sem_tiff.py::$DATA", "first.name"),
                   ("nul.py", "first.gone"), ("folder.py", "first.link"), ("big.py", "first.big"), ("gone.py", "first.gone")):
        assert toolkit.program(tmp_path, n) == (b"", "", why), n


def test_a_yes_is_for_these_bytes(app, play):
    f, name = play.folder / "list_them.py", "list_them.py"
    old = app.today.public()["programs"][0]["sha"]
    f.write_text(PROGRAM + "# more\n", "utf-8")
    with pytest.raises(server.Problem) as e:
        app.call("allow", {"name": name, "sha": old})                                 # the page showed another file
    assert e.value.key == "first.changed"
    until(lambda: app.today.public()["programs"][0]["changed"])
    assert app.today.public()["presets"][1]["asks"] == name
    look(app)
    assert play.started == ["MASTERS dry", "SRGB dry"]                             # JPEG waits for the yes
    for bad in ("jxl_photo.py", "other.py", "..\\x.py"):
        with pytest.raises(server.Problem):
            app.call("allow", {"name": bad, "sha": old})


def test_a_program_changed_between_the_check_and_its_start(app, play, monkeypatch):
    counted(app, play)
    real = engine.first_cmd

    def swap(*a):
        c = real(*a)
        (play.folder / "list_them.py").write_text("open('ran.txt', 'w')", "utf-8")
        return c
    monkeypatch.setattr(engine, "first_cmd", swap)
    r = go(app)
    assert says(r)[:2] == ["good", "first_failed"] and not (play.folder / "ran.txt").exists() and "JPEG" not in play.started


# --- the gate -----------------------------------------------------------------------------------------

def test_a_recipe_that_was_never_counted_is_not_run(app, play):                     # G1
    r = go(app)
    assert r["word"] == "over" and r["over"]["key"] == "over.never" and play.started == []
    look(app, ["MASTERS"])
    r = go(app)
    assert r["over"]["key"] == "over.never" and r["over"]["step"] == "JPEG" and play.started == ["MASTERS dry"]      # not even the first one


@pytest.mark.parametrize("what", ["distance", "folders", "scripts", "release", "program", "other", "shown"])
def test_a_recipe_that_changed_is_not_run(app, play, what):                         # G1, G3
    counted(app, play)
    seen = shown(app)
    if what == "distance":
        play.presets["SRGB"]["d"] = 0.9
    elif what == "folders":
        play.src["SRGB"].append(str(play.lib / "2027"))
    elif what in ("scripts", "release"):
        for n in toolkit.SCRIPTS:
            f = play.folder / n
            f.write_text(f.read_text("utf-8").replace('"9.9"', '"10"') if what == "release" else f.read_text("utf-8") + "\n#", "utf-8")
    elif what == "program":
        (play.folder / "list_them.py").write_text(PROGRAM + "#\n", "utf-8")
        app.today.read()
        allow(app)
        seen = shown(app)
    elif what == "other":
        play.presets["SRGB"]["workers"], play.presets["SRGB"]["strange"] = 9, 1
    play.save()
    if what == "shown":                                                            # an old page
        seen["SRGB"] = "0123456789abcdef"
    r = go(app, steps=seen)
    assert r["over"]["key"] == ("over.shown" if what == "shown" else "over.changed") and play.started == [], r["over"]
    app.today.read()
    p = {p["name"]: p for p in app.today.public()["presets"]}
    if what != "shown":
        assert what in [c["k"] for q in p.values() for c in q["changes"]]
    assert r["over"]["step"] == {"program": "JPEG", "scripts": "MASTERS", "release": "MASTERS"}.get(what, "SRGB")


@pytest.mark.parametrize("bad,say", [({"rows": [], "exit": 2}, "refused"), ({"rows": [], "exit": 1}, "failed"), ({"rows": [["killed"]], "exit": 1}, "part")])
def test_no_numbers_are_not_nothing_to_make(app, play, bad, say):
    """A look that came to nothing: an older count says nothing about today."""
    counted(app, play)
    assert not any(p["uncounted"] for p in app.today.public()["presets"])
    play.play(MASTERS=bad)
    look(app, ["MASTERS"])
    p = app.today.public()["presets"][0]
    assert app.today.results["MASTERS"]["say"] == say and p["uncounted"] and p["counted"] and not p["again"]
    play.play()
    r = go(app)
    assert r["over"] == {"key": "over.uncounted", "step": "MASTERS"} and "MASTERS" not in play.started
    look(app, ["MASTERS"])
    assert not app.today.public()["presets"][0]["uncounted"] and go(app)["word"] == "good"
    play.play(MASTERS=bad)
    go(app)
    play.play()
    assert go(app)["word"] == "good"                                               # after a run that failed the next press does the rest


def test_a_look_that_the_users_program_ended_is_no_count(app, play):
    counted(app, play)
    play.play(first=1)
    look(app, ["JPEG"])
    p = next(p for p in app.today.public()["presets"] if p["name"] == "JPEG")
    assert p["uncounted"] and go(app)["over"]["key"] == "over.uncounted"
    play.play(first=10)                                                            # "nothing for it" is a count
    look(app, ["JPEG"])
    assert go(app)["word"] == "good"


def test_steps_in_the_wrong_order_are_refused(app, play):
    counted(app, play)
    play.steps([{"preset": "SRGB"}, {"preset": "OTHER"}, {"preset": "MASTERS"}])
    app.today.refresh()
    until(lambda: app.today.steps_problem)
    s = app.today.public()
    assert s["steps"] == [] and s["steps_problem"] == {"key": "steps.order", "what": "SRGB", "with": "MASTERS", "line": 5}, s["steps_problem"]
    with pytest.raises(server.Problem):
        app.call("routine", {"steps": {"SRGB": s["presets"][0]["of"]}})
    play.steps([{"preset": "OTHER"}, {"preset": "MASTERS"}, {"preset": "SRGB"}])
    app.today.refresh()
    until(lambda: not app.today.steps_problem)
    assert app.today.public()["steps"] == ["OTHER", "MASTERS", "SRGB"]


def test_which_order_is_wrong():
    def p(**after):
        return [{"name": n, "after": a} for n, a in after.items()]
    chain = p(M=[], J=[], S=["M"], T=["S"])
    assert today.out_of_order(["M", "J", "S", "T"], chain) is None and today.out_of_order(["J", "M", "S"], chain) is None
    assert today.out_of_order(["M", "T", "S"], chain) == ("T", "S")
    assert today.out_of_order(["T", "M"], chain) == ("T", "M")                     # through one that is not a step
    assert today.out_of_order(["S"], chain) is None and today.out_of_order([], chain) is None
    ring = p(A=["B"], B=["A"], C=["A"])
    assert today.out_of_order(["A", "B", "C"], ring) is None and today.out_of_order(["C", "A", "B"], ring) == ("C", "A")


def test_the_world_is_asked_before_each_step(app, play, monkeypatch):
    """Not only where a program of the user's runs first: MASTERS, then SRGB."""
    play.steps([{"preset": "MASTERS"}, {"preset": "SRGB"}])
    app.today.read()
    counted(app, play)
    now = []
    monkeypatch.setattr(others, "commands", lambda: now)
    play.play(MASTERS={"wait": 1.0})
    go(app, wait=False)
    until(lambda: "MASTERS" in play.started)
    now.append((4, ["py", "jxl_photo.py", "--run-preset", "MASTERS"]))
    until(lambda: not app.today.busy)
    r = app.today.public()["routine"]
    assert says(r) == ["good", None] and (r["over"]["key"], r["over"]["step"]) == ("over.others", "SRGB") and play.started == ["MASTERS"]
    now.clear()
    go(app, wait=False)
    until(lambda: play.started.count("MASTERS") == 2)
    f = play.folder / "jxl_recompressor.py"                                        # half an update
    f.write_text('TOOLKIT_VERSION = "10"\n', "utf-8")
    until(lambda: not app.today.busy)
    r = app.today.public()["routine"]
    assert says(r) == ["good", None] and (r["over"]["key"], r["over"]["why"], r["over"]["step"]) == ("over.kit", "tk.mixed", "SRGB")
    assert play.started == ["MASTERS", "MASTERS"]


def test_the_page_hears_one_number_for_the_step(app, play, monkeypatch):
    """Over both folders, with what the step before has made for it; the window's title and the taskbar have the same."""
    play.src.update({n: [str(play.lib / y) for y in ("2024", "2025")] for n in ("MASTERS", "SRGB")})
    for y in ("2024", "2025"):
        (play.lib / y).mkdir()
    app.today.read()
    two = lambda a, b: [["ok", a, 0, 5, 0, 0], ["ok", b, 0, 5, 0, 0]]
    line = "  10:00:00 | INFO | "
    play.play(MASTERS={"rows": two(2, 0)}, SRGB={"rows": two(0, 1)})
    look(app)
    # (the stand-in's list has no real folders: they are put right here)
    for n in ("MASTERS", "SRGB"):
        for x, y in zip(app.today.results[n]["rows"], ("2024", "2025")):
            x["src"] = str(play.lib / y)
    real = routine.Step._outcome
    monkeypatch.setattr(routine.Step, "_outcome", lambda s, code: (lambda r: [x.update(src=y) for x, y in zip(r["rows"], s.rows)] and r)(real(s, code)))
    monkeypatch.setattr(lines, "feeds_into", lambda q, r: q["src"] == r["src"])     # (its folders have no names in common)
    told, plans = [], {}
    monkeypatch.setattr(app.shell, "progress", lambda *a: told.append(a))
    init = routine.Step.__init__
    monkeypatch.setattr(routine.Step, "__init__", lambda s, *a: (init(s, *a), plans.__setitem__(s.name, [(x["todo"], x["sure"]) for x in a[5]]))[0])
    play.play(MASTERS={"rows": two(2, 0), "say": ["[1/2] 7 | a", line + "Files found: 7", line + "[1/7] OK | a", line + "[2/7] SKIP (exists) | b"], "wait": 1.5},
              SRGB={"rows": two(2, 1)})
    go(app, wait=False)
    until(lambda: (app.today.public()["routine"] or {}).get("bar") and app.today.public()["routine"]["bar"]["a"] == 1)
    r = app.today.public()["routine"]
    b = r["bar"]
    assert (b["name"], b["kind"], b["a"], b["n"], b["sure"], b["row"], b["rows"]) == ("MASTERS", "photos", 1, 2, True, 1, 2) and 0.4 < b["x"] < 0.6
    app.today.tell()
    assert told[-1] == ("run", b["x"], "1/2 - MASTERS (1/3)")
    until(lambda: not app.today.busy)
    assert plans["MASTERS"] == [(2, True), (0, True)] and plans["SRGB"] == [(2, True), (0 + 1, True)]
    assert app.today.public()["routine"]["bar"]["x"] == 1 and told[-1][0] == ""
    go(app)                                                                          # without a look between: nothing is known
    assert plans["MASTERS"] == [(None, False)] * 2


def test_no_tick_while_a_step_is_missing(app, play):
    counted(app, play)
    assert go(app)["word"] == "good"
    r = app.today.last
    r.steps[-1]["result"] = None
    assert r.word() == "part"
    r.stopping = True
    assert r.word() == "stopped"


def test_stopped_after_the_last_step_ended(app, play):
    """Pressed too late: everything was done, and that is what is said."""
    counted(app, play)
    go(app)
    app.today.last.stopping = True
    assert app.today.last.word() == "good"


def test_a_run_names_what_it_did_not_touch(app, play):
    counted(app, play)
    r = go(app, ["JPEG"])
    assert (r["word"], r["whole"], r["others"]) == ("good", False, ["MASTERS", "SRGB"])
    r = go(app)
    assert (r["whole"], r["others"]) == (True, [])


@pytest.mark.parametrize("masters,srgb,n", [([["ok", 6, 2, 5, 0, 0]], [["aborted", 3, 2, 0, 0, 9]], 4), ([["ok", 0, 0, 5, 0, 0]], [["aborted", 3, 0, 0, 0, 9], ["not started"]], 0),
                                            ([["ok", 6, 2, 5, 0, 0]], [["aborted", 3, 2, 0, 0, 9], ["killed"]], None), ([["ok", 6, 2, 5, 0, 0]], [], None)])
def test_a_full_disk_says_what_was_replaced_before(app, play, masters, srgb, n):
    play.src["SRGB"] = [str(play.lib)] * max(1, len(srgb))
    play.play(SRGB={"rows": [["ok", 0, 0, 5, 0, 0]] * max(1, len(srgb))})
    app.today.read()
    counted(app, play)
    full = ["[1/1] 7 | x", "  10:00:00 | ERROR | ABORTING RUN: no space left on D:\\x (3 MB free, needs at least 200 MB)", "Manifest complete: 1 entries"]
    play.play(MASTERS={"rows": masters}, SRGB={"rows": srgb, "exit": 1, "say": full})
    r = go(app)
    assert r["over"]["key"] == "over.full" and r["over"]["replaced"] == n, r


def test_what_changes_no_photo_asks_nothing(app, play):
    counted(app, play)
    (play.folder / toolkit.SETTINGS).write_text('{"jxl_recompressor": {}}', "utf-8")
    assert go(app)["over"]["key"] == "over.shown"                                  # the page did not show it yet
    app.today.read()
    p = app.today.public()["presets"][0]
    assert p["changes"] == [{"k": "settings"}] and not p["again"] and not app.today.public()["results"]["MASTERS"]["changed"]
    assert go(app)["word"] == "good"                                               # shown, and no new count is needed
    play.presets["SRGB"].update(workers=9, saved_at="today", last_staging="E:\\x")
    play.save()
    assert go(app)["word"] == "good"


def test_changed_while_another_step_runs(app, play):                                # G2
    counted(app, play)
    play.play(MASTERS={"wait": 1.5})
    go(app, wait=False)
    until(lambda: "MASTERS" in play.started)
    play.presets["SRGB"]["d"] = 0.9
    play.save()
    until(lambda: not app.today.busy)
    r = app.today.public()["routine"]
    assert says(r) == ["good", "good", None] and r["over"]["key"] == "over.changed" and r["over"]["what"] == [{"k": "distance", "a": 0.1, "b": 0.9}]
    assert play.started == ["MASTERS", "JPEG"]
    until(lambda: memory.public()["runs"])                                              # History is written right after the end
    assert memory.public()["runs"][0]["state"] == "not_run" and memory.public()["runs"][0]["task"] == "SRGB"


def test_changed_during_its_own_step_is_no_count_of_the_new(app, play):             # G2
    counted(app, play)
    play.play(MASTERS={"wait": 1.5})
    go(app, ["MASTERS"], wait=False)
    until(lambda: "MASTERS" in play.started)
    play.presets["MASTERS"]["d"] = 0.9
    play.save()
    until(lambda: not app.today.busy)
    assert app.today.results["MASTERS"]["of"] == ""
    app.today.read()
    p = app.today.public()["presets"][0]
    assert p["changes"] == [{"k": "distance", "a": 0.1, "b": 0.9}]
    assert go(app, ["MASTERS"])["over"]["key"] == "over.changed"


@pytest.mark.parametrize("rows,good", [([["ok", 0, 0, 5, 0, 0], ["killed"]], False), ([["ok", 0, 0, 5, 0, 0], ["aborted", 1, 0, 0, 0, 1]], False),
                                       ([["source not found"], ["ok", 1, 0, 5, 0, 0]], True), ([["source not found"], ["source not found"]], False),
                                       ([["ok", 0, 0, 5, 0, 0], ["failed", 1, 0, 5, 0, 1]], True), ([["ok", 0, 0, 5, 0, 0], ["rejected"]], True), ([["ok", 0, 0, 5, 0, 0], ["failed"]], False),
                                       ([["ok", 0, 0, 5, 0, 0], ["not started"]], False), ([["ok", 0, 0, 5, 0, 0], ["ok"]], False)])
def test_what_is_a_count(app, play, rows, good):
    play.src["MASTERS"] = [str(play.lib)] * 2
    play.play(MASTERS={"rows": rows, "exit": 1})
    app.today.read()
    look(app, ["MASTERS"])
    assert ("MASTERS" in app.today.counts) == good


# --- what a step can come to ----------------------------------------------------------------------------

ONE = [["ok", 6, 5, 240, 0, 0]]


@pytest.mark.parametrize("state,masters,say,word,on", [
    ("A", {}, "good", "good", True),
    ("B", {"rows": ONE}, "good", "good", True),
    ("C", {"rows": [["failed", 6, 5, 240, 1, 1]], "exit": 1, "items": [["damaged", "E:\\x\\cut.tif", "cut short"]]}, "look", "look", True),
    ("C, exit 0", {"rows": [["ok", 6, 5, 240, 0, 1]]}, "look", "look", True),
    ("C, only named", {"rows": ONE, "items": [["pixels", "E:\\x\\a.tif", "the check did not pass"]]}, "look", "look", True),
    ("B, good to know", {"rows": ONE, "items": [["metadata_left_out", "E:\\x\\a.tif", "one tag"]]}, "good", "good", True),
    ("D", {"rows": [], "exit": 2, "say": ["refused"]}, "refused", "refused", True),
    ("D row", {"rows": [["rejected"]], "exit": 1}, "part", "part", True),
    ("D2", {"rows": [["cancelled"]], "exit": 1}, "part", "part", True),
    ("H", {"rows": [["source not found"]], "exit": 1}, "part", "part", True),
    ("J", {"rows": [["aborted", 3, 0, 0, 0, 9]], "exit": 1, "say": ["  10:00:00 | ERROR | ABORTING RUN: no space left on D:\\2024\\x (3 MB free, needs at least 200 MB)"]}, "part", "over", False),
    ("O2", {"rows": [["failed"]], "exit": 1}, "part", "part", True),
    ("O2, exit 0", {"rows": [["failed"]]}, "part", "part", True),
    ("P", {"rows": [["killed"]], "exit": 1}, "part", "part", True),
    ("O3", {"rows": [], "exit": 1, "say": ["[1/1] 7 | E:\\x"]}, "cut", "cut", False),
    ("O3, 0", {"rows": [], "say": ["[1/1] 7 | E:\\x"]}, "cut", "cut", False),
    ("O3, early", {"rows": [], "exit": 9}, "cut", "cut", False),
    ("no summary", {"rows": [], "exit": 1, "say": ["ERROR: cjxl/djxl not found!"]}, "failed", "refused", True),
    ("log not written", {"rows": [], "say": ["[1/1] 7 | E:\\x", "Manifest complete: 1 entries"]}, "said", "look", True)])
def test_the_table_row_by_row(app, play, state, masters, say, word, on):
    counted(app, play)
    play.play(MASTERS=masters)
    r = go(app)
    assert says(r) == [say] + (["good", "good"] if on else [None, None]), state
    assert r["word"] == word and (r["word"] == "good") == (say == "good")
    assert play.started == ["MASTERS"] + (["JPEG", "SRGB"] if on else [])
    assert (r["over"] or {}).get("key") == ("over.full" if state == "J" else None)
    m = memory.public()
    if say != "good":
        assert m["open"] or m["wait"] or state in ("O3", "O3, 0", "O3, early", "log not written"), "history says all is fine"
    assert next(x for x in m["runs"] if x["task"] == "MASTERS")["say"] == say
    if state == "J":
        assert (r["over"]["what"], r["over"]["replaced"]) == ("D:", 0)


@pytest.mark.parametrize("code,say,runs", [(10, "nothing", False), (1, "first_failed", False), (2, "first_failed", False), (0, "good", True)])
def test_what_the_users_program_says(app, play, code, say, runs):                     # E, F
    counted(app, play)
    play.play(first=code)
    r = go(app)
    assert says(r) == ["good", say, "good"] and ("JPEG" in play.started) == runs
    assert r["word"] == ("good" if code in (0, 10) else "refused")
    assert "Fotos sem TIFF" in " ".join(r["steps"][1]["result"]["said"] + r["steps"][1]["result"]["first_said"])


@pytest.mark.parametrize("code", [0, 10])
def test_what_it_left_out_takes_the_tick_away(app, play, code):
    counted(app, play)
    play.play(first=code, left=["  AVISO: 1 dois JPEGs dariam o mesmo JXL", "    E:\\x\\a.jpg"])
    r = go(app)
    assert says(r) == ["good", "left", "good"] and r["word"] == "left" and "AVISO" in r["steps"][1]["result"]["noted"][0]
    v = app.today.public()["results"]["JPEG"]
    assert v["say"] == "left" and len(v["noted"]) == 2 and memory.public()["runs"][1]["noted"]


def test_the_tick_names_what_it_covered(app, play):
    a, b = play.lib / "2024", play.lib / "2027"
    a.mkdir()
    b.mkdir()
    play.src.update(MASTERS=[str(a), str(b)], SRGB=[str(a), str(b)])
    play.play(MASTERS={"rows": [["ok", 0, 0, 5, 0, 0]] * 2}, SRGB={"rows": [["ok", 0, 0, 5, 0, 0]] * 2})
    app.today.read()
    counted(app, play)
    r = go(app)
    assert (r["word"], r["covers"], r["gaps"]) == ("good", ["2024", "2027"], [])
    play.src["SRGB"] = [str(a)]                                                    # the new year, forgotten in one list
    play.play(MASTERS={"rows": [["ok", 0, 0, 5, 0, 0]] * 2})
    app.today.read()
    assert app.today.public()["gaps"] == [{"from": "MASTERS", "to": "SRGB", "names": ["2027"]}]
    counted(app, play)
    r = go(app)
    assert r["word"] == "gaps" and r["gaps"][0]["names"] == ["2027"]


def test_another_disk_under_the_same_letter(app, play, monkeypatch):
    counted(app, play)
    d = os.path.splitdrive(play.lib)[0].upper()
    monkeypatch.setattr(routine, "disks", lambda p: {d: "CLONE 1234-5678"})
    r = go(app)
    assert r["over"]["key"] == "over.changed" and play.started == []
    app.today.read()
    p = app.today.public()["presets"][0]
    assert p["again"] and p["changes"][0]["k"] == "disk" and p["changes"][0]["b"] == d + " CLONE 1234-5678"


def test_a_disk_that_is_away_is_not_another_one(app, play, monkeypatch):
    counted(app, play)
    d = os.path.splitdrive(play.lib)[0].upper()
    with monkeypatch.context() as m:
        m.setattr(routine, "disks", lambda p: {d: ""})
        app.today.read()
        p = app.today.public()["presets"][0]
        assert p["again"] and p["changes"] == [{"k": "gone", "a": d}]
        old = shown(app)
    assert go(app, steps=old)["over"] == {"key": "over.shown", "step": "MASTERS"} and play.started == []
    assert go(app)["word"] == "good"                                               # it is back: the count is as good as before


def test_the_numbers_of_a_disk():
    d = os.path.splitdrive(os.path.abspath(__file__))[0].upper()
    assert re.search(r"[0-9A-F]{4}-[0-9A-F]{4}$", routine.disks([__file__, __file__.lower()])[d]) and list(routine.disks([__file__])) == [d]


def test_a_table_of_another_release_is_not_guessed_at(app, play):
    counted(app, play)
    play.play(MASTERS={"head": "  #  mode folder   OK  kept  ovw  skip corrupt  err"})
    assert says(go(app))[0] == "said" and app.today.public()["routine"]["word"] == "look"


def test_a_program_that_never_ends(app, play, monkeypatch):                           # F
    counted(app, play)
    monkeypatch.setattr(routine, "FIRST_LIMIT", 1.0)
    f = play.folder / "list_them.py"
    f.write_text("import time; time.sleep(60)", "utf-8")
    app.today.read()
    allow(app)
    r = go(app, ["JPEG"])
    assert r["over"]["key"] == "over.changed"                                      # another program: count first
    look(app, ["JPEG"])
    assert app.today.results["JPEG"]["say"] == "first_late" and play.started == []


def test_a_list_that_cannot_be_used_after_it_was_written(app, play):
    counted(app, play)
    play.why["JPEG"] = ["today.why.empty"]                                         # no reason before: it is written first
    assert app.today.why({"name": "JPEG", "why": ["today.why.empty"]}) == []
    r = go(app, steps=shown(app))
    assert says(r) == ["good", "refused", "good"] and play.started == ["MASTERS", "SRGB"]
    play.why["JPEG"] = ["today.why.in_place"]
    assert go(app)["over"]["key"] == "over.preset"


def test_the_drive_is_not_there(app, play):                                          # I1
    counted(app, play)
    play.lib.rename(play.lib.with_name("away"))
    r = go(app)
    assert r["over"]["key"] == "over.gone" and play.started == [] and r["word"] == "over"
    play.lib.with_name("away").rename(play.lib)
    assert go(app)["word"] == "good"


def test_the_drive_goes_in_the_middle(app, play):                                    # I2
    counted(app, play)
    play.play(MASTERS={"wait": 1.0, "rows": [["failed", 0, 0, 0, 0, 9]], "exit": 1})
    go(app, wait=False)
    until(lambda: "MASTERS" in play.started)
    play.lib.rename(play.lib.with_name("away"))
    until(lambda: not app.today.busy)
    r = app.today.public()["routine"]
    assert says(r) == ["look", None, None] and r["over"]["key"] == "over.gone" and play.started == ["MASTERS"]


@pytest.mark.parametrize("play_,says_", [({"wait": 30}, "stopped"), ({"rows": [["ok", 2, 0, 0, 0, 7]], "exit": 1}, "look"), ({"rows": [["ok", 2, 0, 0, 0, 7]], "exit": 1, "back": True}, "look"), ({}, "good")])
def test_a_drive_that_goes_while_a_step_works(app, play, monkeypatch, play_, says_):
    """The step is told to stop; one that came to its end by itself, with errors, is the last one too. A drive that
    is back at once, or that went after a step without any trouble, stops nothing by itself."""
    counted(app, play)
    back, asked, real = play_.pop("back", False), [], routine.work.away
    play.play(MASTERS=play_)
    monkeypatch.setattr(routine, "WATCH", 0.1)

    def away(places):
        step = app.today.routine and app.today.routine.step
        if not step or not step.drives or step.name != "MASTERS" or not play.started:      # (it was there when the step began)
            return real(places)
        asked.append(1)
        return "" if back or play_.get("wait") and not play.listening or not play_ and step.state != "done" else "Y:"
    monkeypatch.setattr(routine.work, "away", away)
    r = go(app)
    assert says(r)[0] == says_ and (asked or says_ == "good")
    if says_ == "good" or back:
        assert (r["over"] or {}).get("key") != "over.went" and len(play.started) > 1
        return
    assert r["over"] == {"key": "over.went", "what": "Y:", "step": "MASTERS"} and r["word"] == "over" and says(r)[1:] == [None, None] and play.started == ["MASTERS"]
    assert [(h["task"], h["state"]) for h in memory.runs()[-2:]] == [("MASTERS", "stopped" if says_ == "stopped" else "partly"), ("JPEG", "not_run")]


def test_a_look_watches_no_drive(app, play, monkeypatch):
    monkeypatch.setattr(routine.work, "away", lambda places: "Y:")
    look(app)
    assert all(s["result"]["say"] == "good" for s in app.today.public()["routine"]["steps"])


def test_one_folder_of_two_is_there(app, play):                                      # H
    play.src["MASTERS"] = [str(play.lib), str(play.lib / "gone")]
    app.today.read()
    play.play(MASTERS={"rows": [["ok", 0, 0, 5, 0, 0], ["source not found"]], "exit": 1})
    look(app)
    r = go(app)
    assert says(r) == ["part", "good", "good"] and r["word"] == "part"
    assert r["steps"][0]["result"]["left_out"] == [{"n": 2, "src": "E:/x2", "state": "source not found"}]


def test_a_long_sleep_is_said(app, play, monkeypatch):                               # P
    counted(app, play)
    t = iter([(1000.0, 1000.0), (9000.0, 1100.0)])
    monkeypatch.setattr(routine, "clocks", lambda: next(t, (9000.0, 1100.0)))
    play.play(MASTERS={"rows": [["killed"]], "exit": 1})
    r = go(app, ["MASTERS"])
    assert r["steps"][0]["result"]["slept"] == 7900 and r["word"] == "part"


def test_an_old_jxl_that_was_open(app, play, tmp_path):                               # C
    counted(app, play)
    old, ro = tmp_path / "a.jxl", tmp_path / "ro.jxl"
    old.write_bytes(b"x")
    ro.write_bytes(b"x")
    os.chmod(ro, 0o444)
    line = "  10:00:00 | ERROR |   MOVE FAILED, kept in staging | 0123_{0}.jxl -> {1} | [WinError 5] Acesso negado: 'x' -> 'y'"
    play.play(MASTERS={"rows": [["failed", 0, 0, 5, 0, 2]], "exit": 1, "say": [line.format("a", old), line.format("ro", ro)], "items": [
        ["environment", "E:\\x\\a.tif", "a.jxl did not reach its folder from staging (not converted (error))"], ["environment", "E:\\x\\ro.tif", "MOVE FAILED: ro.jxl did not reach its folder cleanly"]]})
    go(app, ["MASTERS"])
    assert [i.get("key") for i in app.today.results["MASTERS"]["items"]] == ["why.open", None]
    os.chmod(ro, 0o666)
    assert waiting() == ["a.tif", "ro.tif"]


# --- stopping and closing -------------------------------------------------------------------------------------

def test_stop_ends_the_step_and_begins_no_other(app, play):                           # M1
    counted(app, play)
    old = app.today.results["MASTERS"]
    play.play(MASTERS={"wait": 60, "rows": [["interrupted", 3, 2, 0, 0, 0]]})
    go(app, wait=False)
    until(lambda: play.listening)
    app.call("routine", {"do": "stop"})
    app.call("routine", {"do": "stop"})                                                # a double click is one press
    assert not app.today.routine or not app.today.routine.killed
    until(lambda: not app.today.busy, 30)
    r = app.today.public()["routine"]
    assert says(r) == ["stopped", None, None] and r["word"] == "stopped" and r["steps"][0]["result"]["total"]["todo"] == 3
    assert app.today.results["MASTERS"] == old and app.today.public()["results"]["MASTERS"]["stale"]      # the last whole count, marked
    assert app.today.public()["results"]["SRGB"]["stale"] and not app.today.public()["results"]["JPEG"]["stale"]
    play.play()
    assert go(app)["word"] == "good"                                                # and the next press does the rest


def test_stop_now(app, play):                                                         # M2
    counted(app, play)
    (play.folder / "jxl_photo.py").write_text('TOOLKIT_VERSION = "9.9"\n' + "import signal, time\nsignal.signal(2, signal.SIG_IGN)\nprint('[1/1] 7 | x', flush=True)\ntime.sleep(60)\n", "utf-8")
    app.today.read()
    app.today.counts["MASTERS"].update(of=shown(app)["MASTERS"], lines=app.today.made_with("MASTERS"))
    go(app, ["MASTERS"], wait=False)
    until(lambda: app.today.look and app.today.look.row)
    step = app.today.look
    app.call("routine", {"do": "stop"})
    time.sleep(0.5)
    app.call("routine", {"do": "stop"})
    time.sleep(0.5)
    assert app.today.busy and not step.child.killed                                 # it does not listen: nothing is forced yet
    app.call("routine", {"do": "stop_now"})
    until(lambda: not app.today.busy, 20)
    r = app.today.public()["routine"]
    assert r["killed"] and r["word"] == "stopped" and r["steps"][0]["result"]["total"] is None and step.child.job.running() == 0


def test_stop_while_the_users_program_works(app, play):
    counted(app, play)
    f = play.folder / "list_them.py"
    f.write_text("import time; print('x', flush=True); time.sleep(60)", "utf-8")
    app.today.read()
    allow(app)
    app.today.counts["JPEG"]["of"] = shown(app)["JPEG"]
    go(app, wait=False)
    until(lambda: app.today.routine and app.today.routine.phase == "first" and app.today.routine.first_said)
    app.call("routine", {"do": "stop"})
    until(lambda: not app.today.busy, 20)
    assert says(app.today.public()["routine"]) == ["good", "stopped", None] and play.started == ["MASTERS"]


def test_stop_at_any_moment_starts_nothing_more(app, play):
    """Pressed 25 times, each a little later: never a step after it, never a routine that hangs."""
    counted(app, play)
    for n in range(25):
        (play.folder / "started.txt").write_text("")
        go(app, wait=False)
        time.sleep(n * 0.06)
        if app.today.busy:
            app.call("routine", {"do": "stop"})
            at = len(play.started)
            until(lambda: not app.today.busy, 30)
            assert len(play.started) <= at + 1, n                                   # (one was perhaps being started)
            assert app.today.public()["routine"]["word"] in ("stopped", "good", "over"), n
        assert routine.Lock().take(0)


def test_closing_asks_and_finishes(app, play):                                        # M3
    counted(app, play)
    play.play(MASTERS={"wait": 60})
    asked = []
    app.clients.append(type("Q", (), {"put": lambda self, ev: asked.append(ev["t"])})())
    ended = []
    app.shell.stop = lambda: ended.append(app.today.busy)
    go(app, wait=False)
    until(lambda: play.listening)
    assert app.may_close() is False and "closing" in asked
    app.call("close", {"do": "finish"})
    app.call("close", {"do": "finish"})                                                # twice is not "stop now"
    until(lambda: ended, 30)
    assert ended == [False] and not app.today.last.killed and app.may_close()
    app.clients.clear()


def test_a_look_is_simply_ended_with_the_window(app, play):
    play.play(MASTERS={"wait": 60})
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: "MASTERS dry" in play.started)
    assert app.may_close()
    t = time.time()
    app.today.close()
    assert time.time() - t < 15 and not app.today.busy


# --- one at a time ----------------------------------------------------------------------------------------------

def test_one_routine_on_this_computer(app, play):                                    # L
    counted(app, play)
    play.play(MASTERS={"wait": 60})
    b = server.App(shell.NoShell())
    try:
        until(lambda: b.today.presets)
        go(app, wait=False)
        until(lambda: "MASTERS" in play.started)
        for press in (lambda: go(b), lambda: b.call("look", {"names": ["MASTERS"]})):
            with pytest.raises(server.Problem) as e:
                press()
            assert e.value.key == "today.other_on" and not b.today.busy
        with pytest.raises(server.Problem):
            go(app)                                                                 # nor twice in one window
        b.today._look_around()
        o = b.today.public()["other"]
        assert o["now"]["name"] == "MASTERS" and not o["dry"]
        assert b.today.public()["cut"] is None
        app.call("routine", {"do": "stop"})
        until(lambda: not app.today.busy)
        b.today._look_around()
        assert b.today.public()["other"] is None
    finally:
        b.close()


def test_stop_from_another_window(app, play):
    """The one that runs may be closed already, and have no window to press in."""
    counted(app, play)
    play.play(MASTERS={"wait": 60})
    b = server.App(shell.NoShell())
    try:
        go(app, wait=False)
        until(lambda: play.listening)
        until(lambda: (b.today._look_around(), b.today.public()["other"])[1])
        b.call("routine", {"do": "stop_other"})
        until(lambda: not app.today.busy, 20)
        assert app.today.public()["routine"]["word"] == "stopped" and not app.today.last.killed
        until(lambda: not b.today.stop_other(), 10)
        go(app, wait=False)                                                         # and "stop now", from there too
        until(lambda: play.listening == 2)
        until(lambda: (b.today._look_around(), b.today.public()["other"])[1])
        b.call("routine", {"do": "stop_other_now"})
        until(lambda: not app.today.busy, 20)
        assert app.today.public()["routine"]["word"] == "stopped" and app.today.last.killed
        assert not stopping.press("Global\\other") and not stopping.press(None)
    finally:
        b.close()


def test_the_bat_started_inside_a_step(app, play, monkeypatch):                       # K
    monkeypatch.setattr(routine, "BEAT", 0.3)
    counted(app, play)
    now = []
    monkeypatch.setattr(others, "commands", lambda: now + [(app.today.look.child.p.pid, ["python", str(play.folder / "jxl_photo.py"), "--run-preset", "MASTERS"])] if app.today.look and app.today.look.child else [])
    play.play(MASTERS={"wait": 60})
    go(app, wait=False)
    until(lambda: "MASTERS" in play.started)
    time.sleep(2.5)
    assert app.today.busy and not app.today.routine.stopping                        # its own processes are not "somebody else"
    now.append((4, ["py", "jxl_photo.py", "--run-preset", "SRGB"]))
    until(lambda: not app.today.busy, 30)
    r = app.today.public()["routine"]
    assert says(r)[0] == "stopped" and r["over"] == {"key": "over.others_in", "what": "SRGB", "step": "MASTERS"} and r["word"] == "over"


def test_the_tag_step_is_running(app, play):                                          # K
    import msvcrt
    counted(app, play)
    d = play.folder / "origin_tag" / "Logs"
    d.mkdir(parents=True)
    f = open(d / "photo_origin_tag.lock", "w+b")
    f.write(b"PID 1")
    f.flush()
    assert not others.tag_running(play.folder)
    f.seek(1 << 20)
    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    r = go(app)
    assert r["over"]["key"] == "over.tag" and play.started == []
    f.close()
    assert go(app)["word"] == "good"


def test_pressed_twice_in_the_same_instant(app, play):
    counted(app, play)
    play.play(MASTERS={"wait": 1})
    s, got = shown(app), []

    def press():
        try:
            app.call("routine", {"steps": s})
            got.append("on")
        except server.Problem as e:
            got.append(e.key)
    ts = [threading.Thread(target=press) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    until(lambda: not app.today.busy)
    assert got.count("on") == 1 and play.started.count("MASTERS") == 1


def test_the_bat_is_running(app, play, monkeypatch):                                  # K
    counted(app, play)
    monkeypatch.setattr(others, "commands", lambda: [(4, ["py", "-3.12", "jxl_photo.py", "--run-preset", "SRGB"])])
    r = go(app)
    assert r["over"] == {"key": "over.others", "what": "SRGB"} and play.started == []
    app.call("look", {"names": ["MASTERS"]})                                           # a look would write the list it reads
    until(lambda: not app.today.busy)
    assert play.started == [] and app.today.public()["routine"]["over"]["key"] == "over.others"


def test_the_bat_is_started_later(app, play, monkeypatch):                            # K
    counted(app, play)
    now = []
    monkeypatch.setattr(others, "commands", lambda: now)
    play.play(MASTERS={"wait": 1.0})
    go(app, wait=False)
    until(lambda: "MASTERS" in play.started)
    now.append((4, ["C:\\py\\python.exe", "jxl_photo.py", "--run-preset", "MASTERS"]))
    until(lambda: not app.today.busy)
    r = app.today.public()["routine"]
    assert says(r) == ["good", None, None] and r["over"]["key"] == "over.others" and r["over"]["step"] == "JPEG"


PACKED = ("jxl-photo", "jxl-photo-cui", "jxl-photo-window")            # the package's two programs (the first was the menu up to 2.x), and the window before 3.0


@pytest.mark.parametrize("exe", PACKED)
def test_the_packed_program_runs_the_scripts_beside_it(exe):
    """Its commands name no script: a task, a .bat or photo-backup starts them so."""
    kit, at = "C:\\P\\jxl-photo\\scripts", f"C:\\P\\jxl-photo\\{exe}.exe"
    for words, want in ((["--run-preset", "MASTERS"], "MASTERS"), (["--dry-run", "--run-preset=THEIRS"], "THEIRS"), (["encode", "D:\\2024"], "jxl_tiff_encoder.py"),
                        (["Transcode", "D:\\2024", "--mode", "6"], "jxl_jpeg_transcoder.py"), (["encode", "--serve"], ""), (["setup"], ""), (["--version"], "")):
        assert others.what([at, *words], kit, ["MASTERS"], []) == want, words
        assert others.what([f"{exe}.exe", *words], kit, ["MASTERS"], [], exe=lambda: at) == want, words          # its place asked of Windows
        assert others.what([at, *words], "E:\\Kit", ["MASTERS"], []) == "", words                              # another folder's
        assert others.what([f"{exe}.exe", *words], "E:\\Kit", ["MASTERS"], [], exe=lambda: at) == "", words
    assert others.what([f"{exe}.exe", "--run-preset", "MASTERS"], kit, ["MASTERS"], []) == "MASTERS"             # not known where: it counts


def test_the_place_of_a_running_program():
    assert os.path.basename(others.program_of(os.getpid())).lower().startswith("python") and others.program_of(999999) == ""


def test_who_counts_as_running_it():
    k, a = "E:\\Kit", (["MASTERS"], ["mine.py"])
    yes = {"MASTERS": [["py", "-3.12", "jxl_photo.py", "--run-preset", "MASTERS"], ["C:\\p\\python.exe", "e:/kit/JXL_PHOTO.py", "--run-preset", "MASTERS", "--dry-run"],
                       ["python3.12.exe", "jxl_photo.py", "--run-preset=MASTERS"], *([f"C:\\x\\{n}.exe", "E:\\Kit\\jxl_photo.py", "--run-preset", "MASTERS"] for n in PACKED),
                       ["jxl-photo", "--run-preset", "MASTERS"], ["jxl-photo-cui.exe", "--dry-run", "--run-preset=MASTERS"]],
           "ANY": [["python", "E:\\kit\\jxl_photo.py", "--run-preset", "ANY"]],
           "jxl_tiff_encoder.py": [["python", "E:\\Kit\\jxl_tiff_encoder.py", "D:\\2024"]],
           "TAG": [["py", "-3.12", "origin_tag\\photo_origin_tag.py", "D:\\2024", "--apply"], ["python", "E:\\Kit\\origin_tag\\photo_origin_tag.py", "--apply"]],
           "mine.py": [["py", "mine.py", "jpeg"], *([f"{n}.exe", "--child", "first", "E:\\Kit", "mine.py", "jpeg"] for n in PACKED)]}
    for want, lines in yes.items():
        for ln in lines:
            assert others.what(ln, k, *a) == want, ln
    for ln in ([], ["notepad.exe", "E:\\Kit\\mine.py"], ["Code.exe", "E:\\Kit\\jxl_photo.py", "--run-preset", "MASTERS"], ["python", "E:\\Kit\\jxl_photo.py"],
               ["python", "jxl_photo.py", "--run-preset", "THEIRS"], ["python", "E:\\Other\\jxl_photo.py", "--run-preset", "MASTERS"],
               ["python", "jxl_tiff_encoder.py", "x"], ["python", "E:\\Kit\\jxl_tiff_encoder.py", "--serve"], ["python", "gui\\presets.py", "E:\\Kit"],
               ["C:\\x\\jxl-photo.exe"], ["C:\\x\\jxl-photo.exe", "D:\\Fotos\\encode.tif"], ["jxl-photo-cui.exe"], ["jxl-photo-cui.exe", "--list-presets"], ["C:\\x\\jxl-photo.exe", "--child", "presets", "E:\\Kit"],
               ["C:\\x\\jxl-photo.exe", "--run-preset", "MASTERS"], ["C:\\x\\jxl-photo-cui.exe", "encode", "D:\\2024"], ["C:\\x\\jxl-photo-exe.exe", "E:\\Kit\\jxl_photo.py", "--run-preset", "MASTERS"],
               ["py", "origin_tag\\photo_origin_tag.py", "D:\\2024"], ["cmd", "/c", "py jxl_photo.py --run-preset MASTERS"]):
        assert others.what(ln, k, *a) == "", ln


def test_a_press_with_an_answer_is_a_run_and_a_look_is_none(monkeypatch, tmp_path):
    """The look at packed JPEGs writes nothing. --restamp-moved --answer (from Convert) writes into JXLs."""
    enc, tra, d = "E:\\Kit\\jxl_tiff_encoder.py", "E:\\Kit\\jxl_jpeg_transcoder.py", tmp_path / "ev" / "JXL"
    d.mkdir(parents=True)
    press = [sys.executable, enc, str(tmp_path / "ev" / "TIFF"), str(d), "--mode", "0", "--restamp-moved", "--answer", "a.jsonl", "--only", "a.json"]
    look = [sys.executable, tra, str(d), "--repair-jbrd", "--dry-run", "--answer", "a.jsonl", "--workers", "2"]
    monkeypatch.setattr(others, "tag_running", lambda folder: False)
    for words, n in ((press, 1), (look, 0), ([w for w in look if w not in ("--dry-run", "--answer", "a.jsonl")], 1)):
        monkeypatch.setattr(others, "commands", lambda words=words: [(4, words)])
        assert len(others.at_work()) == n and others.scripts_around(str(d)) == bool(n), words
        assert (others.running("E:\\Kit") is not None) == bool(n) and others.what(words, "E:\\Kit", [], []) == (os.path.basename(words[1]) if n else "")


def test_a_bare_name_belongs_to_the_folder_it_runs_in(tmp_path):
    """The .bat writes "py jxl_photo.py --run-preset SRGB"; so may another folder's."""
    a, b = tmp_path / "kit 写真", tmp_path / "other"
    for d in (a, b):
        d.mkdir()
        (d / "jxl_photo.py").write_text("import time; print(1, flush=True); time.sleep(30)", "utf-8")
    p = subprocess.Popen([sys.executable, "jxl_photo.py", "--run-preset", "SRGB"], cwd=a, stdout=subprocess.PIPE)
    try:
        p.stdout.readline()
        assert os.path.normcase(others.where(p.pid).rstrip("\\")) == os.path.normcase(a)
        assert others.running(a, ["SRGB"])["what"] == "SRGB" == others.running(a)["what"] and others.running(b, ["SRGB"]) is None
    finally:
        p.kill()
        p.wait()
    assert others.where(p.pid) == "" and others.where(4) == ""


def test_a_real_program_is_seen_by_its_command_line(tmp_path):
    f = tmp_path / "jxl_photo.py"
    f.write_text("import time; print(1, flush=True); time.sleep(30)", "utf-8")
    p = subprocess.Popen([sys.executable, str(f), "--run-preset", "写真 [a] 100%"], stdout=subprocess.PIPE)
    try:
        p.stdout.readline()
        assert others.running(tmp_path)["what"] == "写真 [a] 100%" and others.running(tmp_path / "x") is None
    finally:
        p.kill()
        p.wait()


# --- the notes -----------------------------------------------------------------------------------------------------

def notes(play, **more):
    return {"state": "running", "dry": False, "folder": str(play.folder), "pid": 1, "at": 1000.0, "beat": 2000.0, "i": 1, "stopping": False, "whole": True,
            "steps": [{"name": "MASTERS", "state": "good", "log": ""}, {"name": "SRGB", "state": "running", "log": more.pop("log", "")}],
            "now": {"name": "SRGB", "row": 2, "rows": 3, "folder": "E:\\2025", "photo": [3, 9]}, **more}


def window():
    a = server.App(shell.NoShell())
    until(lambda: a.today.presets)
    return a


def test_a_run_whose_window_is_gone(app, play, tmp_path):                             # N, Q1
    """After a power cut no photo is named: the log can't tell which of them had
    reached their folder, nor in which folder each one is."""
    app.close()
    log = tmp_path / "screen.log"
    log.write_text("  23:58:00 | INFO | [1/9] OK | a.tif -> E:\\x\\old.jxl\n  23:58:10 | INFO |   -> Moved 1 file(s) from staging to E:\\x\n"
                   "  23:58:50 | INFO | [2/9] DERIVE (sRGB/d0.7e7s) | b.jxl -> b s.jxl\n  00:00:05 | INFO |  -> Moved 1 file(s) from staging to E:\\y [z]\n"
                   "  00:00:06 | ERROR | [3/9] ERROR | c.tif | no\n  00:00:07 | INFO | [4/9] OK | d.tif -> E:\\y\\d.jxl\n", "utf-8")
    routine.write_notes(notes(play, log=str(log), beat=time.time() - 20 * 365 * 86400))      # Windows has been started since
    a = window()
    c = a.today.public()["cut"]
    assert (c["name"], c["row"], c["rows"], c["restart"], c["log"]) == ("SRGB", 2, 3, True, True) and "photos" not in c
    m = memory.public()
    assert [(r["task"], r["state"]) for r in m["runs"]] == [("SRGB", "cut")] and not m["wait"]
    a.close()
    b = window()                                                                    # said again, written down once
    assert b.today.public()["cut"]["name"] == "SRGB" and len(memory.public()["runs"]) == 1
    counted(b, play)
    assert go(b)["word"] == "good" and b.today.public()["cut"] is None
    b.close()
    c = window()
    assert c.today.public()["cut"] is None
    c.close()


def test_a_window_that_dies_while_another_is_open(app, play):
    routine.write_notes(notes(play, beat=time.time()))
    app.today._look_around()
    c = app.today.public()["cut"]
    assert c["name"] == "SRGB" and not c["restart"]


@pytest.mark.parametrize("change", ["broken", "list", "future", "folder", "dry", "steps", "i"])
def test_notes_that_make_no_sense(app, play, change):
    app.close()
    d = notes(play)
    d.update({"future": {"beat": time.time() + 1e9}, "folder": {"folder": "E:\\other"}, "dry": {"dry": True}, "steps": {"steps": [3]}, "i": {"i": 99}}.get(change, {}))
    routine.write_notes(d)
    if change in ("broken", "list"):
        routine.notes_file().write_text("{ x" if change == "broken" else "[]", "utf-8")
    a = window()
    c = a.today.public()["cut"]
    assert (c is None) == (change not in ("future", "i")) and not a.today.busy
    counted(a, play)
    assert go(a)["word"] == "good"
    a.close()


def test_without_notes_nothing_starts(app, play, monkeypatch):
    counted(app, play)
    monkeypatch.setattr(routine, "write_notes", lambda d: (_ for _ in ()).throw(OSError(28, "full")))
    with pytest.raises(server.Problem) as e:
        go(app)
    assert e.value.key == "today.no_notes" and play.started == [] and not app.today.busy
    assert routine.Lock().take(0)


def test_an_error_in_the_window_itself_frees_everything(app, play, monkeypatch):
    counted(app, play)
    monkeypatch.setattr(today.Today, "keep", lambda *a: 1 / 0)
    r = go(app)
    assert r["over"]["key"] == "over.broken" and r["word"] == "over"
    assert paths.read_json(routine.notes_file())["state"] == "done" and routine.Lock().take(0)


def test_the_logs_of_real_runs_go_where_the_bats_are(app, play):
    counted(app, play)
    go(app, ["MASTERS"])
    r = app.today.results["MASTERS"]
    assert Path(r["summary"]).parent == play.folder / "Logs" / "jxl_photo" and Path(r["log"]).parent.parent == routine.runs_dir()
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: not app.today.busy)
    assert len(list((play.folder / "Logs" / "jxl_photo").iterdir())) == 1


def test_the_bats_folders_for_passing_files(play, tmp_path):
    t, s = tmp_path / "work" / "temp", tmp_path / "work" / "staging"
    (play.folder / toolkit.SETTINGS).write_text(json.dumps({"jxl_tiff_encoder": {"TEMP_DIR": str(t), "TEMP2_DIR": str(s)}, "x": 3}), "utf-8")
    assert routine.work_folders(play.folder) == (str(t), [str(t), str(s)])
    t.mkdir(parents=True)
    e = routine.run_env(play.folder, tmp_path)
    assert (e["TEMP"], e["TMP"], e["PYTHONUTF8"]) == (str(t), str(t), "1")


def away():
    """A drive that is not there."""
    return next(f"{c}:" for c in "QXYZWVUTSRPONM" if not os.path.exists(f"{c}:\\"))


# The folders jxl-photo works in, when they are missing: where each is named, whether its drive is there, and
# what a look and a run do then. "made": it goes on, and the folder is there; "said": nothing starts, and one
# sentence names it; "goes on": nothing is written there, so nothing is said.
MISSING = [("TEMP_DIR", True, "made", "made"), ("TEMP2_DIR", True, "made", "made"), ("staging", True, "made", "made"),
           ("TEMP_DIR", False, "said", "said"), ("TEMP2_DIR", False, "said", "said"), ("staging", False, "goes on", "said")]


@pytest.mark.parametrize("named,drive,look_,run", MISSING)
def test_a_work_folder_that_is_missing(app, play, tmp_path, named, drive, look_, run):
    f = str(tmp_path / "his ssd" / named) if drive else away() + "\\his ssd\\" + named

    def name(on):
        play.staging = {"SRGB": f} if on and named == "staging" else {}
        (play.folder / toolkit.SETTINGS).write_text(json.dumps({"jxl_tiff_encoder": {named: f}} if on and named != "staging" else {}), "utf-8")
        app.today.read()
    name(True)
    look(app, ["MASTERS", "SRGB"])
    r = app.today.public()["routine"]
    if look_ == "said":
        assert play.started == [] and r["over"] == {"key": "over.work_drive", "step": "MASTERS", "what": f}
        name(False)
    else:
        assert play.started == ["MASTERS dry", "SRGB dry"] and not r["over"] and os.path.isdir(f) == drive
    look(app, ["MASTERS", "SRGB"])
    name(True)
    if named != "staging":                               # (another settings file: its count is made with it)
        app.today.counts = {n: {**c, "of": app.today.fingerprint(app.today.by_name(n)), "facts": app.today.recipe(app.today.by_name(n))} for n, c in app.today.counts.items()}
    if drive:
        shutil.rmtree(tmp_path / "his ssd", ignore_errors=True)
    (play.folder / "started.txt").unlink()
    r = go(app, ["MASTERS", "SRGB"])
    if run == "said":                                    # before the first step, also when only the second needs it
        assert play.started == [] and r["over"] == {"key": "over.work_drive", "step": "SRGB" if named == "staging" else "MASTERS", "what": f}
    else:
        assert play.started == ["MASTERS", "SRGB"] and r["word"] == "good" and os.path.isdir(f)


def test_a_work_folder_that_cannot_be_made(app, play, tmp_path):
    (tmp_path / "file").write_text("x")
    f = str(tmp_path / "file" / "temp")
    (play.folder / toolkit.SETTINGS).write_text(json.dumps({"jxl_tiff_encoder": {"TEMP_DIR": f}}), "utf-8")
    look(app, ["MASTERS"])
    assert play.started == [] and app.today.public()["routine"]["over"] == {"key": "over.work", "step": "MASTERS", "what": f}


# --- the history ------------------------------------------------------------------------------------------------------

def test_the_last_word_over_a_photo(app, play):
    bad = {"rows": [["failed", 0, 0, 5, 0, 1]], "exit": 1, "items": [["environment", "E:\\x\\a.tif", "locked"]]}
    play.play(MASTERS=bad)
    look(app, ["MASTERS"])
    assert waiting() == ["a.tif"]
    play.play()
    app.today.read()
    go(app, ["MASTERS"])                                                            # a run over a look
    assert waiting() == []
    play.play(MASTERS=bad)
    go(app, ["MASTERS"])
    assert waiting() == ["a.tif"]
    play.play(MASTERS={"rows": [["killed"]], "exit": 1})                            # not looked at again: it still waits
    go(app, ["MASTERS"])
    assert waiting() == ["a.tif"] and [o["task"] for o in memory.public()["open"]] == ["MASTERS"]
    play.play()
    look(app, ["MASTERS"])                                                          # a look does not try what a run could not do
    assert waiting() == ["a.tif"] and memory.public()["open"] == []
    go(app, ["MASTERS"])
    assert waiting() == []


def test_what_a_run_could_not_do_waits_for_a_run(app, play):
    """A read-only JXL: the look after the run sees only a photo to make."""
    counted(app, play)
    play.play(MASTERS={"rows": [["failed", 3, 1, 5, 0, 1]], "exit": 1, "items": [["environment", "E:\\x\\ro.tif", "Access is denied"], ["metadata_left_out", "E:\\x\\b.tif", "one tag"]]})
    go(app, ["MASTERS"])
    assert sorted(waiting()) == ["b.tif", "ro.tif"]
    play.play(MASTERS={"rows": [["ok", 1, 1, 8, 0, 0]]})
    look(app, ["MASTERS"])
    assert waiting() == ["ro.tif"]                                                  # the other was made, and only had something to tell
    play.play(MASTERS={"rows": [["killed"]], "exit": 1})
    go(app, ["MASTERS"])
    assert waiting() == ["ro.tif"]                                                  # a run that did not come so far
    play.play()
    go(app, ["MASTERS"])
    assert waiting() == []


def test_errors_without_a_name_wait_for_a_run_too(app, play):
    counted(app, play)
    play.play(MASTERS={"rows": [["failed", 0, 0, 5, 0, 2]], "exit": 1})
    go(app, ["MASTERS"])
    look(app, ["MASTERS"])
    play.play()
    look(app, ["MASTERS"])
    assert [o["task"] for o in memory.public()["open"]] == ["MASTERS"]
    go(app, ["MASTERS"])
    assert memory.public()["open"] == []


def test_a_run_that_wrote_nothing_leaves_the_counts_fresh(app, play):
    counted(app, play)
    go(app, ["MASTERS"])
    assert not app.today.public()["results"]["SRGB"]["stale"]
    play.play(MASTERS={"rows": ONE})
    go(app, ["MASTERS"])
    assert app.today.public()["results"]["SRGB"]["stale"]
    b = window()
    assert b.today.public()["results"]["SRGB"]["stale"]                             # also after the window was closed
    b.close()


# --- the page's requests -------------------------------------------------------------------------------------------------

def test_the_page_names_steps_and_nothing_else(app, play):
    look(app, ["MASTERS", "JPEG", "SRGB", "OTHER"])
    of = {p["name"]: p["of"] for p in app.today.public()["presets"]}
    n = len(play.started)
    for steps in ({}, {"OTHER": of["OTHER"]}, {"MASTERS": of["MASTERS"], "OTHER": of["OTHER"]}, {"--overwrite": "x"}, {"MASTERS": None}, {"MASTERS": ""}, {"gone": "x"}):
        with pytest.raises(server.Problem):
            app.call("routine", {"steps": steps})
    for b in ({"steps": ["MASTERS"]}, {"steps": "MASTERS"}):
        with pytest.raises(ValueError):
            app.call("routine", b)
    with pytest.raises(KeyError):
        app.call("routine", {})
    assert len(play.started) == n and not app.today.busy
    r = go(app, steps={"SRGB": of["SRGB"], "MASTERS": of["MASTERS"], }, dry=True, folder="E:\\x")
    assert [s["name"] for s in r["steps"]] == ["MASTERS", "SRGB"]                   # the file's order


def test_what_the_page_can_open(app, play, monkeypatch):
    opened = []
    monkeypatch.setattr(reveal.subprocess, "Popen", lambda c, *a, **k: opened.append(c))
    for b in ({"what": "first", "name": "jxl_photo.py"}, {"what": "first", "name": "..\\x.py"}, {"what": "first"}, {"what": "cut"}):
        with pytest.raises(server.Problem):
            app.call("reveal", b)
    app.call("reveal", {"what": "first", "name": "list_them.py"})
    app.call("reveal", {"what": "example"})
    assert opened[0] == ["notepad.exe", str(play.folder / "list_them.py")] and str(paths.example_steps()) in opened[1]


def test_all_words_are_there():
    """Every key the program or the page names has its two languages."""
    words = parts.words()
    text = "".join(f.read_text("utf-8") for f in [*(ROOT / "gui").glob("*.py"), *(ROOT / "gui" / "web").glob("*.js")]) + parts.index()
    named = set(re.findall(r"""["']((?:sw|qk|over|steps|first|go|end|run2|now|cut|other|ask|diff|hist|today|why|err|tk|fail)\.[a-z0-9_.]+)["']""", text))
    named = {n for n in named if not n.endswith((".", "_")) and not n.endswith((".js", ".py", ".json", ".png"))}
    assert named and not {n for n in named if n not in words}, {n for n in named if n not in words}
    for s in ("ok", "partly", "good", "look", "empty", "part", "said", "refused", "failed", "stopped", "cut", "nothing", "first_failed", "first_late", "left", "some", "off"):
        assert "today." + s in words
    assert all(w["en"].strip() and w["pt"].strip() and set(re.findall(r"\{\w+\}", w["en"])) == set(re.findall(r"\{\w+\}", w["pt"])) for w in words.values())


# --- whole runs, with the real wizard ----------------------------------------------------------------------------------------

def make(kit, n=3):
    """The kit of the looks, with the steps of the .bat on a small library: two
    years of TIFFs, and photos that are only a JPEG."""
    from PIL import Image
    first = lambda word: {"first": {"program": "pick.py", "word": word, "nothing": 10}}
    (kit.folder / "today_steps.json").write_text(json.dumps({"schema": 1, "steps": [{"preset": "MASTERS"}, {"preset": "JPEG", **first("jpeg")}, {"preset": "SRGB"}, {"preset": "MOBILE"}, {"preset": "JPEG_MOBILE", **first("mobile")}]}), "utf-8")
    e = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT"
    (e / "JPG_only").mkdir()
    y, x = np.mgrid[0:120, 0:160]
    for i in range(n):
        Image.fromarray(np.stack([x + i * 9, y, x ^ y], -1).astype(np.uint8)).save(e / "JPG_only" / f"j{i}.jpg", quality=92)
    (kit.folder / "pick.py").write_text(f'''
import csv, os, sys
e, word = {str(e)!r}, sys.argv[1]
src, out = (("JPG_only", "JXL_jpeg"), ("JXL_jpeg", "JXL_mobile"))[word == "mobile"]
rows = [(os.path.join(e, src, f), os.path.join(e, out), 2, ("jpeg2jxl", "jxl2jxl")[word == "mobile"]) for f in sorted(os.listdir(os.path.join(e, src))) if f.endswith((".jpg", ".jxl"))] if os.path.isdir(os.path.join(e, src)) else []
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), word + ".csv"), "w", encoding="utf-8-sig", newline="") as t:
    csv.writer(t).writerows([("Source", "Destination", "Mode", "Direction"), *rows])
print("picked", len(rows))
sys.exit(0 if rows else 10)
''', "utf-8")
    head = ("Source", "Destination", "Mode", "Direction", "ExportSubfolder", "ExportJxlFolder", "OutputICC")
    for f, a, b in (("m2.csv", "16B_JXL", "sRGB"), ("m3.csv", "sRGB", "JXL_mobile")):
        write_list(kit.folder / f, [(kit.lib / y, "", 7, "jxl2jxl", a, b, "sRGB") for y in ("2024", "2025")], head)
    def copies(path, d):                             # as in the owner's presets
        return job("jxl", "jxl", path, "jxl_recompress", last_distance=d,
                   last_advanced_options={"overwrite": False, "sync": True, "on_downgrade": "skip", "on_regeneration": "convert"})
    kit.presets.update({"SRGB": copies(kit.folder / "m2.csv", 0.7), "MOBILE": copies(kit.folder / "m3.csv", 1.0),
                        "JPEG": job("jpeg", "jxl", kit.folder / "jpeg.csv", "transcode_lossless"),
                        "JPEG_MOBILE": copies(kit.folder / "mobile.csv", 1.0)})
    kit.save()
    return kit


@pytest.fixture
def real(tmp_path, monkeypatch, kit):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("JXLPHOTO_LOG_DIR", raising=False)
    make(kit)
    a = server.App(shell.NoShell())
    monkeypatch.setattr(a.shell, "pick_folder", lambda t: str(kit.folder), raising=False)
    a.call("toolkit", {})
    until(lambda: not a.today.reading and a.today.presets)
    assert not a.today.error and not a.today.steps_problem, (a.today.error, a.today.steps_problem)
    allow(a)
    until(lambda: not a.today.reading)
    yield a
    a.close()


def jxls(kit):
    return {str(f.relative_to(kit.lib)): f.stat().st_mtime_ns for f in kit.lib.rglob("*.jxl")}


def originals(kit):
    return {k: v for k, v in sums(kit.lib).items() if k.endswith((".tif", ".jpg"))}


ALL = ("MASTERS", "JPEG", "SRGB", "MOBILE", "JPEG_MOBILE")


@needs
def test_the_five_steps_from_nothing_to_up_to_date(real, kit, tmp_path):             # A, B, C, E
    before = originals(kit)
    look(real, ALL)
    assert not jxls(kit) and [s["name"] for s in real.today.public()["routine"]["steps"]] == list(ALL)
    assert says(real.today.public()["routine"]) == ["good", "good", "empty", "empty", "nothing"]      # nothing for the copies to read yet
    r = go(real)
    assert r["word"] == "good" and [s["result"]["total"]["todo"] for s in r["steps"]] == [3, 3, 3, 3, 3], r
    made = jxls(kit)
    assert len(made) == 3 * 5 and originals(kit) == before
    # nothing to do, and a second press does nothing
    r = go(real)
    assert r["word"] == "good" and r["whole"] and not any(s["result"]["total"]["todo"] for s in r["steps"]) and jxls(kit) == made
    # one saved again, one new, one damaged: replaced, made, named
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
    tifffile.imwrite(d / "a.tif", np.full((120, 160, 3), (9999, 30000, 500), np.uint16), photometric="rgb", software="Capture One")
    shutil.copy2(d / "b.tif", d / "new.tif")
    (d / "cut.tif").write_bytes((d / "b.tif").read_bytes()[:5000])
    before = originals(kit)
    r = go(real)
    t = {s["name"]: s["result"]["total"] for s in r["steps"]}
    assert (t["MASTERS"]["todo"], t["MASTERS"]["over"], t["MASTERS"]["err"]) == (2, 1, 1) and r["word"] == "look"
    assert (t["SRGB"]["todo"], t["SRGB"]["over"], t["MOBILE"]["todo"]) == (2, 1, 2)
    now = jxls(kit)
    assert {k for k in made if now[k] != made[k]} == {k for k in made if k.endswith("\\a.jxl")} and len(now) == 18 and originals(kit) == before
    assert waiting() == ["cut.tif"]
    assert not [f for f in kit.lib.rglob("*") if ".tmp" in f.name]


@needs
def test_a_preset_with_another_distance_is_counted_first(real, kit):                  # G1
    for n in ("MASTERS", "SRGB"):
        look(real, (n,))
        go(real, (n,))
    made = jxls(kit)
    kit.presets["SRGB"]["last_distance"] = 0.9
    kit.save()
    r = go(real, ("SRGB",))
    assert r["over"]["key"] == "over.changed" and r["over"]["what"] == [{"k": "distance", "a": 0.7, "b": 0.9}] and jxls(kit) == made
    look(real, ("SRGB",))
    r = real.today.public()["results"]["SRGB"]
    assert r["total"]["todo"] == 3 and r["new_recipe"]
    assert next(p for p in real.today.public()["presets"] if p["name"] == "SRGB")["most"] is None                      # three copies: the question says the number, and that is enough
    assert go(real, ("SRGB",))["steps"][0]["result"]["total"]["over"] == 3


@needs
def test_a_mixed_folder_and_a_question(real, kit):                                     # G3, D2
    look(real, ("MASTERS",))
    f = kit.folder / "jxl_recompressor.py"
    f.write_bytes(f.read_bytes().replace(b'TOOLKIT_VERSION = "', b'TOOLKIT_VERSION = "9', 1))
    r = go(real, ("MASTERS",))
    assert r["over"] == {"key": "over.kit", "why": "tk.mixed"} and not jxls(kit)


@needs
@pytest.mark.parametrize("how", ["stop", "now", "window", "script", "wizard"])
def test_stopped_and_killed_in_the_middle(real, kit, how, tmp_path):                    # M1, M2, N, O2, O3
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
    noise = np.random.default_rng(1).integers(0, 65535, (1200, 1800, 3), np.uint16)
    for n in range(8):
        tifffile.imwrite(d / f"n{n}.tif", np.roll(noise, n), photometric="rgb", software="Capture One")
    before = originals(kit)
    look(real, ("MASTERS",))
    go(real, ("MASTERS",), wait=False)
    until(lambda: real.today.look and real.today.look.photo and real.today.look.photo[0] >= 2)
    c = real.today.look.child
    if how in ("stop", "now"):
        real.call("routine", {"do": "stop"})
    if how == "now":
        real.call("routine", {"do": "stop_now"})
    if how == "window":
        c.job.end()
    if how in ("script", "wizard"):
        kids = [p for p, w in others.commands() if len(w) > 1 and w[1].startswith(str(kit.folder)) and w[1].endswith("jxl_tiff_encoder.py")]
        assert len(kids) == 1
        os.kill(kids[0] if how == "script" else c.p.pid, 9)                             # children of this test
    until(lambda: not real.today.busy, 60)
    r = real.today.public()["routine"]
    s = r["steps"][0]["result"]
    assert r["word"] == {"stop": "stopped", "now": "stopped", "window": "cut", "script": "part", "wizard": "cut"}[how], r
    assert s["total"] is None or how in ("stop", "script")
    assert c.job.running() == 0
    for f in kit.lib.rglob("*.jxl"):
        assert subprocess.run([paths.tool("djxl"), str(f), "--disable_output"], capture_output=True).returncode == 0, f
    assert originals(kit) == before and "MASTERS" in real.today.touched
    r = go(real, ("MASTERS",))
    assert r["word"] == "good" and len(jxls(kit)) == 11 and originals(kit) == before
    r = go(real, ("MASTERS",))
    assert r["steps"][0]["result"]["total"]["same"] == 11 and r["steps"][0]["result"]["total"]["todo"] == 0


@pytest.mark.skipif(not EXE.exists(), reason="not built")
def test_the_door_in_the_built_program(app, play):
    r = run_first(play, play.folder, "list_them.py", "jpeg", exe=True)
    assert r.returncode == 0 and "['jpeg']" in r.stdout, r
    play.play(first=10)
    assert run_first(play, play.folder, "list_them.py", "jpeg", exe=True).returncode == 10
    for a in ([play.folder, "list_them.py", "mobile"], [play.folder.parent, "list_them.py", "jpeg"], [play.folder, "jxl_photo.py", "jpeg"]):
        assert run_first(play, *a, exe=True).returncode == 2, a
    r = subprocess.run([str(EXE), str(play.folder / "list_them.py"), "jpeg"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    assert r.returncode == 2 and not r.stdout                                      # not by any other way
    assert (EXE.parent / "example" / "today_steps.json").read_text("utf-8") == paths.example_steps().read_text("utf-8")


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_first_program_has_the_priority_of_the_choice(app, play):
    """What the page says of the run holds for the user's own program too, and so does a press."""
    import ctypes

    from gui import pace
    counted(app, play)
    (play.folder / "list_them.py").write_text("import time; print('x', flush=True); time.sleep(60)", "utf-8")
    app.today.read()
    allow(app)
    app.today.counts["JPEG"]["of"] = shown(app)["JPEG"]
    pace.use({"how": "light"})
    k, of = ctypes.WinDLL("kernel32"), {v: n for n, v in pace.PRIORITIES.items()}
    k.OpenProcess.restype = ctypes.c_void_p
    try:
        go(app, wait=False)
        until(lambda: app.today.routine and app.today.routine.phase == "first" and app.today.routine.first_said)
        h = ctypes.c_void_p(k.OpenProcess(0x1000, False, app.today.routine.child.p.pid))
        assert of.get(k.GetPriorityClass(h)) == "low" == app.today.public()["routine"]["priority"]
        app.call("routine", {"do": "pace", "priority": "below"})
        assert of.get(k.GetPriorityClass(h)) == "below"
        k.CloseHandle(h)
        app.call("routine", {"do": "stop"})
        until(lambda: not app.today.busy, 20)
    finally:
        pace.use({})

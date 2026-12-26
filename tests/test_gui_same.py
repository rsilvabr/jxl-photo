"""Did a round that only moves things change something? The window of now beside
one of before: every answer of the server, and on every page, in both languages,
each text, each element and how it looks.

    git archive COMMIT | tar -x -C E:\\TEMP\\before
    set JXLGUI_BEFORE=E:\\TEMP\\before
    py -3.12 -m pytest tests\\test_gui_same.py

Without the variable there is nothing to compare with, and it is skipped. A
round that changes a page on purpose finds its own changes here.
"""
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("imagecodecs")

ROOT = Path(__file__).resolve().parents[1]
BEFORE = os.environ.get("JXLGUI_BEFORE")
pytestmark = pytest.mark.skipif(not BEFORE, reason="JXLGUI_BEFORE names no version to compare with")

# A server whose dialogs answer by themselves, and which only notes down what it would open.
SERVE = r'''
import json, os, subprocess, sys, time
root, base, picked = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path.insert(0, root)
from gui import server, shell, work
opened = os.path.join(base, "opened.txt")
def note(x, *a, **k): open(opened, "a", encoding="utf-8").write(json.dumps(x) + "\n")
real = subprocess.Popen
class Popen(real):
    def __new__(cls, a, *x, **k):
        if (a if isinstance(a, str) else str(a[0])).startswith(("explorer.exe", "notepad.exe")):
            return note(a)
        return super().__new__(cls)
subprocess.Popen, os.startfile = Popen, note
class Shell(shell.NoShell):
    def pick_folder(self, title): return json.load(open(os.path.join(base, "pick.json"), encoding="utf-8"))["folder"]
    def pick_files(self, title): return json.load(open(os.path.join(base, "pick.json"), encoding="utf-8"))["files"]
    def dropped(self, names): return [os.path.join(base, "photos", n) for n in names if n.endswith(".jpg")]
work.takes_temp = True
a = server.App(Shell(), picked)
s, url = server.serve(a)
print(url, flush=True)
sys.stdin.read()
a.close()
'''
MASKED = {"at", "when", "spent", "rate", "left", "load_time", "ms", "free", "used", "theirs", "need", "mtime", "slept", "of", "sha", "key", "id", "log", "logs", "summary", "pace", "stamp", "making"}


def tree(base):
    """One user's things: photos, a jxl-photo folder with its presets and steps, and the settings."""
    from PIL import Image
    from test_gui_routine import make
    from test_gui_today import Kit, job, write_list
    from gui import toolkit
    import shutil
    import tifffile
    k, lib = base / "jxl-photo LOCAL", base / "Fotos 写真"
    k.mkdir(parents=True)
    for n in toolkit.SCRIPTS:
        shutil.copy2(ROOT / n, k)
    y, x = np.mgrid[0:120, 0:160]
    for year, names in (("2024", ("a", "b")), ("2025", ("c",))):
        d = lib / year / "Kyoto [final]" / "_EXPORT" / "TIFF16"
        d.mkdir(parents=True)
        for n in names:
            tifffile.imwrite(d / f"{n}.tif", np.stack([x * 300, y * 500, (x + y) * ord(n)], -1).astype(np.uint16), photometric="rgb", software="Capture One")
    write_list(k / "m1.csv", [(lib / y, "", 7, "tiff2jxl", "TIFF16", "16B_JXL") for y in ("2024", "2025")])
    write_list(k / "m2.csv", [(lib / y, "", 7, "jxl2jxl", "16B_JXL", "sRGB") for y in ("2024", "2025")])
    make(Kit(k, lib, {"MASTERS": job("tiff", "jxl", k / "m1.csv", "jxl_tiff_encoder", last_distance=0.1)}))
    p = base / "photos"
    p.mkdir()
    y, x = np.mgrid[0:480, 0:640]
    r = np.random.default_rng(3)
    for n in range(3):
        Image.fromarray(np.clip(np.stack([x / 3 + n * 9, y / 2, (x ^ y) / 4], -1) + r.normal(0, 6, (480, 640, 3)), 0, 255).astype(np.uint8)).save(p / f"{n}.jpg", quality=88)
    tifffile.imwrite(p / "t.tif", np.stack([x * 90, y * 120, (x + y) * 50], -1).astype(np.uint16), photometric="rgb")
    (p / "broken.jpg").write_bytes(b"\xff\xd8 no photo")
    (base / "notes").mkdir()
    (base / "pick.json").write_text(json.dumps({"folder": str(p), "files": [str(p / "0.jpg")]}), "utf-8")
    return base


class Side:
    def __init__(self, root, base):
        self.base, self.root = tree(base), root
        env = {k: v for k, v in os.environ.items() if not k.startswith("JXLGUI_") and not k.startswith("JXLPHOTO_")}
        env.update(JXLGUI_DATA=str(base / "data"), PYTHONUTF8="1", JXLPHOTO_NO_UPDATE_CHECK="1", **tools())
        self.p = subprocess.Popen([sys.executable, "-c", SERVE, str(root), str(base)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        self.url = self.p.stdout.readline().strip()
        self.port, self.token = int(re.search(r":(\d+)/", self.url)[1]), self.url.split("t=")[1]

    def ask(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        c.request(method, path, body if body is None or isinstance(body, bytes) else json.dumps(body), {"X-Token": self.token})
        r = c.getresponse()
        got = r.read()
        c.close()
        kind = r.getheader("Content-Type")
        return r.status, kind, self.tidy(json.loads(got)) if kind == "application/json" and got else got

    def state(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        c.request("GET", "/api/state", headers={"X-Token": self.token})
        return json.loads(c.getresponse().read())

    def tidy(self, x, key=""):
        """Without what is another in each window: its folder, its clock, its marks."""
        if key in MASKED and not isinstance(x, (dict, list)) and x not in (None, "", 0, False):
            return "*"
        if type(x) in (int, float) and 1.7e9 < x < 2.5e9:          # a moment
            return "*"
        if isinstance(x, dict):
            return {self.tidy(k): self.tidy(v, k) for k, v in x.items()}
        if isinstance(x, list):
            return [self.tidy(v) for v in (sorted(x) if key == "last" else x)]      # several at a time end in any order
        if isinstance(x, str):
            for place, name in ((self.base, "<BASE>"), (self.root, "<ROOT>")):
                for one in (str(place).replace("\\", "\\\\"), str(place)):
                    x = re.sub(re.escape(one), name, x, flags=re.I)
            x = x.replace(self.token, "<TOKEN>")
            return re.sub(r"\bw\d+-\w+|\d{8}_\d{6}\w*|\b[0-9a-f]{12,}\b|\b\d{4,6}\b(?=[_.\\])", "#", x)
        return x

    def close(self):
        self.p.stdin.close()
        self.p.wait(60)


def tools():
    """The tools of the last build for both, or whatever is on PATH."""
    t = ROOT / "dist" / "jxl-photo" / "tools"
    return {"JXLGUI_TOOLS": str(t)} if t.is_dir() else {}


@pytest.fixture(scope="module")
def two(tmp_path_factory):
    base = tmp_path_factory.mktemp("same")
    a, b = Side(Path(BEFORE), base / "a"), Side(ROOT, base / "b")
    yield a, b
    a.close()
    b.close()


def apart(a, b, at=""):
    """Where two answers differ, each place with both sides."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in {**a, **b} for x in apart(a.get(k), b.get(k), f"{at}.{k}")]
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b):
        return [x for n, (p, q) in enumerate(zip(a, b)) for x in apart(p, q, f"{at}[{n}]")]
    return [] if a == b else [(at, str(a)[:200], str(b)[:200])]


def test_every_answer_is_the_same(two):
    a, b = two
    from gui import server
    seen = set()

    def both(name, body=None, path=None):
        got = [s.ask("POST" if path is None else "GET", path or "/api/" + name, body) for s in two]
        assert not apart(*got), (name, body)
        seen.add(name)
        return got[0]

    def loose(name, body, status=200):                            # an answer that depends on how far something has come
        got = [s.ask("POST", "/api/" + name, body) for s in two]
        assert [g[0] for g in got] == [status] * 2, (name, got)
        seen.add(name)
        return got

    def until(f, seconds=300):
        end = time.time() + seconds
        while not all(f(s.state()) for s in two):
            assert time.time() < end, f
            time.sleep(0.1)

    def idle():
        until(lambda s: not s["today"]["busy"] and not s["today"]["reading"] and not (s["run"] and s["run"]["state"] != "done"))
    until(lambda s: s["about"])
    [s.ask("POST", "/api/settings", {"ahead": "always"}) for s in two]          # (a version before the switch does not know the word)
    names = sorted(server.App.CALLS)
    odd = ({}, {"do": "nonsense"}, {"id": "c9-9", "d": 1, "e": 7}, {"id": 5, "d": "x"}, {"task": "none"}, {"what": "nothing"}, {"what": ["x"]},
           {"n": 99}, {"steps": []}, {"steps": {"NO": "x"}}, {"names": ["NO"]}, {"names": 3}, {"d": 1, "e": 7, "how": "zz"}, {"turn": "x"}, {"run": "x", "do": "items"},
           {"rect": [1], "id": None}, {"tiles": "x"}, {"right": 99, "d": 1, "id": "c1-0"})
    for name in names:                                            # nothing is open yet
        if name in ("close", "pick", "toolkit", "work"):
            continue
        for body in odd:
            if name != "routine" or body.get("steps") != {}:
                both(name, body)
                idle()
    for name in names + ["no_such", "state", "events", "thumb", "../settings", ""]:
        assert both(name, b"[1]")[0] in (400, 404)
        both(name, b"{broken")
    for path in ("/strings.json", "/api/state", "/icon.png", "/icon.ico", "/none.js", "/api/thumb?id=c1-0", "/api/none", "/server.py"):
        both("GET " + path, path=path)
    # photos
    loose("pick", {"kind": "files"})
    until(lambda s: s["photos"]["done"])
    both("GET state", path="/api/state")
    loose("pick", {"kind": "folder", "title": "x"})
    until(lambda s: s["photos"]["done"])
    st = both("GET state", path="/api/state")[2]
    ids = {i["name"]: i["id"] for i in a.state()["photos"]["items"]}
    assert ids == {i["name"]: i["id"] for i in b.state()["photos"]["items"]} and len(ids) == 5 and st["photos"]["items"]
    for i in ids.values():
        for q in ("", "&s=640", "&s=1&then=320"):
            both("GET thumb", path=f"/api/thumb?id={urllib.parse.quote(i)}{q}")
        both("what", {"id": i})
    # settings
    for body in ({"lang": "pt"}, {"lang": "xx"}, {"theme": "light"}, {"theme": "dark"}, {"around": "mid"}, {"large": True}, {"large": False, "fold": True}, {"grid": 300}, {"grid": 0}, {"grid": 9e5},
                 {"open": ["MASTERS", "", 3]}, {"hint": "slow"}, {"hint": "x"}, {"hinted": True}, {"d": 0.5, "e": 3}, {"d": 99, "e": 99}, {"d": 0.1, "e": 3}):
        both("settings", body)
        both("GET state", path="/api/state")
    # Compare
    one, tif = ids["0.jpg"], ids["t.tif"]
    for name, i in (("0.jpg", one), ("t.tif", tif), ("broken.jpg", ids["broken.jpg"])):
        both("open", {"id": i, "turn": 1})
        if name == "broken.jpg":
            continue
        for d in (1, 0):
            loose("want", {"id": i, "d": d, "e": 3, "view": [0, 0, 300, 200, 0]})
            end = time.time() + 300
            while time.time() < end and any(s.ask("POST", "/api/region", {"id": i, "d": d, "e": 3, "rect": [0, 0, 640, 480]})[2]["score"] is None for s in two):      # (to want it again would end what is made first)
                time.sleep(0.2)
            assert both("want", {"id": i, "d": d, "e": 3})[2]["score"] is not None
            both("region", {"id": i, "d": d, "e": 3, "rect": [10, 10, 300, 200]})
            both("map", {"id": i, "d": d, "e": 3})
            for which in ("o", "r"):
                both("tiles", {"id": i, "d": d, "e": 3, "which": which, "l": 0, "tiles": [[0, 0], [1, 0], [99, 99]]})
        both("want", {"id": i, "d": 1, "e": 3, "how": "zz"})
        both("bare", {"id": i})
        both("blind", {"id": i, "d": 1, "e": 3, "right": 7})
        both("blind", {"id": i, "d": 1, "e": 3, "right": 9})
        both("blind", {"id": i, "d": 1, "e": 3, "forget": True})
    copy = both("open", {"id": one, "copy": {"long": 320, "sharpen": "screen"}})[2]
    assert copy["copy"]
    real = f"{one}@320-screen"
    both("bare", {"id": real})
    both("tiles", {"id": real, "which": "o", "how": "n", "l": 0, "tiles": [[0, 0]]})
    both("estimate", {"d": 1, "e": 3, "kinds": ["jpeg"], "copies": True})
    loose("sheet", {"d": 1, "e": 3, "kinds": ["jpeg"], "turn": 2})
    end = time.time() + 300

    def chosen(s):                                                # (an earlier turn: it only tells)
        x = s.ask("POST", "/api/sheet", {"turn": 1})[2]
        return x["state"] == "ready" and all(t["spot"] or t["error"] for t in x["tiles"])
    while not all(map(chosen, two)):
        assert time.time() < end
        time.sleep(0.2)
    both("sheet", {"d": 1, "e": 3, "kinds": ["jpeg"], "turn": 2})
    both("sheet", {"turn": 1})
    both("picture", {"id": one, "d": 1, "e": 3, "w": 200, "h": 200})
    both("sheet", {"do": "rest"})
    # Convert
    for task in ("masters", "srgb", "phone", "tiff", "pack", "jpeg"):
        both("plan", {"task": task, "kinds": ["jpeg", "tiff"], "opts": {"d": 1}})
    both("plan", {"task": "srgb", "only": one})
    both("out", {"task": "srgb", "title": "x"})
    both("plan", {"task": "srgb", "kinds": ["jpeg"]})
    both("out", {"task": "srgb", "reset": True})
    both("run", {"task": "srgb", "kinds": []})
    loose("run", {"task": "srgb", "kinds": ["jpeg"], "opts": {"d": 1, "e": 3, "format": "jxl"}})
    for name, body in (("run", {}), ("look", {}), ("routine", {"steps": {}}), ("pick", {"kind": "files"}), ("recent", {"n": 0}), ("work", {"do": "empty"}), ("work", {"do": "usual"})):
        got = [s.ask("POST", "/api/" + name, body) for s in two]
        assert all(g[0] == 400 for g in got) and {g[2]["error"] for g in got} <= {"err.run_on", "work.busy"}, (name, got)
    loose("control", {"do": "pause"})
    loose("control", {"do": "resume"})
    idle()
    done = both("control", {})[2]
    assert done["state"] == "done"
    outs = [next(iter(s.state()["photos"]["items"]))["id"] for s in two]
    for body in ({"what": "out"}, {"what": "log"}, {"what": "log", "id": outs[0]}, {"what": "result", "id": one}, {"what": "result", "id": "x"}, {"what": "look", "name": "x"}, {"what": "line"},
                 {"what": "toolkit"}, {"what": "example"}, {"what": "first", "name": "x"}, {"what": "cut"}, {"what": "logs"}, {"what": "data"}, {"what": "work"}):
        both("reveal", body)
    loose("recent", {"n": 0})
    until(lambda s: s["photos"]["done"])
    loose("drop", {"names": ["1.jpg", "x.png"]})
    until(lambda s: s["photos"]["done"])
    # Sync
    for s in two:
        (s.base / "pick.json").write_text(json.dumps({"folder": str(s.base / "notes"), "files": []}), "utf-8")
    both("toolkit", {})
    both("pick", {"kind": "files"})
    both("work", {"do": "pick"})
    both("work", {})
    both("work", {"do": "usual"})
    both("work", {"do": "empty"})
    for s in two:
        (s.base / "pick.json").write_text(json.dumps({"folder": str(s.base / "jxl-photo LOCAL"), "files": []}), "utf-8")
    loose("toolkit", {})
    idle()
    today = both("today", {})[2]
    assert len(today["presets"]) == 5
    p = a.state()["today"]["programs"][0]
    both("allow", {"name": p["name"], "sha": "x"})
    idle()
    for s in two:                                                 # (the program names its own library: other bytes)
        assert s.ask("POST", "/api/allow", {"name": p["name"], "sha": s.state()["today"]["programs"][0]["sha"]})[0] == 200
    idle()
    assert both("today", {})[2]["programs"][0]["allowed"]
    loose("routine", {"steps": {"MASTERS": "x"}})
    idle()
    both("today", {})
    idle()
    names = [x["name"] for x in a.state()["today"]["presets"]]
    loose("look", {"names": names})
    for name, body in (("run", {}), ("toolkit", {}), ("allow", {}), ("look", {}), ("routine", {})):
        got = [s.ask("POST", "/api/" + name, body) for s in two]
        assert got[0] == got[1] and got[0][2]["error"] == "err.look_on", name
    idle()
    both("today", {})
    idle()
    both("GET state", path="/api/state")
    for s in two:
        now = {x["name"]: x["of"] for x in s.state()["today"]["presets"] if x["name"] in ("MASTERS", "SRGB")}
        assert s.ask("POST", "/api/routine", {"steps": now})[0] == 200
    idle()
    r = both("today", {})[2]["routine"]
    assert r["done"] and r["word"] in ("good", "look", "part")
    idle()
    line = [s.state()["today"]["presets"][0] for s in two]
    for body in ({"what": "look", "name": line[0]["name"]}, {"what": "toolkit"}, {"what": "first", "name": p["name"]}, {"what": "line", "name": line[0]["name"], "key": "x"}):
        both("reveal", body)
    assert [s.ask("POST", "/api/reveal", {"what": "line", "name": x["name"], "key": x["lines"][0]["key"]})[0] for s, x in zip(two, line)] == [200, 200]
    # the history
    runs = [s.state()["memory"]["runs"] for s in two]
    assert len(runs[0]) == len(runs[1]) >= 3
    for x, y in zip(*runs):
        for more in ({"do": "items"},):
            got = [s.ask("POST", "/api/history", {**more, "run": r["id"]}) for s, r in zip(two, (x, y))]
            assert got[0] == got[1]
        for what in ("past_log", "past_folder", "past_file", "past_result"):
            for n in (None, 0, 99):
                got = [s.ask("POST", "/api/reveal", {"what": what, "run": r["id"], "n": n}) for s, r in zip(two, (x, y))]
                assert got[0] == got[1], (what, n)
    both("history", {"do": "seen", "all": True})
    both("history", {"do": "clear"})
    both("toolkit", {"do": "forget"})
    both("close", {"do": "stay"})
    said = [[s.tidy(json.loads(x)) for x in (s.base / "opened.txt").read_text("utf-8").splitlines()] for s in two]
    assert said[0] == said[1] and len(said[0]) >= 10
    assert set(server.App.CALLS) <= seen


# --- the pages ---------------------------------------------------------------------------------------------------

LOOK = r"""(() => {
  const out = [], root = document.documentElement;
  const css = (e, p) => { const c = getComputedStyle(e, p); let s = ''; for (const k of keys ??= [...c].filter(k => !k.startsWith('--')).sort()) { const v = c.getPropertyValue(k); s += k + ':' + v + ';'; } return s; };
  let keys; const sum = s => { let a = 5381; for (let i = 0; i < s.length; i++) a = (a * 33 ^ s.charCodeAt(i)) >>> 0; return a; };
  for (const e of [root, ...document.querySelectorAll('body, body *')]) {
    if (e.matches('script, link, style')) continue;
    const at = [...e.attributes].filter(a => !['data-token', 'src'].includes(a.name)).map(a => a.name + '=' + a.value).sort().join(' ');
    const own = e.closest('#working[hidden]') ? '' : [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.data.trim()).filter(Boolean).join('|');
    const r = e.getBoundingClientRect(), before = css(e, '::before'), after = css(e, '::after');
    out.push([e.tagName + ' ' + at, own, [r.x, r.y, r.width, r.height].map(x => Math.round(x * 8) / 8).join(), sum(css(e)), sum(before), sum(after)]);
  }
  return out;
})()"""
STYLE = "(n => { const e = [document.documentElement, ...document.querySelectorAll('body, body *')].filter(e => !e.matches('script, link, style'))[n], c = getComputedStyle(e); return Object.fromEntries([...c].map(k => [k, c.getPropertyValue(k)])); })(%d)"
SIZES = [(1440, 1000), (1000, 640), (1240, 760), (850, 1130), (2300, 1200), (3300, 1700)]


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    from gui.dev import drive
    base, open_ = tmp_path_factory.mktemp("pages"), []
    p = tree(base / "x") / "photos"
    (p / "broken.jpg").unlink()
    env = {**tools(), "JXLPHOTO_LOG_DIR": str(base / "logs")}
    try:
        for n, root in enumerate((Path(BEFORE), ROOT)):
            open_.append(drive.Session([p], data=base / f"data{n}", size=SIZES[0], env=env, root=root))
        yield open_
    finally:
        for s in open_:
            s.__exit__(None, None, None)


def same(two, where):
    """Both pages are read as they stand: words, elements, places, styles."""
    for s in two:                                                  # nothing moves while it is read
        s.js("(() => { if (!$('#still')) { const e = document.createElement('style'); e.id = 'still'; e.textContent = '*, *::before, *::after { animation: none !important; transition: none !important; }'; document.head.append(e); } })()")
    for size in SIZES if where[1] == "en" else SIZES[:2]:
        for s in two:
            s.resize(*size)
        end = time.time() + 15
        while True:
            for s in two:
                s.js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                s.js("Compare.strip()")              # (it follows the size of the window, in its own time)
            a, b = (s.js(LOOK) for s in two)
            if a == b or time.time() > end:
                break
            time.sleep(0.3)
        for n, (x, y) in enumerate(zip(a, b)):
            if x != y:
                u, v = (s.js(STYLE % n) for s in two)
                raise AssertionError((where, size, x, y, {k: (u.get(k), v.get(k)) for k in {**u, **v} if u.get(k) != v.get(k)}))
        assert len(a) == len(b), (where, size)
    for s in two:
        s.resize(*SIZES[0])


@pytest.fixture
def every(pages):
    """(do, each): the same on both pages; and each state looked at in both languages."""
    do = lambda text: [s.js(text) for s in pages]
    for s in pages:
        s.js("App.state.settings.hinted = true; Date.now = () => 1800000000000; when = () => 'then'; duration = () => 'so long'")
        s.wait("App.photos?.done && App.about")

    def each(name, prepare="0"):
        for lang in ("en", "pt"):
            do(f"language('{lang}')")
            time.sleep(0.25)                                       # Convert asks the server for its plan anew
            do(prepare)
            same(pages, (name, lang))
    yield do, each
    for s in pages:
        assert not [x for x in s.log if not re.search("409|400|404 .*api/thumb", x)], s.log           # (made-up photos have no picture)


def test_photos_and_compare_are_the_same(pages, every):
    do, each = every
    each("photos")
    each("photos, a kind less", "App.kinds.delete('tiff'); App.kindsTouched = true; Photos.render()")
    do("App.kinds.add('tiff'); Photos.render()")
    each("photos, none", "window.had ??= App.photos; App.photos = null; Photos.render()")
    do("App.photos = had; Photos.render()")
    # Compare: two photos with a result that is whole, then with made-up ones
    for name in ("0.jpg", "t.tif"):
        do(f"App.state.settings.d = 1; Compare.d = 1; Compare.open(App.photos.items.find(i => i.name === '{name}').id)")
        for s in pages:
            s.wait("Compare.r?.score != null && !Compare.opening && Compare.stops.every(d => Compare.results.get(Compare.key(d))?.size)" if name == "0.jpg" else "Compare.r?.score != null && !Compare.opening", 300)
        each("compare " + name)
        for mode in ("split", "diff", "hold"):
            each(f"compare {name} {mode}", f"Compare.mode('{mode}')")
    each("compare, pushed", "Compare.setPush('e')")
    do("Compare.setPush('')")
    each("compare, a small copy", "Compare.scope = 'copy'; Compare.paint()")
    do("Compare.scope = 'photo'; Compare.paint()")
    for v in ("{score: 95}", "{score: 85}", "{score: 75}", "{score: 40}", "{identical: true, score: 100}", "{score: null, measuring: true}", "{unmeasured: 'x', score: null}", "{state: 'error', error: 'No space left', size: 0}", "{kept: 'x'}"):
        each("compare " + v, "window.was = {...Compare.r}; Compare.results.set(Compare.key(), {...Compare.r, ...%s}); Compare.paint()" % v)
        do("Compare.results.set(Compare.key(), was); Compare.paint()")


def test_convert_is_the_same(pages, every):
    do, each = every
    for task in ("masters", "srgb", "phone", "pack", "tiff", "jpeg"):
        do(f"Convert.task = '{task}'; Convert.touched = true; go('convert')")
        for s in pages:
            s.js(f"Convert.touched = true; Convert.task = '{task}'; Convert.render()")
            s.wait("Convert.plan || true")
        time.sleep(0.5)
        each("convert " + task, f"Convert.touched = true; Convert.task = '{task}'; Convert.render(); new Promise(r => setTimeout(r, 400))")
    run = {"state": "running", "task": "srgb", "total": 9, "done": 4, "ok": 4, "progress": .4, "rate": 12, "left": 90, "spent": 9, "need": 0, "lanes": 2, "asked": 4, "proven": 0, "active": [], "last": [],
           "in": 9e6, "out": 3e6, "at": "2024", "source": "x", "folder": "E:\\x", "opts": {}, "cancelled": False, "unread": 0, "capped": False,
           **{k: [] for k in ("failed", "notes", "kept", "skipped", "unfit")}, **{k + "_n": 0 for k in ("failed", "kept", "skipped", "notfor")}}
    one = {"id": "x", "name": "x.tif", "folder": "E:\\x", "why": "cjxl: no space left", "log": "l", "key": ""}
    ends = {"good": {"proven": 9}, "some failed": {"failed": [one], "failed_n": 1, "kept": [one], "kept_n": 1, "notes": [one]}, "stopped": {"cancelled": True, "unread": 2},
            "a full disk": {"failed": [one], "failed_n": 1, "full": {"what": "work", "both": False, "drive": "C:"}}}
    try:
        do("Convert.run = %s; Convert.showSetup = false; go('today'); go('convert'); 0" % json.dumps(run))
        each("convert at work")
        do("runbar(); go('photos')")
        each("the bar below")
        for name, more in ends.items():
            do("go('photos'); Convert.run = %s; go('convert')" % json.dumps({**run, "state": "done", "done": 9, "ok": 9, "progress": 1, "left": None, **more}))
            each("convert ended, " + name)
    finally:
        do("Convert.run = null; Convert.showSetup = true; runbar()")


def test_sync_is_the_same(every):                             # every state of a line, at rest and at work, every end, the question
    from test_gui_lines import FIVE, LIVE, STATES, YEARS, public
    from test_gui_page import CELLS, ending
    do, each = every
    show = lambda opened=(), **k: "App.state.settings.open = %s; Lines.shut = {at: 0, names: new Set()}; Go.seen = 0; Today.set(%s)" % (json.dumps(list(opened)), json.dumps(public(**k)))
    do("go('today')")
    each("sync, no folder")
    each("sync closed", show())
    each("sync open", show(opened=FIVE))
    for table, live in ((STATES, False), (LIVE, True)):
        rows = {"MASTERS": [{**YEARS[0], "src": f"D:\\{k}"} for k in range(len(table))]}
        states = {"MASTERS": [v[0] for v in table.values()]}
        each("sync, all states", show(opened=["MASTERS"], presets=rows, **({"now": states} if live else {"was": states})))
    each("sync at work", show(now={"MASTERS": [{"s": "work", "kind": "made", "a": 32, "n": 45}] * 4}, i=0))
    each("sync, a look", show(now={"MASTERS": [{"s": "check"}] * 4}, i=0, dry=True))
    each("sync over", show(now={}, i=4, busy=False, word="good"))
    for w, how, kind in sorted(CELLS)[::3]:
        each(f"sync ended {w} {how} {kind}", "(() => { const p = $('#td-panel'); p.hidden = false; Go.ended(p, %s); })()" % json.dumps(ending(w, kind, how)))
    each("sync, the question", show() + "; Go.open(Today.s.steps)")
    do("Go.asked = null")


def test_history_and_settings_are_the_same(every):
    from test_gui_grid import STATE, SYNC
    do, each = every
    items = [{"run": "a", "n": 0, "at": 1, "do": d, "name": "x.tif", "folder": "E:\\x", "why": "no space left", "class": "damaged", "log": "l", "file": "f", "out": "o", "task": "srgb", "kind": "convert", "state": "failed"} for d in ("again", "look", "nothing")]
    runs = [{"id": "a", "kind": "convert", "task": "srgb", "at": 1, "ok": 3, "failed": 1, "kept": 0, "skipped": 2, "notes": 2, "spent": 9, "folder": "E:\\x", "log": True, "in": 9e6, "out": 3e6, "proven": 3, "state": "done"},
            {"id": "b", "kind": "look", "task": "MASTERS", "at": 1, "total": {"todo": 3, "over": 1, "same": 4, "err": 1}, "state": "ok", "say": "look", "notes": 0, "spent": 2, "log": True}]
    do("History.set({runs: [], wait: [], wait_n: 0, open: []}); go('history')")
    each("history, nothing")
    each("history", "History.set({runs: %s, wait: %s, wait_n: 3, open: []})" % (json.dumps(runs), json.dumps(items)))
    do("post = async (n, b) => n === 'work' ? {...%s, sync: %s} : {}; Today.set({...Today.s, folder: 'E:\\\\kit'}); go('settings')" % (json.dumps(STATE), json.dumps({**SYNC, "reading": False, "n": 3})))
    time.sleep(0.5)
    for part in ("look", "work", "kit", "data", "tools"):
        each("settings " + part, f"Settings.to('{part}')")
    each("settings, light", "theme('light'); Settings.to('look')")
    each("settings, large", "textSize(true); Settings.to('look')")
    do("go('today')")
    each("sync, light and large")

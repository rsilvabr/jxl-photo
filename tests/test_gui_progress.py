"""How far a step of Sync is (gui/progress.py): the number, the bar and the
time, from the lines the toolkit writes, line by line, with a made clock."""
import json
import os
import random
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import lines, parts, paths, progress, routine  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")


class Run:
    """A step that hears made lines. After each one: the bar never goes back,
    never reaches its end, and no number is larger than its whole."""

    def __init__(self, tmp, monkeypatch, todo, files=None, sure=True, dry=False, origin="tiff"):
        monkeypatch.setenv("JXLGUI_DATA", str(tmp / "data"))
        rows = [{"src": f"E:\\{n}", "dst": "", "mode": 7} for n in range(len(todo))]
        self.t, self.x, self.seen = 0.0, 0.0, []
        self.step = routine.Step(str(tmp), {"name": "A", "rows": rows, "origin": origin, "dest": "jxl"}, lambda s: 0, dry, "",
                                 [{"todo": w, "sure": sure and w is not None, "files": f} for w, f in zip(todo, files or [100] * len(todo))])
        self.step.bar.now = lambda: self.t
        self.rows = len(todo)

    def say(self, line, seconds=0.0):
        self.t += seconds
        self.step._news(line)
        p = self.p
        assert self.x <= p["x"] < 1 and p["a"] <= p["n"], (p, self.x, line)
        self.x = p["x"]
        self.seen.append(p)
        return p

    @property
    def p(self):
        return self.step.bar.public()

    def folder(self, i, found=100, checks=("Provenance markers",), seconds=20):
        self.say(f"[{i}/{self.rows}] 7 | E:\\{i} -> E:\\{i}")
        p = self.say(f"  10:00:00 | INFO | Files found: {found}")
        for c in checks:
            for a in range(25, 101, 25):
                p = self.say(f"  10:00:00 | INFO |   {c}: {found * a // 100}/{found} read (4s, ~1 min left)", seconds / 4 / len(checks))
                assert p["check"] and p["left"] is None                              # a check has no time
        return p

    def photos(self, n, of, seconds=1.0, what="OK", first=1):
        for i in range(first, first + n):
            p = self.say(f"  10:00:00 | {'ERROR' if what == 'ERROR' else 'INFO'} | [{i}/{of}] {what} | a{i}.tif", seconds)
        return p

    def end(self, whole=True):
        self.step._row_over()
        self.step.bar.finish(whole)
        p = self.p
        assert (p["x"] == 1) == whole and p["x"] >= self.x
        self.step.stop_.close()
        return p


@pytest.fixture
def run(tmp_path, monkeypatch):
    return lambda *a, **k: Run(tmp_path, monkeypatch, *a, **k)


def test_the_number_and_the_bar_are_over_all_folders(run):
    r = run([10, 0, 30], origin="jxl")
    assert (r.p["kind"], r.p["a"], r.p["n"], r.p["sure"]) == ("photos", 0, 40, True)
    r.folder(1)
    p = r.photos(10, 10)
    assert (p["a"], p["n"]) == (10, 40) and abs(p["x"] - 0.25) < 0.02
    r.folder(2)                                                                      # nothing new in it
    p = r.folder(3)
    assert (p["a"], p["n"]) == (10, 40) and abs(p["x"] - 0.25) < 0.03
    p = r.photos(15, 30)
    assert (p["a"], p["n"], p["row"]) == (25, 40, 3) and abs(p["x"] - 25 / 40) < 0.03
    r.photos(15, 30, first=16)
    assert r.end()["a"] == 40


def test_photos_that_are_up_to_date_are_not_counted_as_made(run):
    r = run([3])
    r.folder(1, 1000)
    p = r.photos(900, 1000, 0.001, "SKIP (sync: JXL up to date)")
    assert (p["a"], p["n"], p["made"]) == (0, 3, 0) and p["x"] < 0.05
    p = r.photos(3, 1000, 1, first=901)
    assert (p["a"], p["n"]) == (3, 3)
    r.photos(97, 1000, 0.001, "SKIP (sync: JXL up to date)", 904)
    r.end()


def test_more_and_fewer_photos_than_the_look_said(run):
    r = run([10, 10], origin="jxl")
    r.folder(1)
    p = r.photos(1, 50)
    assert (p["a"], p["n"]) == (1, 60)                                               # the folder's own number counts
    r.photos(49, 50, first=2)
    r.folder(2)
    p = r.photos(1, 2)
    assert (p["a"], p["n"]) == (51, 52)
    r.end()
    r = run([10, 10])                                                                # a script that also numbers what it passes
    r.folder(1)
    assert r.photos(14, 100)["n"] == 24
    r.photos(86, 100, 0.01, "SKIP (exists)", 15)
    r.folder(2)
    r.photos(4, 100)
    p = r.photos(96, 100, 0.01, "SKIP (exists)", 5)
    assert (p["a"], p["n"]) == (18, 18)
    r.end()


def test_nothing_known_before(run):
    """The usual run without a look: folders, and the photos of the one at work."""
    r = run([None, None], [3000, 100])
    assert r.p["kind"] == "none" and r.folder(1, 3000)["kind"] == "folders"
    p = r.photos(1500, 3000, 0.01, "SKIP (sync: JXL up to date)")
    assert (p["kind"], p["a"], p["n"], p["left"]) == ("passed", 1500, 3000, None)
    p = r.photos(1500, 3000, 1, first=1501)
    assert (p["kind"], p["a"], p["made"]) == ("here", 1500, 1500)                    # gone through: now the number is known
    r.folder(2)
    r.photos(100, 100, 0.01, "SKIP (sync: JXL up to date)")
    r.end()
    r = run([None, None], [None, None], origin="jxl")
    r.folder(1)
    p = r.photos(20, 40)
    assert (p["kind"], p["a"], p["n"]) == ("here", 20, 40) and 0.2 < p["x"] < 0.5
    r.end(False)


def test_nothing_to_make(run):
    r = run([0, 0, 0], [3000, 4000, 1000], origin="jxl")
    xs = [r.folder(i, 1000 * w, ("Encode records", "Derivative markers", "Provenance markers"))["x"] for i, w in ((1, 3), (2, 4), (3, 1))]
    assert 0 < xs[0] < 3 / 8 < xs[1] < 7 / 8 < xs[2] and {p["kind"] for p in r.seen} == {"folders"}
    r.end()


def test_a_folder_that_is_refused_or_missing(run):
    r = run([5, 5, 5], origin="jxl")
    r.folder(1)
    r.photos(5, 5)
    r.say("[2/3] 7 | E:\\2 -> E:\\2")
    r.say("Source not found: E:\\2")
    r.folder(3)
    p = r.photos(5, 5)
    assert (p["a"], p["n"]) == (10, 10)
    assert r.end(False)["x"] > 0.9


def test_errors_are_photos_that_are_done(run):
    r = run([4])
    r.folder(1, 4)
    r.photos(2, 4)
    p = r.photos(2, 4, 1, "ERROR", 3)
    assert (p["a"], p["n"]) == (4, 4) and r.step.errors == 2
    r.end()


def test_one_photo_and_no_line_of_a_folder(run):
    r = run([1], [1])                                                                # one folder and no list
    r.say("  10:00:00 | INFO | Files found: 1")
    assert r.p["x"] == 0 and r.p["check"]
    p = r.photos(1, 1)
    assert (p["a"], p["n"]) == (1, 1) and p["x"] < 1 and p["left"] is None
    r.end()


def test_a_run_that_is_cut_is_never_full(run):
    r = run([4, 4], origin="jxl")
    r.folder(1)
    r.photos(4, 4)
    r.folder(2)
    r.photos(4, 4)
    p = r.end(False)
    assert 0.9 < p["x"] < 1 and p["left"] is None and not p["check"]


def test_thirty_thousand_photos(run):
    r = run([12000, 18000], [12000, 18000], origin="jxl")
    r.folder(1, 12000)
    order = list(range(1, 12001))
    random.Random(1).shuffle(order)                                                  # they end in any order
    for i in order:
        r.say(f"  10:00:00 | INFO | [{i}/12000] DERIVE | a", 0.5)
    r.folder(2, 18000)
    p = r.photos(9000, 18000, 0.5)
    assert (p["a"], p["n"]) == (21000, 30000) and p["scope"] == "step" and abs(p["left"] - 4500) < 700 and abs(p["rate"] - 120) < 7
    r.photos(9000, 18000, 0.5, first=9001)
    r.end()


def test_the_time(run):
    r = run([100, 100], origin="jxl")
    r.folder(1, seconds=60)
    assert r.photos(5, 100, 2)["left"] is None                                       # no basis yet
    p = r.photos(45, 100, 2, first=6)
    assert p["scope"] == "step" and abs(p["left"] - (150 * 2 + 60)) < 60            # the check of the second folder is in it
    ends = set()
    for i in range(51, 101):
        p = r.photos(1, 100, 2 + (i % 2), first=i)
        ends.add(round(r.t + p["left"]))
    assert len(ends) <= 4                                                            # it does not follow every photo
    r.folder(2, seconds=60)
    assert r.photos(1, 100, 2)["left"] is not None                                   # known from the first folder
    was = r.p["left"]
    r.t += 600                                                                       # a photo that takes ten minutes
    assert r.p["left"] > was
    r.end(False)


def test_no_time_where_the_whole_is_not_known(run):
    r = run([100, None], origin="jxl")
    r.folder(1)
    p = r.photos(50, 100, 2)
    assert p["scope"] == "folder" and abs(p["left"] - 100) < 20
    r.end(False)
    r = run([100], sure=False)                                                       # an old look, and a script that does not say
    r.folder(1, 1000)
    p = r.photos(50, 1000, 2)
    assert not p["sure"] and p["left"] is None and p["rate"]
    r.end(False)


def test_a_look(run):
    r = run([None, None], [3000, 1000], dry=True)
    for i in (1, 2):
        r.folder(i, checks=("Encode records", "Derivative markers"))
        r.photos(5, 5)                                                               # (whatever it says about photos)
    assert {p["kind"] for p in r.seen} == {"folders"} and r.x > 0.7
    r.end()


@pytest.mark.parametrize("seed", range(60))
def test_whatever_comes_it_never_goes_back(run, seed):
    g = random.Random(seed)
    n = g.randint(1, 6)
    r = run([g.choice([None, 0, 1, 40, g.randint(0, 300)]) for _ in range(n)], [g.choice([None, 0, 10, 500]) for _ in range(n)], g.random() < 0.5,
            g.random() < 0.2, g.choice(["tiff", "jxl"]))
    for i in range(1, n + 1):
        if g.random() < 0.15:
            continue
        r.folder(i, g.randint(0, 300) or 1, g.sample(["A b", "C d", "E f"], g.randint(0, 3)))
        of = g.choice([0, 1, 30, 200])
        for k in g.sample(range(1, of + 1), g.randint(0, of)):
            r.say(f"  10:00:00 | INFO | [{k}/{of}] {g.choice(['OK', 'OK', 'SKIP (exists)', 'KEEP (x)'])} | a", g.random() * 20)
    r.end(g.random() < 0.5)


# --- what is known before a step begins ---------------------------------------------------

def preset(mode=7, a="TIFF16", b="16B_JXL", srcs=("E:\\2024", "E:\\2025"), dst=""):
    return {"rows": [{"src": s, "dst": dst, "mode": mode, "from": a, "to": b} for s in srcs]}


def result(*rows, src="E:\\", **more):
    return {"rows": [{"n": i, "src": f"E:\\{2023 + i}", "state": "ok", "todo": t, "over": o, "same": s, "err": 0, "corrupt": 0} for i, (t, o, s) in enumerate(rows, 1)], **more}


def test_what_the_steps_before_made_is_in_the_number():
    masters, srgb, look = preset(), preset(a="16B_JXL", b="sRGB"), result((0, 0, 10), (4, 0, 6))
    plan = lambda *made, **k: [(x["todo"], x["sure"]) for x in progress.expected(srgb, look, k.get("usable", True), k.get("fresh", True), [(masters, m) for m in made])]
    assert plan() == [(0, True), (4, True)]
    assert plan(result((3, 0, 7), (0, 0, 9))) == [(3, True), (4, True)]              # three new masters: certain
    assert plan(result((0, 0, 9), (5, 5, 9))) == [(0, True), (5, False)]             # made again: were they counted already?
    assert plan(result((6, 2, 9), (0, 0, 9))) == [(6, False), (4, True)]
    assert plan(fresh=False) == [(0, False), (4, False)] and plan(usable=False) == [(None, False)] * 2
    assert plan(result((3, 0, 7), (0, 0, 9)), usable=False) == [(3, False), (None, False)]
    turned = result((3, 0, 7), (0, 0, 9))                                            # the list was turned round after that run
    for x, y in zip(turned["rows"], ("E:\\2025", "E:\\2024")):
        x["src"] = y
    assert plan(turned) == [(0, True), (7, True)]
    cut = result((3, 0, 7), (0, 0, 9))
    cut["rows"][0] = {"n": 1, "src": "E:\\2024", "state": "killed"}
    assert plan(cut) == [(0, False), (4, True)]
    assert [x["files"] for x in progress.expected(srgb, look, False, False)] == [10, 10]


def test_which_folder_feeds_which():
    q = {"src": "E:\\e\\JPG_only", "dst": "E:\\e\\JXL_jpeg", "mode": 2}
    f = lambda to, **k: lines.feeds_into({**q, **k}, {"src": to, "mode": 2})
    assert f("E:\\e\\JXL_JPEG\\") is True and f("E:\\e") is True and f("E:\\x") is False
    assert f("E:\\e\\JXL_jpeg\\sub") is None                                         # some of it
    assert f("E:\\e\\JXL_jpeg\\a.jxl", src="E:\\e\\JPG_only\\a.jpg") is True and f("E:\\e\\JXL_jpeg\\b.jxl", src="E:\\e\\JPG_only\\a.jpg") is False
    assert f("E:\\e\\JXL_jpeg\\b.jxl", src="E:\\e\\JPG_only\\a.tif") is None              # it may have several pages
    assert f("E:\\e\\JXL_jpeg\\sub", src="E:\\e\\JPG_only\\a.jpg") is False and f("E:\\e", src="E:\\e\\JPG_only\\a.jpg") is True
    old = {"rows": ["x", {"todo": "3"}, {"todo": 1, "state": "ok"}]}
    assert progress.expected(preset(), old, True, True) == [{"todo": None, "sure": False, "files": None}] * 2


def test_the_words_of_the_middle_are_there():
    words = parts.words()
    named = set(re.findall(r'"((?:now|run2|run|bar)\.[a-z0-9_]+)"', "".join(f.read_text("utf-8") for f in paths.WEB_DIR.glob("*.js"))))
    assert "now.left_step" in named and not named - set(words)

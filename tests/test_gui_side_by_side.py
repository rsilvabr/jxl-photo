"""Compare makes several results side by side, and says about how large the others become. With scripts
that only take time: who comes first, how many at once, that every press stops what it has to, and that no
number stands under another distance or photo."""
import random
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import ahead, compare, engine, fits, guess, measure, pace, server, shell  # noqa: E402
from test_gui_server import wait_done  # noqa: E402

GB = 1 << 30


def until(f, seconds=60):
    end = time.monotonic() + seconds
    while not (r := f()):
        assert time.monotonic() < end
        time.sleep(0.005)
    return r


def size_of(name, d, e, recipe=""):
    """What a made-up result weighs: another number for each photo, distance, effort and copy."""
    return 1000 + sum(ord(c) * (i + 3) for i, c in enumerate(f"{name}|{float(d):g}|{e}|{recipe}")) % 90000


class Scripts:
    """In the place of the scripts: a program each that sleeps, and the file at its end."""

    def __init__(self, monkeypatch):
        self.all, self.takes, self.lock, self.log, self.fail = [], lambda d: 0.05, threading.Lock(), [], lambda *a: False
        self.lingers, self.inside, self.twice = lambda: 0, [], []      # a stopped one lets go of its folder a little later; folders in use; two in one
        mine = self

        class Serve:
            def __init__(self, script, opts, low=False, lanes=1, **k):
                self.script, self.opts, self.low, self.lanes = script, list(opts), low, lanes
                self.d = float(opts[opts.index("--distance") + 1]) if "--distance" in opts else 0.0
                self.e = int(opts[opts.index("--effort") + 1])
                self.child = mine.child(mine.takes(self.d), low)

            def job(self, src, out):
                n = mine.begin(Path(src).name, self.d, self.lanes, self.low)
                mine.wait(self.child, out)
                mine.end(n)
                if self.child.killed:
                    raise InterruptedError
                return mine.made(src, out, self.d, self.e, "")

            alive = False

            def close(self):
                self.child.done()

            def kill(self):
                self.child.kill()

            def hurry(self):
                self.child.hurry()

            def pids(self):
                return self.child.pids()

        def recompressor(src, out, d, e, holder=None, low=False, lanes=1, long_side=0, sharpen="none", **k):
            c = mine.child(mine.takes(d), low)
            holder[0] = c
            n = mine.begin(Path(src).name, d, lanes, low)
            mine.wait(c, out)
            mine.end(n)
            holder[0] = None
            if c.killed:
                raise InterruptedError
            c.done()
            return mine.made(src, out, d, e, f"{long_side}-{sharpen}" if long_side else "srgb")
        monkeypatch.setattr(engine, "Serve", Serve)
        monkeypatch.setattr(engine, "run_recompressor", recompressor)
        ask = engine.probe.ask
        rule = {"share": [1.0, 1.0], "unknown": 1, "lossy": 66, "lossless": 66, "copy": 0, "side": 0}
        monkeypatch.setattr(engine.probe, "ask", lambda op, **q: {**rule, "q": q} if op == "lanes" else {"embed": True} if op == "icc" else ask(op=op, **q))
        begin = fits.Fits.__init__
        monkeypatch.setattr(fits.Fits, "__init__", lambda f, rule, photos, *a: (begin(f, rule, photos, *a), setattr(f, "photos", photos))[0])
        monkeypatch.setattr(fits.Fits, "abreast", lambda f, i: self.fits({**f.rule["q"], "photo": f.photos[i]}))
        self.fits = lambda q: 99

    def child(self, seconds, low):
        c = engine.Child([sys.executable, "-S", "-E", "-c", f"import time; time.sleep({seconds})"], low=low, stdin=None)
        with self.lock:
            self.all.append(c)
        return c

    def wait(self, child, out):
        with self.lock:
            if str(out) in self.inside:
                self.twice.append(str(out))
            self.inside.append(str(out))
        child.p.wait()
        time.sleep(self.lingers() if child.killed else 0)
        with self.lock:
            self.inside.remove(str(out))

    def begin(self, *what):
        with self.lock:
            self.log.append([*what, time.monotonic(), None])
            return self.log[-1]

    def end(self, n):
        n[-1] = time.monotonic()

    def made(self, src, out, d, e, recipe):
        if self.fail(Path(src).name, d):
            return {"exit": 1, "outputs": [], "error": "not enough memory", "not_perfect": []}
        name = Path(src).stem + ".jxl"
        (Path(out) / name).write_bytes(b"x" * size_of(Path(src).stem, d, e, recipe))
        return {"exit": 0, "outputs": [name], "error": "", "not_perfect": []}

    def alive(self):
        with self.lock:
            return [c for c in self.all if c.p.poll() is None]

    def most(self, but=()):
        """How many were at work at the same moment."""
        with self.lock:
            log = [x for x in self.log if x[1] not in but]
        return max((sum(b[-2] <= a[-2] < (b[-1] or 1e18) for b in log) for a in log), default=0)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(ahead, "battery", lambda: False)
    monkeypatch.setattr(compare, "CPUS", 32)
    monkeypatch.setattr(compare, "free_memory", lambda: 40 * GB)
    scripts = Scripts(monkeypatch)
    from PIL import Image
    y, x = np.mgrid[0:240, 0:320]
    for n, name in enumerate(("a.tif", "b.tif", "c.png", "d.jpg")):
        a = np.stack([x // 2 + 40 + n, y // 2 + 60, (x + y) // 4 + 30], -1).astype(np.uint8)
        if name.endswith("tif"):
            tifffile.imwrite(tmp_path / name, a.astype(np.uint16) * 257, photometric="rgb", software="Capture One")
        else:
            Image.fromarray(a).save(tmp_path / name)

    def pixels(self, p, r):
        time.sleep(0.01)
        return p.s16

    def measured(o, r, holder):
        c = scripts.child(0.03, True)
        holder[0] = c
        c.p.wait()
        holder[0] = None
        if c.killed:
            raise InterruptedError
        return np.zeros((30, 40)), []
    monkeypatch.setattr(compare.Compare, "_pixels", pixels)
    monkeypatch.setattr(measure, "measure", measured)
    monkeypatch.setattr(compare.Copy, "_read", copied)
    a = server.App(shell.NoShell())
    a.said, a.scripts = [], scripts
    a.compare.notify = a.said.append
    a.compare._guess = lambda *k: time.sleep(0.02)                 # (its own tests are below)
    monkeypatch.setattr(a.compare, "_to_guess", lambda p, e: [])
    a.open_paths([str(tmp_path / n) for n in ("a.tif", "b.tif", "c.png", "d.jpg")])
    wait_done(a.col)
    a.of = {i.name: i for i in a.col.items}
    yield a
    a.close()
    until(lambda: not scripts.alive(), 5)                             # (one that was only kept ready is let go beside it)


def copied(self):
    """A resized copy is opened: its photo without loss, then the copy, by the made-up scripts."""
    def still():
        if self.work.killed:
            raise InterruptedError
    self.dir.mkdir(parents=True, exist_ok=True)
    self.master = self.lossless(self.work.holders[0], still)
    return self.item_px


def look(a, name, d, e=7, **k):
    i = a.of[name].id
    if a.compare.current is None or a.compare.current.id != i:
        a.call("open", {"id": i})
    a.call("want", {"id": i, "d": d, "e": e, **k})
    return a.compare.photos[i]


def sizes(p, e=7):
    return {d: p.result(d, e).size for d in compare.stops_for(p.item)}


def made(a, name, e=7):
    p = a.compare.photos[a.of[name].id]
    return all(sizes(p, e).values())


# --- who, how many, when ----------------------------------------------------------------------------------------

def test_the_one_looked_at_has_the_computer_to_itself_then_eight_go_side_by_side(lab):
    s = lab.scripts
    s.takes = lambda d: 0.5
    p = look(lab, "a.tif", 0.5)
    until(lambda: made(lab, "a.tif"))
    first, rest = s.log[0], s.log[1:]
    assert first[1:4] == [0.5, 1, False] and p.result(0.5, 7).score is not None
    assert all(x[4] >= first[5] for x in rest) and s.most() == 8
    assert {x[1]: x[3] for x in rest} == {d: True for d in compare.STOPS if d != 0.5}
    assert {x[1]: x[2] for x in rest} == {d: 8 for d in compare.STOPS if d != 0.5}
    assert sizes(p) == {d: size_of("a", d, 7) for d in compare.STOPS}


@pytest.mark.parametrize("cpus,side", [(2, 1), (4, 1), (7, 1), (8, 2), (16, 4), (32, 8), (64, 8)])
def test_the_number_by_the_cores(lab, monkeypatch, cpus, side):
    monkeypatch.setattr(compare, "CPUS", cpus)
    c = compare.Compare(lambda ev: None)
    assert c.side == side
    c.close()


def test_the_number_by_the_memory(lab):
    """Two at 0.05 to 2, and the one at 5, which needs all of it, by itself. The question names the photo's own size."""
    s, asked = lab.scripts, []
    s.takes = lambda d: 0.2
    s.fits = lambda q: asked.append(q) or (1 if q["d"] == 5 else 2)
    look(lab, "a.tif", 0.5)
    until(lambda: made(lab, "a.tif"))
    rest = s.log[1:]
    at = {x[1]: x for x in rest}
    assert s.most() == 2 and s.most(but=(5.0,)) == 2
    assert not any(x[-2] < at[5.0][-1] and at[5.0][-2] < x[-1] for x in rest if x[1] != 5.0)
    assert {(q["task"], q["photo"], q["e"]) for q in asked} == {("masters", (320 * 240, 320 * 240, k, 1), 7) for k in ("lossy", "lossless")}
    assert all(x[2] <= 2 for x in rest)                               # and cjxl has the cores of so many
    s.fits, s.log[:] = lambda q: int('nobody can say'), []                            # nobody can say: one at a time
    look(lab, "b.tif", 0.5)
    until(lambda: made(lab, "b.tif"))
    assert s.most() == 1


@pytest.mark.parametrize("kind,d", [("tiff", 0.1), ("tiff", 0), ("png", 0), ("jpeg", 1), ("jpeg", 0), ("jxl", 1), ("copy", 1)])
def test_the_scripts_own_answer_is_understood(monkeypatch, kind, d):
    """The real question (probe.py: lanes), a made-up memory: an answer nobody understands would be one at a time, without a word."""
    from types import SimpleNamespace as N
    p, me = N(kind=kind, wh=(6000, 4000), item=N(w=6000, h=4000)), N(side=8, _held=lambda: (0, 0))
    many = []
    for gb in (2, 12, 64):
        monkeypatch.setattr(fits, "free", lambda: (gb * GB, gb * GB))
        many.append(compare.Compare._fit(me, p, d, 7))
    assert many[0] <= 2 and 4 <= many[1] < many[2] and many[2] > 20, many
    monkeypatch.setattr(fits, "free", lambda: (2 * GB, 2 * GB))
    me._held = lambda: (10 * GB, 10 * GB)
    assert compare.Compare._fit(me, p, d, 7) == many[1]                              # what Compare holds itself is no reason against it


def test_no_limit_of_the_memory_is_obeyed(lab, monkeypatch):
    monkeypatch.setitem(pace.chosen, "limit", False)
    lab.scripts.fits, lab.scripts.takes = lambda q: 1, lambda d: 0.3
    look(lab, "a.tif", 0.5)
    until(lambda: made(lab, "a.tif"))
    assert lab.scripts.most() == 8


def test_one_that_fails_beside_others_is_made_once_more_alone(lab):
    s = lab.scripts
    s.takes = lambda d: 0.2
    s.fail = lambda name, d: d == 1 and sum(x[-1] is None for x in s.log) > 0 or d == 2
    p = look(lab, "a.tif", 0.5)
    until(lambda: all(r.state in ("done", "error") for r in p.results.values()) and len(p.results) == 9)
    assert p.result(1.0, 7).size and p.result(2.0, 7).state == "error" and "memory" in p.result(2.0, 7).error
    twice = [x for x in s.log if x[1] == 2]
    assert len(twice) == 2 and not any(x[-2] < twice[1][-1] and twice[1][-2] < x[-1] for x in s.log if x is not twice[1])


def test_the_lossless_file_a_copy_is_made_from_is_made_once(lab):
    s = lab.scripts
    s.takes = lambda d: 0.2
    p = look(lab, "d.jpg", 0)
    until(lambda: made(lab, "d.jpg"))
    assert [x[0] for x in s.log].count("d.jpg") == 2                   # the JPEG packed as Convert does, and the one for the copies
    assert sizes(p) == {d: size_of("d", d, 7, "srgb" if d else "") for d in compare.OF_JPEG}


# --- what a press stops ---------------------------------------------------------------------------------------------

def busy(a, name="a.tif", d=0.5):
    """The photo with its other distances at work, all of them for a long time."""
    s = a.scripts
    s.takes = lambda x: 0.05 if x == d else 60
    p = look(a, name, d)
    until(lambda: len([j for j in a.compare.jobs if j.ahead and j.child]) == 8 and len(s.alive()) == 8)
    return p


PRESSES = {
    "another distance": lambda a: look(a, "a.tif", 3),
    "another photo": lambda a: look(a, "b.tif", 0.5),
    "another effort": lambda a: look(a, "a.tif", 0.5, 5),
    "a conversion begins": lambda a: setattr(a.compare, "paused", True),
    "never": lambda a: a.compare.choose("never"),
    "the folder": lambda a: a.compare.forget(),
    "other photos": lambda a: a.compare.drop(),
}


@pytest.mark.parametrize("press", PRESSES)
def test_what_a_press_stops_at_once(lab, press):
    busy(lab)
    old = lab.scripts.alive()
    lab.scripts.takes = lambda d: 0.05
    t = time.monotonic()
    PRESSES[press](lab)
    assert all(c.killed for c in old) and time.monotonic() - t < 3
    until(lambda: not any(c.p.poll() is None for c in old), 3)
    until(lambda: not [j for j in lab.compare.jobs if j.killed], 5)


def test_one_that_was_stopped_has_let_go_before_the_same_begins_again(lab):
    p = busy(lab)
    lab.scripts.lingers, lab.scripts.takes = lambda: 0.8, lambda d: 0.3
    look(lab, "a.tif", 3)
    until(lambda: any(j.key[1] == 3 and j.child for j in lab.compare.jobs) and not [c for c in lab.scripts.alive() if c.killed])
    time.sleep(0.05)
    lab.scripts.lingers = lambda: 0                                    # this one goes at once, the first 1.0 is still about
    look(lab, "a.tif", 1)
    until(lambda: made(lab, "a.tif") and p.result(1.0, 7).score is not None)
    assert not lab.scripts.twice and sizes(p) == {d: size_of("a", d, 7) for d in compare.STOPS}


def test_the_picked_one_goes_on_and_comes_first(lab):
    p = busy(lab)
    at = {j.key[1]: j for j in lab.compare.jobs}
    look(lab, "a.tif", 1)
    assert [d for d, j in at.items() if not j.killed] == [1.0] and at[1.0].hurried
    assert p.result(1.0, 7).state == "running" and lab.compare.target[1] == 1.0
    until(lambda: len(lab.compare.jobs) == 1)
    time.sleep(0.2)
    assert len(lab.compare.jobs) == 1                                  # and nothing begins beside it


def test_a_push_or_a_look_at_what_is_there_stops_nothing(lab):
    """Only what is in the way of something that has to be made is stopped."""
    busy(lab)
    old = lab.scripts.alive()
    look(lab, "a.tif", 0.5, how="e")
    assert not any(c.killed for c in old) and lab.compare.how == "e"


def test_the_script_starts_while_the_part_is_made_and_nobody_is_left_with_it(lab, monkeypatch):
    c, real, begun = lab.compare, engine.Serve, []

    class Serve(real):
        alive = True

        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            begun.append((self, c.part_holder[0] is not None))
            act()
    monkeypatch.setattr(engine, "Serve", Serve)
    act, slow = lambda: None, threading.Event()

    def part(p, rect, d, e, holder):
        holder[0] = engine.Held()
        slow.wait(5)
        holder[0] = None
        raise InterruptedError
    monkeypatch.setattr(c, "encode_part", part)
    lab.scripts.takes = lambda d: 0.1
    c.choose("never")
    p = look(lab, "a.tif", 0.5, view=[0, 0, 100, 100, 0])
    until(lambda: begun)
    assert begun[0][1] and not lab.scripts.log                         # it is there, and waits for the part
    slow.set()
    until(lambda: p.result(0.5, 7).score is not None)
    assert [s.d for s, _ in begun] == [0.5]                            # one, not two
    act = c.forget                                                     # left in the instant it starts
    look(lab, "b.tif", 2)
    until(lambda: len(begun) == 2 and begun[1][0].child.p.poll() is not None)
    assert begun[1][0] not in c.idle and c.target is None


def test_a_program_that_begins_while_its_work_is_stopped_ends_too():
    h, seen = engine.Held(), []

    class Child:
        def kill(self):
            seen.append("kill")

        def hurry(self):
            seen.append("hurry")
    h.hurry()
    h[0] = Child()
    h.kill()
    h[0] = Child()
    h[0] = None
    h.kill()
    assert seen == ["hurry", "kill", "kill"]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_two_hundred_presses(lab, monkeypatch, seed):
    """Anything, at any moment. After each press only what is wanted is at work; at the end every
    size is that of its own photo and distance, and closing leaves no program behind."""
    a, s, rnd = lab, lab.scripts, random.Random(seed)
    s.takes, s.lingers = lambda d: rnd.choice((0.0, 0.02, 0.05, 0.3)), lambda: rnd.choice((0, 0.02, 0.1))
    names, wrong = list(a.of), []
    recipe = {n: "srgb" if n == "d.jpg" else "" for n in names}

    def heard(ev):
        if ev["t"] == "result" and ev["size"]:
            id_, _, how = ev["id"].partition("@")
            name = next(n for n, i in a.of.items() if i.id == id_)
            want = size_of(Path(name).stem, ev["d"], ev["e"], how or (recipe[name] if ev["d"] else ""))
            if ev["size"] != want:
                wrong.append((ev, want))
    a.compare.notify = heard
    now, copy_of = ("a.tif", 0.5, 7), None

    def small(name, d, e):
        i = a.of[name]
        monkeypatch.setattr(compare.Copy, "item_px", compare.Photo(i).read(), raising=False)
        p = a.compare.open(i, None, (rnd.choice((400, 500)), "screen"))
        a.compare.want(p.id, float(d), e)
        return p
    look(a, *now)
    for n in range(200):
        name, d, e = now
        what = rnd.choice(("d", "d", "d", "photo", "photo", "effort", "convert", "over", "small", "folder", "push", "never", "always", "wait"))
        if what == "d":
            d = rnd.choice(compare.STOPS + (0.3, 3.0))
        elif what == "photo":
            name = rnd.choice(names)
        elif what == "effort":
            e = rnd.choice((5, 7))
        elif what in ("convert", "over"):
            a.compare.paused = what == "convert"
        elif what in ("never", "always"):
            a.compare.choose(what)
        elif what == "folder":
            a.compare.forget()
        elif what == "wait":
            time.sleep(rnd.random() * 0.3)
        now = name, d, e
        if what == "small":
            copy_of = small(name, d, e)
        elif what in ("d", "photo", "effort", "push"):
            copy_of = None
            look(a, name, d, e, how=rnd.choice(("", "e", "s")) if what == "push" else "")
        with a.compare.cond:                               # what is not wanted any more has heard of it
            t, on = a.compare.target, a.compare.ahead()["on"]
            for j in a.compare.jobs:
                p, x, y = j.key
                fine = t and p is t[0] and y == t[2] and (j.key == t or j.ahead and (on or p.kind == "jpeg" and x == 0))
                assert j.killed or fine, (n, what, x, y, j.ahead)
                assert not j.ahead or j.killed or not a.compare.paused or a.compare._needed(j), (n, what)
        assert len(s.alive()) <= 8 + 3 or until(lambda: len(s.alive()) <= 8 + 3, 5)
        time.sleep(rnd.choice((0, 0, 0.01, 0.05)))
    assert copy_of is None or a.compare.current is copy_of
    a.compare.paused = False
    a.compare.choose("always")
    p = look(a, "b.tif", 0.3)
    until(lambda: made(a, "b.tif") and p.result(0.3, 7).score is not None, 90)
    assert sizes(p) == {d: size_of("b", d, 7) for d in compare.STOPS} and not wrong and not s.twice
    s.takes = lambda d: 30
    look(a, "c.png", 0.5)
    until(lambda: s.alive())
    t = time.monotonic()
    a.compare.close()
    assert time.monotonic() - t < 5 and not a.compare.jobs and not s.alive()


# --- about how large: guess.py ------------------------------------------------------------------------------------

def test_the_strips():
    y, x = np.mgrid[0:3000, 0:9000]
    a = np.stack([y, x], -1).astype(np.uint16)
    some = guess.strips(a, 0.5)
    at = [tuple(int(v) for v in s[0, 0]) for s in some]
    assert len(some) == guess.ROWS and {s.shape for s in some} == {(guess.HIGH, guess.WIDE, 2)}
    assert all(v % 16 == 0 and u % 16 == 0 for v, u in at)            # on the blocks of a JPEG
    assert at == sorted(at) and at[0][0] < 250 and at[-1][0] > 2550 and at[0][1] == 0 and at[-1][1] > 9000 - guess.WIDE - 16
    one, = guess.strips(a, 0)                                         # without loss smaller ones, and in one picture
    assert one.shape == (guess.ROWS * guess.FLAT, guess.WIDE, 2)
    for d in (0, 1.0):
        small = a[:700, :900]
        assert guess.strips(small, d)[0] is small
        for h, w in ((1, 1), (7, 3000), (95, 4000), (50, 50)):
            assert [s.shape for s in guess.strips(a[:h, :w], d)] == [(h, w, 2)]        # all of it
        assert guess.strips(a[:, :5], d)[0].shape[1] == 5


def test_what_stands_beside_the_pixels(tmp_path):
    from types import SimpleNamespace as Item
    assert guess.whole([1000 + 300], 300, 100, 1000, 5.0) == 10300 and guess.whole([200], 300, 1, 9, 1.0) == 300
    assert guess.whole([1300, 1300], 300, 200, 1000, 1.0) == 10300 and guess.whole([1300, 1300], 300, 200, 1000, 10.0) == 10000 / guess.ALONE[10.0] + 300
    assert guess.beside(5e6, 1000, True) == 5e6 + 1000 + guess.PICTURE and guess.beside(5e6, 1000, False) == 5e6 + 1000
    assert guess.beside(8 * guess.PICTURE, 1000, True) == 8 * guess.PICTURE + 1000        # it would be too large a part of the file
    f = tmp_path / "a.jpg"
    f.write_bytes(b"\xff\xd8\xff\xe1\x30\x02" + b"x" * 0x3000 + b"\xff\xdb\x00\x04ab\xff\xda\x00\x04abrest")
    assert guess.notes(Item(kind="jpeg", path=f)) == 4000 + 0x3002 and guess.notes(Item(kind="tiff", path=f)) == guess.NOTES
    f.write_bytes(b"\xff\xd8\xff")
    assert guess.notes(Item(kind="jpeg", path=f)) == guess.notes(Item(kind="jpeg", path=tmp_path / "gone.jpg")) == 4000


@pytest.mark.parametrize("shape,photometric,more", [((90, 80, 3), "rgb", False), ((90, 80, 4), "rgb", True), ((90, 80), "minisblack", False)])
def test_another_channel_is_seen(tmp_path, shape, photometric, more):
    from types import SimpleNamespace as Item
    tifffile.imwrite(tmp_path / "a.tif", np.zeros(shape, np.uint16), photometric=photometric)
    assert guess.more_than_colours(Item(kind="tiff", path=str(tmp_path / "a.tif"))) == more


@pytest.fixture
def real(tmp_path, monkeypatch):
    """With the real scripts, on a computer that works nothing out by itself."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(ahead, "battery", lambda: True)
    a = server.App(shell.NoShell())
    a.said = []
    a.compare.notify = a.said.append
    yield a
    a.close()


def grainy(w=1700, h=1300):
    y, x = np.mgrid[0:h, 0:w]
    base = 30000 * (0.8 + 0.2 * np.sin(x / 90) * np.cos(y / 70)) + np.random.default_rng(1).normal(0, 500, (h, w))
    return np.clip(base[..., None] * np.array([1.0, 0.9, 0.8]), 0, 65535).astype(np.uint16)


def opened(a, path, **k):
    a.open_paths([str(path)])
    wait_done(a.col)
    return a.compare.open(a.col.items[0], **k)


def abouts(a):
    return [(e["d"], e["size"]) for e in a.said if e["t"] == "size_about"]


@pytest.mark.skipif(not measure.paths.tool("cjxl"), reason="needs the tools")
@pytest.mark.parametrize("name,copy", [("a.tif", None), ("a.jpg", None), ("a.png", None), ("a.tif", (700, "screen"))])
def test_every_distance_is_estimated_once_and_near_the_truth(real, tmp_path, name, copy):
    from PIL import Image
    if name == "a.tif":
        tifffile.imwrite(tmp_path / name, grainy(), photometric="rgb", software="Capture One")
    else:
        Image.fromarray((grainy() >> 8).astype(np.uint8)).save(tmp_path / name, **({"quality": 92} if "jpg" in name else {}))
    p = opened(real, tmp_path / name, recipe=copy)
    real.compare.want(p.id, 1.0, 4)
    stops = [d for d in compare.stops_for(p.item) if d or name != "a.jpg"]
    until(lambda: all((d, 4) in p.about or p.result(d, 4).size for d in stops), 90)
    until(lambda: p.result(1.0, 4).score is not None, 90)
    assert not [d for d in stops if d != 1 and p.result(d, 4).size]        # nothing else was made: this computer is told small
    got = abouts(real)
    assert len(got) == len(dict(got)) and set(dict(got)) >= set(stops) - {1.0} and 0.0 not in dict(got) or name != "a.jpg"
    real.compare.make_all(p.id)
    until(lambda: all(p.result(d, 4).size for d in stops), 170)
    assert abouts(real) == got                                             # a number that was told stays
    for d, n in got:
        size = p.result(d, 4).size
        assert abs(n - size) < 0.15 * size + 15000, (d, n, size)      # (the small picture for Explorer is up to a tenth of the file)
    assert {(d, e): n for d, e, n in p.public()["about"]} == {(d, 4): n for d, n in got}


@pytest.mark.skipif(not measure.paths.tool("cjxl"), reason="needs the tools")
def test_no_estimate_with_never_beside_a_conversion_or_of_another_channel(real, tmp_path):
    a = grainy(700, 500)
    tifffile.imwrite(tmp_path / "a.tif", a, photometric="rgb", software="Capture One")
    tifffile.imwrite(tmp_path / "b.tif", np.concatenate([a, a[..., :1]], -1), photometric="rgb", software="Capture One")
    p = opened(real, tmp_path / "a.tif")
    c = real.compare
    c.choose("never")
    c.want(p.id, 1.0, 4)
    until(lambda: p.result(1.0, 4).score is not None)
    assert not p.about and not c.guessing
    c.paused = True
    c.choose("auto")
    time.sleep(0.3)
    assert not p.about
    c.paused = False
    until(lambda: len(p.about) == 8)
    q = opened(real, tmp_path / "b.tif")
    n = len(abouts(real))
    c.want(q.id, 1.0, 4)
    until(lambda: len(q.about) >= 8)
    assert set(q.about.values()) == {0} and len(abouts(real)) == n


@pytest.mark.parametrize("roomy", [True, False])
def test_the_estimate_keeps_nothing_back(lab, monkeypatch, roomy):
    """It begins after what is looked at was measured, and gives way to another wish; on a small computer the other
    distances wait for it."""
    c, s, began = lab.compare, lab.scripts, []
    c.roomy = roomy
    monkeypatch.setattr(c, "_to_guess", lambda p, e: [d for d in compare.STOPS if (d, e) not in p.about])

    def guess_(p, e, job):
        began.append((time.monotonic(), c.target))
        assert p.result(*c.target[1:]).score is not None
        while not job.killed and time.monotonic() < began[-1][0] + 0.4:
            time.sleep(0.01)
        if job.killed:
            raise InterruptedError
        p.about.update({(d, e): len(s.log) for d in compare.STOPS})
    c._guess = guess_
    s.takes = lambda d: 0.1
    p = look(lab, "a.tif", 0.5)
    until(lambda: began)
    look(lab, "a.tif", 3)                                             # another wish, in the middle of it
    until(lambda: made(lab, "a.tif") and p.about)
    assert [t[1] for _, t in began] == [0.5, 3.0]
    assert (p.about[1.0, 7] > 2) == roomy                             # so many were at work when it was over


@pytest.mark.parametrize("press", ["another distance", "another photo", "another effort", "a conversion begins", "never", "the folder", "other photos"])
def test_an_estimate_is_stopped_at_once_too(lab, monkeypatch, press):
    c = lab.compare
    del c._guess
    monkeypatch.setattr(c, "_to_guess", lambda p, e: [d for d in compare.STOPS if (d, e) not in p.about])
    monkeypatch.setattr(engine, "cjxl_crop_cmd", lambda *a, **k: [sys.executable, "-S", "-E", "-c", "import time; time.sleep(60)"])
    p = look(lab, "a.tif", 0.5)
    child = until(lambda: c.guessing and c.guessing.child and [h[0] for h in c.guessing.child.holders if h[0]])
    was = c.guessing
    PRESSES[press](lab)
    assert was.killed and not p.about
    until(lambda: all(x.p.poll() is not None for x in child), 5)
    c.forget()

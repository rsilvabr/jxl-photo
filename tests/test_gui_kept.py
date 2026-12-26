"""What somebody switched off stays off until somebody switches it on, by whole
event where a program writes the list (gui/switches.py): the state table of the
rule row by row, then many made-up events, then the same through the window with a stand-in for the wizard, and
last through the real one with a program that writes lists as his does."""
import copy
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import engine, lines, memory, routine, server, switches  # noqa: E402
from test_gui_lines import GOOD, NONE, again, lib, told, words  # noqa: E402,F401
from test_gui_routine import allow, app, jxls, look, originals, play, real, says, until  # noqa: E402,F401
from test_gui_switches import by, fresh_now, kept, key_of, listed, off_now, press, switch, two  # noqa: E402,F401
from test_gui_today import kit, needs, write_list  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
# --- the state table: lists as they come one after the other, what somebody switches, and where the folders are ----------

def row(src, dst=""):
    return {"src": src, "dst": dst, "mode": 2 if dst else 7, "marker": "_EXPORT", "from": "" if dst else "A", "to": "" if dst else "B"}


def ex(ev, *more):
    return "\\".join(("D:\\2025", ev, "_EXPORT", *more))


J, A, X = "JPG_only", "AdobeRGB", "JPG_only\\_Export_again"
ONE = J + "\\1.jpg"


class Lists:
    """An entry, told of lists, clicks and folders. A line is a short name, "event/what is in its export folder", as
    his program writes it, or a whole path (mode 7), or "path > destination"."""

    away = "w:"

    def __init__(self, *some, written=True):
        self.e, self.written, self.disk, self.names, self.n = switches.blank(), written, {}, {}, 0
        self.list(*some)

    def line(self, n):
        if ">" in n:
            return row(*map(str.strip, n.split(">")))
        if n[1:2] == ":" or n[:2] == "\\\\":
            return row(n)
        ev, _, what = n.partition("/")
        top, _, rest = what.partition("\\")
        below = "" if top != J else os.path.dirname(rest) if rest.endswith(".jpg") else rest
        return row(ex(ev, what), os.path.normpath(ex(ev, "JXL_jpeg", below)))

    def number(self, p):
        """There as long as nobody took it away. NAS and Z: have no numbers; one drive is away."""
        q = os.path.normcase(p)
        if q[:2] == self.away:
            return ""
        if q not in self.disk:
            self.n += 1
            self.disk[q] = f"1:{self.n}"
        n = self.disk[q]
        return n and "?" if q[:2] in ("z:", "\\\\") else n

    def gone(self, *paths):
        for p in map(os.path.normcase, paths):
            self.number(p)
            self.disk.update({q: None for q in self.disk if q == p or q.startswith(p + "\\")})
        return self

    def there(self, *paths):
        """Another folder under that name."""
        for p in map(os.path.normcase, paths):
            self.n += 1
            self.disk[p] = f"1:{self.n}"
        return self

    def moved(self, old, new):
        """A folder and all that is in it got another name."""
        a, b = os.path.normcase(old), os.path.normcase(new)
        for d in ("", "\\_EXPORT"):
            self.number(a + d)
        self.disk.update({**{b + q[len(a):]: n for q, n in self.disk.items() if q == a or q.startswith(a + "\\")}, **{q: None for q in self.disk if q == a or q.startswith(a + "\\")}})
        return self

    def list(self, *some, begin=True):
        rows = [self.line(n) for n in some]
        self.now, self.names = {k: r["src"] for k, r in zip(lines.keys(rows), rows)}, dict(zip(lines.keys(rows), some))
        switches.learn(self.e, self.now, begin, self.written, self.number)
        return self

    def turn(self, on, *some):
        """By a line of it, by the event's name, or by what is kept."""
        mine = switches.units(self.e, self.now, self.written)
        find = lambda n: next(u for u in [mine[k] for k, m in self.names.items() if m == n or m.split("/")[0] == n] + [u for u in self.e["off"] if n.lower() in u])
        switches.turn(self.e, self.now, [find(n) for n in some] or None, on, True, self.written, self.number)
        return self

    def off(self, *some):
        return self.turn(False, *some)

    def on(self, *some):
        return self.turn(True, *some)

    def letter(self, old, new):
        """The drive has another letter now, and no other drive has the old one."""
        self.disk.update({new.lower() + q[2:]: n for q, n in self.disk.items() if q[:2] == old.lower()})
        self.away = old.lower()
        return self

    def by_hand(self):
        self.written = False
        return self

    def by_program(self):
        self.written = True
        return self

    @property
    def says(self):
        got, new = switches.judge(self.e, self.now, self.written), switches.fresh(self.e, self.now, self.written)
        mine = switches.units(self.e, self.now, self.written)
        return {n: "off" if k in got else "new" if mine[k] in new else "on" for k, n in self.names.items()}

    @property
    def was(self):
        got, mine = switches.judge(self.e, self.now, self.written), switches.units(self.e, self.now, self.written)
        return {n: switches.why(self.e, mine[k], got[k]) for k, n in self.names.items() if k in got}

    @property
    def alone(self):
        mine = switches.units(self.e, self.now, self.written)
        return [n for k, n in self.names.items() if mine[k] in switches.fixed(mine, self.written)]


def of(*some, **k):
    return Lists(*some, **k)


hand = dict(written=False)
Y4, Y5 = "D:\\2024", "D:\\2025"
TABLE = {
    # a program's list: the event, in any shape
    "whole to photos": (lambda: of("a/" + J, "b/" + J).off("a"), ["a/" + ONE, "b/" + J], ["off", "on"]),
    "photos to whole": (lambda: of("a/" + ONE, "b/" + J).off("a"), ["a/" + J, "b/" + J], ["off", "on"]),
    "another folder of it": (lambda: of("a/" + J, "b/" + J).off("a"), ["a/" + J, "a/" + A, "b/" + A], ["off", "off", "on"]),
    "a subfolder, a second choice": (lambda: of("a/" + J, "b/" + J).off("a"), ["a/" + J + "\\x", "a/" + X, "b/" + X], ["off", "off", "on"]),
    "another photo than before": (lambda: of("a/" + ONE, "b/" + J).off("a"), ["a/JPG_only\\7.jpg", "b/" + J], ["off", "on"]),
    "one line of it is all of it": (lambda: of("a/" + ONE, "a/JPG_only\\2.jpg", "b/" + J).off("a/" + ONE), ["a/JPG_only\\2.jpg", "b/" + J], ["off", "on"]),
    "a new event": (lambda: of("a/" + J, "b/" + J).off("a"), ["a/" + J, "b/" + J, "c/" + J], ["off", "on", "new"]),
    "a new photo of one that is on is not new": (lambda: of("a/" + J, "b/" + J).off("a"), ["b/" + J, "b/" + A], ["on", "on"]),
    "a name that only begins alike": (lambda: of("a/" + J, "b/" + J).off("a"), ["ab/" + J], ["new"]),
    "switched on again": (lambda: of("a/" + ONE, "b/" + J).off("a").on("a"), ["a/" + J, "b/" + J], ["on", "on"]),
    "its switch while it is not in the list": (lambda: of("a/" + ONE, "b/" + J).off("a").list("b/" + J).on("\\a\\"), ["a/" + J, "b/" + J], ["on", "on"]),
    "one on leaves the others off": (lambda: of("a/" + J, "b/" + J, "c/" + J).off("a", "b").on("a"), ["a/" + J, "b/" + J, "c/" + J], ["on", "off", "on"]),
    # the list was cut, empty or could not be read
    "empty": (lambda: of("a/" + J, "b/" + J).off("a").list(), ["a/" + J, "b/" + J], ["off", "on"]),
    "cut": (lambda: of("a/" + J, "b/" + J).off("a").list("b/" + J, begin=False), ["a/" + ONE, "b/" + J], ["off", "on"]),
    # the preset as a whole
    "all of it, and what comes": (lambda: of("a/" + J).off(), ["a/" + J, "b/" + J], ["off", "off"]),
    "one of it on": (lambda: of("a/" + J, "b/" + J, "c/" + J).off().on("b"), ["a/" + ONE, "b/" + J, "c/" + J, "d/" + J], ["off", "on", "off", "new"]),
    "seen only while all was off": (lambda: of("a/" + J, "b/" + J).off().list("a/" + J, "b/" + J, "c/" + J).list("a/" + J, "b/" + J).on("a"), ["a/" + J, "c/" + J], ["on", "off"]),
    "all on": (lambda: of("a/" + J, "b/" + J).off("a").off().on(), ["a/" + J, "b/" + J], ["on", "on"]),
    # a stranger's program: folders inside each other, one folder for all
    "inside one that is off": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a"), ["D:\\p\\a\\x", "D:\\p\\b"], ["off", "on"]),
    "around one that is off": (lambda: of("D:\\p\\a", "D:\\p\\b", "D:\\q").off("D:\\p\\a"), ["D:\\p", "D:\\q"], ["off", "on"]),
    "no line of an event alone": (lambda: of("D:\\p\\a\\x", "D:\\p\\b").off("D:\\p\\a\\x"), ["D:\\p\\a\\x\\1.jpg > D:\\p\\a\\o", "D:\\p\\a\\y > D:\\p\\a\\o", "D:\\p\\b"], ["off", "off", "on"]),
    "it writes elsewhere now": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a"), ["D:\\p\\a > E:\\out", "D:\\p\\b > E:\\out"], ["off", "new"]),
    "a photo of it written elsewhere": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a"), ["D:\\p\\a\\1.jpg > D:\\out", "D:\\p\\b\\1.jpg > D:\\out"], ["off", "new"]),
    "what was off with it is on with it": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").list("D:\\p\\a\\x", "D:\\p\\a\\y", "D:\\p\\b").on("D:\\p\\a\\x"), ["D:\\p\\a\\x", "D:\\p\\a\\y", "D:\\p\\b"], ["on", "new", "on"]),
    # one folder for all that it lists: nothing goes off that nobody touched
    "one folder for all, the year by its events": (lambda: of("D:\\p\\2024 > D:\\p\\o", "D:\\p\\2025 > D:\\p\\o", **hand).off("D:\\p\\2025 > D:\\p\\o").by_program(), ["D:\\p\\2024\\a > D:\\p\\o", "D:\\p\\2024\\b > D:\\p\\o", "D:\\p\\2025\\c > D:\\p\\o"], ["new", "new", "off"]),
    "one folder for all, only what is new": (lambda: of("D:\\p\\1.jpg > D:\\p\\o", "D:\\p\\2.jpg > D:\\p\\o", **hand).off("D:\\p\\1.jpg > D:\\p\\o").by_program(), ["D:\\p\\3.jpg > D:\\p\\o", "D:\\p\\4.jpg > D:\\p\\o"], ["new", "new"]),
    "all off while it named one event, then one on": (lambda: of("a/" + J).off().list("b/" + J).on("b"), ["a/" + A, "b/" + J], ["off", "on"]),
    # a photo is exported again, or comes back: the event's switch decides
    "again as AdobeRGB, off": (lambda: of("a/" + ONE, "a/JPG_only\\2.jpg", "b/" + J).off("a"), ["a/" + A, "a/JPG_only\\2.jpg", "b/" + J], ["off", "off", "on"]),
    "again as AdobeRGB, on beside one that is off": (lambda: of("a/" + ONE, "a/JPG_only\\2.jpg", "b/" + J).off("b"), ["a/" + A, "a/JPG_only\\2.jpg", "b/" + J], ["on", "on", "off"]),
    "a photo comes back, off": (lambda: of("a/" + ONE, "a/JPG_only\\2.jpg", "b/" + J).off("a").list("a/" + ONE, "b/" + J).list("a/JPG_only\\4.jpg", "b/" + J), ["a/JPG_only\\2.jpg", "a/JPG_only\\4.jpg", "b/" + J], ["off", "off", "on"]),
    "a photo comes back, on": (lambda: of("a/" + ONE, "a/JPG_only\\2.jpg", "b/" + J).off("b").list("a/" + ONE).list("a/JPG_only\\4.jpg"), ["a/JPG_only\\2.jpg", "a/JPG_only\\4.jpg", "b/" + J], ["on", "on", "off"]),
    # the folder's own number
    "another name": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\a_Harbour"), ["a_Harbour/" + ONE, "b/" + J], ["off", "on"]),
    "and read while it was cut": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").list("b/" + J, begin=False).list(), ["z/" + J, "b/" + J], ["off", "on"]),
    "twice": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").list("z/" + J).moved(Y5 + "\\z", Y5 + "\\y"), ["y/" + J, "b/" + J], ["off", "on"]),
    "another place": (lambda: of("D:\\2025\\a", "D:\\2025\\b").off("D:\\2025\\a").moved("D:\\2025\\a", "D:\\2024\\a"), ["D:\\2024\\a", "D:\\2025\\b"], ["off", "on"]),
    "the drive has another letter": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").letter("D:", "X:"), ["X:\\p\\a", "X:\\p\\b"], ["off", "new"]),
    "a new folder under the old name": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").there(ex("a")), ["a/" + J, "z/" + J], ["new", "off"]),
    "restored: the same name, another number": (lambda: of("a/" + J, "b/" + J).off("a").gone(Y5 + "\\a").there(ex("a")), ["a/" + J, "b/" + J], ["off", "on"]),
    "restored, and then another name": (lambda: of("a/" + J, "b/" + J).off("a").gone(Y5 + "\\a").there(ex("a")).list("a/" + J).moved(Y5 + "\\a", Y5 + "\\z"), ["z/" + J, "b/" + J], ["off", "on"]),
    "the old name again, while it is not in the list": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").there(ex("a")), ["a/" + J, "b/" + J], ["off", "on"]),
    "and then it comes back": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").there(ex("a")).list("a/" + J, "b/" + J), ["a/" + J, "z/" + J], ["off", "off"]),
    "and is switched on": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").there(ex("a")).list("a/" + J).list("a/" + J, "z/" + J).on("z"), ["a/" + J, "z/" + J], ["off", "on"]),
    "merged into one that is on": (lambda: of("a/" + J, "b/" + J).off("a").gone(Y5 + "\\a"), ["b/" + J, "b/" + A], ["on", "on"]),
    "merged into one that is off": (lambda: of("a/" + J, "b/" + J).off("a").gone(Y5 + "\\b"), ["a/" + J, "a/" + A], ["off", "off"]),
    "switched on under its new name": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\z").list("z/" + J, "b/" + J).on("z"), ["z/" + J, "b/" + J], ["on", "on"]),
    "no number on the network": (lambda: of("Z:\\p\\a", "Z:\\p\\b").off("Z:\\p\\a").moved("Z:\\p\\a", "Z:\\p\\z"), ["Z:\\p\\z", "Z:\\p\\b"], ["new", "on"]),
    "nor while the drive is away": (lambda: of("W:\\p\\a", "W:\\p\\b").off("W:\\p\\a"), ["W:\\p\\a", "W:\\p\\b", "W:\\p\\z"], ["off", "on", "new"]),
    # the library goes to another drive: the same folders, other numbers
    "copied, and the old drive is nowhere": (lambda: of("W:\\p\\a", "W:\\p\\b").off("W:\\p\\a"), ["X:\\p\\a", "X:\\p\\b", "X:\\p\\c"], ["off", "new", "new"]),
    "copied, and the old drive is still there": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a"), ["X:\\p\\a", "X:\\p\\b"], ["off", "new"]),
    "moved there": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").gone("D:\\p"), ["X:\\p\\a", "X:\\p\\b"], ["off", "new"]),
    "to the network, without numbers": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a"), ["Z:\\p\\a", "Z:\\p\\b"], ["off", "new"]),
    "there and switched on": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").list("X:\\p\\a", "X:\\p\\b").on("X:\\p\\a"), ["X:\\p\\a", "X:\\p\\b"], ["on", "new"]),
    "there and back": (lambda: of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").list("X:\\p\\a", "X:\\p\\b"), ["D:\\p\\a", "D:\\p\\b"], ["off", "on"]),
    "a mirror that was in the list, its drive unplugged": (lambda: of("W:\\p\\a", "D:\\p\\a", "D:\\p\\b").off("W:\\p\\a"), ["D:\\p\\a", "D:\\p\\b"], ["on", "on"]),
    "another drive unplugged, and a new event": (lambda: of("W:\\p\\a", "D:\\p\\b").off("W:\\p\\a"), ["D:\\p\\b", "D:\\p\\z"], ["on", "new"]),
    "by hand: written anew for the new drive": (lambda: of("D:\\p\\a > E:\\o", "D:\\p\\b > E:\\o", **hand).off("D:\\p\\a > E:\\o"), ["X:\\p\\a > E:\\o", "X:\\p\\b > E:\\o"], ["off", "new"]),
    # two that are off, and their names go round
    "two that are off change their names": (lambda: of("a/" + J, "b/" + J, "c/" + J).off("a", "b").moved(Y5 + "\\a", Y5 + "\\t").moved(Y5 + "\\b", Y5 + "\\a").moved(Y5 + "\\t", Y5 + "\\b"), ["a/" + J, "b/" + J, "c/" + J], ["off", "off", "on"]),
    "one takes the name the other had": (lambda: of("a/" + J, "b/" + J, "c/" + J).off("a", "b").moved(Y5 + "\\b", Y5 + "\\z").moved(Y5 + "\\a", Y5 + "\\b"), ["b/" + J, "z/" + J, "c/" + J], ["off", "off", "on"]),
    "one off and one on change their names": (lambda: of("a/" + J, "b/" + J).off("a").moved(Y5 + "\\a", Y5 + "\\t").moved(Y5 + "\\b", Y5 + "\\a").moved(Y5 + "\\t", Y5 + "\\b"), ["b/" + J], ["off"]),
    # a list written by hand: the line, and nothing else
    "by hand: a line": (lambda: of(Y4, Y5, **hand).off(Y5), [Y4, Y5, "D:\\2026"], ["on", "off", "new"]),
    "by hand: it leaves and comes back": (lambda: of(Y4, Y5, **hand).off(Y5).list(Y4).list(), [Y4, Y5], ["on", "off"]),
    "by hand: no kin": (lambda: of("a/" + J, "b/" + J, **hand).off("a/" + J), ["a/" + J, "a/" + A, "a/" + ONE, "b/" + J], ["off", "new", "new", "on"]),
    "by hand: a subfolder beside its parent": (lambda: of(Y5, Y5 + "\\a", **hand).off(Y5 + "\\a"), [Y5, Y5 + "\\a"], ["on", "off"]),
    "by hand: another name": (lambda: of("D:\\p\\a", "D:\\p\\b", **hand).off("D:\\p\\a").moved("D:\\p\\a", "D:\\p\\z"), ["D:\\p\\z", "D:\\p\\b"], ["off", "on"]),
    "by hand: the other line of that folder": (lambda: of("D:\\p\\a > E:\\1", "D:\\p\\a > E:\\2", **hand).off("D:\\p\\a > E:\\1").moved("D:\\p\\a", "D:\\p\\z"), ["D:\\p\\z > E:\\1", "D:\\p\\z > E:\\2"], ["off", "new"]),
    "by hand: it says another thing of the folder": (lambda: of("D:\\p\\a > E:\\1", "D:\\q", **hand).off("D:\\p\\a > E:\\1"), ["D:\\p\\a > E:\\2", "D:\\q"], ["new", "on"]),
    "by hand: all off, one on": (lambda: of(Y4, Y5, **hand).off().on(Y4), [Y4, Y5], ["on", "off"]),
    "by hand: a photo as a line": (lambda: of("D:\\p\\1.jpg > D:\\o", "D:\\p\\2.jpg > D:\\o", **hand).off("D:\\p\\1.jpg > D:\\o"), ["D:\\p\\1.jpg > D:\\o", "D:\\p\\2.jpg > D:\\o"], ["off", "on"]),
    # whose list it is changes, or can't be told (the steps file is broken)
    "a program's, now by hand": (lambda: of("a/" + J, "b/" + J).off("a").by_hand(), ["a/" + ONE, "a/" + A, "b/" + J], ["off", "off", "on"]),
    "that one on": (lambda: of("a/" + J, "b/" + J).off("a").by_hand().list("a/" + ONE, "a/" + A, "b/" + J).on("a/" + A), ["a/" + ONE, "a/" + A, "b/" + J], ["on", "on", "on"]),
    "by hand, now a program's": (lambda: of("a/" + J, "a/" + A, "b/" + J, **hand).off("a/" + J).by_program(), ["a/" + J, "a/" + A, "b/" + J], ["off", "off", "on"]),
}


@pytest.mark.parametrize("name", TABLE)
def test_the_table_of_the_rule(name):
    make, some, want = TABLE[name]
    ev = make().list(*some)
    assert list(ev.says.values()) == want
    before = copy.deepcopy(ev.e)
    ev.list(*some)                                                                        # read again: the same, however often
    assert list(ev.says.values()) == want and ev.e == before
    for cut in ((), some[:1]):
        ev.list(*cut, begin=False).list(*some)
        assert list(ev.says.values()) == want


def test_what_is_said_of_one_that_is_off():
    ev = of("a/" + J, "b/" + J).off("a")
    assert ev.was == {"a/" + J: {}}
    ev.moved(Y5 + "\\a", Y5 + "\\z").list("z/" + J).moved(Y5 + "\\z", Y5 + "\\y").list("y/" + J)
    assert ev.was == {"y/" + J: {"was": ex("a")}}                                          # the name it was switched off under
    assert ev.moved(Y5 + "\\y", Y5 + "\\a").list("a/" + J).was == {"a/" + J: {}}
    ev = of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").list("D:\\p\\a\\x")
    assert ev.was == {"D:\\p\\a\\x": {"with": "D:\\p\\a"}}


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_a_real_junction_is_the_same_folder_and_another_one_is_not(tmp_path):
    import _winapi
    for n in "ab":
        (tmp_path / "p" / n).mkdir(parents=True)
    _winapi.CreateJunction(str(tmp_path / "p"), str(tmp_path / "link"))
    a, b = str(tmp_path / "p" / "a"), str(tmp_path / "link" / "a")
    assert switches._one(a, b) and switches.number(a) == switches.number(b) and not switches._one(a, str(tmp_path / "link" / "b"))


@pytest.mark.parametrize("one", [True, False])
def test_the_same_folder_written_in_another_way(monkeypatch, one):
    """A junction, or a letter for a folder: another path, the same number. Where it is
    another folder with that number (a cloned disk), nobody has switched it off."""
    monkeypatch.setattr(switches, "_one", lambda a, b: one)
    ev = of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a")
    for n in "ab":
        ev.disk[f"t:\\link\\{n}"] = ev.number(f"D:\\p\\{n}")
    ev.list("T:\\link\\a", "T:\\link\\b")
    assert ev.says == {"T:\\link\\a": "off" if one else "new", "T:\\link\\b": "new"}


def test_a_copied_library_says_where_it_was():
    ev = of("D:\\p\\a", "D:\\p\\b").off("D:\\p\\a").list("X:\\p\\a", "X:\\p\\b")
    assert ev.was == {"X:\\p\\a": {"was": "D:\\p\\a"}} and set(ev.e["off"]) == {"d:\\p\\a", "x:\\p\\a"}      # the old one is kept as well, while it is there
    ev = of("W:\\p\\a", "W:\\p\\b").off("W:\\p\\a").list("X:\\p\\a", "X:\\p\\b")
    assert set(ev.e["off"]) == {"x:\\p\\a"}


def test_where_there_is_no_switch_but_the_presets():
    assert of("a/" + J, "a/" + A).alone == ["a/" + J, "a/" + A]                            # it holds all that the list names
    assert of("a/" + J, "b/" + J).alone == []
    assert of("a/" + J, "b/" + J).list("a/" + J).alone == []                               # it did name another one
    assert of("a/" + J).off().list("a/" + J, "b/" + J).alone == []
    assert of("D:\\in\\1 > D:\\out", "D:\\in\\2 > D:\\out").alone == ["D:\\in\\1 > D:\\out", "D:\\in\\2 > D:\\out"]                        # the top of a drive
    assert of("D:\\w\\1 > D:\\w\\out", "D:\\w\\2 > D:\\w\\out").alone == ["D:\\w\\1 > D:\\w\\out", "D:\\w\\2 > D:\\w\\out"]
    assert of("D:\\in\\1 > E:\\1", "D:\\in\\2 > E:\\2").alone == ["D:\\in\\1 > E:\\1", "D:\\in\\2 > E:\\2"]                                # two drives
    assert of("\\\\nas\\f\\1 > \\\\nas\\f\\o", "\\\\nas\\f\\2").alone == ["\\\\nas\\f\\1 > \\\\nas\\f\\o"]
    assert of("D:\\w\\1", "D:\\w\\2", "D:\\w\\3 > D:\\w\\1\\o").alone == ["D:\\w\\3 > D:\\w\\1\\o"]
    assert of("D:\\w\\1 > D:\\w\\out", Y5, **hand).alone == []


def test_what_is_gone_while_something_new_came():
    ev = of("Z:\\p\\a", "Z:\\p\\b").off("Z:\\p\\a")
    assert switches.lost(ev.e) == [] == switches.lost(ev.list("Z:\\p\\b").e)                 # it left the list, and is there
    assert switches.lost(ev.gone("Z:\\p\\a").list("Z:\\p\\b").e) == ["Z:\\p\\a"]
    for x in ev.e["off"].values():
        x["gone"] = "said"                                                                 # (Switches.know: a run has named it)
    assert switches.lost(ev.list("Z:\\p\\b", "Z:\\p\\c").e) == []
    ev.there("Z:\\p\\a").list("Z:\\p\\b")
    assert switches.lost(ev.gone("Z:\\p\\a").list("Z:\\p\\b").e) == ["Z:\\p\\a"]                # it was there again since
    assert switches.lost(of("W:\\p\\a", "W:\\p\\b").off("W:\\p\\a").list("W:\\p\\b").e) == []    # nobody can tell


def test_the_number_of_a_folder(tmp_path):
    a, b = tmp_path / "a", tmp_path / "x"
    a.mkdir()
    b.mkdir()
    n = switches.number(str(a))
    assert ":" in n and n != switches.number(str(b))
    a.rename(b / "c")
    assert switches.number(str(b / "c")) == n and switches.number(str(a)) is None
    away = next(f"{c}:\\" for c in "QRSTUVWXYZ" if not os.path.exists(f"{c}:\\"))
    assert switches.number(away + "a") == switches.number("") == switches.number("no such folder") == switches.number("\0") == ""


@pytest.mark.parametrize("kind,fs,want", [(3, "NTFS", True), (2, "exFAT", False), (4, "NTFS", False), (3, "ReFS", True)])
def test_only_some_numbers_last(monkeypatch, tmp_path, kind, fs, want):
    class K:
        def GetDriveTypeW(self, d):
            return kind

        def GetVolumeInformationW(self, d, a, b, c, e, f, name, n):
            name.value = fs
            return 1
    monkeypatch.setattr(switches.ctypes, "windll", type("W", (), {"kernel32": K()})())
    assert (switches.number(str(tmp_path)) != "?") is want


def test_what_is_kept_and_not_in_the_list():
    ev = of("a/" + J, "b/" + J).off("a")
    left = lambda: [x["src"] for x in switches.kept(ev.e, ev.now, ev.written)]
    assert left() == [] and ev.list("b/" + J) and left() == [ex("a")]
    assert ev.list("a/" + ONE) and left() == [] and ev.off().list("b/" + J) and left() == []


def test_a_first_list_that_is_cut_or_empty_makes_nothing_new():
    ev = Lists()
    assert ev.e["known"] is None and ev.list("a/" + J, begin=False).e["known"] is None
    assert list(ev.list("a/" + J, "b/" + J).says.values()) == ["on", "on"]


@pytest.mark.parametrize("written", [True, False], ids=["his program", "by hand"])
def test_many_lines_are_quick(written):
    many = [f"D:\\{y}\\ev{n}\\{k}.jpg > D:\\{y}\\ev{n}\\out" for y in range(2000, 2010) for n in range(30) for k in range(17)]
    ev = Lists(*many, written=written)
    ev.off(*many[::170])
    rows = ev.now
    t = time.perf_counter()
    switches.learn(ev.e, rows, True, written, ev.number)
    got = switches.judge(ev.e, rows, written)
    switches.fresh(ev.e, rows, written)
    assert time.perf_counter() - t < 1 and len(got) == (30 * 17 if written else 30)


# --- made-up events --------------------------------------------------------------------------------------------------

def his_lines(photos):
    """The lines his program writes for one event. photos: {name: {top folder: its folder in it}}, without those that have a TIFF."""
    files = {}
    for n, tops in photos.items():
        for top, sub in tops.items():
            files.setdefault((top, sub), set()).add(n)
    chosen = {}
    for n, tops in photos.items():
        if tops:
            top = A if A in tops else J
            chosen.setdefault((top, tops[top]), set()).add(n)
    out = {}
    for (top, sub), some in chosen.items():
        name = top + ("\\" + sub if sub else "")
        below = {(t, s, n) for (t, s), ns in files.items() if t == top and (s == sub or not sub) for n in ns}
        if below == {(top, sub, n) for n in some}:
            out[name] = set(some)
        else:
            out.update({f"{name}\\{n}.jpg": {n} for n in some})
    return dict(sorted(out.items()))


@pytest.mark.parametrize("seed", range(4))
def test_no_event_that_was_switched_off_ever_runs_by_itself(seed):
    """Thousands of steps: photos come, go and change their folders, events get other names, lists are cut."""
    g, runs = random.Random(seed), [0, 0]
    for _ in range(150):
        photos, name, off = {e: {str(n): {J: ""} for n in range(3)} for e in range(3)}, {e: f"ev{e}" for e in range(3)}, set()
        lines_ = lambda: [f"{name[e]}/{x}" for e in photos for x in his_lines(photos[e])]
        ev = of(*lines_())
        for step in range(12):
            e, what = g.randrange(3), g.random()
            if what < 0.3 and any(n.startswith(name[e] + "/") for n in ev.names.values()):
                ev.turn(e in off, name[e])
                off ^= {e}
            elif what < 0.45:
                to = f"ev{e}_{step}"
                ev.moved(f"{Y5}\\{name[e]}", f"{Y5}\\{to}")
                name[e] = to
            else:
                photos[e][g.choice("0123")] = g.choice([{}, {J: ""}, {J: "x"}, {A: ""}, {J: "", A: ""}, {J: "x", A: ""}])
            now = lines_()
            if g.random() < 0.2:
                ev.list(*now[:g.randrange(3)], begin=False)
            if g.random() < 0.7:
                for n, s in ev.list(*now).says.items():
                    is_off = next(e for e in name if name[e] == n.split("/")[0]) in off
                    runs[is_off] += 1
                    assert (s == "off") is is_off, (step, n, off, name)
    assert min(runs) > 1000, runs


# --- in the window, on the stand-in for the wizard ---------------------------------------------------------------------

def names(some):
    return [Path(s if isinstance(s, str) else s[1]).name for s in some]


def folders(play, *some):                                                                # noqa: F811
    for n in some:
        (play.lib / n).mkdir(parents=True, exist_ok=True)


def test_his_program_writes_the_line_in_another_way(listed, play):                       # noqa: F811
    switch(listed, "JPEG", "b")
    folders(play, "b/one", "b/two")
    play.next = ["a", "b\\one", "b\\two", "c"]
    r = press(listed, ["JPEG"])
    assert play.started == ["JPEG rows 1,4"] and r["word"] == "some" and r["came"] == [] and names(r["off"][0]["src"]) == ["one", "two"]
    assert off_now(listed, "JPEG") == ["one", "two"] and fresh_now(listed, "JPEG") == [] == by(listed, "JPEG")["kept"]
    play.next = ["a", "b", "c"]
    r = press(listed, ["JPEG"])
    assert play.started[1:] == ["JPEG rows 1,3"] and names(r["off"][0]["src"]) == ["b"] and off_now(listed, "JPEG") == ["b"]
    switch(listed, "JPEG", "b", on=True)
    play.next = ["a", "b\\one", "b\\two", "c"]
    look(listed, ["JPEG"])                                                               # (it was off at the last one)
    r = press(listed, ["JPEG"])
    assert play.started[3:] == ["JPEG"] and r["word"] == "good" and off_now(listed, "JPEG") == [] and by(listed, "JPEG")["kept"] == []


def test_a_folder_that_is_off_gets_another_name(two, play, lib):                         # noqa: F811
    """By hand: the list is written anew with it. Read again, it is still off, and says what it was."""
    switch(two, "MASTERS", "2025")
    (play.lib / "2025").rename(play.lib / "2025 Harbour")
    lib("2024", "2025 Harbour", "2026", presets=["MASTERS"])
    assert two.today.settle() and off_now(two) == ["2025 Harbour"] and fresh_now(two) == [] and by(two)["kept"] == [] and by(two)["lost"] is None
    assert [x["was"] for x in by(two)["units"].values()] == [str(play.lib / "2025")]
    play.begin()
    look(two, ["MASTERS"])
    r = press(two, ["MASTERS"])
    assert play.started == ["MASTERS dry rows 1,3", "MASTERS rows 1,3"] and r["word"] == "some" and r["lost"] == [] == r["came"]
    assert r["off"][0]["because"] == [[str(play.lib / "2025 Harbour"), {"was": str(play.lib / "2025")}]]
    b = again(play)                                                                      # and in the next window
    try:
        assert off_now(b) == ["2025 Harbour"]
    finally:
        b.close()


def test_it_had_another_name_already_when_it_was_switched_off(listed, play):             # noqa: F811
    """The page still shows the list as it was read."""
    (play.lib / "b").rename(play.lib / "z")
    (play.lib / "b").mkdir()                                                             # and another one has its old name
    switch(listed, "JPEG", "b")
    play.next = ["a", "b", "z"]
    r = press(listed, ["JPEG"])
    assert play.started == ["JPEG rows 1,2"] and names(r["off"][0]["src"]) == ["z"] and r["lost"] == []


def test_his_programs_event_gets_another_name_in_the_moment_of_the_press(listed, play):  # noqa: F811
    switch(listed, "JPEG", "b")
    (play.lib / "b").rename(play.lib / "z")
    play.next = ["a", "c", "z"]
    r = press(listed, ["JPEG"])
    assert play.started == ["JPEG rows 1,2"] and r["came"] == [] and names(r["off"][0]["src"]) == ["z"] and r["off"][0]["because"][0][1] == {"was": str(play.lib / "b")}


@pytest.mark.parametrize("number", ["?", "another"])
def test_no_number_and_no_tick(listed, play, monkeypatch, number):                       # noqa: F811
    """On the network, or copied and then deleted: nobody can tell whether the new one is the one that was off."""
    if number == "?":
        there = switches.number
        monkeypatch.setattr(switches, "number", lambda p: "?" if there(p) else there(p))
    switch(listed, "JPEG", "b")
    (play.lib / "b").rmdir()
    play.next = ["a", "c"]
    assert press(listed, ["JPEG"])["lost"] == []                                         # nothing came yet
    play.next = ["a", "c", "z"]
    r = press(listed, ["JPEG"])
    lost = {"name": "JPEG", "gone": [str(play.lib / "b")], "new": [str(play.lib / "z")]}
    assert r["word"] == "some" and r["lost"] == [lost] and r["steps"][0]["result"]["lost"] and not listed.today.public()["results"]["JPEG"]["whole"]
    r = press(listed, ["JPEG"])                                                          # said once
    assert r["word"] == "good" and r["lost"] == [] and off_now(listed, "JPEG") == []
    play.next = ["a", "c", "y", "z"]                                                     # also when another one comes
    r = press(listed, ["JPEG"])
    assert r["word"] == "good" and r["lost"] == [] and names(r["came"][0]["src"]) == ["y"]
    play.next = ["a", "b", "c", "z"]                                                     # and off all the same
    assert press(listed, ["JPEG"])["word"] == "some" and off_now(listed, "JPEG") == ["b"]


def test_it_is_said_before_the_run_where_it_is_known(two, play, lib):                     # noqa: F811
    switch(two, "MASTERS", "2025")
    (play.lib / "2025").rmdir()
    lib("2024", "2026", "2027", presets=["MASTERS"])
    two.today.settle()
    assert by(two)["lost"] == [[str(play.lib / "2025")], [str(play.lib / "2027")]]


def test_an_event_has_one_switch_whatever_its_lines(listed, play):                        # noqa: F811
    """And one folder for all that a stranger's program lists has none."""
    rows = [{"src": str(play.lib / n), "dst": str(play.lib / d), "mode": 2, "marker": "", "from": "", "to": ""} for n, d in (("a\\in", "a\\out"), ("a\\1.jpg", "a\\out"), ("b\\in", "b\\out"))]
    p = listed.today.by_name("JPEG")
    listed.today.presets = [{**p, "rows": rows} if x is p else x for x in listed.today.presets]
    a = os.path.normcase(play.lib / "a")
    x = by(listed, "JPEG")
    assert [y.get("unit") for y in x["lines"]] == [a, a, os.path.normcase(play.lib / "b")] and x["units"][a] == {"src": str(play.lib / "a")} and not x["fixed"]
    for no in ([listed.today.keys_of(listed.today.by_name("JPEG"))[1]], ["d:\\nowhere"]):
        with pytest.raises(server.Problem) as e:                                         # no line of it alone
            listed.call("lines", {"set": [{"name": "JPEG", "keys": no, "on": False}]})
        assert e.value.key == "sw.gone"
    listed.call("lines", {"set": [{"name": "JPEG", "keys": [a], "on": False}]})
    x = by(listed, "JPEG")
    assert [bool(y.get("off")) for y in x["lines"]] == [True, True, False] and x["off"] == 1
    listed.call("lines", {"do": "all_on"})
    listed.today.presets = [{**y, "rows": [{**r, "dst": str(play.lib / "all")} for r in rows]} if y["name"] == "JPEG" else y for y in listed.today.presets]
    switches.file().unlink()
    x = by(listed, "JPEG")
    assert x["fixed"] and len(x["units"]) == 3 and all(y["fixed"] for y in x["units"].values())      # every line for itself, without a switch
    with pytest.raises(server.Problem):
        listed.call("lines", {"set": [{"name": "JPEG", "keys": [os.path.normcase(play.lib)], "on": False}]})
    listed.call("lines", {"set": [{"name": "JPEG", "keys": None, "on": False}]})
    assert by(listed, "JPEG")["all_off"]


def test_folders_are_counted_as_events_everywhere(listed, play, monkeypatch):             # noqa: F811
    """Three photos of one event and one of another: two folders, in what was
    not gone through, in History, and in the notes for another window."""
    rows = [{"src": str(play.lib / n), "dst": str(play.lib / n[0] / "_EXPORT" / "out"), "mode": 2, "marker": "_EXPORT", "from": "", "to": ""}
            for n in ("a\\_EXPORT\\1.jpg", "a\\_EXPORT\\2.jpg", "a\\_EXPORT\\3.jpg", "b\\_EXPORT\\1.jpg")]
    for r in rows:
        Path(r["src"]).parent.mkdir(parents=True, exist_ok=True)
        Path(r["src"]).write_bytes(b"x")
    read = listed.today.read

    def with_photos(folder=None):
        read(folder)
        listed.today.presets = [{**p, "rows": rows, "whole": [[r["src"], r["dst"], 2, {}] for r in rows]} if p["name"] == "JPEG" else p for p in listed.today.presets]
    listed.today.read = with_photos
    listed.today.read()
    src, notes = [r["src"] for r in rows], []
    monkeypatch.setattr(routine, "write_notes", lambda d, real=routine.write_notes: (notes.append(d), real(d)))
    play.play(JPEG={"say": [f"[{i}/4] 2 | {s} \u2192 x" for i, s in enumerate(src, 1)], "rows": [GOOD, ["killed"], ["killed"], ["killed"]], "src": src, "exit": 1})
    look(listed, ["JPEG"])
    x = listed.today.public()["results"]["JPEG"]
    assert x["say"] == "part" and [(Path(y["src"]).name, y["state"]) for y in x["left_out"]] == [("a", "killed"), ("b", "killed")]
    assert [Path(y["src"]).name for y in listed.today.public()["routine"]["steps"][0]["result"]["left_out"]] == ["a", "b"]
    assert [Path(y["src"]).name for y in next(r for r in memory.public()["runs"] if r["task"] == "JPEG")["left_out"]] == ["a", "b"]
    at = [(d["now"]["row"], d["now"]["rows"]) for d in notes if d["now"] and d["now"]["name"] == "JPEG"]
    assert at and at[-1] == (2, 2) and {n for _, n in at} == {2}, at


def test_nothing_is_written_down_while_the_steps_file_is_broken(listed, play):            # noqa: F811
    """Then nobody knows which list a program writes, and a line would be taken for one that was seen as on."""
    switch(listed, "JPEG", "b")
    f = play.folder / "today_steps.json"
    before, steps = kept(), f.read_text("utf-8")
    folders(play, "b/one")
    play.src["JPEG"] = [str(play.lib / n) for n in ("a", "b", "b\\one", "c")]
    (play.folder / "m.csv").write_text("x\n", "utf-8")
    f.write_text("{", "utf-8")
    listed.today.read()
    assert listed.today.steps_problem and listed.today.settle() is False and kept() == before
    f.write_text(steps, "utf-8")
    listed.today.read()
    assert off_now(listed, "JPEG") == ["b", "one"]


@pytest.mark.parametrize("how", ["error", "nothing"])
def test_his_program_did_not_come_to_its_end(listed, play, how):                         # noqa: F811
    """The list on the disk is a part of it. Read again, that makes nothing on, nothing known and nothing new."""
    switch(listed, "JPEG", "b")
    before = kept()["folders"][os.path.normcase(listed.today.folder)]["JPEG"]
    play.next = [] if how == "nothing" else ["a"]
    play.play(first=10 if how == "nothing" else 1)
    r = press(listed, ["JPEG"])
    assert play.started == [] and says(r) == ["nothing" if how == "nothing" else "first_failed"]
    for text in ("x\n", "x"):
        (play.folder / "m.csv").write_text(text, "utf-8")
        listed.today.read()
        listed.today.settle()
        now = kept()["folders"][os.path.normcase(listed.today.folder)]["JPEG"]
        assert set(now["off"]) == set(before["off"]) and now["known"] == before["known"]
        assert [Path(x["src"]).name for x in by(listed, "JPEG")["kept"]] == ["b"]
    play.play(JPEG={"rows": [NONE] * 3})
    play.next = ["a", "b", "c"]
    r = press(listed, ["JPEG"])
    assert play.started == ["JPEG rows 1,3"] and r["came"] == [] and off_now(listed, "JPEG") == ["b"] and fresh_now(listed, "JPEG") == []


def test_a_list_of_his_program_that_ends_in_half_a_line(listed, play):          # noqa: F811
    """Half a path is another folder, perhaps one around everything: it takes nothing with it."""
    switch(listed, "JPEG", "b")
    before = kept()
    play.src["JPEG"] = [str(play.lib)]                                                   # what is left of ...\\lib\\b
    listed.today.read()
    listed.today.settle()
    assert kept() == before and off_now(listed, "JPEG") == ["lib"]


def test_what_his_program_wrote_before_this_window_is_not_taken_for_whole(app, play, lib):              # noqa: F811
    """Nobody saw that program end. Its list makes nothing known, and so nothing new later; the first whole one does."""
    from test_gui_switches import WRITES
    (play.folder / "list_them.py").write_text(WRITES, "utf-8")
    play.steps([{"preset": "MASTERS"}, {"preset": "JPEG", "first": {"program": "list_them.py", "word": "jpeg", "nothing": 10}}])
    (play.folder / "m.csv").write_text("x\n", "utf-8")
    lib("2024", presets=["MASTERS"])
    lib("a", "c", presets=["JPEG"])
    allow(app)
    until(lambda: not app.today.reading)
    entry = lambda: (kept() if switches.file().exists() else {"folders": {}})["folders"].get(os.path.normcase(app.today.folder), {})
    app.today.settle()
    assert "JPEG" not in entry() and entry()["MASTERS"]["known"]
    switch(app, "JPEG", "a")
    assert entry()["JPEG"]["known"] is None and fresh_now(app, "JPEG") == []
    lib("a", "b", "c", presets=["JPEG"])
    app.today.settle()
    assert entry()["JPEG"]["known"] is None and fresh_now(app, "JPEG") == []
    play.play(JPEG={"rows": [NONE] * 3})
    look(app, ["JPEG"])
    assert len(entry()["JPEG"]["known"]) == 3 and off_now(app, "JPEG") == ["a"]


def test_the_number_the_wizard_says_holds(tmp_path, monkeypatch):
    """Also when the script then names its folder in a way that is not found, or is another line's."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    rows = [{"src": s, "dst": "", "mode": 7} for s in ("D:\\a", "D:\\b", "D:\\c")]
    s = routine.Step(str(tmp_path), {"name": "A", "rows": rows, "list": {}}, lambda s: 0, False, run=[1, 3])
    log = "  10:00:00 | INFO | "
    for text in ("D:\\b", "D:\\nowhere", "D:\\c"):
        for x in ("[1/2] row 1 | 7 | " + text, log + "Input: " + text, log + "Files found: 2"):
            s._news(x)
        assert s.line == 1 and s.state == "running" and not s.astray, text
    s._news("[2/2] row 2 | 7 | D:\\c")
    assert s.astray == "D:\\b" and s.state == "stopping"
    s.stop_.close()


def test_what_follows_must_be_written_down(listed, play, monkeypatch):                   # noqa: F811
    """The disk is full: what is off has another name now, and would be on the next time."""
    switch(listed, "JPEG", "b")
    (play.lib / "b").rename(play.lib / "z")
    play.next = ["a", "z"]
    monkeypatch.setattr(switches, "_write", lambda *a: (_ for _ in ()).throw(OSError(28, "full")))
    r = press(listed, ["JPEG"])
    assert r["over"] == {"key": "over.not_noted", "step": "JPEG"} and play.started == []


def test_nothing_of_a_failed_write_is_left(two, play, monkeypatch):                      # noqa: F811
    def full(d, t, **k):
        t.write("{ half")
        raise OSError(28, "full")
    with monkeypatch.context() as m:                                                     # (undo() would take the test's own data folder away, too)
        m.setattr(switches.json, "dump", full)
        with pytest.raises(server.Problem) as e:
            switch(two, "MASTERS", "2025")
    assert e.value.key == "sw.not_written" and switches.file().parent.is_relative_to(play.folder.parent)
    assert not list(switches.file().parent.glob("*.new"))


@pytest.mark.parametrize("all_on", [False, True])
def test_the_file_of_switches_is_gone(two, play, all_on):                                # noqa: F811
    """The counts know that something was off: nothing is on without a word."""
    switch(two, "MASTERS", "2025")
    if all_on:
        two.call("lines", {"do": "all_on"})
    switches.file().unlink()
    b = again(play)
    try:
        s = b.today.public()
        assert s["switches"]["problem"] is not all_on
        r = press(b, ["MASTERS"])
        if all_on:
            assert r["word"] == "good"
            return
        assert r["over"]["key"] == "over.lines_unread" and play.started == []
        with pytest.raises(server.Problem) as e:
            switch(b, "MASTERS", "2025")
        assert e.value.key == "sw.unread" and not switches.file().exists()
        b.call("lines", {"do": "reset"})
        assert not b.today.public()["switches"]["problem"] and press(b, ["MASTERS"])["word"] == "good"
    finally:
        b.close()


@pytest.mark.parametrize("was_off", [True, False])
def test_the_counts_are_gone_with_it(two, play, was_off):                                # noqa: F811
    """Then nobody knows whether something was off: it is asked, and stays asked until it is answered."""
    from gui import today
    if was_off:
        switch(two, "MASTERS", "2025")
    two.close()
    for f in (switches.file(), today.counts_file()):
        f.unlink()
    for _ in range(2):
        b = again(play)
        try:
            assert b.today.public()["switches"]["problem"]
            look(b, ["MASTERS"])                                                         # (this writes new counts)
            assert press(b, ["MASTERS"])["over"]["key"] == "over.lines_unread"
        finally:
            b.close()
    b = again(play)
    try:
        b.call("lines", {"do": "reset"})
        assert not b.today.public()["switches"]["problem"] and press(b, ["MASTERS"])["word"] == "good"
    finally:
        b.close()


def test_a_line_that_is_kept_can_be_switched_on(two, play, lib):                         # noqa: F811
    switch(two, "MASTERS", "2025")
    lib("2024", "2026")
    two.today.settle()
    k, = by(two)["kept"]
    assert Path(k["src"]).name == "2025" and by(two)["off"] == 0
    with pytest.raises(server.Problem):                                                  # it can't be switched off a second time
        two.call("lines", {"set": [{"name": "MASTERS", "keys": [k["key"]], "on": False}]})
    two.call("lines", {"set": [{"name": "MASTERS", "keys": [k["key"]], "on": True}]})
    lib("2024", "2025", "2026")
    assert by(two)["kept"] == [] and off_now(two) == []


def test_older_scripts_and_a_line_that_is_kept(two, play, lib):                          # noqa: F811
    """They could run it if it came back in that instant: refused, and the page says how to go on."""
    switch(two, "MASTERS", "2025")
    lib("2024", "2026")
    play.play(MASTERS={"rows": [NONE] * 2}, SRGB={"rows": [NONE] * 2})
    look(two, ["MASTERS", "SRGB"])
    play.can = False
    two.today.read()
    play.begin()
    assert press(two, ["MASTERS"])["over"]["key"] == "over.no_rows" and play.started == []
    two.call("lines", {"do": "all_on"})
    assert press(two, ["MASTERS"])["word"] == "good"


def test_another_window_reads_the_lists_while_a_run_goes_on(listed, play):               # noqa: F811
    """It writes nothing down then: the run would take that for somebody's click."""
    switch(listed, "JPEG", "b")
    folders(play, "b/one")
    play.play(MASTERS={"wait": 2, "rows": [GOOD]}, JPEG={"rows": [NONE] * 3})
    b = again(play)
    try:
        press(listed, wait=False)
        until(lambda: play.listening)
        before = kept()
        play.src["JPEG"] = [str(play.lib / "b" / "one")]
        (play.folder / "m.csv").write_text("x\n", "utf-8")
        b.today.read()
        assert b.today.settle() is False and kept() == before
        play.src["JPEG"] = [str(play.lib / n) for n in "abc"]
        until(lambda: not listed.today.busy)
        assert says(listed.today.public()["routine"])[1] == "good" or listed.today.public()["routine"]["steps"][1]["result"]["off"] == 1
    finally:
        b.close()


def test_a_step_that_never_began_and_a_line_that_is_off(two, play):                      # noqa: F811
    switch(two, "SRGB", "2025")
    play.play(MASTERS={"rows": [["killed"]] * 3, "exit": 130}, SRGB={"rows": [NONE] * 3})
    r = press(two)
    assert r["steps"][1]["result"] is None and words(two, "SRGB", "now") == ["notbegun", "off", "notbegun"]


# --- taken back --------------------------------------------------------------------------------------------------------

def undo(a):
    return a.today.public()["switches"]["undo"]


def back(a, u):
    return a.call("lines", {"do": "undo", "id": u["id"]})


@pytest.mark.parametrize("what", ["go", "only", "all_on"])
def test_the_last_switch_can_be_taken_back(two, play, what):                             # noqa: F811
    switch(two, "MASTERS", "2025")
    switch(two, "SRGB")
    assert undo(two) is None                                                             # a single switch is its own way back
    before = kept()
    if what == "all_on":
        two.call("lines", {"do": "all_on"})
    else:
        two.call("lines", {"undo": what, "set": [{"name": "MASTERS", "keys": [key_of(two, "MASTERS", "2025")], "on": True}, {"name": "SRGB", "keys": [key_of(two, "SRGB", "2024")], "on": True}]})
    assert undo(two)["what"] == what and off_now(two) == []
    back(two, undo(two))
    assert kept() == before and undo(two) is None and off_now(two) == ["2025"] and by(two, "SRGB")["all_off"]


@pytest.mark.parametrize("how", ["a run", "a switch", "another window", "another one", "nothing to take back"])
def test_it_can_not_after_a_change_or_a_run(two, play, how):                             # noqa: F811
    switch(two, "MASTERS", "2025")
    two.call("lines", {"do": "all_on"})
    u = undo(two)
    if how == "a run":
        press(two, ["MASTERS"])
    if how == "a switch":
        switch(two, "MASTERS", "2024")
    if how == "another window":
        b = again(play)
        switch(b, "MASTERS", "2026")
        b.close()
    if how == "another one":
        u = {"id": 5}
    if how == "nothing to take back":
        back(two, u)
    assert how == "another window" or how == "another one" or undo(two) is None
    before = kept()
    with pytest.raises(server.Problem) as e:
        back(two, u)
    assert e.value.key == "sw.no_undo" and kept() == before


# --- which reads what another makes: folders inside and around each other -------------------------------------------------

SEVEN = {"mode": 7, "dst": "", "marker": "_EXPORT"}
MASTER, COPY = {**SEVEN, "from": "TIFF16", "to": "16B_JXL"}, {**SEVEN, "from": "16B_JXL", "to": "sRGB"}
Y = "D:\\2025"


@pytest.mark.parametrize("q,r,want", [
    ({**MASTER, "src": Y}, {**COPY, "src": Y.lower() + "\\"}, True),
    ({**MASTER, "src": Y + "\\ev"}, {**COPY, "src": Y}, True),
    ({**MASTER, "src": "D:\\"}, {**COPY, "src": Y}, None),
    ({**MASTER, "src": Y + "0"}, {**COPY, "src": Y}, False),
    ({**MASTER, "src": Y, "marker": "_OUT"}, {**COPY, "src": Y}, False),
    ({**MASTER, "src": Y, "to": "16B"}, {**COPY, "src": Y}, False),
    ({**MASTER, "src": Y}, {"src": Y + "\\ev\\_EXPORT\\16B_JXL\\a.jxl", "dst": "E:\\o", "mode": 2}, None),
    ({**MASTER, "src": Y}, {"src": Y + "\\ev\\_EXPORT\\JXL_jpeg", "dst": "E:\\o", "mode": 2}, False),
    ({**MASTER, "src": Y + "\\ev"}, {"src": Y, "dst": "E:\\o", "mode": 2}, True),
    ({"src": "E:\\x", "dst": Y + "\\ev\\_EXPORT\\16B_JXL", "mode": 2}, {**COPY, "src": Y}, True),
    ({"src": "E:\\x", "dst": Y + "\\ev\\_EXPORT\\JXL_jpeg", "mode": 2}, {**COPY, "src": Y}, False),
    ({"src": "E:\\x", "dst": "E:\\o", "mode": 2}, {"src": "E:\\o\\sub", "dst": "F:\\", "mode": 2}, None),
    ({"src": "E:\\x", "dst": "E:\\o\\sub", "mode": 2}, {"src": "E:\\o", "dst": "F:\\", "mode": 2}, True)])
def test_what_one_line_makes_goes_into_another(q, r, want):
    assert lines.feeds_into(q, r) is want and lines.feeds([q], [r]) == ({} if want is False else {0: [0]})


def presets_of(**some):
    return [{"name": n, "why": [], "origin": o, "dest": d, "rows": rows} for n, (o, d, rows) in some.items()]


def test_which_preset_reads_which():
    two_ = ("jxl", "jxl", [{**COPY, "src": Y}])
    chain = lambda **k: lines.chain(presets_of(**k))
    assert chain(S=two_, M=("tiff", "jxl", [{**MASTER, "src": Y + "\\a"}, {**MASTER, "src": Y + "\\b"}])) == {"S": ["M"], "M": []}
    assert chain(S=two_, M=("tiff", "jxl", [{**MASTER, "src": "D:\\"}])) == {"S": ["M"], "M": []}
    assert chain(S=two_, M=("tiff", "tiff", [{**MASTER, "src": Y}])) == {"S": [], "M": []}                     # TIFFs are nothing for S
    both = lambda x: ("jxl", "jxl", [{"src": "E:\\o", "dst": "E:\\o\\" + x, "mode": 2}])
    assert chain(A=both("a"), B=both("b")) == {"A": ["B"], "B": ["A"]}
    loose = chain(A=("jxl", "jxl", [{"src": "E:\\o\\1", "dst": "E:\\p", "mode": 2}]), B=("jxl", "jxl", [{"src": "E:\\p\\2", "dst": "E:\\o\\1", "mode": 2}]))
    assert loose == {"A": ["B"], "B": []}                                                                       # only what is certain, where each could read the other


@pytest.mark.parametrize("shape", ["events and years", "library and years"])
def test_no_tick_beside_a_feeder_that_has_other_folders(two, play, lib, shape):          # noqa: F811
    folders(play, "2025/ev1", "2025/ev2")
    lib(*(["2024", "2025\\ev1", "2025\\ev2"] if shape == "events and years" else ["."]), presets=["MASTERS"])
    lib("2024", "2025", presets=["SRGB"])
    n = len(play.src["MASTERS"])
    play.play(MASTERS={"rows": [NONE] * n, "src": play.src["MASTERS"]}, SRGB={"rows": [NONE] * 2, "src": play.src["SRGB"]})
    look(two, ["MASTERS", "SRGB"])
    assert press(two, ["SRGB"])["word"] == "good" and two.today.public()["gaps"] == []
    switch(two, "MASTERS", "ev1" if n > 1 else "lib")
    r = press(two, ["SRGB"])
    assert r["word"] == "some" and r["warns"][0]["names"] == ["SRGB"] and not two.today.public()["results"]["SRGB"]["whole"]
    assert [bool(x.get("dry")) for x in by(two, "SRGB")["lines"]] == ([False, True] if n > 1 else [True, True])


def test_a_folder_that_only_one_list_has_in_any_way(two, play, lib):                      # noqa: F811
    folders(play, "2025/ev1")
    lib("2024", "2025\\ev1", "2027", presets=["MASTERS"])
    lib("2024", "2025", presets=["SRGB"])
    assert [(g["from"], g["to"], g["names"]) for g in two.today.public()["gaps"]] == [("MASTERS", "SRGB", ["2027"])]


# --- through the real wizard, with a program that chooses as his does ----------------------------------------------------------

CHOOSES = r'''
import collections, csv, os, sys, time
LIB, HERE = %r, os.path.dirname(os.path.abspath(__file__))
stem = lambda f: os.path.splitext(f)[0]
key = lambda f: stem(f).split("_")[0]

def below(d):
    for r, _, fs in os.walk(d):
        for f in sorted(fs):
            yield os.path.relpath(r, d).replace(".", "", 1) if os.path.relpath(r, d) == "." else os.path.relpath(r, d), f

def rows_for(sources, end):                          # the whole folder when all in it was chosen, else each photo
    groups = collections.defaultdict(list)
    for d, f, o in sources:
        groups[d, o].append(f)
    for (d, o), names in sorted(groups.items()):
        if {(r, f) for r, f in below(d) if f.endswith(end)} == {("", f) for f in names}:
            yield d, o
        else:
            for f in sorted(names):
                yield os.path.join(d, f), o

word, rows = sys.argv[1], []
for r, ds, _ in os.walk(LIB):
    ds.sort()
    if os.path.basename(r) != "_EXPORT":
        continue
    have = {key(f) for _, f in below(os.path.join(r, "TIFF16"))}
    found = collections.defaultdict(list)
    for top in ("JPG_only", "AdobeRGB", "sRGB"):
        for rel, f in below(os.path.join(r, top)):
            if f.endswith(".jpg") and key(f) not in have:
                found[key(f)].append(((0 if "AdobeRGB" in f else 1, "_Export_again" in rel), os.path.join(r, top, rel).rstrip("\\"), f, rel if top == "JPG_only" else ""))
    picked = [x[1:] for some in found.values() for x in some if x[0] == min(y[0] for y in some)]
    out, end = os.path.join(r, "JXL_jpeg"), ".jpg"
    if word == "mobile":
        picked = [(os.path.join(out, o).rstrip("\\"), stem(f) + ".jxl", o) for _, f, o in picked]
        picked = [x for x in picked if os.path.isfile(os.path.join(x[0], x[1]))]
        out, end = os.path.join(r, "JXL_mobile"), ".jxl"
    rows += [(a, os.path.join(out, o).rstrip("\\"), 2, "jxl2jxl" if word == "mobile" else "jpeg2jxl") for a, o in rows_for(picked, end)]
bad = os.path.join(HERE, "bad_day.txt")
stop, wait = map(int, open(bad).read().split()) if os.path.exists(bad) else (None, 0)
with open(os.path.join(HERE, word + ".csv"), "w", encoding="utf-8-sig", newline="") as t:
    csv.writer(t).writerows([("Source", "Destination", "Mode", "Direction"), *rows[:stop]])
    t.flush()
    time.sleep(wait)
print("chosen", len(rows))
sys.exit(1 if stop is not None else 0 if rows else 10)
'''
TWO = ("JPEG", "JPEG_MOBILE")


@pytest.fixture
def his(real, kit):                                                                       # noqa: F811
    """Two events of photos that are only a JPEG; the lists are written by a program of his manner."""
    a, b = (kit.lib / "2024" / n / "_EXPORT" for n in ("Kyoto [final]", "240612_a, b 花の庭"))
    jpg = lambda d, name, n: (d.mkdir(parents=True, exist_ok=True), shutil.copy2(a / "JPG_only" / f"j{n % 3}.jpg", d / name))
    for n in range(2):
        jpg(b / "JPG_only", f"k{n}_sRGB.jpg", n)
    (kit.folder / "pick.py").write_text(CHOOSES % str(kit.lib), "utf-8")
    real.call("today", {})
    until(lambda: not real.today.reading and not real.today.busy)
    allow(real)
    until(lambda: not real.today.reading)
    kit.event, kit.jpg = b, jpg
    kit.tiff = lambda name: shutil.copy2(a / "TIFF16" / "a.tif", b / "TIFF16" / name)
    (b / "TIFF16").mkdir()
    look(real, TWO)
    return real


def of_event(a, name, kit):                                                               # noqa: F811
    """{the source of a line of this event, from its export folder on: its state}."""
    p = by(a, name)
    return {os.path.relpath(r["src"], kit.event): "off" if x.get("off") else "on" for r, x in zip(p["rows"], p["lines"]) if r["src"].startswith(str(kit.event))}


def turn(a, name, kit, on=False):                                                          # noqa: F811
    a.call("lines", {"set": [{"name": name, "keys": [os.path.normcase(kit.event)], "on": on}]})


def tiff(kit):                                                                            # noqa: F811
    kit.tiff("k0_AdobeRGB.tif")


SHAPES = {                                           # (what happens in the event, its lines before, after)
    "one photo gets a TIFF": (tiff, ["JPG_only"], ["JPG_only\\k1_sRGB.jpg"]),
    "one photo is exported again": (lambda kit: kit.jpg(kit.event / "AdobeRGB", "k0_AdobeRGB.jpg", 2), ["JPG_only"], ["AdobeRGB", "JPG_only\\k1_sRGB.jpg"]),
    "a subfolder is added": (lambda kit: kit.jpg(kit.event / "JPG_only" / "more", "k7_sRGB.jpg", 2), ["JPG_only"], ["JPG_only\\k0_sRGB.jpg", "JPG_only\\k1_sRGB.jpg", "JPG_only\\more"]),
    "a TIFF is taken away": (lambda kit: (kit.event / "TIFF16" / "k0_AdobeRGB.tif").unlink(), ["JPG_only\\k1_sRGB.jpg"], ["JPG_only"]),
}


@needs
@pytest.mark.parametrize("name", TWO)
@pytest.mark.parametrize("shape", SHAPES)
def test_an_event_that_is_off_stays_off_however_it_is_written(his, kit, name, shape):     # noqa: F811
    """Through both of his stages. Its copies are there and older than what they are made of: a run would replace them."""
    change, first, then = SHAPES[shape]
    if name == "JPEG_MOBILE":
        press(his, TWO)
        look(his, TWO)
        press(his, TWO, sure=TWO)
    if shape == "a TIFF is taken away":
        tiff(kit)
        look(his, TWO)
    tops = lambda some: [x.replace("JPG_only", "JXL_jpeg").replace(".jpg", ".jxl").replace("AdobeRGB", "JXL_jpeg", 1) for x in some] if name == "JPEG_MOBILE" else some
    assert list(of_event(his, name, kit)) == tops(first)
    turn(his, name, kit)
    before = originals(kit)
    change(kit)
    before = {**before, **originals(kit)}
    if name == "JPEG_MOBILE":
        press(his, ["JPEG"])                                                               # what they are made of is made anew, in the new shape
        for f in (kit.event / "JXL_jpeg").rglob("*.jxl"):
            os.utime(f)
    made = jxls(kit)
    out = "JXL_mobile" if name == "JPEG_MOBILE" else "JXL_jpeg"
    r = press(his, [name])
    now = of_event(his, name, kit)
    assert set(now.values()) == {"off"} and (name == "JPEG_MOBILE" or list(now) == then), now
    assert r["word"] == "some" and r["came"] == [] and sorted(r["off"][0]["src"]) == [str(kit.event)], r
    assert {k: v for k, v in jxls(kit).items() if kit.event.parent.name in k and out in k} == {k: v for k, v in made.items() if kit.event.parent.name in k and out in k}
    his.call("today", {})                                                                  # read again, as at the next start
    until(lambda: not his.today.reading)
    his.today.settle()
    press(his, [name])
    assert set(of_event(his, name, kit).values()) == {"off"} and made.keys() <= jxls(kit).keys()
    turn(his, name, kit, on=True)
    look(his, [name])
    r = press(his, [name], sure=[name])
    assert r["word"] == "good" and originals(kit) == {**originals(kit), **{k: v for k, v in before.items() if (kit.lib / k).exists()}}
    assert [k for k in jxls(kit) if kit.event.parent.name in k and out in k]


@needs
@pytest.mark.parametrize("name", TWO)
@pytest.mark.parametrize("top", ["AdobeRGB", "JPG_only\\_Export_again"])
def test_a_photo_of_an_event_that_is_off_moves_to_another_folder_of_it(his, kit, name, top):           # noqa: F811
    """What is off stays in the list; the photo stands in a new line beside it, and its JXL is there."""
    if top != "AdobeRGB":
        kit.jpg(kit.event / "JPG_only", "k2_sRGB.jpg", 2)
        kit.tiff("k2_AdobeRGB.tif")                                                         # a line for each photo from the start
        look(his, TWO)
    press(his, TWO)
    look(his, TWO)
    turn(his, name, kit)
    old = kit.event / "JPG_only" / "k0_sRGB.jpg"
    old.rename(old.with_suffix(".gone"))
    kit.jpg(kit.event / top, "k0_sRGB.jpg", 2)
    os.utime(kit.event / top / "k0_sRGB.jpg")
    if name == "JPEG_MOBILE":
        press(his, ["JPEG"], sure=["JPEG"])
        for f in (kit.event / "JXL_jpeg").rglob("*.jxl"):
            os.utime(f)
    out = "JXL_mobile" if name == "JPEG_MOBILE" else "JXL_jpeg"
    mine = lambda: {k: v for k, v in jxls(kit).items() if kit.event.parent.name in k and out in k}
    made, before = mine(), originals(kit)
    assert made
    r = press(his, [name])
    now = of_event(his, name, kit)
    assert set(now.values()) == {"off"} and r["word"] == "some" and r["came"] == [] and mine() == made, (now, r)
    if name == "JPEG":
        assert set(now) == ({"JPG_only", "AdobeRGB"} if top == "AdobeRGB" else {"JPG_only\\k1_sRGB.jpg", top})
    assert originals(kit) == before


@needs
@pytest.mark.parametrize("name", TWO)
@pytest.mark.parametrize("to", ["another name", "another year"])
def test_an_event_that_is_off_gets_another_name(his, kit, name, to):                       # noqa: F811
    press(his, TWO)
    look(his, TWO)
    turn(his, name, kit)
    assert his.today.seen[str(kit.event)] == switches.number(str(kit.event))               # known since the list was read
    old, year = kit.event.parent, kit.lib / ("2024" if to == "another name" else "2025")
    kit.jpg(kit.event / "JPG_only", "k9_sRGB.jpg", 2)
    new = year / (old.name + " Harbour")
    old.rename(new)
    kit.event = new / "_EXPORT"
    if name == "JPEG_MOBILE":
        press(his, ["JPEG"])
    made, before = jxls(kit), originals(kit)
    for _ in range(2):
        r = press(his, [name])
        assert r["word"] == "some" and r["came"] == [] == r["lost"] and jxls(kit) == made and originals(kit) == before, r
        assert r["off"][0]["src"] == [str(kit.event)] and r["off"][0]["because"] == [[str(kit.event), {"was": str(old / "_EXPORT")}]]
    turn(his, name, kit, on=True)
    look(his, [name])
    assert press(his, [name])["word"] == "good" and len(jxls(kit)) == len(made) + 1


@needs
@pytest.mark.parametrize("how", ["press", "look", "quick", "stopped"])
def test_his_program_ends_with_an_error_in_the_middle(his, kit, how):                      # noqa: F811
    turn(his, "JPEG", kit)
    kit.jpg(kit.lib / "2025" / "Kyoto [final]" / "_EXPORT" / "JPG_only", "z_sRGB.jpg", 1)
    known = lambda: kept()["folders"][os.path.normcase(his.today.folder)]["JPEG"]["known"]
    before = known()
    (kit.folder / "bad_day.txt").write_text("0 60" if how == "stopped" else "0 0")
    if how == "stopped":                                                                   # while his program writes
        size = (kit.folder / "jpeg.csv").stat().st_size
        press(his, ["JPEG"], wait=False)
        until(lambda: (kit.folder / "jpeg.csv").stat().st_size not in (0, size))
        his.call("routine", {"do": "stop"})
        until(lambda: not his.today.busy)
        assert his.today.public()["routine"]["word"] == "stopped"
    elif how == "quick":
        his.call("quick", {})
        until(lambda: not his.today.quick.on)
        assert his.today.quick.answer["old"]
    elif how == "look":
        look(his, ["JPEG"])
    else:
        assert says(press(his, ["JPEG"])) == ["first_failed"]
    for _ in range(2):
        his.call("today", {})
        until(lambda: not his.today.reading)
        his.today.settle()
    assert known() == before and [k["src"] for k in by(his, "JPEG")["kept"]] == [str(kit.event)]
    (kit.folder / "bad_day.txt").unlink()
    look(his, ["JPEG"])
    r = press(his, ["JPEG"])
    assert r["word"] == "some" and set(of_event(his, "JPEG", kit).values()) == {"off"} and not [k for k in jxls(kit) if kit.event.parent.name in k]
    assert len(jxls(kit)) == 4


@needs
@pytest.mark.parametrize("shape", ["events and years", "library and years"])
def test_the_lists_name_other_folders(real, kit, shape):                                   # noqa: F811
    """MASTERS by event or the whole library, SRGB by year: the chain, the order of the steps, and no tick."""
    head = ("Source", "Destination", "Mode", "Direction", "ExportSubfolder", "ExportJxlFolder")
    some = [kit.lib] if shape == "library and years" else [kit.lib / y / "Kyoto [final]" for y in ("2024", "2025")]
    write_list(kit.folder / "m1.csv", [(s, "", 7, "tiff2jxl", "TIFF16", "16B_JXL") for s in some], head)
    real.today.read()
    p = {x["name"]: x["after"] for x in real.today.presets}
    assert p["SRGB"] == ["MASTERS"] and p["MOBILE"] == ["SRGB"] and p["MASTERS"] == p["JPEG"] == []
    steps = json.loads((kit.folder / "today_steps.json").read_text("utf-8"))
    wrong = {**steps, "steps": sorted(steps["steps"], key=lambda s: s["preset"] == "MASTERS")}
    (kit.folder / "today_steps.json").write_text(json.dumps(wrong), "utf-8")
    real.today.read()
    assert real.today.steps_problem["key"] == "steps.order"                                # copies before the masters they are made of
    (kit.folder / "today_steps.json").write_text(json.dumps(steps), "utf-8")
    real.today.read()
    assert real.today.steps_problem is None and [x["name"] for x in real.today.order()][0] == "MASTERS"
    both = ("MASTERS", "SRGB")
    look(real, both)
    assert press(real, both)["word"] == "good"
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
    shutil.copy2(d / "a.tif", d / "more.tif")
    real.call("lines", {"set": [{"name": "MASTERS", "keys": [real.today.keys_of(real.today.by_name("MASTERS"))[0]], "on": False}]})
    look(real, ["SRGB"])
    r = press(real, ["SRGB"])
    assert r["word"] == "some" and r["warns"] and not real.today.public()["results"]["SRGB"]["whole"]


def test_the_words_of_this_file_are_used():
    assert engine and routine and GOOD and told                                            # (used by the fixtures)

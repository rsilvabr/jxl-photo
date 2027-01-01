"""JPEGs that lie packed already are not packed a second time behind anybody's back
(gui/make.py: _places, _lying, _where, home). Convert puts the packed JPEGs of a folder among its
masters; the part "JPEGs as JXL" of a routine has a folder of its own. What the wizard does then:

    (Said: "a second time": so many are proven to lie packed there; "changed": they are not what was packed
    any more; "new": they are packed nowhere; "not known": a JXL has their name and nothing says whose it is.)

    what there is                                       where the part goes      ticked   said
    --------------------------------------------------  -----------------------  -------  -----------------
    TIFFs only                                          its own folder           no
    JPEGs only, packed nowhere                          its own                  yes
    JPEGs only, packed in its own folder                its own                  yes      so many are there
    both, no JPEG packed                                its own                  yes
    both, all of them among the masters                 to the masters           yes      so many are there
    both, some among the masters (one is new)           to the masters           yes      so many are there
    as many or more in its own folder                   its own                  yes
      ... but one lies among the masters only           its own                  no       1 a second time
    more among the masters, one in its own only         to the masters           no       1 a second time
    the photos' folder has another name now             its own, new             yes      (nothing is known of
                                                                                           it: the masters are new, too)
    the folder above has another name now               its own, new             no       n a second time (the
                                                                                           window did not fill that one)
    put among the masters by the scripts themselves     its own                  no       n a second time
      ... one of them exported again since              its own                  yes      1 a second time, 1 changed
      ... one JPEG is new                               its own                  yes      n a second time, 1 new
      ... one only got a new date                       its own                  no       n a second time
    packed by a preset of the menu, in any folder       its own                  no       n a second time
    a JPEG was exported again since                     to the masters           yes      1 is there, 1 changed: its
                                                                                           JXL stays, the look names it
    another photo has the name of a packed JPEG         its own                  yes      the others a second time,
                                                                                           1 new: it is not passed over
    a web copy or another JPEG beside a TIFF of the     its own                  no       the others
      same name (one name in one folder of results)
    a packed JPEG the scripts have no line about        its own                  no       n not known
      ... and one of them is another photo by now       its own                  no       n not known
    a folder that can't be read now                     its own                  no       it can't be told
      ... nor one on a drive that is away               its own                  no       it can't be told
    a routine keeps the masters alone there             to the masters           yes      so many are there
      ... one of them exported again since              to the masters           yes      1 is there, 1 changed
    a routine keeps the JPEGs there already             its own                  no       n a second time

"Its own" is "NAME - JPEGs as JXL". A tick of the user's own always counts. While JPEGs are still being
compared with what was packed nothing can be pressed. In a folder with both kinds the scripts keep
apart what is whose: neither replaces the other's JXL, and the photo without one is named.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, made, make, memory, paths, server  # noqa: E402
from test_gui_make import MASTERS, PACK, PHONE, by_hand, converted, forget, forget_half, home, jpg, jxls, killed, nothing_noted, there, tif  # noqa: E402,F401
from test_gui_today import needs, until  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]
AWAY = "B:\\Packed"                                 # (no computer has such a drive any more)
D, E = "Harbour\\d.jxl", "Harbour\\e.jxl"


@pytest.fixture
def two(home):                                       # noqa: F811
    """Three TIFFs and two JPEGs."""
    jpg(home.src / "Harbour" / "e.jpg", 40)
    return home


def script(home, name, *w):                          # noqa: F811
    return subprocess.run(paths.script_command(name) + [str(x) for x in w], capture_output=True, env=paths.child_env())


def pack(home, out):                                 # noqa: F811
    """The scripts themselves, by hand."""
    script(home, engine.TRANSCODER, home.src, out, "--mode", 2, "--keep-folders")
    assert D in jxls(out)


def says(d):
    """(the folder of the part, is it ticked, how many lie there already; what is said besides: {what: how many, and where})"""
    p, x = d["parts"][1], d.get("twice")
    return p["name"], p["on"], p.get("n") if p.get("with") else 0, x and {k: (x[k], x[at]) if at else x[k] for k, at in (("n", "a"), ("unsure", "b"), ("newer", ""), ("stays", ""), ("fresh", ""), ("dim", "")) if x.get(k)}


# --- the table --------------------------------------------------------------------------------------------

def only_tiffs(h):
    for f in h.src.rglob("*.jpg"):
        f.unlink()


def only_jpegs(h):
    for f in h.src.rglob("*.tif"):
        f.unlink()


def jpegs_packed(h):
    only_jpegs(h)
    converted(h, "pack")


def one_is_new(h):
    converted(h)
    jpg(h.src / "f.jpg", 80)


def in_both(h):
    converted(h)
    shutil.copytree(h.lib / MASTERS / "Harbour", h.lib / PACK / "Harbour", ignore=lambda d, names: [n for n in names if n[0] in "bc" and n.endswith(".jxl")])


def one_only_among_the_masters(h):
    converted(h, "pack")
    jpg(h.src / "f.jpg", 80)
    (h.lib / MASTERS).mkdir()
    shutil.move(h.src / "Harbour", h.lib / "aside")
    converted(h)
    shutil.move(h.lib / "aside", h.src / "Harbour")


def one_only_in_its_own(h):
    converted(h)
    jpg(h.src / "f.jpg", 80)
    pack(h, h.lib / PACK)
    for n in ("d", "e"):
        (h.lib / PACK / "Harbour" / f"{n}.jxl").unlink()


def renamed(h):
    converted(h)
    h.src = h.src.rename(h.lib / "Trip")


def renamed_above(h):
    converted(h)
    lib = h.lib.rename(h.lib.with_name("Other"))
    h.lib, h.src = lib, lib / "Travel"


def by_scripts(h):
    pack(h, h.lib / MASTERS)


def by_scripts_and_again(h):
    by_scripts(h)
    jpg(h.src / "Harbour" / "d.jpg", 9)


def by_scripts_and_a_new_one(h):
    by_scripts(h)
    jpg(h.src / "f.jpg", 80)


def by_scripts_and_touched(h):
    by_scripts(h)
    os.utime(h.src / "Harbour" / "d.jpg")


def by_a_preset(h, out=None):
    away, out = out, out or h.lib / "Packed"
    a = h.app.make._ask(str(h.own), "save", {"schema": 1, "task": "archive_jpeg", "name": "NIGHT", "source": str(h.src), "output": str(out), "lists": str(h.lib.parent / "lists"), "workers": 2, "effort": 7})
    assert a["name"] == "NIGHT"
    if away:
        d = {"presets": h.presets}                   # (the drive was there when it was saved)
        f = Path(d["presets"]["NIGHT"]["last_manifest_path"])
        f.write_bytes(f.read_bytes().replace(str(out).encode(), AWAY.encode()))
    else:
        pack(h, out)
    h.app.call("today", {})
    until(lambda: h.app.today.presets and not h.app.today.reading)


def exported_again(h):
    converted(h)
    jpg(h.src / "Harbour" / "d.jpg", 9)


def another_photo(h):
    """As when a camera counts from 1 again: its date is an old one."""
    converted(h)
    os.utime(jpg(h.src / "Harbour" / "d.jpg", 77), (1.6e9, 1.6e9))


def one_name(h):
    converted(h)
    tif(h.src / "Harbour" / "d.tif", 33)


def no_line(h):
    converted(h)
    (h.lib / MASTERS / "Harbour" / "checksums.md5").unlink()


def no_line_and_another(h):
    no_line(h)
    os.utime(jpg(h.src / "Harbour" / "d.jpg", 77), (1.6e9, 1.6e9))


def away(h):
    by_a_preset(h, h.lib / "Packed")


def kept_already(h):
    converted(h)
    h.choose(off=["pack"])
    assert h.press() is None


def kept_and_again(h):
    kept_already(h)
    jpg(h.src / "Harbour" / "d.jpg", 9)


def jpegs_kept(h):
    converted(h)
    h.choose(off=["masters"])
    assert h.press() is None


TABLE = {
    "TIFFs only": (only_tiffs, (PACK, False, 0, None)),
    "JPEGs only, packed nowhere": (only_jpegs, (PACK, True, 0, None)),
    "JPEGs only, packed in its own": (jpegs_packed, (PACK, True, 0, None)),
    "both, no JPEG packed": (lambda h: None, (PACK, True, 0, None)),
    "all among the masters": (converted, (MASTERS, True, 2, None)),
    "one is new": (one_is_new, (MASTERS, True, 2, None)),
    "in both": (in_both, (PACK, True, 0, None)),
    "one only among the masters": (one_only_among_the_masters, (PACK, False, 0, {"n": (1, MASTERS)})),
    "one only in its own": (one_only_in_its_own, (MASTERS, False, 2, {"n": (1, PACK)})),
    "renamed": (renamed, ("Trip - JPEGs as JXL", True, 0, None)),
    "renamed above": (renamed_above, (PACK, False, 0, {"n": (2, MASTERS)})),
    "by the scripts": (by_scripts, (PACK, False, 0, {"n": (2, MASTERS)})),
    "by the scripts, one exported again": (by_scripts_and_again, (PACK, True, 0, {"n": (1, MASTERS), "newer": 1})),
    "by the scripts, one is new": (by_scripts_and_a_new_one, (PACK, True, 0, {"n": (2, MASTERS), "fresh": 1})),
    "by the scripts, one has a new date": (by_scripts_and_touched, (PACK, False, 0, {"n": (2, MASTERS)})),
    "by a preset of the menu": (by_a_preset, (PACK, False, 0, {"n": (2, "Packed")})),
    "exported again": (exported_again, (MASTERS, True, 1, {"stays": 1})),
    "another photo of that name": (another_photo, (PACK, True, 0, {"n": (1, MASTERS), "fresh": 1})),
    "a TIFF of that name": (one_name, (PACK, False, 0, {"n": (2, MASTERS)})),
    "no line about it": (no_line, (PACK, False, 0, {"unsure": (2, MASTERS)})),
    "no line, and another photo": (no_line_and_another, (PACK, False, 0, {"unsure": (2, MASTERS)})),
    "a drive that is away": (away, (PACK, False, 0, {"dim": "Packed"})),
    "kept already": (kept_already, (MASTERS, True, 2, None)),
    "kept already, one exported again": (kept_and_again, (MASTERS, True, 1, {"stays": 1})),
    "the JPEGs are kept there": (jpegs_kept, (PACK, False, 0, {"n": (2, MASTERS)}))}


@pytest.mark.parametrize("state", TABLE)
def test_where_the_jpegs_go(two, state):
    before, want = TABLE[state]
    before(two)
    was = there(two.lib)
    assert says(two.choose()) == want
    assert there(two.lib) == was                                                          # (it only looks)


def test_every_line_of_the_table_is_tried():
    lines = [x for x in __doc__.splitlines() if x.startswith("    ") and "  its own" in x or "  to the masters" in x]
    assert len(lines) == len(TABLE) + 1                                                   # (the folder that can't be read has a test of its own)


# --- and what comes of it --------------------------------------------------------------------------------------

@pytest.mark.parametrize("copies", [False, True])
def test_no_jpeg_is_made_twice_and_new_ones_go_beside_the_others(two, copies):
    """The way of the second computer: Convert, then "Keep it up to date", all as proposed."""
    converted(two)
    a, was = two.app, there(two.lib / MASTERS)
    a.call("make", {"do": "from_run"})
    two.ready()
    if copies:
        two.ask(do="set", part="phone", on=True)
    d = two.ready()
    assert says(d) == (MASTERS, True, 2, None) and d["parts"][0]["name"] == MASTERS
    assert two.press() is None
    steps = [MASTERS, PACK, *([PHONE] if copies else [])]
    assert a.today.public()["steps"] == steps and list(two.presets) == steps               # the presets have the names of what they do
    ps = by_hand(a)
    assert ps[PACK]["rows"][0]["dst"] == ps[MASTERS]["rows"][0]["dst"] == str(two.lib / MASTERS)
    if copies:
        assert set(ps[PHONE]["after"]) == {MASTERS, PACK}
    assert two.totals()[MASTERS] == (0, 0, 3, 0) and two.totals()[PACK] == (0, 0, 2, 0)
    r = two.run()
    assert r["word"] == "good" and there(two.lib / MASTERS) == was and not (two.lib / PACK).exists()
    if copies:                                                                            # of all that is in there
        assert jxls(two.lib / PHONE) == jxls(two.lib / MASTERS)
        return
    jpg(two.src / "New" / "n.jpg", 60)
    tif(two.src / "New" / "m.tif", 61)
    assert two.look()[PACK][:3] == (1, 0, 2) and two.totals()[MASTERS][:3] == (1, 0, 3)
    assert two.run()["word"] == "good"
    now = there(two.lib / MASTERS)
    assert {k: now[k] for k in was} == was and jxls(two.lib / MASTERS) == sorted([*(k for k in was if k.endswith(".jxl")), "New\\m.jxl", "New\\n.jxl"])
    done = {k: v["say"] for k, v in a.today.public()["results"].items()}
    assert set(done.values()) == {"good"} and not any(v["stale"] for v in a.today.public()["results"].values()), done
    assert set(two.look()[PACK]) == {0, 3} and two.run()["word"] == "good" and there(two.lib / MASTERS) == now
    # Forgotten and made again: it finds them where they are, also without History.
    assert forget(two) is None
    memory.clear()
    a.run = None
    assert says(two.choose()) == (MASTERS, True, 3, None) and two.press() is None and there(two.lib / MASTERS) == now


def test_only_the_jpegs_go_on_among_the_masters(two):
    converted(two)
    assert says(two.choose(off=["masters"])) == (MASTERS, True, 2, None)
    assert two.press() is None and list(two.presets) == [PACK] and two.totals() == {PACK: (0, 0, 2, 0)}
    assert forget(two, PACK) is None
    memory.clear()
    two.app.run = None
    assert says(two.choose()) == (MASTERS, True, 2, None)


def test_a_tick_of_the_users_own_counts(two):
    """They were told: it is made a second time, in the folder of that name, and what was there stays."""
    pack(two, two.lib / MASTERS)
    was = there(two.lib / MASTERS)
    assert not two.choose(on=["phone"])["parts"][1]["on"]
    two.ask(do="set", part="masters", on=False)
    two.ask(do="set", part="phone", on=False)
    assert not two.draft["parts"][1]["on"]                                                # (another tick is none for this part)
    two.ask(do="set", part="pack", on=True)
    d = two.ready()
    assert says(d) == (PACK, True, 0, {"n": (2, MASTERS)}) and d["ready"]
    assert two.press() is None and two.run()["word"] == "good"
    assert jxls(two.lib / PACK) == [D, E] and there(two.lib / MASTERS) == was


def test_another_photo_of_that_name_is_packed_and_not_passed_over(two):
    """The scripts go by the dates there: among the masters they would call it up to date for ever."""
    another_photo(two)
    was = there(two.lib / MASTERS)
    two.choose(on=["pack"])
    assert two.press() is None and two.run()["word"] == "good"
    out = two.lib / "back"
    script(two, engine.TRANSCODER, two.lib / PACK, out, "--mode", 2, "--keep-folders")
    assert (out / "Harbour" / "d.jpg").read_bytes() == (two.src / "Harbour" / "d.jpg").read_bytes() and there(two.lib / MASTERS) == was


@pytest.mark.parametrize("comes", ["a TIFF where a JPEG lies packed", "a JPEG where a master lies", "a JPEG exported again"])
def test_no_jxl_is_written_over_nor_taken_for_another_photos(two, comes):
    """After the routine is made: the two kinds share the folder, and each JXL stays what it is."""
    converted(two)
    two.choose()
    assert two.press() is None and two.run()["word"] == "good"
    was = there(two.lib / MASTERS)
    f = {"a TIFF": lambda: tif(two.src / "Harbour" / "d.tif", 33), "a JPEG where": lambda: jpg(two.src / "Harbour" / "b.jpg", 33), "a JPEG exported": lambda: jpg(two.src / "Harbour" / "d.jpg", 33)}
    next(v for k, v in f.items() if comes.startswith(k))()
    two.look()
    r = two.run()
    now = there(two.lib / MASTERS)
    assert r["word"] == "look" and {k: now[k] for k in was} == was and jxls(two.lib / MASTERS) == sorted(k for k in was if k.endswith(".jxl")), r
    said = [i["file"] for x in two.app.today.public()["results"].values() for i in x["items"]]
    assert [Path(x).name for x in said] == [{"a TIFF": "d.tif", "a JPEG where": "b.jpg", "a JPEG exported": "d.jpg"}[next(k for k in f if comes.startswith(k))]]


def test_a_web_copy_beside_its_tiff(two):
    """It has the TIFF's name: in one folder of results there is one JXL for both."""
    converted(two)
    a = two.app
    a.open_paths([str(two.src)])
    until(lambda: a.col.done)
    a.about_known.wait(60)
    b = {"task": "srgb", "kinds": ["tiff"], "opts": {"format": "jpeg"}, "way": {"n": 8}}
    until(lambda: not a.call("plan", b)["reading"])
    a.call("run", {**b, "seen": a.call("plan", b)["sign"]})
    until(lambda: not a.run.busy)
    assert (two.src / "a.jpg").exists()
    assert says(two.choose()) == (PACK, False, 0, {"n": (2, MASTERS)})


def test_a_result_folder_on_a_drive_that_is_away_is_no_new_one(two):
    d = two.choose()
    two.app.make.draft.place = AWAY
    two.app.make.draft.look()
    d = two.ready()
    assert [p["s"] for p in d["parts"]] == ["unread"] * 3 and d["parts"][0]["a"] == "B:" and two.press()["key"] == "make.why.not_readable"


def test_who_keeps_the_jpegs_first_can_keep_the_tiffs_later(two):
    """The JPEGs' routine lies in the masters' folder. For the TIFFs that is no folder of somebody else's."""
    jpegs_kept(two)
    was = there(two.lib / MASTERS)
    d = two.choose(off=["pack"])
    assert (d["parts"][0]["name"], d["parts"][0]["s"]) == (MASTERS, "filled")
    assert two.press() is None and list(two.presets) == [PACK, MASTERS] and two.totals()[MASTERS] == (0, 0, 3, 0)
    assert two.run()["word"] == "good" and there(two.lib / MASTERS) == was
    d = two.choose(on=["masters", "pack"])                                                # and now both are kept
    assert d["parts"][0]["s"] == "used"


@pytest.mark.parametrize("ticks,d,of,made_", [
    ({"on": ["phone"], "off": ["masters"]}, None, MASTERS, 5), ({"on": ["phone"]}, None, MASTERS, 5), ({"on": ["phone"], "off": ["pack"]}, None, MASTERS, 5), ({"on": ["phone"]}, 0.5, "", 3)],
    ids=["masters unticked", "both", "JPEGs unticked", "another distance"])
def test_what_the_smaller_copies_are_made_of_is_said(two, ticks, d, of, made_):
    """Of all that lies in the folder they read, whatever is ticked above; above the border of a master the TIFFs' copies lie apart."""
    converted(two)
    x = two.choose(**ticks, d=d)
    assert x["copied"] == of
    assert two.press() is None and two.run()["word"] == "good" and len(jxls(two.lib / PHONE)) == made_


def test_a_folder_that_can_not_be_read_now_is_no_empty_one(two):
    import ctypes
    converted(two)
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.CreateFileW(str(two.lib / MASTERS / D), 0x80000000, 0, None, 3, 0, None))
    make.whose._proven.clear()
    try:
        assert says(two.choose()) == (PACK, False, 0, {"dim": MASTERS})
    finally:
        k.CloseHandle(h)
    assert says(two.choose()) == (MASTERS, True, 2, None)


def test_nothing_is_pressed_before_the_jpegs_were_compared(two, monkeypatch):
    converted(two)
    convert._asked.clear()
    hold, real = [True], convert.Sums.ask

    def ask(probe, keys):
        while hold[0] and keys[0][0] == "out":
            time.sleep(0.02)
        return real(probe, keys)
    monkeypatch.setattr(convert.Sums, "ask", staticmethod(ask))
    try:
        two.picks.append(two.src)
        two.ask(do="source")
        until(lambda: two.draft["comparing"] == 2)
        d = two.draft
        assert not d["ready"] and d["parts"][1]["on"]
        two.ask(do="make", sign=d["sign"])
        assert two.app.make.trouble["key"] == "make.why.other" and two.presets == {} and not made.file().exists()
        two.ask(do="set", part="pack", on=False)                                          # who leaves them out waits for nothing
        until(lambda: two.draft["ready"])
    finally:
        hold[0] = False
    two.ask(do="set", part="pack", on=True)
    two.ready()
    assert two.draft["parts"][1]["name"] == MASTERS


def test_what_was_packed_since_the_page_showed_it(two):
    """Between the page and the press somebody packs them elsewhere: nothing is made by the old word."""
    d = two.choose()
    assert says(d) == (PACK, True, 0, None)
    pack(two, two.lib / MASTERS)
    x = two.ask(do="make", sign=d["sign"])["trouble"]
    assert x["key"] == "make.why.other" and two.presets == {}


@pytest.mark.parametrize("theirs", ["nothing", "the masters' preset", "the JPEGs' preset"])
@pytest.mark.parametrize("n", [1, 2])
def test_killed_while_two_parts_go_to_one_folder(two, n, theirs):
    """Their lists have the same two folders: each part takes back its own only."""
    converted(two)
    was = there(two.lib / MASTERS)
    killed(two, "after", "ask", n)
    names = [MASTERS, PACK][:n]
    assert list(two.presets) == names and len(two.app.today.public()["half"]) == 1 and two.app.today.public()["presets"] == []
    mine = {"nothing": "", "the masters' preset": MASTERS, "the JPEGs' preset": PACK}[theirs]
    if mine in names:
        d = {"presets": two.presets}
        d["presets"][mine]["last_effort" if mine == PACK else "last_distance"] = 3
        two.save(d)
        two.app.call("today", {})
        until(lambda: not two.app.today.reading)
    left = forget_half(two)
    noted = n == 2 and mine == MASTERS                                                    # (its answer was noted: it is named as changed)
    assert (left and left["what"]) == (MASTERS if noted else None)
    assert nothing_noted(two) and list(two.presets) == [x for x in names if x == mine] and there(two.lib / MASTERS) == was
    assert [f.stem for f in make.lists_dir().glob("*.csv")] == [x for x in names if x == mine]
    if mine not in names:
        assert says(two.choose()) == (MASTERS, True, 2, None) and two.press() is None and json.loads((two.own / server.toolkit.CONFIG).read_text("utf-8"))["presets"].keys() == {MASTERS, PACK}

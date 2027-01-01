"""An event got another name and can't be offered as it is (gui/event_name.py): whoever does what the
page says arrives. Each sentence with a way on has a test that takes that way, with the real scripts,
and ends with the same question: does the next sync make again only what has to be made?

    what stands in the way             the way
    a line of its own for the event    take it out
    JXLs of another line in there      the new name by hand in Explorer, theirs stay under the old one
    a line that reads there by name    change it there
    originals set aside                the old name back, put back, the new name again
    a folder with the new name         move that one away
    masters and packed JPEGs in one    the new name by hand in Explorer
    too few photos                     the same
    another photo of a name            its JXLs into a folder of one's own
    a path too long                    a shorter name
    a disk that is away                connect it
    more than twenty                   names by hand, then "Write down the new name"
    open, or in the cloud              close it, keep it here
    a preset that can't be read        out of the way
"""
import contextlib
import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import gui_aside_helper as h  # noqa: E402
from gui.calls import Problem  # noqa: E402
from gui import event_name, jxl_places, made, others, paths  # noqa: E402
from gui_event_helper import ASIDE, NEW, OLD, STEPS, Library, Window, cut, kept, tone, until  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt" or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs Windows and the tools")
WORDS = json.loads((ROOT / "gui" / "web" / "strings" / "event.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def made_library(tmp_path_factory):
    return Library(tmp_path_factory.mktemp("event ways"))


@pytest.fixture
def lib(made_library, tmp_path, monkeypatch):
    made_library.reset()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(others, "commands", list)
    return made_library


@pytest.fixture
def win(lib, tmp_path):
    w = Window(lib, tmp_path / "data")
    yield w
    w.close()


def no(win, why, *says):
    """There is no offer, and that is said beside the event, with these words. The line."""
    win.t.read()
    x = win.look()
    r, = x["not"]
    assert not x["offers"] and (r.get("why") or r["key"]) == why and (r["a"], r["b"]) == (OLD, NEW), x
    key = f"ev.why.{why}" + (f".{r['line']}" if r.get("line") else "") if r.get("why") else why
    for s in says:
        assert s in WORDS[key]["en"], (key, s)
    return r


def arrives(win, lib, left=0):
    """It is offered now, one press does it, and a sync makes no more than this."""
    win.t.read()
    id_, o = win.offer()
    d = win.press(id_, o["k"])
    assert d["done"] and lib.sync() == left, (d, o)
    return d


def by_hand(lib, *folders):
    """What a person does in Explorer."""
    for d in folders or (lib.m, lib.p, lib.c):
        os.rename(d / OLD, d / NEW)


# --- other lines ----------------------------------------------------------------------------------------------

def test_a_list_has_a_line_of_its_own_for_the_event(win, lib):
    lib.rename()
    f = lib.kit / "one.csv"
    h.write_list(f, [(lib.s / OLD, lib.m / OLD, 2, "tiff2jxl", "", ""), (lib.s / "2025 Coast", lib.m / "2025 Coast", 2, "tiff2jxl", "", "")])
    lib.presets(ONE={**h.masters(f), "last_mode_config": {"keep_folders": True}})
    r = no(win, "other_line", "Take that line out")
    assert (r["line"], r["names"]) == ("own", ["ONE"])
    h.write_list(f, [(lib.s / "2025 Coast", lib.m / "2025 Coast", 2, "tiff2jxl", "", "")])
    arrives(win, lib)


@pytest.mark.parametrize("live", [False, True], ids=["forgotten", "live"])
def test_jxls_of_another_folder_are_in_there(win, lib, live):
    second = lib.lib / "Second"
    h._tif(second / OLD / "Z_1.tif", 71)
    zwei = kept("tiff", "jxl_tiff_encoder", second, lib.m, last_distance=0.05)
    lib.presets(ZWEI=zwei)
    h.convert(lib.kit, lib.home, "ZWEI", "COPIES")
    if not live:
        lib.presets()
        made.change(str(lib.kit), lambda e: e["past"].append({"task": "archive_tiff", "source": str(second), "output": str(lib.m)}))
    lib.rename()
    r = no(win, "other_line", "new name yourself in Explorer", "with the old name")
    assert (r["line"], r["c"]) == ("other", str(second)) and sorted(r["folders"]) == sorted(str(d / OLD) for d in (lib.m, lib.p, lib.c))
    by_hand(lib)
    for d in (lib.m, lib.c):
        (d / OLD).mkdir()
        os.rename(d / NEW / "Z_1.jxl", d / OLD / "Z_1.jxl")
    win.t.read()
    x = win.look(*STEPS)
    assert not x["offers"] and not x["not"] and lib.sync(*STEPS) == 0
    if live:
        assert lib.sync("ZWEI") == 0


def test_a_list_reads_there_by_name(win, lib):
    lib.rename()
    f = lib.kit / "one.csv"
    line = lambda name: h.write_list(f, [(lib.m / name, lib.lib / "Web", 2, "jxl2jpeg", "", "")])
    line(OLD)
    lib.presets(WEB=h.job("jxl", "jpeg", f, "", last_quality=90, last_overwrite_guard=True))
    r = no(win, "other_line", "Change it there first")
    assert (r["line"], r["names"]) == ("reads", ["WEB"])
    line(NEW)
    arrives(win, lib)


# --- a line whose folder is away ---------------------------------------------------------------------------------

@pytest.mark.parametrize("src,dst", [("Q:\\Travel", "Far"), ("Nowhere", "Far"), ("Q:\\Travel", "M"), ("Nowhere", "P"), ("Nowhere", "Q:\\Far")])
def test_a_preset_whose_folder_is_not_there_stops_nothing(win, lib, src, dst):
    lib.presets(FAR=kept("tiff", "jxl_tiff_encoder", src if ":" in src else lib.lib / src, dst if ":" in dst else lib.lib / dst))
    lib.rename()
    win.t.read()
    x = win.look()
    o, = x["offers"]
    assert x["not"] == x["rest"] == [] and o["away"] == []
    assert win.press(x["id"], o["k"])["done"] and lib.sync(*STEPS) == 0


@pytest.mark.parametrize("live", [False, True], ids=["forgotten", "live"])
def test_packed_jpegs_that_can_be_of_a_folder_that_is_away(win, lib, live):
    """They say nothing of their photo: it is said before the yes, with the folder, and nowhere else."""
    second = lib.lib / "Second"
    for n in range(2):
        h._jpg(second / OLD / f"Z_{n}.jpg", 71 + n)
    for n in range(4):
        h._jpg(lib.s / OLD / f"p_{n}.jpg", 170 + n)
    zwei = kept("jpeg", "transcode_lossless", second, lib.p)
    lib.presets(ZWEI=zwei)
    h.convert(lib.kit, lib.home, "PACKED", "ZWEI")
    if not live:
        lib.presets()
        made.change(str(lib.kit), lambda e: e["past"].append({"task": "archive_jpeg", "source": str(second), "output": str(lib.p)}))
    os.rename(second, lib.home / "drawer")
    try:
        lib.rename()
        lib.rename("2025 Coast", "2025 Coast and sea")
        win.t.read()
        x = win.look()
        by = {o["a"]: o for o in x["offers"]}
        assert x["not"] == [] and by[OLD]["lone"] == 2 and by[OLD]["away"] == [{"name": "ZWEI" if live else "", "folder": str(second)}] and by["2025 Coast"]["away"] == []
    finally:
        os.rename(lib.home / "drawer", second)


@pytest.mark.parametrize("which", ["PACKED", "MASTERS2"])
def test_a_disk_of_this_event_is_away(win, lib, which, tmp_path):
    """Its JXL folder lies on a disk that is not there: said beside the event, and connected it is offered."""
    lib.rename()
    with h.drive(tmp_path / "top") as d:
        far = d.top / "Far"
        shutil.copytree(lib.p if which == "PACKED" else lib.m, far)
        lib.presets(**{which: kept("jpeg", "transcode_lossless", lib.s, far) if which == "PACKED" else kept("tiff", "jxl_tiff_encoder", lib.s, far, last_distance=0.05)})
        letter = d.name
        d.away()
        r = no(win, "away", "Connect it", "or delete that preset")
        assert (r["c"], r["s"]) == (str(far), which)
        subprocess.run(["subst", letter, str(d.folder)], check=True)
        d.name = letter
        win.t.read()
        id_, o = win.offer()
        assert which in [s["name"] for s in o["steps"]] and win.press(id_, o["k"])["done"] and (far / NEW).is_dir() and not (far / OLD).exists()


def test_a_disk_that_never_comes_back(win, lib):
    """Also of a step that is off: deleted, as it is said, it stops nothing."""
    lib.rename()
    lib.presets(FAR=kept("tiff", "jxl_tiff_encoder", lib.s, "Q:\\Far", last_distance=0.05))
    win.t.read()
    win.app.call("lines", {"set": [{"name": "FAR", "keys": None, "on": False}]})
    no(win, "away", "or delete that preset")
    lib.presets()
    arrives(win, lib)


# --- originals, folders, names --------------------------------------------------------------------------------------

def test_originals_were_set_aside(win, lib, tmp_path):
    """By the scripts themselves, there and back."""
    def run(script, *a):
        r = subprocess.run([sys.executable, str(lib.kit / script), *map(str, a)], env=h.env(lib.home), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0, r.stdout[-2000:]
    f = tmp_path / "look.json"
    run("jxl_photo.py", "--run-preset", "MASTERS", "--set-aside-look", f)
    d = json.loads(f.read_text("utf-8"))
    d["runs"] = [{**r, "photos": [p for p in r["photos"] if p["source"].endswith("I_1.tif") and OLD in p["source"]]} for r in d["runs"]]
    f.write_text(json.dumps(d), "utf-8")
    run("jxl_tiff_encoder.py", "--set-aside", f)
    assert not (lib.s / OLD / "I_1.tif").exists()
    lib.rename()
    no(win, "originals_aside", "old name back", "put the originals back", "new name again")
    os.rename(lib.s / NEW, lib.s / OLD)
    where, = (lib.lib / ASIDE).iterdir()
    run("jxl_tiff_encoder.py", "--set-aside-back", where)
    assert (lib.s / OLD / "I_1.tif").is_file()
    lib.rename()
    arrives(win, lib)


@pytest.mark.parametrize("full", [False, True], ids=["empty", "made again"])
def test_a_folder_with_the_new_name_is_there(win, lib, full, tmp_path):
    lib.rename()
    if full:
        lib.sync("PACKED")
    else:
        (lib.p / NEW).mkdir()
    r = no(win, "new_exists", "Move that one out of")
    assert (r["s"], r["c"], r["d"]) == ("PACKED", str(lib.p / NEW), str(lib.p))
    os.rename(lib.p / NEW, lib.home / "away")
    try:
        arrives(win, lib)
    finally:
        shutil.rmtree(lib.home / "away")


def test_masters_and_packed_jpegs_in_one_folder(win, lib):
    """The window makes such a routine itself, from a folder that Convert has filled."""
    lib.presets(PACKED=kept("jpeg", "transcode_lossless", lib.s, lib.m))
    shutil.rmtree(lib.p)
    h.convert(lib.kit, lib.home, "PACKED", "COPIES")
    win.t.read()
    x = win.look()
    assert x["offers"] == x["not"] == x["rest"] == []        # no event has another name: not a word
    lib.rename()
    r = no(win, "shared_output", "new name yourself in Explorer")
    assert sorted(r["names"]) == ["MASTERS", "PACKED"] and sorted(r["folders"]) == sorted(str(d / OLD) for d in (lib.m, lib.c))
    by_hand(lib, lib.m, lib.c)
    x = win.look()
    assert not x["offers"] and not x["not"] and lib.sync() == 0


def test_too_few_photos(win, lib):
    at = lib.rename()
    for n in ("I_1", "I_2", "I_3"):
        (at / f"{n}.tif").unlink()
    r = no(win, "too_few", "new name yourself in Explorer")
    assert sorted(r["folders"]) == sorted(str(d / OLD) for d in (lib.m, lib.p, lib.c))
    by_hand(lib)
    id_, o = win.offer()
    assert o["notes"] and win.press(id_, o["k"])["done"] and lib.sync() == 0


def test_another_photo_has_the_name(win, lib):
    """One name at a time, as it is said."""
    at = lib.rename()
    for n in ("I_1", "I_2"):
        (at / f"{n}.tif").unlink()
        h._tif(at / f"{n}.tif", 90 + int(n[-1]), days=0)
    (lib.home / "mine").mkdir()
    try:
        for n in ("I_1", "I_2"):
            id_, o = win.offer()
            d = win.press(id_, o["k"])
            assert (d["done"], d["why"], os.path.basename(d["path"])) == (False, "other_photo", f"{n}.tif")
            for x in (lib.m, lib.c):
                os.rename(x / OLD / f"{n}.jxl", lib.home / "mine" / f"{x.name} {n}.jxl")
        assert "into a folder of your own" in WORDS["ev.why.other_photo"]["en"] and "one name at a time" in WORDS["ev.why.other_photo"]["en"].lower()
        arrives(win, lib, 4)
    finally:
        shutil.rmtree(lib.home / "mine")


def test_a_path_too_long(win, lib):
    os.rename(lib.m / OLD / "I_4.jxl", lib.m / OLD / f"I_4{'x' * 60}.jxl")
    os.rename(lib.c / OLD / "I_4.jxl", lib.c / OLD / f"I_4{'x' * 60}.jxl")
    long = "2025 " + "y" * (259 - len(str(lib.m)) - 45)
    os.rename(lib.s / OLD / "I_4.tif", lib.s / OLD / f"I_4{'x' * 60}.tif")
    os.rename(lib.s / OLD, lib.s / long)
    x = win.look()
    r, = x["not"]
    assert r["why"] == "name_too_long" and "shorter name" in WORDS["ev.why.name_too_long"]["en"], x
    os.rename(lib.s / long, lib.s / "2025 Shorter")
    _, o = win.offer()
    assert o["b"] == "2025 Shorter"


def test_more_than_twenty(win, lib):
    for d in (lib.s, lib.m, lib.p, lib.c):
        shutil.rmtree(d)
        d.mkdir()
    for n in range(21):
        h._tif(lib.s / f"E{n}" / f"q{n}.tif", 100 + n)
    lib.sync("MASTERS")
    for n in range(21):
        os.rename(lib.s / f"E{n}", lib.s / f"F{n}")
    x = win.look()
    r, = x["not"]
    assert r["why"] == "many" and "Explorer" in WORDS["ev.why.many"]["en"] and "Write down the new name" in WORDS["ev.why.many"]["en"]
    for n in range(21):
        os.rename(lib.m / f"E{n}", lib.m / f"F{n}")
    win.look("MASTERS")
    r = win.t.public()["results"]["MASTERS"]
    assert r["skip_moved"] == 21 and r["total"]["todo"] == 0         # the link stands there
    win.app.call("renamed", {"do": "write", "of": "sync", "name": "MASTERS", "at": r["at"], "n": 21})
    win.rest()
    assert not win.look("MASTERS")["not"] and "skip_moved" not in win.t.public()["results"]["MASTERS"]


@contextlib.contextmanager
def held(f):
    """Another program holds the file, and lets nobody read it."""
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    x = k.CreateFileW(str(f), 0x80000000, 0, None, 3, 0, None)
    assert x not in (None, ctypes.c_void_p(-1).value)
    try:
        yield
    finally:
        k.CloseHandle(ctypes.c_void_p(x))


def test_it_can_not_be_read_or_waits_in_the_cloud(win, lib):
    at = lib.rename()
    with held(lib.m / OLD / "I_2.jxl"):
        no(win, "unread", "Try again later")
    subprocess.run(["attrib", "+O", str(at / "I_2.tif")], check=True)
    try:
        no(win, "cloud", "Keep it on this computer")
    finally:
        subprocess.run(["attrib", "-O", str(at / "I_2.tif")], check=True)
    arrives(win, lib)


def test_a_preset_that_jxl_photo_can_not_read(win, lib):
    """Only where its row does not say itself where it writes."""
    broken = {**kept("jpeg", "nothing it knows", lib.s, lib.lib / "X"), "last_output_mode": "1", "last_mode_config": {}}
    lib.presets(ODD=broken)
    lib.rename()
    r = no(win, "ev.unknown.line", "delete it")
    assert r["what"] == "ODD"
    lib.presets(ODD={**broken, "last_output_mode": "2", "last_mode_config": {"output_dir": str(lib.lib / "X")}})
    arrives(win, lib)


# --- "do not say this again", and before a run -------------------------------------------------------------------------

def test_what_is_hidden_never_hides_the_offer(win, lib):
    """A reason goes away, or becomes another one: then it is said, and asked, again."""
    lib.presets(LIST=h.masters(lib.kit / "nowhere.csv"))
    lib.rename()
    r = no(win, "ev.unknown.list")
    x = win.e.public()
    s = win.app.call("event", {"do": "no", "id": x["id"], "k": r["k"]})
    assert s["not"] == [] and [(n["a"], n["b"], n["why"]) for n in s["no"]] == [(OLD, NEW, "ev.unknown.list")]
    assert win.look()["not"] == []                          # the same reason: not a word
    lib.presets()
    (lib.p / NEW).mkdir()
    no(win, "new_exists")
    os.rmdir(lib.p / NEW)
    win.t.read()
    x = win.look()
    assert len(x["offers"]) == 1
    # The same reason in another folder is another one.
    (lib.p / NEW).mkdir()
    r = no(win, "new_exists")
    win.app.call("event", {"do": "no", "id": win.e.public()["id"], "k": r["k"]})
    assert win.look()["not"] == []
    os.rmdir(lib.p / NEW)
    (lib.c / NEW).mkdir()
    r = no(win, "new_exists")
    assert r["s"] == "COPIES"
    os.rmdir(lib.c / NEW)
    s = win.app.call("event", {"do": "ask", **{k: win.e.public()["no"][-1][k] for k in ("old", "new", "why", "c")}})
    assert [n["why"] for n in s["no"]] == ["ev.unknown.list"]
    x = win.look()
    # And "other photos" is for the pair, whatever the reason; each is taken back by itself.
    s = win.app.call("event", {"do": "no", "id": x["id"], "k": x["offers"][0]["k"]})
    assert s["offers"] == [] and len(s["no"]) == 2
    other = next(n for n in s["no"] if not n["why"])
    s = win.app.call("event", {"do": "ask", **{k: other[k] for k in ("old", "new", "why", "c")}})
    assert len(s["offers"]) == 1 and [n["why"] for n in s["no"]] == ["ev.unknown.list"]
    s = win.app.call("event", {"do": "ask", **{k: s["no"][0][k] for k in ("old", "new", "why", "c")}})
    assert s["no"] == []


def test_asked_at_every_opening(win, lib):
    """The window has looked; then the event gets its new name; then a run is to begin."""
    assert win.look(*STEPS)["offers"] == []
    lib.rename()
    s = win.app.call("event", {"do": "look"})
    assert s["asked"] > s["over"]                           # "Start" waits for that number
    win.rest()
    x = win.e.public()
    assert x["over"] >= s["asked"] and [o["b"] for o in x["offers"]] == [NEW]
    first = x["id"]
    lib.rename("2025 Coast", "2025 Sea")
    s = win.app.call("event", {"do": "look"})
    assert s["asked"] > x["over"] and [o["b"] for o in s["offers"]] == [NEW]      # what is known stays on the page meanwhile
    win.rest()
    x = win.e.public()
    assert x["id"] != first and {o["b"] for o in x["offers"]} == {NEW, "2025 Sea"} and x["rev"] > s["rev"]
    # A press ends one that is still looking.
    s = win.app.call("event", {"do": "look"})
    assert win.press(x["id"], next(o["k"] for o in x["offers"] if o["b"] == NEW))["done"]
    assert win.e.public()["over"] >= s["asked"]


def test_nobody_waits_where_nothing_can_be_asked(win, lib, monkeypatch):
    monkeypatch.setattr(event_name.toolkit, "names_events", lambda f: False)
    s = win.app.call("event", {"do": "look"})
    assert s["over"] >= s["asked"] > 0
    monkeypatch.undo()


def lines_of(lib, n, days):
    """A list with a line for each of n folders, as the window's lists have them; with days each has one folder below it."""
    shutil.copy2(lib.m / OLD / "I_1.jxl", lib.home / "x.jxl")
    shutil.copy2(lib.s / OLD / "I_1.tif", lib.home / "x.tif")
    for d in (lib.s, lib.m, lib.p, lib.c):
        shutil.rmtree(d)
        d.mkdir()
    for k in range(n):
        for top, end in ((lib.s, "tif"), (lib.m, "jxl")):
            at = top / f"E{k:03}" / "Day 1" if days else top / f"E{k:03}"
            at.mkdir(parents=True)
            shutil.copy2(lib.home / f"x.{end}", at / f"a.{end}")
    f = lib.kit / "l.csv"
    h.write_list(f, [(lib.s / f"E{k:03}", lib.m / f"E{k:03}", 2, "tiff2jxl", "", "") for k in range(n)])
    h.save(lib.kit, {"LIST": {**h.masters(f), "last_mode_config": {"keep_folders": True}}})
    os.unlink(lib.kit / event_name.toolkit.STEPS)


def asked_of_the_command(win, monkeypatch):
    said, real = [], event_name.words
    monkeypatch.setattr(event_name, "words", lambda ask, **k: (said.append([s["source"] for s in ask["steps"]]), real(ask, **k))[1])
    return said


def opened(win):
    """The question before a run is opened: how long "Start" waits."""
    t = time.monotonic()
    s = win.app.call("event", {"do": "look"})
    until(lambda: win.e.public()["over"] >= s["asked"], 300)
    return time.monotonic() - t


def test_a_list_of_four_hundred_folders(win, lib, monkeypatch):
    """Nothing lies below any of them, so none can have got another name: the command, which takes a minute for that, is not asked."""
    lines_of(lib, 400, False)
    win.t.read()
    said = asked_of_the_command(win, monkeypatch)
    assert opened(win) < 15 and said == []
    x = win.look()
    assert said == [] and x["offers"] == x["not"] == x["rest"] == []


def test_a_list_of_folders_with_days(win, lib, monkeypatch):
    """Only the line in which a folder of JXLs has no folder of photos any more is asked about."""
    lines_of(lib, 60, True)
    win.t.read()
    said = asked_of_the_command(win, monkeypatch)
    opened(win)
    assert said == []
    os.rename(lib.s / "E005" / "Day 1", lib.s / "E005" / "Day one")
    opened(win)
    assert said == [[str(lib.s / "E005")]]
    x = win.e.public()
    assert [(o["a"], o["b"]) for o in (*x["offers"], *x["not"])] == [("Day 1", "Day one")]


def test_what_only_lacks_its_notes_stays_on_the_page(win, lib, monkeypatch):
    """Nothing is made again there, so nobody waits for it before a run; and it does not go away by that."""
    lib.rename()
    by_hand(lib)
    _, o = win.offer()
    assert o["notes"]
    said = asked_of_the_command(win, monkeypatch)
    opened(win)
    x = win.e.public()
    assert said == [] and [(y["notes"], y["b"]) for y in x["offers"]] == [(True, NEW)]
    lib.rename("2025 Coast", "2025 Sea")
    opened(win)
    x = win.e.public()
    assert len(said) == 1 and {y["b"] for y in x["offers"]} == {NEW, "2025 Sea"} and len({y["k"] for y in x["offers"]}) == 2
    assert win.press(x["id"], next(y["k"] for y in x["offers"] if y["b"] == NEW))["done"]


def test_steps_that_meet_are_asked_together(tmp_path):
    """A line that is left out must not be the one that stands in the way."""
    s, m = tmp_path / "S", tmp_path / "M"
    for d in (s / "A", s / "Fam" / "x", m / "A", m / "B", tmp_path / "F" / "x", tmp_path / "T" / "x", tmp_path / "N" / "x"):
        d.mkdir(parents=True)
    for d in (m / "A", m / "B", tmp_path / "F" / "x", tmp_path / "N" / "x"):
        (d / "a.jxl").write_bytes(b"x")
    step = lambda i, a, b, kind="masters": {"id": i, "kind": kind, "source": str(a), "output": str(b), "on": True}
    steps = [step("0", s, m), step("1", s / "Fam", tmp_path / "F"), step("2", tmp_path / "T", tmp_path / "N"), step("3", m, tmp_path / "C", "copies")]
    ask = {"steps": steps, "others": []}
    q = event_name.only_what_can(ask, True)
    assert [x["id"] for x in q["steps"]] == ["0", "1", "3"] and q["others"] == [{"source": str(tmp_path / "T"), "output": str(tmp_path / "N")}]
    q = event_name.only_what_can(ask, False)
    assert [x["id"] for x in q["steps"]] == ["0", "1", "2", "3"]
    shutil.rmtree(m / "B")
    assert event_name.only_what_can(ask, True) is None


# --- what is said after a press is so -------------------------------------------------------------------------------------

def test_a_master_in_the_middle_was_open(win, lib):
    """The next look asks the first and the last of a folder: this one it does not find, "Write down the new name" does."""
    lib.rename()
    id_, o = win.offer()
    f = lib.m / NEW / "I_2.jxl"
    cut(lib.kit, "            before = notes.pop(\"failed\", 0)\n", f"globals().setdefault('held_', open({str(f)!r}, 'rb'))")
    try:
        d = win.press(id_, o["k"])
    finally:
        cut(lib.kit, "")
    assert d["done"] and d["notes"].get("failed") == 1 and d["not_told"] == 1, d
    assert win.e.public()["offers"] == [] and "Write down the new name" in WORDS["ev.failed"]["en"] and "changed while" not in WORDS["ev.untold"]["en"]
    win.look("MASTERS")
    r = win.t.public()["results"]["MASTERS"]
    assert r["skip_moved"] == 1
    win.app.call("renamed", {"do": "write", "of": "sync", "name": "MASTERS", "at": r["at"], "n": 1})
    win.rest()
    assert win.app.renamed.public()["end"]["n"].get("mended") == 1


def test_photos_saved_long_before(win, lib):
    """Both had the new name by hand, and one photo was saved again since: it is not said that it changed just now."""
    at = lib.rename()
    by_hand(lib)
    tone(at / "I_2.tif")
    id_, o = win.offer()
    d = win.press(id_, o["k"])
    assert d["done"] and d["not_told"] == 1 and "saved again" in WORDS["ev.untold"]["en"]


def test_a_line_that_left_its_list(win, lib):
    """Its folder is there: it counts. Its folder is not: it stops nothing."""
    second = lib.lib / "Second"
    second.mkdir()
    jxl_places.add(jxl_places.of_line(["tiff"], "GONE", str(second), str(lib.m), 2, 1.0, 2.0))
    lib.rename()
    assert no(win, "other_line")["line"] == "other"
    os.rmdir(second)
    arrives(win, lib)


def test_an_error_after_a_press_leaves_nobody_waiting(win, lib, monkeypatch):
    """The folders have their name; whatever goes wrong with the notes of the window, it is not busy for good."""
    lib.rename()
    id_, o = win.offer()

    def broken(job, end):
        raise RuntimeError("no")
    monkeypatch.setattr(win.e, "over", broken)
    win.app.call("renamed", {"do": "write", "of": "event", "id": id_, "k": o["k"]})
    win.rest()
    assert not win.app.renamed.busy and not win.app.renamed.holds and event_name.routine.Lock().take(0)
    assert win.e.public()["offers"] == [] and lib.sync() == 0


@pytest.mark.parametrize("where", ["result", "forget", "thread"])
def test_an_error_anywhere_leaves_the_window_free(win, lib, monkeypatch, where):
    lib.rename()
    id_, o = win.offer()

    def broken(*a, **k):
        raise RuntimeError("no")
    if where == "thread":
        real = threading.Thread.start
        monkeypatch.setattr(threading.Thread, "start", lambda t: broken() if t.name == "renamed" else real(t))
        with pytest.raises(Problem, match="err.internal"):
            win.app.call("renamed", {"do": "write", "of": "event", "id": id_, "k": o["k"]})
        monkeypatch.undo()
        assert (lib.m / OLD).is_dir() and "open" not in event_name.notes(win.e.kit())
    else:
        monkeypatch.setattr(*((event_name.Press, "result") if where == "result" else (win.app.renamed, "_forget")), broken)
        win.app.call("renamed", {"do": "write", "of": "event", "id": id_, "k": o["k"]})
    until(lambda: not win.app.renamed.busy and not win.app.renamed.holds, 60)
    win.rest()
    assert event_name.routine.Lock().take(0) and (where == "thread" or lib.sync() == 0)

"""What the menu has set (gui/options.py, safe.py): one table with a class for every option and setting, one gate
of allowed words, and one voice that says it before a run.

| the settings of the scripts                                        | then                                                     |
|---|---|
| nothing in them, or what the scripts would do anyway               | nothing is said; a press goes on                          |
| set before the window opened                                       | said in the panel when it touches these photos, and done  |
| set between the page and the press                                 | nothing starts; the page plans again and says it          |
| ... heard of meanwhile by Compare, a look or "Show the command"    | the same: the page's sum is of what the page said         |
| ... before the scripts had answered at all                         | refused only when there is something to say               |
| set while a run works, or while one is being begun                 | the run keeps those of the press                          |
| the file is damaged at that moment                                 | refused, said, and then the scripts' own count            |
| another program holds the file, at the press or in a step of Sync  | nothing starts, and it is said; never "there is none"     |
| ... held when the window opened, and free since                    | asked again: the page says it before a press goes on      |
| another speed, another time to wait                                | no reason to stop                                         |
| thousands of TIFFs are open                                        | the press answers at once; they are read behind the page  |
| a script is changed by hand at its top                             | as a setting                                              |
"""
import importlib
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import test_gui_routine
from test_gui_make import Home
from test_gui_routine import app, go, look, play  # noqa: F401
from test_gui_safe import mine, noisy  # noqa: F401
from test_gui_today import app as sync  # noqa: F401
from test_gui_today import choose, job, kit, until, write_list  # noqa: F401
from test_gui_ways import opened, pytestmark  # noqa: F401

from gui import calls, compare, convert, engine, options, others, safe

ENC, DEC, TRA, REC = options.SCRIPTS


# --- the table -------------------------------------------------------------------------------------

def scripts():
    return [importlib.import_module(m) for m in options.SCRIPTS]


def test_every_option_and_every_setting_has_one_class():
    """A new option needs a decision: page, own, care, menu or never; and what is said of it, or that nothing is."""
    twice = lambda l: sorted({x for x in l if l.count(x) > 1})
    parsers = [m.build_parser()._actions for m in scripts()]
    known, there = [x for l in options.OPTIONS.values() for x in l], {s for a in parsers for x in a for s in x.option_strings if s.startswith("--")}
    assert (sorted(there - set(known)), sorted(set(known) - there), twice(known)) == ([], [], [])
    known, there = [x for l in options.SETTINGS.values() for x in l], {n for m in scripts() for n in m._OVERLAY_SETTINGS}
    assert (sorted(there - set(known)), sorted(set(known) - there), twice(known)) == ([], [], [])
    known, there = [*options.STANDS_FOR, *options.ALONE, *options.QUIET], {x.dest for a in parsers for x in a}
    assert (sorted(there - set(known)), sorted(set(known) - there), twice(known)) == ([], [], [])
    assert set(options.SENT) <= {x for k in ("page", "own", "menu") for x in options.OPTIONS[k]}
    assert not [f for f in (*options.OPTIONS["never"], *options.OPTIONS["care"], "--delete-source", "--delete-skipped", "--sync") if f in options.SENT]


def test_every_value_of_a_setting_has_its_sentence_or_is_none():
    """What the scripts take for a setting that changes the files: each value is said, or named here as nothing to say."""
    quiet = {("ENCODE_TAG_MODE", "xmp"), ("ON_DOWNGRADE", "skip")}      # (the old name of the usual one; what "ask" becomes where nobody is asked)
    for m in scripts():
        for n, spec in m._OVERLAY_SETTINGS.items():
            if options.CLASS[n] != "files":
                continue
            usual = m._SETTINGS_OVERLAY["script"][n]
            for v in spec[1:] if spec[0] == "choice" else (True, False) if spec[0] == "bool" else [("Else",) if spec[0] == "strs" else 7 if spec[0] == "int" else "Else"]:
                assert options.word(n, v) or v == usual or (n, v) in quiet or n in ("ON_SCAN",) and v == "copy", (m.__name__, n, v)
    from gui import parts
    words = parts.words()
    said = {w for x in options.SAYS.values() for w in x.values()} | {"scans.raw.at", "scans.raw.kept", "scans.list.kept", "scans.d", "scans.0", "scans.same", "eight.0", "eight.same", "eight.d", "back.8", "note.software.scan"}
    assert not [w for w in said if "mn." + w not in words]
    text = (ROOT / "gui/options.py").read_text("utf-8")
    alone = text[text.index("ALONE = {"):text.index("ONLY_IF = {")]
    assert not [w for k in __import__("re").findall(r'\["([a-z_.0-9]+)"|_only\("([a-z_.]+)"', alone) for w in k if w and "mn." + w not in words]


# --- the gate --------------------------------------------------------------------------------------------

def test_the_gate_knows_only_what_the_window_says():
    base = ["python", "x.py", "--serve", "--mode", "0"]
    assert engine.check(base) == base
    flags = {s for m in scripts() for a in m.build_parser()._actions for s in a.option_strings}
    for f in flags - set(options.SENT):
        for bad in ([f], [f, "x"], [f + "=x"]):
            with pytest.raises(engine.Refused):
                engine.check(base + bad)
    for bad in ("--no-verify", "--no-md5", "--undated-other-scene", "--new-export", "--allow-incomplete-groups", "--exiftool-ignore-minor", "--strip", "--dist", "--effort=9", "--nobody-knows", "-x", "--mode=8", "--child"):
        with pytest.raises(engine.Refused):
            engine.check(base + [bad])
    for bad in (["--mode", "8"], ["--thumbnail-mode", "exclude"], ["--on-scan", "copy"], ["--mode"], ["--eight-bit-distance", "2"]):
        with pytest.raises(engine.Refused):
            engine.check(["python", "x.py", *bad])
    with pytest.raises(engine.Refused):                               # (only where the packed program begins)
        engine.check(["python", "x.py", "--child", "share"])
    engine.check(["jxl-photo.exe", "--child", "share", "D:\\x", "4", "jxl_tiff_encoder.py", "--serve"])


def every_line():
    """What Convert and Compare can hand to a script: each work, each kind of photo, each choice."""
    class It:
        w, h, id, treat, bits, stored = 6000, 4000, "x", "", 16, ""

        def __init__(self, kind):
            self.kind = kind
    for task, usual in convert.DEFAULTS.items():
        some = [{}]
        for k, values in {"d": (0, 0.1, 1.0, 25), "e": (1, 9), "verify": (True, False), "scan": (None, 0, 0.5), "format": ("jxl", "jpeg", "png"), "quality": (40, 100), "long": (0, 320, 3072, 20000),
                          "sharpen": ("none", "screen", "print"), "icc": ("srgb", "own", "adobe"), "bits": (0, 8, 16), "pack": ("", "zip", "lzw", "none")}.items():
            if k in usual:
                some = [{**o, k: v} for o in some for v in values] if len(some) < 3000 else [{**o, k: values[n % len(values)]} for n, o in enumerate(some)]
        for o in some:
            o = convert.clean_options(task, o)
            for kind in ("tiff", "jpeg", "png", "jxl") if task != "pack" else ("jpeg",):
                for every in (False, True):
                    yield from convert.steps(task, o, It(kind), every)


def test_the_gate_lets_all_of_the_window_through():
    n = 0
    for script, opts in every_line():
        engine.check(engine.start(script, 1) + ["--serve", *opts])
        n += 1
    assert n > 10000
    for d in compare.STOPS:
        for as_asked in (True, False):
            engine.check(engine.start(engine.ENCODER, 4) + ["--serve", *engine.encoder_opts(d, 7, as_asked=as_asked)])
        for k in ({"as_asked": True}, {"icc": "C:\\a.icc", "long_side": 320, "sharpen": "print", "shrinks": True}):
            engine.recompress_cmd("C:\\a\\b.jxl", "C:\\out", d, 7, **k)


# --- what lets a file be written over, taken away or judged less strictly ---------------------------------------

WORST = {"--undated-other-scene": "replace", "--provenance": "content", "--new-export": "replace", "--on-imperfect": "all", "--on-left-out": "send", "--on-content-out": "send", "--on-failed": "send",
         **dict.fromkeys(("--on-downgrade", "--on-regeneration", "--on-unknown", "--on-scan", "--jbrd-policy"), "convert")}
SAVED = {"--undated-other-scene": {"last_undated_other_scene": "replace"}, "--provenance": {"last_provenance": "content"}, "--no-overwrite-guard": {"last_overwrite_guard": False}, "--no-adopt-scan": {"last_adopt_scan": False},
         "--delete-confirm-off": {"last_advanced_options": {"delete_source": True, "sync": True}}, "--delete-skipped": {"last_delete_skipped": True}}
ALL_DIRS = {"tiff2jxl": ("tiff", "jxl", "jxl_tiff_encoder"), "jpeg2jxl": ("jpeg", "jxl", "transcode_lossless"), "jxl2tiff": ("jxl", "tiff", "jxl_tiff_decoder"), "jxl2jpeg": ("jxl", "jpeg", "jxl_to_jpeg_lossless"), "jxl2jxl": ("jxl", "jxl", "jxl_recompress")}


def test_the_table_of_what_is_dangerous_is_whole():
    import jxl_photo as wizard
    loose, doors = set(options.LOOSE), {"door", "card", "idle"}
    assert {*options.OPTIONS["never"], *options.OPTIONS["care"], "--delete-source", "--delete-skipped", "--sync"} <= loose
    assert {f for o in wizard.REGISTRY if o.danger for f in (o.flag, *o.extra_flags)} <= loose
    assert {d for x in options.LOOSE.values() for d in x} <= doors and not [f for f, (typed, _) in options.LOOSE.items() if typed == "idle"]
    assert [f for f in loose if f.startswith(options.DOOR)] == [f for f in loose if options.LOOSE[f][0] == "door"]
    for m in scripts():                                               # the settings file: no guard of the scripts is taken from it
        assert not set(m._OVERLAY_SAFETY_SETTINGS) & set(m._OVERLAY_SETTINGS) and "UNDATED_OTHER_SCENE" in m._OVERLAY_SAFETY_SETTINGS
    assert "VERIFY_STAGING_COPY" in options.SAYS and options.CLASS["VERIFY_STAGING_COPY"] == "files"


def test_each_of_them_at_each_door(sync, kit, monkeypatch):  # noqa: F811
    """option x door: typed as an expert flag, ticked or saved in the menu, and the settings file. What the table says is what the window does."""
    import jxl_photo as wizard
    monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
    parsers, asked = {d: {s for a in importlib.import_module(options.DIRECTIONS[d]).build_parser()._actions for s in a.option_strings} for d in ALL_DIRS}, []
    for d, (o, t, how) in ALL_DIRS.items():
        write_list(kit.folder / f"{d}.csv", [(kit.lib / "2024", "", 1, d)], ("Source", "Destination", "Mode", "Direction"))
        plain = job(o, t, kit.folder / f"{d}.csv", how)
        plain.pop("last_overwrite_guard", None)
        kit.presets[f"{d} plain"] = plain
        for f, (typed, ticked) in options.LOOSE.items():
            if f not in parsers[d]:
                continue
            small = {"sync": True, **({"resize_mode": "long", "resize_value": 640} if f.startswith("--rederive") else {})}      # (that is about smaller copies)
            kit.presets[f"{d} {f} typed"] = {**plain, "last_advanced_options": small, "last_expert_flags": f"{f} {WORST.get(f, '')}".strip()}
            asked.append((d, f, "typed", typed))
            where, _, key = next((x.legacy_key for x in wizard.REGISTRY if x.flag == f and d in x.directions and x.legacy_key), "").partition(".")
            more = SAVED.get(f) or key and {{"advanced": "last_advanced_options", "extra": "last_extra_options"}[where]: {**(small if where == "advanced" else {}), key: WORST.get(f, True)}}
            if more:
                kit.presets[f"{d} {f} ticked"] = {**plain, **more}
                asked.append((d, f, "ticked", ticked))
    kit.presets["unseen"] = {**kit.presets["tiff2jxl plain"], "last_provenance": "adopt", "last_adopt_scan": False}
    kit.save()
    p, says = choose(sync), {}
    assert p["unseen"]["also"]["own"] == [["same.adopt"]]             # (saved so by an old version: it is never replayed without the comparison)
    for d, f, how, _ in asked:
        x = p[f"{d} {f} {how}"]
        assert p[f"{d} plain"]["why"] == [] and p[f"{d} plain"]["guard"] and p[f"{d} plain"]["also"]["own"] == []
        what = "door" if x["why"] else "card" if not x["guard"] or (x["also"] or {}).get("own") else "idle"
        says.setdefault((f, how), set()).add(what)
        if how == "typed" and x["why"]:
            assert x["bad_flags"] == [f] or f in ("--delete-source", "--delete-skipped"), x
    for d, f, how, want in asked:                                     # (where it does nothing in a direction there is nothing to say of it there)
        assert says[f, how] - {"idle"} == {want} - {"idle"} and (want != "door" or says[f, how] == {"door"}), (f, how, want, says[f, how])
    assert len(asked) > 90 and {f for _, f, _, _ in asked} >= set(options.LOOSE) - {"--clear-icc-cache"}
    assert p["tiff2jxl --undated-other-scene typed"]["why"] == ["today.why.flags"]
    with pytest.raises(calls.Problem):
        sync.call("look", {"names": ["tiff2jxl --undated-other-scene typed"]})
    # ... and the settings file: all of the guards in it, and nothing of a card changes but what has its sentence.
    file = {m.__name__: {**dict.fromkeys(m._OVERLAY_SAFETY_SETTINGS, "replace"), "OVERWRITE_GUARD": False, "DELETE_SOURCE": True, "VERIFY_STAGING_COPY": False} for m in scripts()}
    (kit.folder / ".jxl_script_settings.json").write_text(json.dumps(file), "utf-8")
    p = choose(sync)
    for d in ALL_DIRS:
        assert (p[f"{d} plain"]["why"], p[f"{d} plain"]["guard"], p[f"{d} plain"]["also"]) == ([], True, {"own": [], "menu": [["not_compared"]], "new": [], "door": []})
    assert {x[2] for x in sync.today.public()["menu"]["ignored"]} == {"safety"}


def test_a_guard_that_is_off_in_the_script_itself(sync, kit):  # noqa: F811
    """Set by hand at its top: what writes over the only copy of a photo does not start, and the card does not call an open guard shut."""
    f = kit.folder / "jxl_tiff_encoder.py"
    s = f.read_text("utf-8")
    kit.presets["MASTERS"].pop("last_overwrite_guard", None)
    kit.save()
    assert choose(sync)["MASTERS"]["guard"]
    f.write_text(s.replace('\nUNDATED_OTHER_SCENE = "refuse"', '\nUNDATED_OTHER_SCENE = "replace"'), "utf-8")
    p = choose(sync)["MASTERS"]
    assert (p["why"], p["bad_flags"]) == (["today.why.script"], ["UNDATED_OTHER_SCENE"])
    f.write_text(s.replace("\nOVERWRITE_GUARD = True", "\nOVERWRITE_GUARD = False"), "utf-8")
    p = choose(sync)["MASTERS"]
    assert (p["why"], p["guard"]) == ([], False)


# --- what is said, and when ------------------------------------------------------------------------------

def folder(tmp_path, *names):
    """raw: a scan straight from the scanner; done: a finished one; two: a TIFF of two pages; plain: none of them."""
    from PIL import Image, ImageCms
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    t = tmp_path / "Trip"
    t.mkdir()
    for n in names or ("raw", "done", "two", "plain"):
        if n.startswith("jpg"):
            Image.fromarray((noisy(len(n)) >> 8).astype("uint8")).save(t / f"{n}.jpg", quality=95)
            continue
        with tifffile.TiffWriter(t / f"{n}.tif") as w:
            for k in range(2 if n == "two" else 1):
                w.write(noisy(k + len(n)), photometric="rgb", software="SilverFast 8" if n in ("raw", "done") else "Other", iccprofile=None if n == "raw" else srgb)
    return t


Q = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0.1, "e": 1, "verify": False}, "way": None}
wait = lambda f, s=30: next((True for _ in range(s * 20) if f() or time.sleep(0.05)), False)
sets = lambda **k: json.dumps({ENC: k})


def ready(a, q=Q):
    assert wait(lambda: a.col.done)
    return a.call("plan", q)


def made(tmp_path):
    return {f.name: engine.probe.ask(op="what", file=str(f))["distance"] for f in sorted((tmp_path / "Trip - JXL masters").glob("*.jxl"))}


def test_what_the_menu_has_set_is_said_before_the_run(mine, tmp_path):  # noqa: F811
    t = folder(tmp_path)
    mine.settings.write_text(sets(SCAN_SCOPE="raw", MULTIPAGE_TIFF_MODE="ignore", ENCODE_TAG_MODE="title", CJXL_TIMEOUT=900), "utf-8")
    a = mine()
    opened(a, t)
    p = ready(a)
    assert p["menu"] == [["scans.raw", "", 1], ["pages.first", "", 1], ["note.title", "", 0]] and p["scans"]["n"] == 1
    a.call("run", {**Q, "seen": p["sign"]})
    a.run.wait(90)
    assert made(tmp_path) == {"done.jxl": 0.1, "plain.jxl": 0.1, "raw.jxl": 0, "two.jxl": 0.1}
    for f in (*t.glob("*.tif"), *(tmp_path / "Trip - JXL masters").glob("*.jxl")):      # photos it does not touch: not a word
        f.name == "plain.tif" or f.unlink()
    opened(a, t)
    assert [x[0] for x in ready(a)["menu"]] == ["note.title"]


RAW = "SCAN_SCOPE", "raw", ["scans.raw", "", 1]


@pytest.mark.parametrize("name,value,said,heard", [(*RAW, ""), (*RAW, "command"), (*RAW, "plan"), (*RAW, "compare"), ("SCANNER_SOFTWARE", ["VueScan"], ["scans.list", "", 1], ""),
                                                   ("MULTIPAGE_TIFF_MODE", "ignore", ["pages.first", "", 1], ""), ("ENCODE_TAG_MODE", "off", ["note.off", "", 0], "")])
def test_set_between_the_page_and_the_press(mine, tmp_path, name, value, said, heard):  # noqa: F811
    """Whoever has heard of it meanwhile: nothing starts by a page that did not say it."""
    a = mine()
    opened(a, folder(tmp_path, "done", "two"))
    p = ready(a)
    assert p["menu"] == [] and p["scans"]["d"] == 0
    mine.settings.write_text(sets(**{name: value}), "utf-8")
    if heard == "command":
        a.call("command", Q)
    elif heard == "plan":
        a.call("plan", Q)                                             # its answer never came to the page
    elif heard == "compare":
        safe.ask(a)
    wait(lambda: a.col.done)
    with pytest.raises(calls.Problem, match="run.changed") as e:
        a.call("run", {**Q, "seen": p["sign"]})
    assert "set" in e.value.detail.split(",") and a.run is None and not (tmp_path / "Trip - JXL masters").exists()
    p = ready(a)
    assert said in p["menu"]
    a.call("run", {**Q, "seen": p["sign"]})
    a.run.wait(90)
    assert a.run.public()["ok"] == 2


@pytest.mark.parametrize("name,value", [("SCAN_SCOPE", "all"), ("ENCODE_TAG_MODE", "history"), ("THUMBNAIL_DROP_SOFTWARE", ["Capture One"]), ("SCAN_DISTANCE", 0), ("CJXL_TIMEOUT", 1234), ("CJXL_DISTANCE", 3), ("NOBODY", 1), ("OVERWRITE", True)])
def test_no_change_is_none(mine, tmp_path, name, value):  # noqa: F811
    """What the script would do anyway, what only takes longer, what the page asks by itself, and what the scripts never take from the file."""
    a = mine()
    opened(a, folder(tmp_path, "plain"))
    p = ready(a)
    mine.settings.write_text(sets(**{name: value}), "utf-8")
    a.call("run", {**Q, "seen": p["sign"]})
    a.run.wait(60)
    assert a.run.public()["ok"] == 1 and a.col.done and a.about["menu"]["there"]


@pytest.mark.parametrize("was", ["", "raw"])
def test_damaged_at_that_moment(mine, tmp_path, was):  # noqa: F811
    """The scripts go by their own values then: that is said, and nothing starts by a page that did not know."""
    if was:
        mine.settings.write_text(sets(SCAN_SCOPE=was), "utf-8")
    a = mine()
    opened(a, folder(tmp_path, "done"))
    p = ready(a)
    mine.settings.write_text(sets(SCAN_SCOPE="raw")[:20], "utf-8")
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**Q, "seen": p["sign"]})
    assert a.about["menu"]["damaged"]
    p = ready(a)
    assert p["menu"] == [] and p["scans"]["d"] == 0 and p["scans"]["n"] == 1
    a.call("run", {**Q, "seen": p["sign"]})
    a.run.wait(60)
    assert made(tmp_path) == {"done.jxl": 0}


def test_while_a_run_works_or_is_being_begun(mine, tmp_path, monkeypatch):  # noqa: F811
    """All of a run goes by the settings of its press, also the encoder that starts last; and what comes
    between the question and the first photo is seen."""
    a = mine()
    opened(a, folder(tmp_path, "done", "jpg1", "jpg22"))
    q = {**Q, "kinds": ["tiff", "jpeg"], "opts": {**Q["opts"], "lanes": 1}}
    p, real = ready(a, q), convert.plan_of

    def late(*x_, **k):
        x = real(*x_, **k)
        mine.settings.write_text(sets(SCAN_SCOPE="raw"), "utf-8")
        return x
    monkeypatch.setattr(convert, "plan_of", late)
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**q, "seen": p["sign"]})
    monkeypatch.setattr(convert, "plan_of", real)
    mine.settings.unlink()
    p = ready(a, q)
    serve, begun = engine.Serve, []

    def slow(script, *x, **k):
        if not begun:
            mine.settings.write_text(sets(SCAN_SCOPE="raw", ENCODE_TAG_MODE="off"), "utf-8")
        begun.append(script)
        return serve(script, *x, **k)
    monkeypatch.setattr(engine, "Serve", slow)
    a.call("run", {**q, "seen": p["sign"]})
    assert a.call("menu_set", {})["own"]["changed"] == []              # (it is not asked beside a run)
    assert wait(lambda: begun)
    time.sleep(0.2)
    safe.ask(a)                                                       # Compare asks in the middle of it: the photos of the run stay what they were to it
    assert a.unsettled and a.col.done and next(i for i in a.col.items if i.kind == "tiff").treat == "scan"
    a.run.wait(90)
    assert begun and made(tmp_path)["done.jxl"] == 0 and a.run.public()["ok"] == 3
    for f in (tmp_path / "Trip - JXL masters").iterdir():
        f.unlink()
    a.call("plan", q)
    assert [x[0] for x in ready(a, q)["menu"]] == ["scans.raw", "note.off"] and not a.unsettled


def test_drawn_before_the_scripts_had_answered(mine, tmp_path):  # noqa: F811
    """With nothing set the first press is not lost; with something it is, for the page had not said it."""
    for set_, stops in ((None, False), (sets(MULTIPAGE_TIFF_MODE="ignore"), True)):
        if set_:
            mine.settings.write_text(set_, "utf-8")
        a = mine()
        t = tmp_path / str(stops)
        t.mkdir()
        opened(a, folder(t, "two"))
        about, a.about = a.about, None
        p = ready(a)
        a.about = about
        if stops:
            with pytest.raises(calls.Problem, match="run.changed"):
                a.call("run", {**Q, "seen": p["sign"]})
        else:
            a.call("run", {**Q, "seen": p["sign"]})
            a.run.wait(60)
            assert a.run.public()["ok"] == 1
        engine.probe.rest()


def test_thousands_of_photos_are_read_behind_the_page(mine, tmp_path, monkeypatch):  # noqa: F811
    """The press is answered while they are read; until then nothing is said of scans that nobody knows."""
    a = mine()
    opened(a, folder(tmp_path))
    p, real, gate = ready(a), engine.Probe.ask, threading.Event()

    def held(self, **q):
        if q["op"] == "kinds":
            gate.wait(60)
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", held)
    mine.settings.write_text(sets(SCAN_SCOPE="raw"), "utf-8")
    try:
        with pytest.raises(calls.Problem, match="run.changed"):
            a.call("run", {**Q, "seen": p["sign"]})
        assert not a.col.done
        p = a.call("plan", Q)
        assert p["looking"] and p["scans"]["n"] == 0 and p["menu"] == [["scans.raw", "", 0]] and p["todo"] == 4
        mine.settings.write_text(sets(SCAN_SCOPE="all", SCANNER_SOFTWARE=["Nobody"]), "utf-8")      # and once more, while they are read
        assert safe.ask(a)
    finally:
        gate.set()
    p = ready(a)
    assert a.col._reading == 0 and not p["looking"] and p["menu"] == [["scans.list", "", 2]] and p["scans"]["n"] == 0


@pytest.mark.parametrize("task,opts", [("srgb", {"format": "png", "bits": 16}), ("srgb", {"format": "jpeg"}), ("phone", {"format": "jpeg"})])
def test_the_settings_do_not_reach_the_passing_jxl(mine, tmp_path, task, opts):  # noqa: F811
    """A copy is made from a JXL that nobody keeps: whatever the menu says of film scans and of the note, that one is without
    loss and has no note. So the copy is as usual, and the page has nothing to say."""
    import imagecodecs
    t, q, got = folder(tmp_path, "raw", "done", "plain"), {"task": task, "kinds": ["tiff"], "opts": opts, "way": None}, {}
    for f in t.glob("*.tif"):
        tifffile.tiffcomment(f, "A caption")
    for name, s in {"usual": {}, "scans": {"SCAN_DISTANCE": 2}, "same": {"SCAN_DISTANCE": None}, "title": {"ENCODE_TAG_MODE": "title"}, "software": {"ENCODE_TAG_MODE": "software"}, "comment": {"ENCODE_TAG_MODE": "comment"}}.items():
        mine.settings.write_text(sets(**s), "utf-8")
        engine.probe.rest()
        a = mine()
        opened(a, t)
        p = ready(a, q)
        assert p["menu"] == []
        a.call("run", {**q, "seen": p["sign"]})
        a.run.wait(120)
        assert a.run.public()["ok"] == 3, a.run.public()
        tags = json.loads(subprocess.run(["exiftool", "-j", "-Description", "-UserComment", "-Software", "-ImageDescription", p["out"]], capture_output=True, check=True).stdout)
        got[name] = {Path(x.pop("SourceFile")).name: (x, imagecodecs.imread(f).tobytes()) for x in tags for f in [str(x["SourceFile"])]}
        for f in Path(p["out"]).iterdir():
            f.unlink()
    assert len(got["usual"]) == 3 and "A caption" in str(got["usual"]) and "cjxl" not in str([x for x, _ in got["usual"].values()])
    for name, files in got.items():
        assert files == got["usual"], name


def test_two_settings_that_hide_each_other(mine, tmp_path):  # noqa: F811
    """Each of them could be taken back and nothing would be other: the page names both, and the finished scan is made at 0.1."""
    mine.settings.write_text(sets(SCAN_SCOPE="raw", SCANNER_SOFTWARE=["VueScan"]), "utf-8")
    a = mine()
    opened(a, folder(tmp_path, "done"))
    p = ready(a)
    assert p["menu"] == [["scans.raw", "", 1], ["scans.list", "", 1]] and p["scans"]["n"] == 0
    a.call("run", {**Q, "seen": p["sign"]})
    a.run.wait(60)
    assert made(tmp_path) == {"done.jxl": 0.1}


def test_no_pair_of_them_is_silent(tmp_path, monkeypatch):
    """Every two and three of those by which a TIFF is read: something is named exactly where another thing comes out."""
    import itertools
    en, n = importlib.import_module(ENC), 0
    t = folder(tmp_path)
    for name, soft in (("small", "SilverFast 8"), ("small2", "Other")):
        with tifffile.TiffWriter(t / f"{name}.tif") as w:
            w.write(noisy(1), photometric="rgb", software=soft)
            w.write((noisy(2)[::4, ::4] >> 8).astype("uint8"), photometric="rgb", subfiletype=1)
    values = {"SCAN_SCOPE": ["raw"], "SCANNER_SOFTWARE": [("Other",), ("VueScan",)], "MULTIPAGE_TIFF_MODE": ["ignore", "skip", "split_all"], "THUMBNAIL_MODE": ["scans", "exclude", "include"], "THUMBNAIL_DROP_SOFTWARE": [("Other",), ("SilverFast",)]}
    info, usual = {f: en._analyze_tiff_pages(f) for f in sorted(t.glob("*.tif"))}, {k: getattr(en, k) for k in values}
    what = lambda f: (en._scan_distance_applies(en._scan_kind(info[f][2])), en._planned_page_names(f.stem, info[f][0], info[f][1], page_info=info[f][2]))
    was = {f: what(f) for f in info}
    for r in (1, 2, 3):
        for names in itertools.combinations(values, r):
            for vals in itertools.product(*(values[k] for k in names)):
                with monkeypatch.context() as m:
                    for k, v in zip(names, vals):
                        m.setattr(en, k, v)
                    for f, (real, small, i) in info.items():
                        named = options.touched(en, i, real, small, f.stem, [(k, usual[k]) for k in names])
                        assert bool(named) == (what(f) != was[f]) and set(named) <= set(names), (names, vals, f.name)
                        assert all(getattr(en, k) == v for k, v in zip(names, vals))
                        n += 1
    assert n > 500


def test_a_copy_to_another_drive_that_is_not_compared(mine, tmp_path):  # noqa: F811
    """It is a check that is off, and no matter of speed: said where files are finished in a folder of their own first."""
    a = mine()
    opened(a, folder(tmp_path, "plain"))
    (tmp_path / "staging").mkdir()
    for more, said in (({}, []), ({"TEMP2_DIR": str(tmp_path / "staging")}, [["not_compared", "", 0]])):
        mine.settings.write_text(sets(VERIFY_STAGING_COPY=False, **more), "utf-8")
        a.call("menu_set", {})
        p = ready(a)
        assert p["menu"] == said and a.about["menu"]["said"][0] == ["files", ["not_compared"]]


class Held:
    """The settings file open in another program that lets nobody else in."""

    def __init__(self, f):
        import ctypes
        from ctypes import wintypes as w
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateFileW.restype, self.k.CreateFileW.argtypes = w.HANDLE, [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
        self.k.CloseHandle.argtypes = [w.HANDLE]
        self.f = str(f)

    def __enter__(self):
        self.h = self.k.CreateFileW(self.f, 0x80000000, 0, None, 3, 0, None)
        with pytest.raises(OSError):
            open(self.f, "rb")

    def __exit__(self, *_):
        self.k.CloseHandle(self.h)


@pytest.mark.skipif(sys.platform != "win32", reason="another program holds a file so on Windows only")
def test_the_file_is_held_by_another_program(mine, tmp_path, monkeypatch):  # noqa: F811
    """By the user's own list both are scans. Whoever took "can't be read" for "there is none" made one of them at 0.1."""
    mine.settings.write_text(sets(SCANNER_SOFTWARE=["SilverFast", "Other"]), "utf-8")
    a, out = mine(), tmp_path / "Trip - JXL masters"
    opened(a, folder(tmp_path, "done", "plain"))
    p = ready(a)
    assert p["scans"]["n"] == 2
    with Held(mine.settings):
        for what in ("run", "command"):
            with pytest.raises(calls.Problem, match="err.menu_file"):
                a.call(what, {**Q, "seen": p["sign"]})
        assert a.call("plan", Q)["sign"] == p["sign"]                 # (the page stays: nothing is known to be other)
    real = convert.plan_of

    def late(*x, **k):                                                # held only from the question on: when the run takes its copy
        r = real(*x, **k)
        a.held = Held(mine.settings)
        a.held.__enter__()
        return r
    monkeypatch.setattr(convert, "plan_of", late)
    with pytest.raises(calls.Problem, match="err.menu_file"):
        a.call("run", {**Q, "seen": p["sign"]})
    a.held.__exit__()
    monkeypatch.setattr(convert, "plan_of", real)
    assert a.run is None and not out.exists()
    a.call("run", {**Q, "seen": p["sign"]})
    a.run.wait(60)
    assert made(tmp_path) == {"done.jxl": 0, "plain.jxl": 0}


@pytest.mark.skipif(sys.platform != "win32", reason="another program holds a file so on Windows only")
def test_held_when_the_window_opened(mine, tmp_path):  # noqa: F811
    """The page says that it can't be read; free again, with the same size and date, it is no longer what the page said."""
    mine.settings.write_text(sets(SCANNER_SOFTWARE=["Nobody"]), "utf-8")
    with Held(mine.settings):
        a = mine()
        a.about_known.wait(60)
        opened(a, folder(tmp_path, "done"))
        p = ready(a)
        assert a.about["menu"]["damaged"] and a.about["menu"]["unread"] and p["scans"]["n"] == 1
        with pytest.raises(calls.Problem, match="err.menu_file"):
            a.call("run", {**Q, "seen": p["sign"]})
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**Q, "seen": p["sign"]})
    p = ready(a)
    assert not a.about["menu"]["damaged"] and p["scans"]["n"] == 0 and p["menu"] == [["scans.list", "", 1]]


def test_another_value_with_the_same_size_and_date(mine, tmp_path):  # noqa: F811
    import os
    a_, b_ = sets(SCAN_SCOPE="all"), sets(SCAN_SCOPE="raw")
    mine.settings.write_text(a_, "utf-8")
    s = os.stat(mine.settings)
    a = mine()
    opened(a, folder(tmp_path, "done"))
    p = ready(a)
    mine.settings.write_text(b_, "utf-8")
    os.utime(mine.settings, ns=(s.st_atime_ns, s.st_mtime_ns))
    assert len(a_) == len(b_) and os.stat(mine.settings).st_mtime_ns == s.st_mtime_ns
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**Q, "seen": p["sign"]})


@pytest.mark.skipif(sys.platform != "win32", reason="another program holds a file so on Windows only")
def test_sync_starts_nothing_while_the_file_is_held(app, play):  # noqa: F811
    from gui import toolkit
    f = play.folder / toolkit.SETTINGS
    f.write_text(sets(SCAN_SCOPE="raw"), "utf-8")
    look(app)
    n = len(play.started)
    with Held(f):
        assert go(app)["over"] == {"key": "over.menu_file", "step": "MASTERS"} and len(play.started) == n
        app.today.read()                                              # what the page shows was read while it was held
        assert go(app)["over"]["key"] == "over.menu_file" and len(play.started) == n
    f.unlink()
    f.mkdir()                                                         # (a folder of that name is no settings file, for the scripts neither)
    from gui import routine
    assert routine.settings_now(str(play.folder)) == ("", b"{}")


def test_a_script_changed_by_hand(mine, tmp_path):  # noqa: F811
    a = mine()
    opened(a, folder(tmp_path, "done"))
    p, f = ready(a), mine.src / "jxl_tiff_encoder.py"
    f.write_text(f.read_text("utf-8").replace('\nSCAN_SCOPE = "all"', '\nSCAN_SCOPE = "raw"'), "utf-8")
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**Q, "seen": p["sign"]})
    p = ready(a)
    assert p["scans"]["n"] == 0 and a.about["menu"]["changed"] == []


def test_tiffs_that_are_left_out_have_their_reason(mine, tmp_path):  # noqa: F811
    """The encoder would pass over them without a file: the page names them instead of trying."""
    mine.settings.write_text(sets(MULTIPAGE_TIFF_MODE="skip"), "utf-8")
    a = mine()
    opened(a, folder(tmp_path, "two", "plain"))
    for q in (Q, {**Q, "task": "srgb", "opts": {"format": "jpeg"}}, {**Q, "task": "light", "opts": {"d": 1}}):
        p = ready(a, q)
        assert (p["todo"], [(x["name"], x["why"]) for x in p["notfor"]]) == (1, [("two.tif", "why.pages_skipped")]) and ["pages.out", "", 1] in p["menu"]


def test_a_scan_that_comes_back_in_pieces(mine, tmp_path):  # noqa: F811
    """Its pages are not joined then, so nothing about them tells that they are pages: said whenever TIFFs are made of JXLs."""
    a = mine()
    opened(a, folder(tmp_path, "two"))
    a.call("run", {**Q, "seen": ready(a)["sign"]})
    a.run.wait(60)
    opened(a, tmp_path / "Trip - JXL masters")
    q = {"task": "tiff", "kinds": ["jxl"], "opts": {}, "way": None}
    ready(a, q)
    assert wait(lambda: not a.call("plan", q)["reading"])
    p = a.call("plan", q)
    assert (p["todo"], p["menu"]) == (1, [])
    mine.settings.write_text(json.dumps({DEC: {"RECONSTRUCT_MULTIPAGE": False}}), "utf-8")
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**q, "seen": p["sign"]})
    assert wait(lambda: not a.call("plan", q)["reading"])
    p = a.call("plan", q)
    assert p["menu"] == [["back.apart", "", 0]] and p["todo"] == 2, p


def test_the_part_of_settings(mine, tmp_path):  # noqa: F811
    s = {ENC: {"SCAN_SCOPE": "raw", "OVERWRITE": True, "NOBODY": 1, "CJXL_EFFORT": 99, "CJXL_TIMEOUT": 60, "THUMBNAIL_MODE": "auto", "CJXL_DISTANCE": 0.3}, REC: {"SCAN_SCOPE": "raw"}, TRA: {"DELETE_SOURCE": True}}
    mine.settings.write_text(json.dumps(s), "utf-8")
    a = mine()
    m = a.call("menu_set", {})["own"]
    assert m["changed"] == [[ENC, "SCAN_SCOPE", "raw", "all"], [ENC, "CJXL_TIMEOUT", 60, m["changed"][1][3]], [ENC, "CJXL_DISTANCE", 0.3, 0.1 if m["changed"][2][3] == 0.1 else m["changed"][2][3]], [REC, "SCAN_SCOPE", "raw", "all"]]
    assert m["said"] == [["files", ["scans.raw"]], ["speed", None], ["asked", None], ["files", ["scans.raw.kept"]]]
    assert m["ignored"] == [[ENC, "OVERWRITE", "safety"], [ENC, "NOBODY", "unknown"], [ENC, "CJXL_EFFORT", "value"], [TRA, "DELETE_SOURCE", "safety"]]
    assert not a.about["unsafe"] and a.PLACES["menu_file"].find(a, {}) == str(mine.settings) == m["file"]
    mine.settings.unlink()                                            # taken back while the page of Settings is open
    m = a.call("menu_set", {})["own"]
    assert m["changed"] == m["ignored"] == [] and not m["there"]


# --- a preset, on its card ------------------------------------------------------------------------------

TICKED = {"tiff2jxl": [("strip", "last_advanced_options", "strip", True, "--strip", ["bare"]), ("pages", "last_advanced_options", "multipage_mode", "ignore", "--multipage-mode ignore", ["pages.first"]),
                       ("raw", "last_extra_options", "scan_scope", "raw", "--scan-scope raw", ["scans.raw"]), ("scans", "last_advanced_options", "scan_distance", "0.5", "--scan-distance=0.5", ["scans.d", 0.5]),
                       ("note", "last_advanced_options", "encode_tag", "off", "--encode-tag off", ["note.off"]), ("eight", "last_advanced_options", "eight_bit_distance", "same", "--eight-bit-distance same", ["eight.same"])],
          "jpeg2jxl": [("sums", "last_advanced_options", "no_md5", True, "--no-md5", ["sums"]), ("check", "last_advanced_options", "no_verify", True, "--no-verify", ["unchecked"]),
                       ("again", "last_extra_options", "new_export", "replace", "--new-export replace", ["exported"]), ("packed", "last_extra_options", "compress_metadata", True, "--compress-metadata", ["packed"])],
          "jxl2tiff": [("apart", "last_advanced_options", "no_reconstruct_multipage", True, "--no-reconstruct-multipage", ["back.apart"]), ("bare", "last_advanced_options", "none", True, "--none", ["no_profile"]),
                       ("minor", "last_extra_options", "exiftool_ignore_minor", True, "--exiftool-ignore-minor", ["minor"])]}
DIRS = {"tiff2jxl": ("tiff", "jxl", "jxl_tiff_encoder"), "jpeg2jxl": ("jpeg", "jxl", "transcode_lossless"), "jxl2tiff": ("jxl", "tiff", "jxl_tiff_decoder")}


def presets_of(kit):  # noqa: F811
    """Each of them ticked in the menu, and typed as an expert flag."""
    for d, some in TICKED.items():
        write_list(kit.folder / f"{d}.csv", [(kit.lib / "2024", "", 1, d)], ("Source", "Destination", "Mode", "Direction"))
        o, t, how = DIRS[d]
        kit.presets[f"{d} plain"] = job(o, t, kit.folder / f"{d}.csv", how)
        for name, where, key, value, typed, _ in some:
            p = job(o, t, kit.folder / f"{d}.csv", how)
            kit.presets[f"{d} {name} ticked"] = {**p, where: {**p.get(where, {}), key: value}}
            kit.presets[f"{d} {name} typed"] = {**p, "last_expert_flags": typed}
    kit.save()


def test_a_preset_says_what_it_leaves_out(sync, kit, monkeypatch):  # noqa: F811
    """Ticked or typed, it runs, and its card has the same sentence. What the settings file has set counts too, where the preset says nothing itself."""
    monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
    presets_of(kit)
    (kit.folder / ".jxl_script_settings.json").write_text(json.dumps({ENC: {"SCAN_SCOPE": "raw", "MULTIPAGE_TIFF_MODE": "skip", "OVERWRITE": True}, TRA: {"COMPRESS_METADATA_BOXES": True}, DEC: {"DEPTH_POLICY": "force16"}}), "utf-8")
    p = choose(sync)
    usual = {"tiff2jxl": [["scans.raw"], ["pages.out"]], "jpeg2jxl": [["packed"]], "jxl2tiff": [["back.16"]]}
    for d, some in TICKED.items():
        assert (p[f"{d} plain"]["why"], p[f"{d} plain"]["also"]) == ([], {"own": [], "menu": usual[d], "new": [], "door": []})
        for name, *_, said in some:
            left = [x for x in usual[d] if not (name == "pages" and x == ["pages.out"] or x == said or name == "raw" and x == ["scans.raw"])]
            left = [["scans.raw.at"] if name == "scans" and x == ["scans.raw"] else x for x in left]      # (it gives film scans a distance: then none of them is without loss)
            for how in ("ticked", "typed"):
                x = p[f"{d} {name} {how}"]
                assert x["why"] == [] and x["also"]["menu"] == left, (d, name, how, x["also"])
                assert x["also"]["own"] == [said], (d, name, how, x["also"])      # (where the file says the same it is said once)
    m = sync.today.public()["menu"]
    assert [x[:3] for x in m["changed"]] == [[ENC, "SCAN_SCOPE", "raw"], [ENC, "MULTIPAGE_TIFF_MODE", "skip"], [DEC, "DEPTH_POLICY", "force16"], [TRA, "COMPRESS_METADATA_BOXES", True]] and m["ignored"] == [[ENC, "OVERWRITE", "safety"]]
    assert engine.preset_cmd(str(kit.folder), "tiff2jxl strip typed", dry=False)


def test_a_newer_folder_has_options_nobody_knows_here(sync, kit):  # noqa: F811
    """It runs as saved and is named; what that jxl-photo calls dangerous does not start."""
    f = kit.folder / "jxl_tiff_encoder.py"
    s = f.read_text("utf-8")
    at = '    parser.add_argument("--strip", '
    assert s.count(at) == 1
    f.write_text(s.replace(at, '    parser.add_argument("--sparkle", action="store_true")\n    parser.add_argument("--burn", action="store_true")\n' + at), "utf-8")
    f = kit.folder / "jxl_photo.py"
    s = f.read_text("utf-8")
    at = '    Opt("strip", "--strip", '
    assert s.count(at) == 1
    f.write_text(s.replace(at, '    Opt("burn", "--burn", _TIFF2JXL, "flag", "metadata", "expert", "Burn", "x", legacy_key="extra.burn", danger=True),\n' + at), "utf-8")
    m = kit.presets["MASTERS"]
    kit.presets.update(SPARK={**m, "last_expert_flags": "--sparkle"}, BURN={**m, "last_expert_flags": "--burn"}, TICKED={**m, "last_extra_options": {"burn": True}})
    kit.save()
    p = choose(sync)
    assert (p["SPARK"]["why"], p["SPARK"]["also"]["new"]) == ([], ["--sparkle"])
    assert [(p[n]["why"], p[n]["bad_flags"]) for n in ("BURN", "TICKED")] == [(["today.why.flags"], ["--burn"])] * 2 and p["MASTERS"]["also"]["new"] == []


@pytest.mark.parametrize("when", ["before the press", "in its first moment", "while it works"])
def test_sync_goes_by_the_settings_it_showed(app, play, when, monkeypatch):  # noqa: F811
    """A look, then the menu, then the press: not without a word. And the folders of one step go by one file."""
    from gui import routine, toolkit
    f = play.folder / toolkit.SETTINGS
    f.write_text(sets(SCAN_SCOPE="all"), "utf-8")
    look(app)
    now, runs = sets(SCAN_SCOPE="raw"), test_gui_routine.WIZARD.replace("import json, os, sys, time", "import json, os, sys, time\nopen(os.path.join(os.path.dirname(__file__), 'seen.txt'), 'a').write(open(os.environ['JXLPHOTO_SETTINGS']).read() + '|')")
    (play.folder / "jxl_photo.py").write_text('TOOLKIT_VERSION = "9.9"\n' + runs, "utf-8")
    app.today.read()
    look(app)
    (play.folder / "seen.txt").unlink()
    if when == "before the press":
        f.write_text(now, "utf-8")
        assert go(app)["over"]["key"] == "over.shown" and not (play.folder / "seen.txt").exists()
        return
    real = routine.settings_now if when == "in its first moment" else None
    if real:
        monkeypatch.setattr(routine.Routine, "_told_off", lambda s, name, told=routine.Routine._told_off: (f.write_text(now, "utf-8"), told(s, name))[1])
        r = go(app, ["MASTERS"])
        assert (play.folder / "seen.txt").read_text() == sets(SCAN_SCOPE="all") + "|" and r["steps"][0]["result"]
        return
    play.play(MASTERS={"wait": 1.5})
    go(app, wait=False)
    until(lambda: "MASTERS" in play.started)
    f.write_text(now, "utf-8")
    until(lambda: not app.today.busy)
    r = app.today.public()["routine"]
    assert (play.folder / "seen.txt").read_text() == sets(SCAN_SCOPE="all") + "|" and r["over"]["key"] == "over.shown" and app.today.results["MASTERS"]["of"] == ""


def test_a_routine_that_is_made_here(tmp_path, monkeypatch):
    """Its page says of film scans what the settings say: changed since, the press makes nothing. And what this window makes
    has nothing on its card but what the menu has set."""
    f = tmp_path / "settings.json"
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f)), monkeypatch.setattr(others, "commands", list)
    engine.probe.rest()
    h = Home(tmp_path, monkeypatch)
    try:
        h.app.about_known.wait(60)
        folder(h.src, "done")
        d = h.choose(on=["phone"])
        until(lambda: h.draft["count"]["done"])
        assert h.draft["scans"]["n"] == 1
        f.write_text(sets(SCAN_SCOPE="raw"), "utf-8")
        with pytest.raises(calls.Problem, match="run.changed"):
            h.ask(do="make", sign=d["sign"])
        assert h.presets == {}
        until(lambda: h.draft["count"]["done"])
        assert h.draft["scans"]["n"] == 0
        assert h.press() is None
        until(lambda: not h.app.today.reading and not h.app.today.busy)
        assert {p["name"]: p["also"]["own"] for p in h.app.today.presets} == {n: [] for n in h.presets} and len(h.presets) == 3
        assert [p["also"]["menu"] for p in h.app.today.presets] == [[["scans.raw"]], [], []]
    finally:
        h.app.close()
        engine.probe.rest()


def test_only_raw_scans_and_the_distance_of_film_scans():
    """"Without loss" is said only where it is so."""
    menu = lambda scan: {"changed": [[ENC, "SCAN_SCOPE", "raw", "all"]], "scan": scan}
    assert [options.of_settings(menu(x), "tiff2jxl", scan=x) for x in (0, 0.2, None)] == [[["scans.raw"]], [["scans.raw.at"]], []]
    child = importlib.import_module(ENC)
    usual, run = child.build_parser().parse_args(["x"]), lambda *a, scan=0: options.of_run(child, child.build_parser().parse_args(["x", *a]), usual, "tiff2jxl", menu(scan))
    assert run()["menu"] == [["scans.raw"]] and run("--scan-distance", "0.3")["menu"] == [["scans.raw.at"]] and run("--scan-distance", "0.3")["own"] == [["scans.d", 0.3]]
    assert run("--scan-distance", "same")["menu"] == [] == run(scan=None)["menu"] and run("--scan-scope", "raw", scan=0.5)["own"] == [["scans.raw.at"]]

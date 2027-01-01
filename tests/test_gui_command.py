""""Show the command" (gui/command.py): the lines it shows are run in PowerShell as they
stand, over a second copy of the same photos, and the files are set beside the window's:
the same names in the same places, the same pixels and profiles.

  everything in the folder is taken      one line for the whole folder
  some of it only                        a line for a folder, or for a photo
  a mode                                 --mode N where the scripts' own folders have these names, else folder by folder
  a copy of a TIFF, PNG, JPEG            two lines, with a folder between them
  photos that were picked by hand        a line each
  names with ' ’ $ ` [ ] & and Japanese  as they are, whatever PowerShell thinks of them
  what is there already                  is not made again, and nothing is replaced, in two lines neither
  scripts that are set to delete         no line and no press, by the same words; also when they were changed while the window is open
  two commands in the same second        a folder of its own for each
  pasted into cmd                        nothing runs, whatever the names in the notes hold
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts, keep  # noqa: E402
from gui import calls, command, convert, engine, paths, safe, server, shell  # noqa: E402
from test_gui_more import alike, layered, look, profile, chosen  # noqa: E402
from test_gui_ways import FLAT, KINDS, NAME, OPTS, always_four, app, files, go, opened, photos, picture, run, until  # noqa: E402, F401



def seven():
    """PowerShell 7 by its full path, "" when it is not on this computer. conftest.py takes the
    folder of the Store's programs from the PATH; the registry names the place of that one."""
    f = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "PowerShell" / "7" / "pwsh.exe"
    if f.is_file():
        return str(f)
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages") as k:
            for n in range(winreg.QueryInfoKey(k)[0]):
                if winreg.EnumKey(k, n).startswith("Microsoft.PowerShell_"):
                    with winreg.OpenKey(k, winreg.EnumKey(k, n)) as p:
                        f = Path(winreg.QueryValueEx(p, "PackageRootFolder")[0]) / "pwsh.exe"
                        if f.is_file():
                            return str(f)
    except (ImportError, OSError):
        pass
    return shutil.which("pwsh") or ""


SEVEN, FIVE = seven(), shutil.which("powershell")
SHELL = SEVEN or FIVE
pytestmark = pytest.mark.skipif(not SHELL or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools and PowerShell")


def shown(app, work, way=None, **more):  # noqa: F811
    q = {"task": work, "kinds": KINDS[work], "opts": OPTS[work], "way": way, **more}
    if work == "tiff":
        app.call("plan", q)
        until(lambda: app.col.tiffs is not None)
    return app.call("command", q)["lines"]


def only(lines):
    return [x for x in lines if isinstance(x, str)]


def type_in(lines, tmp_path, shell=SHELL):
    """As somebody does who copies them."""
    f = tmp_path / "typed.ps1"
    f.write_text("$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8\n" + "\n".join(only(lines)) + "\n", "utf-8-sig")
    p = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "JXLPHOTO_SETTINGS": "", "JXLPHOTO_PROGRAMS": ""}, stdin=subprocess.DEVNULL)
    return p.stdout + p.stderr


def news(base, before):
    return {k: v for k, v in files(base).items() if k not in before and not k.endswith((".txt", "checksums.md5", ".lock"))}


def same(app, base, tmp_path, lines, press):  # noqa: F811
    """The lines first, in a world of their own; then the press; both beside each other."""
    before, ref = files(base), tmp_path / "ref"
    said = type_in(lines, tmp_path)
    got = news(base, before)
    assert {k: files(base)[k] for k in before if not k.endswith("checksums.md5")} == {k: v for k, v in before.items() if not k.endswith("checksums.md5")}, said[-2000:]
    for k in [k for k in files(base) if k not in before]:
        (ref / k).parent.mkdir(parents=True, exist_ok=True)
        os.replace(base / k, ref / k)
    for d in sorted((x for x in base.rglob("*") if x.is_dir()), key=lambda x: -len(str(x))):
        if not any(d.iterdir()):
            d.rmdir()
    r = press()
    mine = news(base, before)
    assert set(got) == set(mine) and mine, said[-2500:] + str(r and (r["failed"], r["kept"]))
    for k in mine:
        assert alike(base / k, ref / k), k
    return r


PAIRS = [(w, n) for w in ("masters", "tiff", "jpeg", "srgb", "phone") for n in (None, *range(9)) if n is None or n not in __import__("gui.ways").ways.cannot(w, OPTS[w], KINDS[w])]


@pytest.mark.parametrize("work,n", PAIRS)
def test_every_way(app, photos, tmp_path, work, n):  # noqa: F811
    t = tmp_path / "l" / NAME
    shutil.copytree(photos, t)
    if work == "jpeg":                                                # (those without a JPEG would each be an error)
        for f in ("JXL/m0.jxl", "JXL/m01.jxl", "_EXPORT/JXL16/m1.jxl", "_EXPORT/JXL16/copy.jxl"):
            (t / f).unlink()
    opened(app, t)
    app.shell.pick_folder = lambda title: str(t.parent / FLAT)
    if n == 2:
        app.call("out", {"task": work, "way": 2})
    way = None if n is None else {"n": n, "sub": {"masters": "TIFF16"}.get(work, "JXL16") if n == 7 else ""}
    lines = shown(app, work, way)
    assert only(lines) and all(engine.check([x]) for x in only(lines)) and not any(w in " ".join(only(lines)) for w in engine.FORBIDDEN)
    if work in ("tiff", "srgb", "phone"):
        assert len(only(lines)) == 1, lines                           # one press, one line, wherever it can be
        assert f"--mode {2 if n is None else n}" in only(lines)[0] and ("--keep-folders" in only(lines)[0]) == (n is None)
    same(app, t.parent, tmp_path, lines, lambda: go(app, work, way)[1])


TWO = {"jpeg": {"format": "jpeg", "quality": 88, "long": 320, "sharpen": "print"}, "png": {"format": "png", "bits": 16, "icc": "adobe", "long": 0, "sharpen": "none"},
       "jxl": {"format": "jxl", "d": 1, "e": 3, "long": 0, "sharpen": "screen", "icc": "own"}, "light": {"format": "jxl", "d": 1, "e": 3, "long": 0, "sharpen": "none", "icc": "own"}}


@pytest.mark.parametrize("n", [None, 2, 3, 6])
@pytest.mark.parametrize("what", TWO)
def test_copies_of_photos_that_are_no_jxl(app, photos, tmp_path, what, n):  # noqa: F811
    t = tmp_path / "l" / NAME
    shutil.copytree(photos, t, ignore=shutil.ignore_patterns("*.jxl", "*.md5"))
    opened(app, t)
    app.shell.pick_folder = lambda title: str(t.parent / FLAT)
    if n == 2:
        app.call("out", {"task": "phone", "way": 2})
    way, more = None if n is None else {"n": n}, {"kinds": ["tiff", "png", "jpeg"], "opts": TWO[what]}
    lines = shown(app, "phone", way, **more)
    if what != "light":
        assert any(isinstance(x, list) and x[0] == "cmd.between" for x in lines)
    same(app, t.parent, tmp_path, lines, lambda: go(app, "phone", way, **more)[1])


@pytest.mark.parametrize("opts,kinds", [({"d": 0.3, "scan": 0.2, "e": 2, "verify": True}, ["tiff"]), ({"d": 0, "e": 1, "beside": True}, ["tiff"]), ({"e": 2}, ["jpeg"]), ({"e": 2}, ["png"]), ({"d": 0.05, "e": 1}, ["tiff", "png", "jpeg"])])
def test_the_choices_for_masters(app, photos, tmp_path, opts, kinds):  # noqa: F811
    t = tmp_path / "l" / NAME
    shutil.copytree(photos, t)
    layered(t / "pics" / "layers.tif")
    opened(app, t)
    lines = shown(app, "masters", None, kinds=kinds, opts=opts)
    r = same(app, t.parent, tmp_path, lines, lambda: go(app, "masters", None, kinds=kinds, opts=opts)[1])
    assert r["failed_n"] == 0 and bool(r["beside"]) is bool(opts.get("beside"))


def test_tiffs_back_and_a_profile(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l" / NAME
    shutil.copytree(photos, t)
    opened(app, t)
    o = {"bits": 8, "pack": "lzw"}
    same(app, t.parent, tmp_path, shown(app, "tiff", opts=o), lambda: go(app, "tiff", None, opts=o)[1])
    icc = chosen(app, tmp_path, profile(), "Papier ’matt’ $x.icc")["icc"]
    for f in (tmp_path / "ref", t.parent / f"{NAME} - TIFFs"):
        shutil.rmtree(f)
    o = {"format": "jxl", "icc": icc, "d": 2, "e": 1, "long": 0, "sharpen": "none"}
    same(app, t.parent, tmp_path, shown(app, "phone", opts=o), lambda: go(app, "phone", None, opts=o)[1])


ODD = ["it's 1.tif", "a ’b‘ 2.tif", "$HOME `n 3.tif", "[4] & (x); 5%.tif", "写真 6.tif"]


@pytest.mark.parametrize("version,shell", [(7, SEVEN), (5, FIVE)])
def test_photos_picked_by_hand_and_odd_names(app, tmp_path, version, shell):  # noqa: F811
    if not shell:
        pytest.skip(f"PowerShell {version} is not on this computer: the lines were not run in it")
    is_ = subprocess.run([shell, "-NoProfile", "-Command", "$PSVersionTable.PSVersion.Major"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.strip()
    assert is_ == str(version)
    t = tmp_path / "it's ’odd’ $x [1]"
    t.mkdir()
    for n, name in enumerate(ODD):
        tifffile.imwrite(t / name, picture(n), photometric="rgb", software="Capture One")
    tifffile.imwrite(t / "not picked.tif", picture(9), photometric="rgb", software="Capture One")
    opened(app, *[t / n for n in ODD])
    o = {"d": 0.1, "e": 1, "verify": False}
    lines = shown(app, "masters", kinds=["tiff"], opts=o)
    assert len(only(lines)) == len(ODD) and "not picked" not in str(lines)
    before = files(tmp_path)
    said = type_in(lines, tmp_path / "..", shell)
    made = [k for k in files(tmp_path) if k not in before]
    assert sorted(Path(k).name for k in made if k.endswith(".jxl")) == sorted(Path(n).stem + ".jxl" for n in ODD), said[-2000:]


def test_only_what_the_page_takes(app, photos, tmp_path):  # noqa: F811
    """What is left out by hand, by its name, or because it lies there makes a line narrower."""
    base = tmp_path / "w"
    t = base / "l"
    (t / "in").mkdir(parents=True)
    for n in range(3):
        tifffile.imwrite(t / f"a{n}.tif", picture(n), photometric="rgb", software="Capture One"), tifffile.imwrite(t / "in" / f"b{n}.tif", picture(n + 5), photometric="rgb", software="Capture One")
    o = {"opts": {"d": 0.1, "e": 1, "verify": False}, "kinds": ["tiff", "jpeg"]}
    opened(app, t)
    assert len(shown(app, "masters", **o)) == 1
    out = base / "l - JXL masters"
    run(engine.ENCODER, t / "a1.tif", out, "--mode", 0, "--distance", 0.1, "--effort", 1)
    opened(app, t)
    assert len(shown(app, "masters", **o)) == 1                       # it is there, and no older: the script passes over it
    os.utime(out / "a1.jxl", (1, 1))
    lines = shown(app, "masters", **o)                                # the script would replace it: the window does not
    assert len(lines) == 3 and "a1.tif" not in str(lines) and sum(str(t / "in") in x and ".tif" not in x for x in lines) == 1
    shutil.copy(photos / "TIFF/a.jpg", t / "in" / "b0.jpg"), shutil.copy(photos / "TIFF/a.jpg", t / "in" / "c.jpg"), (t / ".hidden").mkdir()
    opened(app, t)
    was = files(out)
    lines = shown(app, "masters", **o)
    assert not any("--mode 2" in x for x in only(lines)) and "b0.jpg" not in str(lines) and "c.jpg" in str(lines)
    same(app, base, tmp_path, lines, lambda: go(app, "masters", None, **o)[1])
    assert files(out)["a1.jxl"] == was["a1.jxl"]


def test_quoting():
    assert command.quoted("a-b.tif") == "a-b.tif" and command.quoted("a b") == "'a b'" and command.quoted("it's ’x’") == "'it''s ’’x’’'" and command.quoted("$x") == "'$x'"
    assert command.told(["--mode", "0", "--distance", "0.1", "--workers", "1", "--icc-cache-dir", "D:/x y", "--summary-json", "--effort", "7"]) == ("--distance", "0.1", "--effort", "7")


def test_not_before_all_is_known(app, photos, tmp_path):  # noqa: F811
    opened(app, photos)
    app.col.done = False
    with pytest.raises(calls.Problem, match="err.scanning"):
        shown(app, "masters")
    app.col.done = True


def test_two_folders_and_one_kind_ticked(app, tmp_path):  # noqa: F811
    """A line for each folder that was opened; what is not ticked is not taken."""
    top = tmp_path / "z"
    base = top / "w"
    for d in ("a", "b/in"):
        (base / d).mkdir(parents=True)
        for n in range(2):
            tifffile.imwrite(base / d / f"{d[0]}{n}.tif", picture(n), photometric="rgb", software="Capture One")
        from PIL import Image
        Image.fromarray((picture(5) >> 8).astype(np.uint8)).save(base / d / "j.jpg")
    opened(app, base / "a", base / "b")
    o = {"opts": {"d": 0.1, "e": 1, "verify": False}, "kinds": ["tiff"]}
    lines = shown(app, "masters", **o)
    assert len(lines) == 2 and all("--mode 2 --keep-folders" in x for x in lines)
    r = same(app, top, tmp_path, lines, lambda: go(app, "masters", None, **o)[1])
    assert r["ok"] == 4


def test_a_folder_the_window_did_not_look_into(app, tmp_path):  # noqa: F811
    """What it passes over a script may take: then no line for all of it."""
    base = tmp_path / "w"
    for f in ("Trip/a.tif", "Trip/b.tif", "Trip/.hidden/z.tif"):
        (base / f).parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(base / f, picture(3), photometric="rgb", software="Capture One")
    opened(app, base / "Trip")
    o = {"opts": {"d": 0.1, "e": 1, "verify": False}, "kinds": ["tiff"]}
    lines = shown(app, "masters", **o)
    assert len(lines) == 1 and "--mode 0" in lines[0]
    assert same(app, base, tmp_path, lines, lambda: go(app, "masters", None, **o)[1])["ok"] == 2


def test_the_beginning_of_a_line():
    """PowerShell runs a quoted name only after "&"; and the recompressor must find nobody to ask."""
    assert command.line(engine.ENCODER, ["--distance", "0"], "E:/a b", "E:/c", 0).startswith("& ")
    assert command.line(engine.RECOMPRESSOR, [], "E:/a b", "E:/c", 0).startswith("$null | & ")


@pytest.mark.parametrize("fmt", ["jpeg", "png", "jxl"])
@pytest.mark.parametrize("what,deep", [("other recipe", False), ("other recipe", True), ("edited since", False), ("edited since", True)])
def test_a_copy_that_is_there_stays_in_two_lines_too(app, tmp_path, fmt, what, deep):  # noqa: F811
    """The first line writes into a folder where nothing lies yet; the second one met the old copy, and replaced it."""
    base = tmp_path / "w"
    t = base / "Trip"
    t.mkdir(parents=True)
    for n in range(3):
        tifffile.imwrite(t / f"a{n}.tif", picture(n), photometric="rgb", software="Capture One")
        os.utime(t / f"a{n}.tif", (1_700_000_000,) * 2)
    if deep:                                                          # then a line for this folder would be the widest
        (t / ".hidden").mkdir()
    o = {"format": fmt, "quality": 92, "d": 1, "e": 1, "long": 0, "sharpen": "none", "bits": 8, "icc": "srgb"}
    opened(app, t)
    go(app, "phone", None, kinds=["tiff"], opts={**o, "quality": 60, "d": 4, "sharpen": "print"} if what == "other recipe" else o)
    out, end = base / "Trip - Smaller copies", {"jpeg": ".jpg", "png": ".png", "jxl": ".jxl"}[fmt]
    (out / f"a1{end}").unlink(), (out / f"a2{end}").unlink()
    if what == "edited since":
        subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", "-XMP-xmp:Rating=5", "-XMP-dc:Description=mine", str(out / f"a0{end}")], check=True)
    q, was = {"kinds": ["tiff"], "opts": o}, (out / f"a0{end}").read_bytes()
    opened(app, t)
    lines = shown(app, "phone", None, **q)
    assert "a0." not in str(only(lines)) and len(only(lines)) == 3      # one for each of the two photos, and one for the copies
    r = same(app, base, tmp_path, lines, lambda: go(app, "phone", None, **q)[1])
    assert r["ok"] == 2 and (out / f"a0{end}").read_bytes() == was


def test_two_commands_of_one_second_never_share_a_folder(app, tmp_path):  # noqa: F811
    t = tmp_path / "Trip"
    t.mkdir()
    tifffile.imwrite(t / "a.tif", picture(1), photometric="rgb", software="Capture One")
    opened(app, t)
    q = {"kinds": ["tiff"], "opts": {"format": "jpeg", "long": 0}}
    assert len({next(x[1] for x in shown(app, "phone", None, **q) if x[0] == "cmd.between") for _ in range(4)}) == 4


# --- scripts that are set to delete ---------------------------------------------------------------------------

@pytest.fixture
def mine(tmp_path, monkeypatch):
    """A window over scripts of its own, that can be changed by hand."""
    src = tmp_path / "src"
    shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns("tests", "docs", "tools", "gui", "dist", "build", ".*", "__pycache__"))
    copy_scripts(src)
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data")), monkeypatch.setenv("JXLPHOTO_SETTINGS", str(tmp_path / "settings.json"))
    monkeypatch.setattr(paths, "SCRIPTS_DIR", src)
    engine.probe.rest()
    a = []

    def begin():
        a.append(server.App(shell.NoShell()))
        a[0].about_known.wait(60)
        return a[0]
    begin.src, begin.settings = src, tmp_path / "settings.json"
    yield begin
    for x in a:
        x.close()
    engine.probe.rest()


def set_to_delete(src, script):
    f = src / script
    s = f.read_text("utf-8")
    new = re.sub(r"^DELETE_CONFIRM = True", "DELETE_CONFIRM = False", re.sub(r"^DELETE_SOURCE = False", "DELETE_SOURCE = True", s, flags=re.M), flags=re.M)
    assert new != s
    f.write_text(new, "utf-8")
    keep(f)


@pytest.mark.parametrize("script", [engine.ENCODER, engine.RECOMPRESSOR])
@pytest.mark.parametrize("since", ["before it was opened", "while it is open"])
def test_scripts_that_are_set_to_delete(mine, photos, tmp_path, script, since):  # noqa: F811
    """Neither a line nor a press nor Compare; and all by the same words."""
    t = tmp_path / "Trip"
    t.mkdir()
    shutil.copy(photos / "top.tif", t / "a.tif"), shutil.copy(photos / "JXL/m0.jxl", t / "d.jxl")
    was = files(t)
    if since == "before it was opened":
        set_to_delete(mine.src, script)
    a = mine()
    opened(a, t)
    o = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1}, "way": {"n": 8}}
    light = {"task": "light", "kinds": ["jxl"], "opts": {"d": 1, "e": 1}, "way": None}
    if since == "while it is open":
        assert a.call("command", o)["lines"] and a.call("command", light)["lines"]
        set_to_delete(mine.src, script)
    tif, jxl = (next(i.id for i in a.col.items if i.kind == k) for k in ("tiff", "jxl"))
    for name, q in (("command", o), ("command", light), ("run", o), ("run", light), ("want", {"id": tif, "d": 0.1, "e": 7}), ("open", {"id": jxl, "copy": {"long": 320, "sharpen": "none"}})):
        with pytest.raises(calls.Problem) as e:
            a.call(name, q)
        assert (e.value.key, e.value.detail) == ("err.unsafe", script[:-3] + ".DELETE_SOURCE"), name
    assert a.about["unsafe"] and a.run is None and files(t) == was and sorted(x.name for x in tmp_path.iterdir() if "Trip" in x.name) == ["Trip"]
    a.call("open", {"id": tif})                                       # a photo can still be looked at


def test_every_door_asks_the_one_question():
    """Whoever starts a script that is given the user's photos, or shows a line of one, asks safe.py first; the word is read nowhere else."""
    of = lambda f: (ROOT / "gui" / f).read_text("utf-8")
    assert [f.name for f in (ROOT / "gui").glob("*.py") if re.search(r"""["']unsafe["']""", f.read_text("utf-8"))] == ["probe.py", "safe.py", "server.py"]      # (asked, judged, and empty until it is known)
    starts = {f.name for f in (ROOT / "gui").glob("*.py") if re.search(r"engine\.(Serve|run_recompressor)\(|script_command\(", f.read_text("utf-8"))}
    assert starts == {"command.py", "compare.py", "convert.py", "engine.py", "paths.py"}
    assert all("safe.ask(app)" in of(f) for f in ("command.py", "compare.py", "convert.py"))


def test_the_settings_give_scans_another_distance_since(mine, tmp_path):  # noqa: F811
    """Changed in the menu while the window is open: nothing begins at a distance the page never named."""
    t = tmp_path / "Trip"
    t.mkdir()
    tifffile.imwrite(t / "s.tif", picture(6), photometric="rgb", software="SilverFast 8")
    a = mine()
    opened(a, t)
    q = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False}, "way": None}
    p = a.call("plan", q)
    assert p["scans"]["d"] == 0
    mine.settings.write_text(json.dumps({"jxl_tiff_encoder": {"SCAN_DISTANCE": 0.5}}), "utf-8")
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**q, "seen": p["sign"]})
    assert a.run is None and a.about["scan_distance"] == 0.5
    p = a.call("plan", q)
    assert p["scans"]["d"] == 0.5
    a.call("run", {**q, "seen": p["sign"]})
    a.run.wait(60)
    assert engine.probe.ask(op="what", file=str(tmp_path / "Trip - JXL masters" / "s.jxl"))["distance"] == 0.5


# --- cmd ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["en", "pt"])
def test_pasted_into_cmd_nothing_runs(tmp_path, lang):
    """The lines begin with "&", which is an error there; the notes hold names, and what follows an "&" in one ran."""
    words = json.loads((ROOT / "gui/web/strings/more.json").read_text("utf-8"))
    names = ["p & echo PWNED> ran1.txt & q.tif", "%TEMP% ^& echo x> ran2.txt & (.tif", "a | echo y> ran3.txt & b.tif"]
    notes = ["# " + words[k][lang].replace("{a}", n) for k in words if k.startswith("cmd.") and k not in ("cmd.show", "cmd.hide", "cmd.what", "cmd.copy", "cmd.copied", "cmd.none", "cmd.not_yet") for n in names]
    lines = [command.line(s, ["--distance", "0"], rf"E:\x & echo z> ran4.txt & b\it's.tif", r"E:\o", 0) for s in (engine.ENCODER, engine.RECOMPRESSOR)]
    assert len(notes) == 12
    subprocess.run([os.environ.get("ComSpec", "cmd.exe"), "/q", "/d"], input="\r\n".join([*lines, *notes, "echo done> end.txt", "exit"]) + "\r\n", capture_output=True, text=True, cwd=tmp_path, encoding="cp850", errors="replace")
    assert [f.name for f in tmp_path.iterdir()] == ["end.txt"]

#!/usr/bin/env python3
"""Round 131: a run obeys the programs chosen in jxl-photo, or does not start.

The rows of the plan's state table (261223_round131_plan.md, section 4), each
through a real process, in a hostile folder and in a plain one. The home
folder, the choice and the PATH are the test's own; nothing of this PC's is
read. The tests that need a second libjxl take it from beside the installed
one (libjxl\\0.11.2 next to libjxl\\0.13.0) and say so when it is not there.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
sys.path.insert(0, str(SCRIPTS))
import jxl_photo as wp  # noqa: E402

np = pytest.importorskip("numpy")
tifffile = pytest.importorskip("tifffile")

LIBJXL = ("cjxl", "djxl", "jxlinfo")
WHICH = {n: shutil.which(n) for n in (*LIBJXL, "exiftool", "magick")}
HERE = Path(WHICH["cjxl"]).parent if WHICH["cjxl"] else None
OLD = HERE.parent / "0.11.2" if HERE else None
NEW_VERSION = "{}.{}.{}".format(*(wp._common._tool_version("cjxl") or (0, 0, 0)))
OTHER = next((v for v in ("0.12.0", "0.13.0") if v != NEW_VERSION and HERE
              and (HERE.parent / v / "cjxl.exe").is_file()), None)
SYSTEM32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")

pytestmark = [
    pytest.mark.skipif(os.name != "nt", reason="Windows' search order for programs"),
    pytest.mark.skipif(not all(WHICH.values()), reason="needs libjxl, ExifTool and ImageMagick"),
]
needs_old = pytest.mark.skipif(
    not (OLD and (OLD / "cjxl.exe").is_file()),
    reason="LOUD: no libjxl 0.11.2 beside the installed one: the choice of an older libjxl is "
           "NOT tested on this PC")
needs_other = pytest.mark.skipif(
    OTHER is None, reason="LOUD: no second libjxl from 0.12 on beside the installed one: a "
                          "choice for everything is NOT tested on this PC")

FOLDERS = ["写真 [1] 100%off %d", "plain"]


class World:
    """A home folder, a photo, an output folder and the scripts' processes."""

    def __init__(self, root):
        self.root = root
        self.home, self.cwd, self.logs = root / "home", root / "cwd", root / "logs"
        for p in (self.home, self.cwd):
            p.mkdir(parents=True)
        self.file = self.home / ".jxl_photo_programs.json"
        self.src = root / "tif"
        self.src.mkdir()
        y, x = np.mgrid[0:48, 0:64]
        tifffile.imwrite(self.src / "a [1].tif",
                         np.stack([x * 900, y * 1100, (x + y) * 500], 2).astype(np.uint16),
                         photometric="rgb", software="Capture One")
        self.out = root / "out"
        self.out.mkdir()

    def libjxl(self, name, version=None, only=LIBJXL):
        """A folder with a copy of a real libjxl."""
        d = self.root / name
        d.mkdir(parents=True, exist_ok=True)
        base = HERE if version in (None, NEW_VERSION) else HERE.parent / version
        for n in only:
            shutil.copy2(base / f"{n}.exe", d / f"{n}.exe")
        return d

    def choose(self, _versions=None, _file=None, **use):
        units = {s: wp._common._PROGRAM_SLOTS[s] for s in use}
        known = {"exiftool": exiftool_version(), "magick": "7.1.2-27"}
        rows = [{"program": units[s], "version": (_versions or {}).get(s) or known.get(s) or "0.11.2",
                 "folder": str(d)} for s, d in use.items()]
        (_file or self.file).write_text(json.dumps(
            {"schema": 1, "programs": rows, "use": {s: str(d) for s, d in use.items()}},
            ensure_ascii=False), encoding="utf-8")

    def run(self, script, *args, env=None, cwd=None, stdin="", timeout=300):
        e = dict(os.environ, USERPROFILE=str(self.home), HOME=str(self.home),
                 JXLPHOTO_LOG_DIR=str(self.logs), PYTHONIOENCODING="utf-8",
                 PYTHONDONTWRITEBYTECODE="1")
        # Claude Code's shell, and maybe another, sets it: Windows then does not
        # look in the current folder, and the test of that folder proves nothing.
        for k in [k for k in e if k.upper() == "NODEFAULTCURRENTDIRECTORYINEXEPATH"]:
            del e[k]
        e.pop("JXLPHOTO_PROGRAMS", None)
        for k, v in (env or {}).items():
            e.pop(k, None) if v is None else e.__setitem__(k, str(v))
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], env=e,
                           cwd=str(cwd or self.cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", input=stdin, timeout=timeout)
        r.said = r.stdout + r.stderr
        return r

    def encode(self, *more, **kw):
        return self.run("jxl_tiff_encoder.py", self.src, self.out, "--mode", "2", "--distance",
                        "0.01", "--scan-distance", "0.01", *more, **kw)

    def made(self, folder=None):
        return sorted((folder or self.out).glob("*.jxl"))

    def log_text(self):
        return "\n".join(p.read_text(encoding="utf-8") for p in self.logs.rglob("*.log"))

    def nothing_started(self):
        assert not list(self.out.iterdir()) and not self.logs.exists(), self.log_text()
        assert (self.src / "a [1].tif").is_file()


def exiftool_version():
    return subprocess.run([WHICH["exiftool"], "-ver"], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL).stdout.strip()


def maker(jxl):
    """The libjxl version the JXL's History names."""
    r = subprocess.run([WHICH["exiftool"], "-s3", "-XMP-xmpMM:HistorySoftwareAgent", "-charset",
                        "filename=utf8", "-@", "-"], input=f"{jxl}\n".encode("utf-8"),
                       capture_output=True)
    m = re.findall(r"(?:libjxl|cjxl)\D*(\d+\.\d+\.\d+)", r.stdout.decode("utf-8", "replace"))
    assert m, (r.stdout, r.stderr)
    return m[-1]


@pytest.fixture(params=FOLDERS, ids=["hostile", "plain"])
def w(tmp_path, request):
    return World(tmp_path / request.param)


@pytest.fixture
def hw(tmp_path):
    return World(tmp_path / FOLDERS[0])


def one_line(r, *words):
    """The refusal: one ERROR line, no usage text, with the way out."""
    lines = [x for x in r.said.splitlines() if x.strip()]
    assert r.returncode == 2 and len(lines) == 1, r.said
    assert lines[0].startswith("ERROR: ") or "cannot start: " in lines[0], r.said
    for word in (*words, "Nothing was started", "jxl_photo.py setup"):
        assert str(word) in lines[0], (word, lines[0])


# --- Rows 1, 2, 2b: nothing chosen -----------------------------------------------

def test_row1_nothing_chosen_runs_the_path(w):
    r = w.encode()
    assert r.returncode == 0 and "Program:" not in r.said, r.said
    assert maker(w.made()[0]) == NEW_VERSION
    assert re.search(r"DEBUG \| Program: cjxl from the PATH: .*cjxl", w.log_text(), re.I)
    # A list without a choice is the same.
    w.file.write_text(json.dumps({"schema": 1, "programs": [], "use": {}}), encoding="utf-8")
    r = w.encode("--overwrite")
    assert r.returncode == 0 and "Program:" not in r.said, r.said


@pytest.mark.parametrize("script,args", [
    ("jxl_tiff_encoder.py", ["--mode", "2"]), ("jxl_tiff_decoder.py", ["--mode", "2"]),
    ("jxl_recompressor.py", ["--mode", "2"]), ("jxl_jpeg_transcoder.py", ["--mode", "2"])])
def test_row2_a_tool_missing_on_the_path_names_the_setup(hw, script, args):
    r = hw.run(script, hw.src, hw.out, *args, env={"PATH": SYSTEM32})
    assert r.returncode == 1 and "jxl_photo.py setup" in r.said, r.said
    assert not hw.made()


@needs_old
def test_row2b_masters_only_and_no_other_libjxl(hw):
    hw.choose(masters=hw.libjxl("古い [2]", "0.11.2"), exiftool=Path(WHICH["exiftool"]).parent)
    r = hw.encode(env={"PATH": SYSTEM32})
    assert r.returncode == 0 and maker(hw.made()[0]) == "0.11.2", r.said
    r = hw.run("jxl_tiff_decoder.py", hw.out, hw.root / "back", "--mode", "2",
               env={"PATH": SYSTEM32})
    assert r.returncode == 1 and "djxl not found" in r.said, r.said


# --- Rows 3 to 5: the chosen copy runs -------------------------------------------

@needs_old
@pytest.mark.parametrize("path", ["another version", "nothing"])
def test_rows3_4_the_chosen_copy_runs(w, path):
    d = w.libjxl("libjxl 版 [2]", "0.11.2")
    use = {"masters": d}
    if path == "nothing":
        use["exiftool"] = Path(WHICH["exiftool"]).parent
    w.choose(**use)
    r = w.encode(env={"PATH": SYSTEM32} if path == "nothing" else None)
    assert r.returncode == 0, r.said
    assert f"INFO | Program: libjxl 0.11.2, chosen in jxl-photo for masters: {d}" in r.said
    assert maker(w.made()[0]) == "0.11.2"


@needs_other
def test_row3_a_choice_for_everything_reaches_the_other_scripts(w):
    d = w.libjxl("すべて [9]", OTHER)
    w.choose(libjxl=d, _versions={"libjxl": OTHER})
    assert w.encode("--distance", "0.1").returncode == 0
    assert maker(w.made()[0]) == OTHER
    copies, back = w.root / "copies", w.root / "back"
    r = w.run("jxl_recompressor.py", w.out, copies, "--mode", "2", "--distance", "1",
              "--on-downgrade", "convert", "--on-regeneration", "convert", "--no-keep-smaller")
    assert r.returncode == 0 and maker(w.made(copies)[0]) == OTHER, r.said
    r = w.run("jxl_tiff_decoder.py", w.out, back, "--mode", "2")
    assert r.returncode == 0 and list(back.glob("*.tif")), r.said
    assert f"Program: libjxl {OTHER}, chosen in jxl-photo: {d}" in r.said
    r = w.run("jxl_jpeg_transcoder.py", w.out, w.root / "jpg", "--mode", "2")
    assert f"Program: libjxl {OTHER}, chosen in jxl-photo: {d}" in r.said, r.said


@needs_old
@needs_other
def test_masters_and_everything_else_are_two_places(hw):
    old, other = hw.libjxl("m [1]", "0.11.2"), hw.libjxl("e [1]", OTHER)
    hw.choose(masters=old, libjxl=other, _versions={"libjxl": OTHER})
    assert hw.encode().returncode == 0 and maker(hw.made()[0]) == "0.11.2"
    copies = hw.root / "copies"
    r = hw.run("jxl_recompressor.py", hw.out, copies, "--mode", "2", "--distance", "1",
               "--on-downgrade", "convert", "--on-regeneration", "convert", "--no-keep-smaller")
    assert r.returncode == 0 and maker(hw.made(copies)[0]) == OTHER, r.said


@needs_old
def test_row5_the_current_folder_s_copy_never_wins(w):
    """Windows starts a cjxl.exe of the current folder before the PATH's."""
    w.libjxl("cwd")
    r = w.encode(env={"PATH": str(OLD) + os.pathsep + os.environ["PATH"]})
    assert maker(w.made()[0]) == NEW_VERSION, "the trap itself is not there: " + r.said
    w.choose(masters=OLD)
    assert w.encode("--overwrite").returncode == 0
    assert maker(w.made()[0]) == "0.11.2"


@needs_old
def test_row5_a_copy_beside_python_never_wins(hw):
    """The folder of the running program comes before everything: a copy of
    this Python with a cjxl.exe beside it."""
    base = Path(sys.base_prefix)
    py = hw.libjxl("python 版")
    for f in [base / "python.exe", *base.glob("*.dll")]:
        shutil.copy2(f, py)
    e = dict(os.environ, PYTHONHOME=str(base), USERPROFILE=str(hw.home), PYTHONIOENCODING="utf-8",
             JXLPHOTO_LOG_DIR=str(hw.logs), PATH=str(OLD) + os.pathsep + os.environ["PATH"],
             PYTHONPATH=os.pathsep.join(p for p in sys.path if p.endswith("site-packages")))
    e.pop("JXLPHOTO_PROGRAMS")

    def encode(*more):
        r = subprocess.run([str(py / "python.exe"), str(SCRIPTS / "jxl_tiff_encoder.py"),
                            str(hw.src), str(hw.out), "--mode", "2", *more], env=e,
                           cwd=str(hw.cwd), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        return maker(hw.made()[0])
    assert encode() == NEW_VERSION, "the trap itself is not there: the PATH's first is 0.11.2"
    hw.choose(masters=OLD)
    assert encode("--overwrite") == "0.11.2"


@needs_old
def test_the_file_of_every_start():
    c = wp._common
    try:
        c._CHOSEN.update(cjxl=str(OLD / "cjxl.exe"))
        assert c._chosen_exe(["cjxl", "--version"]) == {"executable": str(OLD / "cjxl.exe")}
        assert c._chosen_exe([r"X:\python\CJXL.EXE"]) == {"executable": str(OLD / "cjxl.exe")}
        assert c._tool_version("cjxl") == (0, 11, 2)
        assert c._chosen_exe(["djxl"]) == {} and c._chosen_exe([]) == {}
    finally:
        c._CHOSEN.clear()
        c._tool_version.cache_clear()


def test_every_start_of_a_tool_asks_for_the_chosen_file():
    """No other place starts a tool: _start_tool, _tool_version and the
    version questions of the choice itself."""
    import ast
    owners = set()
    for name in ("jxl_photo_common.py", "jxl_tiff_encoder.py", "jxl_tiff_decoder.py",
                 "jxl_recompressor.py", "jxl_jpeg_transcoder.py"):
        for fn in ast.walk(ast.parse((SCRIPTS / name).read_text(encoding="utf-8"))):
            if isinstance(fn, ast.FunctionDef):
                for c in ast.walk(fn):
                    if isinstance(c, ast.Call) and ast.unparse(c.func) in (
                            "subprocess.Popen", "subprocess.run", "_REAL_POPEN", "os.startfile",
                            "os.system", "os.popen"):
                        owners.add(fn.name)
    # _run_captured's own is the branch a test's stand-in for run() takes.
    assert owners == {"_start_tool", "_tool_version", "_program_answers", "_run_captured"}


# --- Rows 6 to 8, 10, 12, 16: a choice that cannot be obeyed -----------------------

def _gone(w):
    w.choose(masters=w.root / "gone [x]")
    return ("libjxl 0.11.2, chosen in jxl-photo for masters", w.root / "gone [x]",
            "cjxl, djxl, jxlinfo not found", "not connected")


def _one_missing(w):
    w.choose(masters=w.libjxl("half [x]", None, ("cjxl", "jxlinfo")))
    return ("djxl not found",)


def _broken(w):
    d = w.libjxl("broken [x]")
    (d / "djxl.exe").write_bytes(b"not a program")
    w.choose(masters=d, _versions={"masters": NEW_VERSION})
    return ("djxl of the libjxl", "does not run")


def _another_version(w):
    d = w.libjxl("updated [x]")
    w.choose(masters=d)
    return (d, "was chosen as libjxl 0.11.2, and holds", NEW_VERSION)


def _cut(w):
    w.file.write_text('{"schema": 1, "programs": [', encoding="utf-8")
    return (w.file, "cannot be used")


def _unknown_schema(w):
    w.file.write_text('{"schema": 2, "programs": [], "use": {}}', encoding="utf-8")
    return ("cannot be used",)


def _not_in_its_list(w):
    w.file.write_text(json.dumps({"schema": 1, "programs": [], "use": {"masters": str(HERE)}}),
                      encoding="utf-8")
    return ("not in its own list",)


def _unknown_name(w):
    w.choose(masters=HERE, _versions={"masters": NEW_VERSION})
    d = json.loads(w.file.read_text(encoding="utf-8"))
    d["use"]["ffmpeg"] = str(HERE)
    w.file.write_text(json.dumps(d), encoding="utf-8")
    return ("ffmpeg",)


def _relative_folder(w):
    w.libjxl("cwd/tools")
    w.choose(masters=Path("tools"), _versions={"masters": NEW_VERSION})
    return ("whole folder",)


def _twice(w):
    row = {"program": "libjxl", "folder": str(HERE)}
    w.file.write_text(json.dumps({"schema": 1, "use": {"masters": str(HERE)}, "programs": [
        dict(row, version=NEW_VERSION), dict(row, version="0.11.2")]}), encoding="utf-8")
    return ("twice",)


BAD = {"6 folder gone": _gone, "6 one program missing": _one_missing, "7 broken": _broken,
       "8 another version": _another_version, "10 cut": _cut, "10 schema": _unknown_schema,
       "10 not in its list": _not_in_its_list, "10 unknown name": _unknown_name,
       "10 relative folder": _relative_folder, "10 twice": _twice}


@pytest.mark.parametrize("case", BAD)
def test_rows6_to_10_stop_before_anything(w, case):
    words = BAD[case](w)
    r = w.encode()
    one_line(r, *words)
    w.nothing_started()


@pytest.mark.parametrize("case", ["6 folder gone", "7 broken", "8 another version", "10 cut"])
def test_rows6_to_8_a_deleting_run_keeps_every_source(hw, case):
    BAD[case](hw)
    r = hw.run("jxl_tiff_encoder.py", hw.src, "--mode", "8", "--distance", "0.05",
               "--delete-source", "--delete-confirm-off")
    one_line(r)
    assert [p.name for p in hw.src.iterdir()] == ["a [1].tif"] and not hw.logs.exists()


@pytest.mark.parametrize("script", ["jxl_tiff_encoder.py", "jxl_tiff_decoder.py",
                                    "jxl_recompressor.py", "jxl_jpeg_transcoder.py"])
@pytest.mark.parametrize("more", [[], ["--dry-run"]], ids=["run", "row17-dry-run"])
def test_rows6_17_the_same_in_every_script(hw, script, more):
    hw.choose(exiftool=hw.root / "gone", libjxl=hw.root / "gone too",
              _versions={"libjxl": "0.13.0"})
    one_line(hw.run(script, hw.src, hw.out, "--mode", "2", *more), "chosen in jxl-photo")
    hw.nothing_started()


@pytest.mark.parametrize("command", ["encode", "decode", "recompress", "transcode"])
def test_row6_through_jxl_photo_py(hw, command):
    hw.choose(exiftool=hw.root / "gone")
    one_line(hw.run("jxl_photo.py", command, hw.src, hw.out, "--mode", "2"), "ExifTool")
    hw.nothing_started()


def test_row7_a_missing_visual_c_is_named():
    c = wp._common
    for rc in (0xC0000135, 0xC0000135 - (1 << 32)):
        assert "Visual C++" in c._exit_code_text(rc) and "winget install" in c._exit_code_text(rc)
    assert c._exit_code_text(1) == "exit code 1" and c._exit_code_text(None) == "exit code None"


def test_row7_no_answer_stops(monkeypatch, hw):
    """A program that never answers: the wait ends, and the program with it."""
    c = wp._common
    monkeypatch.setattr(c, "_PROGRAM_WAIT", 1)
    got = c._program_answers([("a", sys.executable, sys.executable,
                               ["-c", "import time; time.sleep(60)"]),
                              ("b", sys.executable, sys.executable, ["-c", "print('1.2.3')"]),
                              ("c", "x", str(hw.root / "none.exe"), [])])
    assert got["a"] == (None, "no answer in 1 s")
    assert got["b"][0].strip() == "1.2.3" and got["c"][0] is None


def test_row9_an_exiftool_updated_in_its_folder_runs_with_a_warning(w):
    w.choose(exiftool=Path(WHICH["exiftool"]).parent, _versions={"exiftool": "13.10"})
    r = w.encode("--distance", "0.1")
    assert r.returncode == 0 and w.made(), r.said
    assert re.search(rf"WARNING \| Program: ExifTool {re.escape(exiftool_version())}, chosen in "
                     r"jxl-photo: .* \(it was 13\.10 when it was chosen\)", r.said), r.said


def test_row11_an_empty_variable_is_the_path(w):
    w.choose(masters=w.root / "gone")
    r = w.encode(env={"JXLPHOTO_PROGRAMS": ""})
    assert r.returncode == 0 and "Program:" not in r.said, r.said


@pytest.mark.parametrize("name,words", [("typo.json", "cannot be used"),
                                        ("only-a-name.json", "whole path")])
def test_row12_a_variable_that_names_no_file_stops(w, name, words):
    r = w.encode(env={"JXLPHOTO_PROGRAMS": name if "only" in name else w.root / name})
    one_line(r, words)
    w.nothing_started()


@needs_old
def test_the_variable_names_another_file(w):
    w.choose(masters=w.root / "gone")
    other = w.root / "他の [1].json"
    w.choose(masters=OLD, _file=other)
    r = w.encode(env={"JXLPHOTO_PROGRAMS": other})
    assert r.returncode == 0 and maker(w.made()[0]) == "0.11.2", r.said


def test_an_account_without_a_user_folder_has_chosen_nothing(hw):
    env = {k: None for k in ("USERPROFILE", "HOME", "HOMEPATH", "HOMEDRIVE")}
    r = hw.encode(env=dict(env, APPDATA=hw.root / "appdata"))
    assert r.returncode == 0 and hw.made(), r.said


def test_a_file_with_a_bom_is_read(hw):
    hw.choose(masters=hw.root / "gone")
    hw.file.write_bytes(b"\xef\xbb\xbf" + hw.file.read_bytes())
    one_line(hw.encode(), "is not in")


def test_never_the_current_or_a_photo_folder(hw):
    for d in (hw.cwd, hw.src, hw.out):
        hw.choose(masters=hw.root / "gone", _file=d / ".jxl_photo_programs.json")
    (hw.out / ".jxl_photo_programs.json").rename(hw.root / "x.json")
    r = hw.encode()
    assert r.returncode == 0, r.said


@needs_old
def test_row13_gone_during_the_run_is_an_error_never_the_path_s(hw, monkeypatch):
    """The folder goes away after the check, before the first file."""
    d = hw.libjxl("vanishes [x]", "0.11.2")
    hw.choose(masters=d)
    code = ("import runpy, shutil, sys\n"
            f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
            "import jxl_tiff_encoder as e\n"
            "real = e._common._log_programs\n"
            "def gone(g):\n"
            f"    real(g); shutil.rmtree({str(d)!r})\n"
            "e._common._log_programs = gone\n"
            "e.main()\n")
    boot = hw.root / "boot.py"
    boot.write_text(code, encoding="utf-8")
    r = hw.run(boot, hw.src, hw.out, "--mode", "2", "--distance", "0.01", "--scan-distance", "0.01")
    assert r.returncode == 1 and not hw.made(), r.said
    assert str(d / "cjxl.exe").replace("\\", "\\\\") in r.said or str(d / "cjxl.exe") in r.said


@needs_old
@pytest.mark.parametrize("after", [1, 4, 6])
def test_row13_gone_in_the_middle_of_a_deleting_run(hw, after):
    """The folder goes away after some starts of its programs: a TIFF whose
    JXL is not whole and proven stays."""
    d = hw.libjxl("vanishes [x]", "0.11.2")
    hw.choose(masters=d)
    for i in range(3):
        shutil.copy2(hw.src / "a [1].tif", hw.src / f"b{i}.tif")
    before = {p.name for p in hw.src.glob("*.tif")}
    boot = hw.root / "boot.py"
    boot.write_text(
        "import os, sys\n"
        f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
        "import jxl_tiff_encoder as e\n"
        "real, n = e._common._start_tool, [0]\n"
        "def start(cmd, **kw):\n"
        "    if 'jxl' in os.path.basename(str(cmd[0])):\n"
        "        n[0] += 1\n"
        f"        if n[0] == {after}:\n"
        f"            os.rename({str(d)!r}, {str(d) + ' away'!r})\n"
        "    return real(cmd, **kw)\n"
        "e._common._start_tool = start\n"
        "e.main()\n", encoding="utf-8")
    r = hw.run(boot, hw.src, "--mode", "8", "--distance", "0.05", "--scan-distance", "0.05",
               "--delete-source", "--delete-confirm-off", "--workers", "1")
    left = {p.name for p in hw.src.glob("*.tif")}
    jxl = {p.stem + ".tif" for p in hw.src.glob("*.jxl")}
    # Gone while the JXLs are made: errors. At the check before the delete:
    # the sources are kept, which is no error (docs/automation.md).
    assert r.returncode == (0 if after == 6 else 1) and left, r.said
    assert "the program chosen in jxl-photo" in r.said
    assert before - left <= jxl, r.said                 # what went has its JXL
    assert all(maker(p) == "0.11.2" for p in hw.src.glob("*.jxl"))


@needs_old
def test_row14_the_next_process_takes_the_new_choice(hw):
    hw.choose(masters=OLD)
    assert hw.encode().returncode == 0 and maker(hw.made()[0]) == "0.11.2"
    hw.file.unlink()
    r = hw.encode("--overwrite")
    assert r.returncode == 0 and maker(hw.made()[0]) == NEW_VERSION, r.said


@needs_old
def test_row15_a_choice_taken_back_does_not_live_on_in_a_child(w):
    """What a wizard that is still open hands to its children."""
    env = {"JXLPHOTO_PROGRAMS_ADDED": str(OLD),
           "PATH": os.environ["PATH"] + os.pathsep + str(OLD),
           "JXLPHOTO_PROGRAMS_MAGICK_HOME": str(w.root)}
    r = w.encode(env=env)
    assert r.returncode == 0 and maker(w.made()[0]) == NEW_VERSION, r.said


def test_row15_what_was_added_comes_out_again():
    c = wp._common
    a, b = r"C:\a [x]", r"C:\b"
    environ = {"PATH": os.pathsep.join([a, r"C:\own", r"C:\x", a, b]),
               "JXLPHOTO_PROGRAMS_ADDED": os.pathsep.join([a, b]),
               "JXLPHOTO_PROGRAMS_MAGICK_HOME": r"C:\home"}
    assert c._path_without_chosen(environ) == (
        os.pathsep.join([a, r"C:\own", r"C:\x"]), r"C:\home")
    # A program that set its own meanwhile (the Windows program's launcher).
    environ["MAGICK_HOME"] = r"C:\own\magick"
    assert c._path_without_chosen(environ)[1] == r"C:\own\magick"


@needs_old
@pytest.mark.parametrize("script,rc", [("jxl_tiff_encoder.py", 2), ("jxl_tiff_decoder.py", 2)])
def test_row16_an_old_libjxl_for_everything_stops(hw, script, rc):
    hw.choose(libjxl=OLD)
    one_line(hw.run(script, hw.src, hw.out, "--mode", "2"), "masters only")
    hw.nothing_started()


def test_row16_older_than_the_oldest_stops_for_masters_too(hw):
    hw.choose(masters=HERE, _versions={"masters": "0.10.4"})
    one_line(hw.encode(), "0.11.2 is the oldest")


def _serve(hw, **kw):
    job = json.dumps({"id": "1", "input": str(hw.src / "a [1].tif"), "output": str(hw.out)})
    return hw.run("jxl_tiff_encoder.py", "--serve", "--mode", "0", "--distance", "0.01",
                  "--scan-distance", "0.01", stdin=job + "\n" + job.replace('"1"', '"2"') + "\n",
                  **kw)


@needs_old
def test_row18_serve_runs_the_chosen_one_for_all_jobs(w):
    w.choose(masters=OLD)
    r = _serve(w)
    lines = [json.loads(x) for x in r.stdout.splitlines()]
    assert r.returncode == 0 and lines[0]["serve"] == 1 and lines[1]["exit"] == 0, r.said
    assert maker(w.made()[0]) == "0.11.2"
    assert w.log_text().count("Program: libjxl 0.11.2, chosen in jxl-photo for masters") == 1


def test_row19_serve_with_a_gone_one_never_starts(w):
    w.choose(masters=w.root / "gone")
    r = _serve(w)
    assert r.returncode == 2 and r.stdout == "", r.said
    assert r.stderr.startswith("--serve cannot start: libjxl 0.11.2, chosen in jxl-photo"), r.said
    w.nothing_started()


# --- Rows 20 to 22: the wizard --------------------------------------------------------

def test_row20_the_menu_says_it_and_offers_the_setup(hw):
    hw.choose(masters=hw.root / "gone [x]")
    r = hw.run("jxl_photo.py", stdin="n\n")
    assert r.returncode == 2 and "is not in" in r.said and "Open the setup now?" in r.said, r.said


def test_row21_a_preset_stops(hw):
    hw.choose(masters=hw.root / "gone")
    r = hw.run("jxl_photo.py", "--run-preset", "anything")
    one_line(r, "is not in")


@pytest.mark.parametrize("argv", [["--help"], ["--version"], ["--list-presets"],
                                  ["encode", "--help"], ["encode", "--version"]])
def test_row22_never_stopped_by_it(hw, argv):
    hw.choose(masters=hw.root / "gone")
    r = hw.run("jxl_photo.py", *argv)
    assert r.returncode == 0 and "chosen in jxl-photo" not in r.said, r.said


@needs_old
def test_row2b_the_wizard_counts_the_masters_libjxl(monkeypatch, hw):
    c = wp._common
    hw.choose(masters=OLD)
    monkeypatch.setenv("JXLPHOTO_PROGRAMS", str(hw.file))
    monkeypatch.setenv("PATH", SYSTEM32)
    try:
        assert wp._refresh_programs() is None
        assert not c._CHOSEN and c._CHOICE["masters"] == str(OLD / "cjxl.exe")
        assert str(OLD) not in os.environ["PATH"]
        import jxl_tiff_encoder as enc
        assert enc._cjxl_cmd is None
        assert wp._child_distance_floor() == 0.01 and wp._child_floor_known()
        cfg = type("C", (), {"config": type("X", (), {})(), "_check_tiff_support": lambda s: True,
                             "_check_imagecodecs": lambda s: True})()
        status = wp.DependencyChecker(cfg).check_dependencies(persist=False)
        assert status["masters"] and not status["cjxl"]
        need = wp.InteractiveMenu._task_unavailable
        assert need("tiff", "jxl", "", status) is None
        assert need("jxl", "jxl", "", status) == "cjxl, djxl"
        assert "has its own" in wp.DependencyChecker(cfg).format_status_line(status)
    finally:
        c._forget_chosen()


@needs_other
def test_the_wizard_chooses_again_after_its_setup(monkeypatch, hw):
    """The choice changes under an open wizard: what its loaded scripts
    remember of the tools goes, and the PATH comes back as it was."""
    import jxl_jpeg_transcoder as tr
    import jxl_tiff_encoder as enc
    c = wp._common
    before = os.environ["PATH"]
    monkeypatch.setenv("PATH", before)
    monkeypatch.setenv("MAGICK_HOME", str(hw.root))
    monkeypatch.setattr(tr, "MAGICK_AVAILABLE", False)
    d = hw.libjxl("他 [1]", OTHER)
    monkeypatch.setenv("JXLPHOTO_PROGRAMS", str(hw.file))
    try:
        assert enc._tool_version("cjxl") == wp._common._libjxl_tuple(NEW_VERSION)
        hw.choose(libjxl=d, magick=Path(WHICH["magick"]).parent, _versions={"libjxl": OTHER})
        assert wp._refresh_programs() is None
        assert enc._tool_version("cjxl") == c._libjxl_tuple(OTHER) and tr.MAGICK_AVAILABLE
        assert os.environ["PATH"].startswith(before + os.pathsep + str(d))
        assert "MAGICK_HOME" not in os.environ
        hw.file.write_text('{"schema": 1, "programs": [], "use": {}}', encoding="utf-8")
        assert wp._refresh_programs() is None
        assert os.environ["PATH"] == before and os.environ["MAGICK_HOME"] == str(hw.root)
        assert enc._tool_version("cjxl") == c._libjxl_tuple(NEW_VERSION) and not c._CHOSEN
    finally:
        c._forget_chosen()


def test_a_broken_choice_leaves_nothing_behind(monkeypatch, hw):
    """The masters' libjxl was fine, ExifTool was not: no part of it counts."""
    c = wp._common
    hw.choose(masters=HERE, libjxl=HERE, exiftool=hw.root / "gone",
              _versions={"masters": NEW_VERSION, "libjxl": NEW_VERSION})
    monkeypatch.setenv("JXLPHOTO_PROGRAMS", str(hw.file))
    monkeypatch.setenv("PATH", os.environ["PATH"])
    try:
        assert "gone" in wp._refresh_programs()
        assert not c._CHOSEN and c._CHOICE["masters"] is None and not c._CHOICE["said"]
        assert "JXLPHOTO_PROGRAMS_ADDED" not in os.environ and not c._tool_version._found
    finally:
        c._forget_chosen()


@needs_old
def test_another_tool_in_a_chosen_folder_does_not_run(hw):
    """A folder with every tool in it, chosen for its libjxl alone: its
    ExifTool (here no program at all) is not what runs."""
    d = hw.libjxl("all tools [1]", "0.11.2")
    (d / "exiftool.exe").write_bytes(b"not a program")
    hw.choose(masters=d)
    r = hw.encode()
    assert r.returncode == 0 and maker(hw.made()[0]) == "0.11.2", r.said


# --- The other two tools ------------------------------------------------------------

def test_all_chosen_and_nothing_on_the_path(w):
    """With a MAGICK_HOME that names another copy: it is taken out."""
    foreign = w.root / "other magick"
    foreign.mkdir()
    (foreign / "policy.xml").write_text("<policymap><policy domain='coder' rights='none' "
                                        "pattern='*' /></policymap>", encoding="utf-8")
    w.choose(libjxl=HERE, exiftool=Path(WHICH["exiftool"]).parent,
             magick=Path(WHICH["magick"]).parent, _versions={"libjxl": NEW_VERSION})
    r = w.encode("--distance", "0.1", env={"PATH": SYSTEM32, "MAGICK_HOME": foreign})
    assert r.returncode == 0 and w.made(), r.said
    r = w.run("jxl_jpeg_transcoder.py", w.out, w.root / "jpg", "--mode", "2", "--to-srgb",
              env={"PATH": SYSTEM32, "MAGICK_HOME": foreign})
    assert r.returncode == 0 and list((w.root / "jpg").glob("*.jp*g")), r.said
    for label in ("libjxl", "ExifTool", "ImageMagick"):
        assert f"Program: {label} " in r.said


def test_the_name_exiftool_never_leads_to_the_path_s_copy(tmp_path):
    """A chosen folder that holds only exiftool(-k).exe, and an exiftool.exe on
    the PATH: the scripts ask for the first name first."""
    d = tmp_path / "k"
    d.mkdir()
    (d / "exiftool(-k).exe").write_bytes(b"x")
    found = wp._common._program_files("exiftool", str(d))
    assert set(found) == {"exiftool", "exiftool-k", "exiftool(-k)"}
    assert set(found.values()) == {str(d / "exiftool(-k).exe")}

"""The package (gui/package/): what the build refuses, the workflow of a release, and
the two built programs, when there is a build (dist/jxl-photo): from a folder with
spaces, a percent sign and Japanese, in an environment without a Python. The menu's
commands are also asked of the sources."""
import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")
if os.name != "nt":
    pytest.skip("Windows only", allow_module_level=True)

import _script_host  # noqa: E402
from gui import paths, toolkit  # noqa: E402

spec = importlib.util.spec_from_file_location("package_build", ROOT / "gui" / "package" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

DIST = ROOT / "dist" / "jxl-photo"
BUILT = all((DIST / f"{n}.exe").is_file() for n in build.PROGRAMS)
VERSION = paths.version()


# --- the build -------------------------------------------------------------------------------------

def test_a_tool_only_with_its_sum(tmp_path, monkeypatch):
    f = tmp_path / build.TOOLS["libjxl"][0].rsplit("/", 1)[1]
    monkeypatch.setattr(build.urllib.request, "urlopen", lambda *a, **k: pytest.fail("a download nobody asked for"))
    with pytest.raises(SystemExit) as e:
        build.archive(tmp_path, "libjxl")
    assert "missing" in str(e.value)
    f.write_bytes(b"something else")
    with pytest.raises(SystemExit) as e:
        build.archive(tmp_path, "libjxl", fetch=True)
    assert "SHA-256" in str(e.value)
    monkeypatch.setitem(build.TOOLS, "libjxl", (build.TOOLS["libjxl"][0], hashlib.sha256(b"something else").hexdigest()))
    assert build.archive(tmp_path, "libjxl") == f


def test_every_address_is_one_file_with_a_sum():
    for url, sha in build.TOOLS.values():
        assert url.startswith("https://") and re.fullmatch(r"[0-9a-f]{64}", sha) and "latest" not in url


def package(tmp_path, *parts):
    out = tmp_path / "out"
    for n in ("libjxl", "exiftool"):
        (out / "tools" / n).mkdir(parents=True)
    c = out / "_internal" / "imagecodecs" / "licenses"
    c.mkdir(parents=True)
    for n in range(67):
        (c / f"LICENSE-{n}").write_text("x", "utf-8")
    for n in ("libjxl", "exiftool", *parts):
        (out / "licenses" / n).mkdir(parents=True)
        (out / "licenses" / n / "LICENSE").write_text("terms " * 50, "utf-8")
    return out


def test_no_package_without_every_licence(tmp_path):
    out = package(tmp_path, "numpy", "WebView2")
    build.all_licensed(out, {"numpy", "WebView2"})
    said = (out / "licenses" / "README.txt").read_text("utf-8")
    assert all(f"  {n}\n" in said for n in ("numpy", "WebView2", "libjxl", "exiftool"))

    def stops(names, what):
        with pytest.raises(SystemExit) as e:
            build.all_licensed(out, names)
        assert what in str(e.value)
    stops({"numpy", "newcomer"}, "newcomer")                          # a package more
    (out / "licenses" / "numpy" / "LICENSE").write_text("", "utf-8")
    stops({"numpy"}, "numpy")                                         # an empty text
    (out / "tools" / "another").mkdir()
    stops(set(), "another")                                           # a tool more
    shutil.rmtree(out / "tools" / "another")
    shutil.rmtree(out / "_internal")
    stops(set(), "imagecodecs")


def test_whose_a_file_is(tmp_path):
    base, site = tmp_path / "py", tmp_path / "venv" / "site-packages"
    f = site / "numpy" / "x.py"
    of = {os.path.normcase(f.resolve()): "numpy"}
    who = lambda p: build.owner(p, base, site, of)
    assert who(f) == "numpy" and who(site / "stranger" / "x.py") == ""                    # nobody's: the build stops
    assert who(site / "webview" / "lib" / "Microsoft.Web.WebView2.Core.dll") == "WebView2" == who(site / "webview" / "lib" / "WebView2Loader.dll")
    assert who(base / "Lib" / "json" / "x.py") == "Python" and who(ROOT / "gui" / "app.py") == "jxl-photo"
    assert who(r"C:\Windows\System32\VCOMP140.DLL") == build.WINDOWS and who(r"C:\Windows\System32\other.dll") == "" == who(tmp_path / "x.dll")


def test_a_part_without_a_known_owner_stops_the_build(tmp_path):
    with pytest.raises(SystemExit) as e:
        build.package_licences(tmp_path / "out", tmp_path / "py", tmp_path / "site", [str(tmp_path / "strange.dll")])
    assert "strange.dll" in str(e.value)


def test_the_version_stands_in_one_place(tmp_path, monkeypatch):
    r = subprocess.run([sys.executable, str(ROOT / "gui" / "package" / "build.py"), "--version"], capture_output=True, text=True)
    assert r.stdout.strip() == VERSION and r.returncode == 0
    for f in [*(ROOT / "gui" / "package").rglob("*"), *(ROOT / ".github").rglob("*")]:
        if f.is_file():
            assert VERSION not in f.read_text("utf-8", "replace"), f
    for n in toolkit.SCRIPTS:
        (tmp_path / n).write_text('TOOLKIT_VERSION = "3.0.0-beta1"\n', "utf-8")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "WORK", tmp_path)
    assert build.version() == "3.0.0-beta1"
    build.version_info("3.0.0-beta1")
    said = (tmp_path / f"{paths.MENU}.version.txt").read_text("utf-8")
    assert "filevers=(3,0,0,0)" in said and "'ProductVersion', '3.0.0-beta1'" in said and f"{paths.MENU}.exe" in said
    (tmp_path / toolkit.SCRIPTS[3]).write_text('TOOLKIT_VERSION = "3.0.0-beta2"\n', "utf-8")
    with pytest.raises(SystemExit):
        build.version()


def test_no_link_is_dead_in_the_scripts_zip(tmp_path, monkeypatch):
    """Of any page in it. What is only in the repository (AGENTS.md, most of tools) is linked there."""
    import posixpath
    import urllib.parse
    import zipfile
    monkeypatch.setattr(build, "WORK", tmp_path)
    with zipfile.ZipFile(build.python_zip(tmp_path, "0")) as z:
        there = {n.rstrip("/") for n in z.namelist()}
        links = [(n, urllib.parse.unquote(a or b)) for n in sorted(there) if n.endswith(".md")
                 for a, b in re.findall(r'\]\(([^)\s#:]+)[)#]|(?:src|href|srcset)="([^"#:]+)"', re.sub(r"```.*?```", "", z.read(n).decode("utf-8"), flags=re.DOTALL))]
    assert len({n for n, _ in links}) > 20 and len(links) > 200
    assert not [(n, x) for n, x in links if posixpath.normpath(posixpath.join(posixpath.dirname(n), x)) not in there]


def test_a_beta_is_known_to_the_scripts():
    import jxl_photo
    import jxl_photo_common
    order = ["2.31.3", "3.0.0-dev4", "3.0.0-beta1", "3.0.0-beta2", "3.0.0-beta10", "3.0.0-rc1", "3.0.0"]
    got = [jxl_photo_common._toolkit_version_key(v) for v in order]
    assert None not in got and got == sorted(got) and len(set(got)) == len(got)
    # The menu only asks "is a release out that I do not have": test versions of one number are one step to it.
    old, *tests, new = [jxl_photo._version_key(v) for v in order]
    assert None not in tests and len(set(tests)) == 1 and old < tests[0] < new


# --- the workflow ------------------------------------------------------------------------------------------

def test_the_workflow_pins_and_asks_for_little():
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text("utf-8")
    used = re.findall(r"uses: (\S+)(.*)", text)
    assert used and all(re.fullmatch(r"actions/[\w-]+@[0-9a-f]{40}", a) and re.search(r"# v\d+\.\d+\.\d+", note) for a, note in used)
    assert re.search(r"^permissions: \{\}", text, re.M) and "secrets." not in text and "pull_request" not in text
    jobs = dict(re.findall(r"^  (\w+):\n((?:    .*\n|\n)+)", text.split("\njobs:\n")[1], re.M))
    writes = {n: set(re.findall(r"^      ([\w-]+): write", j, re.M)) for n, j in jobs.items()}
    assert writes == {"build": set(), "attest": {"id-token", "attestations"}, "draft": {"contents"}}         # what runs foreign code may write nothing
    assert "--draft" in jobs["draft"] and "persist-credentials: false" in jobs["build"]
    assert all("startsWith(github.ref, 'refs/tags/')" in jobs[n].split("steps:")[0] for n in ("attest", "draft"))         # a branch gets neither
    assert jobs["build"].index("upload-artifact@") < jobs["build"].index("pip install") < jobs["build"].index("-m pytest")          # stored before the tests can touch it
    assert text.count("pip install") == text.count("--require-hashes") == 1
    for run in re.findall(r"run: (?:\|\n((?:          .*\n|\n)+)|(.*))", text):
        assert "${{" not in "".join(run)                             # a name of a branch or a tag is never part of a command


@pytest.mark.parametrize("private,tag,build_,attest,made", [
    (False, True, "success", "success", True), (False, True, "success", "skipped", False), (False, True, "success", "failure", False),
    (True, True, "success", "skipped", True), (True, True, "success", "failure", False), (True, True, "failure", "skipped", False),
    (False, False, "success", "skipped", False), (True, False, "success", "skipped", False)])
def test_when_a_draft_is_made(private, tag, build_, attest, made):
    """The condition of the workflow itself, worked out: without a signature only in a private copy."""
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text("utf-8")
    rule = re.search(r"  draft:\n.*?if: >-\n(.*?)\n    runs-on", text, re.S)[1]
    for a, b in (("&&", " and "), ("||", " or "), ("!cancelled()", "True"), ("startsWith(github.ref, 'refs/tags/')", str(tag)), ("needs.build.result", repr(build_)),
                 ("needs.attest.result", repr(attest)), ("github.event.repository.private", str(private))):
        rule = rule.replace(a, b)
    assert re.fullmatch(r"[\sa-zA-Z'=()]+", rule) and bool(eval("(" + rule + ")")) is made


def test_every_package_has_its_sum():
    for f in ("requirements.txt", "requirements-test.txt"):
        lines = [ln for ln in (ROOT / "gui" / "package" / f).read_text("utf-8").splitlines() if ln and not ln.startswith("#")]
        assert lines and all(re.fullmatch(r"[\w-]+==[\w.]+ --hash=sha256:[0-9a-f]{64}", ln) for ln in lines)
        assert len(build.wanted(f)) == len(lines) and "--hash" not in "".join(build.wanted(f))


def test_the_names_are_written_in_one_place():
    """The other way round (the menu under its old name) is one line of gui/paths.py."""
    from gui import others
    assert list(build.PROGRAMS) == [paths.WINDOW, paths.MENU] and all(others._PACKED.fullmatch(n + ".exe") for n in build.PROGRAMS)
    for f in ("package/README.txt", "package/jxl-photo.spec", "package/build.py", "menu.py", "thumbs.py"):
        text = (ROOT / "gui" / f).read_text("utf-8")
        assert f"{paths.MENU}.exe" not in re.sub(r'(?s)""".*?"""', "", text), f


# --- the menu's commands, of the built programs and of the sources --------------------------------------------------

ANSWERS = Path(__file__).with_name("gui_console_helper.py")
PYTHON = Path(getattr(sys, "_base_executable", sys.executable))


@pytest.fixture(scope="module")
def place(tmp_path_factory):
    """A home of its own, a copy of the program in a hostile folder, four photos."""
    top = tmp_path_factory.mktemp("pk")
    p = Place(top)
    if BUILT:
        p.app = top / "写真 [app] 100% & co" / "jxl-photo"
        shutil.copytree(DIST, p.app)
    d = p.photos / "A [final]" / "_EXPORT" / "TIFF16"
    d.mkdir(parents=True)
    y, x = np.mgrid[0:200, 0:300]
    for n in ("encode", "写真"):
        tifffile.imwrite(d / f"{n}.tif", np.stack([x * 200, y * 300, (x + y) * 100], -1).astype(np.uint16), photometric="rgb", software="Capture One")
    p.one = d
    with open(top / "list.csv", "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("Source", "Destination", "Mode", "Direction", "ExportSubfolder", "ExportJxlFolder"), (p.photos, "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    preset = {"last_origin_format": "tiff", "last_dest_format": "jxl", "last_output_mode": "99", "last_effort": 3, "last_workers": 2, "last_manifest_path": str(top / "list.csv"),
              "last_conversion_type": "jxl_tiff_encoder", "last_distance": 0.1, "last_advanced_options": {"overwrite": False, "sync": True}, "last_overwrite_guard": False}
    (p.home / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"NIGHT": preset}}), "utf-8")
    return p


class Place:
    def __init__(self, top):
        self.top, self.home, self.photos, self.app = top, top / "home", top / "Fotos 写真 100% & co", None
        self.home.mkdir()
        (top / "tmp").mkdir()

    def env(self, exe):
        """As on a computer without a Python and without any of the tools; the sources get the tools of the build here."""
        e = {k: os.environ[k] for k in ("SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PROGRAMDATA", "WINDIR", "PATHEXT") if k in os.environ}
        e.update(PATH=r"C:\Windows\System32", TEMP=str(self.top / "tmp"), TMP=str(self.top / "tmp"), USERPROFILE=str(self.home), LOCALAPPDATA=str(self.home / "L"),
                 APPDATA=str(self.home / "A"), JXLGUI_DATA=str(self.home / "W"), JXLPHOTO_NO_UPDATE_CHECK="1", JXLPHOTO_THUMBNAIL_TIP="", JXLPHOTO_JXL_THUMB="0")
        if exe == "sources":
            import site
            e.update(JXLGUI_TOOLS=str(DIST / "tools"), PYTHONUSERBASE=site.getuserbase(), PYTHONPATH=str(Path(np.__file__).parents[1]))      # (PYTHON is the plain one; the packages may be those of an environment)
        return e

    def cmd(self, exe):
        if exe == "sources":
            return [str(PYTHON), str(ROOT / "jxl_photo_gui.pyw")]
        if not BUILT:
            pytest.skip("not built")
        return [str(self.app / exe)]

    def run(self, exe, *a, **k):
        return subprocess.run([*self.cmd(exe), *map(str, a)], env=self.env(exe), capture_output=True, text=True, encoding="utf-8",
                              **{"stdin": subprocess.DEVNULL, "timeout": 180, **k})

    def bare(self, exe, cmd, console=True, press=0, watch=""):
        """Started without any stream, in a hidden console or with none."""
        out = self.top / "answer.json"
        out.unlink(missing_ok=True)
        how = {"creationflags": subprocess.CREATE_NEW_CONSOLE, "startupinfo": subprocess.STARTUPINFO(dwFlags=1, wShowWindow=0)} if console else {"creationflags": subprocess.DETACHED_PROCESS}
        subprocess.run([sys.executable, str(ANSWERS), str(out), str(int(console)), str(press), str(watch), "--", *map(str, cmd)], env=self.env(exe), timeout=300, **how)
        return json.loads(out.read_text("utf-8"))

    def made(self):
        """The JXLs of the preset, which are taken away again."""
        got = sorted(f.name for f in self.photos.rglob("*.jxl"))
        for d in list(self.photos.rglob("16B_JXL")):
            shutil.rmtree(d)
        return got


WINDOW, MENU = f"{paths.WINDOW}.exe", f"{paths.MENU}.exe"
BOTH = (WINDOW, MENU)
needs_tools = pytest.mark.skipif(not (DIST / "tools" / "libjxl" / "cjxl.exe").is_file(), reason="needs the tools of a build")
who = pytest.mark.parametrize("exe", (*BOTH, "sources"))
ALL = ["encode.jxl", "写真.jxl"]


@who
@needs_tools
def test_words_and_exit_codes_through_pipes(place, exe):
    r = place.run(exe, "encode", "--version")
    assert (r.returncode, r.stdout, r.stderr) == (0, f"jxl-photo {VERSION}\n", "")
    r = place.run(exe, "decode", "x", "--nonsense")
    assert r.returncode == 2 and r.stdout == "" and "jxl_tiff_decoder.py: error: unrecognized arguments: --nonsense" in r.stderr
    r = place.run(exe, "--run-preset", "写真?")
    assert r.returncode == 2 and "no preset named '写真?'. Available: NIGHT" in r.stdout
    r = place.run(exe, "--list-presets")
    assert r.returncode == 0 and "NIGHT" in r.stdout
    assert place.run(exe, "--dry-run").returncode == 2                       # refused by the menu, not opened as a window


@who
@needs_tools
def test_serve(place, exe):
    p = subprocess.Popen([*place.cmd(exe), "encode", "--serve"], env=place.env(exe), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        first = json.loads(p.stdout.readline())
        assert first["serve"] == 1 and first["script"].startswith("jxl_tiff_encoder")
        logs = list((place.home / "L" / "jxl-photo" / "Logs").rglob(f"*_{p.pid}*.log"))
        assert logs                                                     # its log is found by the number of the process that was started
        p.stdin.close()
        assert p.wait(60) == 0
    finally:
        p.kill()
        p.wait()
        p.stdout.close()


@who
@needs_tools
def test_a_preset_in_a_task_without_any_output(place, exe):
    """No console, no pipe: nothing is shown, and all of it is done."""
    if exe != WINDOW or sys.getwindowsversion().build < 26100:
        pytest.skip("Windows opens a console for it, in full view")
    r = place.bare(exe, [*place.cmd(exe), "--run-preset", "NIGHT"], console=False)
    assert (r["code"], r["windows"], place.made()) == (0, 0, ALL), r                      # (red once on GitHub: r says which window it was)
    assert place.bare(exe, [*place.cmd(exe), "--run-preset", "none"], console=False)["code"] == 2
    assert place.bare(exe, [*place.cmd(exe), "encode", "--nonsense"], console=False)["code"] == 2


@who
@needs_tools
def test_a_preset_at_a_console(place, exe):
    r = place.bare(exe, [*place.cmd(exe), "--run-preset", "NIGHT"])
    assert r["code"] == 0 and place.made() == ALL and "encode.tif" in r["says"] and "Combined log" in r["says"]


@who
@needs_tools
def test_a_bat(place, exe):
    """It waits, sees the exit code, and its > and | work."""
    bat, log, cmd = place.top / "noite 100%.bat", place.top / "log.txt", subprocess.list2cmdline(place.cmd(exe)).replace("%", "%%")
    log.unlink(missing_ok=True)
    if exe != "sources":
        cmd = f'"{place.cmd(exe)[0]}"'.replace("%", "%%")
    bat.write_text("@echo off\r\nchcp 65001 >nul\r\n" + "".join(x + "\r\n" for x in (
        f'{cmd} --run-preset NIGHT >> "{log}" 2>&1', "echo ONE %ERRORLEVEL%", f'{cmd} encode --nonsense 2>> "{log}"', "echo TWO %ERRORLEVEL%",
        f'{cmd} encode --version | find "jxl-photo"', f"{cmd} --run-preset none >nul || echo FAILED", "exit /b 7")), "utf-8")
    r = place.bare(exe, ["SHELL", f'call "{bat}"'])
    assert r["code"] == 7 and place.made() == ALL
    assert [x for x in r["says"].splitlines() if x.strip()] == ["ONE 0", "TWO 2", f"jxl-photo {VERSION}", "FAILED"]
    said = log.read_text("utf-8")
    assert "Combined log" in said and "unrecognized arguments: --nonsense" in said


@who
@needs_tools
@pytest.mark.parametrize("press", [1, 2])
def test_ctrl_c(place, exe, press, tmp_path):
    """Once: the photos under way finish, no new one begins. No JXL is left half made."""
    src, out = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    y, x = np.mgrid[0:1800, 0:1800]
    noise = np.random.default_rng(1).integers(0, 900, (1800, 1800, 3), dtype=np.uint16)
    for i in range(14):
        tifffile.imwrite(src / f"{i:02}.tif", np.stack([x * 9, y * 7, (x + y) * (3 + i) % 60000], -1).astype(np.uint16) + noise, photometric="rgb", software="Capture One")
    r = place.bare(exe, [*place.cmd(exe), "encode", src, out, "--workers", "1", "--effort", "7"], press=press, watch=out)
    made = sorted(out.rglob("*.jxl"))
    # (a second press may come when the script is over and Python is leaving: that is Windows' own number)
    assert r["code"] in ((130,) if press == 1 else (130, 0xC000013A)) and "nterrupt" in r["says"] and len(made) < 14, r["says"][-2000:]
    if press == 1:
        assert made and "Ctrl+C again stops at once" in r["says"].replace("\n", "") and "RUN ABORTED: interrupted" in r["says"]
    djxl = DIST / "tools" / "libjxl" / "djxl.exe"
    assert all(subprocess.run([str(djxl), str(f), "--disable_output"], capture_output=True).returncode == 0 for f in made)


# --- PowerShell and the prompt wait ------------------------------------------------------------------------------------

SHELLS = {"7": shutil.which("pwsh"), "5.1": str(Path(os.environ.get("SYSTEMROOT", "C:/Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe")}


@who
@needs_tools
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("console", [True, False])
def test_a_powershell_script_waits_and_hears_the_exit_code(place, exe, shell, console):
    """Two presets in a row may not run at once, and a failure is one."""
    if not SHELLS[shell] or not os.path.exists(SHELLS[shell]):
        pytest.skip(f"no PowerShell {shell}")
    f, said = place.top / f"night {shell}.ps1", place.top / "ps.txt"
    said.unlink(missing_ok=True)
    call = "& " + " ".join("'" + x.replace("'", "''") + "'" for x in place.cmd(exe))
    f.write_text(f"$all = Get-ChildItem -LiteralPath '{place.photos}' -Recurse -Filter *.tif\n{call} --run-preset NIGHT\n"
                 f"\"$LASTEXITCODE $(@(Get-ChildItem -LiteralPath '{place.photos}' -Recurse -Filter *.jxl).Count)\" | Set-Content -LiteralPath '{said}'\n"
                 f"{call} --run-preset NOPE\n\"$LASTEXITCODE\" | Add-Content -LiteralPath '{said}'\nexit $LASTEXITCODE\n", "utf-8-sig")
    cmd = [SHELLS[shell], "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(f)]
    code = place.bare(exe, cmd)["code"] if console else subprocess.run(cmd, env=place.env(exe), capture_output=True, stdin=subprocess.DEVNULL, timeout=180).returncode
    assert place.made() == ALL and said.read_text("utf-8-sig").split() == ["0", "2", "2"] and code == 2


@who
@needs_tools
def test_typed_at_a_prompt(place, exe):
    """cmd reads its lines from a console, as from somebody who types: the next one comes when the command is over."""
    r = place.bare(exe, ["TYPED", subprocess.list2cmdline(place.cmd(exe)) + " --run-preset NOPE", "echo CODE %errorlevel%", "exit"])
    assert "CODE 2" in r["says"], r["says"][-1500:]


# --- whoever listens is gone -------------------------------------------------------------------------------------------------

def over(p, seconds):
    """Its exit code; None: it is still there, which is what may not be. It is ended then."""
    try:
        return p.wait(seconds)
    except subprocess.TimeoutExpired:
        _script_host.end_tree(p)
        p.wait()


@who
@needs_tools
@pytest.mark.parametrize("gone", ["one pipe", "stdout", "stderr"])
@pytest.mark.parametrize("what", ["list", "preset", "encode"])
def test_the_reader_goes(place, exe, what, gone, tmp_path):
    """One pipe: words and errors go into the same (2>&1). An end with its own code, never a wait."""
    args = {"list": ["--list-presets"], "preset": ["--run-preset", "NIGHT"], "encode": ["encode", place.one, tmp_path / "out"]}[what]
    p = subprocess.Popen([*place.cmd(exe), *map(str, args)], env=place.env(exe), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if gone == "one pipe" else subprocess.PIPE)
    try:
        if gone != "stderr":
            p.stdout.read(1)
            p.stdout.close()
        else:
            p.stderr.close()
        rest = (p.stdout if gone == "stderr" else p.stderr).read() if gone != "one pipe" else b""
        code = over(p, 90)
        made = place.made() if what == "preset" else sorted(f.name for f in (tmp_path / "out").rglob("*.jxl"))
        if gone == "stderr" or what == "encode":                          # nothing was lost to the work itself
            assert code == 0 and (what == "list" or made == ALL), (code, made, rest[-500:])
        else:
            assert code == 1, (code, rest[-500:])
    finally:
        p.kill()
        for f in (p.stdout, p.stderr):
            if f:
                f.close()


@who
@needs_tools
@pytest.mark.parametrize("what", ["preset", "encode", "serve"])
def test_the_caller_is_killed(place, exe, what, tmp_path):
    """As when somebody ends the program that called: nothing stays behind for ever."""
    args = {"preset": ["--run-preset", "NIGHT"], "encode": ["encode", str(place.one), str(tmp_path / "out")], "serve": ["encode", "--serve"]}[what]
    code = "import subprocess, sys; p = subprocess.Popen(sys.argv[1:], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); p.stdout.read(1); print(p.pid, flush=True); p.wait()"
    caller = subprocess.Popen([sys.executable, "-c", code, *place.cmd(exe), *args], env=place.env(exe), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    pid = int(caller.stdout.readline())
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype, k.WaitForSingleObject.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32]
    h = k.OpenProcess(0x00100001, False, pid)
    assert h
    caller.kill()
    caller.wait()
    caller.stdout.close()
    ended = k.WaitForSingleObject(h, 90000) == 0
    if not ended:
        k.TerminateProcess(ctypes.c_void_p(h), 1)
    k.CloseHandle(ctypes.c_void_p(h))
    place.made()
    assert ended


# --- the built programs alone ---------------------------------------------------------------------------------------------

both = pytest.mark.parametrize("exe", BOTH)
built = pytest.mark.skipif(not BUILT, reason="not built")


@built
def test_what_is_in_it():
    top = {f.name for f in DIST.iterdir()}
    assert top == {WINDOW, MENU, f"{WINDOW}.config", "_internal", "scripts", "tools", "licenses", "example", "README.txt"}
    assert {f.name for f in (DIST / "scripts").iterdir()} == set(toolkit.SCRIPTS)
    assert {d.name for d in (DIST / "tools").iterdir()} == {"libjxl", "exiftool", "imagemagick", "jxl-thumb"}
    assert {"WebView2", "proxy_tools", "jxl-thumb", "Python", "numpy", "exiftool"} <= {d.name for d in (DIST / "licenses").iterdir()}
    assert not [f for f in DIST.rglob("*") if not os.access(f, os.W_OK)]            # an update must be able to replace them


@built
@both
def test_a_photo_there_and_back(place, exe, tmp_path):
    a, b = tmp_path / "jxl 写真", tmp_path / "tif 100%"
    r = place.run(exe, "encode", place.one, a, "--distance", "0")
    assert r.returncode == 0 and sorted(f.name for f in a.rglob("*.jxl")) == ALL, r.stdout + r.stderr
    r = place.run(exe, "decode", a, b)
    assert r.returncode == 0, r.stdout + r.stderr
    for f in place.one.iterdir():
        back = next(b.rglob(f.name))
        assert np.array_equal(tifffile.imread(f), tifffile.imread(back))


@built
@both
def test_its_own_scripts_and_no_others(place, exe, tmp_path):
    r = place.run(exe, place.app / "scripts" / "jxl_recompressor.py", "--version")          # how the menu starts one
    assert r.returncode == 0 and r.stdout.strip() == f"jxl-photo {VERSION}"
    f = tmp_path / "jxl_tiff_encoder.py"
    f.write_text("print('ran')", "utf-8")
    r = place.run(exe, f)
    assert r.returncode and "ran" not in r.stdout and "not one of" in r.stderr


@built
@both
def test_the_edited_script_is_the_one_that_runs(place, exe):
    f = place.app / "scripts" / "jxl_photo_common.py"
    aside = f.with_name("aside")
    f.rename(aside)
    try:
        r = place.run(exe, "encode", "--version")
    finally:
        aside.rename(f)
    assert r.returncode and "jxl_photo_common.py is missing" in r.stderr


@built
def test_a_photo_with_the_name_of_a_command_opens(place):
    """As when it is dropped on the program: its whole path is the first word."""
    p = subprocess.Popen([*place.cmd(WINDOW), str(place.one / "encode.tif"), "--no-window"], env=place.env(WINDOW), stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        assert p.stdout.readline().startswith("http://127.0.0.1:")
        assert p.poll() is None
    finally:
        _script_host.end_tree(p)
        p.wait()
        p.stdout.close()
        p.stderr.close()


@built
@both
def test_the_setup_says_the_tools_come_with_the_program(place, exe):
    r = place.run(exe, "setup", "--json")
    d = json.loads(r.stdout.strip().splitlines()[-1])
    assert r.returncode == 0 and d["missing"] == [] and d["version"] == VERSION
    assert {x["place"]: (x["from"], x["ok"]) for x in d["runs"]} == {n: ("own", True) for n in ("libjxl", "exiftool", "magick")}


@built
def test_magick_needs_nothing_of_this_computer(place):
    """It wants a file of Microsoft's that a fresh Windows does not have."""
    import ctypes
    exe = place.app / "tools" / "imagemagick" / "magick.exe"
    p = subprocess.Popen([str(exe), "-size", "9000x9000", "plasma:", "-blur", "0x20", "null:"], env=place.env(""), stdin=subprocess.DEVNULL)
    try:
        k, s, found, end = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi"), "", time.time() + 20
        k.OpenProcess.restype = ctypes.c_void_p
        h = ctypes.c_void_p(k.OpenProcess(0x0410, False, p.pid))
        while not found and time.time() < end:
            mods, n = (ctypes.c_void_p * 500)(), ctypes.c_ulong()
            s.EnumProcessModules(h, mods, ctypes.sizeof(mods), ctypes.byref(n))
            for m in mods[:n.value // 8]:
                b = ctypes.create_unicode_buffer(1000)
                s.GetModuleFileNameExW(h, ctypes.c_void_p(m), b, 1000)
                if b.value.lower().endswith("vcomp140.dll"):
                    found = b.value
        k.CloseHandle(h)
        assert Path(found).parent == exe.parent, found
    finally:
        p.kill()
        p.wait()


@built
def test_the_programs_details():
    from gui import thumbs
    for n in build.PROGRAMS:
        assert thumbs.version(DIST / f"{n}.exe") == tuple(int(re.match(r"\d*", x).group() or 0) for x in VERSION.split(".")[:3])


@built
def test_the_programs_folder_stays_as_it_came(place):
    """After all of the above: nothing was written beside the program."""
    names = lambda d: {f.relative_to(d).as_posix() for f in d.rglob("*")}
    assert names(place.app) == names(DIST)

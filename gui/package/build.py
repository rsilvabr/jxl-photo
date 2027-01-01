"""Builds the package: dist/jxl-photo/ with its two programs, and what a release has.

    py -3.12 gui\\package\\build.py [--deps FOLDER] [--dist FOLDER] [--fetch] [--python EXE]

    jxl-photo-VERSION-windows-x64.zip    the window, the menu, the scripts, the tools
    jxl-photo-VERSION-python.zip         the scripts and their documentation
    SHA256SUMS.txt                       of both

VERSION is TOOLKIT_VERSION of the scripts, and stands nowhere else. FOLDER holds
the archives of the tools: by default the deps folder of a jxl-photo-exe beside
this repository, else build\\deps. They are used only with the right SHA-256.
--fetch downloads what is missing there; without it nothing is downloaded but the
Python packages, in the pinned versions, into .venv. --python names a Python that
has them already: then nothing is installed.

The build stops when something in the package has no licence text: put one into
gui\\package\\licenses\\NAME.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from gui import paths                               # noqa: E402
from gui.toolkit import SCRIPTS                     # noqa: E402  (all of jxl-photo's, as a folder of the user's has them)
VENV, WORK, DIST = ROOT / ".venv", ROOT / "build" / "package", ROOT / "dist"
NAME = "jxl-photo"                                      # the folder in the zip
PROGRAMS = {paths.WINDOW: "JXL Photo", paths.MENU: "JXL Photo, the menu"}      # what the properties of the files say
TAR = r"C:\Windows\System32\tar.exe"                     # bsdtar: .zip and .7z
TOOLS = {                                                # name: (address, SHA-256, the archive's name in the deps folder)
    "libjxl": ("https://github.com/libjxl/libjxl/releases/download/v0.13.0/jxl-x64-windows-static.7z",
               "d97b753ffcd0f992db2ab3ef7e896a6ba425cafe8332e5e6df6376f70e2b9ada"),
    # SourceForge keeps only the newer ExifTools; this is the Internet Archive's
    # copy of exiftool.org, the same file by its SHA-256.
    "exiftool": ("https://web.archive.org/web/20260529235244id_/https://exiftool.org/exiftool-13.59_64.zip",
                 "44b512b25af500724ba579d0a53c8fc5851628b692dd5e5d94ae4a15c2cba9ec"),
    "imagemagick": ("https://github.com/ImageMagick/ImageMagick/releases/download/7.1.2-27/ImageMagick-7.1.2-27-portable-Q16-HDRI-x64.7z",
                    "c7d6f13b3021db5d2e23876d85f06d6039a9a345236f0d32cdb73886ddfe70ed"),
    "jxl-thumb": ("https://github.com/rsilvabr/jxl-thumb/releases/download/v0.2.5/jxl-thumb-0.2.5-x64.zip",
                  "8e0c2b410ef9b8e70c8d3d6f15397830ff128370f173df1d56c634eb6fb7a483"),
}
# .NET reads this beside the window's .exe. The first line lets it start from a
# zip that came through a browser: Windows marks such files, and .NET would
# refuse to load them. The second keeps it sharp on screens of other scales.
CONFIG = """<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <runtime><loadFromRemoteSources enabled="true"/></runtime>
  <System.Windows.Forms.ApplicationConfigurationSection>
    <add key="DpiAwareness" value="PerMonitorV2"/>
  </System.Windows.Forms.ApplicationConfigurationSection>
</configuration>
"""


def step(text):
    print(f"\n== {text}", flush=True)


def rmtree(path):
    """Also what an archive marked read-only."""
    def again(f, p, _):
        os.chmod(p, 0o666)
        f(p)
    if path.exists():
        shutil.rmtree(path, onexc=again)


def version():
    """Of the scripts: all six have to say the same."""
    said = {n: paths.version_of(ROOT / n) for n in SCRIPTS}
    if len(set(said.values())) != 1 or not said[SCRIPTS[0]]:
        sys.exit(f"the scripts are of several versions: {said}")
    return said[SCRIPTS[0]]


def script(name, to):
    """One of the scripts, with the line ends the repository keeps, whatever this
    checkout has: two builds of one tag can then be compared file by file."""
    (to / name).write_bytes((ROOT / name).read_bytes().replace(b"\r\n", b"\n"))


# --- Python and its packages ---------------------------------------------------------------

def wanted(file="requirements.txt"):
    """The names and versions; the sums beside them are pip's to compare."""
    return re.findall(r"^([^\s#]+==\S+)", (HERE / file).read_text("utf-8"), re.M)


def python(given):
    """The Python that builds, with exactly the pinned packages."""
    py = given or VENV / "Scripts" / "python.exe"
    if not given and not py.exists():
        step("Python environment (.venv)")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
        (VENV / ".gitignore").write_text("*\n", "utf-8")
    pip = [str(py), "-m", "pip", "--disable-pip-version-check"]

    def lacking():
        have = {ln.strip().lower() for ln in subprocess.run(pip + ["freeze", "--all"], capture_output=True, text=True, check=True).stdout.splitlines()}
        return [w for w in wanted() if w.lower() not in have]
    if lacking() and not given:
        step("Python packages")
        # Every file by its SHA-256. One package is published only as sources, and
        # is built with the setuptools pinned here, not with today's.
        first = next(ln for ln in (HERE / "requirements.txt").read_text("utf-8").splitlines() if ln.startswith("setuptools=="))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "first.txt").write_text(first + "\n", "utf-8")
            for f in (Path(d) / "first.txt", HERE / "requirements.txt"):
                subprocess.run(pip + ["install", "--quiet", "--require-hashes", "--no-build-isolation", "-r", str(f)], check=True)
    if lacking():
        sys.exit(f"{py} does not have {', '.join(lacking())}")
    return py


def about(py):
    """(its own folder, the folder of its packages)."""
    out = subprocess.run([str(py), "-c", "import json, sys, sysconfig; print(json.dumps([sys.base_prefix, sysconfig.get_path('purelib'), sys.version_info[:2]]))"],
                         capture_output=True, text=True, check=True).stdout
    base, site, v = json.loads(out)
    if v != [3, 12]:
        sys.exit(f"{py} is Python {v[0]}.{v[1]}; 3.12 is needed")
    return Path(base), Path(site)


# --- the tools --------------------------------------------------------------------------------

def archive(deps, tool, fetch=False):
    """The tool's archive, and nothing else under its name."""
    url, sha = TOOLS[tool]
    f = deps / url.rsplit("/", 1)[1]
    if not f.is_file():
        if not fetch:
            sys.exit(f"{f} is missing (--fetch downloads it, --deps names another folder)")
        print(f"   {url}")
        deps.mkdir(parents=True, exist_ok=True)
        part = f.with_name(f.name + ".part")
        with urllib.request.urlopen(url, timeout=300) as r, open(part, "wb") as to:
            shutil.copyfileobj(r, to)
        os.replace(part, f)
    got = hashlib.sha256(f.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f"{f}: SHA-256 is {got}, not {sha}")
    return f


def unpack(deps, tool, fetch):
    into = WORK / f"x_{tool}"
    into.mkdir(parents=True)
    subprocess.run([TAR, "-xf", str(archive(deps, tool, fetch)), "-C", str(into)], check=True)
    return into


def keep(files, to):
    """Licence texts, each under a name of its own."""
    to.mkdir(parents=True, exist_ok=True)
    for f, name in files:
        if (to / name).exists():
            sys.exit(f"two licence texts of one name: {to / name}")
        shutil.copyfile(f, to / name)


def tools(deps, out, fetch):
    step("tools (libjxl, ExifTool, ImageMagick, jxl-thumb)")
    lic = out / "licenses"
    x = unpack(deps, "libjxl", fetch)
    (out / "tools" / "libjxl").mkdir(parents=True)
    for exe in ("cjxl.exe", "djxl.exe", "jxlinfo.exe", "butteraugli_main.exe", "ssimulacra2.exe"):
        shutil.copy2(next(x.rglob(exe)), out / "tools" / "libjxl" / exe)
    keep([(f, f.name) for f in next(x.rglob("licenses")).rglob("*") if f.is_file()], lic / "libjxl")

    src = next(unpack(deps, "exiftool", fetch).rglob("exiftool(-k).exe")).parent
    d = out / "tools" / "exiftool"
    shutil.copytree(src / "exiftool_files", d / "exiftool_files")
    shutil.copy2(src / "exiftool(-k).exe", d / "exiftool.exe")     # "-k" would wait for a key
    (d / "VERSION.txt").write_text(re.search(r"-([\d.]+)_", TOOLS["exiftool"][0]).group(1) + "\n", "utf-8")
    keep([(src / "exiftool_files" / "LICENSE", "LICENSE"), (src / "README.txt", "README.txt"),
          (src / "exiftool_files" / "Licenses_Strawberry_Perl.zip", "Licenses_Strawberry_Perl.zip")], lic / "exiftool")

    src = next(unpack(deps, "imagemagick", fetch).rglob("magick.exe")).parent
    d = out / "tools" / "imagemagick"
    d.mkdir()
    for f in src.iterdir():
        if f.suffix.lower() in (".xml", ".icc") or f.name == "magick.exe":
            shutil.copy2(f, d / f.name)
    # magick.exe needs this file of Microsoft's, which a fresh Windows does not
    # have; the archive leaves it out, and imagecodecs brought it for itself.
    shutil.copy2(out / "_internal" / "VCOMP140.DLL", d / "VCOMP140.DLL")
    keep([(src / f"{n}.txt", f"{n}.txt") for n in ("LICENSE", "NOTICE")], lic / "imagemagick")

    src = next(unpack(deps, "jxl-thumb", fetch).rglob("jxl_thumb.dll")).parent
    d = out / "tools" / "jxl-thumb"
    d.mkdir()
    for n in ("jxl_thumb.dll", "install.cmd", "uninstall.cmd", "clear_thumbnail_cache.cmd", "enable_explorer_details.cmd",
              "disable_explorer_details.cmd", "explorer_details.ps1", "README.md"):
        shutil.copy2(src / n, d / n)
    keep([(src / "LICENSE", "LICENSE"), *((f, f.name) for f in (src / "licenses").iterdir())], lic / "jxl-thumb")


# --- the licences ----------------------------------------------------------------------------------

TEXT = re.compile(r"(licen[cs]e|copying|notice|authors|dragon4_license)", re.I)
WINDOWS = "Microsoft C++ runtime"


def owner(file, base, site, of):
    """Which part a file inside the program belongs to; "" when nobody knows."""
    f = Path(file).resolve()
    if re.search(r"WebView2", f.name, re.I):             # it lies in pywebview's folder and is Microsoft's
        return "WebView2"
    key = os.path.normcase(f)
    if key in of:
        return of[key]
    if f.is_relative_to(site):
        return ""
    if re.fullmatch(r"(msvcp|vcruntime|vcomp|concrt|ucrtbase|api-ms-win-).*\.dll", f.name, re.I):
        return WINDOWS
    for place, name in ((WORK, "pyinstaller"), (base, "Python"), (ROOT, "jxl-photo")):
        if f.is_relative_to(place.resolve()):
            return name
    return ""


def package_licences(out, base, site, inside):
    """The texts of every part of the two programs; the names of those parts."""
    dists, of = {}, {}
    for d in importlib.metadata.distributions(path=[str(site)]):
        dists[d.name] = d
        for f in d.files or ():
            of[os.path.normcase(Path(d.locate_file(f)).resolve())] = d.name
    owners = {}
    for f in inside:
        owners.setdefault(owner(f, base, site, of), []).append(f)
    if "" in owners:
        sys.exit("not known whose these are, so neither is their licence:\n  " + "\n  ".join(owners[""][:20]))
    names = {*owners, "pyinstaller", "jxl-photo"}        # (the start of both programs is PyInstaller's)
    for name in names:
        texts = []
        if name in dists:
            for f in dists[name].files or ():
                p = f.parts
                if p[0].endswith(".dist-info") and TEXT.match(p[-1]):
                    texts.append((dists[name].locate_file(f), "-".join(p[2:] if p[1] == "licenses" else p[1:])))
        elif name in ("Python", WINDOWS):
            texts = [(base / "LICENSE.txt", "LICENSE.txt")]       # it holds Microsoft's terms for these too
        elif name == "jxl-photo":
            texts = [(ROOT / "LICENSE", "LICENSE")]
        own = HERE / "licenses" / name
        texts += [(f, f.name) for f in sorted(own.iterdir())] if own.is_dir() else []
        if texts:
            keep(texts, out / "licenses" / name)
    return names


def all_licensed(out, names):
    """Every part and every tool against what has a text. One without: no package."""
    names = {*names, *(d.name for d in (out / "tools").iterdir())}
    lic = out / "licenses"
    without = [n for n in names if not (lic / n).is_dir() or not any(f.stat().st_size > 200 for f in (lic / n).iterdir())]
    if without:
        sys.exit(f"no licence text for: {', '.join(without)} (put it into gui\\package\\licenses\\NAME)")
    codecs = out / "_internal" / "imagecodecs" / "licenses"
    if not codecs.is_dir() or len(list(codecs.iterdir())) < 60:
        sys.exit("the texts of the libraries inside imagecodecs are missing (_internal\\imagecodecs\\licenses)")
    lines = "".join(f"  {n}\n" for n in sorted(names, key=str.lower))
    (lic / "README.txt").write_text(
        "What is in this package and under which terms. One folder for each part:\n\n" + lines +
        "\nThe libraries inside imagecodecs have theirs in _internal\\imagecodecs\\licenses.\n"
        "ExifTool is free software under the terms of Perl itself; the Perl that runs it\nhas its own texts in exiftool\\Licenses_Strawberry_Perl.zip.\n", "utf-8")


# --- put together ------------------------------------------------------------------------------------

def version_info(v):
    n = ",".join([re.match(r"\d*", p).group() or "0" for p in (v.split(".") + ["0"] * 3)[:3]] + ["0"])
    for name, says in PROGRAMS.items():
        pairs = {"CompanyName": "rsilvabr", "FileDescription": says, "FileVersion": v,
                 "ProductName": "JXL Photo", "ProductVersion": v, "OriginalFilename": f"{name}.exe",
                 "LegalCopyright": "MIT License"}
        text = ", ".join(f"StringStruct({k!r}, {x!r})" for k, x in pairs.items())
        (WORK / f"{name}.version.txt").write_text(
            f"VSVersionInfo(ffi=FixedFileInfo(filevers=({n}), prodvers=({n})), kids=["
            f"StringFileInfo([StringTable('040904B0', [{text}])]), "
            "VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n", "utf-8")


def python_zip(dist, v):
    """The scripts for those who have a Python: with their pages, so that no link in the README is dead."""
    top = WORK / "python" / "jxl-photo-python"
    top.mkdir(parents=True)
    for n in SCRIPTS:
        script(n, top)
    for n in ("README.md", "README.pt-BR.md", "README.ja.md", "LICENSE"):
        shutil.copyfile(ROOT / n, top / n)
    shutil.copytree(ROOT / "docs", top / "docs")
    (top / "tools").mkdir()                             # the page without_jxl_photo.md leads there
    shutil.copyfile(ROOT / "tools" / "get_tiffs_back.py", top / "tools" / "get_tiffs_back.py")
    return Path(shutil.make_archive(str(dist / f"jxl-photo-{v}-python"), "zip", top.parent, top.name))


def put(out, dist):
    """The new program in the old one's place; beside it, when that one runs now."""
    dist.mkdir(parents=True, exist_ok=True)
    final, old = dist / NAME, dist / f"{NAME}-old"
    rmtree(old)
    if final.exists():
        try:
            os.rename(final, old)                       # Windows refuses while the program runs from there
        except OSError:
            final = dist / f"{NAME}-new"
            print(f"{NAME} is in use and stays as it is; the new one goes beside it")
            rmtree(final)
    shutil.move(str(out), str(final))
    try:
        rmtree(old)
    except OSError as e:                                # one of its tools still runs (the tests borrow them)
        print(f"{old} could not be cleared ({e}); the next build does it")
    return final


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    beside = ROOT.parent / "jxl-photo-exe" / "deps"
    ap.add_argument("--deps", type=Path, default=beside if beside.is_dir() else ROOT / "build" / "deps")
    ap.add_argument("--fetch", action="store_true", help="download the archives that are missing there")
    ap.add_argument("--dist", type=Path, default=DIST, help="where the program goes (default: dist)")
    ap.add_argument("--python", type=Path, help="a Python 3.12 with the pinned packages; nothing is installed")
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--version", action="store_true", help="say the version, and build nothing")
    o = ap.parse_args()
    v = version()
    if o.version:
        return print(v)
    if sys.version_info[:2] != (3, 12):
        sys.exit("Python 3.12 is needed: py -3.12 gui\\package\\build.py")
    from gui import parts
    parts.words(), parts.index()                         # a word twice or a page that is missing: said now, not by the user
    py = python(o.python)
    base, site = about(py)
    rmtree(WORK)
    WORK.mkdir(parents=True)
    version_info(v)
    step(f"PyInstaller (jxl-photo {v})")
    subprocess.run([str(py), "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                    "--distpath", str(WORK / "dist"), "--workpath", str(WORK / "work"),
                    str(HERE / "jxl-photo.spec")], check=True, cwd=WORK,
                   env=dict(os.environ, JXLGUI_BUILD=str(WORK), PYTHONDONTWRITEBYTECODE="1"))
    out = WORK / "dist" / NAME
    (out / f"{paths.WINDOW}.exe.config").write_text(CONFIG, "utf-8")
    step("jxl-photo's scripts")
    (out / "scripts").mkdir()
    for n in SCRIPTS:
        script(n, out / "scripts")
    tools(o.deps, out, o.fetch)
    step("licences")
    all_licensed(out, package_licences(out, base, site, json.loads((WORK / "inside.json").read_text("utf-8"))))
    text = (HERE / "README.txt").read_text("utf-8").replace("{WINDOW}", paths.WINDOW).replace("{MENU}", paths.MENU)
    (out / "README.txt").write_text(text, "utf-8", newline="\r\n")
    shutil.copytree(HERE / "example", out / "example")
    for f in out.rglob("*"):                             # an update must be able to replace them
        os.chmod(f, 0o666 if f.is_file() else 0o777)
    step("put in place")
    o.dist.mkdir(parents=True, exist_ok=True)
    zips = [] if o.no_zip else [python_zip(o.dist, v)]
    final = put(out, o.dist)
    size = sum(f.stat().st_size for f in final.rglob("*") if f.is_file())
    print(f"{final}  ({size / 1e6:.0f} MB)")
    if not o.no_zip and final.name == NAME:
        zips.insert(0, Path(shutil.make_archive(str(o.dist / f"jxl-photo-{v}-windows-x64"), "zip", o.dist, NAME)))
        (o.dist / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256(z.read_bytes()).hexdigest()}  {z.name}\n" for z in zips), "utf-8", newline="\n")
        for z in zips:
            print(f"{z}  ({z.stat().st_size / 1e6:.1f} MB)")
    rmtree(WORK)


if __name__ == "__main__":
    main()

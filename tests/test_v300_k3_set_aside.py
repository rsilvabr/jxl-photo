"""Setting originals aside (3.0.0): the look, the press, the way back.

The photos are made here, converted by the real scripts with the real tools,
and judged by CONTENT: after every press each photo that was there is in the
library or in the folder, whole; every JXL is unchanged; none is new.

Each run gets a home folder of its own (USERPROFILE of the child), and the
library lies in it: originals then go to <that home>\\jxl-photo set aside,
never to the root of a real drive.

The table (`ROWS`) is the state table of the plan (261223_G12, section 3): one
library holds one photo per row, one look and one press judge them all.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import time
import types
from pathlib import Path

import numpy as np
import pytest

tifffile = pytest.importorskip("tifffile")
Image = pytest.importorskip("PIL.Image")

REPO = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or Path(__file__).resolve().parent.parent)
ENC, TRA, DEC, REC = ("jxl_tiff_encoder.py", "jxl_jpeg_transcoder.py", "jxl_tiff_decoder.py",
                      "jxl_recompressor.py")
ASIDE, JOURNAL = "jxl-photo set aside", "jxlphoto_set_aside.jsonl"
windows = pytest.mark.skipif(os.name != "nt", reason="a rule of Windows")
pytestmark = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")
MODE = ["--mode", "7", "--export-subfolder", "TIFF16", "--effort", "1", "--workers", "4",
        "--explorer-thumbnail", "off"]
SYNC = [*MODE, "--distance", "0.05", "--sync"]


# --- made photos ---------------------------------------------------------------

def _pixels(seed, eight=False, w=96, h=72):
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([np.sin(x / (5 + seed % 7) + c + seed) + np.cos(y / (4 + seed % 5) - c * seed)
                  for c in range(3)], -1) * 0.2 + 0.5
    a += np.random.default_rng(seed).normal(0, 0.01, a.shape)
    a = np.clip(a, 0, 1)
    return (a * 255).astype(np.uint8) if eight else (a * 65535).astype(np.uint16)


def _old(p, days=3):
    t = time.time() - 86400 * days
    os.utime(p, (t, t))
    return Path(p)


def _tif(p, seed, pages=1, pixels=None, days=3, **kw):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    kw.setdefault("photometric", "rgb")
    with tifffile.TiffWriter(p) as t:
        for n in range(pages):
            t.write(_pixels(seed + 50 * n) if pixels is None else pixels, metadata=None, **kw)
    return _old(p, days)


def _jpg(p, seed, days=3, moment=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    ex = Image.Exif()
    if moment:
        ex.get_ifd(0x8769)[36867] = moment
    Image.fromarray(_pixels(seed, eight=True)).save(p, quality=93, exif=ex)
    return _old(p, days)


# --- runs ----------------------------------------------------------------------

def _env(home):
    home = Path(home)
    (home / "_tmp").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, USERPROFILE=str(home), HOME=str(home), JXLPHOTO_SETTINGS="",
               JXLPHOTO_LOG_DIR=str(home / "_logs"), PYTHONUTF8="1", TEMP=str(home / "_tmp"),
               TMP=str(home / "_tmp"))
    for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        env.pop(k, None)
    return env


def _run(home, script, *args, code=0, timeout=300):
    r = subprocess.run([sys.executable, str(REPO / script), *map(str, args)], env=_env(home),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=timeout)
    assert code is None or r.returncode == code, (r.returncode, r.stdout[-3000:], r.stderr[-2000:])
    return r


def _look(home, script, *args, code=0, name="look.json"):
    out = Path(home) / name
    _run(home, script, *args, "--set-aside-look", out, code=code)
    d = json.loads(out.read_text("utf-8")) if out.exists() else None
    return out, d


def _photos(d):
    return {Path(p["source"]).name: p for r in d["runs"] for p in r["photos"]}


def _folder(d):
    return Path(d["runs"][0]["folder"])


def _journal(folder):
    return [json.loads(x) for x in (Path(folder) / JOURNAL).read_text("utf-8").splitlines()]


def _answers(folder):
    """{photo's name: "" (gone) or why it stayed}, the last answer of each."""
    out = {}
    for e in _journal(folder):
        if e["at"] in ("done", "kept"):
            out[os.path.basename(e["source"])] = e.get("why", "")
    return out


def _sums(root, *exts):
    return {str(f.relative_to(root)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in Path(root).rglob("*") if f.is_file() and f.suffix.lower() in exts}


SOURCES = (".tif", ".tiff", ".jpg", ".jpeg")


def _names(root):
    return {str(f.relative_to(root)): (f.stat().st_size, f.stat().st_mtime_ns)
            for f in Path(root).rglob("*") if f.is_file()}


class Kept:
    """What a press may never change, taken right before it."""

    def __init__(self, lib, folder):
        self.lib, self.folder = Path(lib), Path(folder)
        self.photos, self.jxl = _sums(lib, *SOURCES), _sums(lib, ".jxl")

    def check(self):
        there = _sums(self.lib, *SOURCES)
        held = _sums(self.folder, *SOURCES) if self.folder.exists() else {}
        top = self.folder.parent.parent
        rel = os.path.relpath(self.lib, top)
        for name, digest in self.photos.items():
            inside = held.get(os.path.join(rel, name))
            assert (there.get(name) == digest) != (inside == digest), (
                f"{name}: in the library {there.get(name) == digest}, in the folder "
                f"{inside == digest}")
        assert set(there) <= set(self.photos)
        assert _sums(self.lib, ".jxl") == self.jxl
        assert not _sums(self.folder, ".jxl")
        return {os.path.basename(n) for n in self.photos if n not in there}


def _exiftool(*args):
    """ExifTool with its arguments on stdin: a Japanese folder is no argument
    for its command line."""
    lines = ["-charset", "filename=utf8", *map(str, args)]
    r = subprocess.run(["exiftool", "-@", "-"], input="\n".join(lines) + "\n",
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout


def _exif_write(*args):
    _exiftool("-q", "-overwrite_original", *args)


def _marks(jxl):
    v = json.loads(_exiftool("-j", "-XMP-dc:Relation", jxl))[0].get("Relation") or []
    return v if isinstance(v, list) else [v]


def _set_marks(jxl, marks):
    st = os.stat(jxl)
    _exif_write("-XMP-dc:Relation=", *[f"-XMP-dc:Relation={m}" for m in marks], jxl)
    os.utime(jxl, ns=(st.st_atime_ns, st.st_mtime_ns))


def _flip(path, at):
    """One byte changed, size and date as before."""
    st = os.stat(path)
    raw = bytearray(Path(path).read_bytes())
    raw[at] ^= 0x55
    Path(path).write_bytes(raw)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))


# --- the state table: TIFFs ------------------------------------------------------
# name: (why at the look, "" = offered; the press's answer, "" = it went,
#        None = no answer, the photo is on no list)
ROWS = {
    "lossless": ("", ""),
    "lossy": ("", ""),
    "above": ("above_limit", "not_offered"),
    "jxl_damaged": ("", "not_proven"),
    "jxl_gone": ("", "not_converted"),
    "jxl_replaced": ("", "other_place"),
    "jxl_made_again": ("", "jxl_changed"),
    "no_jxl": ("not_converted", "not_offered"),
    "other_program": ("no_marks", "not_offered"),
    "no_record": ("no_record", "not_offered"),      # lossy: only its XMP names a distance
    "no_record_lossless": ("", ""),                 # its pixels are its proof
    "exported_before": ("changed_since", "not_offered"),
    "exported_after": ("", "changed_since"),
    "touched_after": ("", ""),              # filled in below
    "old_date_back": ("", "not_proven"),
    "tagged_old_date": ("", None),          # filled in below
    "another_photo": ("other_photo", "not_offered"),
    "one_page_scan": ("", ""),
    "two_pages": ("", ""),
    "page_missing": ("not_converted", "not_offered"),
    "page_missing_after": ("", "not_converted"),
    "alpha": ("", ""),
    "layers": ("left_out", "not_offered"),
    "damaged_tiff": ("unreadable", "not_offered"),
    "read_only": ("", ""),
    "with_sidecar": ("", ""),
    "forged_pixels": ("", "not_proven"),
    "forged_lossless": ("", "not_proven"),
    "new_after": (None, None),
}
ROWS["touched_after"] = ("", "changed_since_look")
ROWS["tagged_old_date"] = ("", "changed_since_look")
if os.name == "nt":
    ROWS.update(tiff_open=("", "open_elsewhere"), jxl_open=("", "jxl_open_elsewhere"),
                second_name=("second_name", "not_offered"))


def _build_tiffs(lib):
    """The library before the look: every photo of the table and its JXL."""
    d = lib / "2024 京 [x]" / "a%b" / "_EXPORT"
    t, j = d / "TIFF16", d / "16B_JXL"
    for i, name in enumerate(ROWS):
        if name in ("new_after", "no_jxl", "alpha", "layers", "two_pages", "page_missing",
                    "page_missing_after", "another_photo", "lossless", "above",
                    "forged_lossless", "one_page_scan", "no_record_lossless"):
            continue
        _tif(t / f"{name}.tif", i)
    px = _pixels(71)
    alpha = np.dstack([px, np.full(px.shape[:2], 65535, px.dtype)])
    alpha[:20, :20, 3] = 0
    _tif(t / "alpha.tif", 0, pixels=alpha, extrasamples=["unassalpha"])
    _tif(t / "layers.tif", 72, extratags=[
        (37724, 7, len(LAYERS), LAYERS, True)])
    for n, name in enumerate(("two_pages", "page_missing", "page_missing_after")):
        _tif(t / f"{name}.tif", 80 + n, pages=2)
    _tif(t / "one_page_scan.tif", 84, software="SilverFast 9")
    _tif(t / "another_photo.tif", 90)
    _exif_write("-DateTimeOriginal=2024:05:01 10:00:00", t / "another_photo.tif")
    for f in t.iterdir():
        _old(f)
    return t, j


def _forge(t, j, encode):
    """A JXL that says it was made from this TIFF, whole, of another picture;
    and one that says "without loss" and is one step off. The real encoder
    makes them; only their two marks are changed."""
    for name, forged, d in (
            ("forged_pixels", _pixels(200), "0.05"),
            ("forged_lossless", _pixels(ROW_SEED["forged_lossless"]) ^ 1, "0")):
        true = [m for m in _marks(j / f"{name}.jxl") if not m.startswith("jxlphoto-codesum")]
        keep = (t / f"{name}.tif").read_bytes()
        _tif(t / f"{name}.tif", 0, pixels=forged, days=0)
        encode(d)
        _set_marks(j / f"{name}.jxl", true + [m for m in _marks(j / f"{name}.jxl")
                                              if m.startswith("jxlphoto-codesum")])
        (t / f"{name}.tif").write_bytes(keep)
        _old(t / f"{name}.tif")


def _change_before(t, j):
    """What happened to the library between its Sync and the look."""
    _tif(t / "no_jxl.tif", 100)
    _tif(t / "exported_before.tif", 101, days=0)
    _tif(t / "another_photo.tif", 102)
    _exif_write("-DateTimeOriginal=2021:01:02 03:04:05", t / "another_photo.tif")
    _old(t / "another_photo.tif")
    raw = (t / "damaged_tiff.tif").read_bytes()
    (t / "damaged_tiff.tif").write_bytes(raw[:len(raw) * 2 // 3])
    _old(t / "damaged_tiff.tif")
    (j / "page_missing_page1.jxl").unlink()
    _set_marks(j / "other_program.jxl", [])
    for n in ("no_record", "no_record_lossless"):
        _set_marks(j / f"{n}.jxl", [m for m in _marks(j / f"{n}.jxl")
                                    if not m.startswith("jxlphoto-codesum")])
    os.chmod(t / "read_only.tif", stat.S_IREAD)
    (t / "with_sidecar.tif.xmp").write_text("the settings of another program", "utf-8")
    if os.name == "nt":
        os.link(t / "second_name.tif", t.parent.parent / "a second name.keep")


LAYERS = b"Adobe Photoshop Document Data Block\0" + b"8BIMLayr" + struct.pack(">I", 12) + bytes(12)
ROW_SEED = {"forged_lossless": 60}


def _change_after(t, j):
    """What happened between the look and the press."""
    _flip(j / "jxl_damaged.jxl", os.path.getsize(j / "jxl_damaged.jxl") - 400)
    (j / "jxl_gone.jxl").unlink()
    shutil.copy2(j / "lossy.jxl", j / "jxl_replaced.jxl")
    st = os.stat(j / "jxl_made_again.jxl")
    os.utime(j / "jxl_made_again.jxl", ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    _tif(t / "exported_after.tif", 110, days=0)
    _old(t / "touched_after.tif", 4)
    _flip(t / "old_date_back.tif", 2000)
    st = os.stat(t / "tagged_old_date.tif")
    _exif_write("-Artist=somebody", t / "tagged_old_date.tif")
    os.utime(t / "tagged_old_date.tif", ns=(st.st_atime_ns, st.st_mtime_ns))
    (j / "page_missing_after_page1.jxl").unlink()
    _tif(t / "new_after.tif", 111)


# A saved job as the owner's MASTERS runs: the overwrite guard off, by the option and
# by a flag, and whatever else a look is stricter without (item 7 of round L1).
MILD = {"last_overwrite_guard": False, "last_provenance": "adopt",
        "last_expert_flags": "--no-overwrite-guard --clean-staging"}
LOOKS = ["the script", "a job with the guard off"]


def _look_of_a_job(home, lib, name="look.json", code=0, **job):
    """The look that the wizard makes of a preset of one folder."""
    out = Path(home) / name
    (home / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"M": {
        **_preset(home), "last_input_dir": str(lib), "last_output_mode": "7", **MILD, **job}}}), "utf-8")
    r = _run(home, "jxl_photo.py", "--run-preset", "M", "--set-aside-look", out, code=code)
    assert not list(home.glob(f"{name}.*"))
    return out, json.loads(out.read_text("utf-8")), r.stdout


@pytest.fixture(scope="module", params=LOOKS)
def table(tmp_path_factory, request):
    """One library with every row: converted, looked at, changed, pressed."""
    home = tmp_path_factory.mktemp("aside")
    lib = home / "lib"
    t, j = _build_tiffs(lib)
    for name, seed in (("lossless", 61), ("forged_lossless", ROW_SEED["forged_lossless"]),
                       ("above", 62), ("no_record_lossless", 63)):
        _tif(t / f"{name}.tif", seed)
    for d, names in (("0", ("lossless", "forged_lossless", "no_record_lossless")), ("0.5", ("above",))):
        # Their own runs, alone in the folder.
        hidden = t.parent / "hidden"
        t.rename(hidden)
        for n in names:
            t.mkdir(exist_ok=True)
            shutil.move(str(hidden / f"{n}.tif"), t / f"{n}.tif")
        _run(home, ENC, lib, *MODE, "--distance", d, "--scan-distance", "same", "--sync")
        for f in list(t.iterdir()):
            shutil.move(str(f), hidden / f.name)
        t.rmdir()
        hidden.rename(t)
    _run(home, ENC, lib, *SYNC)
    _forge(t, j, lambda d: _run(home, ENC, lib, *MODE, "--distance", d, "--scan-distance",
                                "same", "--sync"))
    _change_before(t, j)
    if request.param == LOOKS[0]:
        out, d = _look(home, ENC, lib, *SYNC)
    else:
        out, d, said = _look_of_a_job(home, lib, last_expert_flags=MILD["last_expert_flags"] + " --strip")
        assert said.count("Left out of this look") == 1
    _change_after(t, j)
    folder = _folder(d)
    kept = Kept(lib, folder)
    files = _names(lib)
    opened = []
    if os.name == "nt":
        opened = [open(t / "tiff_open.tif", "rb"), open(j / "jxl_open.jxl", "r+b")]
    try:
        r = _run(home, ENC, "--set-aside", out, code=1)
    finally:
        for f in opened:
            f.close()
    yield types.SimpleNamespace(home=home, lib=lib, t=t, j=j, look=d, out=out, folder=folder,
                                kept=kept, went=kept.check(), run=r, answers=_answers(folder),
                                files=files)


@pytest.mark.parametrize("name", ROWS)
def test_every_row_of_the_table(table, name):
    look, press = ROWS[name]
    photo = _photos(table.look).get(f"{name}.tif")
    if look is None:
        assert photo is None
    else:
        assert photo["why"] == look, photo
        assert bool(photo["words"]) == bool(look)
    assert table.answers.get(f"{name}.tif") == press, table.run.stdout[-6000:]
    assert (f"{name}.tif" in table.went) == (press == "")


def test_the_look_names_every_photo_it_found(table):
    there = {f"{n}.tif" for n in ROWS if n != "new_after"}
    assert set(_photos(table.look)) == there


def test_one_answer_for_every_photo_of_the_list(table):
    lines = [e for e in _journal(table.folder) if e["at"] in ("done", "kept")]
    names = [os.path.basename(e["source"]) for e in lines]
    assert sorted(names) == sorted(_photos(table.look))
    end = _journal(table.folder)[-1]
    assert (end["at"], end["away"], end["kept"]) == (
        "end", len(table.went), len(names) - len(table.went))


def test_the_journal_says_what_was_proven(table):
    going = {os.path.basename(e["source"]): e for e in _journal(table.folder)
             if e["at"] == "going"}
    assert going["lossless.tif"]["proof"] == "pixels_equal"
    assert going["lossless.tif"]["distance"] == 0
    assert going["lossy.tif"]["proof"] == "same_picture"
    e = going["two_pages.tif"]
    assert not os.path.isabs(e["source"]) and len(e["outputs"]) == 2
    there = table.folder / e["source"]
    assert hashlib.sha256(there.read_bytes()).hexdigest() == e["sha256"]
    for o in e["outputs"]:
        jxl = table.home / o["path"]
        assert hashlib.sha256(jxl.read_bytes()).hexdigest() == o["sha256"]


def test_what_lies_beside_a_photo_stays_and_attributes_too(table):
    assert (table.t / "with_sidecar.tif.xmp").exists()
    there = next(table.folder.rglob("read_only.tif"))
    assert not os.stat(there).st_mode & stat.S_IWRITE


def test_the_press_left_nothing_else(table):
    """No list, no lock, no temp: beside the photos that left, the library is
    as it was, dates too; the folder holds them and the journal."""
    now = _names(table.lib)
    assert {k: v for k, v in table.files.items() if os.path.basename(k) not in table.went} == now
    held = {f.name for f in table.folder.parent.rglob("*") if f.is_file()}
    assert held == table.went | {JOURNAL}


# --- the state table: JPEGs --------------------------------------------------------

JROWS = {
    "same": ("", ""),
    "no_line": ("", ""),
    "jxl_damaged": ("", "not_proven"),
    "changed_old_date": ("", "not_proven"),
    "changed_after": ("", "exported_again"),
    "exported_before": ("exported_again", "not_offered"),       # a sync never replaces an archive
    "new_date_only": ("", ""),
    "video_behind": ("not_converted", "not_offered"),
    "lossy_jxl": ("not_lossless", "not_offered"),
    "jxl_gone": ("", "not_converted"),
    "new_after": (None, None),
}


@pytest.fixture(scope="module", params=LOOKS)
def jtable(tmp_path_factory, request):
    home = tmp_path_factory.mktemp("asidej")
    lib = home / "lib"
    d = lib / "旅 [x]"
    for i, n in enumerate(JROWS):
        if n not in ("new_after", "lossy_jxl", "video_behind"):
            _jpg(d / f"{n}.jpg", i)
    args = [lib, "--mode", "3", "--force-transcode", "--effort", "1", "--workers", "3", "--sync"]
    _run(home, TRA, *args)
    j = d / "converted_jxl"
    _jpg(d / "lossy_jxl.jpg", 30)
    subprocess.run(["cjxl", str(d / "lossy_jxl.jpg"), str(j / "lossy_jxl.jxl"), "-d", "1", "-j",
                    "0", "-e", "1"], check=True, capture_output=True)
    _jpg(d / "video_behind.jpg", 31)
    with open(d / "video_behind.jpg", "ab") as f:
        f.write(struct.pack(">I", 24) + b"ftypmp42" + os.urandom(5 * 1024 * 1024))
    _old(d / "video_behind.jpg")
    _jpg(d / "exported_before.jpg", 32, days=0)
    os.utime(d / "new_date_only.jpg")
    db = j / "checksums.md5"
    db.write_text("".join(x for x in db.read_text("utf-8").splitlines(True)
                          if "no_line" not in x), "utf-8")
    line_before = db.read_bytes()
    if request.param == LOOKS[0]:
        out, look = _look(home, TRA, *args)
    else:
        out, look, _said = _look_of_a_job(
            home, lib, last_origin_format="jpeg", last_conversion_type="transcode_lossless",
            last_output_mode="3", last_mode_config={}, last_distance=None, last_provenance=None,
            last_expert_flags=MILD["last_expert_flags"] + " --auto-repair-jbrd")
    _flip(j / "jxl_damaged.jxl", os.path.getsize(j / "jxl_damaged.jxl") - 300)
    _flip(d / "changed_old_date.jpg", os.path.getsize(d / "changed_old_date.jpg") - 500)
    _jpg(d / "changed_after.jpg", 33, days=0)
    (j / "jxl_gone.jxl").unlink()
    _jpg(d / "new_after.jpg", 34)
    kept = Kept(lib, _folder(look))
    r = _run(home, TRA, "--set-aside", out, code=1)
    yield types.SimpleNamespace(home=home, lib=lib, d=d, j=j, look=look, folder=_folder(look),
                                went=kept.check(), run=r, answers=_answers(_folder(look)),
                                line=(line_before, db.read_bytes()), args=args)


@pytest.mark.parametrize("name", JROWS)
def test_every_row_of_the_jpeg_table(jtable, name):
    look, press = JROWS[name]
    photo = _photos(jtable.look).get(f"{name}.jpg")
    assert (photo is None) if look is None else (photo["why"] == look), photo
    assert jtable.answers.get(f"{name}.jpg") == press, jtable.run.stdout[-6000:]
    assert (f"{name}.jpg" in jtable.went) == (press == "")


def test_a_press_writes_no_checksum_line(jtable):
    assert jtable.line[0] == jtable.line[1]


def test_a_jpeg_gone_leaves_its_archive_alone_at_the_next_sync(jtable):
    before = _sums(jtable.lib, ".jxl")
    _run(jtable.home, TRA, *jtable.args, code=None)
    after = _sums(jtable.lib, ".jxl")
    assert {k: after.get(k) for k in before if k.split(os.sep)[-1][:-4] in ("same", "no_line")} \
        == {k: before[k] for k in before if k.split(os.sep)[-1][:-4] in ("same", "no_line")}


# --- a small library, new for each test ---------------------------------------------

@pytest.fixture(scope="module")
def ready(tmp_path_factory):
    """Four TIFFs and their JXLs, converted once; `small` gives each test its
    own, at the same path (a JXL knows where its photo lay)."""
    home = tmp_path_factory.mktemp("ready")
    lib = home / "lib"
    for i in range(4):
        _tif(lib / "_EXPORT" / "TIFF16" / f"p{i}.tif", 20 + i)
    _run(home, ENC, lib, *SYNC)
    shutil.copytree(lib, home / "master")
    return home


@pytest.fixture
def small(ready, monkeypatch):
    for d in ("lib", ASIDE):
        shutil.rmtree(ready / d, ignore_errors=True)
    shutil.copytree(ready / "master", ready / "lib")
    for f in ready.glob("*.json"):
        f.unlink()
    for k, v in _env(ready).items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("OneDrive", raising=False)
    return types.SimpleNamespace(home=ready, lib=ready / "lib",
                                 t=ready / "lib" / "_EXPORT" / "TIFF16",
                                 j=ready / "lib" / "_EXPORT" / "16B_JXL")


def _main(module, *args, code=0):
    """The script's main() in this process, for a test that puts a double in
    its way."""
    old = sys.argv
    sys.argv = [module.__file__, *map(str, args)]
    try:
        module.main()
        got = 0
    except SystemExit as e:
        got = e.code or 0
    finally:
        sys.argv = old
    assert code is None or got == code, got
    return got


@pytest.fixture
def enc():
    import jxl_tiff_encoder
    return jxl_tiff_encoder


@pytest.fixture
def com():
    import jxl_photo_common
    return jxl_photo_common


def _edit(out, fn):
    d = json.loads(out.read_text("utf-8"))
    fn(d)
    out.write_text(json.dumps(d), "utf-8")


# --- only what is on the list, only as it was shown -------------------------------------

def test_only_the_photos_of_the_list_go(small):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    _edit(out, lambda d: d["runs"][0].update(photos=d["runs"][0]["photos"][1:3]))
    kept = Kept(small.lib, _folder(d))
    _run(small.home, ENC, "--set-aside", out)
    assert kept.check() == {"p1.tif", "p2.tif"}


def test_a_photo_the_look_did_not_offer_stays_whatever_the_list_says(small):
    """A list made by hand: a photo without a JXL, one of another folder, one
    twice, one written in another way."""
    _tif(small.t / "none.tif", 60)
    _tif(small.home / "elsewhere" / "x.tif", 61)
    out, d = _look(small.home, ENC, small.lib, *SYNC)

    def forge(d):
        ps = d["runs"][0]["photos"]
        for p in ps:
            p["why"] = ""
        ps.append(dict(ps[0], source=str(small.home / "elsewhere" / "x.tif")))
        ps.append(dict(ps[1]))
        ps[2]["source"] = str(small.t / ".." / "TIFF16" / "p1.tif")
    _edit(out, forge)
    kept = Kept(small.lib, _folder(d))
    _run(small.home, ENC, "--set-aside", out, code=1)
    assert "none.tif" not in kept.check()
    a = _answers(_folder(d))
    assert (a["none.tif"], a["x.tif"], a["p0.tif"]) == ("not_converted", "not_in_plan", "")
    assert (small.home / "elsewhere" / "x.tif").exists()
    names = [os.path.basename(e["source"]) for e in _journal(_folder(d))
             if e["at"] in ("done", "kept")]
    assert len(names) == len(set(names))


def test_two_photos_for_one_jxl_name_refuse_the_folder(small):
    _tif(small.t / "p0.tiff", 62)
    out, d = _look(small.home, ENC, small.lib, *SYNC, code=2)
    run = d["runs"][0]
    assert run["refused"]["why"] == "two_for_one"
    assert {"p0.tif", "p0.tiff", "p1.tif"} <= set(_photos(d))
    assert all(p["why"] == "two_for_one" for p in run["photos"])
    _run(small.home, ENC, "--set-aside", out, code=2)
    # The second photo came after a good look: the press refuses as well.
    (small.t / "p0.tiff").unlink()
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    _tif(small.t / "p0.tiff", 62)
    kept = Kept(small.lib, _folder(d))
    _run(small.home, ENC, "--set-aside", out, code=2)
    assert not kept.check()


def test_a_place_that_is_taken_is_never_written_over(small):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    there = _folder(d) / "lib" / "_EXPORT" / "TIFF16" / "p0.tif"
    there.parent.mkdir(parents=True)
    there.write_bytes(b"something else")
    before = (small.t / "p0.tif").read_bytes()
    _run(small.home, ENC, "--set-aside", out, code=1)
    assert there.read_bytes() == b"something else"
    assert (small.t / "p0.tif").read_bytes() == before
    a = _answers(_folder(d))
    assert (a["p0.tif"], a["p1.tif"]) == ("place_taken", "")


@windows
@pytest.mark.parametrize("over", [0, 1])
def test_a_name_too_long_for_explorer_stays(small, over):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    room = 259 - len(str(_folder(d) / "lib" / "_EXPORT" / "TIFF16")) - 1 - len(".tif") + over
    name = ("é" + "🌸" * 3 + "n" * 300)
    while len(name.encode("utf-16-le")) // 2 > room:
        name = name[:-1]
    long = "\\\\?\\" + str(small.t / f"{name}.tif")
    _tif(small.t / "short.tif", 63)
    os.rename("\\\\?\\" + str(small.t / "short.tif"), long)
    _run(small.home, ENC, small.lib, *SYNC)
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    why = _photos(d)[f"{name}.tif"]["why"]
    assert why == ("name_too_long" if over else "")
    _run(small.home, ENC, "--set-aside", out, code=over)
    assert os.path.exists(long) == bool(over)


# --- the step itself ----------------------------------------------------------------------

def test_without_its_journal_line_no_photo_moves(small, enc, com, monkeypatch):
    """A disk that is full, made up: the second photo's line fails."""
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    kept = Kept(small.lib, _folder(d))
    real, n = com._AsideJournal.write, []

    def write(self, at, **f):
        if at == "going":
            n.append(f["source"])
            if len(n) == 2:
                class Full:
                    def write(self, *_a):
                        raise OSError(28, "No space left on device")
                    def close(self):
                        pass
                self._f.close()
                self._f = Full()
        return real(self, at, **f)
    monkeypatch.setattr(com._AsideJournal, "write", write)
    _main(enc, "--set-aside", out, code=2)
    assert len(kept.check()) == 1 and len(n) == 2


def test_the_line_is_on_the_disk_before_the_photo_moves(small, enc, com, monkeypatch):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    folder, seen = _folder(d), []
    real = com._HeldFile.rename_to

    def rename_to(self, target):
        last = _journal(folder)[-1]
        seen.append((last["at"], os.path.basename(last["source"]) == os.path.basename(target)))
        return real(self, target)
    monkeypatch.setattr(com._HeldFile, "rename_to", rename_to)
    _main(enc, "--set-aside", out)
    assert seen == [("going", True)] * 4


@windows
def test_photo_and_jxl_are_held_to_the_end(small, enc, com, monkeypatch):
    """Nobody can change or replace either between the proof and the rename."""
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    kept, refused = Kept(small.lib, _folder(d)), []
    real = com._HeldFile.rename_to

    def rename_to(self, target):
        for f in (small.j / (Path(target).stem + ".jxl"), small.t / Path(target).name):
            for act in (lambda f=f: open(f, "r+b").close(),
                        lambda f=f: os.replace(small.home / "other.bin", f), f.unlink):
                (small.home / "other.bin").write_bytes(b"x")
                try:
                    act()
                except PermissionError:
                    refused.append(f.name)
        return real(self, target)
    monkeypatch.setattr(com._HeldFile, "rename_to", rename_to)
    _main(enc, "--set-aside", out)
    assert len(refused) == 4 * 2 * 3
    assert len(kept.check()) == 4


def test_a_jxl_changed_while_it_was_checked_keeps_its_photo(small, enc, monkeypatch):
    """Same size, same date, changed after the gate read it."""
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    real = enc._delete_sources

    def gate(results, *a, **k):
        from unittest import mock
        go = enc._common._aside_move

        def move(g, source, finals):
            if source.name == "p2.tif":
                _flip(small.j / "p2.jxl", 40)
            return go(g, source, finals)
        with mock.patch.object(enc._common, "_aside_move", move):
            return real(results, *a, **k)
    monkeypatch.setattr(enc, "_delete_sources", gate)
    before = (small.t / "p2.tif").read_bytes()
    _main(enc, "--set-aside", out, code=1)
    assert (small.t / "p2.tif").read_bytes() == before
    assert _answers(_folder(d))["p2.tif"] == "jxl_changed"


@pytest.mark.parametrize("kind", ["tiff", "jpeg"])
def test_a_photo_changed_after_it_was_proven_stays(small, com, monkeypatch, kind):
    """Same size, same date, changed between the gate and the hold: only the
    bytes under the hold tell."""
    if kind == "tiff":
        import jxl_tiff_encoder as mod
        script, args, photo = ENC, [small.lib, *SYNC], small.t / "p2.tif"
    else:
        import jxl_jpeg_transcoder as mod
        script, photo = TRA, small.lib / "j" / "p2.jpg"
        args = [photo.parent, "--mode", "3", "--force-transcode", "--effort", "1", "--sync"]
        for i in range(3):
            _jpg(photo.with_name(f"p{i}.jpg"), i)
        _run(small.home, script, *args)
    out, d = _look(small.home, script, *args)
    real, changed = com._aside_move, []

    def move(g, source, finals):
        if source.name == photo.name:
            _flip(source, os.path.getsize(source) - 700)
            changed.append(source.read_bytes())
        return real(g, source, finals)
    monkeypatch.setattr(com, "_aside_move", move)
    _main(mod, "--set-aside", out, code=1)
    assert photo.read_bytes() == changed[0]
    a = _answers(_folder(d))
    assert a.pop(photo.name) == "changed_since_look" and set(a.values()) == {""}


def test_no_delete_can_be_reached(small, enc, com, monkeypatch):
    """Every way Python has to delete or replace a file: none of them is
    given a photo or a JXL during a look, a press and the way back."""
    gone = []
    for mod, names in ((os, ("unlink", "remove", "replace")), (shutil, ("move", "rmtree"))):
        for n in names:
            real = getattr(mod, n)

            def spy(p, *a, _real=real, **k):
                gone.append(str(p))
                return _real(p, *a, **k)
            monkeypatch.setattr(mod, n, spy)
    monkeypatch.setattr(Path, "unlink", lambda self, missing_ok=False: gone.append(str(self)))
    out = small.home / "look.json"
    _main(enc, small.lib, *SYNC, "--set-aside-look", out)
    d = json.loads(out.read_text("utf-8"))
    _main(enc, "--set-aside", out)
    _main(enc, "--set-aside-back", _folder(d))
    # (the journal's lock file is the one thing that comes and goes there)
    gone = [p for p in gone if not p.endswith(com.ASIDE_LOCK)]
    assert not [p for p in gone if str(small.lib).lower() in p.lower() or ASIDE in p], gone
    assert _names(small.lib) == _names(small.home / "master")


def test_a_run_that_chose_nothing_lets_nothing_go(small, enc):
    enc._LET_GO["how"] = None
    with pytest.raises(RuntimeError, match="nothing was chosen"):
        enc._let_source_go(small.t / "p0.tif", [])
    assert (small.t / "p0.tif").exists()


@pytest.mark.parametrize("script, gates", [
    (ENC, ["_delete_checked_sources"]),
    (TRA, ["_delete_transcoded_sources", "_delete_converted_sources"])])
def test_the_gates_have_one_door(script, gates):
    import ast
    tree = ast.parse((REPO / script).read_text("utf-8"))
    for f in tree.body:
        if isinstance(f, ast.FunctionDef) and f.name in gates:
            calls = [c.func for c in ast.walk(f) if isinstance(c, ast.Call)]
            names = [getattr(c, "attr", getattr(c, "id", "")) for c in calls]
            assert names.count("_let_source_go") == 1, f.name
            assert not {"unlink", "remove", "replace", "rename", "move"} & set(names), f.name
            gates = [g for g in gates if g != f.name]
    assert not gates


def test_a_stop_keeps_what_was_not_touched(small, enc, com, monkeypatch):
    for i in range(4, 14):                  # more than one round of the pool
        shutil.copy2(small.t / "p0.tif", small.t / f"p{i}.tif")
    _run(small.home, ENC, small.lib, *SYNC)
    out, d = _look(small.home, ENC, small.lib, *[a if a != "4" else "1" for a in SYNC])
    kept, real = Kept(small.lib, _folder(d)), com._aside_move

    def move(g, source, finals):
        real(g, source, finals)
        g._ctrl_c_seen = True               # what the handler sets at Ctrl+C
    monkeypatch.setattr(com, "_aside_move", move)
    _main(enc, "--set-aside", out, code=130)
    assert len(kept.check()) == 1
    a = _answers(_folder(d))
    assert sorted(a.values()) == [""] + ["stopped"] * 13
    assert _journal(_folder(d))[-1]["stopped"] is True


@pytest.mark.parametrize("word", ["--set-aside", "--set-aside-back"])
def test_a_second_one_never_waits_nor_goes_on(small, com, word):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    if word == "--set-aside-back":
        _run(small.home, ENC, "--set-aside", out)
    folder = _folder(d)
    folder.parent.mkdir(exist_ok=True)
    before = _names(small.home / "lib"), len(list(folder.rglob("*.tif")))
    with com._aside_locked(folder.parent):
        r = _run(small.home, ENC, word, out if word == "--set-aside" else folder, code=2)
        assert "another run is setting originals aside" in r.stdout
        assert (_names(small.home / "lib"), len(list(folder.rglob("*.tif")))) == before
    _run(small.home, ENC, word, out if word == "--set-aside" else folder)


def test_two_presses_at_once(small):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    kept = Kept(small.lib, _folder(d))
    ps = [subprocess.Popen([sys.executable, str(REPO / ENC), "--set-aside", str(out)],
                           env=_env(small.home), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for _ in range(2)]
    said = [p.communicate(timeout=120)[0].decode("utf-8", "replace") for p in ps]
    codes = sorted(p.returncode for p in ps)
    assert len(kept.check()) == 4, said
    # Together: the second is refused. One after the other: all are there already.
    assert codes in ([0, 2], [0, 0]), said
    assert len([e for e in _journal(_folder(d)) if e["at"] == "done"]) == 4


@pytest.mark.own_process
def test_killed_in_the_middle_then_looked_at_and_pressed_again(small):
    """The real gate, killed at the n-th line of the journal. (100 of them:
    the round's report.)"""
    for n in (1, 3):
        out, d = _look(small.home, ENC, small.lib, *[a if a != "4" else "1" for a in SYNC])
        folder, kept = _folder(d), Kept(small.lib, _folder(d))
        p = subprocess.Popen([sys.executable, str(REPO / ENC), "--set-aside", str(out)],
                             env=_env(small.home), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 60
        while p.poll() is None and time.monotonic() < end:
            try:
                if (folder / JOURNAL).read_bytes().count(b'"going"') >= n:
                    break
            except OSError:
                pass
        p.kill()
        p.wait()
        kept.check()
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    _run(small.home, ENC, "--set-aside", out)
    assert not list(small.t.glob("*.tif"))
    held = {f.name for f in (small.home / ASIDE).rglob("*.tif")}
    assert held == {f"p{i}.tif" for i in range(4)}


def test_a_photo_in_the_folder_named_by_hand_is_said_as_that(small):
    """Not as "two photos would share one JXL name": every planned output is
    asked whether it lands in the folder, in a look as well."""
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    _run(small.home, ENC, "--set-aside", out)
    held = _folder(d) / "lib" / "_EXPORT" / "TIFF16" / "p0.tif"
    before = _names(small.home / ASIDE)
    for mode in ("0", "3"):
        _out, d = _look(small.home, ENC, held, "--mode", mode, "--sync", code=2, name="again.json")
        run = d["runs"][0]
        assert run["refused"]["why"] == "in_aside_folder", run
        assert [p["why"] for p in run["photos"]] == ["in_aside_folder"]
    assert _names(small.home / ASIDE) == before


# --- put back -------------------------------------------------------------------------------

def test_back_and_the_next_sync_makes_nothing(small):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    _run(small.home, ENC, "--set-aside", out)
    r = _run(small.home, ENC, small.lib, *SYNC)
    assert "Files found: 0" in r.stdout
    _run(small.home, TRA, "--set-aside-back", _folder(d))       # any journal, either script
    assert _names(small.lib) == _names(small.home / "master")
    assert [f.name for f in _folder(d).iterdir()] == [JOURNAL]
    r = _run(small.home, ENC, small.lib, *SYNC)
    assert "0 new | 0 reconverted | 4 up to date" in r.stdout
    assert _names(small.lib) == _names(small.home / "master")
    # Once more: nothing left to bring, nothing wrong.
    r = _run(small.home, ENC, "--set-aside-back", _folder(d))
    assert "Put back: 0" in r.stdout


def test_back_never_writes_over_a_newer_export(small):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    old = (small.t / "p1.tif").read_bytes()
    _run(small.home, ENC, "--set-aside", out)
    new = _tif(small.t / "p1.tif", 77, days=0).read_bytes()
    r = _run(small.home, ENC, "--set-aside-back", _folder(d), code=1)
    assert "p1.tif" in r.stdout and "old place" in r.stdout
    assert (small.t / "p1.tif").read_bytes() == new
    assert (_folder(d) / "lib" / "_EXPORT" / "TIFF16" / "p1.tif").read_bytes() == old
    assert len(list(small.t.glob("*.tif"))) == 4


@pytest.mark.parametrize("how", ["letter", "moved", "other_disk", "no_journal", "journal_path"])
def test_back_from_a_folder_that_is_not_where_it_was(small, how):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    _run(small.home, ENC, "--set-aside", out)
    folder = _folder(d)
    j = folder / JOURNAL
    lines = _journal(folder)
    if how == "letter":                     # the same folder, under another name of the drive
        lines[0]["base"] = "Q:" + os.path.splitdrive(lines[0]["base"])[1]
    elif how == "other_disk":
        lines[0]["volume"] ^= 0x1234
    elif how == "journal_path":             # somebody wrote in it
        for e in lines:
            if e["at"] in ("going", "done") and e["source"].endswith("p0.tif"):
                e["source"] = "..\\..\\p0.tif"
    j.write_text("".join(json.dumps(e) + "\n" for e in lines), "utf-8")
    if how == "moved":
        (small.home / "archive").mkdir(exist_ok=True)
        shutil.rmtree(small.home / "archive" / ASIDE, ignore_errors=True)
        folder.parent.rename(small.home / "archive" / ASIDE)
        folder = small.home / "archive" / ASIDE / folder.name
    if how == "no_journal":
        j.unlink()
    before = _sums(folder, ".tif")
    code = {"letter": 0, "journal_path": 1, "no_journal": 1}.get(how, 2)
    _run(small.home, ENC, "--set-aside-back", folder, code=code)
    assert len(list(small.t.glob("*.tif"))) == {"letter": 4, "journal_path": 3}.get(how, 0)
    if how not in ("letter", "journal_path"):
        assert _sums(folder, ".tif") == before


# --- every search passes over the folder (tests/test_v300_aside_folder.py) ---------------------

def test_no_other_walk_finds_photos():
    """A search added later must ask the same question: the walks there are."""
    import re
    known = {
        ENC: 2, DEC: 2, REC: 2, TRA: 6,     # through _iter_tiffs, _iter_jxls, _iter_by_ext
        "jxl_photo.py": 1,                  # _walk_photos (programs and settings apart)
    }
    for script, n in known.items():
        text = (REPO / script).read_text("utf-8")
        walks = [x for x in text.splitlines()
                 if re.search(r"\.r?glob\((\"|')\*(\.jxl)?(\"|')\)|_walk_of\(", x) and "#" not in x[:5]]
        assert len([x for x in walks if "rglob" in x or "_iter" in x or "glob" in x]) >= n, script
        for x in walks:
            assert re.search(r"_iter_(tiffs|jxls|by_ext)\(|_walk_photos|rglob\('\*'\) if links else _common\._walk_unlinked|"
                             r"passes_over|root\.glob\('\*'\)", x), (script, x)


# --- the words that may not stand beside it ----------------------------------------------------

@pytest.mark.parametrize("script, word", [
    (ENC, "--delete-source"), (ENC, "--delete-skipped"), (ENC, "--overwrite"),
    (ENC, "--no-overwrite-guard"), (ENC, "--move-originals"), (ENC, "--restamp-moved"),
    (ENC, "--clean-staging"), (ENC, "--provenance=adopt"), (ENC, "--strip"),
    (TRA, "--delete-source"), (TRA, "--overwrite"), (TRA, "--force-convert"), (TRA, "--decode"),
    (TRA, "--from-jxl"), (TRA, "--repair-jbrd"), (TRA, "--to-srgb"), (TRA, "--resize-long=9"),
    (TRA, "--sharpen=screen")])
def test_what_may_not_stand_beside_a_look(small, script, word):
    before = _names(small.lib)
    out, d = _look(small.home, script, small.lib, "--mode", "3", word, code=2)
    assert d is None
    r = _run(small.home, script, "--set-aside", out, word, code=2)
    assert "nothing else may stand beside" in r.stderr
    # In a list, where nobody typed it.
    (small.home / "f.json").write_text(json.dumps({
        "kind": "jxl-photo set aside look", "format": 1, "runs": [{
            "script": script, "args": [str(small.lib), "--mode=3", word], "photos": [],
            "folder": str(small.home / ASIDE / "x")}]}), "utf-8")
    _run(small.home, script, "--set-aside", small.home / "f.json", code=2)
    assert _names(small.lib) == before


def test_a_script_set_to_delete_and_overwrite_still_only_sets_aside(small, enc, monkeypatch):
    for name in ("DELETE_SOURCE", "DELETE_SKIPPED", "OVERWRITE"):
        monkeypatch.setitem(enc._RUN_DEFAULTS, name, True)
    out = small.home / "look.json"
    _main(enc, small.lib, *SYNC, "--set-aside-look", out)
    d = json.loads(out.read_text("utf-8"))
    kept = Kept(small.lib, _folder(d))
    _main(enc, "--set-aside", out)
    assert len(kept.check()) == 4
    assert enc.DELETE_SOURCE is False


def test_the_words_are_hidden_from_the_help():
    for script in (ENC, TRA, "jxl_photo.py"):
        r = subprocess.run([sys.executable, str(REPO / script), "--help"], capture_output=True,
                           text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
        assert "set-aside" not in r.stdout


@pytest.mark.parametrize("flags", ["--set-aside-look x.json", "--set-aside=x", "--set-aside-back y",
                                   "--set-aside-delete z", "--SET-ASIDE x"])
def test_the_wizard_refuses_them_in_expert_flags(flags):
    import jxl_photo
    assert "never part of a job" in jxl_photo._expert_flags_problem("tiff", "jxl", flags)
    assert "never part of a job" in jxl_photo._expert_flags_problem("jpeg", "jxl", flags)


# --- the files it reads and writes ---------------------------------------------------------------

def test_the_answer_never_lands_on_a_photo(small):
    photo = small.t / "p0.tif"
    before = photo.read_bytes()
    note = small.home / "notes.json"
    note.write_text("[1]", "utf-8")
    for out in (photo, note, small.home / "no folder" / "x.json"):
        _run(small.home, ENC, small.lib, *SYNC, "--set-aside-look", out, code=2)
    assert photo.read_bytes() == before and note.read_text("utf-8") == "[1]"


def test_a_look_that_fails_leaves_no_older_answer(small):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    assert out.exists()
    _run(small.home, ENC, small.lib, *SYNC, "--set-aside-look", out, "--strip", code=2)
    _run(small.home, ENC, small.home / "not there", *SYNC, "--set-aside-look", out, code=2)
    assert not out.exists()


@pytest.mark.parametrize("spoil", [
    lambda d: d.update(kind="x"), lambda d: d.update(format=2), lambda d: d.update(runs=[]),
    lambda d: d["runs"][0].update(args=[]), lambda d: d["runs"][0].update(folder=""),
    lambda d: d["runs"][0].update(folder="relative"),
    lambda d: d["runs"][0].update(script=TRA),
    lambda d: d["runs"][0]["photos"][0].update(size="1"),
    lambda d: d["runs"][0]["photos"][0].update(source="p0.tif"),
    lambda d: d["runs"][0]["photos"][0].pop("outputs"),
    lambda d: d["runs"][0]["args"].append("--set-aside-look=x.json"),
    lambda d: d["runs"][0].update(refused={"why": "x"})])
def test_a_list_that_is_not_whole_moves_nothing(small, spoil):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    kept = Kept(small.lib, _folder(d))
    _edit(out, spoil)
    _run(small.home, ENC, "--set-aside", out, code=2)
    assert not kept.check()


@pytest.mark.parametrize("where", ["lib/in the run", "other", "OneDrive", "elsewhere/x"])
def test_another_place_than_the_one_of_its_drive_is_refused(small, where):
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    kept = Kept(small.lib, _folder(d))
    _edit(out, lambda d: d["runs"][0].update(folder=str(small.home / where / ASIDE / "x")))
    _run(small.home, ENC, "--set-aside", out, code=2)
    assert not kept.check()
    assert not (small.home / where).exists()


# --- cloud folders, links ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["OneDrive", "OneDrive - Work", "Dropbox", "Google Drive"])
def test_photos_in_a_cloud_folder_are_refused(small, name):
    lib = small.home / name / "lib"
    shutil.rmtree(small.home / name, ignore_errors=True)
    shutil.copytree(small.lib, lib)
    out, d = _look(small.home, ENC, lib, *SYNC, code=2)
    assert d["runs"][0]["refused"]["why"] == "cloud"
    assert {p["why"] for p in d["runs"][0]["photos"]} == {"cloud"}


def test_a_cloud_folder_known_to_windows_only(small, com, monkeypatch):
    assert not com._in_cloud(str(small.lib))
    monkeypatch.setenv("OneDriveConsumer", str(small.lib.parent))
    assert com._in_cloud(str(small.lib))
    assert not com._in_cloud(str(small.lib.parent) + " other")


@windows
@pytest.mark.parametrize("cloud", [False, True])
def test_the_folder_itself_may_not_lead_elsewhere(small, com, monkeypatch, enc, cloud):
    """Somebody made `jxl-photo set aside` a junction: into a cloud folder, or
    to another disk (made up here: the volume's number)."""
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    far = small.home / ("OneDrive" if cloud else "far") / "x"
    far.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(small.home / ASIDE), str(far)], check=True,
                   capture_output=True)
    if not cloud:
        real = os.stat

        def other(p, *a, **k):
            st = real(p, *a, **k)
            if str(p).endswith(_folder(d).name):
                return types.SimpleNamespace(st_dev=st.st_dev + 1)
            return st
        monkeypatch.setattr(com.os, "stat", other)
    kept = Kept(small.lib, _folder(d))
    _main(enc, "--set-aside", out, code=2)
    monkeypatch.undo()
    assert not kept.check()
    os.rmdir(small.home / ASIDE)


@windows
def test_a_folder_reached_by_a_junction_into_a_cloud_folder(small):
    real = small.home / "OneDrive" / "x"
    shutil.rmtree(small.home / "OneDrive", ignore_errors=True)
    shutil.copytree(small.t.parent, real / "_EXPORT")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(small.lib / "way"), str(real)], check=True,
                   capture_output=True)
    out, d = _look(small.home, ENC, small.lib, "--mode", "8", "--sync")      # (modes 6 and 7 go through no link)
    in_cloud = [p for p in d["runs"][0]["photos"] if "way" in p["source"]]
    assert len(in_cloud) == 4 and {p["why"] for p in in_cloud} == {"cloud"}


def test_a_source_that_is_a_link_stays(small):
    far = _tif(small.home / "far" / "real.tif", 90)
    try:
        os.symlink(far, small.t / "linked.tif")
    except OSError:
        pytest.skip("this user may not make links")
    _run(small.home, ENC, small.lib, *SYNC)
    out, d = _look(small.home, ENC, small.lib, *SYNC)
    assert _photos(d)["linked.tif"]["why"] == "link"
    _run(small.home, ENC, "--set-aside", out, code=1)
    assert far.exists() and os.path.islink(small.t / "linked.tif")


def test_what_windows_calls_a_link_is_one(small, com, monkeypatch):
    """The same without the right to make links: the file's own word, made up."""
    folder, real = str(small.home / ASIDE / "x"), os.lstat
    ask = lambda: com._aside_outer_why(small.t / "p0.tif", folder, {}, {})[0]   # noqa: E731
    assert ask() == ""
    for over, why in ((dict(st_mode=stat.S_IFLNK), "link"), (dict(st_reparse_tag=0xA0000003), "link"),
                      (dict(st_file_attributes=0x400000), "cloud"), (dict(st_nlink=2), "second_name"),
                      (dict(st_dev=1), "other_volume"), (dict(st_reparse_tag=0x80000013), "")):
        def lstat(p, _over=over):
            st = real(p)
            return types.SimpleNamespace(**{**{k: getattr(st, k) for k in dir(st)
                                               if k.startswith("st_")}, **_over})
        monkeypatch.setattr(com.os, "lstat", lstat)
        assert ask() == why, over


# --- a preset ----------------------------------------------------------------------------------------

def _preset(home, **more):
    return {"last_input_dir": "", "last_origin_format": "tiff", "last_dest_format": "jxl",
            "last_output_mode": 99, "last_workers": 2, "last_effort": 1, "last_distance": 0.05,
            "last_conversion_type": "jxl_tiff_encoder", "last_expert_flags": "",
            "last_mode_config": {"export_marker": "_EXPORT", "export_subfolder": "TIFF16"},
            "last_manifest_path": str(home / "list.csv"), **more}


@pytest.fixture
def app(small):
    """The five scripts in a folder of their own, with settings of their own."""
    d = small.home / "app"
    if not d.exists():
        d.mkdir()
        for f in REPO.glob("jxl_*.py"):
            shutil.copy2(f, d)
    second = small.home / "lib2"
    shutil.rmtree(second, ignore_errors=True)
    shutil.copytree(small.home / "master", second, ignore=lambda _d, names: [
        n for n in names if n == "16B_JXL"])
    _run(small.home, ENC, second, *SYNC)

    def run(*args, code=0, rows=(small.lib, second), **preset):
        (small.home / "list.csv").write_text(
            "Source,Destination,Mode\n" + "".join(f'"{r}","{r}",7\n' for r in rows), "utf-8")
        (d / ".jxl_tools_config.json").write_text(json.dumps(
            {"presets": {"M": _preset(small.home, **preset)}}), "utf-8")
        r = subprocess.run([sys.executable, str(d / "jxl_photo.py"), "--run-preset", "M",
                            *map(str, args)], env=_env(small.home), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL, timeout=300)
        assert r.returncode == code, (r.returncode, r.stdout[-4000:], r.stderr[-2000:])
        return r
    return types.SimpleNamespace(run=run, second=second, dir=d, **vars(small))


def test_the_look_of_a_preset_joins_its_folders_and_can_be_pressed(app):
    out = app.home / "m.json"
    app.run("--set-aside-look", out)
    d = json.loads(out.read_text("utf-8"))
    assert [(r["row"], len(r["photos"])) for r in d["runs"]] == [(1, 4), (2, 4)]
    assert {p["why"] for r in d["runs"] for p in r["photos"]} == {""}
    assert len({r["folder"] for r in d["runs"]}) == 1
    assert not list(app.home.glob("m.json.*"))
    a, b = Kept(app.lib, _folder(d)), Kept(app.second, _folder(d))
    _run(app.home, ENC, "--set-aside", out)
    assert len(a.check()) == len(b.check()) == 4
    _run(app.home, ENC, "--set-aside-back", _folder(d))
    assert len(list(app.t.glob("*.tif"))) == 4


def test_a_part_a_killed_look_left_is_never_read_as_an_answer(app):
    """The first folder's own look cannot start (its input is a file in mode 7);
    a part of an older one, and somebody's file, lie where the parts go."""
    out = app.home / "m.json"
    app.run("--set-aside-look", out)
    old = json.loads(out.read_text("utf-8"))
    (app.home / "m.json.1.json").write_text(json.dumps(old), "utf-8")
    (app.home / "m.json.2.json").write_text('{"runs": [], "mine": 1}', "utf-8")
    app.run("--set-aside-look", out, code=1, rows=(app.t / "p0.tif", app.second))
    d = json.loads(out.read_text("utf-8"))
    assert [r["refused"]["why"] for r in d["runs"]] == ["failed", "failed"]
    assert (app.home / "m.json.2.json").read_text("utf-8") == '{"runs": [], "mine": 1}'
    assert not (app.home / "m.json.1.json").exists()


def test_a_refused_folder_of_a_preset_stands_in_the_answer(app):
    _tif(app.t / "p0.tiff", 62)
    out = app.home / "m.json"
    app.run("--set-aside-look", out, code=1)
    d = json.loads(out.read_text("utf-8"))
    assert [bool(r["refused"]) for r in d["runs"]] == [True, False]
    kept = Kept(app.lib, _folder({"runs": d["runs"][1:]}))
    _run(app.home, ENC, "--set-aside", out, code=None)
    assert not kept.check()


@pytest.mark.parametrize("more", [
    {"last_advanced_options": {"delete_source": True}},
    {"last_expert_flags": "--delete-source"}, {"last_expert_flags": "--set-aside-look z.json"},
    {"last_expert_flags": "--set-aside-delete z"},
    {"last_origin_format": "jxl", "last_dest_format": "tiff",
     "last_conversion_type": "jxl_tiff_decoder"}])
def test_a_preset_that_deletes_or_does_something_else_is_not_looked_at(app, more):
    out = app.home / "m.json"
    app.run("--set-aside-look", out, code=2, **more)
    assert not out.exists()


@pytest.mark.parametrize("folders", ["a list", "one folder"])
def test_what_a_look_is_stricter_without_is_left_out_and_said(app, folders):
    """The press gets the look's own command line: none of it stands there either."""
    out, one = app.home / "m.json", {"last_output_mode": "7", "last_input_dir": str(app.lib)}
    r = app.run("--set-aside-look", out, **MILD, **({} if folders == "a list" else one))
    d = json.loads(out.read_text("utf-8"))
    said = [x for x in r.stdout.splitlines() if "Left out of this look" in x]
    assert len(said) == 1 and all(w in said[0] for w in (
        "--no-overwrite-guard", "--clean-staging", "--provenance adopt"))
    assert {p["why"] for x in d["runs"] for p in x["photos"]} == {""}
    assert not re.search("guard|clean|adopt", json.dumps([x["args"] for x in d["runs"]]))
    kept = Kept(app.lib, _folder(d))
    _run(app.home, ENC, "--set-aside", out)
    assert len(kept.check()) == 4
    # A run of the same job that is no look keeps every word.
    r = app.run("--dry-run", **MILD, **({} if folders == "a list" else one))
    assert "Left out" not in r.stdout


@pytest.mark.parametrize("more, word", [
    ({"last_expert_flags": "--overwrite"}, "--overwrite"),
    ({"last_origin_format": "jpeg", "last_conversion_type": "convert_lossy"}, "--force-convert"),
    ({"last_origin_format": "jpeg", "last_conversion_type": "transcode_lossless",
      "last_expert_flags": "--resize-long 900"}, "--resize-long")])
@pytest.mark.parametrize("folders", ["a list", "one folder"])
def test_a_job_no_look_can_be_made_of_says_its_word(app, more, word, folders):
    out, one = app.home / "m.json", {"last_output_mode": "7", "last_input_dir": str(app.lib)}
    r = app.run("--set-aside-look", out, code=1, **more, **({} if folders == "a list" else one))
    d = json.loads(out.read_text("utf-8"))
    assert [x["refused"]["why"] for x in d["runs"]] == ["option"] * (2 if folders == "a list" else 1)
    assert all(word in x["refused"]["words"] and not x["photos"] for x in d["runs"])
    assert "Traceback" not in r.stdout + r.stderr and not list(app.home.glob("m.json.*"))


def test_a_guard_that_is_off_at_the_top_of_the_script_is_on_in_a_look(small, enc, monkeypatch):
    monkeypatch.setitem(enc._RUN_DEFAULTS, "OVERWRITE_GUARD", False)
    monkeypatch.setitem(enc._RUN_DEFAULTS, "PROVENANCE_CHECK", "adopt")
    _main(enc, small.lib, *SYNC, "--set-aside-look", small.home / "look.json")
    assert (enc.OVERWRITE_GUARD, enc.PROVENANCE_CHECK) == (True, "path")


def test_the_wizards_word_stands_alone(app):
    app.run("--set-aside-look", app.home / "m.json", "--overwrite", code=2)
    r = subprocess.run([sys.executable, str(app.dir / "jxl_photo.py"), "--set-aside-look", "x.json"],
                       env=_env(app.home), capture_output=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 2

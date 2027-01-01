"""Round 128 (2.31.3-dev1), #1111, #1112 and #1117: a copy made from a JXL
that holds less than it (8 bits, no profile, another profile, a lost maker
note) never replaces that JXL, whatever the mode, the flags or the guard's
setting; an honest file still goes through. One test per state of the round's
tables, end to end with REAL cjxl, djxl and exiftool in a hostile folder, then
the rule function alone, then the mark a --none TIFF carries.

The states marked "changed" in STATES fail against v2.31.2
(JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>)."""
import shutil

import numpy as np
import pytest
import tifffile

import _r128_helpers as h
from _r128_helpers import HOSTILE, NAME, needs_tools

ICC = h.profile()


def _tif(p, a=None, icc=ICC, xmp=True, seed=1):
    p.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(p, h.picture(seed) if a is None else a, photometric="rgb", iccprofile=icc,
                     metadata=None, software="")
    if xmp:
        h.tag(p, "-XMP-dc:Title=orig", "-Make=Nikon", "-DateTimeOriginal=2026:01:02 03:04:05")
    h.dated(p, -9999)
    return p


def _edit(p, how=None):
    """A retouch by an editor that keeps the XMP and the profile."""
    with tifffile.TiffFile(p) as t:
        page = t.pages[0]
        a = page.asarray()
        icc, xmp = page.tags.get(34675), page.tags.get(700)
        icc = bytes(icc.value) if icc else None
        xmp = bytes(xmp.value) if xmp else None
    b = a.copy()
    b[:40] //= 2
    tifffile.imwrite(p, how(a) if how else b, photometric="rgb", iccprofile=icc, metadata=None,
                     software="", extratags=[(700, 1, len(xmp), xmp, True)] if xmp else [])
    h.dated(p, 30)


class Case:
    """One folder and the runs in it."""

    def __init__(self, tmp):
        self.tmp, self.d, self.rc, self.log = tmp, tmp / HOSTILE, None, ""
        self.d.mkdir()

    def enc(self, *flags, d=None, mode="8", dist="0", out=()):
        self.rc, self.log = h.run(
            self.tmp, "jxl_tiff_encoder", d or self.d, *out, "--mode", mode, "--distance", dist,
            "--no-preflight", "--delete-confirm-off", "--effort", "1", "--workers", "2",
            "--summary-json", *flags)
        return self.rc

    def dec(self, *flags, d=None, mode="8", out=()):
        rc, self.log = h.run(self.tmp, "jxl_tiff_decoder", d or self.d, *out, "--mode", mode,
                             "--workers", "2", *flags)
        assert rc == 0, self.log[-3000:]

    def kept(self, **k):
        """An archived photo whose TIFF stayed: (the TIFF, the JXL)."""
        t = _tif(self.d / f"{NAME}.tif", **k)
        self.enc()
        return t, t.with_suffix(".jxl")

    def master(self, d=None, dist="0", **k):
        """An archived photo whose TIFF was deleted: (where the TIFF was, the JXL)."""
        t = _tif((d or self.d) / f"{NAME}.tif", **k)
        self.enc("--delete-source", d=d, dist=dist)
        j = t.with_suffix(".jxl")
        assert j.exists() and not t.exists(), self.log[-3000:]
        return t, j


def _reduced(*opt, flags=("--sync",), token=None, dist="0"):
    def f(c):
        t, j = c.master(dist=dist)
        b = j.read_bytes()
        c.dec(*opt)
        assert t.exists()
        if token:
            h.tag(t, f"-XMP-dc:Relation+=jxlphoto-reduced:{token}")
            h.dated(t, 30)
        tb = t.read_bytes()
        c.enc(*flags, dist=dist)
        assert t.read_bytes() == tb, "the TIFF stays"
        return j, b
    return f


STATES = {}         # name -> (function, "kept"/"replaced", exit code)


def state(want, rc):
    def w(f):
        STATES[f.__name__] = (f, want, rc)
        return f
    return w


for _n, _a in {"sync": ["--sync"], "default": [], "overwrite": ["--overwrite"],
               "guard_off": ["--sync", "--no-overwrite-guard"],
               "content": ["--sync", "--provenance", "content"],
               "delete": ["--delete-source"],
               "delete_skipped": ["--delete-source", "--delete-skipped"],
               "complete": ["--on-imperfect", "complete"],
               "restamp": ["--restamp-then-sync"]}.items():
    STATES["depth8_" + _n] = (_reduced("--depth", "8", flags=_a), "kept", 1)
    STATES["none_" + _n] = (_reduced("--none", flags=_a), "kept", 1)
STATES["none_lossy"] = (_reduced("--none", dist="0.05"), "kept", 1)
STATES["none8_lossy"] = (_reduced("--none", "--depth", "8", dist="0.05"), "kept", 1)
STATES["depth8_lossy"] = (_reduced("--depth", "8", dist="0.05"), "kept", 1)
for _k in ("exif", "basic", "matrix", "target-icc", "a2b"):
    STATES["token_" + _k] = (_reduced(token=_k), "kept", 1)


# --- the honest side ---
@state("replaced", 0)
def full_decode_retouched(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec()
    _edit(t)
    c.enc("--sync")
    return j, b


@state("replaced", 0)
def full_decode_resized_at_16_bits(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec()
    _edit(t, lambda a: a[::2, ::2])
    c.enc("--sync")
    return j, b


@state("replaced", 0)
def full_decode_of_an_8bit_master_retouched(c):
    t, j = c.master(a=(h.picture(1) >> 8).astype(np.uint8))
    b = j.read_bytes()
    c.dec()
    _edit(t)
    c.enc("--sync")
    return j, b


@state("replaced", 0)
def new_export_8bit_with_xmp_and_profile(c):
    t, j = c.kept()
    b = j.read_bytes()
    _tif(t, (h.picture(6) >> 8).astype(np.uint8))
    h.dated(t, 30)
    c.enc("--sync")
    return j, b


@state("replaced", 0)
def new_export_without_xmp_and_profile(c):
    t, j = c.kept()
    b = j.read_bytes()
    _tif(t, h.picture(5), icc=None, xmp=False)
    h.dated(t, 30)
    c.enc("--sync")
    return j, b


@state("replaced", 0)
def scan_without_profile_scanned_again(c):
    t, j = c.kept(icc=None, xmp=False)
    b = j.read_bytes()
    _tif(t, h.picture(5), icc=None, xmp=False)
    h.dated(t, 30)
    c.enc("--sync")
    return j, b


@state("replaced", 0)
def other_distance_over_a_bare_tiff(c):
    t = _tif(c.d / f"{NAME}.tif", icc=None, xmp=False)
    c.enc()
    j = t.with_suffix(".jxl")
    b = j.read_bytes()
    c.enc("--overwrite", dist="0.05")
    return j, b


@state("kept", 0)
def original_put_back_with_a_new_date(c):
    t = _tif(c.d / f"{NAME}.tif")
    c.enc()
    j = t.with_suffix(".jxl")
    b = j.read_bytes()
    h.dated(t, 30)
    c.enc("--sync")
    assert "same TIFF bytes" in c.log
    return j, b


def _bare_exif(dist, iptc=False):
    """An honest scan with no profile and no XMP: its EXIF date is corrected
    after it was archived, twice (R6 as planned refused it)."""
    def f(c):
        t = _tif(c.d / f"{NAME}.tif", icc=None, xmp=False)
        if iptc:
            h.tag(t, "-IPTC:Keywords=film", "-IPTC:Caption-Abstract=a caption")
            h.dated(t, -9999)
        c.enc(dist=dist)
        j = t.with_suffix(".jxl")
        first = j.read_bytes()
        h.tag(t, "-DateTimeOriginal=1998:05:01 10:00:00", "-ImageDescription=a caption")
        h.dated(t, 30)
        assert c.enc("--sync", dist=dist) == 0, c.log[-3000:]
        b = j.read_bytes()
        assert b != first
        h.tag(t, "-DateTimeOriginal=1998:05:02 10:00:00")
        h.dated(t, 60)
        h.dated(j, 0)
        c.enc("--sync", dist=dist)
        return j, b
    return f


STATES["bare_scan_exif_corrected_lossless"] = (_bare_exif("0"), "replaced", 0)
STATES["bare_scan_exif_corrected_lossy"] = (_bare_exif("0.05"), "replaced", 0)
STATES["bare_scan_with_iptc_exif_corrected"] = (_bare_exif("0", iptc=True), "replaced", 0)


@state("kept", 1)
def bare_scan_whose_jxl_got_a_title(c):
    """The JXL got a title and keywords from another program: it holds more
    than the TIFF, and the message says what."""
    t = _tif(c.d / f"{NAME}.tif", icc=None, xmp=False)
    c.enc()
    j = t.with_suffix(".jxl")
    h.tag(j, "-XMP-dc:Title=Beach", "-XMP-dc:Subject=sea")
    h.dated(j, -500)
    b = j.read_bytes()
    h.tag(t, "-DateTimeOriginal=1998:05:01 10:00:00")
    h.dated(t, 30)
    c.enc("--sync")
    assert "the JXL holds XMP (Subject, Title)" in c.log, c.log[-3000:]
    assert "the JXL holds XMP (Subject, Title)" in h.summary(c.log)["failures"][0]["reason"]
    assert "a TIFF that never got what the JXL has" in c.log
    return j, b


@state("replaced", 0)
def bare_scan_exif_corrected_without_djxl(c):
    """Nothing to compare with, and nothing to ask: the JXL holds nothing more."""
    t = _tif(c.d / f"{NAME}.tif", icc=None, xmp=False)
    c.enc()
    j = t.with_suffix(".jxl")
    b = j.read_bytes()
    h.tag(t, "-DateTimeOriginal=1998:05:01 10:00:00")
    h.dated(t, 30)
    tools = c.tmp / "tools"
    tools.mkdir()
    # A djxl that always fails, first on PATH.
    (tools / "djxl.bat").write_text("@exit /b 1\r\n", encoding="ascii")
    (tools / "djxl").write_text("#!/bin/sh\nexit 1\n", encoding="ascii")
    (tools / "djxl").chmod(0o755)
    import os
    if os.name == "nt":
        shutil.copy2(os.environ["SystemRoot"] + r"\System32\where.exe", tools / "djxl.exe")
    c.rc, c.log = h.run(c.tmp, "jxl_tiff_encoder", c.d, "--mode", "8", "--distance", "0",
                        "--sync", "--no-preflight", "--effort", "1", "--workers", "2",
                        extra_env={"PATH": str(tools) + os.pathsep + os.environ["PATH"]})
    return j, b


# --- old --none decodes (v2.31.2 and older wrote no mark) ---
def _old_none(*opt, dist="0", icc=ICC, xmp=True):
    def f(c):
        t, j = c.master(dist=dist, icc=icc, xmp=xmp)
        b = j.read_bytes()
        c.dec("--none", *opt)
        # What an older version wrote: the same TIFF without the XMP tag.
        with tifffile.TiffFile(t) as tf:
            a = tf.pages[0].asarray()
        tifffile.imwrite(t, a, photometric="rgb", metadata=None, software="")
        h.tag(t, "-Make=Nikon")
        h.dated(t, 30)
        c.enc("--sync", dist=dist)
        return j, b
    return f


STATES["old_none"] = (_old_none(), "kept", 1)
STATES["old_none_8bit"] = (_old_none("--depth", "8"), "kept", 1)
STATES["old_none_lossy"] = (_old_none(dist="0.05"), "kept", 1)
STATES["old_none_8bit_lossy"] = (_old_none("--depth", "8", dist="0.05"), "kept", 1)
# Its JXL holds a title: more than the TIFF.
STATES["old_none_master_without_profile"] = (_old_none(icc=None), "kept", 1)
# Its JXL holds nothing more, unless the bits were cut.
STATES["old_none_of_a_bare_master"] = (_old_none(icc=None, xmp=False), "replaced", 0)
STATES["old_none_8bit_of_a_bare_master"] = (
    _old_none("--depth", "8", icc=None, xmp=False), "kept", 1)


@state("kept", 1)
def old_depth8_without_its_mark(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec("--depth", "8")
    h.tag(t, "-XMP-dc:Relation-=jxlphoto-reduced:depth8")
    h.dated(t, 30)
    c.enc("--sync")
    return j, b


# --- edited, renamed, moved ---
@state("kept", 1)
def reduced_decode_edited(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec("--depth", "8")
    _edit(t)
    c.enc("--sync")
    return j, b


@state("kept", 0)
def reduced_decode_edited_and_renamed(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec("--depth", "8")
    t2 = t.with_name("写真 edit.tif")
    t.rename(t2)
    _edit(t2)
    c.enc("--sync")
    j2 = t2.with_suffix(".jxl")
    b2 = j2.read_bytes()
    _edit(t2)
    h.dated(j2, 0)
    c.enc("--sync")
    assert j2.read_bytes() != b2, "its own JXL takes its second edit"
    return j, b


def _renamed_folder(*flags):
    def f(c):
        a, z = c.d / "2025 発表会", c.d / "2025 発表会 [final]"
        t, j = c.master(a)
        c.dec("--depth", "8", d=a)
        a.rename(z)
        j = z / j.name
        b = j.read_bytes()
        h.dated(z / t.name, 30)
        c.enc("--sync", *flags, d=z)
        assert "a reduced decode (depth8)" in c.log, c.log[-3000:]
        return j, b
    return f


STATES["folder_renamed_guard_on"] = (_renamed_folder(), "kept", 1)
STATES["folder_renamed_guard_off"] = (_renamed_folder("--no-overwrite-guard"), "kept", 1)


def _master_changed(how):
    """The master rewritten since its decode."""
    def f(c):
        t, j = c.master()
        c.dec("--depth", "8")
        if how == "title":
            h.tag(j, "-XMP-dc:Creator=x")
        elif how == "recompressed":
            rc, log = h.run(c.tmp, "jxl_recompressor", c.d, "--mode", "8", "--distance", "0.5",
                            "--workers", "1", "--no-preflight", "--delete-source",
                            "--delete-confirm-off")
            assert rc == 0, log[-3000:]
        else:       # its record names another place now, as after --restamp-moved
            old = [r for r in h.relation(j) if r.startswith("jxlphoto-src:")][0]
            h.tag(j, f"-XMP-dc:Relation-={old}",
                  "-XMP-dc:Relation+=jxlphoto-src:0123456789abcdef")
        b = j.read_bytes()
        h.dated(j, -500)
        h.dated(t, 30)
        c.enc("--sync", *(["--no-overwrite-guard"] if how == "restamped" else []))
        return j, b
    return f


for _k in ("title", "recompressed", "restamped"):
    STATES["master_" + _k + "_since"] = (_master_changed(_k), "kept", 1)


@state("kept", 1)
def decoded_from_a_backup_copy(c):
    t, j = c.master()
    x = c.d / "bak"
    x.mkdir()
    shutil.copy2(j, x / j.name)
    b = j.read_bytes()
    c.dec(d=x)
    shutil.move(x / t.name, t)
    h.tag(t, "-XMP-dc:Relation+=jxlphoto-reduced:exif")
    h.dated(t, 30)
    c.enc("--sync")
    assert "of this JXL" in c.log
    return j, b


@state("kept", 1)
def none_decode_of_a_recompressed_copy(c):
    t, j = c.master()
    x = c.d / "small"
    x.mkdir()
    h.run(c.tmp, "jxl_recompressor", c.d, x, "--mode", "0", "--distance", "1", "--workers", "1",
          "--no-preflight")
    h.tag(x / j.name, "-XMP-dc:Creator=x")
    b = j.read_bytes()
    c.dec("--none", d=x)
    shutil.move(x / t.name, t)
    h.dated(t, 30)
    c.enc("--sync")
    return j, b


# --- work folders, on purpose ---
def _work_folder(opt, token=None):
    """A reduced decode in a folder of its own, archived there, edited, synced."""
    def f(c):
        t, j = c.master()
        w = c.d / "work"
        w.mkdir()
        c.dec(*opt)
        t2 = w / t.name
        shutil.move(t, t2)
        if token:
            h.tag(t2, f"-XMP-dc:Relation+=jxlphoto-reduced:{token}")
        h.dated(t2, -99)
        c.enc(d=w)
        j2 = w / j.name
        b = j2.read_bytes()
        _edit(t2)
        assert c.enc("--sync", d=w) == 0, c.log[-3000:]
        assert j2.read_bytes() != b
        b = j2.read_bytes()
        _edit(t2)               # and once more
        h.dated(j2, 0)
        c.enc("--sync", d=w)
        return j2, b
    return f


STATES["work_folder_depth8"] = (_work_folder(["--depth", "8"]), "replaced", 0)
STATES["work_folder_none"] = (_work_folder(["--none"]), "replaced", 0)
STATES["work_folder_exif"] = (_work_folder([], "exif"), "replaced", 0)


def _on_purpose(opt, token=None):
    """The master moved away and the reduced TIFF archived in its place."""
    def f(c):
        t, j = c.master()
        c.dec(*opt)
        if token:
            h.tag(t, f"-XMP-dc:Relation+=jxlphoto-reduced:{token}")
        h.dated(t, -99)
        j.unlink()
        assert c.enc() == 0, c.log[-3000:]
        b = j.read_bytes()
        _edit(t)
        c.enc("--sync")
        return j, b
    return f


STATES["on_purpose_depth8"] = (_on_purpose(["--depth", "8"]), "replaced", 0)
# Known: refused at each later edit, loud, the same way out.
STATES["on_purpose_none"] = (_on_purpose(["--none"]), "kept", 1)
STATES["on_purpose_exif"] = (_on_purpose([], "exif"), "kept", 1)


# --- a --depth 8 decode saved again at 16 bits, its mark kept ---
def _as16(t):
    """As an editor's "16 bits per channel" does: 256 levels in 16 bits."""
    _edit(t, lambda a: a.astype(np.uint16) * 257)


def _saved16(*flags, dist="0", mode="8", change=None, edit=False):
    def f(c):
        if mode == "4":
            t = _tif(c.d / "TIFF" / f"{NAME}.tif")
            (c.d / "JXL").mkdir()
            c.enc("--delete-source", mode="4")
            j = c.d / "JXL" / f"{NAME}.jxl"
            assert j.exists() and not t.exists(), c.log[-3000:]
        else:
            t, j = c.master(dist=dist)
        c.dec("--depth", "8", mode=mode)
        _as16(t)
        if edit:
            _edit(t)
        if change:
            change(c, t, j)
            h.dated(j, -500)
        b = j.read_bytes()
        c.enc(*flags, dist=dist, mode=mode)
        assert t.exists() and "saved again at 16 bits" in c.log, c.log[-3000:]
        return j, b
    return f


for _n, _a in {"sync": ["--sync"], "default": [], "overwrite": ["--overwrite"],
               "guard_off": ["--overwrite", "--no-overwrite-guard"],
               "delete": ["--sync", "--delete-source", "--delete-skipped"]}.items():
    STATES["saved16_" + _n] = (_saved16(*_a), "kept", 1)
STATES["saved16_lossy"] = (_saved16("--sync", dist="0.05"), "kept", 1)
STATES["saved16_edited"] = (_saved16("--sync", edit=True), "kept", 1)
STATES["saved16_mode4_delete"] = (_saved16("--sync", "--delete-source", mode="4"), "kept", 1)
STATES["saved16_master_title_since"] = (
    _saved16("--sync", change=lambda c, t, j: h.tag(j, "-XMP-dc:Creator=x")), "kept", 1)


@state("kept", 1)
def saved16_from_a_backup_copy(c):
    """Decoded from a copy of the master elsewhere: named by its bytes."""
    t, j = c.master()
    x = c.d / "bak"
    x.mkdir()
    shutil.copy2(j, x / j.name)
    b = j.read_bytes()
    c.dec("--depth", "8", d=x)
    shutil.move(x / t.name, t)
    _as16(t)
    c.enc("--sync")
    return j, b


@state("kept", 1)
def saved16_folder_renamed_guard_off(c):
    a, z = c.d / "2025", c.d / "2025 [final]"
    t, j = c.master(a)
    c.dec("--depth", "8", d=a)
    _as16(t)
    a.rename(z)
    j = z / j.name
    b = j.read_bytes()
    c.enc("--sync", "--no-overwrite-guard", d=z)
    assert "saved again at 16 bits" in c.log
    return j, b


@state("kept", 0)
def saved16_renamed(c):
    """Renamed, it gets a JXL of its own, which takes its later edits."""
    t, j = c.master()
    b = j.read_bytes()
    c.dec("--depth", "8")
    t2 = t.with_name("写真 edit.tif")
    t.rename(t2)
    _as16(t2)
    c.enc("--sync")
    j2 = t2.with_suffix(".jxl")
    b2 = j2.read_bytes()
    _edit(t2)
    h.dated(j2, 0)
    c.enc("--sync")
    assert j2.read_bytes() != b2
    return j, b


def _saved16_work_folder(first8, flag):
    """A folder of its own. `first8`: archived at 8 bits, then saved at 16."""
    def f(c):
        t, j = c.master()
        w = c.d / "work"
        w.mkdir()
        c.dec("--depth", "8")
        t2 = w / t.name
        shutil.move(t, t2)
        if not first8:
            _as16(t2)
        h.dated(t2, -99)
        c.enc(d=w)
        j2 = w / j.name
        for i in range(3):              # edited again and again
            if first8 and i == 1:
                _as16(t2)
            b = j2.read_bytes()
            _edit(t2)
            h.dated(j2, 0)
            assert c.enc(flag, d=w) == 0, c.log[-3000:]
            assert j2.read_bytes() != b
        return j2, b
    return f


for _n, _a in {"sync": "--sync", "overwrite": "--overwrite"}.items():
    STATES["saved16_work_folder_" + _n] = (_saved16_work_folder(False, _a), "replaced", 0)
    STATES["saved16_work_folder_8bit_first_" + _n] = (
        _saved16_work_folder(True, _a), "replaced", 0)


def _saved16_on_purpose(first8):
    """The master moved away, the copy archived in its place, then edited."""
    def f(c):
        t, j = c.master()
        c.dec("--depth", "8")
        if not first8:
            _as16(t)
        h.dated(t, -99)
        j.unlink()
        assert c.enc() == 0, c.log[-3000:]
        b = j.read_bytes()
        if first8:
            _as16(t)
        _edit(t)
        c.enc("--sync")
        return j, b
    return f


# Its JXL records 8 bits: nothing to lose.
STATES["saved16_on_purpose_archived_at_8"] = (_saved16_on_purpose(True), "replaced", 0)
# Its JXL records 16: not told from the master. Known, loud, as for --none.
STATES["saved16_on_purpose_archived_at_16"] = (_saved16_on_purpose(False), "kept", 1)


@state("replaced", 0)
def full_copy_of_an_8bit_master_saved_at_16(c):
    """--depth 8 of an 8-bit master cuts nothing and carries no mark."""
    t, j = c.master(a=(h.picture(1) >> 8).astype(np.uint8))
    b = j.read_bytes()
    c.dec("--depth", "8")
    _as16(t)
    c.enc("--sync")
    return j, b


# --- the words of R6 ---
def _bare8(how):
    """A 16-bit photo saved at 8 bits with no XMP and no profile, as IrfanView
    does, over the original."""
    def f(c):
        t = _tif(c.d / f"{NAME}.tif", h.picture(1, 600, 900))
        c.enc()
        j = t.with_suffix(".jxl")
        b = j.read_bytes()
        a = (h.picture(1, 600, 900) >> 8).astype(np.uint8)
        if how == "retouched":          # a dust spot cloned out: over 50 dB
            a[100:108, 100:108] = a[100:108, 140:148]
        tifffile.imwrite(t, a, photometric="rgb", metadata=None, software="")
        h.dated(t, 30)
        c.enc("--sync")
        assert "their pictures are nearly the same" in c.log and "small retouch" in c.log
        assert "picture is the same" not in c.log
        assert "a colour profile and 16 bits (the TIFF has 8) and XMP (" in c.log
        assert "rename the TIFF" in c.log
        return j, b
    return f


STATES["bare_8bit_copy_words"] = (_bare8("copy"), "kept", 1)
STATES["bare_8bit_small_retouch_words"] = (_bare8("retouched"), "kept", 1)


# --- modes, pages, other programs ---
@state("kept", 1)
def mode4_with_a_delete(c):
    t = _tif(c.d / "TIFF" / f"{NAME}.tif")
    (c.d / "JXL").mkdir()
    c.enc("--delete-source", mode="4")
    j = c.d / "JXL" / f"{NAME}.jxl"
    b = j.read_bytes()
    assert not t.exists()
    c.dec("--depth", "8", mode="4")
    c.enc("--sync", "--delete-source", mode="4")
    assert t.exists()
    return j, b


def _adopt(*opt):
    """The strict guard with --provenance adopt, over a master without a
    record: the smaller copy is neither compared nor stamped into it."""
    def f(c):
        t = _tif(c.d / "a" / f"{NAME}.tif")
        o = c.d / "o"
        c.enc(d=c.d / "a", mode="2", out=[o])
        j = o / f"{NAME}.jxl"
        t.unlink()
        c.dec(*opt, d=o, mode="0", out=[c.d / "a"])
        h.tag(j, *[f"-XMP-dc:Relation-={r}" for r in h.relation(j)
                   if r.startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))])
        h.dated(j, -500)
        b = j.read_bytes()
        h.dated(t, 30)
        c.enc("--sync", "--delete-source", "--provenance", "adopt", d=c.d / "a", mode="2",
              out=[o])
        assert t.exists()
        return j, b
    return f


STATES["adopt_depth8"] = (_adopt("--depth", "8"), "kept", 1)
STATES["adopt_none"] = (_adopt("--none"), "kept", 1)


@state("kept", 1)
def two_pages_one_newer(c):
    t = c.d / f"{NAME}.tif"
    with tifffile.TiffWriter(t) as w:
        for s in (1, 2):
            w.write(h.picture(s), photometric="rgb", iccprofile=ICC, metadata=None, software="")
    h.dated(t, -9999)
    c.enc("--delete-source")
    js = sorted(c.d.glob("*.jxl"))
    assert len(js) == 2 and not t.exists(), c.log[-3000:]
    c.dec("--depth", "8")
    h.dated(js[0], 90)
    b = js[1].read_bytes()
    b0 = js[0].read_bytes()
    h.dated(t, 30)
    c.enc("--sync")
    assert js[0].read_bytes() == b0
    return js[1], b


@state("kept", 0)
def reduced_decode_older_than_its_jxl(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec("--depth", "8")
    h.dated(t, -99999)
    h.dated(j, -5000)
    c.enc("--delete-source", "--delete-skipped")
    assert t.exists() and "REFUSING" not in c.log
    return j, b


@state("kept", 1)
def other_program_8bit_copy_with_the_xmp(c):
    t, j = c.master()
    b = j.read_bytes()
    tifffile.imwrite(t, (h.picture(1) >> 8).astype(np.uint8), photometric="rgb", iccprofile=ICC,
                     metadata=None, software="")
    plain = c.tmp / "m.jxl"
    shutil.copy2(j, plain)
    h.tag(t, "-tagsfromfile", str(plain), "-xmp")
    assert h.relation(t)
    h.dated(t, 30)
    c.enc("--sync")
    return j, b


@state("kept", 1)
def float_jxl_of_another_program(c):
    a = (h.picture(1) / 65535.0 * 3).astype("<f4")
    p = c.tmp / "x.pfm"
    p.write_bytes(b"PF\n%d %d\n-1.0\n" % (a.shape[1], a.shape[0]) + a[::-1].tobytes())
    j = c.d / f"{NAME}.jxl"
    h.subprocess.run(["cjxl", "x.pfm", "x.jxl", "-d", "0", "--container=1"], cwd=c.tmp,
                     capture_output=True, check=True)
    (c.tmp / "x.jxl").rename(j)
    h.dated(j, -500)
    b = j.read_bytes()
    c.dec()
    c.enc("--sync")
    assert "holds more than a TIFF" in c.log
    return j, b


@state("replaced", 0)
def plain_16bit_jxl_of_another_program(c):
    """Its decode is a whole copy: retouched, it goes back as before."""
    import imagecodecs
    j = c.d / f"{NAME}.jxl"
    j.write_bytes(imagecodecs.jpegxl_encode(h.picture(1), lossless=True))
    h.dated(j, -500)
    b = j.read_bytes()
    c.dec()
    _edit(c.d / f"{NAME}.tif")
    c.enc("--sync")
    return j, b


@state("kept", 1)
def two_files_one_refused(c):
    t, j = c.master()
    b = j.read_bytes()
    c.dec("--none")
    _tif(c.d / "b [2].tif", seed=8)
    c.enc("--sync")
    assert (c.d / "b [2].jxl").exists()
    s = h.summary(c.log)
    assert s["ok"] == 1 and s["errors"] == 1, s
    assert s["extras"]["Refused (a reduced copy of its own JXL)"] == 1
    assert len(s["failures"]) == 1 and s["failures"][0]["file"] == str(t), s["failures"]
    return j, b


# States v2.31.2 already handles so (they must not change).
SAME_AS_2312 = {"reduced_decode_edited_and_renamed", "saved16_renamed", "original_put_back_with_a_new_date",
                "folder_renamed_guard_on", "reduced_decode_older_than_its_jxl"}
CHANGED = sorted(n for n, (_f, want, _rc) in STATES.items()
                 if want == "kept" and n not in SAME_AS_2312)


@needs_tools
@pytest.mark.parametrize("name", sorted(STATES))
def test_state(tmp_path, name):
    f, want, rc = STATES[name]
    c = Case(tmp_path)
    j, before = f(c)
    got = "kept" if j.exists() and j.read_bytes() == before else "replaced"
    assert (got, c.rc) == (want, rc), c.log[-4000:]
    if name in CHANGED:
        assert "REFUSING 1 file(s): each TIFF holds less than the JXL" in c.log
        assert "#a-copy-made-from-a-jxl-never-replaces-it" in c.log


@needs_tools
@pytest.mark.parametrize("opt", [["--depth", "8"], ["--none"]])
def test_no_original_is_moved_for_a_refused_tiff(tmp_path, opt):
    """--move-originals, mode 0 into another folder: the refusal is a safety
    rule, so the TIFF is neither sent nor moved."""
    c = Case(tmp_path)
    src, out = c.d / "src", c.d / "out"
    out.mkdir()
    t = _tif(src / f"{NAME}.tif")
    c.enc("--delete-source", d=src, mode="0", out=[out])
    j = out / f"{NAME}.jxl"
    b = j.read_bytes()
    c.dec(*opt, d=out, mode="0", out=[src])
    tb = t.read_bytes()
    h.dated(t, 30)
    c.enc("--sync", "--delete-source", "--on-imperfect", "all", "--move-originals", d=src,
          mode="0", out=[out])
    assert c.rc == 1 and "a safety rule" in c.log, c.log[-4000:]
    assert j.read_bytes() == b and t.read_bytes() == tb
    assert not (out / t.name).exists()


@needs_tools
@pytest.mark.parametrize("opt", [["--depth", "8"], ["--none"]])
def test_the_dry_run_says_the_same_and_ends_with_0(tmp_path, opt):
    c = Case(tmp_path)
    t, j = c.master()
    b = j.read_bytes()
    c.dec(*opt)
    c.enc("--sync", "--dry-run")
    assert c.rc == 0 and "REFUSING 1 file(s): each TIFF holds less than the JXL" in c.log
    s = h.summary(c.log)
    assert s["errors"] == 1 and s["ok"] == 0 and j.read_bytes() == b and t.exists()


def _run_in_process(monkeypatch, c, enc, *flags):
    monkeypatch.setattr("sys.argv", ["jxl_tiff_encoder.py", str(c.d), "--mode", "8", "--distance",
                                     "0", "--effort", "1", "--workers", "1", "--no-preflight",
                                     *flags])
    try:
        enc.main()
        return 0
    except SystemExit as e:
        return e.code or 0


@needs_tools
@pytest.mark.parametrize("what", ["_tiff_marks", "_decode_over_master_why"])
def test_what_cannot_be_judged_is_refused_and_the_run_goes_on(tmp_path, monkeypatch, what):
    """A header that cannot be read at that moment, a judgement that raises:
    that TIFF is refused, the others are converted."""
    c = Case(tmp_path)
    t, j = c.master()
    b = j.read_bytes()
    c.dec()
    _edit(t)
    _tif(c.d / "b [2].tif", seed=8)
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    enc = h.load("jxl_tiff_encoder")

    def broken(*a, **k):
        raise OSError("sharing violation")
    monkeypatch.setattr(enc, what, broken)
    assert _run_in_process(monkeypatch, c, enc, "--sync") == 1
    assert j.read_bytes() == b and t.exists()
    assert (c.d / "b [2].jxl").exists()


@needs_tools
def test_a_bare_tiff_is_decoded_only_when_its_jxl_holds_more(tmp_path, monkeypatch):
    c = Case(tmp_path)
    t = _tif(c.d / f"{NAME}.tif", icc=None, xmp=False)
    c.enc()
    j = t.with_suffix(".jxl")
    h.tag(t, "-DateTimeOriginal=1998:05:01 10:00:00")
    enc = h.load("jxl_tiff_encoder")
    asked = []

    def compare(*a, **k):
        asked.append(a)
        return False, "could not verify (djxl failed)"
    monkeypatch.setattr(enc, "_verify_roundtrip_page", compare)

    def why():
        return enc._decode_over_master_why(t, [(j, 0)], [j], enc._tiff_marks(t, [0]),
                                           enc._read_source_markers_batch([j]))
    assert why() is None and not asked
    h.tag(j, "-XMP-dc:Title=Beach")
    got = why()
    assert asked and "could not be compared (could not verify" in got and "(Title)" in got


@needs_tools
@pytest.mark.parametrize("flags", [["--sync"], ["--overwrite", "--no-overwrite-guard"],
                                   ["--sync", "--delete-source"]])
def test_a_kind_the_encoder_does_not_convert_is_named_as_such(tmp_path, flags):
    """A grey scan saved by IrfanView comes back in palette colour: the run
    names that, never "the same picture"; both files stay, exit 1."""
    c = Case(tmp_path)
    t = c.d / f"{NAME}.tif"
    grey = h.picture(1)[..., 0]
    tifffile.imwrite(t, grey, photometric="minisblack", metadata=None, software="")
    h.tag(t, "-XMP-dc:Title=orig")
    h.dated(h.shot(t), -9999)       # (without a time the run that deletes names it before)
    assert c.enc() == 0, c.log[-3000:]
    j = t.with_suffix(".jxl")
    b = j.read_bytes()
    ramp = np.linspace(0, 65535, 256).astype(np.uint16)
    tifffile.imwrite(t, (grey >> 8).astype(np.uint8), photometric="palette",
                     colormap=np.stack([ramp] * 3), metadata=None, software="")
    h.dated(h.shot(t), 30)
    assert c.enc(*flags) == 1
    assert "Palette-color TIFFs are not supported. Convert to RGB first" in c.log, c.log[-3000:]
    assert "holds less than the JXL" not in c.log and "picture is the same" not in c.log
    assert j.read_bytes() == b and t.exists()


# --- the rule function alone, every code ---
def _why(monkeypatch, codes=(), src=None, srcsum=None, bits=16, icc=True, info=None, tokens=None):
    enc = h.load("jxl_tiff_encoder")
    from pathlib import Path
    t, j = Path("E:/x/a.tif"), Path("E:/x/a.jxl")
    monkeypatch.setattr(enc, "_path_state", lambda p: enc._PATH_PRESENT)
    monkeypatch.setattr(enc, "_file_content_id", lambda p: "feedfeedfeedfeed")
    own = {"src": enc._source_path_id(t), "srcsum": "1" * 16, "depth": 16, "icc": True}
    marks = {str(j): {**own, **(info or {})}}
    tk = [f"jxlphoto-reduced:{c}" for c in codes]
    if src == "this":
        tk.append("jxlphoto-src:" + enc._source_path_id(j))
    elif src:
        tk.append("jxlphoto-src:" + src)
    if srcsum:
        tk.append("jxlphoto-srcsum:" + srcsum)
    facts = {"tokens": tk + list(tokens or ()), "xmp": True, "iptc": False, "bits": {0: bits},
             "icc": {0: icc}, "unsupported": {0: None}}
    return enc._decode_over_master_why(t, [(j, 0)], [j], facts, marks)


@pytest.mark.parametrize("code", ["none", "basic", "matrix", "target-icc", "a2b", "exif",
                                  "depth8"])
def test_every_code_is_refused_when_the_tiff_names_the_jxl(monkeypatch, code):
    bits = 8 if code == "depth8" else 16
    assert "of this JXL" in _why(monkeypatch, [code], src="this", bits=bits)


@pytest.mark.parametrize("code", ["none", "basic", "matrix", "target-icc", "a2b", "exif"])
def test_every_code_is_refused_by_the_bytes_and_when_the_jxl_is_not_its_own(monkeypatch, code):
    assert _why(monkeypatch, [code], src="a" * 16, srcsum="feedfeedfeedfeed")
    assert "nothing shows" in _why(monkeypatch, [code], src="a" * 16, info={"src": "b" * 16})
    # Its own JXL in a work folder.
    assert _why(monkeypatch, [code], src="a" * 16, srcsum="b" * 16) is None


def test_depth8_is_judged_by_its_bits(monkeypatch):
    assert _why(monkeypatch, ["depth8"], src="this", bits=8, info={"depth": 8}) is None
    assert "records no bit depth" in _why(monkeypatch, ["depth8"], src="a" * 16, bits=8,
                                          info={"depth": None})
    assert "of this JXL" in _why(monkeypatch, ["depth8"], src="this", bits=8)
    # Saved again at 16 bits: its mark decides where it names the JXL.
    assert "saved again at 16 bits" in _why(monkeypatch, ["depth8"], src="this")
    assert "saved again at 16 bits" in _why(monkeypatch, ["depth8"], src="this",
                                            info={"depth": None})
    assert _why(monkeypatch, ["depth8"], src="this", info={"depth": 8}) is None
    assert _why(monkeypatch, ["depth8"], src="a" * 16, srcsum="b" * 16) is None


def test_a_none_decode_without_the_profile_its_own_jxl_has(monkeypatch):
    """R2: a --none TIFF moved over a JXL it does not name."""
    mark = "none:" + "a" * 16 + ":" + "b" * 16
    assert "no colour profile" in _why(monkeypatch, [mark], icc=False)
    assert _why(monkeypatch, [mark], icc=True) is None


def test_a_full_decode_is_never_refused(monkeypatch):
    assert _why(monkeypatch, src="this", srcsum="feedfeedfeedfeed") is None
    assert _why(monkeypatch, src="a" * 16, bits=8) is None       # an 8-bit file that names another
    assert "holds 8 bits" in _why(monkeypatch, src="this", bits=8)


# --- #1117: the words of the restamp ---
@needs_tools
def test_the_restamp_never_advises_to_delete_a_master(tmp_path):
    c = Case(tmp_path)
    a, z = c.d / "2025", c.d / "2025 [final]"
    _tif(a / "other.tif", seed=3)
    c.enc(d=a)
    t, j = c.master(a)
    _tif(a / "other.tif", seed=3)       # (the master's run deleted it)
    c.dec(d=a)
    a.rename(z)
    _edit(z / "other.tif")
    c.enc("--restamp-moved", d=z)
    lines = c.log.split("\n")
    mine = [ln for ln in lines if "NOT restamped" in ln and f"{NAME}.jxl" in ln]
    assert len(mine) == 1 and "was decoded from a JXL" in mine[0] and "keep it" in mine[0]
    other = [ln for ln in lines if "NOT restamped" in ln and "other.jxl" in ln]
    assert len(other) == 1 and "no longer matches" in other[0]
    assert "move the old JXL to another folder" in c.log
    assert "delete the old JXL by hand" not in c.log
    assert "2 content differs" in c.log


# --- #1112: the mark of a --none TIFF ---
def _none_mark(j):
    dec = h.load("jxl_tiff_decoder")
    js = j if isinstance(j, list) else [j]
    return f"jxlphoto-reduced:none:{dec._source_path_id(js[0])}:{dec._file_content_id(js)}"


def _raw_exif(tiff, page=0):
    """The page's EXIF as ExifTool reads it, without where it sits."""
    v = h.read(tiff, "-EXIF:all", "-MakerNotes:all", "-ICC_Profile:all", "-n")
    return {k: x for k, x in v.items() if not any(
        w in k for w in ("Offset", "ByteCounts", "SourceFile", "PreviewImage", "Padding",
                         "ApplicationNotes", "JpgFromRaw", "OtherImage", "ThumbnailImage",
                         "FillOrder", "Predictor"))}


@needs_tools
@pytest.mark.parametrize("opt", [[], ["--depth", "8"]])
@pytest.mark.parametrize("exif", [True, False])
def test_a_none_tiff_carries_one_mark_and_nothing_else(tmp_path, opt, exif):
    c = Case(tmp_path)
    t, j = c.master(xmp=exif)
    c.dec("--none", *opt)
    assert h.relation(t) == [_none_mark(j)]
    with tifffile.TiffFile(t) as tf:
        assert len(tf.pages) == 1
        page = tf.pages[0]
        assert page.tags.get(34675) is None and len(bytes(page.tags[700].value)) < 600
        a = page.asarray()
    want = h.picture(1)
    assert (np.array_equal(a, want) if not opt else
            a.dtype == np.uint8 and np.abs(a.astype(int) * 257 - want).max() < 300)
    got = h.read(t, "-XMP:all", "-IFD0:Make", "-ExifIFD:DateTimeOriginal")
    assert sorted(k for k in got if k.startswith("XMP")) == ["XMP-dc:Relation"]
    assert got.get("IFD0:Make") == ("Nikon" if exif else None)
    v = h.subprocess.run(["exiftool", "-validate", "-warning", "-a", "-charset", "filename=utf8",
                          "-@", "-"], input=f"{t}\n", text=True, encoding="utf-8",
                         capture_output=True).stdout
    assert "XMP" not in v and "Relation" not in v, v


@needs_tools
def test_a_none_tiff_of_two_pages_is_marked_on_the_first(tmp_path):
    c = Case(tmp_path)
    t = c.d / f"{NAME}.tif"
    with tifffile.TiffWriter(t, byteorder=">") as w:
        for s in (1, 2):
            w.write(h.picture(s), photometric="rgb", iccprofile=ICC, metadata=None, software="")
    c.enc("--delete-source")
    js = sorted(c.d.glob("*.jxl"))
    assert len(js) == 2 and not t.exists()
    c.dec("--none")
    with tifffile.TiffFile(t) as tf:
        assert _none_mark(js).encode() in bytes(tf.pages[0].tags[700].value)
        assert tf.pages[1].tags.get(700) is None
        for s in (1, 2):
            assert np.array_equal(tf.pages[s - 1].asarray(), h.picture(s))


@needs_tools
@pytest.mark.skipif(not (h.FIXTURES / "TIFF_camera_thumb").is_dir(),
                    reason="needs the owner's fixtures (JXLPHOTO_FIXTURES)")
def test_the_mark_survives_a_real_maker_note(tmp_path):
    """ExifTool rewrites such a TIFF after the mark is in it."""
    src = min((p for p in (h.FIXTURES / "TIFF_camera_thumb").glob("*.tif")),
              key=lambda p: p.stat().st_size)
    c = Case(tmp_path)
    t = c.d / f"{NAME}.tif"
    shutil.copyfile(src, t)
    before = _raw_exif(t)
    assert any(k.startswith("Nikon") or "MakerNote" in k for k in before)
    c.enc("--delete-source")
    j = t.with_suffix(".jxl")
    js = [j] + sorted(p for p in c.d.glob("*.jxl") if p != j)
    c.dec("--none")
    assert h.relation(t) == [_none_mark(js)], (js, c.log[-2000:])
    after = _raw_exif(t)
    lost = {k for k in before if k not in after and not k.startswith(("ICC", "IFD1"))}
    assert not lost, sorted(lost)[:20]


@needs_tools
def test_a_none_tiff_is_still_an_original_to_the_decoder(tmp_path):
    """Refused by a sync, replaced with --overwrite, as before."""
    c = Case(tmp_path)
    t, j = c.master()
    c.dec("--none")
    b = t.read_bytes()
    h.dated(j, 60)
    rc, log = h.run(c.tmp, "jxl_tiff_decoder", c.d, "--mode", "8", "--none")
    assert t.read_bytes() == b and "original" in log.lower(), log[-2000:]
    c.dec("--none", "--depth", "8", "--overwrite")
    assert t.read_bytes() != b and h.relation(t) == [_none_mark(j)]


@needs_tools
def test_a_none_tiff_archived_elsewhere_carries_no_mark_and_no_origin(tmp_path):
    c = Case(tmp_path)
    t, j = c.master()
    c.dec("--none")
    w = c.d / "work"
    w.mkdir()
    shutil.move(t, w / t.name)
    assert c.enc(d=w) == 0, c.log[-2000:]
    rel = h.relation(w / j.name)
    assert not [r for r in rel if r.startswith(("jxlphoto-reduced", "jxlphoto-origin"))], rel


@needs_tools
def test_a_mark_that_did_not_arrive_is_the_file_s_error(tmp_path, monkeypatch):
    c = Case(tmp_path)
    t, j = c.master()
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    dec = h.load("jxl_tiff_decoder")
    monkeypatch.setattr(dec, "_none_mark_there", lambda p: False)
    monkeypatch.setattr("sys.argv", ["jxl_tiff_decoder.py", str(c.d), "--mode", "8", "--none"])
    with pytest.raises(SystemExit) as e:
        dec.main()
    assert e.value.code == 1 and not t.exists() and j.exists()


def test_the_mark_without_the_content_id(monkeypatch):
    """The JXL's bytes cannot be hashed: a mark with its path only."""
    dec = h.load("jxl_tiff_decoder")

    def broken(p):
        raise OSError("sharing violation")
    monkeypatch.setattr(dec, "_file_content_id", broken)
    p = dec._none_mark_packet(["E:/x/a.jxl"])
    assert f"jxlphoto-reduced:none:{dec._source_path_id('E:/x/a.jxl')}<".encode() in p


@needs_tools
@pytest.mark.parametrize("opt, codes", [([], []), (["--depth", "8"], ["depth8"]),
                                        (["--basic"], None)])
def test_the_other_decodes_carry_no_none_mark(tmp_path, opt, codes):
    c = Case(tmp_path)
    t, j = c.master()
    c.dec(*opt)
    rel = [r for r in h.relation(t) if r.startswith("jxlphoto-reduced:")]
    assert not [r for r in rel if "none" in r]
    if codes is not None:
        assert rel == [f"jxlphoto-reduced:{x}" for x in codes]
    assert any(r.startswith("jxlphoto-src:") for r in h.relation(t))

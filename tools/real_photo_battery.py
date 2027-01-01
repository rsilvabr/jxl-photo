#!/usr/bin/env python3
"""Real-photo battery: the four scripts end to end on real files.

The pytest suite is synthetic and mostly mocked; codec-path bugs (ICC, bit
depth, multi-page, metadata, exiftool output formats, result tuples that only a
real run consumes) only show up against real files. This battery runs every
script as a SUBPROCESS, with stdin closed (exactly like an unattended run),
on COPIES of real photos, and checks the files on disk afterwards.

Run it before every release, and after any change to what the codecs or
exiftool read/write, to a delete gate, or to the in-place paths:

    py tools/real_photo_battery.py --fixtures <folder>
    (or set JXLPHOTO_FIXTURES=<folder> and omit the flag)

Fixtures (never modified — everything is copied to a scratch folder first):
    <fixtures>/TIFF16/*.tif     at least 3 single-image 16-bit RGB TIFFs with an
                                ICC profile (camera/Capture One exports)
    <fixtures>/raw_scan/*.tif   optional: a multi-page film scan
                                [image, thumbnail, IR] (the M/R checks)
    <fixtures>/TIFF16_varied/*.tif  optional: many different exports (cameras,
                                phones, scanners, ICC versions, ISO, sizes,
                                smooth to noisy), each encoded and decoded
    <fixtures>/TIFF_scans_varied/*.tif  optional: film scans and odd TIFFs
                                (8/16-bit gray, no ICC, scanner profiles,
                                RGB+IR / alpha 4th sample, LZW, 84 MP),
                                lossless bit-exact and lossy colour checks
    <fixtures>/JPEG_varied/*.jpg     optional: JPEG structures (progressive,
                                4:4:0, gray, MPF, Ultra HDR, vendor APPn, real
                                phone orientations, camera JPEGs as shot (3-image
                                MPO, Orientation 6/8), lab scans, gray with an
                                ICC, odd ICCs, broken MakerNotes, an empty, a
                                truncated and non-JPEG files) through the
                                transcoder, bit-exact, and its deleting mode
    <fixtures>/silverfast_xmp/*.tif  optional: ORIGINAL SilverFast scans (image,
                                thumbnail, IR, SilverFast's LSI/ XMP and private
                                tags); the smallest one round-trips with all of it
    <fixtures>/TIFF_tagless/<camera>/*.tif  optional: camera TIFFs that lost every
                                tag (image + 160x120 thumbnail page) and one as the
                                camera wrote it: none may count as a film scan
    <fixtures>/TIFF_camera_thumb/*.tif  optional: camera TIFFs with their tags
                                (NX Studio, Fuji Hyper Utility) whose second page
                                is the camera's small thumbnail, not flagged as a
                                reduced image: both pages archived and back
    <fixtures>/TIFF_unsupported/*.tif  optional: TIFFs the encoder refuses (1-bit,
                                CMYK): a clean error per file, nothing deleted
    <fixtures>/PNG_varied/*.png      optional: PNG structures (palette, RGBA,
                                interlaced, eXIf/iCCP/XMP chunks, a file that is
                                not a PNG) through the transcoder, pixels compared

The scratch folder (default <fixtures drive>\\jxlphoto_battery_<date>) is
deleted at the end unless --keep. Every check runs inside a HOSTILE folder
below it (Japanese, [ ], parentheses, a space and %, on another drive than
%TEMP%), the kind of path the owner's library is full of; --ascii-paths runs
them in a plain folder instead, to tell a path bug from any other. The report is written to
AI_tools/<YYMMDD>_battery_report.md (gitignored) and printed. Exit code 0 when
every check passed, 1 otherwise. Needs cjxl, djxl, jxlinfo, exiftool and magick
on PATH.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import threading
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import tifffile

REPO = Path(__file__).resolve().parent.parent
PY = sys.executable
ENC, DEC, REC, TR = (str(REPO / n) for n in (
    "jxl_tiff_encoder.py", "jxl_tiff_decoder.py", "jxl_recompressor.py",
    "jxl_jpeg_transcoder.py"))

results = []        # (section, name, ok, detail)
# The JPEG section's stages side by side (--jpeg-jobs; 1 = the serial run).
JPEG_JOBS = 1
# The folder every check runs in (see the docstring). The owner's library has
# all of these in one path: G:\2025\250118_吾妻山公園_菜の花 [FINAL]\01_Z7\...
# "%off" and "%d": ImageMagick formats the name it writes like printf (%o, %d,
# %x) and exiftool expands %d/%f/%e in a source name (#550, #647).
HOSTILE_DIR = "250118_吾妻山公園 [FINAL] (2) 100%off %d"
B = LOGS = None
_section = ""
# Sections run in parallel (--jobs): each thread keeps its own section name,
# checks and console text, merged in the canonical order when it ends.
_tls = threading.local()


class _ThreadOut:
    """sys.stdout that sends a section thread's text to its buffer (printed
    whole when the section ends) and everything else to the console."""

    def __init__(self, real):
        self.real = real

    def write(self, text):
        buf = getattr(_tls, "buf", None)
        if buf is not None:
            buf.append(text)
        else:
            self.real.write(text)
        return len(text)

    def flush(self):
        self.real.flush()

    def __getattr__(self, name):
        return getattr(self.real, name)


def section(name):
    global _section
    if getattr(_tls, "results", None) is not None:
        _tls.section = name
    else:
        _section = name
    print(f"\n== {name}", flush=True)


def check(name, ok, detail=""):
    mine = getattr(_tls, "results", None)
    if mine is not None:
        mine.append((_tls.section, name, bool(ok), detail))
    else:
        results.append((_section, name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f" - {detail}" if detail else ""),
          flush=True)


def _run_plan(plan, jobs):
    """Run the sections of `plan` [(function, args, "par"|"alone")]: up to
    `jobs` of the "par" ones at a time, then the "alone" ones one by one (in
    order); jobs=1 is the old serial run. Their checks are appended to
    `results` in the plan's order, whatever order they finished in. A section
    that raises becomes a failed check, and the others still run."""
    outs = [None] * len(plan)

    def one(i, buffered):
        fn, args, _how = plan[i]
        _tls.results, _tls.section = [], ""
        _tls.buf = [] if buffered else None
        try:
            fn(*args)
        except Exception as e:  # noqa: BLE001 — one section must not stop the rest
            check(f"{fn.__name__}: crashed — {type(e).__name__}: {e}", False)
            print(traceback.format_exc())
        finally:
            outs[i] = ("".join(_tls.buf or []), _tls.results)
            _tls.results = _tls.buf = None

    if jobs <= 1:
        for i in range(len(plan)):
            one(i, buffered=False)
    else:
        par = [i for i, (_f, _a, how) in enumerate(plan) if how == "par"]
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            futures = {ex.submit(one, i, True): i for i in par}
            for f in as_completed(futures):
                sys.stdout.real.write(outs[futures[f]][0])
                sys.stdout.real.flush()
        for i, (_f, _a, how) in enumerate(plan):
            if how != "par":
                one(i, buffered=False)
    global _section
    for _text, checks in outs:
        results.extend(checks or [])
    # A check made after the plan (Logs\) belongs to its last section, as
    # in the serial run, wherever the threads left the name.
    if results:
        _section = results[-1][0]


def run(tag, args, timeout=7200, env=None):
    """One script run as an unattended subprocess (stdin closed). `env`: extra
    environment variables for this run only (the settings overlay of the
    fast-colour section)."""
    return _said(_run_quiet(tag, args, timeout, env))


def _run_quiet(tag, args, timeout=7200, env=None):
    """run() without its console line and its traceback check: safe in any
    thread (the JPEG section's stages). _said() says them, in the section's
    own thread, where the serial run said them."""
    t = time.time()
    r = subprocess.run([PY] + [str(a) for a in args], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, cwd=str(B),
                       env={**os.environ, "JXLPHOTO_LOG_DIR": str(B / "_script_logs"),
                            **(env or {})})
    out = (r.stdout or "") + (r.stderr or "")
    (LOGS / f"{tag}.log").write_text(
        f"$ {' '.join(map(str, args))}\nrc={r.returncode} ({time.time() - t:.0f}s)\n\n{out}",
        encoding="utf-8")
    return tag, r.returncode, out, time.time() - t


def _said(ran):
    """The console line and the traceback check of a _run_quiet() result;
    (rc, output) as run() returns them."""
    tag, rc, out, secs = ran
    print(f"   [{tag}] rc={rc} {secs:.0f}s", flush=True)
    if "Traceback (most recent call last)" in out:
        check(f"{tag}: no Python traceback", False, f"see {LOGS / (tag + '.log')}")
    return rc, out


class _Later:
    """A piece of work started now in `pool`, or, without a pool (the serial
    run), done where its result is first asked for: the order of the serial
    battery."""

    def __init__(self, pool, fn):
        self._fn, self._done = fn, False
        self._future = pool.submit(fn) if pool is not None else None

    def get(self):
        if self._future is not None:
            return self._future.result()
        if not self._done:
            self._value, self._done = self._fn(), True
        return self._value


def _each(pool, fn, items):
    """fn over items, in items' order (in `pool` when there is one)."""
    return [fn(x) for x in items] if pool is None else list(pool.map(fn, items))


def exif(args):
    """exiftool through a UTF-8 argfile, as the scripts call it: on the command
    line Windows hands exiftool the path in the ANSI code page (Japanese arrives
    mangled), so a hostile scratch folder would fail the battery's own reads."""
    fd, argfile = tempfile.mkstemp(suffix=".args")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write("-charset\nfilename=utf8\n" + "\n".join(str(a) for a in args) + "\n")
        r = subprocess.run(["exiftool", "-@", argfile], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    finally:
        os.unlink(argfile)
    return r.stdout.strip()


_RECORD_BLOCK = re.compile(r"(?:^|\|)\s*(?:gen=\d+\s*\|\s*)?cjxl\s+d=[0-9.]+\s+e=\d+"
                           r"(?:\s*\|\s*cjxl\s+d=[0-9.]+\s+e=\d+)*")


def record_of(path):
    """The encode record a reader trusts: since v2.24.0 the newest
    xmpMM:History entry that carries one ("no encode record" = none); a file
    written before keeps it in dc:Description / Software."""
    try:
        e = json.loads(exif(["-j", "-XMP-xmpMM:HistoryParameters", "-XMP-dc:Description",
                             "-Software", path]) or "[{}]")[0]
    except ValueError:
        return ""
    hist = e.get("HistoryParameters")
    for text in reversed([str(v) for v in (hist if isinstance(hist, list) else
                                           ([hist] if hist else []))]):
        if any(seg.strip() == "no encode record" for seg in text.split("|")):
            return ""
        blocks = _RECORD_BLOCK.findall(text)
        if blocks:
            return " | ".join(b.strip().lstrip("|").strip() for b in blocks)
    blocks = []
    for text in (str(e.get("Description") or ""), str(e.get("Software") or "")):
        blocks += [b.strip().lstrip("|").strip() for b in _RECORD_BLOCK.findall(text)]
    return " | ".join(blocks)


def relation(path):
    """XMP-dc:Relation values as a list. exiftool -j keeps list items separate,
    while -s3 would join them with ', ' on one line."""
    try:
        rel = json.loads(exif(["-j", "-XMP-dc:Relation", path]))[0].get("Relation")
    except Exception:
        return []
    return [] if rel is None else [str(v) for v in (rel if isinstance(rel, list) else [rel])]


def history(path):
    """xmpMM:History entries as read by `exiftool -struct -j` (a list)."""
    try:
        h = json.loads(exif(["-struct", "-j", "-XMP-xmpMM:History", path]))[0].get("History")
    except Exception:
        return []
    return [] if h is None else (h if isinstance(h, list) else [h])


def _our_parameters(got, parameters):
    """An entry's Parameters are `parameters`; since v2.24.0 an encoder or
    recompressor entry ENDS with the encode record (" | gen=N | cjxl d=…")."""
    got = str(got or "")
    if parameters.startswith(("jxl_tiff_encoder", "jxl_recompressor")):
        return got.startswith(parameters + " | ") and "cjxl d=" in got
    return got == parameters


_LIBJXL = {}


def _libjxl(exe):
    """The libjxl version `exe --version` reports ("0.12.0"), or None."""
    if exe not in _LIBJXL:
        try:
            r = subprocess.run([exe, "--version"], capture_output=True, text=True,
                               timeout=30)
            m = re.search(r"v?(\d+)\.(\d+)\.(\d+)", (r.stdout or "") + " " + (r.stderr or ""))
            _LIBJXL[exe] = ".".join(m.groups()) if m else None
        except (OSError, subprocess.SubprocessError):
            _LIBJXL[exe] = None
    return _LIBJXL[exe]


def _our_agent(agent, parameters):
    """This toolkit's SoftwareAgent; since v2.30.0 it ends with the libjxl
    version of the codec that made the file (cjxl for a JXL, djxl for a
    decode)."""
    agent = str(agent or "")
    if not agent.startswith("jxl-photo "):
        return False
    v = _libjxl("cjxl" if parameters.endswith("to image/jxl") else "djxl")
    return agent.endswith(f" with libjxl {v}") if v else " with libjxl " not in agent


def _last_history_entry(path, action, parameters, label):
    """check() that the LAST xmpMM:History entry of `path` is this toolkit's."""
    h = history(path)
    ok = (bool(h) and h[-1].get("Action") == action
          and _our_agent(h[-1].get("SoftwareAgent"), parameters)
          and _our_parameters(h[-1].get("Parameters"), parameters))
    check(label, ok, (f"{len(h)} entries, last: {h[-1].get('SoftwareAgent')!r} "
                      f"{h[-1].get('Parameters')!r}" if h else "no History"))


def _count_history(path):
    return len(history(path))


def origins_of(path):
    """The jxlphoto-origin tokens of a file (a list, so a duplicate shows)."""
    return [tok for tok in relation(path) if tok.startswith("jxlphoto-origin:")]


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def touch(p, offset):
    t = time.time() + offset
    os.utime(p, (t, t))


def age_leftover_temps(folder, seconds=7200):
    """Every date of the `.tmp` files in `folder` set `seconds` back, creation
    included: what a run killed two hours ago leaves. Since 2.31.1-dev11
    (A-097) the sweep of leftover temps removes one only when its NEWEST date
    is older than the script's _STAGING_MIN_AGE_SECONDS (a younger one may
    belong to a run in progress), and os.utime cannot move a creation date.
    Returns their names."""
    old = time.time() - seconds
    names = []
    for p in sorted(Path(folder).iterdir()):
        if p.suffix != ".tmp" or not p.is_file():
            continue
        names.append(p.name)
        os.utime(p, (old, old))
        if os.name != "nt":
            continue
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        k32.SetFileTime.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_void_p]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k32.CreateFileW(str(p), 0x100, 7, None, 3, 0x02000000, None)
        ft = int((old + 11644473600) * 10 ** 7)
        f = wintypes.FILETIME(ft & 0xFFFFFFFF, ft >> 32)
        k32.SetFileTime(h, ctypes.byref(f), ctypes.byref(f), ctypes.byref(f))
        k32.CloseHandle(h)
    return names


def rmtree(path):
    """shutil.rmtree that also removes read-only files (fixtures rescued from
    CDs keep the attribute, and copy2 carries it over)."""
    def _clear(func, p, _exc):
        os.chmod(p, 0o666)
        func(p)
    shutil.rmtree(path, onexc=_clear)


def cp(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def same_time(own, dst):
    """`dst` names own's capture time from now on: since round 130 two files
    with different times are two photos, refused before every older rule. The
    checks of those rules need two photos that only they tell apart. (Not with
    -tagsfromfile: ExifTool expands the % of the scratch folder in its name.)"""
    for tag in ("DateTimeOriginal", "SubSecTimeOriginal"):
        value = exif(["-s3", f"-ExifIFD:{tag}", own]).strip()
        exif(["-q", "-overwrite_original", f"-ExifIFD:{tag}={value}", dst])
    return Path(dst)


def cp_again(other, own, dst):
    """The photo `own` exported again with other pixels, as the tests stand it
    in: the picture of `other` with own's capture time."""
    cp(other, dst)
    return same_time(own, dst)


def raw_rgb16_bytes(png):
    """A PNG's pixels as raw little-endian 16-bit RGB, read from stdin: on the
    command line ImageMagick would glob '[ ]' and expand '%' in the path."""
    return subprocess.run(["magick", "png:-", "-depth", "16", "-endian", "LSB", "rgb:-"],
                          input=Path(png).read_bytes(), capture_output=True).stdout


def raw_rgb16(png, shape):
    """djxl's own PNG as raw little-endian 16-bit RGB (no colour management)."""
    a = np.frombuffer(raw_rgb16_bytes(png), dtype="<u2")
    return a.reshape(shape) if a.size == int(np.prod(shape)) else None


def _via_ascii(cmd_in_out, src, dst):
    """Run a codec tool on an ASCII-named copy in %TEMP% and move the output to
    `dst`: djxl opens paths in the ANSI code page, and magick globs/expands its
    file names. Returns the CompletedProcess."""
    tmp = Path(tempfile.mkdtemp(prefix="battery_"))
    try:
        s = tmp / ("in" + Path(src).suffix) if src is not None else None
        if s is not None:
            shutil.copyfile(src, s)
        o = tmp / ("out" + Path(dst).suffix)
        r = subprocess.run(cmd_in_out(s, o), capture_output=True)
        if o.exists():
            Path(dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(o), str(dst))
        return r
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def djxl(src, dst, *extra):
    return _via_ascii(lambda s, o: ["djxl", str(s), str(o), *extra], src, dst)


def pick_fixtures(fx: Path):
    tiffs = sorted((fx / "TIFF16").glob("*.tif"), key=lambda p: p.stat().st_size)
    if len(tiffs) < 3:
        sys.exit(f"need at least 3 TIFFs in {fx / 'TIFF16'}")
    scan = None
    for p in sorted((fx / "raw_scan").glob("*.tif")) if (fx / "raw_scan").is_dir() else []:
        with tifffile.TiffFile(p) as t:
            if len(t.pages) >= 3:
                scan = p
                break
    return tiffs[:3], scan


# ─────────────────────────────────────────────────────────────────────────────

def encoder_checks(A1, A2, A3, pool_jxl):
    section("Encoder (TIFF -> JXL)")
    FAST = ["--distance", "1", "--effort", "3", "--workers", "8", "--no-preflight"]
    # within MASTER_MAX_DISTANCE: a run that must delete
    MASTER = ["--distance", "0.05", "--effort", "3", "--workers", "8", "--no-preflight"]

    origins = origins_of(pool_jxl / A1.with_suffix(".jxl").name)
    check("a clean 16-bit TIFF master records jxlphoto-origin:tiff16",
          origins == ["jxlphoto-origin:tiff16"], str(origins))

    out_jxl = pool_jxl / A1.with_suffix(".jxl").name
    _last_history_entry(out_jxl, "converted",
                        "jxl_tiff_encoder: from image/tiff to image/jxl",
                        "encoder: the output carries this run's xmpMM:History entry")
    check("encoder: the output has the source's History entries + 1",
          _count_history(out_jxl) == _count_history(A1) + 1,
          f"source {_count_history(A1)} -> output {_count_history(out_jxl)}")

    # The fixtures may carry no History at all; seed one on a COPY so the
    # "earlier entries are kept" claim is really exercised.
    e = B / "e_history"
    cp(A1, e / "hist.tif")
    exif(["-q", "-overwrite_original",
          "-XMP-xmpMM:History={Action=saved,When=2026:10:01 10:00:00,"
          "SoftwareAgent=Capture One 16}", e / "hist.tif"])
    rc, _ = run("enc_history", [ENC, e, "--mode", "1"] + FAST)
    h = history(e / "converted_jxl" / "hist.jxl")
    check("encoder: an earlier History entry (Capture One) is kept, ours appended",
          rc == 0 and len(h) == 2 and h[0].get("SoftwareAgent") == "Capture One 16"
          and h[0].get("Action") == "saved"
          and _our_parameters(h[1].get("Parameters"),
                              "jxl_tiff_encoder: from image/tiff to image/jxl"),
          f"rc={rc} {len(h)} entries")

    e = B / "e_caption"
    cp(A1, e / "cap.tif")
    exif(["-q", "-overwrite_original",
          "-XMP-dc:Description=[minor] Captured: autumn 1958", e / "cap.tif"])
    rc, _ = run("enc_caption", [ENC, e, "--mode", "1"] + FAST)
    desc = exif(["-s3", "-XMP-dc:Description", e / "converted_jxl" / "cap.jxl"]).strip()
    rec1 = record_of(e / "converted_jxl" / "cap.jxl")
    check("caption carried verbatim, the Title free of the record (in xmpMM:History)",
          rc == 0 and desc == "[minor] Captured: autumn 1958" and rec1.startswith("gen=1 | cjxl d="),
          f"{desc!r} / {rec1!r}")

    e = B / "e_own"
    cp(A1, e / "own.tif")
    run("enc_own_encode", [ENC, e, "--mode", "8"] + MASTER)
    rc, _ = run("enc_own_delete", [ENC, e, "--mode", "8", "--sync", "--delete-source",
                                   "--delete-skipped", "--delete-confirm-off"] + MASTER)
    check("--delete-skipped: source of its OWN archive is deleted",
          rc == 0 and not (e / "own.tif").exists() and (e / "own.jxl").exists(), f"rc={rc}")

    # MASTER_MAX_DISTANCE: above it a JXL is not an archive of its TIFF.
    e = B / "e_limit"
    cp(A1, e / "big.tif")
    rc, out = run("enc_limit_delete", [ENC, e, "--mode", "8", "--delete-source",
                                       "--delete-confirm-off"] + FAST)
    check("above MASTER_MAX_DISTANCE: the TIFF is kept, its JXL written, no error",
          rc == 0 and (e / "big.tif").exists() and (e / "big.jxl").exists()
          and "MASTER_MAX_DISTANCE" in out and "| ERROR |" not in out, f"rc={rc}")
    rc, out = run("enc_limit_skipped", [ENC, e, "--mode", "8", "--sync", "--delete-source",
                                        "--delete-skipped", "--delete-confirm-off"] + MASTER)
    check("--delete-skipped: an output recorded above MASTER_MAX_DISTANCE keeps its TIFF",
          rc == 0 and (e / "big.tif").exists() and "was encoded at distance 1" in out,
          f"rc={rc}")
    rc, out = run("enc_limit_overwrite", [ENC, e, "--mode", "8", "--overwrite",
                                          "--delete-source", "--delete-confirm-off"] + MASTER)
    check("re-encoded within the limit, the TIFF is deleted",
          rc == 0 and not (e / "big.tif").exists() and (e / "big.jxl").exists(), f"rc={rc}")

    e = B / "e_foreign"
    cp_again(A2, A3, e / "photo.tif")
    cp(pool_jxl / A3.with_suffix(".jxl").name, e / "photo.jxl")
    touch(e / "photo.tif", -3600)
    touch(e / "photo.jxl", 0)
    was = (e / "photo.jxl").read_bytes()
    rc, out = run("enc_foreign", [ENC, e, "--mode", "8", "--sync", "--delete-source",
                                  "--delete-skipped", "--delete-confirm-off"] + FAST)
    check("--delete-skipped: newer same-named JXL of ANOTHER photo keeps the master",
          rc == 1 and (e / "photo.tif").exists() and "NOT ARCHIVED: 1 TIFF" in out
          and (e / "photo.jxl").read_bytes() == was, f"rc={rc}")

    e = B / "e_legacy"
    cp(A1, e / "legacy.tif")
    run("enc_legacy_encode", [ENC, e, "--mode", "8"] + FAST)
    exif(["-q", "-overwrite_original", "-XMP-dc:Relation=", e / "legacy.jxl"])
    touch(e / "legacy.tif", -3600)
    touch(e / "legacy.jxl", 0)
    rc, out = run("enc_legacy", [ENC, e, "--mode", "8", "--sync", "--delete-source",
                                 "--delete-skipped", "--delete-confirm-off"] + FAST)
    check("--delete-skipped: markerless (pre-v2.0.0) archive keeps the source, with hint",
          (e / "legacy.tif").exists() and "--provenance adopt" in out, f"rc={rc}")

    rc, _ = run("enc_allskip", [ENC, e, "--mode", "8", "--sync", "--delete-source"] + FAST)
    check("all-skip plan + --delete-source, no TTY: no prompt, exit 0, nothing deleted",
          rc == 0 and (e / "legacy.tif").exists(), f"rc={rc}")
    e = B / "e_confirm"
    cp(A3, e / "new.tif")
    rc, _ = run("enc_confirm", [ENC, e, "--mode", "8", "--sync", "--delete-source"] + FAST)
    check("a plan that WOULD delete still asks (exit 3 on a closed stdin)",
          rc == 3 and (e / "new.tif").exists() and not (e / "new.jxl").exists(), f"rc={rc}")

    e = B / "e_marker"
    cp(A1, e / "sess" / "_EXPORT" / "x.tif")
    rc, out = run("enc_empty_marker", [ENC, e, "--mode", "6", "--export-marker", "",
                                       "--dry-run"] + FAST)
    rc2, out2 = run("enc_default_marker", [ENC, e, "--mode", "6", "--dry-run"] + FAST)
    check('--export-marker "" finds nothing; the default marker finds the file',
          " DRY " not in out and " DRY" in out2 and "x.tif" in out2, f"rc={rc}/{rc2}")

    e = B / "e_exclude"
    cp(A1, e / "keep" / "k.tif")
    cp(A2, e / "skipme" / "s.tif")
    rc, _ = run("enc_exclude", [ENC, e, "--mode", "8", "--exclude-folders", "SKIPME"] + FAST)
    check("--exclude-folders (folder name, case-insensitive) skips that tree",
          rc == 0 and (e / "keep" / "k.jxl").exists()
          and not (e / "skipme" / "s.jxl").exists())


def decoder_checks(A1, pool_jxl):
    section("Decoder (JXL -> TIFF)")
    for dist in ("1", "0.1"):
        d = B / f"d_px_{dist}"
        cp(A1, d / "src" / "x.tif")
        run(f"dec_px_{dist}_encode", [ENC, d / "src", "--mode", "1", "--distance", dist,
                                      "--effort", "3", "--no-preflight"])
        jxl = d / "src" / "converted_jxl" / "x.jxl"
        cp(jxl, d / "dec" / "x.jxl")
        rc, _ = run(f"dec_px_{dist}", [DEC, d / "dec", "--mode", "1"])
        out_t = d / "dec" / "converted_tiff" / "x.tif"
        if rc != 0 or not out_t.exists():
            check(f"d={dist}: decode", False, f"rc={rc}")
            continue
        with tifffile.TiffFile(A1) as t0, tifffile.TiffFile(out_t) as t1:
            icc_same = (t0.pages[0].tags.get(34675) is not None
                        and t1.pages[0].tags.get(34675) is not None
                        and t0.pages[0].tags[34675].value == t1.pages[0].tags[34675].value)
            master = t0.pages[0].asarray().astype(np.float64)
            dec = t1.pages[0].asarray()
        ref_png = d / "ref.png"
        djxl(jxl, ref_png, "--bits_per_sample=16")
        ref = raw_rgb16(ref_png, dec.shape)
        mse = float(np.mean((master - dec.astype(np.float64)) ** 2))
        psnr = 10 * np.log10(65535.0 ** 2 / mse) if mse else 999.0
        check(f"d={dist}: original ICC restored byte-for-byte", icc_same)
        check(f"d={dist}: pixels == an independent djxl decode",
              ref is not None and np.array_equal(ref, dec), f"PSNR vs master {psnr:.1f} dB")
        _last_history_entry(out_t, "converted",
                            "jxl_tiff_decoder: from image/jxl to image/tiff",
                            f"d={dist}: the decode appends this run's History entry")
        check(f"d={dist}: the decoded TIFF has one History entry more than the JXL",
              _count_history(out_t) == _count_history(jxl) + 1,
              f"jxl {_count_history(jxl)} -> tiff {_count_history(out_t)}")

    a = B / "d_own"
    cp(pool_jxl / A1.with_suffix(".jxl").name, a / "p.jxl")
    run("dec_own_decode", [DEC, a, "--mode", "1"])
    f = B / "d_foreign"
    other = next(p for p in sorted(pool_jxl.glob("*.jxl"))
                 if p.name != A1.with_suffix(".jxl").name)
    cp(other, f / "p.jxl")                                               # another photo
    cp(a / "converted_tiff" / "p.tif", f / "converted_tiff" / "p.tif")    # a's decode
    same_time(other, f / "converted_tiff" / "p.tif")
    touch(f / "p.jxl", -3600)
    touch(f / "converted_tiff" / "p.tif", 0)
    rc, out = run("dec_foreign", [DEC, f, "--mode", "1", "--sync", "--delete-source",
                                  "--delete-skipped", "--delete-confirm-off"])
    # Since the 2026-10-08 audit (X1/D1) the smart sync itself refuses to call
    # another JXL's decode "up to date" ("... marker of a DIFFERENT JXL"), so
    # the skip never reaches the --delete-skipped gate (whose KEEP says
    # "MATCHING"); either refusal keeps the JXL.
    check("--delete-skipped: a decoded TIFF copied next to a DIFFERENT p.jxl keeps it",
          (f / "p.jxl").exists() and ("DIFFERENT JXL" in out or "MATCHING" in out),
          f"rc={rc}")
    rc, _ = run("dec_allskip", [DEC, a, "--mode", "1", "--sync", "--delete-source"])
    check("all-skip plan + --delete-source, no TTY: exit 0, nothing deleted",
          rc == 0 and (a / "p.jxl").exists(), f"rc={rc}")
    rc, _ = run("dec_own_delete", [DEC, a, "--mode", "1", "--sync", "--delete-source",
                                   "--delete-skipped", "--delete-confirm-off"])
    check("--delete-skipped: its OWN decode certifies the source (deleted)",
          rc == 0 and not (a / "p.jxl").exists(), f"rc={rc}")

    # D5 (round 50): the decode's pixel record (jxlphoto-pixsum) on a real
    # 16-bit TIFF with its JPEG preview page — an edit saved the way Photoshop
    # saves one (new pixels, same XMP) must not be decoded over, and an
    # untouched decode must still be refreshed.
    e = B / "d_edited"
    cp(pool_jxl / A1.with_suffix(".jxl").name, e / "p.jxl")
    run("dec_edit_decode", [DEC, e, "--mode", "1"])
    t = e / "converted_tiff" / "p.tif"
    touch(e / "p.jxl", 3600)
    rc, out = run("dec_edit_untouched", [DEC, e, "--mode", "1"])
    check("an untouched decode is refreshed when its JXL is newer",
          rc == 0 and "reconverting" in out and "EDITED" not in out, f"rc={rc}")
    orig = cp(t, e / "orig.tif")
    with tifffile.TiffFile(t) as tf:
        arr = tf.pages[0].asarray().copy()
    arr[:64, :64] = 0
    tifffile.imwrite(t, arr, photometric="rgb", compression="zlib", metadata=None)
    exif(["-q", "-overwrite_original", "-tagsfromfile", orig, "-all:all", t])
    orig.unlink()
    touch(e / "p.jxl", 7200)
    before = md5(t)
    rc, out = run("dec_edit_sync", [DEC, e, "--mode", "1"])
    check("an EDITED decode is not decoded over (JXL newer, marker intact)",
          md5(t) == before and "EDITED" in out, f"rc={rc}")


def multipage_and_recompressor_checks(A1, pool_jxl, scan):
    section("Multi-page scan + recompressor in place")
    m = B / "m"
    cp(scan, m / "scan.tif")
    rc, _ = run("mp_encode", [ENC, m, "--mode", "1", "--distance", "0", "--effort", "2",
                              "--workers", "8", "--no-preflight"])
    pages = sorted((m / "converted_jxl").glob("*.jxl"))
    check("multi-page scan split into page JXLs (lossless)", rc == 0 and len(pages) >= 2,
          str([p.name for p in pages]))
    md = B / "m_dec"
    for p in pages:
        cp(p, md / p.name)
    rc, _ = run("mp_decode", [DEC, md, "--mode", "1", "--workers", "4"])
    rt = list((md / "converted_tiff").glob("*.tif"))
    ok, detail = False, f"rc={rc} tiffs={len(rt)}"
    if rc == 0 and len(rt) == 1:
        with tifffile.TiffFile(scan) as t0, tifffile.TiffFile(rt[0]) as t1:
            p0 = [pg for pg in t0.pages if pg.shape[0] > 2000]
            p1 = [pg for pg in t1.pages if pg.shape[0] > 2000]
            ok = len(p0) == len(p1) and all(
                np.array_equal(x.asarray(), y.asarray()) for x, y in zip(p0, p1))
            detail = f"full-size pages {len(p0)} -> {len(p1)}"
    check("reconstructed TIFF: every full-size page (RGB + IR) bit-identical", ok, detail)
    # 2.31.1-dev9 (A-023/A-024, the owner's decision #18): each page comes
    # back with the fixed list of its IFD tags (a resolution without a unit
    # in inches).
    ok, detail = False, f"rc={rc} tiffs={len(rt)}"
    if rc == 0 and len(rt) == 1:
        fixed = (274, 282, 283, 286, 287, 296, 297, 318, 319)

        def _val(tag):
            v = tag.value
            if int(tag.dtype) in (5, 10):          # RATIONALs, by value
                v = tuple(v) if isinstance(v, (tuple, list)) else (v,)
                return tuple(round(v[i] / v[i + 1], 6) for i in range(0, len(v), 2))
            if isinstance(v, (tuple, list)):
                return tuple(int(x) for x in v)
            return int(v)

        diffs = []
        with tifffile.TiffFile(scan) as t0, tifffile.TiffFile(rt[0]) as t1:
            n = min(len(t0.pages), len(t1.pages))
            for i in range(n):
                a, b = t0.pages[i].tags, t1.pages[i].tags
                for code in fixed:
                    if code not in a:
                        continue
                    if code not in b or _val(a[code]) != _val(b[code]):
                        diffs.append((i, code, _val(a[code]),
                                      _val(b[code]) if code in b else None))
                if 282 in a and 296 not in a and (296 not in b or int(b[296].value) != 2):
                    diffs.append((i, 296, "absent", b[296].value if 296 in b else None))
            detail = f"{n} page(s) compared, differ={diffs[:3]}"
            ok = n == len(t0.pages) and not diffs
    check("reconstructed TIFF: each page keeps its IFD tags (resolution, unit, orientation, "
          "page number, chromaticities, position)", ok, detail)

    # v2.17.0: a film scan is never re-encoded lossy unless asked — the
    # default copies every page verbatim.
    g = B / "r_scan_guard"
    for p in pages:
        cp(p, g / p.name)
    before_g = {p.name: md5(p) for p in g.glob("*.jxl")}
    rc, out = run("rec_scan_guard", [REC, g, "--mode", "8", "--distance", "2", "--effort", "3",
                                     "--no-preflight", "--workers", "8", "--delete-confirm-off"])
    check("film scan: the recompressor copies every page verbatim (--on-scan copy)",
          rc == 0 and all(md5(g / n) == h for n, h in before_g.items())
          and "scan=copy" in out and not list(g.glob("*.tmp")), f"rc={rc}")

    # The rest re-encodes the scan on purpose (--on-scan convert): it is what
    # exercises in-place group replacement, the colours and the veto.
    ARGS = ["--mode", "8", "--distance", "2", "--effort", "3", "--on-unknown", "convert",
            "--on-regeneration", "convert", "--on-downgrade", "convert", "--no-preflight",
            "--workers", "8", "--delete-confirm-off", "--on-scan", "convert"]
    r = B / "r_inplace"
    for p in pages:
        cp(p, r / p.name)
    cp(pool_jxl / A1.with_suffix(".jxl").name, r / "single.jxl")
    before = {p.name: md5(p) for p in r.glob("*.jxl")}
    hist_before = {p.name: _count_history(p) for p in r.glob("*.jxl")}
    rc, _ = run("rec_inplace", [REC, r] + ARGS)
    changed = sorted(n for n in before if md5(r / n) != before[n])
    check("in place: a single file AND every page of a group replaced, no .tmp left",
          rc == 0 and len(changed) == len(before) and not list(r.glob("*.tmp")),
          f"rc={rc} changed={changed}")
    check("in place: jxlphoto-mpg markers kept on the replaced pages",
          all("jxlphoto-mpg" in exif(["-s3", "-XMP-dc:Relation", r / p.name]) for p in pages))
    lin = record_of(r / "single.jxl")
    check("in place: lineage records the second generation", "gen=2" in lin, lin[:120])
    # The single file goes straight through cjxl (its XMP carried, #531), the
    # scan pages through the 'skip' route (decoded, no carried XMP): both must
    # gain exactly ONE entry, the full one even from the '<uuid>_<stem>.tmp'.
    grown = {n: _count_history(r / n) - hist_before[n] for n in hist_before}
    check("in place: every re-encode has exactly one History entry more",
          all(v == 1 for v in grown.values()), str(grown))
    _last_history_entry(r / "single.jxl", "converted",
                        "jxl_recompressor: from image/jxl to image/jxl",
                        "in place: the recompressor's entry names both types")

    # R1 (2026-10-08 audit): the COLOURS, not only markers and lineage. The
    # scan's profile (a film scanner's: A2B tables, no B2A) has no native JXL
    # form, and before the fix this very in-place d=2 re-encode came back at
    # ~27 dB through the decoder (18 dB one generation later) while every
    # check above passed.
    rd = B / "r_inplace_dec"
    for p in pages:
        cp(r / p.name, rd / p.name)
    rc, _ = run("rec_inplace_decode", [DEC, rd, "--mode", "1", "--workers", "4"])
    rt = list((rd / "converted_tiff").glob("*.tif"))
    ok, detail = False, f"rc={rc} tiffs={len(rt)}"
    if rc == 0 and len(rt) == 1:
        with tifffile.TiffFile(scan) as t0, tifffile.TiffFile(rt[0]) as t1:
            a = [pg for pg in t0.pages if pg.shape[0] > 2000]
            b = [pg for pg in t1.pages if pg.shape[0] > 2000]
            if a and b and a[0].shape == b[0].shape:
                x, y = a[0].asarray(), b[0].asarray()
                sse = 0.0
                for i in range(0, x.shape[0], 256):      # row blocks: low memory
                    d = x[i:i + 256].astype(np.float64) - y[i:i + 256].astype(np.float64)
                    sse += float((d * d).sum())
                mse = sse / x.size
                psnr = float("inf") if mse == 0 else 10 * np.log10(65535.0 ** 2 / mse)
                ok = psnr >= 40.0
                detail = f"RGB page vs the original scan: {psnr:.1f} dB (d=2)"
            else:
                detail = "page shapes differ"
    check("in place: the re-encoded scan keeps its colours (decoder vs original)",
          ok, detail)

    r = B / "r_veto"
    for p in pages:
        cp(p, r / p.name)
    victim = r / pages[-1].name
    data = bytearray(victim.read_bytes())
    data[len(data) // 2:len(data) // 2 + 65536] = os.urandom(65536)   # codestream only
    victim.write_bytes(bytes(data))
    _DAMAGED_ON_PURPOSE.add(os.path.normcase(os.path.abspath(victim)))
    sib = {p.name: md5(p) for p in r.glob("*.jxl") if p != victim}
    rc, out = run("rec_veto", [REC, r] + ARGS)
    check("group veto: a page that fails leaves its siblings untouched, no .tmp",
          all(md5(r / n) == h for n, h in sib.items()) and not list(r.glob("*.tmp"))
          and "GROUP HELD" in out, f"rc={rc}")
    # Round 115: the damaged page is refused by its integrity record, before
    # any decode.
    check("group veto: the damaged page is named by its integrity record (round 115)",
          f"{victim.name} | its picture data does not match its integrity record" in out, f"rc={rc}")


def recompressor_foreign_check(A1, A3, pool_jxl):
    section("Recompressor (mode 1)")
    r = B / "r_foreign"
    cp(pool_jxl / A1.with_suffix(".jxl").name, r / "p.jxl")
    common = ["--distance", "2", "--effort", "3", "--on-unknown", "convert", "--no-preflight"]
    run("rec_first", [REC, r, "--mode", "1"] + common)
    outs = [p for p in r.rglob("*.jxl") if p.parent != r]
    if not outs:
        check("overwriting an output of ANOTHER origin is refused", False, "no output")
        return
    cp(pool_jxl / A3.with_suffix(".jxl").name, outs[0])
    same_time(pool_jxl / A1.with_suffix(".jxl").name, outs[0])
    touch(outs[0], -7200)
    touch(r / "p.jxl", 0)
    _before = md5(outs[0])
    rc, out = run("rec_foreign", [REC, r, "--mode", "1", "--sync"] + common)
    # 2026-10-08 audit (X1/R2): a warning used to be all this got, and the
    # archive of another photo was overwritten anyway. It is a refusal now:
    # exit 1, the existing output untouched.
    check("overwriting an output of ANOTHER origin is refused (archive untouched)",
          rc == 1 and "different origin" in out and md5(outs[0]) == _before,
          f"rc={rc}")


def overwrite_guard_checks(A1, A2):
    section("Renamed folders and the overwrite guard")
    sys.path.insert(0, str(REPO))
    import jxl_tiff_encoder as _enc

    def _src(path):
        return [t for t in relation(path) if t.startswith("jxlphoto-src:")]

    def _srcsum(path):
        return [t for t in relation(path) if t.startswith("jxlphoto-srcsum:")]

    def _pixels_md5(png):
        return hashlib.md5(raw_rgb16_bytes(png)).hexdigest()

    FAST8 = ["--mode", "8", "--distance", "1", "--effort", "3", "--no-preflight"]

    # (a) renamed folder + re-export: refused by default, overwritten with the
    # guard off (the record then names the new path).
    g = B / "og1" / "2024-05 Viagem"
    cp(A1, g / "a.tif")
    rc, _ = run("og1_encode", [ENC, B / "og1"] + FAST8)
    (B / "og1" / "2024-05 Viagem").rename(B / "og1" / "2024-05 Kyoto")
    g = B / "og1" / "2024-05 Kyoto"
    cp_again(A2, A1, g / "a.tif")             # re-exported, other pixels
    touch(g / "a.tif", 60)
    jxl = g / "a.jxl"
    rc, out = run("og1_refused", [ENC, B / "og1"] + FAST8 + ["--sync"])
    check("renamed + re-exported: refused by default, message points to the docs",
          rc == 1 and _enc.GUARD_DOC_URL in out and "--no-overwrite-guard" in out,
          f"rc={rc}")
    before = _src(jxl)
    rc, out = run("og1_guard_off", [ENC, B / "og1"] + FAST8 + ["--sync",
                                                               "--no-overwrite-guard"])
    check("guard off: re-encoded, the record names the new path",
          rc == 0 and "overwrite guard off" in out
          and _src(jxl) == [f"jxlphoto-src:{_enc._source_path_id(g / 'a.tif')}"]
          and _src(jxl) != before, f"rc={rc} src={_src(jxl)}")

    # (b) renamed folder + --restamp-moved: the record is rewritten, the pixels,
    # the file date and the History are untouched; a later re-export syncs.
    g = B / "og2" / "2024-05 Viagem"
    cp(A1, g / "a.tif")
    rc, _ = run("og2_encode", [ENC, B / "og2"] + FAST8)
    (B / "og2" / "2024-05 Viagem").rename(B / "og2" / "2024-05 Kyoto")
    g = B / "og2" / "2024-05 Kyoto"
    jxl = g / "a.jxl"
    png_before = B / "og2_before.png"
    djxl(jxl, png_before)
    md5_before = _pixels_md5(png_before)
    mtime_before = jxl.stat().st_mtime_ns
    hist_before = _count_history(jxl)
    src_before, srcsum_before = _src(jxl), _srcsum(jxl)

    rc, out = run("og2_restamp", [ENC, B / "og2"] + FAST8 + ["--restamp-moved"])
    png_after = B / "og2_after.png"
    djxl(jxl, png_after)
    check("restamp: record rewritten, pixels/date/History unchanged",
          rc == 0 and "RESTAMP |" in out
          and _src(jxl) == [f"jxlphoto-src:{_enc._source_path_id(g / 'a.tif')}"]
          and _src(jxl) != src_before
          and _srcsum(jxl) == srcsum_before
          and _pixels_md5(png_after) == md5_before
          and jxl.stat().st_mtime_ns == mtime_before
          and _count_history(jxl) == hist_before
          and not list(g.glob("*.tmp")), f"rc={rc}")

    cp_again(A2, A1, g / "a.tif")             # re-exported after the restamp
    touch(g / "a.tif", 60)
    rc, out = run("og2_sync", [ENC, B / "og2"] + FAST8 + ["--sync"])
    check("after restamp, a re-export syncs without a refusal",
          rc == 0 and "REFUSING" not in out, f"rc={rc}")

    # (c) round 130 (#1128): the first photo's TIFF went, another photo is
    # saved under its name: the JXL is its only copy. Newer, then older.
    g = B / "og3"
    cp(A1, g / "a.tif")
    FAST8 = ["--mode", "8", "--distance", "0.1", "--effort", "3", "--no-preflight"]
    rc, _ = run("og3_archive", [ENC, g] + FAST8 + ["--delete-source", "--delete-confirm-off"])
    ok = rc == 0 and not (g / "a.tif").exists()
    kept, seen = md5(g / "a.jxl"), []
    for when in (60, -9999):
        cp(A2, g / "a.tif")
        touch(g / "a.tif", when)
        rc, out = run(f"og3_other_{when}", [ENC, g] + FAST8 + [
            "--sync", "--delete-source", "--delete-skipped", "--delete-confirm-off"])
        seen.append((rc, "NOT ARCHIVED: 1" in out, (g / "a.tif").exists(),
                     md5(g / "a.jxl") == kept))
    check("another photo at the path of an archived and deleted one: refused, both files kept",
          ok and seen == [(1, True, True, True)] * 2, str(seen))


def copy_over_master_checks(A1):
    section("A copy made from a JXL never replaces it")
    import numpy as np
    import tifffile
    g = B / "copy" / "2024-05 Viagem"
    t, j = g / "a [1].tif", g / "a [1].jxl"
    FAST8 = ["--mode", "8", "--distance", "0", "--effort", "1", "--no-preflight"]
    cp(A1, t)
    touch(t, -9999)
    rc, _ = run("copy_archive", [ENC, g] + FAST8 + ["--delete-source", "--delete-confirm-off"])
    ok = rc == 0 and j.exists() and not t.exists()
    master, seen = md5(j), []
    # Round 128 (#1111): the smaller copy beside its master, then a plain sync.
    for name, flags in (("depth8", ["--depth", "8"]), ("none", ["--none"])):
        rc1, _ = run(f"copy_{name}_decode", [DEC, g, "--mode", "8"] + flags)
        touch(t, 30)
        rc2, out = run(f"copy_{name}_sync", [ENC, g] + FAST8 + ["--sync"])
        seen.append((name, rc1, rc2, md5(j) == master, t.exists()))
        ok = (ok and (rc1, rc2) == (0, 1) and md5(j) == master and t.exists()
              and "holds less than the JXL it would replace" in out)
        t.unlink()
    # The honest side: a full decode, retouched in a program that keeps the
    # XMP and the profile, goes back over it.
    rc1, _ = run("copy_full_decode", [DEC, g, "--mode", "8"])
    with tifffile.TiffFile(t) as tf:
        page = tf.pages[0]
        a, icc, xmp = page.asarray(), bytes(page.tags[34675].value), bytes(page.tags[700].value)
    a = a.copy()
    a[:200] //= 2
    tifffile.imwrite(t, a.astype(np.uint16), photometric="rgb", iccprofile=icc, metadata=None,
                     software="", extratags=[(700, 1, len(xmp), xmp, True)])
    touch(t, 30)
    rc2, out = run("copy_retouched_sync", [ENC, g] + FAST8 + ["--sync"])
    seen.append(("retouched", rc1, rc2, md5(j) == master, t.exists()))
    check("--depth 8 and --none decodes beside their master: refused (exit 1), the master "
          "unchanged; a 16-bit decode retouched replaces it",
          ok and (rc1, rc2) == (0, 0) and md5(j) != master and "REFUSING" not in out,
          f"(name, decode, sync, master the same, TIFF there): {seen}")


def memory_cap_checks(A1, pool_jxl):
    section("Worker memory cap")
    with tifffile.TiffFile(A1) as _t:
        _mp_expected = (f"{int(_t.pages[0].imagewidth) * int(_t.pages[0].imagelength) / 1e6:.0f}")
    e = B / "mem_enc"
    cp(A1, e / "a.tif")
    rc, out = run("mem_enc", [ENC, e, "--mode", "1", "--distance", "3",
                              "--effort", "7", "--workers", "512",
                              "--no-preflight"])
    check("encoder: --workers 512 at d=3 e=7 is reduced, output written",
          rc == 0 and "--workers 512 reduced to" in out
          and len(list((e / "converted_jxl").glob("*.jxl"))) == 1, f"rc={rc}")
    _m = re.search(r"Memory: ~[\d.]+ GB per worker \([a-z-]+ encode, (\d+) MP", out)
    check(f"encoder: the cap read the real image size ({_mp_expected} MP)",
          bool(_m) and _m.group(1) == _mp_expected,
          f"log={_m.group(1) if _m else 'none'} expected={_mp_expected}")
    r = B / "mem_rec"
    cp(pool_jxl / A1.with_suffix(".jxl").name, r / "p.jxl")
    rc, out = run("mem_rec", [REC, r, "--mode", "1", "--distance", "3",
                              "--effort", "7", "--workers", "512",
                              "--on-unknown", "convert", "--on-regeneration",
                              "convert", "--on-downgrade", "convert",
                              "--no-preflight"])
    outs = [p for p in r.rglob("*.jxl") if p.parent != r]
    check("recompressor: --workers 512 at d=3 e=7 is reduced, output decodes",
          rc == 0 and "--workers 512 reduced to" in out and len(outs) == 1
          and djxl(outs[0], B / "mem_rec.png").returncode == 0, f"rc={rc}")
    _m = re.search(r"Memory: ~[\d.]+ GB per cjxl \([a-z-]+ encode, (\d+) MP", out)
    check(f"recompressor: the cap read the real image size ({_mp_expected} MP)",
          bool(_m) and _m.group(1) == _mp_expected,
          f"log={_m.group(1) if _m else 'none'} expected={_mp_expected}")
    _s = re.search(r"workers (\d+), cjxl at a time (\d+)", out)
    check("recompressor: cjxl slots logged, never more than the workers",
          bool(_s) and 1 <= int(_s.group(2)) <= int(_s.group(1)) <= 512,
          f"log={_s.group(0) if _s else 'none'}")


def derivative_rederive_checks(A1, pool_jxl):
    section("Derivative re-derive on encode change")
    r = B / "rederive"
    cp(pool_jxl / A1.with_suffix(".jxl").name, r / "p.jxl")
    common = ["--mode", "1", "--output-icc", "sRGB", "--effort", "3", "--sync",
              "--no-preflight", "--on-unknown", "convert",
              "--on-regeneration", "convert", "--on-downgrade", "convert"]
    run("red_d2", [REC, r] + common + ["--distance", "2"])
    outs = [p for p in r.rglob("*.jxl") if p.parent != r]
    rel = exif(["-s3", "-XMP-dc:Relation", outs[0]]) if outs else ""
    check("recompressor: the derivative records its distance/effort",
          len(outs) == 1 and "jxlphoto-derived:sRGB/d2e3" in rel, rel[:160])
    if outs:
        h = history(outs[0])
        check("recompressor: the last History entry of the derivative says derived",
              bool(h) and h[-1].get("Action") == "derived"
              and _our_agent(h[-1].get("SoftwareAgent"), "to image/jxl"),
              f"{len(h)} entries, last agent: {h[-1].get('SoftwareAgent') if h else None!r}")
    master_origins = origins_of(r / "p.jxl")
    origins = origins_of(outs[0]) if outs else []
    check("recompressor: the derivative keeps the master's origin",
          origins == master_origins == ["jxlphoto-origin:tiff16"],
          f"master={master_origins} derivative={origins}")
    # One provenance pair, not the master's plus its own (2026-10-11 plan): a
    # decode used to keep the master's pair, naming the TIFF, next to its own.
    tp = B / "t_pairs"
    cp(r / "p.jxl", tp / "p.jxl")
    master_src = [t for t in relation(r / "p.jxl") if t.startswith("jxlphoto-src:")]
    rc, _ = run("tr_pairs", [TR, tp, "--mode", "1", "--force-convert",
                             "--format", "jpeg"])
    jpg = tp / "recovered_jpeg" / "p.jpg"
    jrel = relation(jpg) if jpg.exists() else []
    jsrc = [t for t in jrel if t.startswith("jxlphoto-src:")]
    jsrcsum = [t for t in jrel if t.startswith("jxlphoto-srcsum:")]
    check("transcoder decode of a master: one src/srcsum pair, its own",
          rc == 0 and len(jsrc) == 1 and len(jsrcsum) == 1
          and jsrc != master_src and origins_of(jpg) == ["jxlphoto-origin:tiff16"],
          f"master={master_src} jpeg={jsrc}")
    if len(outs) != 1:
        check("recompressor: a new distance re-derives on sync", False,
              "no derivative from the first run")
        check("recompressor: --no-rederive-on-encode-change keeps the derivative",
              False, "no derivative from the first run")
        return
    rc, out = run("red_d3", [REC, r] + common + ["--distance", "3"])
    rel = exif(["-s3", "-XMP-dc:Relation", outs[0]])
    check("recompressor: a new distance re-derives on sync",
          rc == 0 and "encode settings changed" in out and "/d3e3" in rel, rel[:160])
    after3 = outs[0].stat().st_mtime_ns
    rc, _ = run("red_d4_off", [REC, r] + common + ["--distance", "4",
                                                   "--no-rederive-on-encode-change"])
    rel = exif(["-s3", "-XMP-dc:Relation", outs[0]])
    check("recompressor: --no-rederive-on-encode-change keeps the derivative",
          rc == 0 and outs[0].stat().st_mtime_ns == after3 and "/d3e3" in rel, rel[:160])
    # Same distance, LOWER effort: the existing (smaller) file is kept. The
    # last --effort on the command line wins over the one in `common`.
    rc, out = run("red_e1_kept", [REC, r] + common + ["--distance", "3",
                                                      "--effort", "1"])
    rel = exif(["-s3", "-XMP-dc:Relation", outs[0]])
    check("recompressor: a lower effort at the same distance keeps the derivative",
          rc == 0 and outs[0].stat().st_mtime_ns == after3 and "/d3e3" in rel
          and "kept: already encoded at a higher effort" in out, rel[:160])
    rc, out = run("red_e5_up", [REC, r] + common + ["--distance", "3",
                                                    "--effort", "5"])
    rel = exif(["-s3", "-XMP-dc:Relation", outs[0]])
    check("recompressor: a higher effort at the same distance re-derives",
          rc == 0 and outs[0].stat().st_mtime_ns != after3 and "/d3e5" in rel
          and "encode settings changed" in out, rel[:160])


def _decoded16(jxl, tag):
    """A JXL's pixels as raw 16-bit RGB bytes, djxl's own decode (no colour
    management), or None."""
    png = B / f"{tag}.png"
    if djxl(jxl, png, "--bits_per_sample=16").returncode != 0 or not png.exists():
        return None
    data = raw_rgb16_bytes(png)
    png.unlink()
    return np.frombuffer(data, dtype="<u2") if data else None


def _colour_lines_of(jxl):
    """The colour description jxlinfo gives (read from an ASCII-named copy)."""
    r = _via_ascii(lambda s, o: ["jxlinfo", str(s)], jxl, B / "_jxlinfo.tmp")
    keys = ("Color space", "White point", "Primaries", "Transfer function",
            "Rendering intent", "bit", "ICC")
    text = r.stdout.decode("utf-8", errors="replace")
    return [ln.strip() for ln in text.splitlines() if any(k in ln for k in keys)]


def _fast_colour_compare(label, masters, workdir):
    """The recompressor's sRGB derivative of `masters` with the Python colour
    conversion (the default) and with ImageMagick (FAST_COLOR_CONVERSION off
    through a settings overlay): returns (python count, magick count of the
    default run, off-run python count, off-run magick count, pairs compared,
    worst pixel difference, bad pairs)."""
    args = ["--mode", "1", "--output-icc", "sRGB", "--distance", "0", "--effort", "1",
            "--workers", "4", "--on-unknown", "convert", "--on-regeneration", "convert",
            "--on-downgrade", "convert", "--no-preflight"]
    overlay = workdir / "overlay.json"
    overlay.parent.mkdir(parents=True, exist_ok=True)
    overlay.write_text(json.dumps({"jxl_recompressor": {"FAST_COLOR_CONVERSION": False}}),
                       encoding="utf-8")
    counts, outs = {}, {}
    for kind, env in (("on", None), ("off", {"JXLPHOTO_SETTINGS": str(overlay)})):
        d = workdir / kind
        for m in masters:
            cp(m, d / Path(m).name)
        rc, out = run(f"{label}_{kind}", [REC, d] + args, env=env)
        m = re.search(r"Colour conversion: (\d+) in Python, (\d+) with ImageMagick", out)
        counts[kind] = (rc, int(m.group(1)) if m else -1, int(m.group(2)) if m else -1)
        outs[kind] = {p.name: p for p in (d / "recompressed_jxl").glob("*.jxl")}
    bad, worst, pairs = [], 0, 0
    for name, a in sorted(outs["on"].items()):
        b = outs["off"].get(name)
        if b is None:
            bad.append(f"{name}: missing in the ImageMagick run")
            continue
        pa, pb = _decoded16(a, f"{label}_a"), _decoded16(b, f"{label}_b")
        if pa is None or pb is None or pa.size != pb.size:
            bad.append(f"{name}: pixels unreadable")
            continue
        diff = int(np.abs(pa.astype(np.int32) - pb.astype(np.int32)).max())
        worst = max(worst, diff)
        if diff > 1:
            bad.append(f"{name}: pixels {diff} apart")
        # Round 115: each file names its own codestream (jxlphoto-codesum),
        # one record each; the other tokens are the same.
        ra = [t for t in relation(a) if not t.startswith("jxlphoto-codesum:")]
        rb = [t for t in relation(b) if not t.startswith("jxlphoto-codesum:")]
        if ra != rb:
            bad.append(f"{name}: dc:Relation differs")
        if (len(relation(a)) - len(ra), len(relation(b)) - len(rb)) != (1, 1):
            bad.append(f"{name}: not one integrity record each")
        if _colour_lines_of(a) != _colour_lines_of(b):
            bad.append(f"{name}: jxlinfo colour lines differ")
        pairs += 1
    return counts, pairs, worst, bad


def fast_colour_checks(A1, A2, A3, pool_jxl, fixtures=None):
    section("Colour conversion in Python (FAST_COLOR_CONVERSION)")
    root = B / "fast_colour"
    masters = [pool_jxl / A.with_suffix(".jxl").name for A in (A1, A2, A3)]
    counts, pairs, worst, bad = _fast_colour_compare("fc_pool", masters, root / "pool")
    check("both runs exit 0", counts["on"][0] == 0 and counts["off"][0] == 0, str(counts))
    check("the default run converted the 3 masters in Python (no ImageMagick)",
          counts["on"][1:] == (3, 0), f"python/magick = {counts['on'][1:]}")
    check("with FAST_COLOR_CONVERSION off all 3 went through ImageMagick",
          counts["off"][1:] == (0, 3), f"python/magick = {counts['off'][1:]}")
    check("each pair: pixels within 1, same dc:Relation, same jxlinfo colour lines",
          pairs == 3 and not bad, f"{pairs} pairs, worst {worst}; {bad}")
    varied = (fixtures / "TIFF16_varied") if fixtures else None
    if varied is None or not varied.is_dir():
        print("\n(no TIFF16_varied/: varied fast-colour checks skipped)")
        return
    v = root / "varied_src"
    for s in sorted(varied.glob("*.tif"))[:10]:
        cp(s, v / s.name)
    rc, _ = run("fc_var_encode", [ENC, v, "--mode", "1", "--distance", "0.05", "--effort", "1",
                                  "--no-preflight"])
    jxls = sorted((v / "converted_jxl").glob("*.jxl"))
    check(f"{len(list(v.glob('*.tif')))} varied TIFFs encoded for the comparison",
          rc == 0 and len(jxls) == len(list(v.glob("*.tif"))), f"rc={rc} {len(jxls)} masters")
    counts, pairs, worst, bad = _fast_colour_compare("fc_var", jxls, root / "varied")
    check(f"varied masters: every pair within 1 ({counts['on'][1]} of {len(jxls)} through "
          f"Python, the rest kept ImageMagick)",
          counts["on"][0] == 0 and counts["off"][0] == 0 and pairs == len(jxls) and not bad
          and counts["on"][1] + counts["on"][2] == len(jxls) and counts["off"][1] == 0,
          f"on={counts['on']} off={counts['off']} pairs={pairs} worst={worst} {bad}")


def transcoder_checks(A1, A2):
    section("Transcoder (JPEG/PNG <-> JXL)")
    t = B / "t"
    t.mkdir(parents=True, exist_ok=True)
    _via_ascii(lambda s, o: ["magick", f"{A1}[0]", "-depth", "8", "-quality", "92", str(o)],
               None, t / "j.jpg").check_returncode()
    jpg_md5 = md5(t / "j.jpg")
    rc, _ = run("tr_d0_encode", [TR, t, t / "out", "--mode", "2", "--force-convert",
                                 "--distance", "0"])
    db = t / "out" / "checksums.md5"
    dbtxt = db.read_text(encoding="utf-8", errors="replace") if db.exists() else ""
    check("JPEG -> JXL --force-convert -d 0: run completes, checksums recorded",
          rc == 0 and (t / "out" / "j.jxl").exists() and jpg_md5 in dbtxt
          and "jxl-md5" in dbtxt, f"rc={rc}")
    origins = origins_of(t / "out" / "j.jxl")
    check("jbrd JXL (-d 0): no origin marker written (XMP would break recovery)",
          origins == [], str(origins))
    check("jbrd JXL (-d 0): no xmpMM:History entry written (same count as the JPEG)",
          _count_history(t / "out" / "j.jxl") == _count_history(t / "j.jpg"),
          f"jpeg {_count_history(t / 'j.jpg')} -> jxl {_count_history(t / 'out' / 'j.jxl')}")
    rd = B / "t_rec"
    cp(t / "out" / "j.jxl", rd / "j.jxl")
    rc, _ = run("tr_reconstruct", [TR, rd, rd / "out", "--mode", "2", "--decode",
                                   "--force-transcode"])
    recs = list((rd / "out").glob("*.jp*g"))
    check("JXL -> JPEG lossless recovery is bit-exact",
          rc == 0 and len(recs) == 1 and md5(recs[0]) == jpg_md5)
    rc, out = run("tr_delete_skipped", [TR, t, t / "out", "--mode", "2", "--force-convert",
                                        "--distance", "0", "--sync", "--delete-source",
                                        "--delete-skipped", "--delete-confirm-off"])
    check("re-run --delete-skipped: the JPEG is proven by its checksum and deleted",
          not (t / "j.jpg").exists() and "no checksum" not in out, f"rc={rc}")

    a = B / "t_auto"
    cp(rd / "out" / recs[0].name if recs else A1, a / "a.jpg")
    _via_ascii(lambda s, o: ["magick", f"{A2}[0]", "-resize", "25%", "-depth", "16", str(o)],
               None, a / "b.png").check_returncode()
    rc, _ = run("tr_auto", [TR, a, a / "out", "--mode", "2"])
    check("auto mode JPEG + PNG -> JXL completes",
          rc == 0 and (a / "out" / "a.jxl").exists() and (a / "out" / "b.jxl").exists(),
          f"rc={rc}")
    rc, _ = run("tr_png_lossy", [TR, a, a / "out_lossy", "--mode", "2", "--force-convert",
                                 "--distance", "1"])
    check("PNG/JPEG -> JXL --force-convert -d 1 completes",
          rc == 0 and (a / "out_lossy" / "b.jxl").exists(), f"rc={rc}")
    origins = origins_of(a / "out_lossy" / "a.jxl")
    check("JPEG --force-convert -d 1: origin recorded as jpeg",
          origins == ["jxlphoto-origin:jpeg"], str(origins))
    origins = origins_of(a / "out_lossy" / "b.jxl")
    check("16-bit PNG --force-convert -d 1: origin recorded as png16",
          origins == ["jxlphoto-origin:png16"], str(origins))

    # The guard counts the lossy origin as one generation (2026-10-11 plan).
    # Since 2.31.1-dev10 the transcoder's lossy JXL carries its own encode
    # record (gen=1, A-037): its FIRST lossy recompression already meets
    # --on-regeneration (before, with no record, only the second one did).
    g1 = B / "g1"
    cp(a / "out_lossy" / "a.jxl", g1 / "a.jxl")
    rc, out = run("regen_g1", [REC, g1, "--mode", "1", "--distance", "2", "--effort", "3",
                               "--no-preflight", "--no-keep-smaller",
                               "--on-unknown", "convert", "--on-regeneration", "skip"])
    check("a JPEG-origin file at gen=1 meets the regeneration guard",
          not (g1 / "recompressed_jxl" / "a.jxl").exists()
          and "before this toolkit" in out, f"rc={rc}")


WRAP = str(REPO / "jxl_photo.py")


def wrapper_checks(A1, A2):
    """The owner's real path: jxl_photo.py --run-preset over manifests, with
    copies of the four presets they run (SYNC PHOTOS, SRGB, MOBILE, OUTTAKES
    JPEG), on a library laid out like theirs inside the hostile folder. The
    config lives in a temporary USERPROFILE, never the owner's. Every preset
    runs twice (the second run must change nothing), then a re-export and a
    renamed event folder go through the chain again."""
    section("Wrapper presets over manifests (the owner's chain)")
    lib = B / "lib"
    ev = lib / "250118_吾妻山公園_菜の花 [FINAL]"
    tif = ev / "01_Z7" / "_EXPORT" / "TIFF16"
    a = cp(A1, tif / "DSC_0001 (2)_ProPhoto-g22_v1.tif")
    cp(A2, tif / "DSC_0002_ProPhoto-g22_v1.tif")
    cp(A2, ev / "01_Z7" / "_EXPORT" / "OLD_TIFFs" / "old_ProPhoto-g22_v1.tif")
    _via_ascii(lambda s, o: ["magick", f"{A1}[0]", "-resize", "25%", "-depth", "8",
                             "-quality", "90", str(o)],
               None, ev / "01_Z7" / "_OUTTAKES" / "DSC_0009 (1).jpg").check_returncode()

    home = B / "home [h] 1%"
    home.mkdir(parents=True, exist_ok=True)
    man = B / "manifests 設定"
    man.mkdir(parents=True, exist_ok=True)

    def _csv(name, header, row):
        p = man / name
        p.write_text("﻿" + header + "\n" + row + "\n", encoding="utf-8")
        return str(p)

    L = str(lib)
    base = {"last_input_dir": L, "last_output_mode": "99", "last_workers": 8,
            "last_staging": str(B / "staging [s]"), "last_effort": 3, "last_quality": 95,
            "last_use_ram": True, "last_overwrite_guard": False}
    presets = {
        "SYNC PHOTOS": {**base, "last_distance": 0.05, "last_origin_format": "tiff",
                        "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder",
                        "last_d50_patch": "auto", "last_encode_tag": "xmp",
                        "last_multipage_mode": "split", "last_thumbnail_mode": "exclude",
                        "last_advanced_options": {"overwrite": False, "sync": True},
                        "last_expert_flags": "--restamp-then-sync",
                        "last_manifest_path": _csv(
                            "sync.csv",
                            "Source,Destination,Mode,Direction,ExcludeFolders,ExportMarker,"
                            "ExportSubfolder,ExportJxlFolder",
                            f"{L},{L},6,tiff2jxl,OLD_TIFFs;OLD_PADDED,,,")},
        "SRGB": {**base, "last_distance": 0.5, "last_origin_format": "jxl",
                 "last_dest_format": "jxl", "last_conversion_type": "jxl_recompress",
                 "last_advanced_options": {"overwrite": False, "sync": True,
                                           "on_downgrade": "copy", "on_regeneration": "convert"},
                 "last_manifest_path": _csv(
                     "srgb.csv",
                     "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,"
                     "RenameTo,ExportMarker,ExportSubfolder,ExportJxlFolder",
                     f"{L},{L},7,jxl2jxl,sRGB,,,ProPhoto-g22,sRGB,,16B_JXL,sRGB")},
        "MOBILE": {**base, "last_distance": 1.0, "last_origin_format": "jxl",
                   "last_dest_format": "jxl", "last_conversion_type": "jxl_recompress",
                   "last_advanced_options": {"overwrite": False, "sync": True,
                                             "on_downgrade": "copy", "on_regeneration": "convert"},
                   "last_manifest_path": _csv(
                       "mobile.csv",
                       "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,"
                       "RenameTo,ExportMarker,ExportSubfolder,ExportJxlFolder",
                       f"{L},{L},7,jxl2jxl,sRGB,long:2048,screen,ProPhoto-g22,sRGB,,16B_JXL,"
                       f"JXL_mobile")},
        "OUTTAKES JPEG": {**base, "last_distance": 0.05, "last_origin_format": "jpeg",
                          "last_dest_format": "jxl", "last_conversion_type": "transcode_lossless",
                          "last_advanced_options": {"overwrite": False, "sync": True},
                          "last_manifest_path": _csv(
                              "outtakes.csv",
                              "Source,Destination,Mode,Direction,ExportMarker,ExportSubfolder",
                              f"{L},{L},6,jpeg2jxl,_OUTTAKES,")},
    }
    (home / ".jxl_tools_config.json").write_text(
        json.dumps({"presets": presets, "dependencies_checked": False}, ensure_ascii=False,
                   indent=1), encoding="utf-8")
    env = {"USERPROFILE": str(home), "HOME": str(home)}

    def preset(tag, name):
        t = time.time()
        r = subprocess.run([PY, WRAP, "--run-preset", name], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=7200, cwd=str(B),
                           env={**os.environ, **env,
                                "JXLPHOTO_LOG_DIR": str(B / "_script_logs")})
        out = (r.stdout or "") + (r.stderr or "")
        (LOGS / f"{tag}.log").write_text(f"$ --run-preset {name}\nrc={r.returncode}\n\n{out}",
                                         encoding="utf-8")
        print(f"   [{tag}] rc={r.returncode} {time.time() - t:.0f}s", flush=True)
        if "Traceback (most recent call last)" in out:
            check(f"{tag}: no Python traceback", False, f"see {LOGS / (tag + '.log')}")
        return r.returncode, out

    def snapshot():
        return {str(p.relative_to(lib)): p.stat().st_mtime_ns
                for p in lib.rglob("*") if p.is_file() and p.suffix.lower() == ".jxl"}

    names = ["SYNC PHOTOS", "SRGB", "MOBILE", "OUTTAKES JPEG"]
    rcs = {n: preset(f"wr1_{n.split()[0].lower()}", n)[0] for n in names}
    first = snapshot()
    want = {"16B_JXL": 2, "sRGB": 2, "JXL_mobile": 2, "JXL_jpeg": 1}
    got = {k: sum(1 for p in first if f"\\{k}\\" in "\\" + p) for k in want}
    check("presets: masters, sRGB, mobile and the outtake JPEG written (OLD_TIFFs excluded)",
          all(v == 0 for v in rcs.values()) and got == want
          and not any("OLD_TIFFs" in p and p.endswith(".jxl") and "old" in p for p in first),
          f"rc={rcs} got={got}")
    mob = [lib / p for p in first if "\\JXL_mobile\\" in "\\" + p]
    srgb_named = [p for p in first if "\\sRGB\\" in "\\" + p]
    check("derivatives renamed ProPhoto-g22 -> sRGB, mobile at 2048 px",
          srgb_named and all("_sRGB_" in p for p in srgb_named) and mob
          and all(max(int(x) for x in exif(["-s3", "-ImageWidth", "-ImageHeight", m]).split())
                  == 2048 for m in mob), str(srgb_named[:1]))

    runs = {n: preset(f"wr2_{n.split()[0].lower()}", n) for n in names}
    rcs = {n: rc for n, (rc, _out) in runs.items()}
    check("presets run again: nothing rewritten, every run exits 0",
          snapshot() == first and all(v == 0 for v in rcs.values()), f"rc={rcs}")
    # SRGB and MOBILE are recompressor derivatives of up-to-date masters: the
    # sync sets every file aside before reading its encode record or jbrd box.
    check("presets run again: the recompressor plans nothing that is up to date",
          all("2 file(s) already up to date at the destination" in runs[n][1]
              and "Planning " not in runs[n][1] for n in ("SRGB", "MOBILE")),
          " | ".join(f"{n}: " + next((l.strip() for l in runs[n][1].splitlines()
                                      if "up to date at the destination" in l
                                      or "Planning " in l), "no planning line")
                     for n in ("SRGB", "MOBILE")))

    # A re-export of one photo: its master and both derivatives follow, the
    # other photo's files stay as they are.
    cp_again(A2, A1, a)
    touch(a, 0)          # now: newer than its master, never in the future
    for n in names[:3]:
        preset(f"wr3_{n.split()[0].lower()}", n)
    after = snapshot()
    changed = sorted(p for p in first if after.get(p) != first[p])
    check("a re-exported TIFF: its master, sRGB and mobile files are redone, nothing else",
          len(changed) == 3 and all("DSC_0001 (2)" in p for p in changed), str(changed))

    # The event folder renamed (the owner renames in Capture One): with the
    # presets' guard off and --restamp-then-sync, nothing is re-encoded.
    renamed = lib / "250118_吾妻山公園_菜の花 Canola [FINAL]"
    ev.rename(renamed)
    base_snap = snapshot()
    rcs = {n: preset(f"wr4_{n.split()[0].lower()}", n)[0] for n in names}
    after = snapshot()
    check("renamed event folder: no master or derivative re-encoded, every run exits 0",
          after == base_snap and all(v == 0 for v in rcs.values()), f"rc={rcs}")


def _kill_when(tag, args, ready, timeout=600):
    """Start a script, kill its whole process tree (cjxl/djxl/exiftool too,
    as a power cut or the wrapper's watchdog would) once `ready()` is true."""
    t = time.time()
    p = subprocess.Popen([PY] + [str(a) for a in args], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(B),
                         env={**os.environ, "JXLPHOTO_LOG_DIR": str(B / "_script_logs")})
    while p.poll() is None and time.time() - t < timeout and not ready():
        time.sleep(0.2)
    killed = p.poll() is None
    if killed:
        # By handles, never by numbers (taskkill /T): Windows gives those again.
        sys.path.insert(0, str(REPO))
        try:
            import jxl_photo_common
            jxl_photo_common._end_process_tree(p)
        except OSError:
            pass
        finally:
            sys.path.remove(str(REPO))
        p.kill()
    p.wait()
    print(f"   [{tag}] killed={killed} after {time.time() - t:.1f}s", flush=True)
    return killed


def _decodes(p):
    return djxl(p, B / "_probe.png").returncode == 0


def interrupt_checks(A1, A2, A3):
    """Runs killed mid-write (whole process tree), then run again: no final
    file is ever truncated, no source is deleted without a verified output,
    and the next run finishes the job."""
    section("Interrupted runs (process tree killed mid-write)")
    srcs = [A1, A2, A3]

    # Encoder, mode 8 + --delete-source: killed once the first master landed.
    e = B / "k_enc 中断 [k]"
    tifs = [cp(srcs[i % 3], e / f"p{i} ({i}).tif") for i in range(6)]
    ARGS = [ENC, e, "--mode", "8", "--distance", "0.05", "--effort", "7", "--workers", "2",
            "--no-preflight", "--delete-source", "--delete-confirm-off"]
    killed = _kill_when("k_enc", ARGS, lambda: len(list(e.glob("*.jxl"))) >= 1)
    finals = list(e.glob("*.jxl"))
    lost = [t.name for t in tifs if not t.exists() and not t.with_suffix(".jxl").exists()]
    bad = [j.name for j in finals if not _decodes(j)]
    check("encoder killed mid-run: every final .jxl decodes, no TIFF gone without its JXL",
          killed and not bad and not lost, f"finals={len(finals)} bad={bad} lost={lost}")
    # Masters finished before the kill are skipped by the sync; their TIFFs go
    # only with --delete-skipped, on the strength of their provenance.
    # The killed run's temps are aged first: a temp younger than an hour is
    # left by the next run on purpose (A-097, 2.31.1-dev11).
    age_leftover_temps(e)
    rc, _ = run("k_enc_again", ARGS + ["--delete-skipped"])
    left_tif = [t.name for t in tifs if t.exists()]
    tmps = [p.name for p in e.iterdir() if p.suffix == ".tmp"]
    check("encoder re-run (--delete-skipped): all six archived, sources deleted, no .tmp",
          rc == 0 and len(list(e.glob("*.jxl"))) == 6 and not left_tif and not tmps,
          f"rc={rc} tifs_left={left_tif} tmps={tmps}")

    # Recompressor in place (mode 8): killed after the first replacement.
    r = B / "k_rec 中断 [r]"
    for j in sorted(e.glob("*.jxl")):
        cp(j, r / j.name)
    before = {p.name: md5(p) for p in r.glob("*.jxl")}
    RARGS = [REC, r, "--mode", "8", "--distance", "1", "--effort", "7", "--workers", "2",
             "--on-unknown", "convert", "--on-regeneration", "convert", "--on-downgrade",
             "convert", "--no-preflight", "--delete-confirm-off", "--no-keep-smaller"]
    killed = _kill_when("k_rec", RARGS,
                        lambda: any(md5(r / n) != h for n, h in before.items()
                                    if (r / n).exists()))
    present = {p.name for p in r.glob("*.jxl")}
    bad = [n for n in present if not _decodes(r / n)]
    check("recompressor killed in place: every file still there and decodable",
          killed and present == set(before) and not bad, f"bad={bad} missing="
          f"{sorted(set(before) - present)}")
    age_leftover_temps(r)           # as above (A-097)
    rc, out = run("k_rec_again", RARGS)
    tmps = [p.name for p in r.iterdir() if p.suffix == ".tmp"]
    check("recompressor re-run: finishes, no .tmp left behind",
          rc == 0 and not tmps and all(_decodes(p) for p in r.glob("*.jxl")),
          f"rc={rc} tmps={tmps}")

    # Transcoder mode 8 + --delete-source on JPEGs: killed after the first JXL.
    t = B / "k_tr 中断 [t]"
    for i, s in enumerate(srcs * 3):
        _via_ascii(lambda _s, o, s=s: ["magick", f"{s}[0]", "-depth", "8", "-quality", "95",
                                       str(o)], None, t / f"j{i} ({i}).jpg").check_returncode()
    jmd5 = {p.stem: md5(p) for p in t.glob("*.jpg")}
    TARGS = [TR, t, "--mode", "8", "--delete-source", "--delete-confirm-off", "--workers", "2"]
    killed = _kill_when("k_tr", TARGS, lambda: len(list(t.glob("*.jxl"))) >= 1)
    lost = [s for s in jmd5 if not (t / f"{s}.jpg").exists() and not (t / f"{s}.jxl").exists()]
    check("transcoder killed mid-run: no JPEG gone without its JXL",
          not lost, f"killed={killed} lost={lost}")
    rc, _ = run("k_tr_again", TARGS + ["--delete-skipped"])
    rd = B / "k_tr_rec"
    for p in t.glob("*.jxl"):
        cp(p, rd / p.name)
    run("k_tr_reconstruct", [TR, rd, "--mode", "1", "--decode", "--force-transcode"])
    recs = {p.stem: md5(p) for p in rd.rglob("*.jpg")}
    check("transcoder re-run (--delete-skipped): every JPEG archived, bit-exact, deleted",
          rc == 0 and recs == jmd5 and not list(t.glob("*.jpg")),
          f"rc={rc} {len(recs)}/{len(jmd5)}")


def interaction_checks(A1, A2):
    """Features added after the 2026-10-08 audit, combined, each run fed its
    own output: the restamp with an edited photo, the guard switched off
    between runs, a master decoded and re-encoded (origin, lineage, History,
    provenance), and the regeneration guard on that second generation."""
    section("Feature interactions (runs fed their own output)")
    FAST8 = ["--mode", "8", "--distance", "1", "--effort", "3", "--no-preflight"]

    # (a) Folder renamed, then ONE of its two photos re-exported with other
    # pixels. --restamp-then-sync must restamp the untouched master without
    # re-encoding it and refuse the edited one (guard on); with the guard
    # off the edited one is re-encoded and the untouched one still kept.
    root = B / "ix_restamp"
    g = root / "2024-05 Viagem"
    cp(A1, g / "keep.tif")
    cp(A1, g / "edit.tif")
    run("ix_encode", [ENC, root] + FAST8)
    g.rename(root / "2024-05 京都 [Kyoto]")
    g = root / "2024-05 京都 [Kyoto]"
    keep, edit = g / "keep.jxl", g / "edit.jxl"
    k_mtime, k_hist = keep.stat().st_mtime_ns, _count_history(keep)
    cp_again(A2, A1, g / "edit.tif")
    touch(g / "edit.tif", 60)
    e_md5 = md5(edit)
    rc, out = run("ix_restamp_sync", [ENC, root] + FAST8 + ["--restamp-then-sync"])
    check("restamp-then-sync: untouched master restamped, not re-encoded",
          keep.stat().st_mtime_ns == k_mtime and _count_history(keep) == k_hist
          and "RESTAMP |" in out, f"rc={rc}")
    check("restamp-then-sync: the re-exported photo is refused (guard on), master kept",
          md5(edit) == e_md5 and rc != 0, f"rc={rc}")
    rc, out = run("ix_restamp_sync_again", [ENC, root] + FAST8 + ["--restamp-then-sync"])
    check("restamp-then-sync run again: nothing restamped twice",
          keep.stat().st_mtime_ns == k_mtime and "RESTAMP |" not in out, f"rc={rc}")
    rc, out = run("ix_guard_off", [ENC, root] + FAST8 + ["--restamp-then-sync",
                                                         "--no-overwrite-guard"])
    check("guard off: the re-exported photo is re-encoded, the untouched one kept",
          rc == 0 and md5(edit) != e_md5 and keep.stat().st_mtime_ns == k_mtime
          and _count_history(edit) == k_hist, f"rc={rc}")
    rc, _ = run("ix_restamp_delete", [ENC, root] + FAST8 + ["--restamp-then-sync",
                                                            "--delete-source",
                                                            "--delete-confirm-off"])
    check("restamp-then-sync with --delete-source is refused, nothing deleted",
          rc == 2 and (g / "keep.tif").exists() and (g / "edit.tif").exists(), f"rc={rc}")

    # (b) master -> decode -> re-encode: a second lossy generation.
    m = B / "ix_gen"
    cp(A1, m / "p.tif")
    run("ix_gen1", [ENC, m, "--mode", "1"] + FAST8[2:])
    j1 = m / "converted_jxl" / "p.jxl"
    d = B / "ix_gen_dec"
    if j1.exists():
        cp(j1, d / "p.jxl")
    run("ix_gen_decode", [DEC, d, "--mode", "1"])
    t2 = d / "converted_tiff" / "p.tif"
    e2 = B / "ix_gen2"
    if t2.exists():
        cp(t2, e2 / "p.tif")
    rc, _ = run("ix_gen2", [ENC, e2, "--mode", "1"] + FAST8[2:])
    j2 = e2 / "converted_jxl" / "p.jxl"
    desc = record_of(j2) if j2.exists() else ""
    src2 = [x for x in relation(j2) if x.startswith("jxlphoto-src:")] if j2.exists() else []
    src1 = [x for x in relation(j1) if x.startswith("jxlphoto-src:")] if j1.exists() else []
    check("re-encoded decode: gen=2 lineage with both encode entries",
          rc == 0 and "gen=2" in desc and desc.count("cjxl d=") == 2, desc[:120])
    check("re-encoded decode: origin still tiff16, one src pair naming the decoded TIFF",
          j2.exists() and origins_of(j2) == ["jxlphoto-origin:tiff16"]
          and len(src2) == 1 and src2 != src1, f"{origins_of(j2) if j2.exists() else []}")
    check("re-encoded decode: History = master 1 + decode 1 + encode 1",
          j2.exists() and _count_history(j2) == 3,
          f"{_count_history(j2) if j2.exists() else 'no output'} entries")
    g2 = B / "ix_gen_rec"
    if j2.exists():
        cp(j2, g2 / "p.jxl")
    rc, out = run("ix_gen_regen", [REC, g2, "--mode", "1", "--distance", "2", "--effort", "3",
                                   "--no-preflight", "--on-regeneration", "skip"])
    check("recompressor: a gen=2 master meets the regeneration guard (skipped)",
          not list((g2).rglob("recompressed_jxl/*.jxl")) and rc == 0, f"rc={rc}")


def _iim_block(path, code=33723):
    """The raw bytes of page 0's IPTC block (TIFF tag 33723) — or of another
    tag carried the same way (34377, the Photoshop resources) — or None."""
    with tifffile.TiffFile(path) as t:
        tg = t.pages[0].tags.get(code)
        if tg is None:
            return None
        t.filehandle.seek(tg.valueoffset)
        return t.filehandle.read(int(tg.valuebytecount))


def _iim_round_trip(pairs, code=33723, limit=4096):
    """(how many sources carry an IPTC block, the names whose decoded TIFF does
    not hold the same bytes) for (source TIFF, decoded TIFF) pairs. A block
    over `limit` is not carried and is not counted."""
    have, bad = 0, []
    for s, t in pairs:
        a = _iim_block(s, code)
        if a is None or len(a) > limit or not Path(t).exists():
            continue
        have += 1
        if _iim_block(t, code) != a:
            bad.append(Path(s).name)
    return have, bad


def varied_checks(varied):
    """Every TIFF in <fixtures>/TIFF16_varied (cameras, phones, a film
    scanner, ICC v2/v4, ISO 64-8000, portrait, odd sizes, smooth to noisy)
    through encode -> decode: ICC back byte for byte, colours close to the
    master, and the camera EXIF carried to the JXL and back to the TIFF."""
    section("Varied exports (TIFF16_varied)")
    srcs = sorted(varied.glob("*.tif"))
    v = B / "varied"
    for s in srcs:
        cp(s, v / s.name)
    rc, _ = run("var_encode", [ENC, v, "--mode", "1", "--distance", "0.1", "--effort", "3",
                               "--no-preflight"])
    jxls = sorted((v / "converted_jxl").glob("*.jxl"))
    check(f"all {len(srcs)} varied TIFFs encoded", rc == 0 and len(jxls) == len(srcs),
          f"rc={rc} {len(jxls)}/{len(srcs)}")
    vd = B / "varied_dec"
    for j in jxls:
        cp(j, vd / j.name)
    rc, _ = run("var_decode", [DEC, vd, "--mode", "1"])
    tags = ["-Make", "-Model", "-DateTimeOriginal", "-ISO", "-LensModel"]

    def _exif_rows(files):
        try:
            rows = json.loads(exif(["-j"] + tags + list(files)))
        except Exception:
            return {}
        return {Path(r["SourceFile"]).stem: {t[1:]: r.get(t[1:]) for t in tags} for r in rows}

    e_src = _exif_rows(v / s.name for s in srcs)
    e_jxl = _exif_rows(jxls)
    e_tif = _exif_rows(sorted((vd / "converted_tiff").glob("*.tif")))
    bad_icc, bad_exif, worst = [], [], (999.0, "")
    ratios = []
    for s in srcs:
        t = vd / "converted_tiff" / s.name
        j = v / "converted_jxl" / s.with_suffix(".jxl").name
        if not t.exists() or not j.exists():
            bad_icc.append(s.name + " (missing)")
            continue
        ratios.append(j.stat().st_size / s.stat().st_size)
        with tifffile.TiffFile(s) as t0, tifffile.TiffFile(t) as t1:
            i0, i1 = t0.pages[0].tags.get(34675), t1.pages[0].tags.get(34675)
            if i0 is None or i1 is None or i0.value != i1.value:
                bad_icc.append(s.name)
            x, y = t0.pages[0].asarray(), t1.pages[0].asarray()
        if x.shape != y.shape:
            bad_icc.append(s.name + " (shape)")
            continue
        sse = 0.0
        for i in range(0, x.shape[0], 256):
            d = x[i:i + 256].astype(np.float64) - y[i:i + 256].astype(np.float64)
            sse += float((d * d).sum())
        mse = sse / x.size
        psnr = float("inf") if mse == 0 else 10 * np.log10(65535.0 ** 2 / mse)
        worst = min(worst, (psnr, s.name))
        st = s.stem
        if not (e_src.get(st) == e_jxl.get(st) == e_tif.get(st)):
            bad_exif.append(st)
    check("varied: decode restores every original ICC byte for byte",
          rc == 0 and not bad_icc, f"rc={rc} bad={bad_icc[:4]}")
    check("varied: every decode within 40 dB of its master (d=0.1)", worst[0] >= 40.0,
          f"worst {worst[0]:.1f} dB ({worst[1]})")
    check("varied: Make/Model/date/ISO/lens carried to the JXL and back",
          not bad_exif and len(e_src) == len(srcs), f"differ={bad_exif[:4]}")
    # v2.27.0 (#640): the IPTC block of every export that has one (Capture One
    # writes it) comes back byte for byte.
    n_iim, bad_iim = _iim_round_trip((s, vd / "converted_tiff" / s.name) for s in srcs)
    if n_iim:
        check("varied: every IPTC block (tag 33723) comes back byte for byte (#640)",
              not bad_iim, f"{n_iim} with a block, bad={bad_iim[:4]}")
    # 2.31.1-dev9 (A-026, the owner's decision #17): a Capture One export's
    # thumbnail page, which the encoder leaves out, comes back rebuilt — the
    # same number of pages, the same size and role.
    n_c1, bad_c1 = 0, []
    for s in srcs:
        t = vd / "converted_tiff" / s.name
        with tifffile.TiffFile(s) as t0:
            sw = t0.pages[0].tags.get(305)
            if len(t0.pages) < 2 or sw is None or "Capture One" not in str(sw.value):
                continue
            want = [(pg.shape, int(pg.subfiletype or 0)) for pg in t0.pages]
        n_c1 += 1
        if not t.exists():
            bad_c1.append(s.name + " (missing)")
            continue
        with tifffile.TiffFile(t) as t1:
            got = [(pg.shape, int(pg.subfiletype or 0)) for pg in t1.pages]
        if got != want:
            bad_c1.append(f"{s.name}: {want} -> {got}")
    if n_c1:
        check("varied: a Capture One export comes back with as many pages (thumbnail rebuilt)",
              not bad_c1, f"{n_c1} with a thumbnail page, bad={bad_c1[:2]}")

    # v2.19.0: the ICC copy is ONE jxlphoto-iccprofile token holding the
    # source's profile byte for byte; CreatorTool keeps only the program
    # name, and the decoded TIFF carries neither.
    def _icc_rows(files):
        try:
            rows = json.loads(exif(["-j", "-XMP-xmp:CreatorTool", "-XMP-dc:Relation"]
                                   + list(files)))
        except Exception:
            return {}
        out = {}
        for r in rows:
            rel = r.get("Relation")
            rel = [] if rel is None else (rel if isinstance(rel, list) else [rel])
            out[Path(r["SourceFile"]).stem] = (
                str(r.get("CreatorTool") or ""),
                [str(t) for t in rel if str(t).startswith("jxlphoto-iccprofile:")])
        return out

    m_jxl = _icc_rows(jxls)
    m_tif = _icc_rows(sorted((vd / "converted_tiff").glob("*.tif")))
    bad_tok, bad_ct = [], []
    for s in srcs:
        with tifffile.TiffFile(s) as t0:
            i0 = t0.pages[0].tags.get(34675)
        ct, toks = m_jxl.get(s.stem, ("", []))
        want = [] if i0 is None else [bytes(i0.value)]
        if [base64.b64decode(t.split(":", 1)[1]) for t in toks] != want:
            bad_tok.append(s.name)
        tct, ttoks = m_tif.get(s.stem, ("", ["missing"]))
        if "ICC:" in ct or "ICC:" in tct or ttoks:
            bad_ct.append(s.name)
    check("varied: each master carries its ICC as one jxlphoto-iccprofile token",
          len(m_jxl) == len(srcs) and not bad_tok, f"bad={bad_tok[:4]}")
    check("varied: no ICC copy in CreatorTool (JXL, TIFF) nor left in the TIFF",
          len(m_tif) == len(srcs) and not bad_ct, f"bad={bad_ct[:4]}")

    # #561: the Exif box before the XMP box, or IrfanView shows no EXIF.
    def _meta_order(p):
        data, pos, kinds = p.read_bytes(), 0, []
        while pos + 8 <= len(data):
            size, typ = struct.unpack(">I4s", data[pos:pos + 8])
            if size == 1:
                size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            elif size == 0:
                size = len(data) - pos
            if size < 8:
                break
            if typ == b"brob":
                typ = data[pos + 8:pos + 12]
            if typ in (b"Exif", b"xml "):
                kinds.append(typ)
            pos += size
        return kinds

    bad_order = [j.name for j in jxls
                 if b"Exif" in (o := _meta_order(j)) and b"xml " in o
                 and o.index(b"Exif") > o.index(b"xml ")]
    check("varied: every master has its Exif box before the XMP (IrfanView)",
          jxls and not bad_order, f"bad={bad_order[:4]}")
    if ratios:
        check("varied: size ratio JXL/TIFF at d=0.1 (information)", True,
              f"{min(ratios):.1%}-{max(ratios):.1%}")


# Round 123 (the checker's N-4): the encoder run as a program with its tag
# box limit lowered (PRIVATE_TAG_BOX_MAX_BYTES is not in the overlay): the
# module loaded as the program loads it, the setting changed, then main().
_LOW_BOX_LIMIT_LAUNCHER = r"""
import importlib.util, sys
from pathlib import Path
scripts, limit = sys.argv[1], int(sys.argv[2])
sys.path.insert(0, scripts)
spec = importlib.util.spec_from_file_location("jxl_tiff_encoder",
                                              str(Path(scripts) / "jxl_tiff_encoder.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["jxl_tiff_encoder"] = m
spec.loader.exec_module(m)
m.PRIVATE_TAG_BOX_MAX_BYTES = limit
sys.argv = ["jxl_tiff_encoder.py"] + sys.argv[3:]
m.main()
"""


def _photoshop_over_limit_check():
    """#643/#987, the branch "over the limit": a planted TIFF whose Photoshop
    block (with saved paths) is larger than a lowered PRIVATE_TAG_BOX_MAX_BYTES
    -- its JXL carries the block neither as a token nor in a tag box, the run
    says it (WARNING, the file named), and a deleting run keeps the TIFF."""
    import struct as _st
    d = B / "ps_over_limit"
    d.mkdir(parents=True, exist_ok=True)
    name = "ps over [limit] (1).tif"

    def _res(rid, data):
        return (b"8BIM" + _st.pack(">H", rid) + b"\x00\x00" + _st.pack(">I", len(data))
                + data + (b"\x00" if len(data) % 2 else b""))
    block = _res(0x07D0, bytes(range(256)) * 24) + _res(0x0425, bytes(16))
    px = (np.arange(48 * 64 * 3, dtype=np.uint32) % 65536).astype(np.uint16).reshape(48, 64, 3)
    tifffile.imwrite(str(d / name), px, photometric="rgb", metadata=None,
                     extratags=[(34377, 1, len(block), block, True)])
    launcher = B / "low_box_limit.py"
    launcher.write_text(_LOW_BOX_LIMIT_LAUNCHER, encoding="utf-8")
    rc, out = run("scan_ps_over_limit", [launcher, REPO, len(block) - 1, d, "--mode", "1",
                                         "--distance", "0", "--effort", "2",
                                         "--no-preflight", "--delete-source",
                                         "--delete-confirm-off"])
    jxl = d / "converted_jxl" / "ps over [limit] (1).jxl"
    flat = " ".join(out.split())
    sys.path.insert(0, str(REPO))
    import jxl_photo_common as _c
    try:
        boxed = _c._tagbox_read(jxl) if jxl.exists() else "no JXL"
    except Exception as e:      # an unreadable box is not "no box"
        boxed = f"unreadable: {e}"
    tokens = [r for r in relation(jxl) if r.startswith("jxlphoto-tifftag:34377:")] \
        if jxl.exists() else []
    check("scans: a Photoshop block over the tag box's limit is left out of the JXL, said "
          "by name, and its TIFF kept (planted, #643, #987)",
          rc == 0 and jxl.exists() and boxed is None and not tokens
          and "saved paths" in flat and name in flat and (d / name).exists(),
          f"rc={rc} box={boxed!r} tokens={len(tokens)} TIFF kept={(d / name).exists()}")


def scan_checks(scans):
    """Every TIFF in <fixtures>/TIFF_scans_varied (8/16-bit gray and RGB,
    LZW/Deflate/none, no ICC, scanner and EPSON gamma-1.8 profiles, linear
    scans, RGB+IR and alpha as a 4th sample, 84 MP) through the encoder and
    decoder: lossless must come back bit for bit with the same ICC (or none),
    lossy must keep its colours."""
    section("Varied scans (TIFF_scans_varied)")
    srcs = sorted(p for p in scans.iterdir() if p.suffix.lower() in (".tif", ".tiff"))

    def _page0(p):
        with tifffile.TiffFile(p) as t:
            pg = t.pages[0]
            icc = pg.tags[34675].value if 34675 in pg.tags else None
            return pg.asarray(), icc

    for label, dist in (("lossless", "0"), ("lossy d=1", "1")):
        tag = "0" if dist == "0" else "1"
        e = B / f"scan_d{tag}"
        for s in srcs:
            cp(s, e / s.name)
        # --scan-distance same: these checks are about the CODEC path at this
        # distance; since v2.17.0 a scan defaults to lossless (checked below).
        rc, out = run(f"scan_enc_d{tag}", [ENC, e, "--mode", "1", "--distance", dist,
                                          "--effort", "2", "--no-preflight",
                                          "--scan-distance", "same"])
        jx = {p.stem: p for p in (e / "converted_jxl").glob("*.jxl")}
        missing = [s.name for s in srcs if s.stem not in jx]
        check(f"scans {label}: every scan encoded", rc == 0 and not missing,
              f"rc={rc} missing={missing[:4]}")
        dd = B / f"scan_d{tag}_dec"
        for p in jx.values():
            cp(p, dd / p.name)
        # preserve_original: the default (preserve_thumbnails) writes real
        # pages at 16 bits by design, and this check wants the 8-bit scans
        # back as 8-bit.
        rc, _ = run(f"scan_dec_d{tag}", [DEC, dd, "--mode", "1",
                                         "--depth-policy", "preserve_original"])
        bad, psnrs, shifts = [], [], []
        for s in srcs:
            t = dd / "converted_tiff" / (s.stem + ".tif")
            if not t.exists():
                if s.stem in jx:
                    bad.append(f"{s.stem}: no decode")
                continue
            a, icc_a = _page0(s)
            b, icc_b = _page0(t)
            if icc_a != icc_b:
                bad.append(f"{s.stem}: ICC {'lost' if icc_a else 'added'}"
                           if (icc_a is None) != (icc_b is None) else f"{s.stem}: ICC changed")
            if a.shape != b.shape or a.dtype != b.dtype:
                bad.append(f"{s.stem}: {a.shape}/{a.dtype} -> {b.shape}/{b.dtype}")
                continue
            if dist == "0":
                if not np.array_equal(a, b):
                    bad.append(f"{s.stem}: pixels differ")
                continue
            peak = 255.0 if a.dtype == np.uint8 else 65535.0
            sse = 0.0
            for i in range(0, a.shape[0], 256):
                d = a[i:i + 256].astype(np.float64) - b[i:i + 256].astype(np.float64)
                sse += float((d * d).sum())
            mse = sse / a.size
            psnr = float("inf") if mse == 0 else 10 * np.log10(peak ** 2 / mse)
            psnrs.append((psnr, s.stem))
            # Codec error is noise and averages out; a wrong profile moves
            # the whole image.
            ax = tuple(range(a.ndim - 1)) if a.ndim == 3 else None
            shift = np.abs(a.mean(axis=ax, dtype=np.float64)
                           - b.mean(axis=ax, dtype=np.float64)).max() / peak
            shifts.append((float(shift), s.stem))
        if dist == "0":
            check("scans lossless: bit-exact round trip, same shape/depth/ICC",
                  rc == 0 and not bad, f"rc={rc} {bad[:5]}")
            n_iim, bad_iim = _iim_round_trip(
                (s, dd / "converted_tiff" / (s.stem + ".tif")) for s in srcs)
            if n_iim:
                check("scans: every IPTC block (tag 33723) comes back byte for byte (#640)",
                      not bad_iim, f"{n_iim} with a block, bad={bad_iim[:4]}")
            # #643, round 123 (U-17): the Photoshop image resources (tag
            # 34377) come back byte for byte -- as a marker up to 4 KB, in the
            # tag box above it, up to the encoder's PRIVATE_TAG_BOX_MAX_BYTES;
            # a block over that is left out and said.
            sys.path.insert(0, str(REPO))
            import jxl_tiff_encoder as _enc
            box_max = _enc.PRIVATE_TAG_BOX_MAX_BYTES
            n_ps, bad_ps = _iim_round_trip(
                ((s, dd / "converted_tiff" / (s.stem + ".tif")) for s in srcs), code=34377,
                limit=box_max)
            sizes = [len(_iim_block(s, 34377) or b"") for s in srcs]
            boxed = sum(1 for n in sizes if 4096 < n <= box_max)
            over = sum(1 for n in sizes if n > box_max)
            # Round 123 (the checker's N-4): at least one real block rides in
            # the tag box, and the branch "over the limit" is proven on a
            # planted TIFF (_photoshop_over_limit_check), never by 0 cases.
            check("scans: every Photoshop resource block (tag 34377) up to the tag box's "
                  "limit comes back byte for byte, a larger one is left out and said "
                  "(#643, #987)",
                  n_ps > 0 and boxed > 0 and not bad_ps
                  and (not over or "Photoshop resources:" in out),
                  f"{n_ps} with a block ({boxed} in the tag box), {over} over the limit, "
                  f"bad={bad_ps[:4]}")
            _photoshop_over_limit_check()
            # #644: the zeros Windows Photos reserves (tag 59932) are not a marker.
            padded = [p.name for p in jx.values()
                      if any(r.startswith("jxlphoto-tifftag:59932:") for r in relation(p))]
            check("scans: no master carries the Windows Photos padding tag (#644)",
                  not padded, f"with it: {padded[:4]}")
        else:
            check("scans lossy: same shape/depth/ICC after the round trip",
                  rc == 0 and not bad, f"rc={rc} {bad[:5]}")
            # 28 dB, not the exports' 40: a grainy 8-bit film scan at d=1 is
            # ~30 dB with plain cjxl/djxl too (measured 30.3 vs the toolkit's
            # 30.5 on konica400-4, 2026-10-22). A colour bug lands far lower
            # (the 2026-10-08 scanner-profile bug: 27 dB at d=2, 18 dB later).
            psnrs.sort()
            check("scans lossy d=1: every decode within 28 dB of the scan",
                  bool(psnrs) and psnrs[0][0] >= 28.0,
                  "worst " + ", ".join(f"{v:.1f} dB ({n})" for v, n in psnrs[:3]))
            shifts.sort(reverse=True)
            check("scans lossy d=1: no colour shift (channel means within 0.5% of full scale)",
                  bool(shifts) and shifts[0][0] <= 0.005,
                  "largest " + ", ".join(f"{v:.3%} ({n})" for v, n in shifts[:2]))

    # v2.17.0: with the defaults a film scan is archived LOSSLESS even in a
    # lossy run (SCAN_DISTANCE = 0), and marked as a scan. The three smallest
    # scans whose Software names a scanner program, at --distance 1.
    def _software(p):
        with tifffile.TiffFile(p) as t:
            tag = t.pages[0].tags.get(305)
            return str(tag.value) if tag is not None else ""
    scanner = sorted((s for s in srcs
                      if any(n in _software(s) for n in ("SilverFast", "VueScan"))),
                     key=lambda p: p.stat().st_size)[:3]
    e = B / "scan_default"
    for s in scanner:
        cp(s, e / s.name)
    rc, out = run("scan_default", [ENC, e, "--mode", "1", "--distance", "1",
                                    "--effort", "2", "--no-preflight"])
    wrong = []
    for s in scanner:
        j = e / "converted_jxl" / (s.stem + ".jxl")
        desc = record_of(j) if j.exists() else ""
        rel = exif(["-s3", "-XMP-dc:Relation", j]) if j.exists() else ""
        if not desc.strip().endswith("cjxl d=0.0 e=2") or "jxlphoto-scan:" not in rel:
            wrong.append(s.name)
    check("scans at --distance 1 with the defaults: archived lossless and marked",
          rc == 0 and bool(scanner) and not wrong, f"rc={rc} {len(scanner)} scans, wrong={wrong}")


def _lsi_xmp(path):
    """SilverFast's own XMP fields (namespace .../LSI/...) of a file, as a set
    of (name, value): attributes and simple elements of every LSI prefix (a TIFF)."""
    with tifffile.TiffFile(path) as t:
        tag = t.pages[0].tags.get(700)
        raw = bytes(tag.value).decode("utf-8", "replace") if tag is not None else ""
    # Attributes in SilverFast's packet, elements (and ' quotes) once exiftool
    # has rewritten it: compare names and unescaped values, not the layout.
    prefixes = set(re.findall(r'xmlns:(\w+)=["\'][^"\']*LSI/[^"\']*["\']', raw))
    out = set()
    for pfx in prefixes:
        out |= {(n, html.unescape(v)) for n, v in re.findall(rf'\b({pfx}:\w+)="([^"]*)"', raw)}
        out |= {(n, html.unescape(v))
                for n, v in re.findall(rf'<({pfx}:\w+)>([^<]*)</{pfx}:\w+>', raw)}
    return out


def maker_note_checks(folder):
    """Round 129 (#1118, #1119): a SilverFast scan with its maker note (LSI1)
    that names a camera, as film-metadata-injector leaves it (Make and Model
    in the raw TIFF, the note untouched): archived with a delete, decoded,
    every EXIF tag as stored and every pixel back, without a word and without
    --exiftool-ignore-minor."""
    section("SilverFast's maker note under a camera's Make")
    src = next((p for p in sorted(folder.glob("*konica400-4.tif"))), None)
    if src is None:
        print("(no *konica400-4.tif in TIFF_scans_varied/)")
        return
    sys.path.insert(0, str(REPO))
    import jxl_photo_common as _c
    e, keep = B / "mn", B / "mn_keep" / "scan [1].tif"
    cp(src, keep)
    _c._tiff_patch_page(str(keep), 0, set_tags={271: (2, 6, b"Canon\0"), 272: (2, 5, b"AE-1\0")})
    t = e / "scan [1].tif"
    cp(keep, t)
    rc1, out1 = run("mn_archive", [ENC, e, "--mode", "8", "--distance", "0", "--effort", "1",
                                   "--no-preflight", "--delete-source", "--delete-confirm-off"])
    gone = not t.exists()
    rc2, out2 = run("mn_decode", [DEC, e, "--mode", "8"])

    def stored(path):
        bo, dirs = _c._exif_dirs(str(path), 0)
        return {(d, c): (v.type, v.count, _c._raw_canonical(v.type, v.value, bo))
                for d, tags in dirs.items() for c, v in tags.items()
                if not (d == "IFD0" and (c in _c._TIFF_STRUCTURAL_TAGS or c in (700, 34675)))
                and c not in _c._VERIFY_EXIF_POINTERS}
    same = pixels = note = False
    if t.exists():
        a, b = stored(keep), stored(t)
        same, note = a == b, b.get(("ExifIFD", 37500), (0, 0, b""))[2][:5] == b"LSI1\0"
        with tifffile.TiffFile(keep) as x, tifffile.TiffFile(t) as y:
            pixels = np.array_equal(x.pages[0].asarray(), y.pages[0].asarray())
    said = [w for w in ("Maker note as stored", "Not carried", "COPY FAILED", "UNCHECKED")
            if w in out1 + out2]
    check("a SilverFast scan that names a Canon: archived with a delete, decoded, every EXIF "
          "tag, the maker note and the pixels back",
          (rc1, rc2, gone, same, note, pixels, said) == (0, 0, True, True, True, True, []),
          f"rc={rc1},{rc2} deleted={gone} tags={same} note={note} pixels={pixels} {said}")


def silverfast_checks(folder):
    """<fixtures>/silverfast_xmp: original SilverFast scans (image, thumbnail,
    IR; SilverFast's own XMP namespace LSI/ and its private TIFF tags), the
    smallest one through the encoder with the defaults at --distance 1 and back
    through the decoder. SilverFast recognises the IR channel and shows the
    icon only with all of it (v2.17.0): archived lossless, every page and
    SubfileType back bit for bit, the LSI fields and the private tags (up to
    the encoder's 4 KB) unchanged."""
    section("SilverFast originals (silverfast_xmp)")
    srcs = sorted((p for p in folder.iterdir() if p.suffix.lower() in (".tif", ".tiff")),
                  key=lambda p: p.stat().st_size)
    if not srcs:
        print("(silverfast_xmp/ is empty)")
        return
    src = srcs[0]
    e = B / "sf"
    cp(src, e / src.name)
    rc, _ = run("sf_enc", [ENC, e, "--mode", "1", "--distance", "1", "--effort", "2",
                           "--no-preflight"])
    jxls = sorted((e / "converted_jxl").glob("*.jxl"))
    main_jxl = e / "converted_jxl" / (src.stem + ".jxl")
    desc = record_of(main_jxl) if main_jxl.exists() else ""
    check("SilverFast scan: archived lossless at --distance 1, every page",
          rc == 0 and desc.strip().endswith("cjxl d=0.0 e=2") and len(jxls) == 3,
          f"rc={rc} {[p.name for p in jxls]} {desc.strip()[-20:]!r}")
    d = B / "sf_dec"
    for p in jxls:
        cp(p, d / p.name)
    rc, _ = run("sf_dec", [DEC, d, "--mode", "1", "--depth-policy", "preserve_original"])
    out = d / "converted_tiff" / (src.stem + ".tif")
    if not out.exists():
        check("SilverFast scan: decoded back", False, f"rc={rc} no {out.name}")
        return
    bad = []
    with tifffile.TiffFile(src) as ta, tifffile.TiffFile(out) as tb:
        if len(ta.pages) != len(tb.pages):
            bad.append(f"{len(ta.pages)} -> {len(tb.pages)} pages")
        for i, (pa, pb) in enumerate(zip(ta.pages, tb.pages)):
            if int(pa.subfiletype or 0) != int(pb.subfiletype or 0):
                bad.append(f"page {i}: SubfileType {pa.subfiletype} -> {pb.subfiletype}")
            if not np.array_equal(pa.asarray(), pb.asarray()):
                bad.append(f"page {i}: pixels differ")
        priv_a = {c: bytes(v.value) if isinstance(v.value, (bytes, bytearray)) else v.value
                  for c, v in ta.pages[0].tags.items() if c in (35243, 35244)}
        priv_b = {c: bytes(v.value) if isinstance(v.value, (bytes, bytearray)) else v.value
                  for c, v in tb.pages[0].tags.items() if c in (35243, 35244)}
        small = {c for c, v in priv_a.items() if len(v if isinstance(v, bytes) else str(v)) <= 4096}
    check("SilverFast scan: every page, SubfileType and pixel back", rc == 0 and not bad,
          f"rc={rc} {bad[:4]}")
    # v2.25.0: SilverFast writes big-endian (MM) TIFFs; the master's EXIF and
    # the decoded TIFF keep that order (until v2.24.x both came out II).
    with tifffile.TiffFile(src) as ta, tifffile.TiffFile(out) as tb:
        bo_src, bo_out = ta.byteorder, tb.byteorder
    bo_master = exif(["-s3", "-ExifByteOrder", main_jxl])
    want = "Big-endian" if bo_src == ">" else "Little-endian"
    check("SilverFast scan: the TIFF's byte order is kept in the master and the decoded TIFF",
          bo_out == bo_src and bo_master.startswith(want),
          f"TIFF {bo_src} master {bo_master!r} decoded {bo_out}")
    lost = [c for c in sorted(small) if priv_b.get(c) != priv_a[c]]
    check("SilverFast scan: its private TIFF tags come back byte for byte",
          bool(small) and not lost, f"tags {sorted(small)} lost/changed={lost}")
    lsi_a, lsi_b = _lsi_xmp(src), _lsi_xmp(out)
    check("SilverFast scan: SilverFast's own XMP (LSI/) comes back unchanged",
          bool(lsi_a) and lsi_a == lsi_b,
          f"{len(lsi_a)} fields, missing={sorted(lsi_a - lsi_b)[:3]}")
    # v2.27.0 (#640): the IPTC block (tag 33723) comes back byte for byte, and
    # a capture date that exists only in the IPTC reaches the master's XMP.
    iim_a, iim_b = _iim_block(src), _iim_block(out)
    if iim_a is None:
        print("(no IPTC block in this SilverFast scan: the IPTC checks are skipped)")
        return
    check("SilverFast scan: the IPTC block (tag 33723) comes back byte for byte",
          len(iim_a) <= 4096 and iim_a == iim_b or len(iim_a) > 4096,
          f"{len(iim_a)} bytes -> {None if iim_b is None else len(iim_b)}")
    iptc_date = exif(["-s3", "-d", "%Y-%m-%d", "-IPTC:DateCreated", src]).strip()
    other_date = exif(["-s3", "-EXIF:DateTimeOriginal", "-XMP-photoshop:DateCreated", src]).strip()
    if iptc_date and not other_date:
        got = exif(["-s3", "-d", "%Y-%m-%d", "-XMP-photoshop:DateCreated", main_jxl]).strip()
        check("SilverFast scan: a capture date only in the IPTC reaches the master's XMP",
              got == iptc_date, f"IPTC {iptc_date!r} -> XMP {got!r}")


def tagless_checks(folder):
    """<fixtures>/TIFF_tagless/<camera>/*.tif: camera TIFFs that lost every
    tag (a Fuji S5 Pro and a Nikon E990 TIFF rewritten without Software, Make
    or EXIF: the image plus the 160x120 thumbnail page cameras write) and an
    E990 TIFF as the camera wrote it. None is a film scan: at --distance 1
    each is encoded at 1, the tagless ones marked jxlphoto-scan:no, and the
    run does not announce a guessed scan (v2.17.0)."""
    section("Camera TIFFs without tags (TIFF_tagless)")
    srcs = sorted(p for p in folder.rglob("*") if p.suffix.lower() in (".tif", ".tiff"))
    e = B / "tagless"
    for s in srcs:
        cp(s, e / s.parent.name / s.name)
    rc, out = run("tagless_enc", [ENC, e, "--mode", "8", "--distance", "1", "--effort", "2",
                                  "--no-preflight"])
    wrong = []
    for s in srcs:
        j = e / s.parent.name / (s.stem + ".jxl")
        if not j.exists():
            wrong.append(f"{s.name}: no JXL")
            continue
        desc = record_of(j).strip()
        rel = relation(j)
        with tifffile.TiffFile(s) as t:
            tagless = 305 not in t.pages[0].tags and 34665 not in t.pages[0].tags
        want = ["jxlphoto-scan:no"] if tagless else []
        got = [r for r in rel if r.startswith("jxlphoto-scan:")]
        if not desc.endswith("cjxl d=1.0 e=2") or got != want:
            wrong.append(f"{s.name}: {desc[-16:]!r} {got}")
    check("camera TIFFs without tags: not film scans (encoded at --distance, tagless "
          "ones marked jxlphoto-scan:no)",
          rc == 0 and bool(srcs) and not wrong, f"rc={rc} {len(srcs)} TIFFs, wrong={wrong}")
    check("camera TIFFs without tags: no guessed-scan warning",
          "only a guess" not in out, "")

    # 8-bit TIFFs that are not film scans are archived lossless at low
    # distances (EIGHT_BIT_DISTANCE "auto", up to EIGHT_BIT_LOSSLESS_UP_TO):
    # the E990 TIFFs are real 8-bit camera TIFFs, one of them without tags.
    e8 = B / "tagless_8bit"
    depth = {}
    for s in srcs:
        cp(s, e8 / s.parent.name / s.name)
        with tifffile.TiffFile(s) as t:
            b = t.pages[0].bitspersample
        depth[s] = max(b) if isinstance(b, tuple) else int(b)
    rc8, out8 = run("tagless_enc_8bit", [ENC, e8, "--mode", "8", "--distance", "0.1",
                                         "--effort", "2", "--no-preflight"])
    n8 = sum(1 for b in depth.values() if b <= 8)
    wrong8 = []
    for s, b in depth.items():
        j = e8 / s.parent.name / (s.stem + ".jxl")
        desc = record_of(j).strip() if j.exists() else ""
        want = "cjxl d=0.0 e=2" if b <= 8 else "cjxl d=0.1 e=2"
        if not desc.endswith(want):
            wrong8.append(f"{s.name} ({b}-bit): {desc[-16:]!r}")
            continue
        if b <= 8:
            png = e8 / f"{s.stem}_check.png"
            djxl(j, png)
            with tifffile.TiffFile(s) as t:
                a = t.pages[0].asarray()
            back = raw_rgb16(png, a.shape) if png.exists() else None
            if back is None or not np.array_equal(back, a.astype(np.uint16) * 257):
                wrong8.append(f"{s.name}: pixels differ")
    check("8-bit camera TIFFs at --distance 0.1: archived lossless and bit-exact "
          "(EIGHT_BIT_DISTANCE auto), 16-bit ones at 0.1",
          rc8 == 0 and n8 > 0 and not wrong8,
          f"rc={rc8} {n8} 8-bit of {len(depth)}, wrong={wrong8}")
    check("8-bit camera TIFFs: the run announces the lossless ones",
          f"8-bit TIFFs: {n8} TIFF(s) to encode at distance 0 (lossless)" in " ".join(out8.split()),
          "")


def _tiff_pages(path):
    """[(width, height, dtype, pixel array)] of every page of a TIFF."""
    with tifffile.TiffFile(path) as t:
        return [(int(pg.imagewidth), int(pg.imagelength), pg.asarray()) for pg in t.pages]


def camera_thumb_checks(folder):
    """<fixtures>/TIFF_camera_thumb: camera TIFFs with their tags whose second
    page is the camera's small thumbnail WITHOUT the reduced-image flag (NX
    Studio: 107x160 or 160x107, no SubfileType; Fuji Hyper Utility: 160x120,
    SubfileType 2 on both pages). The encoder archives it as a page of its
    own, so the TIFF comes back whole; none is a film scan; --delete-source
    removes the TIFF only with every page archived."""
    section("Camera TIFFs with an unflagged thumbnail page (TIFF_camera_thumb)")
    srcs = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".tif", ".tiff"))
    e = B / "camthumb"
    for s in srcs:
        cp(s, e / s.name)
    rc, out = run("camthumb_enc", [ENC, e, "--mode", "1", "--distance", "0", "--effort", "2",
                                   "--no-preflight"])
    jx = sorted((e / "converted_jxl").glob("*.jxl"))
    pages_src = {s.name: _tiff_pages(s) for s in srcs}
    want = sum(len(v) for v in pages_src.values())
    scans = [j.name for j in jx
             if any(r.startswith(("jxlphoto-scan:raw", "jxlphoto-scan:final")) for r in relation(j))]
    check("camera thumbnail TIFFs: every page archived, none taken for a film scan",
          rc == 0 and bool(srcs) and len(jx) == want and not scans and "only a guess" not in out,
          f"rc={rc} {len(jx)} JXL for {want} pages of {len(srcs)} TIFFs, scans={scans}")
    # #713 (rc5's own bug): each page's master carries ITS page's EXIF values —
    # rc5 wrote page 1's Orientation 1 as 3 ("Rotate 180", through the printed
    # form) and left its ResolutionUnit out. Only the tags the page has.
    wrong = []
    for s in srcs:
        with tifffile.TiffFile(s) as t:
            page_tags = [{name: int(pg.tags[name].value) for name in
                          ("Orientation", "ResolutionUnit") if name in pg.tags}
                         for pg in t.pages]
        for n, want_tags in enumerate(page_tags):
            j = e / "converted_jxl" / (s.stem + (f"_page{n}" if n else "") + ".jxl")
            if not j.exists():
                wrong.append(f"{j.name}: missing")
                continue
            try:
                got = json.loads(exif(["-j", "-IFD0:Orientation#", "-IFD0:ResolutionUnit#",
                                       j]) or "[{}]")[0]
            except ValueError:
                got = {}
            bad = {k: (v, got.get(k)) for k, v in want_tags.items() if got.get(k) != v}
            if bad:
                wrong.append(f"{j.name}: {bad}")
    check("camera thumbnail TIFFs: each page's master keeps its page's Orientation and "
          "ResolutionUnit (#713)", bool(srcs) and not wrong, f"{wrong[:4]}")
    dd = B / "camthumb_dec"
    for j in jx:
        cp(j, dd / j.name)
    rc, _ = run("camthumb_dec", [DEC, dd, "--mode", "1", "--depth-policy", "preserve_original"])
    bad = []
    for s in srcs:
        t = dd / "converted_tiff" / (s.stem + ".tif")
        if not t.exists():
            bad.append(f"{s.name}: no decode")
            continue
        a, b = pages_src[s.name], _tiff_pages(t)
        if [(w, h) for w, h, _ in a] != [(w, h) for w, h, _ in b]:
            bad.append(f"{s.name}: pages {[(w, h) for w, h, _ in a]} -> {[(w, h) for w, h, _ in b]}")
        elif any(x.dtype != y.dtype or not np.array_equal(x, y) for (_, _, x), (_, _, y) in zip(a, b)):
            bad.append(f"{s.name}: pixels differ")
    check("camera thumbnail TIFFs: the TIFF comes back with both pages, bit for bit",
          rc == 0 and bool(srcs) and not bad, f"rc={rc} {bad[:4]}")
    # #642: a resized copy and a resized JPEG are made of the photo, not of
    # the camera's 160 px thumbnail page (archived above as *_page1.jxl).
    rr = B / "camthumb_copies"
    for j in jx:
        cp(j, rr / j.name)
    rc, out = run("camthumb_recompress", [REC, rr, "--mode", "1", "--distance", "1",
                                          "--effort", "3", "--resize-long", "1024",
                                          "--no-preflight"])
    copies = sorted(p.name for p in rr.rglob("*.jxl") if p.parent != rr)
    check("camera thumbnail TIFFs: a resized JXL copy of each photo, none of its "
          "thumbnail page (#642)",
          rc == 0 and len(copies) == len(srcs) and not any("_page" in n for n in copies),
          f"rc={rc} copies={copies[:6]}")
    rj = B / "camthumb_jpegs"
    for j in jx:
        cp(j, rj / j.name)
    rc, out = run("camthumb_jpeg", [TR, rj, "--mode", "8", "--force-convert", "--decode",
                                    "--format", "jpeg", "--resize-long", "1024"])
    jpegs = sorted(p.name for p in rj.glob("*.jp*g"))
    tt = [n for n in jpegs if any(r.startswith("jxlphoto-tifftag:") for r in relation(rj / n))]
    check("camera thumbnail TIFFs: a resized JPEG of each photo, none of its thumbnail "
          "page, and no TIFF-tag marker in it (#642, #646)",
          rc == 0 and len(jpegs) == len(srcs) and not any("_page" in n for n in jpegs)
          and not tt, f"rc={rc} jpegs={jpegs[:6]} with tifftag={tt[:3]}")
    g = B / "camthumb_del"
    for s in srcs:
        cp(s, g / s.name)
    rc, out = run("camthumb_del", [ENC, g, "--mode", "1", "--distance", "0", "--effort", "2",
                                   "--no-preflight", "--delete-source", "--delete-confirm-off"])
    left = sorted(p.name for p in g.iterdir() if p.suffix.lower() in (".tif", ".tiff"))
    made = len(list((g / "converted_jxl").glob("*.jxl")))
    check("camera thumbnail TIFFs: --delete-source deletes each TIFF with all its pages archived",
          rc == 0 and not left and made == want, f"rc={rc} left={left} {made}/{want} JXL")


def unsupported_checks(folder):
    """<fixtures>/TIFF_unsupported: TIFFs the encoder does not archive (a
    1-bit document scan, an 8-bit CMYK image). Each is ONE error line that
    names the file, no traceback, no JXL, and a deleting run keeps them."""
    section("TIFFs the encoder refuses (TIFF_unsupported)")
    srcs = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".tif", ".tiff"))
    e = B / "unsupported"
    for s in srcs:
        cp(s, e / s.name)
    rc, out = run("unsupported_enc", [ENC, e, "--mode", "1", "--distance", "1", "--effort", "2",
                                      "--no-preflight", "--delete-source", "--delete-confirm-off"])
    made = list(e.rglob("*.jxl"))
    unnamed = [s.name for s in srcs if not re.search(r"ERROR \| " + re.escape(s.name), out)]
    gone = [s.name for s in srcs if not (e / s.name).exists()]
    check("unsupported TIFFs: an error per file that names it, no JXL, no traceback",
          rc != 0 and bool(srcs) and not made and not unnamed and "Traceback" not in out,
          f"rc={rc} jxl={len(made)} unnamed={unnamed}")
    check("unsupported TIFFs: --delete-source keeps every one", not gone, f"gone={gone}")


def complete_destination_checks(fixtures, a1):
    """Round 127 (--on-imperfect, the three choices): real TIFFs (a perfect
    export, the unsupported ones, a camera TIFF whose second page
    --multipage-mode ignore leaves out) and real JPEGs (an Ultra HDR gain map,
    a COM comment, a cut file) in mode 6 of a hostile tree. list sends
    nothing; complete sends the picture-left-out and failed ones; all also
    the metadata-left-out one. Copied: without a delete every source stays
    byte for byte; with one, the sources of the sent originals stay too
    (round 127 fix pass 5), only a perfect photo's goes. A second run changes
    nothing and never aborts on the copies. Moved (round M2, the encoder's
    --move-originals in a deleting run): each sent TIFF ends in the JXL's
    folder byte for byte and its source is gone; the next runs change
    nothing."""
    section("Sending the original (--on-imperfect)")

    def snap(root):
        return {str(p.relative_to(root)): md5(p) for p in sorted(root.rglob("*"))
                if p.is_file() and p.name != "jxlphoto_not_perfect.txt"}

    tif_bad = sorted(p for p in (fixtures / "TIFF_unsupported").glob("*")
                     if p.suffix.lower() in (".tif", ".tiff"))
    thumb = sorted((fixtures / "TIFF_camera_thumb").glob("*nxstudio*.tif"))[:1]
    jv = fixtures / "JPEG_varied"
    jpegs = {"gm.jpg": jv / "mpo_pixel7a_gainmap_urniso__PXL_20250111_150408169~2.jpg",
             "com.jpg": jv / "com_marker__wall14.jpg",
             "cut.jpg": jv / "truncated_512_bytes__Reveillon 31-12-2002 029.jpg"}
    if not tif_bad or not thumb or not all(p.exists() for p in jpegs.values()):
        check("complete destination: fixtures present", False, "a fixture is missing")
        return
    # --multipage-mode ignore leaves out the pages after the first: a
    # fixture export with a thumbnail page is "picture left out" too.
    import tifffile
    with tifffile.TiffFile(a1) as _tf:
        a1_pages = len(_tf.pages)
    b_tifs = {"thumb [1].tif"} | ({"perfect [1].tif"} if a1_pages > 1 else set())
    want_tif = {"list": set(), "complete": {t.name for t in tif_bad} | b_tifs,
                "all": {t.name for t in tif_bad} | b_tifs}
    want_jpg = {"list": set(), "complete": {"gm.jpg", "cut.jpg"},
                "all": {"gm.jpg", "cut.jpg", "com.jpg"}}
    for choice in ("list", "complete", "all"):
        for delete in (False, True):
            tag = f"{choice}{'_del' if delete else ''}"
            root = B / "complete_dest" / tag / "190815_Film [FINAL] 50%"
            t = root / "_EXPORT" / "TIFF16"
            for s_ in tif_bad:
                cp(s_, t / s_.name)
            cp(a1, t / "perfect [1].tif")
            cp(thumb[0], t / "thumb [1].tif")
            j = root / "_EXPORT" / "JPEG"
            for n, s_ in jpegs.items():
                cp(s_, j / n)
            orig = {**{p.name: md5(p) for p in t.iterdir()},
                    **{p.name: md5(p) for p in j.iterdir()}}
            dele = ["--delete-source", "--delete-confirm-off"] if delete else []
            rc_e, out_e = run(f"cd_enc_{tag}", [ENC, root, "--mode", "6", "--distance", "1",
                                                "--effort", "2", "--no-preflight",
                                                "--multipage-mode", "ignore", "--sync",
                                                "--on-imperfect", choice] + dele)
            rc_t, out_t = run(f"cd_trn_{tag}", [TR, root, "--mode", "6", "--force-convert",
                                                "--from-jpeg", "--distance", "1", "--sync",
                                                "--on-imperfect", choice] + dele)
            dt, dj = root / "_EXPORT" / "16B_JXL", root / "_EXPORT" / "JXL_jpeg"
            sent_t = {p.name for p in dt.glob("*") if p.suffix.lower() in (".tif", ".tiff")}
            sent_j = {p.name for p in dj.glob("*.jpg")}
            same = all(md5(d / n) == orig[n] for d, names in ((dt, sent_t), (dj, sent_j))
                       for n in names)
            left = {**{q.name: t / q.name for q in t.iterdir()},
                    **{q.name: j / q.name for q in j.iterdir()}}
            kept_ok = all(n in left and md5(left[n]) == orig[n]
                          for n in want_tif[choice] | want_jpg[choice])
            if not delete:
                kept_ok = kept_ok and all(md5(p_) == orig[n] for n, p_ in left.items())
            check(f"--on-imperfect {choice}{' with a delete' if delete else ''}: the right "
                  f"originals copied, byte for byte, the sources of the sent ones kept",
                  sent_t == want_tif[choice] and sent_j == want_jpg[choice] and same
                  and kept_ok and "Traceback" not in out_e + out_t
                  and "ORIGINAL MOVED" not in out_e + out_t,
                  f"enc rc={rc_e} trn rc={rc_t} tif={sorted(sent_t)} jpg={sorted(sent_j)}")
            before = snap(root)
            rc2, o2 = run(f"cd_enc2_{tag}", [ENC, root, "--mode", "6", "--distance", "1",
                                             "--effort", "2", "--no-preflight",
                                             "--multipage-mode", "ignore", "--sync",
                                             "--on-imperfect", choice] + dele)
            rc3, o3 = run(f"cd_trn2_{tag}", [TR, root, "--mode", "6", "--force-convert",
                                             "--from-jpeg", "--distance", "1", "--sync",
                                             "--on-imperfect", choice] + dele)
            check(f"--on-imperfect {choice}{' with a delete' if delete else ''}: a second "
                  f"run changes nothing and never aborts on the copies",
                  snap(root) == before and "Duplicate output destination" not in o2 + o3,
                  f"rc={rc2}/{rc3}")
    # Round M2 (the move plan's section 5): --move-originals, the encoder only
    # (the wizard's [m]). In a deleting run each sent TIFF is copied into the
    # JXL's folder, compared byte for byte, then its source is deleted; the
    # perfect photo's goes by its own gate. A second moving run and a plain
    # one change nothing.
    # Round dev8 (N3 of the M2 check): a read-only original is kept by design
    # (plan row V11: its copy inherits the attribute and cannot be flushed,
    # so the source stays, said once as ORIGINAL COPIED, SOURCE KEPT). The
    # fixtures hold one (bit1_lzw__APOSTILA SPSS 029.tif); should none be
    # read-only, the first sent copy is made read-only here, so the check
    # always meets that case and expects it kept.
    for choice in ("complete", "all"):
        tag = f"{choice}_move"
        root = B / "complete_dest" / tag / "190815_Film [FINAL] 50%"
        t = root / "_EXPORT" / "TIFF16"
        for s_ in tif_bad:
            cp(s_, t / s_.name)
        cp(a1, t / "perfect [1].tif")
        cp(thumb[0], t / "thumb [1].tif")
        ro = {n for n in want_tif[choice] if not os.access(t / n, os.W_OK)}
        if not ro:
            first = sorted(n for n in want_tif[choice] if (t / n).is_file())[0]
            os.chmod(t / first, 0o444)
            ro = {first}
        orig = {p.name: md5(p) for p in t.iterdir()}
        mv = ["--delete-source", "--delete-confirm-off", "--move-originals"]
        enc_args = [ENC, root, "--mode", "6", "--distance", "1", "--effort", "2",
                    "--no-preflight", "--multipage-mode", "ignore", "--sync",
                    "--on-imperfect", choice]
        rc_e, out_e = run(f"cd_enc_{tag}", enc_args + mv)
        dt = root / "_EXPORT" / "16B_JXL"
        sent_t = {p.name for p in dt.glob("*") if p.suffix.lower() in (".tif", ".tiff")}
        same = all(md5(dt / n) == orig[n] for n in sent_t)
        left = {q.name for q in t.iterdir()} if t.is_dir() else set()
        ro_same = all(md5(t / n) == orig[n] for n in ro & left)
        moved_said = set(re.findall(r"ORIGINAL MOVED \| ([^|\r\n]+?) \|", out_e))
        kept_said = set(re.findall(r"ORIGINAL COPIED, SOURCE KEPT \| ([^|\r\n]+?) \|", out_e))
        check(f"--on-imperfect {choice} --move-originals: every sent original is in the "
              f"JXL's folder byte for byte; each source is gone but the read-only one "
              f"({', '.join(sorted(ro))}), kept by design (V11)",
              sent_t == want_tif[choice] and same and left == ro and ro_same
              and moved_said == want_tif[choice] - ro and kept_said == ro
              and "read-only" in out_e and "Traceback" not in out_e,
              f"enc rc={rc_e} tif={sorted(sent_t)} left={sorted(left)} "
              f"moved={sorted(moved_said)} kept={sorted(kept_said)}")
        before = snap(root)
        rc2, o2 = run(f"cd_enc2_{tag}", enc_args + mv + ["--delete-skipped"])
        rc3, o3 = run(f"cd_enc3_{tag}", enc_args)
        check(f"--on-imperfect {choice} --move-originals: a second moving run and a plain "
              f"run change nothing and never stop on the moved originals",
              snap(root) == before and "Duplicate output destination" not in o2 + o3
              and "REFUSING" not in o2 + o3 and "Traceback" not in o2 + o3,
              f"rc={rc2}/{rc3}")


def png_checks(pngs):
    """Every file in <fixtures>/PNG_varied (palette, RGBA, Adam7 interlaced,
    eXIf / iCCP / sBIT / XMP chunks from phones and screenshots, plus a file
    named .png that is not one) through the transcoder: a valid PNG becomes a
    lossless JXL whose PNG decode has the same pixels, the other is an error
    without a traceback, and the deleting run removes only what it proved."""
    from PIL import Image
    section("Varied PNGs (PNG_varied)")
    srcs = sorted(p for p in pngs.iterdir() if p.suffix.lower() == ".png")
    invalid = {p.name for p in srcs if p.name.startswith("not_a_png")}
    valid = [p for p in srcs if p.name not in invalid]

    def rgba(path):
        with Image.open(path) as im:
            return im.size, hashlib.md5(im.convert("RGBA").tobytes()).hexdigest()

    j = B / "png"
    for s in srcs:
        cp(s, j / s.name)
    # Round 123 (the checker's N-4): a planted PNG whose text chunk is over
    # the 4 KB token budget, so "names the chunks" and "keeps the PNGs with
    # chunks" never pass on 0 cases.
    planted = j / "planted over budget [N4] (1).png"
    with Image.open(valid[0]) as _im:
        _im.convert("RGB").save(planted)
    _pd = planted.read_bytes()
    _at = _pd.rindex(b"IEND") - 4
    _body = b"Comment\x00" + b"x" * 5000
    planted.write_bytes(_pd[:_at] + struct.pack(">I", len(_body)) + b"tEXt" + _body
                        + struct.pack(">I", zlib.crc32(b"tEXt" + _body) & 0xFFFFFFFF)
                        + _pd[_at:])
    valid = valid + [planted]
    rc, out = run("png_encode", [TR, j, "--mode", "1", "--force-convert", "--distance", "0"])
    made = {p.stem: p for p in (j / "converted_jxl").glob("*.jxl")}
    missing = [s.name for s in valid if s.stem not in made]
    check("PNGs: every valid PNG converted to a lossless JXL", bool(valid) and not missing,
          f"rc={rc} missing={missing[:4]}")
    check("PNGs: the file that is not a PNG is an error, no output, no traceback",
          not any(Path(n).stem in made for n in invalid) and "Traceback" not in out
          and all(re.search(r"ERROR \| " + re.escape(n), out) for n in invalid),
          f"invalid={sorted(invalid)}")
    back = B / "png_back"
    for p in made.values():
        cp(p, back / p.name)
    rc, _ = run("png_decode", [TR, back, "--mode", "1", "--force-convert", "--decode",
                               "--format", "png"])
    got = {p.stem: p for p in back.rglob("*.png")}
    bad = [s.name for s in valid if s.stem in made
           and (s.stem not in got or rgba(got[s.stem]) != rgba(s))]
    check("PNGs: every JXL decodes back to a PNG with the same pixels (palette and alpha too)",
          rc == 0 and bool(made) and not bad, f"rc={rc} bad={bad[:4]}")
    # Round 116 (U-10), round 123 (U-16, D-4): the battery's OWN reading of
    # each PNG's chunks. A JXL carries the pixels (and their structure: PLTE,
    # tRNS, an APNG's frames, Apple's iDOT), the profile (iCCP), the EXIF and
    # the XMP (eXIf, and the text chunks ExifTool reads as them); the colour
    # chunks (cICP, sRGB, gAMA, cHRM) and -- up to 4 KB of chunk data in all,
    # in file order -- pHYs, tIME, sBIT, bKGD and the other text chunks ride
    # as jxlphoto-pngchunk tokens. Anything else, or past those 4 KB, or data
    # after IEND, keeps the PNG, and its name is said per file.
    carried = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"acTL", b"fcTL", b"fdAT",
               b"iDOT", b"iCCP", b"eXIf"}
    colour = {b"cICP", b"sRGB", b"gAMA", b"cHRM"}
    tokened = {b"pHYs", b"tIME", b"sBIT", b"bKGD"}
    texts = {b"XML:com.adobe.xmp", b"Raw profile type exif", b"Raw profile type APP1",
             b"Raw profile type xmp"}

    def png_chunks(path):
        data, pos, out_ = path.read_bytes(), 8, []
        while pos + 8 <= len(data):
            n, kind = struct.unpack(">I4s", data[pos:pos + 8])
            out_.append((kind, data[pos + 8:pos + 8 + n]))
            pos += 12 + n
            if kind == b"IEND":
                break
        return out_, data[pos:]

    def png_rides(kind, body):
        """'carried', 'token' (counted in the 4 KB), 'colour' or 'left'."""
        if kind in (b"tEXt", b"zTXt", b"iTXt"):
            return "carried" if body.split(b"\x00", 1)[0] in texts else "token"
        if kind in carried:
            return "carried"
        if kind in colour:
            return "colour"
        return "token" if kind in tokened else "left"

    def png_left_out(path):
        chunks, after = png_chunks(path)
        budget, out_ = 4096, []
        for kind, body in chunks:
            how = png_rides(kind, body)
            if how == "token":
                if len(body) <= budget:
                    budget -= len(body)
                else:
                    out_.append(kind)
            elif how == "left":
                out_.append(kind)
        if after.strip(b"\x00"):
            out_.append(b"after IEND")
        return out_

    def png_restorable(path):
        """The (kind, bytes) a faithful PNG export must hold again."""
        return [(k, b) for k, b in png_chunks(path)[0]
                if png_rides(k, b) in ("token", "colour")]

    # Round 123: the export of a JXL made from a PNG whose chunks all ride
    # holds them again, and no colour chunk the PNG did not have.
    lost_back, invented = [], []
    for src_png in valid:
        if src_png.stem not in made or src_png.stem not in got or png_left_out(src_png):
            continue
        want = png_restorable(src_png)
        have = [(k, b) for k, b in png_chunks(got[src_png.stem])[0]]
        if any(k not in have for k in want):
            lost_back.append(src_png.name)
        if any(k in colour and (k, b) not in want for k, b in have):
            invented.append(src_png.name)
        # The checker's N-4: an iCCP the PNG did not have is invented too.
        if (any(k == b"iCCP" for k, _b in have)
                and not any(k == b"iCCP" for k, _b in png_chunks(src_png)[0])):
            invented.append(src_png.name)
    check("PNGs: each PNG export gets its PNG's chunks back, and no colour chunk the PNG "
          "did not have (round 123)",
          not lost_back and not invented, f"lost={lost_back[:4]} invented={invented[:4]}")

    chunky = {s.name for s in valid if s.stem in made and png_left_out(s)}
    unsaid = [n for n in sorted(chunky)
              if not re.search(r"Not carried \| " + re.escape(n) + r" \|", out)]
    check("PNGs: a convert names, per file, the chunks its JXL does not carry (round 116)",
          planted.name in chunky and not unsaid,
          f"{len(chunky)} with such chunks (the planted one included: "
          f"{planted.name in chunky}), unsaid={unsaid[:4]}")
    rc, out = run("png_delete", [TR, j, "--mode", "1", "--force-convert", "--distance", "0",
                                 "--delete-source", "--delete-skipped", "--delete-confirm-off"])
    left = {p.name for p in j.iterdir() if p.suffix.lower() == ".png"}
    unkept = [n for n in sorted(chunky) if not re.search(
        r"KEEP \(the PNG holds [^\n]*\| " + re.escape(n), out)]
    check("PNGs: a second, deleting run removes the archived PNGs and keeps the other file "
          "and the PNGs with chunks their JXL does not carry (round 116)",
          bool(chunky) and left == invalid | chunky and not unkept
          and "Traceback" not in out,
          f"rc={rc} left={sorted(left)[:6]} with chunks={sorted(chunky)} unkept={unkept[:4]}")


def jpeg_checks(jpegs):
    """Every file in <fixtures>/JPEG_varied (baseline/progressive, 4:2:0 to
    4:4:4 and 4:4:0, gray, MPF trailers and Ultra HDR gain maps, JUMBF and
    vendor APPn segments, EXIF Orientation 0/3/6/8 from real phones and
    cameras, 3-image MPOs, lab scans with APP14 first, gray with an ICC or a
    2x1 sampling factor, no APP segment at all, P3/Adobe/odd ICCs, broken
    MakerNotes, plus an EMPTY file, one cut at 512 bytes, a macOS '._' file,
    a WebP and a PNG, all named .jpg)
    through the transcoder: valid JPEGs come back bit for bit, invalid ones
    (under 1 KB, or named not_a_jpeg*) are refused without a traceback, and
    the deleting mode removes only what it proved -- twice, the second run
    fed its own output.

    --jpeg-jobs N > 1: the stages below that share no folder (the lossless
    archives and what is made from them, the old archives, the lossy pair,
    the rotated JPEGs, mode 8) run side by side, N at a time, and the
    battery's own work per file (copies, cjxl, exiftool) in 2N threads. Every
    script run is the serial run's own (same folder, same command line); its
    console line, its traceback check and every check are said here, in the
    serial order. ImageMagick runs with one thread then (MAGICK_THREAD_LIMIT),
    the battery's own cjxl too."""
    section("Varied JPEGs (JPEG_varied)")
    par = JPEG_JOBS > 1
    stages = ThreadPoolExecutor(max_workers=JPEG_JOBS) if par else None
    files = ThreadPoolExecutor(max_workers=2 * JPEG_JOBS) if par else None
    try:
        _jpeg_checks(jpegs, stages, files,
                     {"MAGICK_THREAD_LIMIT": "1"} if par else None,
                     ["--num_threads=1"] if par else [])
    finally:
        for pool in (stages, files):
            if pool is not None:
                pool.shutdown(wait=True, cancel_futures=True)


def _jpeg_checks(jpegs, stages, files, env, cjxl_threads):
    srcs = sorted(p for p in jpegs.iterdir() if p.suffix.lower() in (".jpg", ".jpeg"))
    invalid = {p.name for p in srcs
               if p.stat().st_size < 1024 or p.name.startswith("not_a_jpeg")}
    valid = [p for p in srcs if p.name not in invalid]

    def run_(tag, args):
        return _run_quiet(tag, args, env=env)

    # #562: IrfanView reads the EXIF only from a PLAIN Exif box before the
    # XMP and the image data; cjxl compresses them (brob) unless told not to.
    def irfanview_problem(p):
        data, pos, seen = p.read_bytes(), 12, []
        while pos + 8 <= len(data):
            size, typ = struct.unpack(">I4s", data[pos:pos + 8])
            hdr = 8
            if size == 1:
                size, hdr = struct.unpack(">Q", data[pos + 8:pos + 16])[0], 16
            elif size == 0:
                size = len(data) - pos
            if size < hdr:
                return "unreadable"
            if typ == b"brob" and data[pos + hdr:pos + hdr + 4] in (b"Exif", b"xml "):
                return "compressed " + data[pos + hdr:pos + hdr + 4].decode().strip()
            if typ in (b"Exif", b"xml ", b"jxlc", b"jxlp"):
                seen.append(typ)
            pos += size
        if b"Exif" in seen and set(seen[:seen.index(b"Exif")]) & {b"xml ", b"jxlc", b"jxlp"}:
            return "Exif too late"
        return None

    # #641: the lossy JXL holds the first image of the JPEG only. A JPEG with
    # an HDR gain map (Ultra HDR, ISO 21496-1 -- the battery's own reading of
    # the bytes) is said so and never deleted, not even on the second run that
    # finds it "already archived"; every other converted JPEG is deleted.
    def has_gain_map(p):
        data = p.read_bytes()
        return (b"http://ns.adobe.com/hdr-gain-map/1.0/" in data
                or b"urn:iso:std:iso:ts:21496:-1" in data)

    # ---- The stages that need nothing of the lossless encode. ----
    # #639: the LOSSY JPEG -> JXL of every valid JPEG, then its deleting run.
    ll = B / "jpg_lossy"

    def lossy_stage():
        _each(files, lambda s: cp(s, ll / s.name), valid)
        first = run_("jpg_lossy", [TR, ll, "--mode", "1", "--force-convert", "--from-jpeg",
                                   "--distance", "1"])
        made_l = {p.stem: p for p in (ll / "converted_jxl").glob("*.jxl")}
        tmps = list(ll.rglob("*.tmp"))
        broken = [s for s in valid if s.name.startswith("bad_ifd1")]
        broken_bad = [s.name for s, bad in zip(broken, _each(
            files, lambda s: s.stem not in made_l
            or not exif(["-s3", "-IFD0:Make", made_l[s.stem]]).strip(), broken)) if bad]
        hdr = {s.name for s in valid if s.stem in made_l and has_gain_map(s)}
        hdr_list = sorted(hdr)
        stale = [n for n, still in zip(hdr_list, _each(
            files, lambda n: exif(["-s", "-XMP-hdrgm:all", "-XMP-GContainer:all",
                                   made_l[Path(n).stem]]).strip(), hdr_list)) if still]
        second = run_("jpg_lossy_delete", [TR, ll, "--mode", "1", "--force-convert",
                                           "--from-jpeg", "--distance", "1", "--delete-source",
                                           "--delete-skipped", "--delete-confirm-off"])
        left = {p.name for p in ll.iterdir() if p.suffix.lower() in (".jpg", ".jpeg")}
        ro = {n for n in left if not os.access(ll / n, os.W_OK)}
        return first, made_l, tmps, broken, broken_bad, hdr, stale, second, left, ro

    # v2.26.0: a JPEG shot upright-by-tag comes back as the camera wrote it.
    rot = B / "jpg_rot"

    def rot_stage():
        def turn(s):
            c = cp(s, rot / s.name)
            os.chmod(c, 0o666)
            exif(["-overwrite_original", "-n", "-IFD0:Orientation=6", c])
            if exif(["-s3", "-n", "-IFD0:Orientation", c]).strip() == "6":
                return c.stem, (md5(c), exif(["-s3", "-ImageSize", c]).strip())
            return None
        turned = dict(t for t in _each(files, turn, valid) if t is not None)
        encode = run_("jpg_rot_encode", [TR, rot, "--mode", "1"])
        rj = B / "jpg_rot_jxl"
        for p in (rot / "converted_jxl").glob("*.jxl"):
            if p.stem in turned:
                cp(p, rj / p.name)
        decode = run_("jpg_rot_decode", [TR, rj, "--force-convert", "--decode", "--format",
                                         "jpeg", "--mode", "1"])
        outs = {p.stem: p for p in rj.rglob("*.jp*g")}
        items = list(turned.items())
        bad = [n for (n, _v), b in zip(items, _each(
            files, lambda it: it[0] not in outs
            or exif(["-s3", "-n", "-IFD0:Orientation", outs[it[0]]]).strip() != "6"
            or exif(["-s3", "-ImageSize", outs[it[0]]]).strip() != it[1][1], items)) if b]
        rr = B / "jpg_rot_rec"
        for p in rj.glob("*.jxl"):
            cp(p, rr / p.name)
        recon = run_("jpg_rot_reconstruct", [TR, rr, "--mode", "1", "--decode",
                                             "--force-transcode"])
        recs = {p.stem: p for p in rr.rglob("*.jp*g")}
        bad2 = [n for n, (m5, _s) in turned.items() if n not in recs or md5(recs[n]) != m5]
        return turned, encode, decode, bad, recon, bad2

    d = B / "jpg_del"
    ARGS = [TR, d, "--mode", "8", "--delete-source", "--delete-confirm-off"]

    def delete_stage():
        _each(files, lambda s: cp(s, d / s.name), srcs)
        first = run_("jpg_delete", ARGS)
        left = {p.name for p in d.glob("*") if p.suffix.lower() in (".jpg", ".jpeg")}
        jx = {p.stem for p in d.glob("*.jxl")}
        # A read-only JPEG (files rescued from a CD keep the attribute) cannot be
        # deleted: kept next to its JXL is the right outcome for it.
        ro = {n for n in left if not os.access(d / n, os.W_OK)}
        again = run_("jpg_delete_again", ARGS)
        left2 = {p.name for p in d.glob("*") if p.suffix.lower() in (".jpg", ".jpeg")}
        jx2 = {p.stem for p in d.glob("*.jxl")}
        return first, left, jx, ro, again, left2, jx2

    lossy = _Later(stages, lossy_stage)
    rotated = _Later(stages, rot_stage)
    deleting = _Later(stages, delete_stage)

    # ---- The lossless archives, and the stages made from them. ----
    j = B / "jpg"
    _each(files, lambda s: cp(s, j / s.name), srcs)
    rc, out = _said(run_("jpg_encode", [TR, j, "--mode", "1"]))
    made = {p.stem for p in (j / "converted_jxl").glob("*.jxl")}
    jx_made = sorted((j / "converted_jxl").glob("*.jxl"))

    def rec_stage():
        rj = B / "jpg_rec"
        for p in (j / "converted_jxl").glob("*.jxl"):
            cp(p, rj / p.name)
        ran = run_("jpg_reconstruct", [TR, rj, "--mode", "1", "--decode", "--force-transcode"])
        recs = {p.stem: p for p in rj.rglob("*.jp*g")}
        bad = [s.name for s in valid if s.stem in made
               and (s.stem not in recs or md5(recs[s.stem]) != md5(s))]
        return ran, bad

    # Archives written before v2.19.2 (cjxl's default: brob boxes) are fixed
    # in place by --repair-jbrd and still rebuild the very same JPEG.
    def old_stage():
        o = B / "jpg_old"

        def old(s):
            if s.stem not in made:
                return None
            out_ = o / f"{s.stem}.jxl"
            out_.parent.mkdir(parents=True, exist_ok=True)
            if subprocess.run(["cjxl", str(s), str(out_), "--lossless_jpeg=1", "--effort", "7",
                               *cjxl_threads], capture_output=True).returncode == 0:
                return s.stem, s
            return None
        olds = dict(t for t in _each(files, old, valid) if t is not None)
        relayout = run_("jpg_relayout", [TR, o, "--repair-jbrd"])
        still = [f"{p.name}: {w}" for p in sorted(o.glob("*.jxl"))
                 if (w := irfanview_problem(p))]
        ro = B / "jpg_old_rec"
        for p in o.glob("*.jxl"):
            cp(p, ro / p.name)
        recon = run_("jpg_old_reconstruct", [TR, ro, "--mode", "1", "--decode",
                                             "--force-transcode"])
        recs = {p.stem: p for p in ro.rglob("*.jp*g")}
        bad = [n for n, s in olds.items() if n not in recs or md5(recs[n]) != md5(s)]
        return olds, relayout, still, recon, bad

    def decode_stage(fmt, pattern):
        dd = B / f"jpg_dec_{fmt}"
        for p in jx_made:
            cp(p, dd / p.name)
        ran = run_(f"jpg_decode_{fmt}", [TR, dd, "--force-convert", "--decode",
                                         "--format", fmt, "--mode", "1"])
        got = {p.stem for p in dd.rglob(pattern)}
        return ran, sorted(p.stem for p in jx_made if p.stem not in got)

    def tiff_stage():
        dt = B / "jpg_dec_tiff"
        for p in jx_made:
            cp(p, dt / p.name)
        ran = run_("jpg_decode_tiff", [DEC, dt, dt / "tiff", "--mode", "0", "--no-preview"])
        return ran, list((dt / "tiff").glob("*.tif"))

    rebuilt = _Later(stages, rec_stage)
    relaid = _Later(stages, old_stage)
    decoded = [(fmt, _Later(stages, lambda f=fmt, pt=pattern: decode_stage(f, pt)))
               for fmt, pattern in (("png", "*.png"), ("jpeg", "*.jp*g"))]
    tiffed = _Later(stages, tiff_stage)

    missing = [s.name for s in valid if s.stem not in made]
    check("JPEGs: every valid JPEG transcoded losslessly",
          not missing, f"rc={rc} missing={missing[:4]}")
    check("JPEGs: the empty, the truncated and the non-JPEG files produce no output",
          not any(Path(n).stem in made for n in invalid) and "Traceback" not in out,
          f"invalid={sorted(invalid)}")
    ran, bad = rebuilt.get()
    rc, _ = _said(ran)
    check("JPEGs: every transcoded JPEG reconstructs bit for bit", rc == 0 and not bad,
          f"rc={rc} bad={bad[:4]}")

    bad = [f"{p.name}: {w}" for p in jx_made if (w := irfanview_problem(p))]
    check("JPEGs: every JXL has a plain Exif box where IrfanView reads it (#562)",
          jx_made and not bad, f"bad={bad[:4]}")

    olds, relayout, still, recon, bad = relaid.get()
    rc, out = _said(relayout)
    check("--repair-jbrd: every old JPEG archive gets a plain Exif where IrfanView reads it",
          rc == 0 and olds and not still, f"rc={rc} {len(olds)} archives, left={still[:4]}")
    rc, _ = _said(recon)
    check("--repair-jbrd: every relaid archive still rebuilds its JPEG bit for bit",
          rc == 0 and not bad, f"rc={rc} bad={bad[:4]}")

    # #630/#631: every archive also decodes to PNG and to JPEG. The metadata
    # copy failed on JPEGs with EXIF and no XMP (PNG) and on a malformed EXIF.
    for fmt, later in decoded:
        ran, lost = later.get()
        rc, out = _said(ran)
        check(f"JPEGs: every archive decodes to {fmt.upper()} with its metadata (#630/#631)",
              rc == 0 and jx_made and not lost, f"rc={rc} missing={lost[:4]}")

    # Round 119's check (B-1): every archive decoded to a TIFF. ExifTool
    # REBUILDS a camera's maker note on its copy into the TIFF; the decoder
    # must judge that note by what ExifTool reads, never fail the file on its
    # bytes. Other errors here are older and known (an EXIF Orientation 0
    # tifffile cannot read, maker notes ExifTool calls minor): only the maker
    # note's own failure and a traceback are checked.
    ran, tiffs = tiffed.get()
    rc, out = _said(ran)
    failed = re.findall(r"the camera's maker note: [^|\n]*\| ([^\n]+)", out)
    check("JPEGs -> TIFF: no archive fails on its camera's maker note (round 119, B-1)",
          jx_made and tiffs and not failed and "Traceback" not in out,
          f"rc={rc} {len(tiffs)} TIFFs of {len(jx_made)}, maker-note failures={failed[:4]}")
    # N-12 of round 120's check: the note REACHED the TIFF. Every archive whose
    # JPEG holds a maker note gives a TIFF whose ExifIFD holds one (its
    # content: the decoder's _maker_notes_landed and, since round 124, the
    # enforced metadata check -- a difference there is the file's error,
    # counted by the section "Metadata verdicts").
    sys.path.insert(0, str(REPO))
    try:
        import jxl_photo_common as _c
    finally:
        sys.path.remove(str(REPO))
    by_stem = {t.stem: t for t in tiffs}
    noted, missing = 0, []
    for j in jx_made:
        try:
            _bo, jd = _c._exif_dirs(j, 0, None)
        except Exception:
            continue
        if not jd or 37500 not in jd.get("ExifIFD", {}):
            continue
        t = by_stem.get(j.stem)
        if t is None:
            continue                 # no TIFF: the checks above name it
        noted += 1
        try:
            _bo, td = _c._exif_dirs(t, 0, None)
        except Exception as e:
            missing.append(f"{t.name}: {type(e).__name__}")
            continue
        if 37500 not in (td or {}).get("ExifIFD", {}):
            missing.append(f"{t.name}: no maker note")
    check("JPEGs -> TIFF: every camera maker note reached its TIFF (round 120, N-12)",
          noted and not missing, f"{noted} TIFFs whose JPEG has a note, missing={missing[:4]}")

    # #639: a malformed EXIF (a broken IFD1) converts with its EXIF; since
    # round 121 the block is written as stored, so maker notes exiftool cannot
    # parse convert too (a failure would still have to name the way out,
    # --force-transcode). Nothing else may be lost, no stray temp file, no
    # traceback.
    (first, made_l, tmps, broken, broken_bad, hdr, stale, second,
     left, ro) = lossy.get()
    rc, out = _said(first)
    lost = [s.name for s in valid if s.stem not in made_l]
    unexplained = [n for n in lost if not re.search(
        re.escape(n) + r" \| .*(?i:maker ?notes).*--force-transcode", out)]
    check("JPEGs: a lossy convert loses no valid JPEG but maker notes exiftool cannot "
          "parse, which name --force-transcode (#639)",
          not unexplained and "Traceback" not in out and not tmps,
          f"rc={rc} unexplained={unexplained[:4]}")
    if broken:
        check("JPEGs: a broken IFD1 converts lossy with its EXIF (#639)", not broken_bad,
              f"bad={broken_bad}")

    # Round 116 (U-08/U-09, D-3): the battery's OWN reading of each JPEG's
    # header -- the segments a lossy JXL carries (JFIF/JFXX, Exif, XMP, ICC,
    # an MPF index, Adobe APP14, the IPTC of a Photoshop block) and the ones
    # it does not (everything else: a comment, JUMBF, a phone's APPn,
    # Photoshop resources other than IPTC); and the image types an MPF index
    # lists after the first (only Large Thumbnails, 0x010001/0x010002, are
    # previews).
    def header_segments(p):
        data, pos, segs = p.read_bytes(), 2, []
        while pos + 4 <= len(data) and data[pos] == 0xFF:
            m = data[pos + 1]
            if m == 0xFF:
                pos += 1
                continue
            if m == 0xDA or m == 0xD9:
                break
            n = struct.unpack(">H", data[pos + 2:pos + 4])[0]
            segs.append((m, data[pos + 4:pos + 2 + n]))
            pos += 2 + n
        return segs
    def irb_ids(payload):
        ids, i = [], 14
        while i + 12 <= len(payload) and payload[i:i + 4] == b"8BIM":
            rid = struct.unpack(">H", payload[i + 4:i + 6])[0]
            nl = payload[i + 6]
            j = i + 6 + 1 + nl + ((1 + nl) % 2)
            if j + 4 > len(payload):
                return None
            size = struct.unpack(">I", payload[j:j + 4])[0]
            i = j + 4 + size + (size % 2)
            if i > len(payload):
                return None
            ids.append(rid)
        return ids if i >= len(payload) - 1 else None

    def exif_res_ppi(segs):
        # (X, Y, unit) of the first APP1 Exif's IFD0, X/Y in pixels per inch.
        for m, pl in segs:
            if m != 0xE1 or pl[:6] != b"Exif\x00\x00":
                continue
            t = pl[6:]
            bo = "<" if t[:2] == b"II" else ">"
            try:
                off = struct.unpack(bo + "I", t[4:8])[0]
                got = {0x0128: 2}
                for k in range(struct.unpack(bo + "H", t[off:off + 2])[0]):
                    tag, typ, _n, val = struct.unpack(bo + "HHII", t[off + 2 + 12 * k:
                                                                   off + 14 + 12 * k])
                    if tag in (0x011A, 0x011B) and typ == 5:
                        a, b = struct.unpack(bo + "II", t[val:val + 8])
                        got[tag] = a / b
                    elif tag == 0x0128 and typ == 3:
                        got[tag] = struct.unpack(bo + "H", t[off + 10 + 12 * k:
                                                            off + 12 + 12 * k])[0]
                k = 2.54 if got[0x0128] == 3 else 1.0
                return got[0x011A] * k, got[0x011B] * k, got[0x0128]
            except (struct.error, KeyError, ZeroDivisionError):
                return None
        return None

    def res_info_is_exifs(pl, segs):
        # D-3: an APP13 whose only resource left out is 0x03ED, saying the
        # EXIF's resolution (pixels per inch) and unit (1 = inch, 2 = cm) in
        # all four unit fields; exactly 16 bytes, no name (re-check R-3).
        i = 14
        while i + 12 <= len(pl) and pl[i:i + 4] == b"8BIM":
            rid = struct.unpack(">H", pl[i + 4:i + 6])[0]
            nl = pl[i + 6]
            j = i + 6 + 1 + nl + ((1 + nl) % 2)
            size = struct.unpack(">I", pl[j:j + 4])[0]
            if rid == 0x03ED:
                if size != 16 or nl:
                    return False
                h, hu, wu, v, vu, hgu = struct.unpack(">IHHIHH", pl[j + 4:j + 20])
                ex = exif_res_ppi(segs)
                return (ex is not None and {2: 1, 3: 2}.get(ex[2]) == hu == vu == wu == hgu
                        and abs(h / 65536 - ex[0]) <= 0.01 and abs(v / 65536 - ex[1]) <= 0.01)
            i = j + 4 + size + (size % 2)
        return False

    def left_out_segments(p):
        out_ = []
        segs = header_segments(p)
        for m, pl in segs:
            if m < 0xE0 and m != 0xFE:
                continue
            if m in (0xFE, 0xEB) and len(pl) <= 4 and not pl.strip(b"\x00"):
                continue   # D-3, re-check R-4: at most 4 NUL bytes
            if (m == 0xEC and len(pl) == 15 and pl[:9] == b"Ducky\x00\x01\x00\x04"
                    and pl[13:] == b"\x00\x00"):
                continue   # D-3, re-check R-1: a Ducky holding its Quality alone
            if (m, pl[:5]) in ((0xE0, b"JFIF\x00"), (0xE0, b"JFXX\x00"), (0xEE, b"Adobe")):
                continue
            if m == 0xE1 and (pl[:6] == b"Exif\x00\x00"
                              or pl.startswith(b"http://ns.adobe.com/xap/1.0/\x00")
                              or pl.startswith(b"http://ns.adobe.com/xmp/extension/\x00")):
                continue
            if m == 0xE2 and (pl[:12] == b"ICC_PROFILE\x00" or pl[:4] == b"MPF\x00"):
                continue
            if m == 0xED and pl[:14] == b"Photoshop 3.0\x00":
                ids = irb_ids(pl)
                if ids is not None and set(ids) <= {0x0404, 0x0425, 0x0409, 0x040C}:
                    continue
                if (ids is not None and set(ids) - {0x0404, 0x0425, 0x0409, 0x040C} == {0x03ED}
                        and res_info_is_exifs(pl, segs)):
                    continue
            out_.append(f"{m:02X}")
        return out_

    def mpf_non_previews(p):
        for m, pl in header_segments(p):
            if m != 0xE2 or pl[:4] != b"MPF\x00":
                continue
            t = pl[4:]
            bo = "<" if t[:2] == b"II" else ">" if t[:2] == b"MM" else None
            if bo is None:
                return ["unreadable"]
            try:
                off = struct.unpack(bo + "I", t[4:8])[0]
                (cnt,) = struct.unpack(bo + "H", t[off:off + 2])
                for k in range(cnt):
                    tag, _ty, num, val = struct.unpack(bo + "HHII", t[off + 2 + 12 * k:
                                                                   off + 14 + 12 * k])
                    if tag == 0xB002:
                        return [f"{struct.unpack(bo + 'I', t[val + 16 * e:val + 16 * e + 4])[0] & 0xFFFFFF:06X}"
                                for e in range(1, num // 16)
                                if struct.unpack(bo + "I", t[val + 16 * e:val + 16 * e + 4])[0]
                                & 0xFFFFFF not in (0x010001, 0x010002)]
            except struct.error:
                return ["unreadable"]
        return []

    seg_left = {s.name for s in valid if s.stem in made_l and left_out_segments(s)}
    mpf_bad = {s.name for s in valid if s.stem in made_l and mpf_non_previews(s)}
    unsaid = [n for n in sorted(seg_left)
              if not re.search(r"(?i:not carried) \| " + re.escape(n) + r" \|", out)]
    # One line per JPEG (checker N-2 of round 116): a JPEG with a gain map
    # names its segments on its "HDR gain map not carried" line.
    lines_per = {n: len(re.findall(r"(?i:not carried) \| " + re.escape(n) + r" \|", out))
                 for n in sorted(seg_left | hdr)}
    many = sorted(n for n, k in lines_per.items() if k > 1)
    check("JPEGs: a lossy convert names, per file and on one line, the header segments "
          "its JXL does not carry (round 116)", not unsaid and not many,
          f"{len(seg_left)} with such segments, unsaid={unsaid[:4]} more than one line={many[:4]}")
    if hdr:
        unsaid = [n for n in sorted(hdr)
                  if not re.search(r"HDR gain map not carried \| " + re.escape(n), out)]
        check("JPEGs: a lossy convert says which JPEGs carry an HDR gain map it "
              "does not hold (#641)", not unsaid, f"{len(hdr)} with a gain map, unsaid={unsaid[:4]}")
        # #645: such a JXL does not announce the gain map it does not hold.
        check("JPEGs: the lossy JXL of an HDR JPEG carries no gain-map XMP (#645)",
              not stale, f"still announcing one: {stale[:4]}")
    rc, out = _said(second)
    # Round 116 (M-5): a JPEG whose profile cjxl keeps as a lossy ICC blob is
    # compared in that profile (littleCMS) -- never kept as "not comparable".
    blob = {n for n in left
            if re.search(r"KEEP \(the picture could not be compared with its JXL: the JXL "
                         r"is lossy and keeps an ICC profile[^\n]*\| " + re.escape(n), out)}
    # What the battery cannot read itself (data after the picture that no MPF
    # index lists) is accepted as kept only with the trailer's own reason.
    trailer = {n for n in left
               if re.search(r"KEEP \(the JPEG holds [^\n]*(after the|MPF index|Motion Photo)"
                            r"[^\n]*\| " + re.escape(n), out)}
    # Round 124 (D-5): a source whose JXL does not hold its metadata is kept
    # by the metadata check (the Canon DPP JPEGs, N-3: their XMP went by
    # name), with that reason on its KEEP line.
    meta_kept = {n for n in left
                 if re.search(r"KEEP \([^\n]*(?:leaves metadata out|metadata (?:unexpected|"
                              r"left out))[^\n]*\| " + re.escape(n), out)}
    expected = hdr | seg_left | mpf_bad
    wrong = [s.name for s in valid if s.stem in made_l and s.name not in ro
             and (s.name in left) != (s.name in expected or s.name in trailer
                                      or s.name in meta_kept)]
    check("JPEGs: the deleting lossy run keeps exactly the JPEGs with an HDR gain map, "
          "a header segment its JXL does not carry or images other than previews, and "
          "deletes the other converted ones (#641, round 116)",
          not wrong and "Traceback" not in out
          and len(re.findall(r"KEEP \(the JPEG carries an HDR gain map", out)) == len(hdr),
          f"rc={rc} {len(hdr)} gain map, {len(seg_left)} segments, {len(mpf_bad)} MPF, "
          f"{len(trailer)} trailer, wrong={wrong[:4]} read-only={sorted(ro)[:3]}")
    check("JPEGs: no JPEG is kept because its lossy ICC blob could not be compared "
          "(M-5, round 116)", not blob, f"kept as not comparable: {sorted(blob)[:4]}")
    kept_by = {}
    converted = {s.name for s in valid if s.stem in made_l}
    for n in sorted((left - ro) & converted):
        why = ("gain map" if n in hdr else "segments" if n in seg_left
               else "MPF" if n in mpf_bad else "trailer" if n in trailer
               else "metadata" if n in meta_kept else "other")
        kept_by.setdefault(why, []).append(n)
    check("JPEGs: what the deleting lossy run keeps, by reason (round 116 count)",
          "other" not in kept_by,
          f"{len((left - ro) & converted)} of {len(converted)} converted kept -- "
          + "; ".join(f"{k}: {len(v)} {sorted(v)}" for k, v in sorted(kept_by.items())))

    turned, encode, decode, bad, recon, bad2 = rotated.get()
    _said(encode)
    rc, out = _said(decode)
    check("rotated JPEGs: JXL -> JPEG gives back the stored size and Orientation 6",
          rc == 0 and len(turned) >= 10 and not bad,
          f"rc={rc} {len(turned)} rotated, bad={bad[:4]}")
    rc, _ = _said(recon)
    check("rotated JPEGs: the bit-exact recovery is unchanged", rc == 0 and not bad2,
          f"rc={rc} bad={bad2[:4]}")

    first, left, jx, ro, again, left2, jx2 = deleting.get()
    rc, _ = _said(first)
    wrong = [s.name for s in valid if (s.name in left) == (s.stem in jx)
             and not (s.name in ro and s.name in left)]
    check("mode 8: a JPEG is deleted exactly when its JXL was written (read-only kept)",
          not wrong and invalid <= left,
          f"rc={rc} wrong={wrong[:4]} read-only={sorted(ro)[:3]}")
    rc, out = _said(again)
    check("mode 8 run again over its own output: nothing else deleted, no new JXL",
          left2 == left and jx2 == jx, f"rc={rc}")


def _thumb_box(path):
    """The battery's own reading of the thumbnail box the scripts store
    (EXPLORER_THUMBNAIL), written independently of theirs: (recorded
    fingerprint, actual fingerprint of the codestream, JPEG bytes), or None
    when the file has none. Fingerprint = codestream length + FNV-1a 64 of
    its first 64 KiB."""
    import struct
    data = Path(path).read_bytes()
    pos, cs, rec = 0, [], None
    while pos + 8 <= len(data):
        size, typ = struct.unpack(">I4s", data[pos:pos + 8])
        hdr = 8
        if size == 1:
            size, hdr = struct.unpack(">Q", data[pos + 8:pos + 16])[0], 16
        elif size == 0:
            size = len(data) - pos
        body = data[pos + hdr:pos + size]
        if typ == b"jxlc":
            cs.append(body)
        elif typ == b"jxlp":
            cs.append(body[4:])
        elif typ == b"uuid" and body[:16] == bytes.fromhex("4e0b4016f51c473d9669bc35aebe3c16"):
            line, jpeg = body[16:].split(b"\n", 1)
            rec = (line.decode().removeprefix("jxlphoto-thumbnail:v1:"), jpeg)
        pos += size
    if rec is None:
        return None
    stream = b"".join(cs)
    h = 0xcbf29ce484222325
    for b in stream[:65536]:
        h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return rec[0], f"{len(stream)}:{h:016x}", rec[1]


def _effective_setting(script, name):
    """A script's setting as its runs see it (the overlay in JXLPHOTO_SETTINGS
    included): imported in a child Python, never a literal copy here. The
    battery's own Python and the folder of the scripts under test (ENC's):
    the exe battery points PY at jxl-photo.exe, which takes no -c, and REPO
    at the exe repository, which holds no script."""
    scripts = str(Path(ENC).parent)
    r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {scripts!r}); "
                        f"import {script} as m; print(repr(m.{name}))"],
                       capture_output=True, text=True, encoding="utf-8", env=os.environ)
    import ast
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or not lines:
        raise RuntimeError(f"cannot read {script}.{name}: {(r.stderr or '').strip()[-300:]}")
    return ast.literal_eval(lines[-1])


def explorer_thumbnail_checks(A1, pool_jxl):
    """Explorer thumbnails on a real photo: stored in a lossless master, its
    own box keeps djxl's JPEG output working (an EXIF one would not fit a
    JPEG's 64 KB segment), renewed in place on an existing lossy master with
    its modified date kept, and never carried into a JPEG or TIFF."""
    section("Explorer thumbnails")
    import io
    from PIL import Image
    t = B / "t_enc"
    cp(A1, t / A1.name)
    rc, _ = run("t_enc_lossless", [ENC, t, "--mode", "1", "--distance", "0",
                                   "--effort", "1", "--no-preflight"])
    jxl = t / "converted_jxl" / A1.with_suffix(".jxl").name
    tb = _thumb_box(jxl) if jxl.exists() else None
    size = Image.open(io.BytesIO(tb[2])).size if tb else None
    want = _effective_setting("jxl_tiff_encoder", "EXPLORER_THUMBNAIL_SIZE")
    check(f"encoder: a lossless master carries a {want} px thumbnail whose fingerprint "
          "names its codestream",
          rc == 0 and tb is not None and tb[0] == tb[1] and max(size) == want,
          f"rc={rc} box={tb[:2] if tb else None} size={size}")
    if jxl.exists():
        r = djxl(jxl, B / "t_djxl.jpg")
        err = r.stderr.decode("utf-8", "replace") if isinstance(r.stderr, bytes) else (r.stderr or "")
        check("djxl writes a JPEG from it (the thumbnail is not in the EXIF)",
              r.returncode == 0, err.strip()[-200:])

    a2 = B / "t_auto"
    cp(A1, a2 / A1.name)
    os.environ["JXLPHOTO_JXL_THUMB"] = "1"
    try:
        rc, out = run("t_enc_auto_installed", [ENC, a2, "--mode", "1", "--distance", "1",
                                               "--effort", "3", "--no-preflight"])
    finally:
        os.environ["JXLPHOTO_JXL_THUMB"] = "0"
    lj = a2 / "converted_jxl" / A1.with_suffix(".jxl").name
    tb = _thumb_box(lj) if lj.exists() else None
    check("encoder: with jxl-thumb installed, auto gives a lossy master one too",
          rc == 0 and tb is not None and tb[0] == tb[1] and "jxl-thumb is installed" in out,
          f"rc={rc}")

    r = B / "t_refresh"
    lossy = next(iter(sorted(pool_jxl.glob("*.jxl"))), None)
    if lossy is not None:
        cp(lossy, r / lossy.name)
        target = r / lossy.name
        old = 1_600_000_000
        os.utime(target, (old, old))
        rc, out = run("t_refresh", [REC, r, "--mode", "0", "--refresh-explorer-thumbnails",
                                    "--explorer-thumbnail", "on"])
        tb = _thumb_box(target)
        check("recompressor --refresh-explorer-thumbnails: a lossy master gains a valid "
              "thumbnail and keeps its modified date",
              rc == 0 and tb is not None and tb[0] == tb[1]
              and int(target.stat().st_mtime) == old, f"rc={rc}")
        rc, out = run("t_refresh_again", [REC, r, "--mode", "0",
                                          "--refresh-explorer-thumbnails",
                                          "--explorer-thumbnail", "on"])
        check("a second refresh finds it current and writes nothing",
              rc == 0 and "1 already current" in out, f"rc={rc}")

    if jxl.exists():
        rc, out = run("t_to_jpeg", [TR, jxl.parent, "--mode", "1", "--from-jxl",
                                    "--format", "jpeg"])
        jpgs = list(jxl.parent.rglob(A1.with_suffix(".jpg").name))
        check("transcoder: the master decodes to JPEG, which carries no thumbnail box",
              rc == 0 and jpgs and b"jxlphoto-thumbnail" not in jpgs[0].read_bytes(),
              f"rc={rc}")


def hostile_name_checks(A1):
    """The four scripts on a FILE name as hostile as the folder (the folder of
    every other check already is): Japanese, [ ], parentheses, a space and %,
    then a path longer than 260 characters."""
    section("Hostile file names and long paths")
    name = "DSC_0001 (2) 菜の花 [v2] 5%"
    FAST = ["--distance", "1", "--effort", "3", "--no-preflight"]
    with tifffile.TiffFile(A1) as t:
        icc0 = t.pages[0].tags[34675].value if 34675 in t.pages[0].tags else None

    h = B / "h_enc"
    cp(A1, h / f"{name}.tif")
    rc, _ = run("h_enc", [ENC, h, "--mode", "1"] + FAST)
    jxl = h / "converted_jxl" / f"{name}.jxl"
    src = [x for x in relation(jxl) if x.startswith("jxlphoto-src:")] if jxl.exists() else []
    check("encoder: hostile file name encoded, provenance recorded",
          rc == 0 and jxl.exists() and len(src) == 1
          and djxl(jxl, B / "h_enc.png").returncode == 0, f"rc={rc}")
    if not jxl.exists():
        return
    # #550: the name ends in '5%', which exiftool expanded in -tagsFromFile:
    # the JXL carried none of the TIFF's EXIF (only the XMP), silently.
    exp_src = exif(["-s3", "-EXIF:ExposureTime", h / f"{name}.tif"]).strip()
    exp_jxl = exif(["-s3", "-EXIF:ExposureTime", jxl]).strip()
    check("encoder: the hostile file name keeps its EXIF (a '%' in the name, #550)",
          bool(exp_src) and exp_jxl == exp_src, f"source {exp_src!r} -> JXL {exp_jxl!r}")
    mtime = jxl.stat().st_mtime_ns
    rc, out = run("h_enc_again", [ENC, h, "--mode", "1"] + FAST)
    check("encoder: a second run over its own output skips it (smart sync)",
          rc == 0 and jxl.stat().st_mtime_ns == mtime, f"rc={rc}")

    d = B / "h_dec"
    cp(jxl, d / f"{name}.jxl")
    rc, _ = run("h_dec", [DEC, d, "--mode", "1"])
    tif = d / "converted_tiff" / f"{name}.tif"
    icc1 = None
    if tif.exists():
        with tifffile.TiffFile(tif) as t:
            icc1 = t.pages[0].tags[34675].value if 34675 in t.pages[0].tags else None
    check("decoder: hostile file name decoded, original ICC restored",
          rc == 0 and tif.exists() and icc0 is not None and icc1 == icc0, f"rc={rc}")

    r = B / "h_rec"
    cp(jxl, r / f"{name}.jxl")
    before = md5(r / f"{name}.jxl")
    rc, _ = run("h_rec_inplace", [REC, r, "--mode", "8", "--distance", "2", "--effort", "3",
                                  "--on-unknown", "convert", "--on-regeneration", "convert",
                                  "--on-downgrade", "convert", "--no-preflight",
                                  "--delete-confirm-off"])
    check("recompressor: hostile file name replaced in place, no .tmp left",
          rc == 0 and md5(r / f"{name}.jxl") != before and not list(r.glob("*.tmp")),
          f"rc={rc}")
    rc, _ = run("h_rec_deriv", [REC, r, "--mode", "1", "--output-icc", "sRGB",
                                "--distance", "2", "--effort", "3", "--no-preflight",
                                "--on-unknown", "convert", "--on-regeneration", "convert",
                                "--on-downgrade", "convert"])
    outs = [p for p in r.rglob("*.jxl") if p.parent != r]
    check("recompressor: sRGB derivative of a hostile file name",
          rc == 0 and len(outs) == 1 and "jxlphoto-derived:sRGB" in exif(
              ["-s3", "-XMP-dc:Relation", outs[0]]), f"rc={rc} outs={len(outs)}")

    t = B / "h_tr"
    _via_ascii(lambda s, o: ["magick", f"{A1}[0]", "-depth", "8", "-quality", "92", str(o)],
               None, t / f"{name}.jpg").check_returncode()
    jmd5 = md5(t / f"{name}.jpg")
    rc, _ = run("h_tr_encode", [TR, t, "--mode", "1", "--force-convert", "--distance", "0"])
    jx = t / "converted_jxl" / f"{name}.jxl"
    rd = B / "h_tr_rec"
    if jx.exists():
        cp(jx, rd / f"{name}.jxl")
    rc2, _ = run("h_tr_reconstruct", [TR, rd, "--mode", "1", "--decode", "--force-transcode"])
    recs = [p for p in rd.rglob("*.jp*g")]
    check("transcoder: hostile JPEG -> JXL -> JPEG is bit-exact",
          rc == 0 and rc2 == 0 and len(recs) == 1 and md5(recs[0]) == jmd5,
          f"rc={rc}/{rc2} recs={len(recs)}")

    # Past MAX_PATH: the file's full path is over 260 characters.
    deep = B / "h_long"
    while len(str(deep / "sub" / f"{name}.tif")) <= 270:
        deep = deep / "長いフォルダ名 [long] folder"
    cp(A1, deep / f"{name}.tif")
    rc, _ = run("h_long_enc", [ENC, deep, "--mode", "1"] + FAST)
    lj = deep / "converted_jxl" / f"{name}.jxl"
    check(f"encoder: a source path of {len(str(deep / (name + '.tif')))} characters",
          rc == 0 and lj.exists(), f"rc={rc}")
    if lj.exists():
        ld = deep / "dec"
        cp(lj, ld / f"{name}.jxl")
        rc, _ = run("h_long_dec", [DEC, ld, "--mode", "1"])
        check("decoder: the same long path decodes",
              rc == 0 and (ld / "converted_tiff" / f"{name}.tif").exists(), f"rc={rc}")
        lr = deep / "rec"
        cp(lj, lr / f"{name}.jxl")
        before = md5(lr / f"{name}.jxl")
        rc, _ = run("h_long_rec", [REC, lr, "--mode", "8", "--distance", "2", "--effort", "3",
                                   "--on-unknown", "convert", "--on-regeneration", "convert",
                                   "--on-downgrade", "convert", "--no-preflight",
                                   "--delete-confirm-off"])
        check("recompressor: in place under the same long path",
              rc == 0 and md5(lr / f"{name}.jxl") != before, f"rc={rc}")
        lt = deep / "tr"
        _via_ascii(lambda s, o: ["magick", f"{A1}[0]", "-depth", "8", "-quality", "92",
                                 str(o)], None, lt / f"{name}.jpg").check_returncode()
        jm = md5(lt / f"{name}.jpg")
        rc, _ = run("h_long_tr", [TR, lt, "--mode", "1", "--force-convert", "--distance", "0"])
        ltj = lt / "converted_jxl" / f"{name}.jxl"
        ltr = deep / "trr"
        if ltj.exists():
            cp(ltj, ltr / f"{name}.jxl")
        rc2, _ = run("h_long_tr_rec", [TR, ltr, "--mode", "1", "--decode", "--force-transcode"])
        recs = list(ltr.rglob("*.jp*g"))
        check("transcoder: JPEG -> JXL -> JPEG bit-exact under the same long path",
              rc == 0 and rc2 == 0 and len(recs) == 1 and md5(recs[0]) == jm,
              f"rc={rc}/{rc2}")


def _decode_copy(tag, jxl, fmt, *extra):
    """A copy of `jxl` in its own folder through the transcoder's JXL -> JPEG/PNG;
    (rc, the output or None)."""
    d = B / tag
    cp(jxl, d / jxl.name)
    rc, _ = run(tag, [TR, d, "--force-convert", "--decode", "--format", fmt, "--mode", "1",
                      *extra])
    found = sorted(d.rglob("*.png" if fmt == "png" else "*.jp*g"))
    return rc, (found[0] if found else None)


def _orient_of(path):
    """(EXIF Orientation, XMP tiff:Orientation, 'WxH') of a file; '' = absent."""
    return (exif(["-s3", "-n", "-IFD0:Orientation", path]).strip(),
            exif(["-s3", "-n", "-XMP-tiff:Orientation", path]).strip(),
            exif(["-s3", "-ImageSize", path]).strip())


def orientation_and_gate_checks(A1):
    """What v2.25.3 and v2.26.0 added, on files made in the scratch folder: a
    JPEG shot upright-by-tag through every tool, a TIFF with Photoshop layers,
    a 12-bit TIFF, a float and an animated JXL, an output held open."""
    section("Rotated JPEG, layered and 12-bit TIFFs, float/animated JXLs, a locked output")
    from PIL import Image
    FAST = ["--effort", "3", "--no-preflight"]
    o = B / "orient"
    o.mkdir(parents=True, exist_ok=True)
    _via_ascii(lambda s, t: ["magick", f"{A1}[0]", "-resize", "1200x1200", "-depth", "8",
                             "-quality", "92", str(t)], None, o / "r.jpg").check_returncode()
    exif(["-overwrite_original", "-n", "-IFD0:Orientation=6", "-XMP-tiff:Orientation=6",
          o / "r.jpg"])
    stored = exif(["-s3", "-ImageSize", o / "r.jpg"]).strip()
    upright = "x".join(reversed(stored.split("x")))
    jpg_md5 = md5(o / "r.jpg")
    rc, _ = run("or_transcode", [TR, o, "--mode", "1", "--force-transcode"])
    jx = o / "converted_jxl" / "r.jxl"
    check("rotated JPEG -> JXL (lossless transcode)", rc == 0 and jx.exists(), f"rc={rc}")
    if jx.exists():
        rc, out_jpg = _decode_copy("or_jpeg", jx, "jpeg")
        got = _orient_of(out_jpg) if out_jpg else None
        check("rotated JPEG archive -> JPEG: stored pixels and Orientation 6 again (v2.26.0)",
              rc == 0 and got == ("6", "", stored), f"rc={rc} {got} want size {stored}")
        rc, out_up = _decode_copy("or_jpeg_upright", jx, "jpeg", "--jpeg-orientation", "upright")
        got = _orient_of(out_up) if out_up else None
        check("--jpeg-orientation upright: turned pixels and Orientation 1 (#623)",
              rc == 0 and got == ("1", "", upright), f"rc={rc} {got} want size {upright}")
        rc, out_png = _decode_copy("or_png", jx, "png")
        got = _orient_of(out_png) if out_png else None
        check("rotated JPEG archive -> PNG: upright, no orientation left to apply (#623/#634)",
              rc == 0 and got is not None and got[0] in ("1", "") and got[1:] == ("", upright),
              f"rc={rc} {got}")
        dt = B / "or_tiff"
        cp(jx, dt / "r.jxl")
        rc, _ = run("or_tiff", [DEC, dt, "--mode", "1"])
        tifs = sorted(dt.rglob("*.tif"))
        got = _orient_of(tifs[0]) if tifs else None
        check("rotated JPEG archive -> TIFF: upright with Orientation 1 (#623/#634)",
              rc == 0 and got == ("1", "", upright), f"rc={rc} {got}")
        db = B / "or_rec"
        cp(jx, db / "r.jxl")
        rc, _ = run("or_reconstruct", [TR, db, "--mode", "1", "--decode", "--force-transcode"])
        back = sorted(db.rglob("*.jp*g"))
        check("rotated JPEG archive: the bit-exact recovery returns the original file",
              rc == 0 and len(back) == 1 and md5(back[0]) == jpg_md5, f"rc={rc}")
        dr = B / "or_recompress"
        cp(jx, dr / "r.jxl")
        rc, _ = run("or_recompress", [REC, dr, "--mode", "1", "--distance", "2",
                                      "--no-keep-smaller", "--jbrd-policy", "convert",
                                      "--on-unknown", "convert", "--on-regeneration", "convert",
                                      "--on-downgrade", "convert"] + FAST)
        rjx = dr / "recompressed_jxl" / "r.jxl"
        toks = ([t for t in relation(rjx) if t.startswith("jxlphoto-orientation:")]
                if rjx.exists() else None)
        check("recompressed copy: upright, Orientation 1, and the JPEG's orientation recorded",
              rc == 0 and toks == ["jxlphoto-orientation:6"]
              and _orient_of(rjx)[:2] == ("1", ""), f"rc={rc} tokens={toks}")
        if rjx.exists():
            rc, out2 = _decode_copy("or_recompress_jpeg", rjx, "jpeg")
            got = _orient_of(out2) if out2 else None
            check("recompressed copy -> JPEG: stored pixels and Orientation 6 again",
                  rc == 0 and got == ("6", "", stored)
                  and not [t for t in relation(out2) if t.startswith("jxlphoto-orientation:")],
                  f"rc={rc} {got}")

    # #620: a TIFF with Photoshop layers is archived and KEPT.
    rng = np.random.default_rng(7)
    pix = (rng.random((96, 128, 3)) * 65535).astype(np.uint16)
    lay = B / "layers"
    lay.mkdir(parents=True, exist_ok=True)
    blob = b"Adobe Photoshop Document Data Block\x00" + bytes(100_000)
    tifffile.imwrite(str(lay / "layered.tif"), pix, photometric="rgb",
                     extratags=[(37724, 7, len(blob), blob, True)])
    tifffile.imwrite(str(lay / "flat.tif"), pix, photometric="rgb")
    rc, out = run("layers_delete", [ENC, lay, "--mode", "1", "--distance", "0",
                                    "--delete-source", "--delete-confirm-off"] + FAST)
    check("a TIFF with Photoshop layers is archived and kept by --delete-source (#620)",
          (lay / "converted_jxl" / "layered.jxl").exists() and (lay / "layered.tif").exists()
          and not (lay / "flat.tif").exists() and "KEEP source" in out, f"rc={rc}")

    # #621: 12-bit samples are refused, not archived 16 times darker.
    tw = B / "twelve"
    tw.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(str(tw / "rgb12.tif"), (pix >> 4), photometric="rgb", bitspersample=12)
    rc, out = run("twelve_bit", [ENC, tw, "--mode", "1", "--distance", "0"] + FAST)
    check("a 12-bit TIFF is refused with an error (#621)",
          rc != 0 and "Unsupported TIFF bit depth" in out and (tw / "rgb12.tif").exists()
          and not list(tw.rglob("*.jxl")), f"rc={rc}")

    # #622: a float or animated JXL is not deleted behind a TIFF.
    fa = B / "float_anim"
    fa.mkdir(parents=True, exist_ok=True)
    ramp = np.tile(np.linspace(0.0, 4.0, 96, dtype="<f4"), (64, 1))
    rgbf = np.stack([ramp, ramp * 0.5, ramp * 0.25], axis=-1).astype("<f4")

    def _pfm(src, out):
        out.write_bytes(b"PF\n96 64\n-1.0\n" + np.flipud(rgbf).tobytes())
        return ["cjxl", str(out), str(out.with_suffix(".jxl")), "-d", "0"]

    def _apng(src, out):
        frames = [Image.fromarray(np.full((64, 96, 3), v, np.uint8)) for v in (20, 120, 220)]
        frames[0].save(out, save_all=True, append_images=frames[1:], duration=100, loop=0)
        return ["cjxl", str(out), str(out.with_suffix(".jxl")), "-d", "0"]

    for label, maker, ext in (("hdr", _pfm, ".pfm"), ("anim", _apng, ".png")):
        tmp = Path(tempfile.mkdtemp(prefix="battery_"))
        try:
            subprocess.run(maker(None, tmp / f"x{ext}"), capture_output=True)
            if (tmp / "x.jxl").exists():
                shutil.move(str(tmp / "x.jxl"), str(fa / f"{label}.jxl"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    rc, out = run("float_anim_delete", [DEC, fa, "--mode", "0", "--delete-source",
                                        "--delete-confirm-off"])
    check("a float and an animated JXL are kept by the decoder's --delete-source (#622)",
          (fa / "hdr.jxl").exists() and (fa / "anim.jxl").exists()
          and len(list(fa.glob("*.tif"))) == 2 and "KEPT" in out, f"rc={rc}")

    # #624: an output held open by another program is an error, not "ok".
    if os.name == "nt":
        lk = B / "locked"
        lk.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(str(lk / "a.tif"), pix, photometric="rgb")
        stage = B / "locked_staging"
        ARGS = [ENC, lk, "--mode", "1", "--distance", "0", "--staging", stage] + FAST
        rc, _ = run("locked_first", ARGS)
        final = lk / "converted_jxl" / "a.jxl"
        if final.exists():
            before = md5(final)
            # EDITED, not only touched: a newer TIFF with the same bytes is a
            # sync skip since #638, and this check needs a real re-encode.
            tifffile.imwrite(str(lk / "a.tif"), pix ^ np.uint16(255), photometric="rgb")
            touch(lk / "a.tif", 60)
            with open(final, "rb"):
                rc, out = run("locked_second", ARGS + ["--sync"])
            check("an output open in another program: MOVE FAILED is an error, exit 1 (#624)",
                  rc == 1 and "MOVE FAILED" in out and md5(final) == before
                  and (lk / "a.tif").exists(), f"rc={rc}")
        else:
            check("an output open in another program: MOVE FAILED is an error, exit 1 (#624)",
                  False, f"first run rc={rc}: no output")


def header_orientation_check():
    """#636: the transcoder's Python header reader (used when jxlinfo cannot
    answer) agrees with jxlinfo on every JXL the battery wrote — cameras,
    phones, film scans, JPEG archives, derivatives, rotated JPEGs."""
    section("JXL header orientation: the Python reader against jxlinfo")
    import importlib.util
    spec = importlib.util.spec_from_file_location("battery_transcoder", TR)
    tr = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(TR).parent))
    try:
        spec.loader.exec_module(tr)
    finally:
        sys.path.remove(str(Path(TR).parent))
    files = sorted(p for p in B.rglob("*.jxl") if p.is_file())
    bad, rotated, unread = [], 0, 0
    for p in files:
        want = tr._codestream_orientation(tr._jxlinfo_text(p))
        if want is None:
            unread += 1          # a cut or fake .jxl the interrupted runs left
            continue
        got = tr._header_orientation(p)
        if got != want:
            bad.append(f"{p.name}: jxlinfo {want}, header {got}")
        rotated += want != 1
    check("the JXL header reader agrees with jxlinfo on every JXL written (#636)",
          len(files) >= 50 and rotated > 0 and not bad,
          f"{len(files)} files, {rotated} rotated, {unread} jxlinfo could not read, "
          f"bad={bad[:3]}")


# JXLs a section damaged on purpose (normcased): codesum_check expects their
# record to fail.
_DAMAGED_ON_PURPOSE = set()
# The JXLs that may carry no integrity record (paths under B, "/"): made by a
# bare cjxl (float_anim) or with their dc:Relation cleared (e_legacy). Any
# other JXL without one is a writer that stopped writing it (checker N-3).
_NO_RECORD_EXPECTED = {"float_anim/hdr.jxl", "float_anim/anim.jxl", "e_legacy/legacy.jxl"}


def metadata_verdict_check():
    """Round 124 (D-5): every output of every run above was read back and
    compared with its source (_metadata_check, now enforced). Over every log
    the battery's runs wrote: how many outputs were checked per route, NO
    unexpected difference on a real photo (a planted one is the run's own
    check), no check that could not run, and the files left with something
    out (said per file, the source kept) listed by what they left out.
    Optional: JHOVE (D-11) on the decoded TIFFs when `jhove` is on PATH."""
    section("Metadata verdicts (round 124) over every run")
    logs = [p for p in (B / "_script_logs").rglob("*.log") if p.is_file()] \
        if (B / "_script_logs").is_dir() else []
    checked, unexpected, cannot, left = {}, [], [], {}
    count_re = re.compile(r"metadata check: (\d+) difference\(s\) \(([^)]+)\) \| (.+)$")
    for log in logs:
        planted = "planted" in log.parent.name
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            m = count_re.search(line)
            if m:
                checked[m.group(2)] = checked.get(m.group(2), 0) + 1
            if "unexpected difference(s) from the source" in line and "ERROR" in line \
                    and not planted:
                unexpected.append(f"{log.parent.name}: {line.split('|')[-2].strip()[:80]}")
            if "metadata check: could not run" in line:
                cannot.append(f"{log.parent.name}: {line[-120:]}")
            if ">Metadata left out |" in line:
                what = line.split("|", 3)[-1]
                key = re.sub(r"\(.*?\)|page \d+: ", "", what.split(" -- ")[0])
                key = ", ".join(sorted({k.strip().split(" ")[0] + " " + k.strip().split(" ")[-1]
                                        for k in key.split(";") if k.strip()}))[:90]
                left[key] = left.get(key, 0) + 1
    total = sum(checked.values())
    check("metadata: every route's outputs were read back and compared",
          total > 0, ", ".join(f"{r} {n}" for r, n in sorted(checked.items())))
    check("metadata: no real photo has an unexpected difference from its source",
          not unexpected, f"{len(unexpected)}: {unexpected[:4]}")
    check("metadata: no check that could not run", not cannot, f"{cannot[:3]}")
    print("  left out (source kept), by what: "
          + ("; ".join(f"{n}x {k}" for k, n in sorted(left.items(), key=lambda x: -x[1]))
             or "none"))
    jhove = shutil.which("jhove")
    if jhove is None:
        print("  (no jhove on PATH: JHOVE checks skipped, D-11)")
        return
    tiffs = sorted(p for p in B.rglob("*.tif") if p.is_file() and "converted_tiff" in str(p)
                   or p.parent.name == "tiff")[:40]
    bad = []
    for t in tiffs:
        r = subprocess.run([jhove, "-m", "TIFF-hul", "-h", "text", str(t)],
                           capture_output=True, text=True, errors="replace", timeout=600)
        if "Well-Formed and valid" not in r.stdout:
            st = re.search(r"Status: (.*)", r.stdout)
            bad.append(f"{t.name}: {st.group(1) if st else 'no status'}")
    check("metadata: JHOVE finds every decoded TIFF well-formed and valid (D-11)",
          tiffs and not bad, f"{len(tiffs)} TIFFs, bad={bad[:4]}")


def codesum_check():
    """Round 115 (U-04): every JXL the battery wrote that carries an
    integrity record (jxlphoto-codesum) carries ONE, and it names its own
    codestream -- through every route above (encodes, decodes encoded again,
    recompressions in place and to other folders, derivatives, the
    transcoder's pixel encodes, metadata edits, box reorders, Explorer
    thumbnails). A JPEG archive (jbrd) carries none."""
    section("Integrity record (jxlphoto-codesum) on every JXL written")
    sys.path.insert(0, str(REPO))
    try:
        import jxl_photo_common as common
    finally:
        sys.path.remove(str(REPO))
    files = sorted(p for p in B.rglob("*.jxl") if p.is_file())
    try:
        rows = json.loads(exif(["-j", "-q", "-XMP-dc:Relation", *files]) or "[]")
    except ValueError:
        rows = []
    rel = {os.path.normcase(os.path.abspath(r.get("SourceFile", ""))): r.get("Relation")
           for r in rows}
    ok, none, jbrd, unread, bad, caught = 0, [], 0, 0, [], 0
    for p in files:
        v = rel.get(os.path.normcase(os.path.abspath(p)))
        toks = [str(t) for t in (v if isinstance(v, list) else ([] if v is None else [v]))
                if str(t).startswith(common.CODESUM_PREFIX)]
        own = common._codesum_token(p)
        if own is None:
            unread += 1          # a cut or fake .jxl the interrupted runs left
            continue
        if common.has_jbrd_box(p):
            jbrd += 1
            if toks:
                bad.append(f"{p.name}: a jbrd archive with a record")
            continue
        if os.path.normcase(os.path.abspath(p)) in _DAMAGED_ON_PURPOSE:
            if toks and toks != [own]:
                caught += 1
            else:
                bad.append(f"{p.name}: damaged on purpose, but its record passes")
            continue
        if not toks:
            rel_name = p.relative_to(B).as_posix()
            none.append(rel_name)
            if rel_name not in _NO_RECORD_EXPECTED:
                bad.append(f"{rel_name}: no record")
        elif toks == [own]:
            ok += 1
        else:
            bad.append(f"{p.name}: {len(toks)} record(s), not its own")
    check("every JXL with a record names its own codestream, one record each; jbrd none; "
          "the pages damaged on purpose fail theirs",
          ok >= 50 and not bad and caught == len(_DAMAGED_ON_PURPOSE),
          f"{len(files)} files: {ok} own record, {len(none)} none {sorted(none)}, "
          f"{jbrd} jbrd, "
          f"{unread} unreadable, {caught}/{len(_DAMAGED_ON_PURPOSE)} damaged on purpose "
          f"caught; bad={bad[:3]}")


def verify_each_page_checks(folders):
    """photo-backup's encode command (its JP-2: --verify-roundtrip, never
    deleting, its distances) on every TIFF fixture that converts: since
    v2.31.0 each page is decoded and compared with its TIFF page before it
    takes its final name. No such TIFF may fail the check, and every JXL
    written must have been checked (one "Round-trip verified" line each)."""
    section("Every page verified (--verify-roundtrip without --delete-source)")
    srcs = [p for folder in folders for p in sorted(folder.rglob("*.tif")) if p.is_file()]
    vp = B / "verify_each"
    for i, s in enumerate(srcs):
        cp(s, vp / f"{i:03d} {s.name}")       # one name may repeat across folders
    rc, out = run("verify_each", [ENC, vp, "--mode", "1", "--distance", "0.05",
                                  "--scan-distance", "0", "--eight-bit-distance", "0",
                                  "--effort", "3", "--no-preflight", "--verify-roundtrip"])
    jxls = sorted((vp / "converted_jxl").glob("*.jxl"))
    m = re.search(r"Log saved to: (.+?\.log)\s*$", out, re.M)
    log = (Path(m.group(1)).read_text(encoding="utf-8", errors="replace")
           if m and Path(m.group(1)).is_file() else "")
    verified = [ln for ln in log.splitlines() if "Round-trip verified page" in ln]
    failed = [ln.split("| ERROR |", 1)[-1].strip() for ln in log.splitlines()
              if "round-trip verification FAILED" in ln]
    lossless = sum("(pixel-identical)" in ln for ln in verified)
    check(f"every page of {len(srcs)} TIFF fixtures passes the check (photo-backup's "
          f"command, d=0.05/scans d=0/8-bit d=0)",
          rc == 0 and not failed and len(jxls) >= len(srcs),
          f"rc={rc} {len(jxls)} JXL, failed={failed[:3]}")
    check("every JXL written was decoded and compared first (one verified line each)",
          bool(log) and len(verified) == len(jxls),
          f"{len(verified)} verified ({lossless} pixel-identical, "
          f"{len(verified) - lossless} lossy) for {len(jxls)} JXL")


def main():
    global B, LOGS
    # The scratch folder's name is Japanese; a redirected console is cp1252.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout = _ThreadOut(sys.stdout)
    # EXPLORER_THUMBNAIL = auto covers lossy outputs when jxl-thumb is
    # installed: pinned to "not installed" so every check sees the same
    # outputs on every PC; the Explorer-thumbnail section sets 1 itself.
    os.environ["JXLPHOTO_JXL_THUMB"] = "0"
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fixtures", type=Path,
                    default=(Path(os.environ["JXLPHOTO_FIXTURES"])
                             if os.environ.get("JXLPHOTO_FIXTURES") else None),
                    help="fixture folder (default: the JXLPHOTO_FIXTURES variable)")
    ap.add_argument("--work", type=Path, default=None,
                    help="scratch folder (default: <fixtures drive>\\jxlphoto_battery_<date>)")
    ap.add_argument("--keep", action="store_true", help="keep the scratch folder")
    ap.add_argument("--ascii-paths", action="store_true",
                    help="run in a plain ASCII folder instead of the hostile one")
    ap.add_argument("--jobs", type=int, default=4,
                    help="sections run side by side (default 4; 1 = one after the other). "
                         "The memory cap, Explorer thumbnails and interrupted runs always "
                         "run alone, after the others")
    ap.add_argument("--jpeg-jobs", type=int, default=4,
                    help="the JPEG section's stages side by side and its per-file work in "
                         "twice as many threads (default 4; 1 = the serial run). Every check "
                         "is the same; ImageMagick and the battery's cjxl get one thread")
    ap.add_argument("--settings-overlay", type=Path, default=None,
                    help="run with this script settings overlay (JXLPHOTO_SETTINGS); "
                         "default: none, whatever this PC has")
    args = ap.parse_args()
    global JPEG_JOBS
    JPEG_JOBS = max(1, args.jpeg_jobs)
    # A real overlay on this PC must not change what the battery checks.
    os.environ["JXLPHOTO_SETTINGS"] = str(args.settings_overlay or "")
    # Nor the programs chosen on it: the battery runs the PATH's.
    os.environ["JXLPHOTO_PROGRAMS"] = ""
    # The wrapper's "new release" check never runs in the battery.
    os.environ["JXLPHOTO_NO_UPDATE_CHECK"] = "1"
    if args.fixtures is None or not args.fixtures.is_dir():
        ap.error("pass --fixtures <folder> or set JXLPHOTO_FIXTURES "
                 "(see the module docstring for the layout)")

    for tool in ("cjxl", "djxl", "jxlinfo", "exiftool", "magick"):
        if shutil.which(tool) is None:
            sys.exit(f"{tool} is not on PATH")
    (A1, A2, A3), scan = pick_fixtures(args.fixtures)
    root = args.work or Path(args.fixtures.anchor) / f"jxlphoto_battery_{time.strftime('%y%m%d')}"
    B = root / ("work" if args.ascii_paths else HOSTILE_DIR)
    if root.exists():
        rmtree(root)
    LOGS = B / "logs"
    LOGS.mkdir(parents=True)
    # The encoder's cautious ICC cache is %APPDATA%\jxl-photo\icc-cache: every
    # script run below gets a throwaway APPDATA in the scratch folder, so the
    # battery never writes the PC's real cache (rc7; the toolkit reads APPDATA
    # for that cache only). Python's user site stays where it is.
    import site as _site
    os.environ.setdefault("PYTHONUSERBASE", _site.getuserbase())
    (B / "_appdata").mkdir()
    os.environ["APPDATA"] = str(B / "_appdata")
    logs_before = (sum(1 for p in (REPO / "Logs").rglob("*") if p.is_file())
                   if (REPO / "Logs").is_dir() else 0)
    t0 = time.time()
    try:
        section("Pool")
        pool = B / "pool"
        for s in (A1, A2, A3):
            cp(s, pool / s.name)
        rc, _ = run("pool_encode", [ENC, pool, "--mode", "1", "--distance", "1",
                                    "--effort", "3", "--no-preflight"])
        pool_jxl = pool / "converted_jxl"
        check("3 TIFFs encoded (mode 1)", rc == 0 and len(list(pool_jxl.glob("*.jxl"))) == 3)

        # The report's order. "alone": the memory cap reads the free RAM, the
        # Explorer thumbnails set os.environ (and share t_auto with the
        # transcoder), the interrupted runs depend on timing.
        plan = [(encoder_checks, (A1, A2, A3, pool_jxl), "par"),
                (decoder_checks, (A1, pool_jxl), "par")]
        if scan is not None:
            plan.append((multipage_and_recompressor_checks, (A1, pool_jxl, scan), "par"))
        else:
            print("\n(no multi-page scan in raw_scan/: multi-page and in-place checks skipped)")
        plan += [(recompressor_foreign_check, (A1, A3, pool_jxl), "par"),
                 (overwrite_guard_checks, (A1, A2), "par"),
                 (copy_over_master_checks, (A1,), "par"),
                 (memory_cap_checks, (A1, pool_jxl), "alone"),
                 (derivative_rederive_checks, (A1, pool_jxl), "par"),
                 (fast_colour_checks, (A1, A2, A3, pool_jxl, args.fixtures), "par"),
                 (transcoder_checks, (A1, A2), "par"),
                 (hostile_name_checks, (A1,), "par"),
                 (orientation_and_gate_checks, (A1,), "par"),
                 (interaction_checks, (A1, A2), "par"),
                 (explorer_thumbnail_checks, (A1, pool_jxl), "alone"),
                 (wrapper_checks, (A1, A2), "par"),
                 (interrupt_checks, (A1, A2, A3), "alone")]
        for folder, fn, what in (
                ("TIFF16_varied", varied_checks, "varied-export"),
                ("TIFF_scans_varied", scan_checks, "varied-scan"),
                ("JPEG_varied", jpeg_checks, "varied-JPEG"),
                ("TIFF_scans_varied", maker_note_checks, "maker-note"),
                ("silverfast_xmp", silverfast_checks, "SilverFast-original"),
                ("TIFF_tagless", tagless_checks, "tagless-camera-TIFF"),
                ("TIFF_camera_thumb", camera_thumb_checks, "camera-thumbnail-TIFF"),
                ("TIFF_unsupported", unsupported_checks, "unsupported-TIFF"),
                ("PNG_varied", png_checks, "varied-PNG")):
            if (args.fixtures / folder).is_dir():
                plan.append((fn, (args.fixtures / folder,), "par"))
            else:
                print(f"\n(no {folder}/: {what} checks skipped)")
        # Round 127: --on-imperfect's three choices, copied and moved.
        if all((args.fixtures / f).is_dir() for f in ("TIFF_unsupported", "TIFF_camera_thumb",
                                                        "JPEG_varied")):
            plan.append((complete_destination_checks, (args.fixtures, A1), "par"))
        else:
            print("\n(no TIFF_unsupported/TIFF_camera_thumb/JPEG_varied: the --on-imperfect "
                  "checks skipped)")
        # v2.31.0: photo-backup's --verify-roundtrip on every TIFF that converts.
        plan.append((verify_each_page_checks,
                     ([args.fixtures / f for f in ("TIFF16", "raw_scan", "TIFF16_varied",
                                                   "TIFF_scans_varied", "silverfast_xmp",
                                                   "TIFF_tagless", "TIFF_camera_thumb")
                       if (args.fixtures / f).is_dir()],), "par"))
        _run_plan(plan, args.jobs)
        # Last: they read every JXL the sections above wrote.
        header_orientation_check()
        codesum_check()
        metadata_verdict_check()
    finally:
        logs_after = (sum(1 for p in (REPO / "Logs").rglob("*") if p.is_file())
                      if (REPO / "Logs").is_dir() else 0)
        check("no script wrote to the repository's Logs\\",
              logs_before == logs_after, f"{logs_before} -> {logs_after}")
        n_ok = sum(1 for *_, ok, _ in results if ok)
        lines = [f"# Real-photo battery — {time.strftime('%Y-%m-%d %H:%M')}", "",
                 f"**{n_ok}/{len(results)} passed** in {time.time() - t0:.0f}s · "
                 f"fixtures `{args.fixtures}` · jobs {args.jobs} · jpeg-jobs {JPEG_JOBS} · commit `"
                 + subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO,
                                  capture_output=True, text=True).stdout.strip()
                 + "` (+ working tree)", ""]
        cur = None
        for sec, name, ok, d in results:
            if sec != cur:
                lines += ["", f"## {sec}", "", "| | Check | Detail |", "|---|---|---|"]
                cur = sec
            lines.append(f"| {'✅' if ok else '❌'} | {name} | {d.replace('|', '/')} |")
        report = REPO / "AI_tools" / f"{time.strftime('%y%m%d')}_battery_report.md"
        report.parent.mkdir(exist_ok=True)
        report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n{n_ok}/{len(results)} passed — report: {report}")
        if not args.keep and n_ok == len(results):
            rmtree(root)
        elif not args.keep:
            print(f"Scratch folder KEPT for inspection (a check failed): {B}")
    sys.exit(0 if results and all(ok for *_, ok, _ in results) else 1)


if __name__ == "__main__":
    main()
